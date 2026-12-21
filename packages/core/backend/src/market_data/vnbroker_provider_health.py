"""
Sức khỏe runtime + circuit breaker THEO TỪNG nhà cung cấp dữ liệu (VNBroker).

Vì sao cần module này
---------------------
Trước 2026-10-19, toàn bộ trạng thái provider chỉ tồn tại ở dạng *công thức*:

- `ServiceHealth` là OneToOne theo **service** (`vnbroker_quote`), không theo
  provider ⇒ không biết VCI/KBS/DNSE ai đang chết.
- Probe domain `vnbroker` chỉ kiểm tra `has_current_config`
  (`service_ops/tasks.py:120`) ⇒ `avg_response_ms` là độ trễ của *endpoint probe*,
  KHÔNG phải độ trễ gọi provider.
- `circuit_breaker_threshold` / `_window_seconds` / `_cooldown_seconds` trong
  `VnbrokerDomainConfig` **không có consumer nào** — chỉ được validate rồi bỏ.

⇒ Console VNBroker phải tự chế số liệu (`1000/avg_response_ms`, map
`status → error_rate`) và badge circuit breaker luôn hiện "CLOSED" (audit
Entry 384 §D1 F-04/F-05/F-06/F-11, và F-26: config SOC không có hiệu lực runtime).

Module này là tầng đo THẬT:
1. `get_soc_vnbroker_config()` — cầu nối config SOC (`ServiceConfig`) → runtime.
2. `record_provider_success/failure()` — ghi kết quả mỗi lần gọi provider.
3. `is_circuit_open()` — quyết định có bỏ qua provider hay không.
4. `probe_provider()` — gọi provider thật để đo độ trễ (nút "Thử nghiệm kết nối").

S2 (CIRCUIT-V2-0120): thêm v2 Redis state per (provider,domain) + atomic Lua +
probe handoff. Kill-switch: `PROVIDER_CIRCUIT_V2_ENABLED` (default true; TESTING
default legacy trừ khi env true tường minh).
"""
from __future__ import annotations

import json
import logging
import os
import threading
import time
import uuid
from contextvars import ContextVar
from typing import Any

from django.utils import timezone

logger = logging.getLogger(__name__)

# Ngưỡng mặc định khi config SOC chưa có (hoặc đọc lỗi) — PHẢI khớp
# `VnbrokerDomainConfig` để hai nguồn không lệch nhau.
DEFAULT_CIRCUIT_THRESHOLD = 5
DEFAULT_CIRCUIT_WINDOW_SECONDS = 60
DEFAULT_CIRCUIT_COOLDOWN_SECONDS = 300

# Kí hiệu provider trong DB dạng chữ thường (khớp `normalize_provider_id`).
_PROVIDER_LABELS = {'vci': 'VCI', 'kbs': 'KBS', 'dnse': 'DNSE'}

# --- S2 v2 constants ---
CIRCUIT_PROBE_TTL_SECONDS = 180  # worst case: max_retries=3 => 4 attempts * (connect 10s + read 30s) = 160s + 3*2s retry delay = 166s < 180s (14s margin). Plan §2.5 wins over old claim note EX 30.
CIRCUIT_DB_FLUSH_SECONDS = 60
CIRCUIT_COOLDOWN_MAX_SECONDS_DEFAULT = 3600
AGGREGATE_DOMAIN = '__aggregate__'
DEFAULT_DOMAIN = 'default'

# contextvars probe ownership. Propagates across asyncio Tasks (copied context) but NOT
# automatically to ThreadPoolExecutor worker threads unless caller copies context.
# Contract: acquire_probe() sets token in the calling context; record/release must be called
# in the SAME logical call context (same thread/async task) that acquired. Adapter/tasks call
# acquire -> provider call -> record synchronously in same context, so this is safe.
_probe_token_var: ContextVar[str | None] = ContextVar('circuit_probe_token', default=None)

_redis_client = None
_redis_lock = threading.Lock()

_script_record_sha: str | None = None
_script_acquire_sha: str | None = None
_script_lock = threading.Lock()


def _default_config() -> dict[str, Any]:
    return {
        'timeout': {'connect': 10.0, 'read': 30.0, 'write': 10.0, 'pool': 5.0},
        'max_retries': 3,
        'retry_delay_seconds': 2.0,
        'preferred_provider': 'vci',
        'fallback_providers': ['kbs', 'dnse'],
        'enabled': True,
        'circuit_breaker_threshold': DEFAULT_CIRCUIT_THRESHOLD,
        'circuit_breaker_window_seconds': DEFAULT_CIRCUIT_WINDOW_SECONDS,
        'circuit_breaker_cooldown_seconds': DEFAULT_CIRCUIT_COOLDOWN_SECONDS,
        'requests_per_minute': 60,
        'burst_limit': 10,
        'per_provider_config': {},
    }


def get_soc_vnbroker_config() -> dict[str, Any]:
    """Read SOC config for domain vnbroker. Fallback to defaults on error."""
    try:
        from service_ops.domain_configs.vnbroker import VnbrokerDomainConfig
        from service_ops.models import ServiceConfig
        from service_ops.registry import SOC_DOMAIN_PRIMARY_SERVICE_KEYS

        service_key = SOC_DOMAIN_PRIMARY_SERVICE_KEYS['vnbroker']
        current = ServiceConfig.objects.filter(
            service__service_key=service_key,
            is_current=True,
        ).first()
        if current is None:
            return VnbrokerDomainConfig().to_dict()
        return VnbrokerDomainConfig.from_dict(current.config_payload or {}).to_dict()
    except Exception as exc:
        logger.warning('get_soc_vnbroker_config failed, using defaults: %s', exc)
        return _default_config()


def _get_model():
    from .models import VnbrokerProviderHealth

    return VnbrokerProviderHealth


def _normalize(provider: str | None) -> str:
    return str(provider or '').strip().lower()


def _normalize_domain(domain: str | None) -> str:
    d = str(domain or '').strip().lower()
    return d or DEFAULT_DOMAIN


def _is_testing() -> bool:
    from django.conf import settings

    return bool(getattr(settings, 'TESTING', False))


def _explicit_v2_flag() -> str | None:
    for name in ('PROVIDER_CIRCUIT_V2_ENABLED', 'CIRCUIT_V2_REDIS_ENABLED'):
        val = os.environ.get(name)
        if val is not None:
            return str(val).strip().lower()
    return None


def circuit_v2_enabled() -> bool:
    """Kill-switch. Default true. TESTING default legacy unless explicit true."""
    explicit = _explicit_v2_flag()
    if _is_testing():
        return explicit in ('1', 'true', 'yes', 'on')
    if explicit is None:
        return True
    return explicit in ('1', 'true', 'yes', 'on')


def _key_prefix() -> str:
    try:
        from market_data.provider_budget import _key_prefix as _pb_prefix

        return _pb_prefix()
    except Exception:
        return 'core:1'


def _redis_url() -> str:
    from django.conf import settings

    return str(os.environ.get('REDIS_URL') or getattr(settings, 'REDIS_URL', 'redis://localhost:6379/1'))


def _get_redis_client():
    global _redis_client
    if _redis_client is not None:
        return _redis_client
    with _redis_lock:
        if _redis_client is not None:
            return _redis_client
        import redis  # lazy

        _redis_client = redis.Redis.from_url(
            _redis_url(),
            socket_connect_timeout=2,
            socket_timeout=2,
            decode_responses=True,
        )
        return _redis_client


def _reset_redis_client() -> None:
    global _redis_client, _script_record_sha, _script_acquire_sha
    with _redis_lock:
        _redis_client = None
    with _script_lock:
        _script_record_sha = None
        _script_acquire_sha = None


def _state_key(provider: str, domain: str | None) -> str:
    return f"{_key_prefix()}:circuit:{_normalize(provider)}:{_normalize_domain(domain)}"


def _probe_key(provider: str, domain: str | None) -> str:
    return f"{_key_prefix()}:circuit:probe:{_normalize(provider)}:{_normalize_domain(domain)}"


def _aggregate_key(provider: str) -> str:
    return f"{_key_prefix()}:circuit:{_normalize(provider)}:{AGGREGATE_DOMAIN}"


def _cooldown_max_seconds() -> int:
    try:
        return max(1, int(os.environ.get('CIRCUIT_COOLDOWN_MAX_SECONDS') or CIRCUIT_COOLDOWN_MAX_SECONDS_DEFAULT))
    except Exception:
        return CIRCUIT_COOLDOWN_MAX_SECONDS_DEFAULT


def _cooldown_for_open_count(base: int, open_count: int, max_cd: int) -> int:
    # cooldown = min(max, base * (2 ** min(open_count-1, 6))) for open_count>=1
    n = max(1, int(open_count))
    exp = min(n - 1, 6)
    return min(max_cd, max(1, int(base)) * (2 ** exp))


# --- error classification (AC1, precedence per plan §2.3) ---

_EMPTY_MARKERS = ('empty', 'nodata', 'no data', 'rỗng', 'khong co du lieu')

