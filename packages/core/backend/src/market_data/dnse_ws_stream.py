"""DNSE WebSocket realtime stream (S3 DNSE-WS-REALTIME-0121).

Kiến trúc (plan + B4 consensus):
- Single-leader Celery task (queue realtime_stream) giữ 1 WS connection.
- WS client từ vnbroker 3.12.0, bọc outer-restart (client mới mỗi cycle); dùng public on_message=.
- Producer: in-memory bounded queue -> writer đẩy XADD/HSET (non-blocking callback).
- Bridge consumer group: XREADGROUP + XACK sau ghi DB + XAUTOCLAIM pending.
- Config DB-first (VnbrokerRuntimeConfig.extra['dnse_ws']), env override thứ cấp.
- Session gate tự tính, fail-closed; không gọi _in_trading_session() fail-open.
"""
from __future__ import annotations

import ast
import json
import logging
import os
import queue
import socket
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone as dt_timezone
from typing import Any, Callable
from zoneinfo import ZoneInfo

VN_TZ = ZoneInfo('Asia/Ho_Chi_Minh')

from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)
_last_skipped_log_ts: float | None = None

# ---- constants / metric keys (SSOT 5.8) ----
LEADER_KEY = 'dnse:ws:leader'
FENCE_KEY = 'dnse:ws:fence'
HEARTBEAT_KEY = 'core:1:metrics:dnse_ws:heartbeat'
CONNECTIONS_KEY = 'core:1:metrics:dnse_ws:connections'
SUBSCRIPTIONS_KEY = 'core:1:metrics:dnse_ws:subscriptions'
RECONNECTS_KEY = 'core:1:metrics:dnse_ws:reconnects_total'
LEADER_METRIC_KEY = 'core:1:metrics:dnse_ws:leader'
GAP_PENDING_KEY = 'core:1:metrics:dnse_ws:gap_catchup_pending'
LAST_FRAME_AGE_KEY = 'core:1:metrics:dnse_ws:last_frame_age_seconds'
BRIDGE_LAST_ID_PREFIX = 'dnse:ws:bridge:last_id:'  # legacy compat only (not primary)
BRIDGE_GROUP = 'dnse_ws_bridge'
BRIDGE_CONSUMER_PREFIX = 'bridge'

DEFAULTS = {
    'enabled': False,
    'session_only': True,
    'hot_symbols': ['VNM', 'VCB', 'HPG'],
    'boards': ['G1'],
    'reconnect_before_hours': 7.5,
    'gap_threshold_seconds': 60,
    'gap_catchup_max_symbols': 20,
    'stream_maxlen_ticks': 500,
    'leader_lock_ttl': 30,
    'redis_memory_guard_mb': 512,
    'max_stream_keys': 200,
    'data_watchdog_seconds': 600,
    'max_symbols_per_conn': 50,  # conservative until AC2 probe
    'channels_per_symbol': 2,
    'bridge_batch': 200,
    'bridge_block_ms': 1000,
    'bridge_claim_idle_ms': 30000,
    'writer_queue_max': 5000,
}


def _env(name: str) -> str | None:
    val = os.environ.get(name)
    return val if val not in (None, '') else None


def _coerce_bool(val: Any, default: bool) -> bool:
    if isinstance(val, bool):
        return val
    if val is None:
        return default
    return str(val).strip().lower() in {'1', 'true', 'yes', 'on'}


def _coerce_int(val: Any, default: int) -> int:
    try:
        if val is None or val == '':
            return default
        return int(val)
    except Exception:
        return default


def _coerce_float(val: Any, default: float) -> float:
    try:
        if val is None or val == '':
            return default
        return float(val)
    except Exception:
        return default


def _coerce_list(val: Any, default: list[str]) -> list[str]:
    if val is None:
        return list(default)
    if isinstance(val, str):
        items = [x.strip().upper() for x in val.split(',') if x.strip()]
        return items or list(default)
    if isinstance(val, (list, tuple)):
        items = [str(x).strip().upper() for x in val if str(x).strip()]
        return items or list(default)
    return list(default)


def build_ws_service(cfg: dict[str, Any] | None = None, redis=None) -> 'DNSEWSService':
    """Factory dùng chung cho WS pump và gap-catchup task (S9)."""
    if cfg is None:
        cfg = load_dnse_ws_config()
    if redis is None:
        redis = _redis_client()
    return DNSEWSService(cfg=cfg, redis=redis)


