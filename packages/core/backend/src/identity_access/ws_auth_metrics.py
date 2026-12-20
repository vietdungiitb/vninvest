"""S5b CREDENTIAL-HARDENING-0122: telemetry auth_method cho WS/SSE + legacy pepper.

Chỉ đếm auth THÀNH CÔNG (caller gọi sau khi user resolve xong); denied không ghi
trong slice này (quy ước key denied để dành S9). Fail-open: cache lỗi chỉ log
throttle 1 lần/phút, không chặn auth. Key theo ngày ICT (timezone.localdate),
TTL 14 ngày >= 2x cửa sổ rolling 7 ngày. Pattern cache.add+incr theo
market_data/provider_metrics.py:60-67.
"""
import logging
import time

from django.core.cache import cache
from django.utils import timezone

logger = logging.getLogger(__name__)

TTL_SECONDS = 14 * 24 * 60 * 60
_WARN_INTERVAL_SECONDS = 60.0
_METHODS = frozenset({'ticket', 'token'})
_SURFACES = frozenset({'ws', 'sse'})

_last_warn = 0.0


def _warn_throttled(exc, label) -> None:
    global _last_warn
    now = time.monotonic()
    if now - _last_warn < _WARN_INTERVAL_SECONDS:
        return
    _last_warn = now
    logger.warning('ws_auth_metrics record failed: %s err=%s', label, type(exc).__name__)


def _incr(key, label) -> None:
    try:
        cache.add(key, 0, timeout=TTL_SECONDS)
        cache.incr(key)
    except Exception as exc:
        _warn_throttled(exc, label)


def ws_auth_key(surface: str, method: str) -> str:
    day = timezone.localdate().strftime('%Y%m%d')
    return f'metrics:ws_auth:{surface}:method:{method}:{day}'


def record_ws_auth(method: str, surface: str) -> None:
    """Đếm 1 lần auth thành công. Method/surface lạ bị bỏ qua; không bao giờ raise."""
    method = str(method or '').strip().lower()
    surface = str(surface or '').strip().lower()
    if method not in _METHODS or surface not in _SURFACES:
        return
    _incr(ws_auth_key(surface, method), f'{surface}:{method}')
    logger.info('ws_auth method=%s surface=%s', method, surface)


def record_pepper_legacy_verified() -> None:
    """Đếm PAT verify bằng pepper PREVIOUS (đã rehash-on-use hoặc sắp rehash)."""
    _incr('metrics:pat:pepper_legacy_verified', 'pat:pepper_legacy_verified')
    logger.info('pat_pepper_legacy_verified')