def classify_provider_error(exc: Any, *, empty: bool = False) -> str:
    """Classify provider error. Precedence follows plan §2.3."""
    if empty or exc is None:
        return 'empty'
    # 1. explicit empty marker on exception
    try:
        name = type(exc).__name__.lower()
    except Exception:
        name = ''
    msg = str(exc or '')
    msg_l = msg.lower()
    if name in ('emptyproviderresult', 'emptyproviderresulterror'):
        return 'empty'
    # 2. rate limited
    try:
        from vnbroker.core.exceptions import RateLimitError as _RLE
    except Exception:
        _RLE = ()
    try:
        from vnbroker.connector.dnse.core.errors import DNSERateLimitError as _DNSERLE
    except Exception:
        _DNSERLE = ()
    if isinstance(exc, _DNSERLE) or isinstance(exc, _RLE) or 'rate limit' in msg_l or 'too many requests' in msg_l:
        return 'rate_limited'
    status = _extract_status(exc)
    if status == 429:
        return 'rate_limited'
    # 3. auth / quota exhausted
    try:
        from vnbroker.core.exceptions import ProviderAuthError as _PAE
    except Exception:
        _PAE = ()
    try:
        from vnbroker.connector.dnse.core.errors import DNSEAuthError as _DNSEAE
    except Exception:
        _DNSEAE = ()
    if isinstance(exc, (_DNSEAE, _PAE)):
        if _is_quota_marker(exc, status):
            return 'quota_exhausted'
        if status == 401:
            return 'auth'
        if status == 403:
            # 403 without quota marker -> auth
            return 'auth'
        # no status but marker says quota
        if _is_quota_marker(exc, status):
            return 'quota_exhausted'
        return 'auth'
    # marker-based auth/quota even if not typed
    if status == 401 and ('oa-401' in msg_l or 'unauthorized' in msg_l or 'auth' in msg_l):
        return 'auth'
    if status == 403 and _is_quota_marker(exc, status):
        return 'quota_exhausted'
    if status == 403 and ('forbidden' in msg_l or 'auth' in msg_l):
        return 'auth'
    # 4. timeout
    try:
        from vnbroker.core.exceptions import TimeoutError as _VTO
    except Exception:
        _VTO = ()
    if isinstance(exc, _VTO) or isinstance(exc, TimeoutError) or 'timeout' in msg_l or 'timed out' in msg_l:
        return 'timeout'
    # 5. transport
    try:
        from vnbroker.connector.dnse.core.errors import DNSEServerError as _DNSESE, DNSETransportError as _DNSETE
    except Exception:
        _DNSESE = _DNSETE = ()
    if isinstance(exc, (_DNSETE, _DNSESE, ConnectionError)):
        return 'transport'
    if status is not None and status >= 500:
        return 'transport'
    if any(k in msg_l for k in ('connection', 'dns', 'ssl', 'socket', 'network', 'remote disconnected')):
        return 'transport'
    # 6. fallback
    return 'transport'


def _extract_status(exc: Any) -> int | None:
    for attr in ('http_status', 'status_code', 'status'):
        try:
            v = getattr(exc, attr, None)
            if v is None:
                continue
            iv = int(v)
            if 100 <= iv <= 599:
                return iv
        except Exception:
            continue
    # try payload dict
    try:
        payload = getattr(exc, 'payload', None)
        if isinstance(payload, dict):
            for k in ('status', 'status_code', 'http_status', 'code'):
                v = payload.get(k)
                if v is None:
                    continue
                iv = int(v)
                if 100 <= iv <= 599:
                    return iv
    except Exception:
        pass
    return None


def _is_quota_marker(exc: Any, status: int | None) -> bool:
    msg = str(exc or '').lower()
    code = str(getattr(exc, 'error_code', '') or '').lower()
    payload = getattr(exc, 'payload', None)
    payload_s = ''
    try:
        if payload is not None:
            payload_s = json.dumps(payload, ensure_ascii=False).lower() if isinstance(payload, (dict, list)) else str(payload).lower()
    except Exception:
        payload_s = str(payload).lower()
    hay = ' '.join([msg, code, payload_s])
    markers = ('quota', 'daily limit', 'limit exceeded', 'oa-401', 'package', 'entitlement', 'not enough', 'exceed')
    return any(m in hay for m in markers)