def load_dnse_ws_config() -> dict[str, Any]:
    """DB-first config (VnbrokerRuntimeConfig.extra['dnse_ws']), env secondary override.

    B4 #2: default tắt khi chưa cấu hình. Env chỉ override thứ cấp nếu có giá trị rõ.
    Lý do chọn VnbrokerRuntimeConfig.extra: đã là SSOT runtime config vnbroker, có
    `extra` JSON sẵn (không cần migration/schema change), đọc qua get_active_config().
    """
    cfg = dict(DEFAULTS)
    db_extra: dict[str, Any] = {}
    try:
        from market_data.vnbroker_adapter import get_active_config

        active = get_active_config()
        extra = getattr(active, 'extra', None) or {}
        if isinstance(extra, dict):
            raw = extra.get('dnse_ws') or {}
            if isinstance(raw, dict):
                db_extra = raw
    except Exception as exc:
        logger.warning('dnse_ws config load failed (fail-closed defaults): %s', exc)
        db_extra = {}

    # DB primary
    for k, default in DEFAULTS.items():
        if k not in db_extra:
            continue
        v = db_extra[k]
        if isinstance(default, bool):
            cfg[k] = _coerce_bool(v, default)
        elif isinstance(default, int) and not isinstance(default, bool):
            cfg[k] = _coerce_int(v, default)
        elif isinstance(default, float):
            cfg[k] = _coerce_float(v, default)
        elif isinstance(default, list):
            cfg[k] = _coerce_list(v, default)
        else:
            cfg[k] = v

    # B4 #2 (VN-BROKER-312): DB row cũ còn key watchdog_seconds -> map sang key mới ở loader.
    if 'data_watchdog_seconds' not in db_extra and 'watchdog_seconds' in db_extra:
        cfg['data_watchdog_seconds'] = _coerce_int(db_extra['watchdog_seconds'], DEFAULTS['data_watchdog_seconds'])

    # Env secondary override (only when explicitly set)
    env_map = {
        'enabled': ('DNSE_WS_ENABLED', _coerce_bool),
        'session_only': ('DNSE_WS_SESSION_ONLY', _coerce_bool),
        'hot_symbols': ('DNSE_WS_HOT_SYMBOLS', _coerce_list),
        'boards': ('DNSE_WS_BOARDS', _coerce_list),
        'reconnect_before_hours': ('DNSE_WS_RECONNECT_BEFORE_HOURS', _coerce_float),
        'gap_threshold_seconds': ('DNSE_WS_GAP_THRESHOLD_SECONDS', _coerce_int),
        'gap_catchup_max_symbols': ('DNSE_WS_GAP_CATCHUP_MAX_SYMBOLS', _coerce_int),
        'stream_maxlen_ticks': ('DNSE_WS_STREAM_MAXLEN_TICKS', _coerce_int),
        'leader_lock_ttl': ('DNSE_WS_LEADER_LOCK_TTL', _coerce_int),
        'redis_memory_guard_mb': ('DNSE_WS_REDIS_MEMORY_GUARD_MB', _coerce_int),
        'max_stream_keys': ('DNSE_WS_MAX_STREAM_KEYS', _coerce_int),
        'data_watchdog_seconds': ('DNSE_WS_DATA_WATCHDOG_SECONDS', _coerce_int),
        'max_symbols_per_conn': ('DNSE_WS_MAX_SYMBOLS_PER_CONN', _coerce_int),
    }
    for k, (env_name, caster) in env_map.items():
        raw = _env(env_name)
        if raw is not None:
            cfg[k] = caster(raw, DEFAULTS[k])

    # B4 #2: env cũ DNSE_WS_WATCHDOG_SECONDS map sang key mới khi env mới không set.
    if _env('DNSE_WS_DATA_WATCHDOG_SECONDS') is None:
        legacy_raw = _env('DNSE_WS_WATCHDOG_SECONDS')
        if legacy_raw is not None:
            logger.warning('DNSE_WS_WATCHDOG_SECONDS deprecated; use DNSE_WS_DATA_WATCHDOG_SECONDS')
            cfg['data_watchdog_seconds'] = _coerce_int(legacy_raw, DEFAULTS['data_watchdog_seconds'])

    # sanitize
    cfg['leader_lock_ttl'] = max(10, int(cfg['leader_lock_ttl']))
    cfg['leader_renew_seconds'] = max(1, int(cfg['leader_lock_ttl']) // 3)
    cfg['stream_maxlen_ticks'] = max(1, int(cfg['stream_maxlen_ticks']))
    cfg['max_stream_keys'] = max(1, int(cfg['max_stream_keys']))
    cfg['gap_catchup_max_symbols'] = max(1, int(cfg['gap_catchup_max_symbols']))
    cfg['data_watchdog_seconds'] = max(60, int(cfg['data_watchdog_seconds']))
    cfg['reconnect_before_hours'] = max(0.001, float(cfg['reconnect_before_hours']))
    return cfg

# ---- session gate (B4 #5, M3): self-computed, fail-closed, no _in_trading_session() ----

def ws_session_window_open(now=None, *, cfg: dict[str, Any] | None = None) -> bool:
    """Cửa sổ phiên WS tự tính. Fail-closed: mọi lỗi/không xác định => False."""
    try:
        from zoneinfo import ZoneInfo

        cfg = cfg or {}
        tz_name = str(cfg.get('session_tz') or os.getenv('DNSE_WS_SESSION_TZ') or 'Asia/Ho_Chi_Minh')
        tz = ZoneInfo(tz_name)
        local_now = (now or timezone.now()).astimezone(tz)
        days_raw = cfg.get('session_days') or os.getenv('DNSE_WS_SESSION_DAYS') or '0,1,2,3,4'
        active_days: set[int] = set()
        for part in str(days_raw).split(','):
            part = part.strip()
            if part.lstrip('-').isdigit():
                active_days.add(int(part))
        if local_now.weekday() not in active_days:
            return False
        minutes = local_now.hour * 60 + local_now.minute
        start = _coerce_int(cfg.get('session_start_minutes') or os.getenv('DNSE_WS_SESSION_START_MINUTES'), 8 * 60 + 30)
        end = _coerce_int(cfg.get('session_end_minutes') or os.getenv('DNSE_WS_SESSION_END_MINUTES'), 15 * 60 + 30)
        return start <= minutes <= end
    except Exception as exc:
        logger.warning('dnse_ws session gate fail-closed: %s', exc)
        return False


def ws_session_allows(*, cfg: dict[str, Any], now=None) -> bool:
    if not cfg.get('session_only', True):
        return True
    return ws_session_window_open(now=now, cfg=cfg)


def ws_continuous_trading_open(now=None, *, cfg: dict[str, Any] | None = None) -> bool:
    """True khi đang trong pha CONTINUOUS (ICT) — cùng biên với session_phase.py:57-62.

    09:15:00-11:30:00 và 13:00:00-14:30:00 (gồm cả hai đầu mút giây). Mọi lỗi => False
    (data-watchdog tắt/trượt mốc thay vì reconnect oan).
    """
    try:
        from datetime import time as dt_time
        from zoneinfo import ZoneInfo

        cfg = cfg or {}
        tz_name = str(cfg.get('session_tz') or os.getenv('DNSE_WS_SESSION_TZ') or 'Asia/Ho_Chi_Minh')
        tz = ZoneInfo(tz_name)
        if now is None:
            local_now = datetime.now(tz)
        elif isinstance(now, datetime):
            local_now = now.astimezone(tz) if now.tzinfo is not None else now.replace(tzinfo=tz)
        else:
            local_now = datetime.fromtimestamp(float(now), tz=dt_timezone.utc).astimezone(tz)
        clock = local_now.time()
        return (dt_time(9, 15, 0) <= clock <= dt_time(11, 30, 0)
                or dt_time(13, 0, 0) <= clock <= dt_time(14, 30, 0))
    except Exception as exc:
        logger.warning('dnse_ws continuous-phase check failed: %s', exc)
        return False


# ---- redis / metrics helpers ----

def _redis_client():
    import redis

    return redis.from_url(getattr(settings, 'REDIS_URL', 'redis://localhost:6379/1'))


def _metrics_set(r, key: str, value: Any) -> None:
    try:
        r.set(key, str(value))
    except Exception:
        logger.debug('dnse_ws metric set failed key=%s', key)


def _metrics_incr(r, key: str, amount: int = 1) -> None:
    try:
        r.incrby(key, int(amount))
    except Exception:
        logger.debug('dnse_ws metric incr failed key=%s', key)


def _now_ts() -> int:
    return int(time.time())


# ---- leader lock (fencing) ----

_LUA_RENEW = r"""
if redis.call('GET', KEYS[1]) == ARGV[1] then
  return redis.call('PEXPIRE', KEYS[1], ARGV[2])
else
  return 0
end
"""

_LUA_RELEASE = r"""
if redis.call('GET', KEYS[1]) == ARGV[1] then
  return redis.call('DEL', KEYS[1])
else
  return 0
end
"""


@dataclass
class LeaderLock:
    redis: Any
    ttl_seconds: int = 30
    key: str = LEADER_KEY
    fence_key: str = FENCE_KEY
    token: str = field(default_factory=lambda: f"{socket.gethostname()}:{os.getpid()}:{uuid.uuid4().hex}")
    fence: int = 0

    def acquire(self) -> bool:
        # set only if absent
        ok = self.redis.set(self.key, self._payload(), nx=True, ex=self.ttl_seconds)
        if not ok:
            return False
        self.fence = int(self.redis.incr(self.fence_key))
        # refresh payload with fence
        self.redis.set(self.key, self._payload(), ex=self.ttl_seconds)
        _metrics_set(self.redis, LEADER_METRIC_KEY, self.token)
        return True

    def renew(self) -> bool:
        try:
            res = self.redis.eval(_LUA_RENEW, 1, self.key, self._payload(), int(self.ttl_seconds * 1000))
            return bool(res)
        except Exception:
            return False

    def release(self) -> None:
        try:
            self.redis.eval(_LUA_RELEASE, 1, self.key, self._payload())
        except Exception:
            pass

    def _payload(self) -> str:
        # stable payload (no ts) so Lua compare-and-expire works across renews
        return json.dumps({'token': self.token, 'fence': self.fence}, separators=(',', ':'))

    @property
    def holder_name(self) -> str:
        return self.token

# ---- stream writer (non-blocking producer -> bounded queue -> XADD/HSET) ----

@dataclass
class StreamWriteItem:
    symbol: str
    fields: dict[str, str]
    is_depth: bool = False
    depth_fields: dict[str, str] | None = None


class StreamWriter:
    def __init__(self, redis_client, *, maxlen: int = 500, max_queue: int = 5000,
                 memory_guard_mb: int = 512, max_stream_keys: int = 200):
        self.redis = redis_client
        self.maxlen = max(1, int(maxlen))
        self.max_queue = max(1, int(max_queue))
        self.memory_guard_mb = max(1, int(memory_guard_mb))
        self.max_stream_keys = max(1, int(max_stream_keys))
        self.q: queue.Queue[StreamWriteItem] = queue.Queue(maxsize=self.max_queue)
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self.dropped = 0
        self.written = 0
        self._known_streams: set[str] = set()

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name='dnse-ws-writer', daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 2.0) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=timeout)

    def enqueue_tick(self, symbol: str, fields: dict[str, str], *, depth_fields: dict[str, str] | None = None) -> bool:
        item = StreamWriteItem(symbol=symbol, fields=fields, is_depth=depth_fields is not None, depth_fields=depth_fields)
        try:
            self.q.put_nowait(item)
            return True
        except queue.Full:
            self.dropped += 1
            return False

    def enqueue_depth(self, symbol: str, depth_fields: dict[str, str]) -> bool:
        item = StreamWriteItem(symbol=symbol, fields={}, is_depth=True, depth_fields=depth_fields)
        try:
            self.q.put_nowait(item)
            return True
        except queue.Full:
            self.dropped += 1
            return False

    def _run(self) -> None:
        while not self._stop.is_set() or not self.q.empty():
            try:
                item = self.q.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                self._write_one(item)
            except Exception as exc:
                logger.warning('dnse_ws writer error symbol=%s: %s', item.symbol, exc)
            finally:
                try:
                    self.q.task_done()
                except Exception:
                    pass

    def _memory_guard_ok(self, stream_key: str) -> bool:
        # Guard only for new stream keys (WS path) per plan 5.7
        if stream_key in self._known_streams:
            return True
        try:
            info = self.redis.info('memory')
            used_mb = int(info.get('used_memory', 0)) / (1024 * 1024)
            if used_mb > self.memory_guard_mb:
                _metrics_set(self.redis, 'core:1:metrics:dnse_ws:memory_guard_hit', 1)
                logger.warning('DNSE_WS_REDIS_MEMORY_GUARD used_mb=%.1f threshold=%s', used_mb, self.memory_guard_mb)
                return False
        except Exception:
            # fail-open for memory read (do not block writes on info failure)
            pass
        if len(self._known_streams) >= self.max_stream_keys:
            logger.warning('DNSE_WS_MAX_STREAM_KEYS reached=%s', self.max_stream_keys)
            return False
        return True

    def _write_one(self, item: StreamWriteItem) -> None:
        symbol = str(item.symbol).strip().upper()
        stream_key = f'vninvest:ticks:{symbol}'
        if item.fields:
            if not self._memory_guard_ok(stream_key):
                self.dropped += 1
                return
            # exact MAXLEN per plan
            self.redis.xadd(stream_key, item.fields, maxlen=self.maxlen)
            self._known_streams.add(stream_key)
            self.written += 1
        if item.is_depth and item.depth_fields:
            depth_key = f'vninvest:depth:{symbol}'
            self.redis.hset(depth_key, mapping=item.depth_fields)
            self.redis.expire(depth_key, 300)

