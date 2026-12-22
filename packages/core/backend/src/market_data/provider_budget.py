"""
Provider budget (S1) — token bucket + daily quota, atomic Lua on Redis.

Bắt buộc:
- Lua gộp rate + day quota (2 KEYS), TIME server, chỉ INCR khi GRANT.
- M1 waiver (B4): EXPIRE rate key mỗi call (không set-on-create); day key set-on-create.
- Kill-switch PROVIDER_BUDGET_ENABLED (default true). TESTING mặc định OFF trừ khi
  PROVIDER_BUDGET_ENABLED=true được set tường minh (env override cho test).
- Redis-down/hang -> local in-process cap 20% (per-worker caveat) + warning throttle.
"""
from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any

from django.conf import settings

logger = logging.getLogger(__name__)

# --- constants ---
DEFAULT_RPM = 60
DEFAULT_BURST = 10
DEFAULT_RESERVE_PERCENT = 35
RATE_WINDOW_SECONDS = 60
RATE_TTL_SECONDS = max(120, 2 * RATE_WINDOW_SECONDS)
DAY_TTL_SECONDS = 86400
MAX_ACQUIRE_WAIT_SECONDS = 2.0
LOCAL_CAP_RATIO = 0.2
FALLBACK_WARN_THROTTLE_SECONDS = 60

PROTECTED_PRIORITIES = {'realtime', 'catchup', 'catch-up', 'high'}

# domain -> DNSE sub-bucket
_DNSE_SUB_BUCKET = {
    'trades': 'trades',
    'intraday': 'trades',
    'intraday_tape': 'trades',
    'intraday_tape_history': 'trades',
    'realtime_price': 'trades',
    'daily': 'ohlc',
    'ohlc': 'ohlc',
    'history': 'ohlc',
    'meta': 'meta',
    'company': 'meta',
    'financials': 'meta',
    'index': 'meta',
    'session': 'meta',
    'instruments': 'meta',
    'foreign': 'meta',
}

_LUA_BUDGET = r"""
-- KEYS[1]=rate key, KEYS[2]=day key
-- ARGV[1]=capacity, ARGV[2]=rate_per_sec, ARGV[3]=requested(1)
-- ARGV[4]=reserve, ARGV[5]=priority, ARGV[6]=day_quota (0=off)
-- ARGV[7]=day_ttl(86400), ARGV[8]=rate_ttl
local now = redis.call('TIME')
local ts = tonumber(now[1]) + tonumber(now[2])/1000000
local cap = tonumber(ARGV[1])
local rate = tonumber(ARGV[2])
local req = tonumber(ARGV[3])
local reserve = tonumber(ARGV[4])
local priority = tostring(ARGV[5])
local day_quota = tonumber(ARGV[6])
local day_ttl = tonumber(ARGV[7])
local rate_ttl = tonumber(ARGV[8])

local tokens = tonumber(redis.call('HGET', KEYS[1], 'tokens'))
local last = tonumber(redis.call('HGET', KEYS[1], 'last'))
if tokens == nil then
  tokens = cap
  last = ts
end
local elapsed = ts - last
if elapsed < 0 then elapsed = 0 end
tokens = math.min(cap, tokens + elapsed * rate)

local day_count = 0
if day_quota > 0 then
  day_count = tonumber(redis.call('GET', KEYS[2]) or '0')
end

local is_protected = (priority == 'realtime' or priority == 'catchup' or priority == 'catch-up' or priority == 'high')
local granted = 0
if is_protected then
  if tokens >= req and (day_quota == 0 or day_count < day_quota) then granted = 1 end
else
  if (tokens - req) > reserve and (day_quota == 0 or day_count < day_quota) then granted = 1 end
end

if granted == 1 then
  tokens = tokens - req
  if day_quota > 0 then
    local new_count = redis.call('INCR', KEYS[2])
    if tonumber(new_count) == 1 then redis.call('EXPIRE', KEYS[2], day_ttl) end
  end
end

redis.call('HSET', KEYS[1], 'tokens', tokens, 'last', ts)
-- M1 (B4 waiver): refresh rate TTL every call; do NOT set-on-create only.
redis.call('EXPIRE', KEYS[1], rate_ttl)
return {granted, tostring(tokens), tostring(day_count)}
"""

# --- module state ---
_config_cache: dict[str, Any] = {'value': None, 'expires_at': 0.0}
_config_lock = threading.Lock()
_redis_client = None
_redis_lock = threading.Lock()
_local_buckets: dict[str, dict[str, float]] = {}
_local_lock = threading.Lock()
_last_fallback_warn = 0.0
_warn_lock = threading.Lock()