# --- Lua scripts (S2) ---
# Record/seed script.
# KEYS[1]=state_key, KEYS[2]=aggregate_key, KEYS[3]=probe_key, KEYS[4..]=existing domain state keys
# ARGV: now_ts, outcome(success|failure|empty|error), error_class, error_msg,
#       threshold, base_cooldown, max_cooldown, flush_interval,
#       probe_owned(0/1), probe_token, latency_ms_or_empty,
#       DB seed: state, failures, opened_at, cooldown_until, last_error, last_error_class,
#       total, failed, rate_limited, last_success_at, last_check_at
# Returns JSON: {state, failures, open_count, cooldown_seconds, cooldown_until, transitioned, should_flush, last_db_flush_at, probe_cleared, counted_failure, counted_empty, counted_success}
_LUA_RECORD = r"""
local state_key = KEYS[1]
local agg_key = KEYS[2]
local probe_key = KEYS[3]
local now = tonumber(ARGV[1])
local outcome = tostring(ARGV[2])
local err_class = tostring(ARGV[3] or '')
local err_msg = tostring(ARGV[4] or '')
local threshold = tonumber(ARGV[5])
local base_cd = tonumber(ARGV[6])
local max_cd = tonumber(ARGV[7])
local flush_interval = tonumber(ARGV[8])
local probe_owned = tonumber(ARGV[9]) == 1
local probe_token = tostring(ARGV[10] or '')
local latency_ms = tostring(ARGV[11] or '')

local seed_cooldown_until = ARGV[15]

local function get_or_init()
  if redis.call('EXISTS', state_key) == 0 then
    redis.call('HSET', state_key,
      'state', ARGV[12],
      'failures', ARGV[13],
      'opened_at', ARGV[14],
      'open_count', '0',
      'cooldown_seconds', tostring(base_cd),
      'cooldown_until', seed_cooldown_until,
      'last_error', ARGV[16],
      'last_error_class', ARGV[17],
      -- M1: counters live ONLY in aggregate key; domain counters start at 0 to avoid double count.
      'total_requests', '0',
      'failed_requests', '0',
      'rate_limited_requests', '0',
      'last_success_at', ARGV[21],
      'last_check_at', ARGV[22],
      'last_db_flush_at', tostring(now)
    )
  end
end

-- seed domain state from DB snapshot (args 12-22) if missing
get_or_init()
-- Aggregate counters: if the aggregate key was lost but domain keys remain, rebuild from domain
-- counters (constraint 2) instead of seeding DB (which would drop unflushed domain increments).
-- Formula: total=sum(domain.total), failed=sum(domain.failed), rate_limited=sum(domain.rl),
-- last_success=max, last_check=max, latency=max, state=worst(closed<half_open<open).
if redis.call('EXISTS', agg_key) == 0 then
  if #KEYS > 3 then
    local t_total, t_failed, t_rl = 0, 0, 0
    local lsa, lca, lat, le, lec, le_check = '0', '0', '', '', '', '0'
    local worst = 'closed'
    local rank = {closed=1, half_open=2, open=3}
    for i=4,#KEYS do
      local flat = redis.call('HGETALL', KEYS[i])
      if #flat > 0 then
        local m = {}
        for j=1,#flat,2 do m[flat[j]] = flat[j+1] end
        t_total = t_total + tonumber(m['total_requests'] or '0')
        t_failed = t_failed + tonumber(m['failed_requests'] or '0')
        t_rl = t_rl + tonumber(m['rate_limited_requests'] or '0')
        local s = m['last_success_at'] or ''
        if s ~= '' and tonumber(s) and tonumber(s) > tonumber(lsa) then lsa = s end
        local c = m['last_check_at'] or ''
        if c ~= '' and tonumber(c) and tonumber(c) > tonumber(lca) then lca = c end
        local lm = m['latency_ms'] or ''
        if lm ~= '' and tonumber(lm) and tonumber(lm) > (tonumber(lat) or -1) then lat = lm end
        local e = m['last_error'] or ''
        if e ~= '' and (tonumber(c) or 0) >= tonumber(le_check) then
          le, lec, le_check = e, m['last_error_class'] or '', c
        end
        local st = m['state'] or 'closed'
        if (rank[st] or 1) > (rank[worst] or 1) then worst = st end
      end
    end
    redis.call('HSET', agg_key,
      'state', worst, 'failures', '0', 'opened_at', '', 'open_count', '0',
      'cooldown_seconds', tostring(base_cd), 'cooldown_until', '0',
      'last_error', le, 'last_error_class', lec,
      'total_requests', tostring(t_total), 'failed_requests', tostring(t_failed),
      'rate_limited_requests', tostring(t_rl),
      'last_success_at', lsa, 'last_check_at', lca, 'last_db_flush_at', tostring(now))
    if lat ~= '' then redis.call('HSET', agg_key, 'latency_ms', lat) end
  else
    -- no domain keys yet: seed aggregate counters from DB snapshot (counters only).
    redis.call('HSET', agg_key,
      'state', 'closed', 'failures', '0', 'opened_at', '', 'open_count', '0',
      'cooldown_seconds', tostring(base_cd), 'cooldown_until', '0',
      'last_error', '', 'last_error_class', '',
      'total_requests', ARGV[18], 'failed_requests', ARGV[19], 'rate_limited_requests', ARGV[20],
      'last_success_at', ARGV[21], 'last_check_at', ARGV[22], 'last_db_flush_at', tostring(now))
  end
end

local st = redis.call('HGET', state_key, 'state') or 'closed'
local failures = tonumber(redis.call('HGET', state_key, 'failures') or '0')
local opened_at = redis.call('HGET', state_key, 'opened_at') or ''
local open_count = tonumber(redis.call('HGET', state_key, 'open_count') or '0')
local cooldown_seconds = tonumber(redis.call('HGET', state_key, 'cooldown_seconds') or tostring(base_cd))
local cooldown_until = tonumber(redis.call('HGET', state_key, 'cooldown_until') or '0')
local last_db_flush_at = tonumber(redis.call('HGET', state_key, 'last_db_flush_at') or '0')

local transitioned = 0
local probe_cleared = 0
local counted_failure = 0
local counted_empty = 0
local counted_success = 0

-- probe ownership check for half_open
local is_probe_owner = false
if st == 'half_open' then
  local cur_probe = redis.call('GET', probe_key)
  if probe_owned and probe_token ~= '' and cur_probe and cur_probe == probe_token then
    is_probe_owner = true
  end
end

-- helper to bump aggregate counters (monotonic, exactly-once per call)
local function bump_agg(field, by)
  redis.call('HINCRBY', agg_key, field, by)
end
local function set_agg(field, val)
  redis.call('HSET', agg_key, field, tostring(val))
end

-- Always update last_check_at on domain + agg
redis.call('HSET', state_key, 'last_check_at', tostring(now))
set_agg('last_check_at', tostring(now))

if outcome == 'success' then
  if st == 'half_open' and is_probe_owner then
    -- close circuit
    st = 'closed'
    failures = 0
    open_count = 0
    cooldown_seconds = base_cd
    cooldown_until = 0
    opened_at = ''
    redis.call('HSET', state_key, 'state', st, 'failures', '0', 'open_count', '0', 'cooldown_seconds', tostring(base_cd), 'cooldown_until', '0', 'opened_at', '', 'last_error', '', 'last_error_class', '')
    redis.call('DEL', probe_key)
    probe_cleared = 1
    transitioned = 1
  elseif st == 'half_open' and (not is_probe_owner) then
    -- non-owner success: counters only, no state change
  elseif st == 'closed' then
    failures = 0
    redis.call('HSET', state_key, 'failures', '0', 'last_error', '', 'last_error_class', '')
  else
    -- open success (non-owner): no state change
  end
  redis.call('HSET', state_key, 'total_requests', tonumber(redis.call('HGET', state_key, 'total_requests') or '0') + 1)
  redis.call('HSET', state_key, 'last_success_at', tostring(now))
  bump_agg('total_requests', 1)
  set_agg('last_success_at', tostring(now))
  if latency_ms ~= '' then
    redis.call('HSET', state_key, 'latency_ms', latency_ms)
    -- aggregate latency = max (best-effort; compare numerically)
    local cur_lat = tonumber(redis.call('HGET', agg_key, 'latency_ms') or '0')
    local new_lat = tonumber(latency_ms) or 0
    if new_lat >= cur_lat then set_agg('latency_ms', latency_ms) end
  end
  counted_success = 1

elseif outcome == 'empty' then
  redis.call('HSET', state_key, 'total_requests', tonumber(redis.call('HGET', state_key, 'total_requests') or '0') + 1)
  bump_agg('total_requests', 1)
  if st == 'half_open' and is_probe_owner then
    -- probe owner got empty => close (empty is not a failure) and clear probe
    st = 'closed'
    failures = 0
    open_count = 0
    cooldown_seconds = base_cd
    cooldown_until = 0
    opened_at = ''
    redis.call('HSET', state_key, 'state', st, 'failures', '0', 'open_count', '0', 'cooldown_seconds', tostring(base_cd), 'cooldown_until', '0', 'opened_at', '', 'last_error', '', 'last_error_class', '')
    redis.call('DEL', probe_key)
    probe_cleared = 1
    transitioned = 1
  end
  -- empty never increments failure counters and never opens circuit
  counted_empty = 1

elseif outcome == 'failure' or outcome == 'error' then
  if st == 'half_open' and is_probe_owner then
    -- probe failed => reopen with backoff
    open_count = open_count + 1
    local cd = base_cd
    local exp = open_count - 1
    if exp < 0 then exp = 0 end
    if exp > 6 then exp = 6 end
    cd = base_cd
    for i=1,exp do cd = cd * 2 end
    if cd > max_cd then cd = max_cd end
    cooldown_seconds = cd
    cooldown_until = now + cd
    st = 'open'
    failures = math.max(failures, threshold)
    opened_at = tostring(now)
    redis.call('HSET', state_key, 'state', st, 'failures', tostring(failures), 'open_count', tostring(open_count), 'cooldown_seconds', tostring(cooldown_seconds), 'cooldown_until', tostring(cooldown_until), 'opened_at', opened_at, 'last_error', err_msg, 'last_error_class', err_class)
    redis.call('DEL', probe_key)
    probe_cleared = 1
    transitioned = 1
  elseif st == 'half_open' and (not is_probe_owner) then
    -- non-owner failure: counters only, no state change
  elseif st == 'open' then
    -- already open: counters only, no escalation
    redis.call('HSET', state_key, 'last_error', err_msg, 'last_error_class', err_class)
  else
    -- closed: increment failures
    failures = failures + 1
    redis.call('HSET', state_key, 'failures', tostring(failures), 'last_error', err_msg, 'last_error_class', err_class)
    if failures >= threshold then
      open_count = open_count + 1
      local exp = open_count - 1
      if exp < 0 then exp = 0 end
      if exp > 6 then exp = 6 end
      local cd = base_cd
      for i=1,exp do cd = cd * 2 end
      if cd > max_cd then cd = max_cd end
      cooldown_seconds = cd
      cooldown_until = now + cd
      st = 'open'
      opened_at = tostring(now)
      redis.call('HSET', state_key, 'state', 'open', 'open_count', tostring(open_count), 'cooldown_seconds', tostring(cooldown_seconds), 'cooldown_until', tostring(cooldown_until), 'opened_at', opened_at)
      transitioned = 1
    end
  end
  -- counters (all cases count failure)
  redis.call('HSET', state_key, 'total_requests', tonumber(redis.call('HGET', state_key, 'total_requests') or '0') + 1)
  redis.call('HSET', state_key, 'failed_requests', tonumber(redis.call('HGET', state_key, 'failed_requests') or '0') + 1)
  bump_agg('total_requests', 1)
  bump_agg('failed_requests', 1)
  if err_class == 'rate_limited' then
    redis.call('HSET', state_key, 'rate_limited_requests', tonumber(redis.call('HGET', state_key, 'rate_limited_requests') or '0') + 1)
    bump_agg('rate_limited_requests', 1)
  end
  -- aggregate last_error = latest (by call time)
  set_agg('last_error', err_msg)
  set_agg('last_error_class', err_class)
  counted_failure = 1
end

-- flush decision (traffic-driven). CAS on last_db_flush_at.
local should_flush = 0
if transitioned == 1 then
  should_flush = 1
  redis.call('HSET', state_key, 'last_db_flush_at', tostring(now))
  redis.call('HSET', agg_key, 'last_db_flush_at', tostring(now))
  last_db_flush_at = now
else
  if (now - last_db_flush_at) >= flush_interval then
    should_flush = 1
    redis.call('HSET', state_key, 'last_db_flush_at', tostring(now))
    redis.call('HSET', agg_key, 'last_db_flush_at', tostring(now))
    last_db_flush_at = now
  end
end

return cjson.encode({
  state=st, failures=failures, open_count=open_count,
  cooldown_seconds=cooldown_seconds, cooldown_until=cooldown_until,
  transitioned=transitioned, should_flush=should_flush,
  last_db_flush_at=last_db_flush_at, probe_cleared=probe_cleared,
  counted_failure=counted_failure, counted_empty=counted_empty, counted_success=counted_success
})
"""

# Acquire/seed script. acquire_probe() is the ONLY owner of open->half_open transition.
# KEYS[1]=state_key, KEYS[2]=probe_key
# ARGV: now_ts, base_cooldown, max_cooldown, probe_ttl, token, current_context_token,
#       DB seed: state, failures, opened_at, cooldown_until, last_error, last_error_class,
#       total, failed, rate_limited, last_success_at, last_check_at
# Returns JSON: {acquired(0/1), state, reason}
_LUA_ACQUIRE = r"""
local state_key = KEYS[1]
local probe_key = KEYS[2]
local now = tonumber(ARGV[1])
local base_cd = tonumber(ARGV[2])
local probe_ttl = tonumber(ARGV[4])
local token = tostring(ARGV[5])
local current_token = tostring(ARGV[6] or '')

if redis.call('EXISTS', state_key) == 0 then
  redis.call('HSET', state_key,
    'state', ARGV[7],
    'failures', ARGV[8],
    'opened_at', ARGV[9],
    'open_count', '0',
    'cooldown_seconds', tostring(base_cd),
    'cooldown_until', ARGV[10],
    'last_error', ARGV[11],
    'last_error_class', ARGV[12],
    -- M1: counters live ONLY in aggregate key.
    'total_requests', '0',
    'failed_requests', '0',
    'rate_limited_requests', '0',
    'last_success_at', ARGV[15],
    'last_check_at', ARGV[16],
    'last_db_flush_at', tostring(now)
  )
end

local st = redis.call('HGET', state_key, 'state') or 'closed'
local cooldown_until = tonumber(redis.call('HGET', state_key, 'cooldown_until') or '0')
local cur = redis.call('GET', probe_key)

-- Idempotent acquire: same logical context already owns the probe -> keep its token.
-- (Needed when a task gate acquires and the adapter gate runs nested in the same context.)
if st == 'half_open' and cur and current_token ~= '' and cur == current_token then
  return cjson.encode({acquired=1, state='half_open', reason='already_owner'})
end

if st == 'closed' then
  return cjson.encode({acquired=1, state='closed', reason='closed'})
end

if st == 'open' then
  if now < cooldown_until then
    return cjson.encode({acquired=0, state='open', reason='cooldown'})
  end
  local ok = redis.call('SET', probe_key, token, 'NX', 'EX', probe_ttl)
  if ok then
    redis.call('HSET', state_key, 'state', 'half_open')
    return cjson.encode({acquired=1, state='half_open', reason='acquired'})
  end
  return cjson.encode({acquired=0, state='half_open', reason='probe_busy'})
end

-- half_open
if cur then
  return cjson.encode({acquired=0, state='half_open', reason='probe_busy'})
end
-- probe key missing (expired/crashed owner) -> try acquire
local ok = redis.call('SET', probe_key, token, 'NX', 'EX', probe_ttl)
if ok then
  redis.call('HSET', state_key, 'state', 'half_open')
  return cjson.encode({acquired=1, state='half_open', reason='reacquired'})
end
return cjson.encode({acquired=0, state='half_open', reason='probe_busy'})
"""