# ---- bridge: consumer group -> IntradayTick DB (B4 #3, #4) ----

def _safe_int(value: Any, default: int = 0) -> int:
    try:
        return int(float(value))
    except Exception:
        return default


def _parse_iso_ts(value: Any):
    if not value:
        return None
    if isinstance(value, datetime):
        dt = value
    else:
        s = str(value)
        try:
            dt = datetime.fromisoformat(s)
        except Exception:
            # try common format
            try:
                dt = datetime.strptime(s[:19], '%Y-%m-%dT%H:%M:%S')
                dt = dt.replace(tzinfo=dt_timezone.utc)
            except Exception:
                return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=dt_timezone.utc)
    return dt


def _frame_datetime(value: Any) -> datetime | None:
    """Parse DNSE frame time: Go {Seconds,Nanos}, epoch sec/ms, ISO string, datetime, dict repr."""
    if value is None:
        return None
    if isinstance(value, dict):
        secs = value.get('Seconds', value.get('seconds'))
        nanos = value.get('Nanos', value.get('nanos')) or 0
        if secs is None:
            return None
        try:
            return datetime.fromtimestamp(float(secs) + float(nanos) / 1e9, tz=dt_timezone.utc)
        except Exception:
            return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=dt_timezone.utc)
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        v = float(value)
        if v > 1e12:  # epoch ms
            v = v / 1000.0
        try:
            return datetime.fromtimestamp(v, tz=dt_timezone.utc)
        except Exception:
            return None
    s = str(value).strip()
    if not s:
        return None
    if s.startswith('{') and ('Seconds' in s or 'seconds' in s):
        try:
            parsed = ast.literal_eval(s)
            if isinstance(parsed, dict):
                return _frame_datetime(parsed)
        except Exception:
            return None
    return _parse_iso_ts(s)


def _frame_time_fields(value: Any) -> tuple[str, str]:
    """Return (ISO timestamp ICT, HH:MM:SS ICT). Fallback now(UTC) if unparseable."""
    dt = _frame_datetime(value) or datetime.now(dt_timezone.utc)
    local = dt.astimezone(VN_TZ)
    return local.isoformat(), local.strftime('%H:%M:%S')


# tradingSessionId (DNSE): 10=ATO, 30=ATC, 40=continuous, 80=halt, 99=closed
_SESSION_ID_MATCH_TYPE = {'10': 'ATO', '30': 'ATC', '40': 'NormalMatch', '80': 'HALT', '99': 'CLOSED'}


def _match_type_from_payload(payload: dict[str, Any]) -> str:
    raw = payload.get('matchType') or payload.get('match_type')
    if raw:
        return str(raw)
    return _SESSION_ID_MATCH_TYPE.get(str(payload.get('tradingSessionId') or '').strip(), '')


def _normalize_side(side: Any) -> str:
    s = str(side or '').strip().lower()
    if s in {'buy', 'b', 'up', 'mua'}:
        return 'BUY'
    if s in {'sell', 's', 'down', 'ban', 'bán'}:
        return 'SELL'
    return 'UNKNOWN'


def ensure_consumer_group(r, stream_key: str, group: str = BRIDGE_GROUP) -> None:
    try:
        r.xgroup_create(stream_key, group, id='0', mkstream=True)
    except Exception as exc:
        # BUSYGROUP is fine
        if 'BUSYGROUP' not in str(exc):
            raise


def _decode_stream_fields(fields: dict[Any, Any]) -> dict[str, str]:
    out: dict[str, str] = {}
    for k, v in (fields or {}).items():
        kk = k.decode('utf-8') if isinstance(k, (bytes, bytearray)) else str(k)
        vv = v.decode('utf-8') if isinstance(v, (bytes, bytearray)) else str(v)
        out[kk] = vv
    return out


def _entry_id_str(entry_id: Any) -> str:
    return entry_id.decode('utf-8') if isinstance(entry_id, (bytes, bytearray)) else str(entry_id)


def _stream_symbol_from_key(stream_key: str) -> str:
    # vninvest:ticks:{SYMBOL}
    prefix = 'vninvest:ticks:'
    if stream_key.startswith(prefix):
        return stream_key[len(prefix):].upper()
    return stream_key.rsplit(':', 1)[-1].upper()


# PRICE-SCALE-FIX-1227: ref DailyPrice cache cho bridge (key=(symbol, ngày ICT), TTL 300s).
_REF_CLOSE_CACHE: dict[tuple[str, str], tuple[float | None, float]] = {}
_REF_CLOSE_CACHE_TTL_SECONDS = 300


def _clear_ref_close_cache() -> None:
    _REF_CLOSE_CACHE.clear()


def _get_ref_close_cached(symbol: str, ts: datetime | None) -> float | None:
    from market_data.pricing import resolve_ref_close_for_symbol_date

    try:
        trade_date = ts.astimezone(VN_TZ).date().isoformat() if ts is not None else None
    except Exception:
        trade_date = ts.date().isoformat() if ts is not None else None
    if trade_date is None:
        return None
    key = (str(symbol).strip().upper(), trade_date)
    cached = _REF_CLOSE_CACHE.get(key)
    now = time.monotonic()
    if cached is not None and (now - cached[1]) <= _REF_CLOSE_CACHE_TTL_SECONDS:
        return cached[0]
    ref = resolve_ref_close_for_symbol_date(key[0], trade_date)
    _REF_CLOSE_CACHE[key] = (ref, now)
    return ref