class ProviderBudgetExhausted(RuntimeError):
    """Budget bị từ chối (rate/quota/reserve). Caller quyết định retry/skip."""


def _is_testing() -> bool:
    return bool(getattr(settings, 'TESTING', False))


def _explicit_budget_flag() -> str | None:
    val = os.environ.get('PROVIDER_BUDGET_ENABLED')
    if val is None:
        return None
    return str(val).strip().lower()


def budget_enabled() -> bool:
    """
    Kill-switch. Default true.
    TESTING: mặc định OFF trừ khi PROVIDER_BUDGET_ENABLED được set tường minh = true.
    (R9 guard: không để env production 'true' vô tình bật budget thật trong regression
    nếu test không override; test budget phải set flag tường minh.)
    """
    explicit = _explicit_budget_flag()
    if _is_testing():
        return explicit in ('1', 'true', 'yes', 'on')
    if explicit is None:
        return True
    return explicit in ('1', 'true', 'yes', 'on')


def _key_prefix() -> str:
    # default khớp Django cache KEY_PREFIX:VERSION (core:1) khi dùng default cache.
    explicit = os.environ.get('PROVIDER_BUDGET_KEY_PREFIX')
    if explicit is not None:
        explicit = str(explicit).strip()
        return explicit
    # derive from default cache if possible
    try:
        cache_cfg = (getattr(settings, 'CACHES', {}) or {}).get('default', {})
        prefix = str(cache_cfg.get('KEY_PREFIX') or 'core').strip()
        version = cache_cfg.get('VERSION', 1)
        if prefix == '':
            return ''
        return f"{prefix}:{version}"
    except Exception:
        return 'core:1'


def _redis_url() -> str:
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
            socket_connect_timeout=2,  # bounded: Redis hang must not block request thread
            socket_timeout=2,
            decode_responses=True,
        )
        return _redis_client


def _reset_redis_client() -> None:
    global _redis_client
    with _redis_lock:
        _redis_client = None


def _invalidate_config_cache() -> None:
    with _config_lock:
        _config_cache['value'] = None
        _config_cache['expires_at'] = 0.0


def _load_config() -> dict[str, Any]:
    now = time.monotonic()
    cached = _config_cache
    if cached['value'] is not None and now < float(cached['expires_at']):
        return cached['value']
    with _config_lock:
        now = time.monotonic()
        if _config_cache['value'] is not None and now < float(_config_cache['expires_at']):
            return _config_cache['value']
        try:
            from market_data.vnbroker_provider_health import get_soc_vnbroker_config

            value = get_soc_vnbroker_config() or {}
        except Exception as exc:
            logger.warning('provider_budget config load failed: %s', exc)
            value = {}
        _config_cache['value'] = value
        _config_cache['expires_at'] = now + 45.0
        return value


def _normalize_provider(provider: str | None) -> str:
    return str(provider or '').strip().lower()


def _normalize_priority(priority: str | None) -> str:
    p = str(priority or 'normal').strip().lower()
    return p or 'normal'


def _bucket_name(provider: str, domain: str | None) -> str:
    prov = _normalize_provider(provider)
    d = str(domain or '').strip().lower() or None
    if prov == 'dnse':
        if d is None:
            return 'dnse'
        sub = _DNSE_SUB_BUCKET.get(d)
        if sub:
            return f'dnse:{sub}'
        return 'dnse'
    return prov or 'unknown'


def _int_or(value: Any, default: int) -> int:
    try:
        if value is None:
            return default
        return int(value)
    except Exception:
        return default