def _eval_lua(script: str, sha_attr: str, keys: list[str], args: list[str]):
    r = _get_redis_client()
    sha = globals().get(sha_attr)
    if sha:
        try:
            return r.evalsha(sha, len(keys), *keys, *args)
        except Exception as exc:
            if 'NOSCRIPT' not in str(exc).upper():
                raise
    with _script_lock:
        sha = globals().get(sha_attr)
        if not sha:
            sha = r.script_load(script)
            globals()[sha_attr] = sha
    try:
        return r.evalsha(sha, len(keys), *keys, *args)
    except Exception as exc:
        if 'NOSCRIPT' in str(exc).upper():
            sha = r.script_load(script)
            with _script_lock:
                globals()[sha_attr] = sha
            return r.evalsha(sha, len(keys), *keys, *args)
        raise


def _db_row_snapshot(provider: str) -> dict[str, Any]:
    """Read DB row for seeding. Returns defaults when missing."""
    row = None
    try:
        row = _get_model().objects.filter(provider=_normalize(provider)).first()
    except Exception:
        row = None
    if row is None:
        return {
            'state': 'closed', 'failures': '0', 'opened_at': '',
            'open_count': '0', 'cooldown_seconds': str(DEFAULT_CIRCUIT_COOLDOWN_SECONDS),
            'cooldown_until': '0', 'last_error': '', 'last_error_class': '',
            'total_requests': '0', 'failed_requests': '0', 'rate_limited_requests': '0',
            'last_success_at': '', 'last_check_at': '',
        }
    # Seed state from DB row. DB has no open_count/cooldown fields -> open_count=0, cooldown=base.
    state = str(getattr(row, 'circuit_state', 'closed') or 'closed')
    failures = str(int(getattr(row, 'consecutive_failures', 0) or 0))
    opened_at = ''
    try:
        if row.circuit_opened_at:
            opened_at = str(row.circuit_opened_at.timestamp())
    except Exception:
        opened_at = ''
    last_error = str(getattr(row, 'last_error', '') or '')[:500]
    # derive error class best-effort from stored error
    last_error_class = ''
    total = str(int(getattr(row, 'total_requests', 0) or 0))
    failed = str(int(getattr(row, 'failed_requests', 0) or 0))
    rate_limited = str(int(getattr(row, 'rate_limited_requests', 0) or 0))
    last_success_at = ''
    last_check_at = ''
    try:
        if row.last_success_at:
            last_success_at = str(row.last_success_at.timestamp())
    except Exception:
        pass
    try:
        if row.last_check_at:
            last_check_at = str(row.last_check_at.timestamp())
    except Exception:
        pass
    return {
        'state': state, 'failures': failures, 'opened_at': opened_at,
        'open_count': '0', 'cooldown_seconds': str(DEFAULT_CIRCUIT_COOLDOWN_SECONDS),
        'cooldown_until': '0', 'last_error': last_error, 'last_error_class': last_error_class,
        'total_requests': total, 'failed_requests': failed, 'rate_limited_requests': rate_limited,
        'last_success_at': last_success_at, 'last_check_at': last_check_at,
    }


def _seed_cooldown_until(snap: dict[str, Any], base_cd: int) -> str:
    """M2: anchor seeded cooldown at opened_at+base (not now+base) so a DB OPEN row is
    not blocked longer than the real cooldown."""
    if str(snap.get('state') or '') not in ('open', 'half_open'):
        return '0'
    try:
        if snap.get('opened_at'):
            return str(float(snap['opened_at']) + float(base_cd))
    except Exception:
        pass
    return str(time.time() + float(base_cd))


def _seed_args(provider: str, domain: str | None, base_cd: int) -> list[str]:
    """DB seed block shared by record/acquire/seed-only Lua (11 fields).

    M1: counters are seeded ONLY into the aggregate key by the record script; the domain
    state key always starts counters at 0 (the Lua writes 0 for KEYS[1]).
    """
    snap = _db_row_snapshot(provider)
    return [
        snap['state'], snap['failures'], snap['opened_at'], _seed_cooldown_until(snap, base_cd),
        snap['last_error'], snap['last_error_class'],
        snap['total_requests'], snap['failed_requests'], snap['rate_limited_requests'],
        snap['last_success_at'], snap['last_check_at'],
    ]


def _domain_state_keys(client, provider: str) -> list[str]:
    """All per-domain state keys for a provider (excludes aggregate + probe keys)."""
    prefix = f"{_key_prefix()}:circuit:{_normalize(provider)}:"
    out: list[str] = []
    try:
        for key in client.scan_iter(match=f"{prefix}*"):
            if key.startswith(f"{prefix}probe:") or key == f"{prefix}{AGGREGATE_DOMAIN}":
                continue
            out.append(key)
    except Exception:
        return []
    return out


def _ts_num(v: Any) -> float:
    """Numeric compare for epoch timestamps stored as strings ('10' > '9' lexicographically fails)."""
    try:
        return float(v or 0)
    except Exception:
        return 0.0


def _lua_json(raw: Any) -> dict[str, Any]:
    if isinstance(raw, bytes):
        raw = raw.decode('utf-8')
    if isinstance(raw, str):
        try:
            return json.loads(raw)
        except Exception:
            return {}
    if isinstance(raw, dict):
        return raw
    return {}


def _set_probe_token(token: str | None) -> None:
    _probe_token_var.set(token)


def is_probe_owner() -> bool:
    return bool(_probe_token_var.get())


_DB_FLUSH_FIELDS = [
    'total_requests', 'failed_requests', 'rate_limited_requests', 'consecutive_failures',
    'circuit_state', 'circuit_opened_at', 'last_success_at', 'last_check_at', 'last_error',
    'latency_ms', 'status', 'updated_at',
]


def _db_flush(provider: str, domain: str | None, payload: dict[str, Any]) -> None:
    """Flush counters/state to DB. Monotonic counters via max().

    M3: row lock (select_for_update) + update_fields so a concurrent transition is not
    overwritten by a stale full-row save.
    """
    model = _get_model()
    key = _normalize(provider)
    now = timezone.now()
    state = str(payload.get('state') or 'closed')
    try:
        from django.db import transaction
        with transaction.atomic():
            row = model.objects.select_for_update().filter(provider=key).first()
            created = row is None
            if created:
                row = model(provider=key, label=_PROVIDER_LABELS.get(key, key.upper()))
            # Monotonic counters: never decrease
            row.total_requests = max(int(row.total_requests or 0), int(payload.get('total_requests') or 0))
            row.failed_requests = max(int(row.failed_requests or 0), int(payload.get('failed_requests') or 0))
            row.rate_limited_requests = max(int(row.rate_limited_requests or 0), int(payload.get('rate_limited_requests') or 0))
            # failures reflect current consecutive (gauge) - max across domains from payload
            row.consecutive_failures = int(payload.get('failures') or 0)
            # state
            row.circuit_state = state
            if state == model.CircuitStateChoices.OPEN:
                opened = payload.get('opened_at')
                if opened:
                    try:
                        from datetime import datetime, timezone as dt_tz
                        row.circuit_opened_at = datetime.fromtimestamp(float(opened), tz=dt_tz.utc)
                    except Exception:
                        row.circuit_opened_at = row.circuit_opened_at or now
                else:
                    row.circuit_opened_at = row.circuit_opened_at or now
            elif state == model.CircuitStateChoices.CLOSED:
                row.circuit_opened_at = None
            # HALF_OPEN keeps opened_at
            # timestamps
            last_success_at = payload.get('last_success_at')
            if last_success_at:
                try:
                    from datetime import datetime, timezone as dt_tz
                    ts = datetime.fromtimestamp(float(last_success_at), tz=dt_tz.utc)
                    if row.last_success_at is None or ts >= row.last_success_at:
                        row.last_success_at = ts
                except Exception:
                    pass
            last_check_at = payload.get('last_check_at')
            if last_check_at:
                try:
                    from datetime import datetime, timezone as dt_tz
                    ts = datetime.fromtimestamp(float(last_check_at), tz=dt_tz.utc)
                    if row.last_check_at is None or ts >= row.last_check_at:
                        row.last_check_at = ts
                except Exception:
                    pass
            else:
                row.last_check_at = now
            if payload.get('last_error'):
                row.last_error = str(payload.get('last_error') or '')[:500]
            elif state == model.CircuitStateChoices.CLOSED and int(payload.get('failures') or 0) == 0:
                row.last_error = ''
            if payload.get('latency_ms') is not None:
                try:
                    row.latency_ms = round(float(payload.get('latency_ms')), 2)
                except Exception:
                    pass
            row.status = _derive_status(row.consecutive_failures, row.circuit_state, row.total_requests)
            if created:
                row.save()
            else:
                row.save(update_fields=_DB_FLUSH_FIELDS)
    except Exception as exc:
        logger.warning('circuit DB flush failed provider=%s domain=%s: %s', key, _normalize_domain(domain), exc)


