"""Redis counter metrics cho provider calls (additive, fail-open, hot-path non-blocking).

shortcut: caller chỉ enqueue (put_nowait); Redis I/O nằm ở 1 daemon thread tiêu thụ.
Queue đầy hoặc worker chết => drop metric (không block, không raise). Cần exactly-once thì thay exporter thật.
Cửa sổ = fixed window tính từ lần ghi đầu (add+incr, KHÔNG atomic, KHÔNG dùng phạt);
key mới có TTL; key "mồ côi" không TTL có thể sống mãi (AC6 verify TTL>0 sau call đầu).
"""

import logging
import os
import queue
import threading
import time

from django.core.cache import cache

logger = logging.getLogger(__name__)

WINDOWS = (('1m', 60), ('1h', 3600))
PROVIDERS = ('VCI', 'KBS', 'DNSE', 'SSI')
DOMAINS = ('daily', 'intraday', 'intraday_tape_history', 'price_board',
           'realtime_price', 'company', 'financials', 'corporate_actions', 'listing')
OUTCOMES = ('success', 'empty', 'error', 'rate_limited')
_OTHER = 'other'
_QUEUE_MAX = 4096
_WARN_INTERVAL_SECONDS = 60.0

_queue: 'queue.Queue[tuple[str, str, str]]' = queue.Queue(maxsize=_QUEUE_MAX)
_worker_lock = threading.Lock()
_worker_started = False
_last_warn = 0.0


def _enabled() -> bool:
    raw = str(os.getenv('PROVIDER_METRICS_ENABLED', 'true')).strip().lower()
    return raw not in ('false', '0', 'no', 'off')


def _normalize(value, allowed) -> str:
    normalized = str(value or '').strip().lower()
    return normalized if normalized in allowed else _OTHER


def _key(provider, domain, outcome, window) -> str:
    return f'metrics:provider:{provider}:{domain}:{outcome}:{window}'


def _warn_throttled(provider, domain, outcome, window, exc) -> None:
    global _last_warn
    now = time.monotonic()
    if now - _last_warn < _WARN_INTERVAL_SECONDS:
        return
    _last_warn = now
    logger.warning(
        'provider_metrics record failed: provider=%s domain=%s outcome=%s window=%s err=%s',
        provider, domain, outcome, window, type(exc).__name__,
    )


def _write(provider, domain, outcome) -> None:
    for window, ttl in WINDOWS:
        key = _key(provider, domain, outcome, window)
        try:
            cache.add(key, 0, timeout=ttl)
            cache.incr(key)
        except Exception as exc:
            _warn_throttled(provider, domain, outcome, window, exc)


def _consume() -> None:
    while True:
        item = _queue.get()
        try:
            _write(*item)
        except Exception:
            pass  # worker không bao giờ chết
        finally:
            _queue.task_done()


def _ensure_worker() -> None:
    global _worker_started
    if _worker_started:
        return
    with _worker_lock:
        if not _worker_started:
            threading.Thread(target=_consume, name='provider-metrics', daemon=True).start()
            _worker_started = True


def record_provider_call(provider, domain, outcome) -> None:
    """Enqueue 1 sample (best-effort). Không I/O Redis trên caller; không raise; put_nowait (có thể drop khi queue đầy)."""
    if not _enabled():
        return
    provider = str(provider or '').strip().upper()
    if not provider:
        return
    if provider not in PROVIDERS:
        provider = _OTHER
    domain = _normalize(domain, DOMAINS)
    outcome = _normalize(outcome, OUTCOMES)
    _ensure_worker()
    try:
        _queue.put_nowait((provider, domain, outcome))
    except queue.Full:
        pass  # drop metric, fail-open


def flush_pending(timeout: float = 2.0) -> bool:
    """Test/evidence: chờ queue rỗng. Không dùng trên hot path."""
    deadline = time.monotonic() + timeout
    while _queue.unfinished_tasks and time.monotonic() < deadline:
        time.sleep(0.01)
    return _queue.unfinished_tasks == 0