def _bucket_config(provider: str, bucket: str, cfg: dict[str, Any]) -> dict[str, int | None]:
    prov = _normalize_provider(provider)
    per_provider = (cfg.get('per_provider_config') or {}) if isinstance(cfg, dict) else {}
    prov_cfg = per_provider.get(prov) or {}
    if not isinstance(prov_cfg, dict):
        prov_cfg = {}

    top_rpm = _int_or(cfg.get('requests_per_minute'), DEFAULT_RPM)
    top_burst = _int_or(cfg.get('burst_limit'), DEFAULT_BURST)
    top_reserve = _int_or(cfg.get('priority_reserve_percent'), DEFAULT_RESERVE_PERCENT)
    top_quota = cfg.get('quota_per_day', None)
    top_quota = None if top_quota is None else _int_or(top_quota, 0)

    base = {
        'rpm': _int_or(prov_cfg.get('requests_per_minute'), top_rpm),
        'burst': _int_or(prov_cfg.get('burst_limit'), top_burst),
        'reserve_percent': _int_or(prov_cfg.get('priority_reserve_percent'), top_reserve),
        'quota_per_day': top_quota if prov_cfg.get('quota_per_day') is None else _int_or(prov_cfg.get('quota_per_day'), 0),
    }

    # DNSE sub-bucket override
    if prov == 'dnse' and bucket.startswith('dnse:'):
        sub = bucket.split(':', 1)[1]
        sub_buckets = prov_cfg.get('sub_buckets') or {}
        sub_cfg = sub_buckets.get(sub) if isinstance(sub_buckets, dict) else None
        if isinstance(sub_cfg, dict):
            if sub_cfg.get('requests_per_minute') is not None:
                base['rpm'] = _int_or(sub_cfg.get('requests_per_minute'), base['rpm'])
            if sub_cfg.get('burst_limit') is not None:
                base['burst'] = _int_or(sub_cfg.get('burst_limit'), base['burst'])
            if sub_cfg.get('priority_reserve_percent') is not None:
                base['reserve_percent'] = _int_or(sub_cfg.get('priority_reserve_percent'), base['reserve_percent'])
            if sub_cfg.get('quota_per_day') is not None:
                base['quota_per_day'] = _int_or(sub_cfg.get('quota_per_day'), 0)

    # sanity
    base['rpm'] = max(1, int(base['rpm']))
    base['burst'] = max(1, int(base['burst']))
    base['reserve_percent'] = min(100, max(0, int(base['reserve_percent'])))
    q = base['quota_per_day']
    if q is not None:
        q = int(q)
        if q <= 0:
            q = 0
        base['quota_per_day'] = q
    return base


def _redis_keys(bucket: str) -> tuple[str, str]:
    prefix = _key_prefix()
    if prefix:
        base = f"{prefix}:budget:{bucket}"
    else:
        base = f"budget:{bucket}"
    return base, f"{base}:day"


def _warn_fallback_throttled(exc: Exception) -> None:
    global _last_fallback_warn
    now = time.monotonic()
    with _warn_lock:
        if now - _last_fallback_warn < FALLBACK_WARN_THROTTLE_SECONDS:
            return
        _last_fallback_warn = now
    logger.warning('BUDGET_REDIS_FALLBACK using local cap: %s', type(exc).__name__)


def _local_allow(bucket: str, burst: int, rpm: int) -> bool:
    cap = max(1, int(burst * LOCAL_CAP_RATIO))
    rate = max(0.01, (rpm * LOCAL_CAP_RATIO) / 60.0)
    now = time.monotonic()
    with _local_lock:
        st = _local_buckets.get(bucket)
        if st is None:
            st = {'tokens': float(cap), 'last': now}
            _local_buckets[bucket] = st
        elapsed = max(0.0, now - float(st['last']))
        st['tokens'] = min(float(cap), float(st['tokens']) + elapsed * rate)
        st['last'] = now
        if st['tokens'] >= 1.0:
            st['tokens'] -= 1.0
            return True
        return False


def acquire(
    provider: str,
    domain: str | None = None,
    priority: str = 'normal',
    timeout: float | int | None = 0,
) -> bool:
    """Return True if a budget token was granted; False if denied. Never raises."""
    if not budget_enabled():
        return True

    prov = _normalize_provider(provider)
    bucket = _bucket_name(prov, domain)
    prio = _normalize_priority(priority)
    cfg = _load_config()
    bcfg = _bucket_config(prov, bucket, cfg)
    rpm = int(bcfg['rpm'])
    burst = int(bcfg['burst'])
    reserve = int(burst * int(bcfg['reserve_percent']) / 100)
    day_quota = int(bcfg['quota_per_day'] or 0)
    rate_per_sec = rpm / 60.0
    rate_ttl = RATE_TTL_SECONDS

    deadline = 0.0
    if timeout and float(timeout) > 0:
        deadline = time.monotonic() + min(float(timeout), MAX_ACQUIRE_WAIT_SECONDS)

    while True:
        try:
            client = _get_redis_client()
            key, day_key = _redis_keys(bucket)
            res = client.eval(
                _LUA_BUDGET,
                2,
                key,
                day_key,
                burst,
                rate_per_sec,
                1,
                reserve,
                prio,
                day_quota,
                DAY_TTL_SECONDS,
                rate_ttl,
            )
            granted = bool(int(res[0])) if isinstance(res, (list, tuple)) else bool(int(res))
            if granted:
                return True
            # denied
        except Exception as exc:
            _warn_fallback_throttled(exc)
            try:
                return _local_allow(bucket, burst, rpm)
            except Exception:
                return False

        # retry only when timeout requested and there may be refill room
        if not deadline or time.monotonic() >= deadline:
            return False
        # if it's a pure quota exhaustion (day_quota hit) waiting won't help; but we don't
        # have a clean signal without parsing. Cheap heuristic: if day_quota > 0, one quick recheck
        # after sleep is harmless and bounded by deadline.
        time.sleep(0.05)