def _collect_flush_payload(client, provider: str, domain: str | None) -> dict[str, Any]:
    """Collect payload from aggregate + domain keys for DB flush.

    Counters come from the aggregate key (rebuilt from domain keys if lost). State/failures
    are aggregated worst/max across domains (plan §2.11), not just the current domain.
    """
    agg = _aggregate_key(provider)
    data: dict[str, Any] = {}
    try:
        data = client.hgetall(agg) or {}
    except Exception:
        data = {}
    if not data:
        data = _rebuild_aggregate(client, provider)
    domains = _v2_domain_states(provider)
    worst = 'closed'
    failures_max = 0
    opened_at = ''
    for d in domains.values():
        worst = _worse_state(worst, str(d.get('state') or 'closed'))
        try:
            failures_max = max(failures_max, int(float(d.get('failures') or 0)))
        except Exception:
            pass
        try:
            oa = str(d.get('opened_at') or '')
            if oa and float(oa) > float(opened_at or 0):
                opened_at = oa
        except Exception:
            pass
    return {
        'state': worst,
        'failures': failures_max,
        'opened_at': opened_at or data.get('opened_at') or '',
        'total_requests': data.get('total_requests') or 0,
        'failed_requests': data.get('failed_requests') or 0,
        'rate_limited_requests': data.get('rate_limited_requests') or 0,
        'last_success_at': data.get('last_success_at') or '',
        'last_check_at': data.get('last_check_at') or '',
        'last_error': data.get('last_error') or '',
        'latency_ms': data.get('latency_ms'),
    }


def _rebuild_aggregate(client, provider: str) -> dict[str, Any]:
    """Rebuild aggregate counters from domain keys when aggregate key missing but domain keys exist.
    Formula (deterministic):
      total_requests = sum(domain.total_requests)
      failed_requests = sum(domain.failed_requests)
      rate_limited_requests = sum(domain.rate_limited_requests)
      last_success_at = max(domain.last_success_at)
      last_check_at = max(domain.last_check_at)
      latency_ms = max(domain.latency_ms)
      last_error/last_error_class = from domain with latest last_check_at among those with non-empty last_error
      state = worst(closed<half_open<open) across domains
    """
    prefix = f"{_key_prefix()}:circuit:{_normalize(provider)}:"
    agg = _aggregate_key(provider)
    totals = {'total_requests': 0, 'failed_requests': 0, 'rate_limited_requests': 0}
    last_success_at = ''
    last_check_at = ''
    latency_ms = ''
    last_error = ''
    last_error_class = ''
    last_error_check = ''
    worst = 'closed'
    found = False
    try:
        for key in client.scan_iter(match=f"{prefix}*"):
            if key == agg or key.startswith(f"{prefix}probe:"):
                continue
            # only domain state keys (prefix:domain)
            found = True
            d = client.hgetall(key) or {}
            for k in totals:
                try:
                    totals[k] += int(d.get(k) or 0)
                except Exception:
                    pass
            lsa = str(d.get('last_success_at') or '')
            if _ts_num(lsa) > _ts_num(last_success_at):
                last_success_at = lsa
            lca = str(d.get('last_check_at') or '')
            if _ts_num(lca) > _ts_num(last_check_at):
                last_check_at = lca
            lm = str(d.get('latency_ms') or '')
            try:
                if lm and float(lm) >= float(latency_ms or 0):
                    latency_ms = lm
            except Exception:
                pass
            le = str(d.get('last_error') or '')
            if le and (not last_error_check or _ts_num(lca) >= _ts_num(last_error_check)):
                last_error = le
                last_error_class = str(d.get('last_error_class') or '')
                last_error_check = lca
            worst = _worse_state(worst, str(d.get('state') or 'closed'))
    except Exception:
        return {}
    if not found:
        return {}
    data = {
        'state': worst,
        'failures': '0',
        'opened_at': '',
        'open_count': '0',
        'total_requests': str(totals['total_requests']),
        'failed_requests': str(totals['failed_requests']),
        'rate_limited_requests': str(totals['rate_limited_requests']),
        'last_success_at': last_success_at,
        'last_check_at': last_check_at,
        'last_error': last_error,
        'last_error_class': last_error_class,
        'latency_ms': latency_ms,
        'last_db_flush_at': '0',
    }
    try:
        client.hset(agg, mapping=data)
    except Exception:
        pass
    return data


def _state_rank(state: str | None) -> int:
    s = str(state or 'closed').lower()
    if s == 'open':
        return 3
    if s == 'half_open':
        return 2
    return 1


def _worse_state(a: str, b: str) -> str:
    return a if _state_rank(a) >= _state_rank(b) else b


def _now_ts() -> float:
    return time.time()


def _log_fallback(provider: str, domain: str | None, action: str, exc: Exception) -> None:
    logger.warning('CIRCUIT_REDIS_FALLBACK provider=%s domain=%s action=%s err=%s', _normalize(provider), _normalize_domain(domain), action, exc)


def acquire_probe(provider: str, domain: str | None = None) -> bool:
    """Acquire probe/permission to call provider.

    - closed -> True (probe_owned False)
    - open & cooldown not elapsed -> False
    - open & cooldown elapsed -> atomic transition to half_open + probe token, True (probe_owned True)
    - half_open & probe owned by other -> False
    - half_open & probe missing -> reacquire

    This is the ONLY owner of open->half_open transition (constraint 1).
    Sets contextvar probe token only when a half_open probe is acquired.
    """
    domain = _normalize_domain(domain)
    if not circuit_v2_enabled():
        # legacy: no probe concept; allow unless circuit open
        _set_probe_token(None)
        return not _legacy_is_circuit_open(provider)
    try:
        client = _get_redis_client()
        cfg = get_soc_vnbroker_config()
        base_cd = int(cfg.get('circuit_breaker_cooldown_seconds') or DEFAULT_CIRCUIT_COOLDOWN_SECONDS)
        max_cd = _cooldown_max_seconds()
        token = uuid.uuid4().hex
        current_token = _probe_token_var.get() or ''
        seed = _seed_args(provider, domain, base_cd)
        raw = _eval_lua(
            _LUA_ACQUIRE,
            '_script_acquire_sha',
            [_state_key(provider, domain), _probe_key(provider, domain)],
            [str(_now_ts()), str(base_cd), str(max_cd), str(CIRCUIT_PROBE_TTL_SECONDS), token, current_token, *seed],
        )
        res = _lua_json(raw)
        acquired = bool(int(res.get('acquired') or 0))
        state = str(res.get('state') or '')
        reason = str(res.get('reason') or '')
        if acquired and state == 'half_open':
            if reason != 'already_owner':
                _set_probe_token(token)
            # already_owner: giữ token của context hiện tại (nested gate cùng context).
        else:
            _set_probe_token(None)
        return acquired
    except Exception as exc:
        _log_fallback(provider, domain, 'acquire_probe', exc)
        _set_probe_token(None)
        try:
            return not _legacy_is_circuit_open(provider)
        except Exception:
            return True


_LUA_RELEASE = r"""
if redis.call('GET', KEYS[1]) == ARGV[1] then
  return redis.call('DEL', KEYS[1])
end
return 0
"""


def release_probe(provider: str, domain: str | None = None) -> None:
    """Release probe key if owned (atomic compare-and-delete). Safe when not owner."""
    domain = _normalize_domain(domain)
    token = _probe_token_var.get()
    if not token:
        return
    if not circuit_v2_enabled():
        _set_probe_token(None)
        return
    try:
        client = _get_redis_client()
        client.eval(_LUA_RELEASE, 1, _probe_key(provider, domain), token)
    except Exception:
        pass
    finally:
        _set_probe_token(None)


def is_circuit_open(provider: str, domain: str | None = None) -> bool:
    """Read-only circuit filter.

    v2: seeds state on miss (no transition). Returns True when open or half_open.
    Does NOT acquire probe and does NOT transition open->half_open (acquire_probe owns that).
    Legacy mode: original behavior.
    """
    if not circuit_v2_enabled():
        return _legacy_is_circuit_open(provider)
    domain = _normalize_domain(domain)
    try:
        client = _get_redis_client()
        sk = _state_key(provider, domain)
        data = client.hgetall(sk)
        if not data:
            # read-through seed (atomic, no transition) - use acquire script? no, acquire may transition.
            # Do a simple seed via HSETNX pattern in Lua.
            _seed_state_only(provider, domain)
            data = client.hgetall(sk) or {}
        state = str((data or {}).get('state') or 'closed')
        if state == 'closed':
            return False
        if state == 'open':
            # do not transition; just report open. Caller must use acquire_probe to transition.
            return True
        if state == 'half_open':
            return True
        return False
    except Exception as exc:
        _log_fallback(provider, domain, 'is_circuit_open', exc)
        try:
            return _legacy_is_circuit_open(provider)
        except Exception:
            return False


