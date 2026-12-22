from __future__ import annotations

import json
import logging
import time
from typing import Any

from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

SAMPLE_KEY_PREFIX = 'core:1:metrics:queue:samples:'
SAMPLER_HEARTBEAT_KEY = 'core:1:metrics:queue:sampler_heartbeat'
DEPTH_ERROR_METRIC = 'core:1:metrics:queue:depth_error'


def _redis_client():
    import redis as redis_module

    broker_url = getattr(settings, 'CELERY_BROKER_URL', None) or getattr(settings, 'REDIS_URL', None)
    if not broker_url:
        return None
    return redis_module.from_url(broker_url, socket_connect_timeout=2, socket_timeout=2)


def _queue_names() -> list[str]:
    try:
        from vninvest_core.queue_policy import QUEUE_NAMES

        return [str(x) for x in QUEUE_NAMES]
    except Exception:
        return ['celery']


def _sample_interval_seconds() -> int:
    try:
        return max(1, int(getattr(settings, 'QUEUE_SAMPLE_INTERVAL_SECONDS', 60) or 60))
    except Exception:
        return 60


def _lag_min_span_minutes() -> float:
    try:
        return float(getattr(settings, 'QUEUE_LAG_MIN_SPAN_MIN', 5) or 5)
    except Exception:
        return 5.0


def _stall_window_min() -> int:
    try:
        return max(2, int(getattr(settings, 'QUEUE_STALL_WINDOW_MIN', 10) or 10))
    except Exception:
        return 10


def parse_sample(raw: Any) -> tuple[float, int] | None:
    try:
        s = raw.decode('utf-8', errors='replace') if isinstance(raw, (bytes, bytearray)) else str(raw)
        ts_s, depth_s = s.rsplit(':', 1)
        return float(ts_s), int(depth_s)
    except Exception:
        return None


def record_queue_depth_sample(queue_name: str, depth: int | None = None, *, now_ts: float | None = None, client=None) -> dict[str, Any]:
    """Push one sample "{ts}:{depth}" for queue. Returns record info."""
    ts = float(time.time() if now_ts is None else now_ts)
    own = client is None
    if own:
        client = _redis_client()
    if client is None:
        return {'ok': False, 'reason': 'no_redis'}
    q = str(queue_name)
    if depth is None:
        try:
            from service_ops.tasks import _get_redis_queue_depth

            depth = _get_redis_queue_depth(q)
        except Exception:
            depth = None
    if depth is None:
        return {'ok': False, 'queue': q, 'reason': 'depth_none'}
    key = f"{SAMPLE_KEY_PREFIX}{q}"
    value = f"{int(ts)}:{int(depth)}"
    try:
        pipe = client.pipeline()
        pipe.lpush(key, value)
        pipe.ltrim(key, 0, 29)
        pipe.execute()
        return {'ok': True, 'queue': q, 'ts': int(ts), 'depth': int(depth), 'key': key}
    except Exception as exc:
        logger.warning('queue sample write failed queue=%s err=%s', q, exc)
        return {'ok': False, 'queue': q, 'reason': 'redis_error'}


def read_queue_samples(queue_name: str, *, limit: int = 10, client=None) -> list[tuple[float, int]]:
    own = client is None
    if own:
        client = _redis_client()
    if client is None:
        return []
    try:
        raw = client.lrange(f"{SAMPLE_KEY_PREFIX}{queue_name}", 0, max(0, int(limit) - 1)) or []
    except Exception:
        return []
    out: list[tuple[float, int]] = []
    for item in raw:
        parsed = parse_sample(item)
        if parsed is not None:
            out.append(parsed)
    return out