def _build_tick_row_from_stream(symbol: str, entry_id: str, fields: dict[str, str], *,
                                fence_filter: int | None = None,
                                ref_close: float | None = None):
    """Return IntradayTick-ready dict or None if dropped."""
    source = str(fields.get('source') or 'rest')
    leader_fence = _safe_int(fields.get('leader_fence'), 0)
    if fence_filter is not None and source == 'dnse_ws' and leader_fence and leader_fence < fence_filter:
        return None
    ts = _parse_iso_ts(fields.get('timestamp'))
    if ts is None:
        return None
    # PRICE-SCALE-FIX-1227: normalize TRƯỚC khi build dedup key/seq (seq đọc row['price']).
    from market_data.pricing import normalize_price_str

    price = normalize_price_str(fields.get('price'), ref_close)
    volume = _safe_int(fields.get('volume'), 0)
    match_type = str(fields.get('match_type') or '')
    try:
        from market_data.session_phase import normalize_tick_side

        _norm_side, _phase = normalize_tick_side(fields.get('side'), ts, match_type)
        side = _norm_side if _norm_side in {'BUY', 'SELL'} else 'UNKNOWN'
    except Exception:
        side = _normalize_side(fields.get('side'))
    if source == 'dnse_ws':
        dedup_key = f"ws:{symbol}:{entry_id}"
    else:
        # B4 #4: REST/existing path uses rest: prefix
        from market_data.tick_dedup import build_rest_dedup_key

        dedup_key = build_rest_dedup_key(
            symbol=symbol,
            timestamp=ts,
            price=price,
            volume=volume,
            side=side,
            match_type=match_type,
            source=source,
            seq_in_key=0,
        )
    return {
        'symbol': symbol,
        'timestamp': ts,
        'price': price,
        'volume': volume,
        'side': side,
        'match_type': match_type,
        'source': source,
        'dedup_key': dedup_key,
    }


def _upsert_tick_rows(rows: list[dict[str, Any]]) -> int:
    if not rows:
        return 0
    from market_data.models import IntradayTick

    objs = [IntradayTick(**r) for r in rows]
    try:
        created = IntradayTick.objects.bulk_create(objs, ignore_conflicts=True, batch_size=500)
        return len(created)
    except Exception:
        # fallback per-row; raise if any row fails so caller does NOT XACK (X4)
        n = 0
        failed = 0
        for obj in objs:
            try:
                obj.save()
                n += 1
            except Exception:
                failed += 1
        if failed:
            raise RuntimeError(f'dnse_ws bridge upsert partial failure failed={failed} ok={n}')
        return n

def bridge_consume_once(r, *, group: str = BRIDGE_GROUP, consumer: str | None = None,
                        count: int = 200, block_ms: int | None = 1000, claim_idle_ms: int = 30000,
                        stream_keys: list[str] | None = None,
                        max_fence_by_symbol: dict[str, int] | None = None) -> dict[str, int]:
    """One bridge cycle: XAUTOCLAIM pending + XREADGROUP new + upsert + XACK.

    Trả về thống kê để test/evidence.
    """
    # Stable per-host name; concurrent bridges share it safely via idempotent dedup_key upserts.
    consumer = consumer or f"{BRIDGE_CONSUMER_PREFIX}-{socket.gethostname()}"
    stats = {'read': 0, 'claimed': 0, 'upserted': 0, 'acked': 0, 'skipped': 0, 'dead_letter': 0}
    if stream_keys is None:
        stream_keys = sorted({k.decode('utf-8') if isinstance(k, (bytes, bytearray)) else str(k)
                              for k in r.scan_iter(match='vninvest:ticks:*', count=200)})
    if not stream_keys:
        return stats

    # ensure groups
    for sk in stream_keys:
        try:
            ensure_consumer_group(r, sk, group=group)
        except Exception as exc:
            logger.warning('dnse_ws bridge ensure group failed key=%s: %s', sk, exc)

    # 1) claim pending (dead consumer)
    pending_entries: list[tuple[str, str, dict[str, str]]] = []
    for sk in stream_keys:
        try:
            # redis-py >=4: xautoclaim(name, groupname, consumername, min_idle_time, start_id='0-0', count=None)
            res = r.xautoclaim(sk, group, consumer, min_idle_time=claim_idle_ms, start_id='0-0', count=count)
            # res can be (next_start_id, [(id, fields), ...], [deleted_ids]) or (next, entries)
            entries = res[1] if isinstance(res, (list, tuple)) and len(res) >= 2 else []
            for entry_id, fields in (entries or []):
                if entry_id is None:
                    continue
                pending_entries.append((sk, _entry_id_str(entry_id), _decode_stream_fields(fields)))
        except Exception as exc:
            # fallback: xpending_range + xclaim (older redis)
            try:
                pending = r.xpending_range(sk, group, min='-', max='+', count=count)
                ids = [p['message_id'] for p in (pending or []) if p.get('time_since_delivered', 0) >= claim_idle_ms]
                if ids:
                    claimed = r.xclaim(sk, group, consumer, min_idle_time=claim_idle_ms, message_ids=ids)
                    for entry_id, fields in (claimed or []):
                        pending_entries.append((sk, _entry_id_str(entry_id), _decode_stream_fields(fields)))
            except Exception:
                logger.debug('dnse_ws bridge xautoclaim/xclaim failed key=%s: %s', sk, exc)

    stats['claimed'] = len(pending_entries)

    # 2) read new
    new_entries: list[tuple[str, str, dict[str, str]]] = []
    try:
        streams = {sk: '>' for sk in stream_keys}
        # X3: block=0 means "block forever" in Redis; treat 0 as no-block.
        xread_block = None if (block_ms is None or block_ms == 0) else int(block_ms)
        res = r.xreadgroup(group, consumer, streams, count=count, block=xread_block)
        # res: [(stream_key, [(id, {field:val})...]), ...]
        for sk_raw, entries in (res or []):
            sk = sk_raw.decode('utf-8') if isinstance(sk_raw, (bytes, bytearray)) else str(sk_raw)
            for entry_id, fields in (entries or []):
                new_entries.append((sk, _entry_id_str(entry_id), _decode_stream_fields(fields)))
    except Exception as exc:
        logger.warning('dnse_ws bridge xreadgroup failed: %s', exc)

    stats['read'] = len(new_entries)

    # 3) upsert + ack per stream
    all_entries = pending_entries + new_entries
    by_stream: dict[str, list[tuple[str, dict[str, str]]]] = {}
    for sk, entry_id, fields in all_entries:
        by_stream.setdefault(sk, []).append((entry_id, fields))

    for sk, entries in by_stream.items():
        symbol = _stream_symbol_from_key(sk)
        rows: list[dict[str, Any]] = []
        row_ids: list[str] = []
        ack_ids: list[str] = []
        fence_filter = (max_fence_by_symbol or {}).get(symbol)
        rest_seen: dict[tuple, int] = {}
        for entry_id, fields in entries:
            try:
                ref_close = _get_ref_close_cached(symbol, _parse_iso_ts(fields.get('timestamp')))
                row = _build_tick_row_from_stream(symbol, entry_id, fields, fence_filter=fence_filter, ref_close=ref_close)
            except Exception as exc:
                stats['dead_letter'] += 1
                logger.warning('dnse_ws bridge dead-letter entry=%s err=%s', entry_id, type(exc).__name__)
                ack_ids.append(entry_id)  # ack poison entry so the batch cannot stall
                continue
            if row is None:
                stats['dead_letter'] += 1
                ack_ids.append(entry_id)  # ack dropped/invalid to avoid poison
                continue
            # X8: REST rows need stable per-batch seq to avoid swallowing same-tuple ticks
            if str(row.get('dedup_key', '')).startswith('rest:'):
                base = (row.get('symbol'), str(row.get('timestamp')), str(row.get('price')), str(row.get('volume')), row.get('side'), row.get('match_type'), row.get('source'))
                seq = rest_seen.get(base, 0)
                rest_seen[base] = seq + 1
                from market_data.tick_dedup import build_rest_dedup_key
                row['dedup_key'] = build_rest_dedup_key(
                    symbol=row['symbol'], timestamp=row['timestamp'], price=row['price'], volume=row['volume'],
                    side=row['side'], match_type=row['match_type'], source=row['source'], seq_in_key=seq,
                )
            rows.append(row)
            row_ids.append(entry_id)
        upsert_ok = True
        if rows:
            try:
                stats['upserted'] += _upsert_tick_rows(rows)
            except Exception as exc:
                upsert_ok = False
                logger.warning('dnse_ws bridge upsert failed key=%s: %s (pending kept for retry)', sk, exc)
        if upsert_ok:
            ack_ids.extend(row_ids)
        # X4: ACK only after successful DB write; failed rows stay pending for XAUTOCLAIM retry.
        if ack_ids:
            try:
                r.xack(sk, group, *ack_ids)
                stats['acked'] += len(ack_ids)
            except Exception as exc:
                logger.warning('dnse_ws bridge xack failed key=%s: %s', sk, exc)
    return stats