_LUA_SEED_ONLY = r"""
local state_key = KEYS[1]
local now = tonumber(ARGV[1])
if redis.call('EXISTS', state_key) == 1 then return 0 end
redis.call('HSET', state_key,
  'state', ARGV[3], 'failures', ARGV[4], 'opened_at', ARGV[5], 'open_count', '0',
  'cooldown_seconds', ARGV[2], 'cooldown_until', ARGV[6], 'last_error', ARGV[7], 'last_error_class', ARGV[8],
  'total_requests', '0', 'failed_requests', '0', 'rate_limited_requests', '0',
  'last_success_at', ARGV[12], 'last_check_at', ARGV[13], 'last_db_flush_at', tostring(now))
return 1
"""


def _seed_state_only(provider: str, domain: str | None) -> None:
    cfg = get_soc_vnbroker_config()
    base_cd = int(cfg.get('circuit_breaker_cooldown_seconds') or DEFAULT_CIRCUIT_COOLDOWN_SECONDS)
    seed = _seed_args(provider, domain, base_cd)
    try:
        client = _get_redis_client()
        client.eval(_LUA_SEED_ONLY, 1, _state_key(provider, domain), str(_now_ts()), str(base_cd), *seed)
    except Exception:
        # best-effort: non-atomic fallback
        try:
            client = _get_redis_client()
            sk = _state_key(provider, domain)
            if not client.exists(sk):
                mapping = {
                    'state': seed[0], 'failures': seed[1], 'opened_at': seed[2], 'open_count': '0',
                    'cooldown_seconds': str(base_cd), 'cooldown_until': seed[3], 'last_error': seed[4], 'last_error_class': seed[5],
                    'total_requests': '0', 'failed_requests': '0', 'rate_limited_requests': '0',
                    'last_success_at': seed[9], 'last_check_at': seed[10], 'last_db_flush_at': str(_now_ts()),
                }
                client.hset(sk, mapping=mapping)
        except Exception:
            pass


def record_provider_outcome(
    provider: str,
    domain: str | None = None,
    outcome: str = 'success',
    *,
    error: str | None = None,
    rate_limited: bool = False,
    error_class: str | None = None,
    latency_ms: float | None = None,
    probe_owned: bool = False,
    empty: bool = False,
) -> dict[str, Any]:
    """Record one provider outcome (v2). Exactly-once aggregate increment per call.

    probe_owned: caller claims to own the half_open probe. We verify token match in Lua.
    For CLOSED state probe_owned is meaningless (ignored for state transition, but no token exists).
    """
    domain = _normalize_domain(domain)
    if not circuit_v2_enabled():
        # legacy path
        if outcome == 'success':
            _legacy_record_provider_success(provider, latency_ms=latency_ms)
        elif outcome == 'empty':
            # legacy: empty was not recorded as failure (intraday) but some sites did; preserve old behavior by no-op here
            # but callers that used record_provider_failure for empty should stop in v2; in legacy mode keep existing call sites as-is
            pass
        else:
            _legacy_record_provider_failure(provider, error=error or '', rate_limited=rate_limited)
        return {'state': 'legacy'}

    norm_outcome = str(outcome or 'success').strip().lower()
    if empty:
        norm_outcome = 'empty'
    if norm_outcome not in ('success', 'failure', 'empty', 'error'):
        norm_outcome = 'failure'

    # classify
    if norm_outcome in ('failure', 'error'):
        if not error_class:
            # best-effort classify from error string
            err_obj = Exception(str(error or ''))
            if rate_limited:
                error_class = 'rate_limited'
            else:
                error_class = classify_provider_error(err_obj, empty=False)
        # normalize legacy rate_limited flag
        if rate_limited and error_class not in ('rate_limited', 'quota_exhausted'):
            error_class = 'rate_limited'
    elif norm_outcome == 'empty':
        error_class = 'empty'
    else:
        error_class = ''

    # probe token
    token = _probe_token_var.get() or ''
    # only meaningful in half_open; Lua enforces by checking state+token match
    owned_flag = 1 if (probe_owned and token) else 0

    try:
        client = _get_redis_client()
        cfg = get_soc_vnbroker_config()
        base_cd = int(cfg.get('circuit_breaker_cooldown_seconds') or DEFAULT_CIRCUIT_COOLDOWN_SECONDS)
        threshold = int(cfg.get('circuit_breaker_threshold') or DEFAULT_CIRCUIT_THRESHOLD)
        max_cd = _cooldown_max_seconds()
        seed = _seed_args(provider, domain, base_cd)
        keys = [_state_key(provider, domain), _aggregate_key(provider), _probe_key(provider, domain)]
        # Constraint 2: rebuild aggregate from remaining domain keys when it was lost.
        # Only scan on the rare miss path so the hot path stays a single EVAL.
        if not client.exists(keys[1]):
            keys.extend(_domain_state_keys(client, provider))
        raw = _eval_lua(
            _LUA_RECORD,
            '_script_record_sha',
            keys,
            [
                str(_now_ts()),
                norm_outcome,
                str(error_class or ''),
                str(error or '')[:500],
                str(max(1, threshold)),
                str(max(1, base_cd)),
                str(max_cd),
                str(CIRCUIT_DB_FLUSH_SECONDS),
                str(owned_flag),
                token,
                '' if latency_ms is None else str(float(latency_ms)),
                *seed,
            ],
        )
        res = _lua_json(raw)
        # clear local probe token if Lua cleared it (probe owner outcome)
        if int(res.get('probe_cleared') or 0) == 1:
            _set_probe_token(None)
        # DB flush (only on transition or interval)
        if int(res.get('should_flush') or 0) == 1:
            try:
                payload = _collect_flush_payload(client, provider, domain)
                # ensure latency included
                if latency_ms is not None and payload.get('latency_ms') is None:
                    payload['latency_ms'] = latency_ms
                _db_flush(provider, domain, payload)
            except Exception as exc:
                logger.warning('circuit db flush error provider=%s domain=%s: %s', _normalize(provider), domain, exc)
        return res
    except Exception as exc:
        _log_fallback(provider, domain, 'record_provider_outcome', exc)
        # fallback legacy
        try:
            if norm_outcome == 'success':
                _legacy_record_provider_success(provider, latency_ms=latency_ms)
            elif norm_outcome == 'empty':
                pass
            else:
                _legacy_record_provider_failure(provider, error=error or '', rate_limited=(error_class == 'rate_limited'))
        except Exception:
            pass
        return {'state': 'fallback_legacy'}


def record_provider_success(provider: str, latency_ms: float | None = None, *, domain: str | None = None, error_class: str | None = None, probe_owned: bool = False) -> None:
    """Record one successful provider call (compat + v2)."""
    record_provider_outcome(provider, domain=domain, outcome='success', latency_ms=latency_ms, error_class=error_class, probe_owned=probe_owned)


def record_provider_failure(
    provider: str,
    error: str = '',
    rate_limited: bool = False,
    *,
    domain: str | None = None,
    error_class: str | None = None,
    probe_owned: bool = False,
) -> None:
    """Record one failed provider call (compat + v2)."""
    record_provider_outcome(provider, domain=domain, outcome='failure', error=error, rate_limited=rate_limited, error_class=error_class, probe_owned=probe_owned)


# --- legacy path (kill-switch / redis fallback) ---

def _derive_status(consecutive_failures: int, circuit_state: str, total_requests: int) -> str:
    model = _get_model()
    choices = model.StatusChoices
    if circuit_state == model.CircuitStateChoices.OPEN:
        return choices.UNHEALTHY
    if consecutive_failures > 0:
        return choices.DEGRADED
    if total_requests > 0:
        return choices.HEALTHY
    return choices.UNKNOWN


def _legacy_record_provider_success(provider: str, latency_ms: float | None = None) -> None:
    model = _get_model()
    key = _normalize(provider)
    now = timezone.now()
    row = model.objects.filter(provider=key).first()
    if row is None:
        row = model(provider=key, label=_PROVIDER_LABELS.get(key, key.upper()))
    row.total_requests = row.total_requests + 1
    row.consecutive_failures = 0
    row.circuit_state = model.CircuitStateChoices.CLOSED
    row.circuit_opened_at = None
    row.last_success_at = now
    row.last_check_at = now
    row.last_error = ''
    if latency_ms is not None:
        row.latency_ms = round(float(latency_ms), 2)
    row.status = _derive_status(0, model.CircuitStateChoices.CLOSED, row.total_requests)
    row.save()


def _legacy_record_provider_failure(provider: str, error: str = '', rate_limited: bool = False) -> None:
    model = _get_model()
    key = _normalize(provider)
    now = timezone.now()
    config = get_soc_vnbroker_config()
    threshold = int(config.get('circuit_breaker_threshold') or DEFAULT_CIRCUIT_THRESHOLD)
    row = model.objects.filter(provider=key).first()
    if row is None:
        row = model(provider=key, label=_PROVIDER_LABELS.get(key, key.upper()))
    row.total_requests = row.total_requests + 1
    row.failed_requests = row.failed_requests + 1
    if rate_limited:
        row.rate_limited_requests = row.rate_limited_requests + 1
    row.consecutive_failures = row.consecutive_failures + 1
    row.last_check_at = now
    row.last_error = str(error or '')[:500]
    if row.consecutive_failures >= max(1, threshold):
        was_open = row.circuit_state == model.CircuitStateChoices.OPEN
        was_half_open = row.circuit_state == model.CircuitStateChoices.HALF_OPEN
        row.circuit_state = model.CircuitStateChoices.OPEN
        if (not was_open) or was_half_open or row.circuit_opened_at is None:
            row.circuit_opened_at = now
    else:
        row.circuit_state = model.CircuitStateChoices.CLOSED
    row.status = _derive_status(row.consecutive_failures, row.circuit_state, row.total_requests)
    row.save()