def _reset_local_buckets() -> None:
    with _local_lock:
        _local_buckets.clear()

def _scan_budget_keys(client) -> list[str]:
    keys: list[str] = []
    try:
        # scan for both prefixed and non-prefixed
        patterns = ['core:1:budget:*', 'budget:*']
        seen = set()
        for pat in patterns:
            for k in client.scan_iter(match=pat, count=200):
                ks = k.decode('utf-8', errors='replace') if isinstance(k, (bytes, bytearray)) else str(k)
                if ks.endswith(':day'):
                    continue
                if ks in seen:
                    continue
                seen.add(ks)
                keys.append(ks)
    except Exception:
        pass
    return keys


def snapshot_buckets() -> list[dict[str, Any]]:
    'S9: return budget snapshot per bucket (refill-aware, percent units). Never raises.'
    out: list[dict[str, Any]] = []
    try:
        cfg = _load_config()
    except Exception:
        cfg = {}
    try:
        client = _get_redis_client()
    except Exception:
        return out
    try:
        keys = _scan_budget_keys(client)
    except Exception:
        keys = []
    now = time.time()
    for key in keys:
        try:
            # key may be like core:1:budget:dnse:trades or budget:dnse:trades
            name = key
            for prefix in ('core:1:budget:', 'budget:'):
                if name.startswith(prefix):
                    name = name[len(prefix):]
                    break
            bucket = name
            provider = bucket.split(':')[0] if bucket else 'unknown'
            bcfg = _bucket_config(provider, bucket, cfg if isinstance(cfg, dict) else {})
            capacity = max(1, int(bcfg.get('burst') or 1))
            rpm = max(1, int(bcfg.get('rpm') or 1))
            rate = rpm / 60.0
            day_quota = int(bcfg.get('quota_per_day') or 0)
            data = client.hgetall(key) or {}
            # decode
            decoded: dict[str, Any] = {}
            for k, v in data.items():
                ks = k.decode('utf-8', errors='replace') if isinstance(k, (bytes, bytearray)) else str(k)
                vs = v.decode('utf-8', errors='replace') if isinstance(v, (bytes, bytearray)) else v
                decoded[ks] = vs
            tokens_raw = float(decoded.get('tokens', capacity) or 0.0)
            last_raw = float(decoded.get('last', now) or now)
            tokens_now = min(float(capacity), tokens_raw + max(0.0, now - last_raw) * rate)
            token_remaining_pct = max(0.0, min(100.0, (tokens_now / float(capacity)) * 100.0))
            day_remaining_pct = None
            day_used = None
            if day_quota > 0:
                day_key = key + ':day'
                try:
                    day_val = client.get(day_key)
                    day_used = int(day_val) if day_val is not None else 0
                except Exception:
                    day_used = 0
                day_remaining_pct = max(0.0, min(100.0, ((day_quota - day_used) / float(day_quota)) * 100.0))
                remaining_pct = min(token_remaining_pct, day_remaining_pct)
            else:
                remaining_pct = token_remaining_pct
            out.append({
                'bucket': bucket,
                'provider': provider,
                'capacity': capacity,
                'rpm': rpm,
                'quota_per_day': day_quota,
                'tokens_raw': tokens_raw,
                'tokens_now': round(tokens_now, 6),
                'day_used': day_used,
                'token_remaining_pct': round(token_remaining_pct, 6),
                'day_remaining_pct': round(day_remaining_pct, 6) if day_remaining_pct is not None else None,
                'remaining_pct': round(remaining_pct, 6),
            })
        except Exception:
            continue
    out.sort(key=lambda x: (str(x.get('provider')), str(x.get('bucket'))))
    return out