# ---- vnbroker client adapter (thin, injectable) ----

class _WsClientProtocol:
    """Minimal protocol for tests/fakes."""

    async def connect(self):  # pragma: no cover - real client
        raise NotImplementedError

    async def subscribe(self, channels):  # pragma: no cover
        raise NotImplementedError

    async def disconnect(self):  # pragma: no cover
        raise NotImplementedError

    async def run_until_stopped(self):  # pragma: no cover
        raise NotImplementedError


def _build_vnbroker_client(*, api_key: str, api_secret: str, on_message: Callable[[dict[str, Any]], None]):
    """Build real vnbroker DNSEWebSocketClient. Import lazily (only on VPS with vnbroker).

    vnbroker 3.12.0 public API: `on_message(channel, data)` chỉ nhận data frame
    (control frame do lib xử lý nội bộ). Data-watchdog đếm ngay trong forward này
    qua `DNSEWSService._on_message` — không bọc private transport nữa.
    """
    from vnbroker.connector.dnse.core.config import DNSEConfig  # type: ignore
    from vnbroker.connector.dnse.websocket import DNSEWebSocketClient  # type: ignore

    def _forward_message(msg_type, data):
        try:
            on_message({'T': msg_type, 'data': data})
        except Exception:
            logger.warning('dnse_ws message handler failed T=%s', msg_type)

    return DNSEWebSocketClient(
        DNSEConfig(api_key=api_key, api_secret=api_secret),
        on_message=_forward_message,
    )


# ---- main service ----