def _legacy_is_circuit_open(provider: str) -> bool:
    model = _get_model()
    row = get_provider_health(provider)
    if row is None:
        return False
    if row.circuit_state != model.CircuitStateChoices.OPEN:
        return False
    config = get_soc_vnbroker_config()
    cooldown = int(config.get('circuit_breaker_cooldown_seconds') or DEFAULT_CIRCUIT_COOLDOWN_SECONDS)
    opened_at = row.circuit_opened_at
    if opened_at is None:
        return True
    elapsed = (timezone.now() - opened_at).total_seconds()
    if elapsed >= max(1, cooldown):
        row.circuit_state = model.CircuitStateChoices.HALF_OPEN
        row.save(update_fields=['circuit_state', 'updated_at'])
        return False
    return True


def get_provider_health(provider: str):
    """Trả về dạng health của provider (hoặc None nếu chưa có lần gọi nào)."""
    model = _get_model()
    return model.objects.filter(provider=_normalize(provider)).first()


def list_provider_health():
    """Trả về tất cả dạng health đã ghi (mới nhất trước)."""
    model = _get_model()
    return list(model.objects.all().order_by('provider'))


def _v2_domain_states(provider: str) -> dict[str, dict[str, Any]]:
    """Read per-domain state from Redis for a provider. Returns {domain: {...}}."""
    out: dict[str, dict[str, Any]] = {}
    try:
        client = _get_redis_client()
        prefix = f"{_key_prefix()}:circuit:{_normalize(provider)}:"
        agg = _aggregate_key(provider)
        for key in client.scan_iter(match=f"{prefix}*"):
            if key == agg or key.startswith(f"{prefix}probe:"):
                continue
            domain = key[len(prefix):]
            if not domain or domain == AGGREGATE_DOMAIN:
                continue
            d = client.hgetall(key) or {}
            if d:
                out[domain] = d
    except Exception:
        return out
    return out


def _v2_aggregate_snapshot(provider: str) -> dict[str, Any]:
    """Aggregate view for one provider (v2)."""
    domains = _v2_domain_states(provider)
    if not domains:
        # try seed from DB into default domain? no side effect desired for snapshot (plan says read-only)
        # fallback: rebuild from aggregate key if exists
        try:
            client = _get_redis_client()
            agg = client.hgetall(_aggregate_key(provider)) or {}
            if agg:
                return {
                    'state': str(agg.get('state') or 'closed'),
                    'failures': int(float(agg.get('failures') or 0)),
                    'open_count': int(float(agg.get('open_count') or 0)),
                    'total_requests': int(float(agg.get('total_requests') or 0)),
                    'failed_requests': int(float(agg.get('failed_requests') or 0)),
                    'rate_limited_requests': int(float(agg.get('rate_limited_requests') or 0)),
                    'latency_ms': _to_float_or_none(agg.get('latency_ms')),
                    'last_success_at': agg.get('last_success_at') or '',
                    'last_check_at': agg.get('last_check_at') or '',
                    'last_error': agg.get('last_error') or '',
                    'last_error_class': agg.get('last_error_class') or '',
                    'domains': {},
                }
        except Exception:
            pass
        return {}
    worst = 'closed'
    failures_max = 0
    total = 0
    failed = 0
    rate_limited = 0
    latency_max = None
    last_success_at = ''
    last_check_at = ''
    last_error = ''
    last_error_class = ''
    last_error_check = ''
    domains_out: dict[str, Any] = {}
    for dom, d in domains.items():
        st = str(d.get('state') or 'closed')
        worst = _worse_state(worst, st)
        f = int(float(d.get('failures') or 0))
        failures_max = max(failures_max, f)
        total += int(float(d.get('total_requests') or 0))
        failed += int(float(d.get('failed_requests') or 0))
        rate_limited += int(float(d.get('rate_limited_requests') or 0))
        lm = _to_float_or_none(d.get('latency_ms'))
        if lm is not None and (latency_max is None or lm >= latency_max):
            latency_max = lm
        lsa = str(d.get('last_success_at') or '')
        if _ts_num(lsa) > _ts_num(last_success_at):
            last_success_at = lsa
        lca = str(d.get('last_check_at') or '')
        if _ts_num(lca) > _ts_num(last_check_at):
            last_check_at = lca
        le = str(d.get('last_error') or '')
        if le and (not last_error_check or _ts_num(lca) >= _ts_num(last_error_check)):
            last_error = le
            last_error_class = str(d.get('last_error_class') or '')
            last_error_check = lca
        domains_out[dom] = {
            'state': st,
            'failures': f,
            'cooldown_until': d.get('cooldown_until') or '0',
            'last_error_class': d.get('last_error_class') or '',
        }
    agg_data: dict[str, Any] = {}
    try:
        agg_data = _get_redis_client().hgetall(_aggregate_key(provider)) or {}
    except Exception:
        agg_data = {}

    def _pick_int(field: str, fallback: int) -> int:
        v = agg_data.get(field)
        if v is None:
            return fallback
        try:
            return int(float(v))
        except Exception:
            return fallback

    return {
        'state': worst,
        'failures': failures_max,
        'open_count': 0,
        # Counters: aggregate key is authoritative (seeded from DB, HINCRBY per outcome);
        # domain counters are diagnostics only (M1). Fallback to domain sums if agg missing.
        'total_requests': _pick_int('total_requests', total),
        'failed_requests': _pick_int('failed_requests', failed),
        'rate_limited_requests': _pick_int('rate_limited_requests', rate_limited),
        'latency_ms': _to_float_or_none(agg_data.get('latency_ms')) if agg_data.get('latency_ms') is not None else latency_max,
        'last_success_at': agg_data.get('last_success_at') or last_success_at,
        'last_check_at': agg_data.get('last_check_at') or last_check_at,
        'last_error': last_error,
        'last_error_class': last_error_class,
        'domains': domains_out,
    }


def _to_float_or_none(v: Any) -> float | None:
    try:
        if v is None or v == '':
            return None
        return float(v)
    except Exception:
        return None


def _ts_to_iso(v: Any) -> str | None:
    try:
        if v is None or v == '' or v == '0':
            return None
        from datetime import datetime, timezone as dt_tz

        return datetime.fromtimestamp(float(v), tz=dt_tz.utc).isoformat()
    except Exception:
        return None


def get_circuit_snapshot() -> dict[str, Any]:
    """Snapshot circuit breaker for console."""
    config = get_soc_vnbroker_config()
    threshold = int(config.get('circuit_breaker_threshold') or DEFAULT_CIRCUIT_THRESHOLD)
    window = int(config.get('circuit_breaker_window_seconds') or DEFAULT_CIRCUIT_WINDOW_SECONDS)
    cooldown = int(config.get('circuit_breaker_cooldown_seconds') or DEFAULT_CIRCUIT_COOLDOWN_SECONDS)

    if circuit_v2_enabled():
        try:
            providers = {}
            # discover providers from Redis keys
            client = _get_redis_client()
            prefix = f"{_key_prefix()}:circuit:"
            provs = set()
            for key in client.scan_iter(match=f"{prefix}*"):
                rest = key[len(prefix):]
                if rest.startswith('probe:'):
                    rest = rest[len('probe:'):]
                prov = rest.split(':', 1)[0]
                if prov and prov != AGGREGATE_DOMAIN:
                    provs.add(prov)
            per_provider: dict[str, dict[str, Any]] = {}
            failures = 0
            open_providers: list[str] = []
            any_data = False
            for prov in sorted(provs):
                agg = _v2_aggregate_snapshot(prov)
                if not agg:
                    continue
                any_data = True
                st = str(agg.get('state') or 'closed')
                f = int(agg.get('failures') or 0)
                per_provider[prov] = {'status': st, 'failures': f, 'domains': agg.get('domains') or {}}
                failures = max(failures, f)
                if st == 'open':
                    open_providers.append(prov)
            if any_data:
                return {
                    'source': 'runtime',
                    'circuit_breaker': {
                        'status': 'open' if open_providers else 'closed',
                        'failures': failures,
                        'threshold': threshold,
                        'window_seconds': window,
                        'cooldown_seconds': cooldown,
                    },
                    'per_provider': per_provider,
                    'open_providers': open_providers,
                }
        except Exception as exc:
            logger.warning('circuit v2 snapshot redis failed: %s', exc)
        # fallback to DB

    model = _get_model()
    rows = list_provider_health()
    per_provider = {}
    failures = 0
    open_providers = []
    for row in rows:
        # Đồng bộ trạng thái mạch với thời gian thực (cooldown đã hết thì mở lại).
        if row.circuit_state == model.CircuitStateChoices.OPEN:
            opened_at = row.circuit_opened_at
            elapsed = (timezone.now() - opened_at).total_seconds() if opened_at else None
            if elapsed is None or elapsed >= max(1, cooldown):
                row.circuit_state = model.CircuitStateChoices.HALF_OPEN
                row.save(update_fields=['circuit_state', 'updated_at'])
        per_provider[row.provider] = {
            'status': row.circuit_state,
            'failures': row.consecutive_failures,
        }
        failures = max(failures, row.consecutive_failures)
        if row.circuit_state == model.CircuitStateChoices.OPEN:
            open_providers.append(row.provider)
    return {
        'source': 'runtime' if rows else 'unavailable',
        'circuit_breaker': {
            'status': 'open' if open_providers else 'closed',
            'failures': failures,
            'threshold': threshold,
            'window_seconds': window,
            'cooldown_seconds': cooldown,
        },
        'per_provider': per_provider,
        'open_providers': open_providers,
    }