def compute_queue_lag(samples: list[tuple[float, int]], *, now_ts: float | None = None) -> dict[str, Any]:
    """Compute lag status from newest-first samples.

    Upper-bound only when enough contiguous samples and real span >= min span.
    """
    min_span_min = _lag_min_span_minutes()
    interval = _sample_interval_seconds()
    max_gap = max(90.0, interval * 1.5)
    # need 10 samples
    if len(samples) < 10:
        return {
            'lag_seconds': None,
            'lag_status': 'CHUA_DO',
            'lag_reason': 'insufficient_samples',
            'drain_per_min': None,
            'span_minutes': None,
            'stalled': False,
            'sample_count': len(samples),
        }
    window = list(samples[:10])
    # ensure newest-first
    window.sort(key=lambda x: x[0], reverse=True)
    newest_ts, newest_depth = window[0]
    oldest_ts, oldest_depth = window[-1]
    span_minutes = (float(newest_ts) - float(oldest_ts)) / 60.0
    if span_minutes <= 0:
        return {
            'lag_seconds': None,
            'lag_status': 'CHUA_DO',
            'lag_reason': 'span_too_short',
            'drain_per_min': None,
            'span_minutes': round(span_minutes, 6),
            'stalled': False,
            'sample_count': len(window),
        }
    # contiguous check
    for i in range(len(window) - 1):
        gap = float(window[i][0]) - float(window[i + 1][0])
        if gap <= 0 or gap > max_gap:
            return {
                'lag_seconds': None,
                'lag_status': 'CHUA_DO',
                'lag_reason': 'gap_in_samples',
                'drain_per_min': None,
                'span_minutes': round(span_minutes, 6),
                'stalled': False,
                'sample_count': len(window),
            }
    if span_minutes < min_span_min:
        return {
            'lag_seconds': None,
            'lag_status': 'CHUA_DO',
            'lag_reason': 'span_too_short',
            'drain_per_min': None,
            'span_minutes': round(span_minutes, 6),
            'stalled': False,
            'sample_count': len(window),
        }
    if int(newest_depth) == 0:
        return {
            'lag_seconds': 0,
            'lag_status': 'OK',
            'lag_reason': None,
            'drain_per_min': round(max(0.0, (float(oldest_depth) - float(newest_depth)) / span_minutes), 6),
            'span_minutes': round(span_minutes, 6),
            'stalled': False,
            'sample_count': len(window),
        }
    drain_per_min = max(0.0, (float(oldest_depth) - float(newest_depth)) / span_minutes)
    if drain_per_min == 0.0 and int(newest_depth) > 0:
        return {
            'lag_seconds': None,
            'lag_status': 'CHUA_DO',
            'lag_reason': 'no_drain',
            'drain_per_min': 0.0,
            'span_minutes': round(span_minutes, 6),
            'stalled': True,
            'sample_count': len(window),
        }
    lag_seconds = int(float(newest_depth) / drain_per_min * 60.0) if drain_per_min > 0 else None
    return {
        'lag_seconds': lag_seconds,
        'lag_status': 'OK',
        'lag_reason': None,
        'drain_per_min': round(drain_per_min, 6),
        'span_minutes': round(span_minutes, 6),
        'stalled': False,
        'sample_count': len(window),
    }


def _depth_snapshot(client=None) -> dict[str, int | None]:
    own = client is None
    if own:
        client = _redis_client()
    depths: dict[str, int | None] = {}
    if client is None:
        for q in _queue_names():
            depths[q] = None
        return depths
    for q in _queue_names():
        try:
            depths[q] = int(client.llen(q) or 0)
        except Exception:
            depths[q] = None
    return depths


def _read_ws_metrics(client=None) -> dict[str, Any]:
    own = client is None
    if own:
        client = _redis_client()
    keys = {
        'heartbeat': 'core:1:metrics:dnse_ws:heartbeat',
        'connections': 'core:1:metrics:dnse_ws:connections',
        'subscriptions': 'core:1:metrics:dnse_ws:subscriptions',
        'reconnects_total': 'core:1:metrics:dnse_ws:reconnects_total',
        'last_frame_age_seconds': 'core:1:metrics:dnse_ws:last_frame_age_seconds',
    }
    out: dict[str, Any] = {}
    if client is None:
        return {k: None for k in keys}
    for name, key in keys.items():
        try:
            val = client.get(key)
            if val is None:
                out[name] = None
                continue
            s = val.decode('utf-8', errors='replace') if isinstance(val, (bytes, bytearray)) else str(val)
            out[name] = s
        except Exception:
            out[name] = None
    return out


def _read_circuit_snapshot() -> list[dict[str, Any]]:
    # Prefer S2 Redis state if available via market_data.vnbroker_provider_health helpers.
    out: list[dict[str, Any]] = []
    try:
        from market_data.vnbroker_provider_health import snapshot_circuits as _snapshot_circuits

        data = _snapshot_circuits()
        if isinstance(data, list):
            return data
    except Exception:
        pass
    # Fallback: DB mirror (best-effort; model thật VnbrokerProviderHealth)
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


def build_queue_observability_summary() -> dict[str, Any]:
    client = _redis_client()
    now_ts = time.time()
    depths = _depth_snapshot(client=client)
    queues: list[dict[str, Any]] = []
    for q in _queue_names():
        samples = read_queue_samples(q, limit=10, client=client)
        lag = compute_queue_lag(samples, now_ts=now_ts)
        queues.append({
            'queue': q,
            'depth': depths.get(q),
            **lag,
        })

    # budget snapshot
    budget: list[dict[str, Any]] = []
    try:
        from market_data.provider_budget import snapshot_buckets

        budget = snapshot_buckets()
    except Exception as exc:
        logger.warning('queue observability budget snapshot failed: %s', exc)
        budget = []

    circuits = _read_circuit_snapshot()
    ws = _read_ws_metrics(client=client)

    sampler_heartbeat = None
    sampler_age_seconds = None
    if client is not None:
        try:
            raw = client.get(SAMPLER_HEARTBEAT_KEY)
            if raw is not None:
                s = raw.decode('utf-8', errors='replace') if isinstance(raw, (bytes, bytearray)) else str(raw)
                sampler_heartbeat = float(s)
                sampler_age_seconds = max(0.0, now_ts - sampler_heartbeat)
        except Exception:
            sampler_heartbeat = None
            sampler_age_seconds = None

    return {
        'updated_at': timezone.now().isoformat(),
        'queues': queues,
        'budget': budget,
        'circuits': circuits,
        'ws': ws,
        'sampler_heartbeat': sampler_heartbeat,
        'sampler_age_seconds': sampler_age_seconds,
        'sampler_stale': (sampler_age_seconds is None or sampler_age_seconds > 300),
    }