@dataclass
class DNSEWSService:
    cfg: dict[str, Any]
    redis: Any
    client_factory: Callable[..., Any] | None = None
    now_fn: Callable[[], float] = time.time
    sleep_fn: Callable[[float], None] = time.sleep

    leader: LeaderLock | None = None
    writer: StreamWriter | None = None
    _stop: threading.Event = field(default_factory=threading.Event)
    _last_data_frame_ts: float = 0.0
    _connected_since: float = 0.0
    _reconnects: int = 0
    _last_gap_at: float = 0.0
    _symbols: list[str] = field(default_factory=list)

    def stop(self):
        self._stop.set()

    def _log(self, msg: str, *args):
        logger.info('dnse_ws ' + msg, *args)

    def _metric_heartbeat(self):
        _metrics_set(self.redis, HEARTBEAT_KEY, _now_ts())
        if self._last_data_frame_ts:
            _metrics_set(self.redis, LAST_FRAME_AGE_KEY, max(0, int(self.now_fn() - self._last_data_frame_ts)))

    def _resolve_credentials(self) -> tuple[str | None, str | None]:
        try:
            from identity_access.broker_credentials import resolve_dnse_credentials

            resolved = resolve_dnse_credentials('realtime')
            if resolved is None:
                return None, None
            return resolved[0], resolved[1]
        except Exception as exc:
            logger.warning('dnse_ws credential resolve failed: %s', exc)
            return None, None

    def _should_run(self) -> tuple[bool, str]:
        if not self.cfg.get('enabled', False):
            return False, 'DNSE_WS_DISABLED'
        if not ws_session_allows(cfg=self.cfg):
            return False, 'DNSE_WS_SESSION_CLOSED'
        return True, 'ok'

    def _acquire_leader(self) -> bool:
        ttl = int(self.cfg['leader_lock_ttl'])
        self.leader = LeaderLock(redis=self.redis, ttl_seconds=ttl)
        ok = self.leader.acquire()
        if ok:
            _metrics_set(self.redis, LEADER_METRIC_KEY, self.leader.holder_name)
            self._log('DNSE_WS_LEADER_ACQUIRED holder=%s fence=%s', self.leader.holder_name, self.leader.fence)
        else:
            self._log('DNSE_WS_LEADER_NOT_ACQUIRED')
        return ok

    def _renew_or_lose(self) -> bool:
        if not self.leader:
            return False
        ok = self.leader.renew()
        if not ok:
            self._log('DNSE_WS_LEADER_LOST holder=%s', self.leader.holder_name)
        else:
            _metrics_set(self.redis, LEADER_METRIC_KEY, self.leader.holder_name)
        return ok

    def _build_stream_fields(self, symbol: str, payload: dict[str, Any]) -> dict[str, str]:
        # canonical schema + additive source/leader_fence (REST writer schema)
        raw_ts = (
            payload.get('time') or payload.get('transactTime')
            or payload.get('multicastReceiveTime') or payload.get('timestamp')
            or payload.get('ts')
        )
        ts_iso, time_str = _frame_time_fields(raw_ts)
        price = payload.get('matchPrice') or payload.get('price') or payload.get('p') or 0
        volume = payload.get('matchQtty') or payload.get('volume') or payload.get('qtty') or payload.get('q') or 0
        try:
            volume_int = int(float(volume or 0))
        except Exception:
            volume_int = 0
        match_type = _match_type_from_payload(payload)
        side = str(payload.get('side') or '').lower()
        if match_type in {'HALT', 'CLOSED'}:
            side = ''
        return {
            'symbol': symbol,
            'timestamp': ts_iso,
            'time': time_str,
            'price': str(price),
            'volume': str(volume_int),
            'side': side,
            # boardId KHONG phai match type; tradingSessionId da map ATO/ATC/NormalMatch/HALT/CLOSED
            'match_type': match_type,
            'source': 'dnse_ws',
            'leader_fence': str(self.leader.fence if self.leader else 0),
        }

    def _build_depth_fields(self, symbol: str, payload: dict[str, Any]) -> dict[str, str] | None:
        bid = payload.get('bid')
        offer = payload.get('offer')
        if bid is None and offer is None:
            top = payload.get('top_price') or payload.get('topPrice')
            if isinstance(top, dict):
                bid = top.get('bid')
                offer = top.get('offer')
        if bid is None and offer is None:
            bid = payload.get('bids')
            offer = payload.get('asks')
        if bid is None and offer is None:
            return None
        raw_ts = payload.get('time') or payload.get('multicastReceiveTime') or payload.get('timestamp')
        dt = _frame_datetime(raw_ts)
        updated_at = (dt.astimezone(VN_TZ) if dt else datetime.now(dt_timezone.utc)).isoformat()
        return {
            'symbol': symbol,
            'source': 'dnse_ws',
            'leader_fence': str(self.leader.fence if self.leader else 0),
            'updated_at': updated_at,
            # S7 depth_source.py: _decode (json -> ast.literal_eval) + _map_level(price, qtty)
            'bid': str(bid if bid is not None else []),
            'offer': str(offer if offer is not None else []),
        }
    def _on_message(self, payload: dict[str, Any]) -> None:
        # data-frame watchdog stamp (control frames are handled inside vnbroker)
        self._last_data_frame_ts = self.now_fn()
        if not isinstance(payload, dict):
            return
        data = payload.get('data') if isinstance(payload.get('data'), dict) else payload
        if not isinstance(data, dict):
            return
        msg_type = str(payload.get('T') or data.get('T') or '').lower()
        symbol = str(data.get('symbol') or data.get('s') or '').upper()
        if not symbol:
            return
        is_quote = (
            msg_type in {'q', 'quote', 'top_price'}
            or any(k in data for k in ('bid', 'offer', 'bids', 'asks'))
            or isinstance(data.get('top_price'), dict)
            or isinstance(data.get('topPrice'), dict)
        )
        if is_quote:
            depth_fields = self._build_depth_fields(symbol, data)
            if depth_fields and self.writer:
                self.writer.enqueue_depth(symbol, depth_fields)
                _metrics_incr(self.redis, 'core:1:metrics:dnse_ws:frames_quote', 1)
            else:
                _metrics_incr(self.redis, 'core:1:metrics:dnse_ws:depth_dropped', 1)
            return
        is_trade = any(k in data for k in ('matchPrice', 'matchQtty', 'price', 'volume'))
        if not is_trade:
            _metrics_incr(self.redis, 'core:1:metrics:dnse_ws:frames_skipped', 1)
            global _last_skipped_log_ts
            now_ts = self.now_fn()
            if _last_skipped_log_ts is None or (now_ts - _last_skipped_log_ts) >= 60:
                _last_skipped_log_ts = now_ts
                logger.info('dnse_ws frames_skipped keys=%s msg_type=%s', sorted(data.keys()), msg_type)
            return
        if self.writer:
            self.writer.enqueue_tick(symbol, self._build_stream_fields(symbol, data))
            _metrics_incr(self.redis, 'core:1:metrics:dnse_ws:frames_trade', 1)
    def _subscription_batches(self) -> list[dict[str, Any]]:
        """Build subscribe batches matching vnbroker DNSEWebSocketClient.subscribe(channels, symbols, board_id=...)."""
        symbols = [s.upper() for s in (self.cfg.get('hot_symbols') or []) if str(s).strip()]
        self._symbols = symbols
        boards = [b.upper() for b in (self.cfg.get('boards') or ['G1']) if str(b).strip()]
        channels_per_symbol = max(1, int(self.cfg.get('channels_per_symbol') or 2))
        max_symbols = max(1, int(self.cfg.get('max_symbols_per_conn') or 50))
        # aliases per vnbroker 3.12.0 CHANNEL_ALIASES: trade->tick, quote->top_price
        channel_aliases = ['trade_extra']  # te frame co side; trade tran khong co side
        if channels_per_symbol >= 2:
            channel_aliases.append('quote')

        batches: list[dict[str, Any]] = []
        for board in boards:
            for i in range(0, len(symbols), max_symbols):
                chunk = symbols[i:i + max_symbols]
                if chunk:
                    batches.append({'channels': list(channel_aliases), 'symbols': chunk, 'board_id': board})
        return batches or [{'channels': list(channel_aliases), 'symbols': [], 'board_id': boards[0] if boards else 'G1'}]

    def _client_is_async(self, client) -> bool:
        return any(asyncio_iscoro(getattr(client, name, None)) for name in ('connect', 'run_until_stopped'))

    def _call_maybe_async(self, fn, *args, **kwargs):
        res = fn(*args, **kwargs)
        if asyncio_iscoro(res):
            import asyncio
            return asyncio.run(_await_one(res))
        return res

    def _disconnect_client(self, client) -> None:
        for name in ('disconnect', 'close', 'stop'):
            fn = getattr(client, name, None)
            if callable(fn):
                try:
                    self._call_maybe_async(fn)
                except Exception:
                    pass
                return

    def _drain_client_messages(self, client, *, limit: int = 500) -> int:
        # for fake/sync clients that expose poll_message()
        fn = getattr(client, 'poll_message', None)
        if not callable(fn):
            return 0
        n = 0
        for _ in range(limit):
            msg = fn()
            if msg is None:
                break
            self._on_message(msg)
            n += 1
        return n

    def _run_one_connection_cycle(self) -> str:
        """One connect+subscribe+run cycle. Returns reason string."""
        ok, reason = self._should_run()
        if not ok:
            return reason

        api_key, api_secret = self._resolve_credentials()
        if not api_key or not api_secret:
            self._log('DNSE_WS_NO_CREDENTIALS')
            _metrics_set(self.redis, 'core:1:metrics:dnse_ws:no_credentials', 1)
            return 'no_credentials'

        factory = self.client_factory or (lambda **kw: _build_vnbroker_client(**kw))
        client = factory(api_key=api_key, api_secret=api_secret, on_message=self._on_message)

        batches = self._subscription_batches()
        total_wire = 0
        for b in batches:
            if isinstance(b, dict):
                if b.get('symbols'):
                    total_wire += len(b.get('channels', []))
            elif b:
                total_wire += len(b)
        if total_wire == 0:
            self._log('DNSE_WS_NO_CHANNELS')
            return 'no_channels'

        self._connected_since = self.now_fn()
        self._last_data_frame_ts = self.now_fn()
        _metrics_set(self.redis, CONNECTIONS_KEY, 1)

        is_async = any(asyncio_iscoro(getattr(client, n, None)) for n in ('connect', 'subscribe', 'run_until_stopped'))
        try:
            if is_async:
                import asyncio
                return asyncio.run(self._run_one_connection_cycle_async(client, batches, total_wire))
            connect_fn = getattr(client, 'connect', None)
            if callable(connect_fn):
                connect_fn()
            self._log('DNSE_WS_CONNECTED channels=%s symbols=%s', total_wire, len(self._symbols))
            sub_fn = getattr(client, 'subscribe', None)
            if callable(sub_fn):
                for batch in batches:
                    self._call_subscribe(sub_fn, batch)
            _metrics_set(self.redis, SUBSCRIPTIONS_KEY, total_wire)
            self._log('DNSE_WS_SUBSCRIBED count=%s', total_wire)
            return self._pump_client(client)
        finally:
            _metrics_set(self.redis, CONNECTIONS_KEY, 0)
            try:
                if is_async:
                    import asyncio
                    disc = getattr(client, 'disconnect', None) or getattr(client, 'close', None) or getattr(client, 'stop', None)
                    if callable(disc):
                        res = disc()
                        if asyncio_iscoro(res):
                            try:
                                asyncio.run(_await_one(res))
                            except Exception:
                                pass
                else:
                    self._disconnect_client(client)
            except Exception:
                pass

    def _call_subscribe(self, sub_fn, batch):
        """Support vnbroker subscribe(channels,symbols,board_id=...) and legacy fake subscribe(batch)."""
        if isinstance(batch, dict):
            channels = list(batch.get('channels') or [])
            symbols = list(batch.get('symbols') or [])
            board_id = str(batch.get('board_id') or 'G1')
            if not symbols or not channels:
                return
            try:
                sub_fn(channels, symbols, board_id=board_id)
            except TypeError:
                sub_fn(channels)
        else:
            if batch:
                sub_fn(batch)

    async def _run_one_connection_cycle_async(self, client, batches, total_wire) -> str:
        import asyncio
        connect_fn = getattr(client, 'connect', None)
        if callable(connect_fn):
            res = connect_fn()
            if asyncio_iscoro(res):
                await res
        self._log('DNSE_WS_CONNECTED channels=%s symbols=%s', total_wire, len(self._symbols))
        sub_fn = getattr(client, 'subscribe', None)
        if callable(sub_fn):
            for batch in batches:
                if isinstance(batch, dict):
                    channels = list(batch.get('channels') or [])
                    symbols = list(batch.get('symbols') or [])
                    board_id = str(batch.get('board_id') or 'G1')
                    if not symbols or not channels:
                        continue
                    try:
                        res = sub_fn(channels, symbols, board_id=board_id)
                    except TypeError:
                        res = sub_fn(channels)
                else:
                    if not batch:
                        continue
                    res = sub_fn(batch)
                if asyncio_iscoro(res):
                    await res
        _metrics_set(self.redis, SUBSCRIPTIONS_KEY, total_wire)
        self._log('DNSE_WS_SUBSCRIBED count=%s', total_wire)
        run_fn = getattr(client, 'run_until_stopped', None)
        task = asyncio.create_task(run_fn()) if callable(run_fn) else None
        try:
            return await self._pump_client_async(client, task)
        finally:
            if task and not task.done():
                task.cancel()
                try:
                    await task
                except Exception:
                    pass

    async def _pump_client_async(self, client, runner_task) -> str:
        import asyncio
        watchdog = int(self.cfg.get('data_watchdog_seconds') or 600)
        reconnect_after = float(self.cfg.get('reconnect_before_hours') or 7.5) * 3600.0
        renew_every = max(1, int(self.cfg.get('leader_renew_seconds') or 10))
        next_renew = self.now_fn()
        next_hb = self.now_fn()
        while not self._stop.is_set():
            now = self.now_fn()
            ok, reason = self._should_run()
            if not ok:
                self._log('DNSE_WS_STOP reason=%s', reason)
                return reason
            if now >= next_renew:
                if not self._renew_or_lose():
                    return 'leader_lost'
                next_renew = now + renew_every
            if now >= next_hb:
                self._metric_heartbeat()
                next_hb = now + 30
            if ws_continuous_trading_open(now, cfg=self.cfg):
                if self._last_data_frame_ts and (now - self._last_data_frame_ts) > watchdog:
                    self._log('DNSE_WS_WATCHDOG_TIMEOUT age=%ss', int(now - self._last_data_frame_ts))
                    return 'watchdog_timeout'
            else:
                # ngoài Continuous: trượt mốc data-frame, không reconnect, không catch-up REST
                self._last_data_frame_ts = now
            if self._connected_since and (now - self._connected_since) >= reconnect_after:
                self._log('DNSE_WS_PROACTIVE_RECONNECT age=%ss', int(now - self._connected_since))
                return 'proactive_reconnect'
            self._drain_client_messages(client)
            if runner_task and runner_task.done():
                exc = runner_task.exception() if not runner_task.cancelled() else None
                if exc:
                    self._log('DNSE_WS_CLIENT_ERROR err=%s', exc)
                    return 'client_error'
                return 'client_stopped'
            await asyncio.sleep(0.2)
        return 'stopped'

    def _pump_client(self, client) -> str:
        watchdog = int(self.cfg.get('data_watchdog_seconds') or 600)
        reconnect_after = float(self.cfg.get('reconnect_before_hours') or 7.5) * 3600.0
        renew_every = max(1, int(self.cfg.get('leader_renew_seconds') or 10))
        next_renew = self.now_fn()
        next_hb = self.now_fn()

        # if client has blocking run_until_stopped (async), run it in thread and monitor
        run_fn = getattr(client, 'run_until_stopped', None)
        runner_thread = None
        runner_err: list[BaseException] = []
        if callable(run_fn):
            def _runner():
                try:
                    self._call_maybe_async(run_fn)
                except BaseException as exc:  # noqa: BLE001
                    runner_err.append(exc)
            runner_thread = threading.Thread(target=_runner, name='dnse-ws-client-run', daemon=True)
            runner_thread.start()

        while not self._stop.is_set():
            now = self.now_fn()

            # session gate / enabled
            ok, reason = self._should_run()
            if not ok:
                self._log('DNSE_WS_STOP reason=%s', reason)
                return reason

            # renew leader
            if now >= next_renew:
                if not self._renew_or_lose():
                    return 'leader_lost'
                next_renew = now + renew_every

            # heartbeat metric
            if now >= next_hb:
                self._metric_heartbeat()
                next_hb = now + 30

            # watchdog data-frame theo pha: chỉ bắn trong Continuous; ngoài pha trượt mốc
            if ws_continuous_trading_open(now, cfg=self.cfg):
                if self._last_data_frame_ts and (now - self._last_data_frame_ts) > watchdog:
                    self._log('DNSE_WS_WATCHDOG_TIMEOUT age=%ss', int(now - self._last_data_frame_ts))
                    return 'watchdog_timeout'
            else:
                self._last_data_frame_ts = now

            # proactive reconnect
            if self._connected_since and (now - self._connected_since) >= reconnect_after:
                self._log('DNSE_WS_PROACTIVE_RECONNECT age=%ss', int(now - self._connected_since))
                return 'proactive_reconnect'

            # drain fake/sync messages
            self._drain_client_messages(client)

            # client thread died?
            if runner_thread and not runner_thread.is_alive():
                if runner_err:
                    self._log('DNSE_WS_CLIENT_ERROR err=%s', runner_err[-1])
                    return 'client_error'
                return 'client_stopped'

            self.sleep_fn(0.2)

        return 'stopped'

    def run_forever(self, *, max_cycles: int | None = None, max_seconds: float | None = None) -> str:
        """Outer supervisor loop. Returns last reason."""
        start = self.now_fn()
        cycles = 0
        reason = 'not_started'
        try:
            ok, reason = self._should_run()
            if not ok:
                self._log('DNSE_WS_SKIP reason=%s', reason)
                return reason
            if not self._acquire_leader():
                return 'not_leader'

            self.writer = StreamWriter(self.redis,
                                       maxlen=int(self.cfg.get('stream_maxlen_ticks') or 500),
                                       max_queue=int(self.cfg.get('writer_queue_max') or 5000),
                                       memory_guard_mb=int(self.cfg.get('redis_memory_guard_mb') or 512),
                                       max_stream_keys=int(self.cfg.get('max_stream_keys') or 200))
            self.writer.start()

            backoff = 1.0
            while not self._stop.is_set():
                if max_cycles is not None and cycles >= max_cycles:
                    return reason
                if max_seconds is not None and (self.now_fn() - start) >= max_seconds:
                    return 'max_seconds'
                ok, reason = self._should_run()
                if not ok:
                    self._log('DNSE_WS_EXIT reason=%s', reason)
                    return reason
                if not self._renew_or_lose():
                    return 'leader_lost'

                before = self.now_fn()
                try:
                    reason = self._run_one_connection_cycle()
                except Exception as exc:  # R2-M1: connect/subscribe errors go to backoff, not task crash
                    reason = 'cycle_error'
                    self._log('DNSE_WS_CYCLE_ERROR type=%s err=%s', type(exc).__name__, str(exc)[:200])
                cycles += 1
                if reason in {'leader_lost', 'DNSE_WS_DISABLED', 'DNSE_WS_SESSION_CLOSED', 'stopped', 'max_seconds'}:
                    return reason
                # gap detection (X5: proactive reconnect is healthy rollover, not a data gap)
                disconnected_for = max(0.0, self.now_fn() - before)
                frame_gap = max(0.0, self.now_fn() - self._last_data_frame_ts) if self._last_data_frame_ts else disconnected_for
                gap_threshold = float(self.cfg.get('gap_threshold_seconds') or 60)
                is_proactive = reason == 'proactive_reconnect'
                # Catch up from the last real message, not from the length of a healthy cycle (X5).
                should_catchup = frame_gap >= gap_threshold or reason in {'watchdog_timeout', 'client_error', 'client_stopped'}
                if is_proactive and not should_catchup:
                    self._log('DNSE_WS_PROACTIVE_RECONNECT_NO_GAP frame_gap=%.1fs threshold=%.1fs', frame_gap, gap_threshold)
                if should_catchup:
                    self._last_gap_at = self.now_fn()
                    self._log('DNSE_WS_GAP_DETECTED reason=%s disconnected_for=%.1fs frame_gap=%.1fs', reason, disconnected_for, frame_gap)
                    try:
                        self._enqueue_gap_catchup(frame_gap=frame_gap, gap_threshold=gap_threshold)
                    except Exception as exc:
                        logger.warning('dnse_ws gap catchup enqueue failed: %s', exc)
                        _metrics_incr(self.redis, 'core:1:metrics:dnse_ws:gap_catchup:enqueue_failed', 1)

                # reconnect backoff with jitter
                self._reconnects += 1
                _metrics_incr(self.redis, RECONNECTS_KEY, 1)
                jitter = 0.9 + (0.2 * ((self._reconnects % 10) / 10.0))
                self.sleep_fn(min(backoff, 30.0) * jitter)
                backoff = min(backoff * 2.0, 30.0)
                # reset backoff on long healthy cycle
                if disconnected_for > 60:
                    backoff = 1.0
            return reason
        finally:
            try:
                if self.writer:
                    self.writer.stop()
            except Exception:
                pass
            try:
                _metrics_set(self.redis, CONNECTIONS_KEY, 0)
            except Exception:
                pass
            try:
                if self.leader:
                    self.leader.release()
            except Exception:
                pass



    def _enqueue_gap_catchup(self, *, frame_gap: float, gap_threshold: float) -> dict[str, Any]:
        """S9: enqueue gap catch-up task (dedupe at enqueue). Never block pump."""
        from vninvest_core.celery import app as celery_app
        from vninvest_core.queue_policy import resolve_queue

        symbols = list(self._symbols or self.cfg.get('hot_symbols') or [])
        max_symbols = max(1, int(self.cfg.get('gap_catchup_max_symbols') or 20))
        symbols = symbols[:max_symbols]
        trade_date = datetime.now().strftime('%Y-%m-%d')
        base_ts = float(self._last_data_frame_ts or self.now_fn())
        gap_window_start = int(base_ts // max(float(gap_threshold or 60), 1.0) * max(float(gap_threshold or 60), 1.0))
        enqueued = 0
        deduped = 0
        for symbol in symbols:
            dedupe_key = f'dnse:ws:gap:enqueued:{symbol}:{trade_date}:{gap_window_start}'
            try:
                if self.redis is not None:
                    ok = self.redis.set(dedupe_key, '1', nx=True, ex=120)
                    if not ok:
                        _metrics_incr(self.redis, 'core:1:metrics:dnse_ws:gap_catchup:deduped', 1)
                        deduped += 1
                        continue
            except Exception:
                # fail-open: still try to enqueue (single-flight in task is the safety net)
                pass
            try:
                queue = resolve_queue('market_data.tasks.dnse_ws_gap_catchup', default='realtime_catchup')
                celery_app.send_task(
                    'market_data.tasks.dnse_ws_gap_catchup',
                    kwargs={'symbols': [symbol], 'gap_seconds': float(frame_gap), 'trade_date': trade_date},
                    queue=queue,
                )
                _metrics_incr(self.redis, 'core:1:metrics:dnse_ws:gap_catchup:enqueued', 1)
                enqueued += 1
            except Exception as exc:
                logger.warning('dnse_ws gap catchup enqueue failed symbol=%s err=%s', symbol, exc)
                _metrics_incr(self.redis, 'core:1:metrics:dnse_ws:gap_catchup:enqueue_failed', 1)
        return {'enqueued': enqueued, 'deduped': deduped, 'symbols': symbols, 'gap_window_start': gap_window_start}
    def _run_gap_catchup(self, *, disconnected_for: float) -> dict[str, Any]:
        """Gap catch-up (AC6). Budget/circuit/routing guarded."""
        from market_data.provider_budget import ProviderBudgetExhausted
        from market_data.vnbroker_adapter import _fetch_intraday_frame, fetch_intraday_tape_history

        symbols = list(self._symbols or self.cfg.get('hot_symbols') or [])
        max_symbols = max(1, int(self.cfg.get('gap_catchup_max_symbols') or 20))
        symbols = symbols[:max_symbols]
        gap_seconds = float(disconnected_for)
        threshold_long = 15 * 60
        out = {'symbols': symbols, 'gap_seconds': gap_seconds, 'deferred': 0, 'fetched': 0, 'upserted': 0}
        api_key, api_secret = self._resolve_credentials()

        for symbol in symbols:
            try:
                if gap_seconds < threshold_long:
                    # short gap: use _fetch_intraday_frame (has budget/circuit/routing gates) - K2
                    frame, source = _fetch_intraday_frame(symbol, page_size=50)
                    if frame is not None:
                        out['fetched'] += 1
                else:
                    # long gap: full-day tape history with catchup priority across both acquire points
                    today = datetime.now().strftime('%Y-%m-%d')
                    rows = fetch_intraday_tape_history(symbol, today, api_key=api_key, api_secret=api_secret, source='dnse_rest_catchup', priority='catchup')
                    # filter by gap_start
                    gap_start = datetime.fromtimestamp(self.now_fn() - gap_seconds, tz=dt_timezone.utc)
                    filtered = []
                    for row in (rows or []):
                        ts = row.get('timestamp')
                        if ts is None:
                            continue
                        if isinstance(ts, str):
                            ts_parsed = _parse_iso_ts(ts)
                        else:
                            ts_parsed = ts
                        if ts_parsed is None:
                            continue
                        if ts_parsed >= gap_start:
                            filtered.append(row)
                    # upsert with rest: prefix dedup (B4 #4) + stable seq per batch (X8)
                    tick_rows = []
                    from market_data.tick_dedup import build_rest_dedup_key
                    rest_seen: dict[tuple, int] = {}
                    for rrow in filtered:
                        ts_val = rrow.get('timestamp')
                        if isinstance(ts_val, str):
                            ts_val = _parse_iso_ts(ts_val)
                        side = str(rrow.get('side') or '').upper()
                        match_type = str(rrow.get('match_type') or '')
                        source = str(rrow.get('source') or 'dnse_rest_catchup')
                        base = (symbol.upper(), str(ts_val), str(rrow.get('price')), str(int(rrow.get('volume') or 0)), side, match_type, source)
                        seq = rest_seen.get(base, 0)
                        rest_seen[base] = seq + 1
                        dedup_key = build_rest_dedup_key(
                            symbol=symbol,
                            timestamp=ts_val,
                            price=rrow.get('price'),
                            volume=rrow.get('volume'),
                            side=side,
                            match_type=match_type,
                            source=source,
                            seq_in_key=seq,
                        )
                        tick_rows.append({
                            'symbol': symbol.upper(),
                            'timestamp': ts_val,
                            'price': rrow.get('price'),
                            'volume': int(rrow.get('volume') or 0),
                            'side': _normalize_side(rrow.get('side')),
                            'match_type': match_type,
                            'source': source,
                            'dedup_key': dedup_key,
                        })
                    out['fetched'] += len(filtered)
                    out['upserted'] += _upsert_tick_rows(tick_rows)
            except ProviderBudgetExhausted as exc:
                out['deferred'] += 1
                _metrics_set(self.redis, GAP_PENDING_KEY, out['deferred'])
                logger.warning('DNSE_WS_GAP_CATCHUP_DEFERRED symbol=%s err=%s', symbol, exc)
                break
            except Exception as exc:
                logger.warning('dnse_ws gap catchup symbol=%s failed: %s', symbol, exc)
        _metrics_set(self.redis, GAP_PENDING_KEY, out['deferred'])
        return out

def asyncio_iscoro(fn):
    import inspect
    return inspect.iscoroutine(fn) or inspect.iscoroutinefunction(fn)


async def _await_one(coro):
    return await coro