def build_provider_health_payload() -> dict[str, Any]:
    """Payload cho `GET /operator/soc/vnbroker/provider-health/`."""
    if circuit_v2_enabled():
        try:
            client = _get_redis_client()
            prefix = f"{_key_prefix()}:circuit:"
            provs = set()
            for key in client.scan_iter(match=f"{prefix}*"):
                rest = key[len(prefix):]
                if rest.startswith('probe:'):
                    rest = rest[len('probe:'):]
                prov = rest.split(':', 1)[0]
                if prov and prov != AGGREGATE_DOMAIN:
                    provs.add(prov)
            providers = []
            for prov in sorted(provs):
                agg = _v2_aggregate_snapshot(prov)
                if not agg:
                    continue
                total = int(agg.get('total_requests') or 0)
                failed_n = int(agg.get('failed_requests') or 0)
                success = max(0, total - failed_n)
                providers.append({
                    'provider': prov,
                    'label': _PROVIDER_LABELS.get(prov, prov.upper()),
                    'status': _derive_status(int(agg.get('failures') or 0), str(agg.get('state') or 'closed'), total),
                    'latency_ms': agg.get('latency_ms'),
                    'success_rate': round(success * 100.0 / total, 2) if total else None,
                    'error_rate': round(failed_n * 100.0 / total, 2) if total else None,
                    'total_requests': total,
                    'failed_requests': failed_n,
                    'rate_limited_requests': int(agg.get('rate_limited_requests') or 0),
                    'consecutive_failures': int(agg.get('failures') or 0),
                    'last_success_at': _ts_to_iso(agg.get('last_success_at')),
                    'last_check_at': _ts_to_iso(agg.get('last_check_at')),
                    'last_error': agg.get('last_error') or '',
                    'circuit_state': str(agg.get('state') or 'closed'),
                    'domains': agg.get('domains') or {},
                })
            if providers:
                return {
                    'checked_at': timezone.now().isoformat(),
                    'source': 'runtime',
                    'providers': providers,
                }
        except Exception as exc:
            logger.warning('circuit v2 health payload redis failed: %s', exc)
        # fallback DB

    rows = list_provider_health()
    providers = []
    for row in rows:
        total = row.total_requests
        success = max(0, total - row.failed_requests)
        providers.append({
            'provider': row.provider,
            'label': row.label or row.provider.upper(),
            'status': row.status,
            'latency_ms': row.latency_ms,
            'success_rate': round(success * 100.0 / total, 2) if total else None,
            'error_rate': round(row.failed_requests * 100.0 / total, 2) if total else None,
            'total_requests': total,
            'failed_requests': row.failed_requests,
            'rate_limited_requests': row.rate_limited_requests,
            'consecutive_failures': row.consecutive_failures,
            'last_success_at': row.last_success_at.isoformat() if row.last_success_at else None,
            'last_check_at': row.last_check_at.isoformat() if row.last_check_at else None,
            'last_error': row.last_error,
            'circuit_state': row.circuit_state,
        })
    return {
        'checked_at': timezone.now().isoformat(),
        'source': 'runtime' if rows else 'unavailable',
        'providers': providers,
    }


# Warm per-(symbol,provider) circuit (cache-based). Shared by adapter + tasks (N7).
WARM_CIRCUIT_FAIL_THRESHOLD = 3
WARM_CIRCUIT_SKIP_TIMEOUT_SECONDS = 24 * 3600


def _warm_circuit_read_int_env(name: str, default: int) -> int:
    try:
        import os
        value = os.getenv(name)
        if value is not None:
            return int(value)
    except (TypeError, ValueError):
        pass
    return default


def _circuit_key_provider(symbol: str, provider: str) -> str:
    return f"warm:circuit:{str(symbol or '').upper()}:{str(provider or '').upper()}"


def _circuit_open_provider(symbol: str, provider: str) -> bool:
    try:
        from django.core.cache import cache as _cache
        fails = int(_cache.get(_circuit_key_provider(symbol, provider)) or 0)
        return fails >= _warm_circuit_read_int_env('WARM_CIRCUIT_FAIL_THRESHOLD', WARM_CIRCUIT_FAIL_THRESHOLD)
    except Exception:
        return False


def _circuit_record_provider(symbol: str, provider: str, ok: bool) -> None:
    try:
        from django.core.cache import cache as _cache
        key = _circuit_key_provider(symbol, provider)
        if ok:
            _cache.delete(key)
        else:
            fails = int(_cache.get(key) or 0) + 1
            _cache.set(key, fails, timeout=WARM_CIRCUIT_SKIP_TIMEOUT_SECONDS)
    except Exception:
        pass


def probe_provider(provider: str, symbol: str = 'VNM') -> dict[str, Any]:
    """Gọi provider THẬT và đo độ trễ — nguồn cho nút "Thử nghiệm kết nối"."""
    key = _normalize(provider)
    domain = 'default'
    started = time.perf_counter()
    # v2: acquire probe first (constraint 1/4). If not allowed, report open.
    probe_owned = False
    if circuit_v2_enabled():
        allowed = acquire_probe(key, domain=domain)
        probe_owned = bool(_probe_token_var.get())
        if not allowed:
            return {
                'provider': key,
                'status': 'open',
                'latency_ms': 0.0,
                'error': 'Circuit open (probe not acquired).',
            }
    try:
        from .vnbroker_adapter import (
            _fetch_realtime_price_with_quote_class,
            _load_quote_class,
        )

        quote_class = _load_quote_class(key)
        payload = _fetch_realtime_price_with_quote_class(
            str(symbol or 'VNM').strip().upper(),
            key,
            quote_class,
            record_outcome=False,
        )
    except Exception as exc:
        latency_ms = round((time.perf_counter() - started) * 1000, 2)
        message = str(exc)[:500]
        if circuit_v2_enabled():
            ec = classify_provider_error(exc)
            record_provider_outcome(key, domain=domain, outcome='failure', error=message, error_class=ec, latency_ms=latency_ms, probe_owned=probe_owned)
        else:
            record_provider_failure(key, message)
        return {
            'provider': key,
            'status': 'error',
            'latency_ms': latency_ms,
            'error': message,
        }

    latency_ms = round((time.perf_counter() - started) * 1000, 2)
    if not payload:
        # constraint 4: empty => close circuit, no failure
        if circuit_v2_enabled():
            record_provider_outcome(key, domain=domain, outcome='empty', error='Provider trả về rỗng.', latency_ms=latency_ms, probe_owned=probe_owned)
        else:
            record_provider_failure(key, 'Provider trả về rỗng.')
        return {
            'provider': key,
            'status': 'error',
            'latency_ms': latency_ms,
            'error': 'Provider trả về rỗng.',
        }
    if circuit_v2_enabled():
        record_provider_outcome(key, domain=domain, outcome='success', latency_ms=latency_ms, probe_owned=probe_owned)
    else:
        record_provider_success(key, latency_ms)
    return {
        'provider': key,
        'status': 'ok',
        'latency_ms': latency_ms,
        'error': '',
    }


def snapshot_circuits() -> list[dict]:
    'S9: best-effort circuit snapshot for SOC observability.'
    out: list[dict] = []
    # try Redis v2 keys
    try:
        client = _get_redis_client()
        if client is not None:
            keys = []
            for pat in ('core:1:circuit:*', 'circuit:*'):
                try:
                    for k in client.scan_iter(match=pat, count=200):
                        ks = k.decode('utf-8', errors='replace') if isinstance(k, (bytes, bytearray)) else str(k)
                        if ':probe:' in ks:
                            continue
                        keys.append(ks)
                except Exception:
                    continue
            seen = set()
            for key in keys:
                if key in seen:
                    continue
                seen.add(key)
                try:
                    data = client.hgetall(key) or {}
                    decoded = {}
                    for k, v in data.items():
                        ks = k.decode('utf-8', errors='replace') if isinstance(k, (bytes, bytearray)) else str(k)
                        vs = v.decode('utf-8', errors='replace') if isinstance(v, (bytes, bytearray)) else v
                        decoded[ks] = vs
                    # parse provider/domain from key
                    name = key
                    for prefix in ('core:1:circuit:', 'circuit:'):
                        if name.startswith(prefix):
                            name = name[len(prefix):]
                            break
                    parts = name.split(':', 1)
                    provider = parts[0] if parts else name
                    domain = parts[1] if len(parts) > 1 else 'default'
                    decoded.setdefault('provider', provider)
                    decoded.setdefault('domain', domain)
                    decoded['source'] = 'redis'
                    out.append(decoded)
                except Exception:
                    continue
            if out:
                out.sort(key=lambda x: (str(x.get('provider')), str(x.get('domain'))))
                return out
    except Exception:
        pass

    # DB mirror fallback (model thật: VnbrokerProviderHealth — circuit_state/failures)
    try:
        from market_data.models import VnbrokerProviderHealth

        for row in VnbrokerProviderHealth.objects.all().order_by('provider')[:200]:
            out.append({
                'provider': row.provider,
                'domain': 'default',
                'state': row.circuit_state,
                'failures': row.consecutive_failures,
                'opened_at': row.circuit_opened_at.isoformat() if row.circuit_opened_at else None,
                'updated_at': row.updated_at.isoformat() if row.updated_at else None,
                'source': 'db_mirror',
            })
    except Exception:
        return out
    return out
