import json
import logging
import os
import re
import time
from datetime import date as dt_date
from datetime import timedelta as dt_timedelta
from datetime import timezone as _dt_timezone
from importlib import import_module
from typing import Any

# Asia/Ho_Chi_Minh = UTC+7, kh��ng đổi (VN không dùng DST).
_VN_TZ = _dt_timezone(dt_timedelta(hours=7))

import httpx
import pandas as pd
from django.conf import settings
from django.core.cache import cache
from django.db.utils import OperationalError, ProgrammingError
from django.utils import timezone
from django.utils.timezone import now

from .models import VnbrokerRuntimeConfig
from .provider_routing import get_provider_chain, routing_v2_enabled
from .vnbroker_provider_health import (
    _circuit_open_provider,
    _circuit_record_provider,
    acquire_probe,
    circuit_v2_enabled,
    classify_provider_error,
    get_soc_vnbroker_config,
    is_circuit_open,
    is_probe_owner,
    record_provider_failure,
    record_provider_outcome,
    record_provider_success,
    release_probe,
)

logger = logging.getLogger(__name__)


def _record_provider_metric(provider: str, domain: str, outcome: str) -> None:
    """Metrics additive/fail-open: lỗi metrics không bao giờ chặn luồng dữ liệu."""
    try:
        from market_data.provider_metrics import record_provider_call
        record_provider_call(provider, domain, outcome)
    except Exception:
        pass


def _record_empty(provider: str, domain: str, probe_owned: bool, *, legacy_error: str | None = None) -> None:
    """Record an empty outcome in v2; in legacy preserve the old call-site behavior.

    v2: empty never increments failures / opens the circuit (AC5).
    legacy: `record_provider_outcome` is a no-op for empty, so sites that used to
    record a failure keep doing it via `legacy_error` (AC9 kill-switch parity).
    """
    if circuit_v2_enabled():
        record_provider_outcome(provider, domain=domain, outcome='empty', probe_owned=probe_owned)
    elif legacy_error is not None:
        record_provider_failure(provider, legacy_error)


try:
    from market_data.provider_budget import ProviderBudgetExhausted as ProviderBudgetExhausted  # type: ignore
except Exception:  # pragma: no cover
    class ProviderBudgetExhausted(RuntimeError):
        """Budget provider bị từ chối (rate/quota/reserve)."""


def acquire_provider_budget(provider: str, domain: str | None = None, priority: str = 'normal', timeout: float | int | None = 0) -> bool:
    """Lazy wrapper để patch trong test và tránh import vòng."""
    try:
        from market_data.provider_budget import acquire as _acquire
        return bool(_acquire(provider, domain=domain, priority=priority, timeout=timeout))
    except ProviderBudgetExhausted:
        return False
    except Exception:
        # Fail-open có trần được xử lý bên trong provider_budget.acquire;
        # nếu import/lỗi bất ngờ thì không chặn luồng dữ liệu.
        return True


_SUPPORTED_PROVIDER_SOURCES = ('VCI', 'KBS', 'DNSE', 'SSI')
_DAILY_HISTORY_ALLOWED_SOURCES = ('VCI', 'KBS')
_DAILY_HISTORY_FALLBACK_SOURCE = 'VCI'
_DAILY_HISTORY_DISABLED_WARN_CODE = 'DNSE_DAILY_OHLCV_DISABLED'

# Phase B (v34 upgrade): SSI cần key ngay cả khi xem giá (khác VCI/KBS keyless).
# Thiếu key → bỏ SSI khỏi candidates (self-heal, khớp AUTO credential-aware của lib).
_SSI_KEY_ENVS = ('VNBROKER_BROKER_SSI_API_KEY', 'VNBROKER_BROKER_SSI_API_SECRET')

# Class name khác biệt theo provider (mặc định 'Quote').
_QUOTE_CLASS_ALIASES = {'SSI': 'SSIQuote'}


def _ssi_keys_available() -> bool:
    import os
    return all(os.environ.get(name, '').strip() for name in _SSI_KEY_ENVS)


def _provider_available(source: str) -> bool:
    if str(source or '').strip().upper() == 'SSI':
        return _ssi_keys_available()
    return True

class VnbrokerAdapterError(Exception):
    """Base error for vnbroker adapter."""


class DnseRateLimitError(VnbrokerAdapterError):
    """DNSE API trả về Rate Limit Exceeded — caller nên retry sau delay."""

class VnbrokerRateLimitError(VnbrokerAdapterError):
    """VCI/KBS trả về rate limit — caller nên retry sau backoff dài."""

_RATE_LIMIT_PHRASES = (
    'too many requests', 'rate limit', 'rate_limit', 'ratelimit',
    'http 429', 'http 418', 'status 429', 'status 418',
    'error 429', 'error 418', 'code 429', 'code 418',
)


def _is_rate_limited_exception(exc) -> bool:
    for attr in ('status_code', 'status', 'code'):
        value = getattr(exc, attr, None)
        if value in (418, 429):
            return True
    resp = getattr(exc, 'response', None)
    if resp is not None and getattr(resp, 'status_code', None) in (418, 429):
        return True
    name = type(exc).__name__.lower()
    if 'ratelimit' in name or 'rate_limit' in name or 'toomanyrequests' in name:
        return True
    msg = str(exc).lower()
    for phrase in _RATE_LIMIT_PHRASES:
        start = 0
        while True:
            idx = msg.find(phrase, start)
            if idx == -1:
                break
            end = idx + len(phrase)
            if end < len(msg) and msg[end].isdigit():
                start = end
                continue
            return True
    return False


class _RateLimitWatcher(logging.Handler):
    """Intercepts vnbroker WARNING logs chứa 'rate limit' — used inside fetch_intraday_tape_history."""

    def __init__(self) -> None:
        super().__init__(level=logging.WARNING)
        self.triggered = False

    def emit(self, record: logging.LogRecord) -> None:
        if 'rate limit' in record.getMessage().lower():
            self.triggered = True


_INTRADAY_FALLBACK_SOURCES = _SUPPORTED_PROVIDER_SOURCES
_LISTING_GROUP_ALIASES = {
    'vn30': 'VN30',
    'vn50': 'VN50',
    'vn100': 'VN100',
    'top100': 'VN100',
    'hose': 'HOSE',
    'hnx': 'HNX',
    'upcom': 'UPCOM',
}
# Exchange-based groups resolved by filtering listing rows on exchange field
_EXCHANGE_BASED_GROUPS = frozenset({'hose', 'hnx', 'upcom'})
_LISTING_SEED_DATA = [
    ('ACB', 'HOSE', 'ACB', 'Ngân hàng'), ('BCM', 'HOSE', 'Becamex', 'Bất động sản'),
    ('BID', 'HOSE', 'BIDV', 'Ngân hàng'), ('BMP', 'HOSE', 'Nhựa Bình Minh', 'Thép & Vật liệu'),
    ('CEO', 'HNX', 'CEO Group', 'Bất động sản'), ('CMG', 'HOSE', 'CMC Corp', 'Công nghệ thông tin'),
    ('CTG', 'HOSE', 'Vietinbank', 'Ngân hàng'), ('DGC', 'HOSE', 'Hóa chất Đức Giang', 'Thép & Vật liệu'),
    ('DIG', 'HOSE', 'DIC Corp', 'Bất động sản'), ('DXG', 'HOSE', 'Đất Xanh', 'Bất động sản'),
    ('EIB', 'HOSE', 'Eximbank', 'Ngân hàng'), ('ELC', 'HOSE', 'Elcom', 'Công nghệ thông tin'),
    ('FPT', 'HOSE', 'FPT Corp', 'Công nghệ thông tin'), ('GAS', 'HOSE', 'PV Gas', 'Dầu khí'),
    ('GVR', 'HOSE', 'GVR', 'Bất động sản'), ('HDB', 'HOSE', 'HDBank', 'Ngân hàng'),
    ('HPG', 'HOSE', 'Hòa Phát', 'Thép & Vật liệu'), ('HSG', 'HOSE', 'Hoa Sen', 'Thép & Vật liệu'),
    ('KBC', 'HOSE', 'Kinh Bắc', 'Bất động sản'), ('KDH', 'HOSE', 'Khang Điền', 'Bất động sản'),
    ('LPB', 'HOSE', 'LPBank', 'Ngân hàng'), ('MBB', 'HOSE', 'MB Bank', 'Ngân hàng'),
    ('MSB', 'HOSE', 'MSB', 'Ngân hàng'), ('MSN', 'HOSE', 'Masan', 'Bán lẻ & Tiêu dùng'),
    ('MWG', 'HOSE', 'Thế Giới Di Động', 'Bán lẻ & Tiêu dùng'), ('NKG', 'HOSE', 'Nam Kim', 'Thép & Vật liệu'),
    ('NLG', 'HOSE', 'Nam Long', 'Bất động sản'), ('NVL', 'HOSE', 'Novaland', 'Bất động sản'),
    ('OCB', 'HOSE', 'OCB', 'Ngân hàng'), ('OIL', 'UPCOM', 'PV Oil', 'Dầu khí'),
    ('PDR', 'HOSE', 'Phát Đạt', 'Bất động sản'), ('PLX', 'HOSE', 'Petrolimex', 'Dầu khí'),
    ('PNJ', 'HOSE', 'PNJ', 'Bán lẻ & Tiêu dùng'), ('PVD', 'HOSE', 'PV Drilling', 'Dầu khí'),
    ('PVS', 'HNX', 'PV Services', 'Dầu khí'), ('PVT', 'HOSE', 'PV Trans', 'Dầu khí'),
    ('SAB', 'HOSE', 'Sabeco', 'Bán lẻ & Tiêu dùng'), ('SAM', 'HOSE', 'SAM Holdings', 'Công nghệ thông tin'),
    ('SHB', 'HOSE', 'SHB', 'Ngân hàng'), ('SJS', 'HOSE', 'SUDICO', 'Bất động sản'),
    ('SSB', 'HOSE', 'SeABank', 'Ngân hàng'), ('SSI', 'HOSE', 'Chứng khoán SSI', 'Dịch vụ tài chính'),
    ('STB', 'HOSE', 'Sacombank', 'Ngân hàng'), ('TCB', 'HOSE', 'Techcombank', 'Ngân hàng'),
    ('TDH', 'HOSE', 'Thuduc House', 'Bất động sản'), ('TLH', 'HOSE', 'Thép Tiến Lên', 'Thép & Vật liệu'),
    ('TPB', 'HOSE', 'TPBank', 'Ngân hàng'), ('VCB', 'HOSE', 'Vietcombank', 'Ngân hàng'),
    ('VGC', 'HOSE', 'Viglacera', 'Thép & Vật liệu'), ('VGI', 'UPCOM', 'Viettel Global', 'Công nghệ thông tin'),
    ('VHM', 'HOSE', 'Vinhomes', 'Bất động sản'), ('VIB', 'HOSE', 'VIB', 'Ngân hàng'),
    ('VIC', 'HOSE', 'Vingroup', 'Bất động sản'), ('VIS', 'HOSE', 'Thép Việt Ý', 'Thép & Vật liệu'),
    ('VJC', 'HOSE', 'Vietjet', 'Dịch vụ tài chính'), ('VNM', 'HOSE', 'Vinamilk', 'Bán lẻ & Tiêu dùng'),
    ('VND', 'HOSE', 'Chứng khoán VNDirect', 'Dịch vụ tài chính'), ('VPB', 'HOSE', 'VPBank', 'Ngân hàng'),
    ('VPL', 'HOSE', 'Vinpearl', 'Bất động sản'), ('VRE', 'HOSE', 'Vincom Retail', 'Bất động sản'),
]


def _build_intraday_source_candidates(preferred_source: str | None) -> list[str]:
    if routing_v2_enabled():
        # S4: chain theo bảng SSOT; preferred/SOC chỉ filter, không đổi thứ tự.
        return get_provider_chain(
            'intraday',
            preferred=preferred_source,
            soc_config=get_soc_vnbroker_config(),
        )
    candidates: list[str] = []
    normalized_preferred_source = _normalize_supported_source(preferred_source, fallback_to_config=False)
    for source in [normalized_preferred_source, *_INTRADAY_FALLBACK_SOURCES]:
        source_code = str(source or '').strip().upper()
        if not source_code or source_code in candidates:
            continue
        if not _provider_available(source_code):
            logger.info('B? qua SSI trong intraday candidates (thi?u key).')
            continue
        candidates.append(source_code)
    return candidates


def _normalize_intraday_trade_rows(frame: pd.DataFrame, symbol_upper: str, *,
                                   ref_close: float | None = None) -> list[dict[str, Any]]:
    if frame is None or frame.empty:
        return []

    from market_data.pricing import normalize_thousand_vnd_price, resolve_ref_close_for_symbol_date

    normalized_rows: list[dict[str, Any]] = []
    ordered_frame = frame.copy()
    if 'time' in ordered_frame.columns:
        ordered_frame = ordered_frame.sort_values('time')

    if ref_close is None:
        time_col = next((c for c in ('time', 'timestamp', 'datetime') if c in ordered_frame.columns), None)
        if time_col is not None:
            try:
                max_ts = pd.to_datetime(ordered_frame[time_col], errors='coerce').max()
                if pd.notna(max_ts):
                    ref_close = resolve_ref_close_for_symbol_date(symbol_upper, max_ts.date())
            except Exception:
                ref_close = None

    for row in ordered_frame.to_dict('records'):
        timestamp_value = row.get('time') or row.get('timestamp') or row.get('datetime')
        timestamp = pd.to_datetime(timestamp_value, errors='coerce')
        if pd.isna(timestamp):
            continue

        from market_data.session_phase import normalize_tick_side, resolve_session_phase

        match_type_raw = row.get('match_type')
        ts_value = timestamp.to_pydatetime() if hasattr(timestamp, 'to_pydatetime') else timestamp
        side, _phase = normalize_tick_side(row.get('side'), ts_value, match_type_raw)
        price = float(row.get('price') or 0)
        price, _ = normalize_thousand_vnd_price(price, ref_close)
        normalized_rows.append({
            'timestamp': timestamp.isoformat(),
            'time': timestamp.strftime('%H:%M:%S'),
            'price': price,
            'volume': int(row.get('volume') or 0),
            'side': side.lower(),
            'match_type': match_type_raw or 'NormalMatch',
            'session_phase': resolve_session_phase(ts_value, match_type_raw),
        })

    return normalized_rows


def _publish_intraday_stream(symbol_upper: str, trades: list[dict[str, Any]],
                             *, source: str = 'rest') -> None:
    if not trades:
        return

    # REST cache-miss path: never label as dnse_ws (bridge would use ws: dedup and duplicate rows).
    src = str(source or 'rest').strip().lower() or 'rest'
    if src.startswith('dnse_ws'):
        logger.warning('_publish_intraday_stream: REST caller passed dnse_ws; coercing to rest')
        src = 'rest'
    try:
        import redis

        redis_client = redis.from_url(getattr(settings, 'REDIS_URL', 'redis://localhost:6379/1'))
        stream_key = f'vninvest:ticks:{symbol_upper}'
        for trade in trades:
            redis_client.xadd(stream_key, {
                'symbol': symbol_upper,
                'timestamp': trade['timestamp'],
                'time': trade['time'],
                'price': str(trade['price']),
                'volume': str(trade['volume']),
                'side': trade['side'],
                'match_type': trade['match_type'],
                'source': src,
            }, maxlen=500, approximate=True)
    except Exception as exc:
        logger.warning('Failed to publish intraday stream for %s: %s', symbol_upper, exc)


def _dnse_quote(symbol: str, *, api_key=None, api_secret=None):
    """Single factory/import point for DNSEQuote (D1). Do not import DNSEQuote elsewhere."""
    from vnbroker.explorer.dnse.quote import DNSEQuote

    return DNSEQuote(symbol=symbol, api_key=api_key, api_secret=api_secret, show_log=False)


def _resolve_dnse_realtime_credentials() -> tuple[str | None, str | None]:
    try:
        from identity_access.broker_credentials import resolve_dnse_credentials
    except Exception:
        return None, None
    resolved = resolve_dnse_credentials('realtime')
    if resolved is None:
        return None, None
    return resolved[0], resolved[1]


def _fetch_dnse_realtime_frame(symbol_upper: str, page_size: int, api_key: str, api_secret: str):
    raw_max_pages = os.getenv('INTRADAY_DNSE_RT_MAX_PAGES', '20')
    try:
        max_pages = int(raw_max_pages or '20')
    except (TypeError, ValueError):
        logger.warning('DNSE realtime skipped: invalid INTRADAY_DNSE_RT_MAX_PAGES=%r (symbol=%s)', raw_max_pages, symbol_upper)
        return pd.DataFrame()
    # realtime fetch is single-page (get_all=False); cap protects against accidental pagination loops.
    if max_pages < 1:
        logger.warning('DNSE realtime skipped: INTRADAY_DNSE_RT_MAX_PAGES=%s < 1 (symbol=%s)', max_pages, symbol_upper)
        return pd.DataFrame()
    q = _dnse_quote(symbol_upper, api_key=api_key, api_secret=api_secret)
    today_str = timezone.localdate().isoformat()
    _watcher = _RateLimitWatcher()
    _vnbroker_log = logging.getLogger('vnbroker')
    _vnbroker_log.addHandler(_watcher)
    try:
        frame = q.intraday(
            symbol=symbol_upper,
            date=today_str,
            page_size=page_size,
            get_all=False,
            order='desc',
        )
    finally:
        _vnbroker_log.removeHandler(_watcher)
    if _watcher.triggered:
        raise DnseRateLimitError(f'DNSE rate limit exceeded: symbol={symbol_upper} date={today_str}')
    if frame is not None and not frame.empty and 'time' in frame.columns:
        frame = frame.sort_values('time', ascending=True).reset_index(drop=True)
    return frame


def _fetch_intraday_frame(symbol: str, page_size: int = 50) -> tuple[pd.DataFrame, str | None]:
    from vnbroker import Vnbroker

    symbol_upper = symbol.upper()
    config = get_active_config()
    preferred_source = getattr(config, 'data_source', None)

    last_error: Exception | None = None
    for source in _build_intraday_source_candidates(preferred_source):
        if _circuit_open_provider(symbol_upper, source):
            logger.info('B? qua %s (warm circuit open) cho %s', source, symbol_upper)
            continue
        probe_acquired = acquire_probe(source, domain='realtime')
        probe_owned = is_probe_owner()
        if not probe_acquired:
            logger.info('B? qua %s intraday realtime (circuit gate not acquired).', source)
            continue
        try:
            if source == 'DNSE':
                enabled = str(os.getenv('INTRADAY_DNSE_RT_ENABLED', 'true')).strip().lower()
                if enabled in ('false', '0', 'no', 'off'):
                    logger.info('DNSE realtime disabled by INTRADAY_DNSE_RT_ENABLED (symbol=%s)', symbol_upper)
                    continue
                api_key, api_secret = _resolve_dnse_realtime_credentials()
                if not api_key or not api_secret:
                    logger.warning('DNSE realtime skipped: no system credentials (symbol=%s)', symbol_upper)
                    continue  # skip, no circuit record, no crash
                if not acquire_provider_budget('DNSE', domain='intraday', priority='normal'):
                    logger.warning('Intraday %s skipped: provider budget denied (symbol=%s)', source, symbol_upper)
                    continue
                frame = _fetch_dnse_realtime_frame(symbol_upper, page_size, api_key, api_secret)
            else:
                if not acquire_provider_budget(source, domain='intraday', priority='normal'):
                    logger.warning('Intraday %s skipped: provider budget denied (symbol=%s)', source, symbol_upper)
                    continue
                client = Vnbroker().stock(symbol=symbol_upper, source=source)
                frame = client.quote.intraday(symbol=symbol_upper, page_size=page_size)
            if frame is not None and not frame.empty:
                _circuit_record_provider(symbol_upper, source, True)
                record_provider_success(source, latency_ms=None, domain='realtime', probe_owned=probe_owned)
                try:
                    from market_data.provider_metrics import record_provider_call
                    record_provider_call(source, 'intraday', 'success')
                except Exception:
                    pass
                return frame, source
            # Empty: v2 records outcome empty (no failure, no state change); legacy no-op (AC5).
            _record_empty(source, 'realtime', probe_owned)
            try:
                from market_data.provider_metrics import record_provider_call
                record_provider_call(source, 'intraday', 'empty')
            except Exception:
                pass
        except Exception as exc:
            last_error = exc
            _circuit_record_provider(symbol_upper, source, False)
            err_class = classify_provider_error(exc)
            if _is_rate_limited_exception(exc) or isinstance(exc, DnseRateLimitError):
                err_class = 'rate_limited'
            record_provider_failure(source, str(exc), rate_limited=(err_class == 'rate_limited'), domain='realtime', error_class=err_class, probe_owned=probe_owned)
            try:
                from market_data.provider_metrics import record_provider_call
                _outcome = 'rate_limited' if err_class == 'rate_limited' else 'error'
                record_provider_call(source, 'intraday', _outcome)
            except Exception:
                pass
            # no secret: log type only
            logger.warning('Intraday fetch failed for %s via %s: %s', symbol_upper, source, type(exc).__name__)
        finally:
            # Owner outcome clears the probe in Lua; this covers skip paths (budget/creds/disabled).
            release_probe(source, domain='realtime')

    if last_error:
        logger.info('Intraday fetch exhausted all sources for %s: %s', symbol_upper, type(last_error).__name__)
    return pd.DataFrame(), None


def warm_up_intraday_symbols(symbols: list[str], page_size: int = 50) -> dict[str, Any]:
    warmed = 0
    sources: list[str] = []

    for symbol in symbols:
        result = fetch_intraday_tape(symbol, page_size=page_size)
        if result.get('trades'):
            warmed += 1
            source = result.get('source')
            if source and source not in sources:
                sources.append(source)

    return {
        'status': 'ok',
        'warmed_up_count': warmed,
        'symbols_count': len(symbols),
        'sources': sources,
    }

def get_active_config() -> VnbrokerRuntimeConfig:
    """Lấy cấu hình đang hoạt động hoặc tạo mặc định."""
    from django.db import transaction
    try:
        with transaction.atomic():
            config = VnbrokerRuntimeConfig.objects.filter(is_active=True).first()
            if not config:
                config, _ = VnbrokerRuntimeConfig.objects.get_or_create(
                    name='Default Config',
                    defaults={
                        'is_active': True,
                        'data_source': VnbrokerRuntimeConfig.SourceChoices.VCI,
                        'max_workers': 4,
                        'batch_size': 50,
                    }
                )
            return config
    except (ProgrammingError, OperationalError):
        # Fallback for early bootstrap when DB migration for runtime config is missing.
        # This keeps ingest pipeline alive in dev and SaaS cutover smoke runs.
        class _FallbackConfig:
            data_source = VnbrokerRuntimeConfig.SourceChoices.VCI
            request_delay_ms = 0

        logger.warning(
            "VnbrokerRuntimeConfig table unavailable; using fallback runtime config."
        )
        return _FallbackConfig()


def _normalize_supported_source(source: str | None, *, domain: str | None = None, fallback_to_config: bool = True) -> str:
    if domain and routing_v2_enabled():
        # S4: domain chỉ định => bảng SSOT quyết định; source/legacy config chỉ filter.
        chain = get_provider_chain(domain, preferred=source, soc_config=get_soc_vnbroker_config())
        return chain[0] if chain else ''
    normalized_source = str(source or '').strip().upper()
    if normalized_source in _SUPPORTED_PROVIDER_SOURCES:
        return normalized_source

    if normalized_source:
        logger.warning(
            'Unsupported vnbroker source %s requested on native core path; '
            'falling back to supported provider roster %s.',
            normalized_source,
            ', '.join(_SUPPORTED_PROVIDER_SOURCES),
        )

    if not fallback_to_config:
        return ''

    # ƯU TIÊN cấu hình SOC (`ServiceConfig` domain vnbroker) — đây là cầu nối để
    # `preferred_provider` mà operator sửa trong console CÓ hiệu lực thật
    # (trước đây `VnbrokerDomainConfig` không có consumer nào — F-26).
    soc_preferred = str(
        get_soc_vnbroker_config().get('preferred_provider') or ''
    ).strip().upper()
    if soc_preferred in _SUPPORTED_PROVIDER_SOURCES and _provider_available(soc_preferred):
        return soc_preferred

    config = get_active_config()
    configured_source = str(
        getattr(config, 'data_source', VnbrokerRuntimeConfig.SourceChoices.VCI)
        or VnbrokerRuntimeConfig.SourceChoices.VCI
    ).strip().upper()
    if configured_source in _SUPPORTED_PROVIDER_SOURCES:
        return configured_source

    if configured_source:
        logger.warning(
            'Configured runtime source %s is outside the supported provider roster; defaulting to VCI.',
            configured_source,
        )

    return VnbrokerRuntimeConfig.SourceChoices.VCI


def _resolve_realtime_source(source: str | None, *, domain: str | None = None) -> str:
    if domain and routing_v2_enabled():
        chain = get_provider_chain(domain, preferred=source, soc_config=get_soc_vnbroker_config())
        return chain[0] if chain else ''
    resolved = _normalize_supported_source(source, fallback_to_config=True)
    if resolved and not _provider_available(resolved):
        requested = str(source or '').strip().upper()
        logger.warning(
            'SSI chưa có key (%s) — fallback sang provider mặc định thay vì lỗi.',
            ','.join(_SSI_KEY_ENVS),
        )
        fallback_config_source = _normalize_supported_source(None, fallback_to_config=True)
        if _provider_available(fallback_config_source):
            return fallback_config_source
        # config cũng trỏ SSI thiếu key (hiếm) → VCI cứng
        logger.warning('Configured source %s unavailable; defaulting to VCI.', requested)
        return VnbrokerRuntimeConfig.SourceChoices.VCI
    return resolved


def _resolve_daily_history_source(source: str | None, *, domain: str | None = None) -> str:
    if domain and routing_v2_enabled():
        chain = get_provider_chain(domain, preferred=source, soc_config=get_soc_vnbroker_config())
        return chain[0] if chain else ''
    normalized_source = _normalize_supported_source(source, fallback_to_config=True)
    requested_source = str(source or '').strip().upper()

    if normalized_source in _DAILY_HISTORY_ALLOWED_SOURCES:
        return normalized_source

    if normalized_source == 'DNSE':
        if requested_source == 'DNSE':
            logger.warning(
                '[%s] Daily OHLCV provider DNSE is hard-disabled on native core path; '
                'returning empty result.',
                _DAILY_HISTORY_DISABLED_WARN_CODE,
            )
            return ''

        logger.warning(
            '[%s] Daily OHLCV source resolved to DNSE from runtime config; '
            'forcing fallback source %s.',
            _DAILY_HISTORY_DISABLED_WARN_CODE,
            _DAILY_HISTORY_FALLBACK_SOURCE,
        )
        return _DAILY_HISTORY_FALLBACK_SOURCE

    logger.warning(
        '[DAILY_OHLCV_SOURCE_UNSUPPORTED] Daily OHLCV source %s unsupported; '
        'forcing fallback source %s.',
        normalized_source,
        _DAILY_HISTORY_FALLBACK_SOURCE,
    )
    return _DAILY_HISTORY_FALLBACK_SOURCE


def _load_quote_class(source: str):
    normalized_source = str(source or '').strip().upper()
    if not normalized_source:
        raise VnbrokerAdapterError('Realtime source is required.')

    module_name = f'vnbroker.explorer.{normalized_source.lower()}.quote'
    class_name = _QUOTE_CLASS_ALIASES.get(normalized_source, 'Quote')
    try:
        module = import_module(module_name)
        quote_class = getattr(module, class_name)
    except Exception as exc:
        raise VnbrokerAdapterError(
            f'Unsupported realtime source for vnbroker adapter: {normalized_source}'
        ) from exc

    return quote_class


def _load_listing_adapter_class():
    from vnbroker.api.listing import Listing as VnbrokerListing

    return VnbrokerListing


def _build_listing_seed_rows(source: str) -> list[dict[str, Any]]:
    return [
        {
            'symbol': symbol,
            'exchange': exchange,
            'company_name': company_name,
            'industry': industry,
            'source': source,
        }
        for symbol, exchange, company_name, industry in _LISTING_SEED_DATA
    ]


def _extract_listing_records(rows: Any) -> list[Any]:
    if rows is None:
        return []
    if isinstance(rows, pd.DataFrame):
        return rows.to_dict('records')
    if isinstance(rows, pd.Series):
        return rows.tolist()
    if isinstance(rows, tuple):
        return list(rows)
    if isinstance(rows, list):
        return rows
    return list(rows)


def _normalize_listing_rows(rows: Any, source: str) -> list[dict[str, Any]]:
    normalized_rows: list[dict[str, Any]] = []
    seen_symbols: set[str] = set()
    for item in _extract_listing_records(rows):
        if isinstance(item, dict):
            symbol_value = item.get('symbol') or item.get('ticker') or item.get('code') or item.get('stock_code')
            company_name = item.get('company_name') or item.get('organ_name') or item.get('name') or item.get('short_name')
            exchange = item.get('exchange') or item.get('board') or item.get('market') or item.get('exchange_code')
            industry = item.get('industry') or item.get('sector') or item.get('icb_name') or item.get('category')
            
            # Filter out non-stock security types (like warrants cw, bonds, funds) if type is populated
            sec_type = item.get('type') or item.get('security_type')
            if sec_type and str(sec_type).strip().lower() != 'stock':
                continue
        else:
            symbol_value = item
            company_name = None
            exchange = None
            industry = None

        symbol = str(symbol_value or '').strip().upper()
        if not symbol or symbol in seen_symbols:
            continue

        seen_symbols.add(symbol)
        normalized_rows.append({
            'symbol': symbol,
            'exchange': exchange,
            'company_name': company_name,
            'industry': industry,
            'source': source,
        })

    return normalized_rows


def _slice_listing_symbols(symbols: list[str], symbol_group_id: str) -> list[str]:
    group_id = str(symbol_group_id or '').strip().lower()
    if group_id == 'vn30':
        return symbols[:30]
    if group_id == 'vn50':
        return symbols[:50]
    if group_id in {'vn100', 'top100'}:
        return symbols[:100]
    # Exchange-based groups and 'all' return unsliced list
    return symbols


def _pick_latest_bar(frame: pd.DataFrame):
    """Chon bar moi nhat theo cot 'time'; fallback an toan khi khong parse duoc."""
    if 'time' in frame.columns:
        try:
            ts = pd.to_datetime(frame['time'], errors='coerce')
            if ts.notna().any():
                return frame.loc[ts.idxmax()]
        except Exception:
            pass
        # cot time ton tai nhung khong parse duoc -> so sanh chuoi dau/cuoi
        try:
            first = str(frame['time'].iloc[0])
            last = str(frame['time'].iloc[-1])
            if first > last:
                return frame.iloc[0]  # descending
            return frame.iloc[-1]
        except Exception:
            return frame.iloc[0]
    return frame.iloc[0]


def _fetch_realtime_price_with_quote_class(
    symbol_upper: str,
    source: str,
    quote_class,
    *,
    record_outcome: bool = True,
) -> dict[str, Any] | None:
    today = dt_date.today()
    quote_client = quote_class(symbol=symbol_upper)
    frame = None
    last_error: Exception | None = None
    started = time.perf_counter()
    lookback_days = 30
    start = today - dt_timedelta(days=lookback_days)
    if not acquire_provider_budget(source, domain='realtime_price', priority='realtime'):
        logger.warning('realtime_price budget denied provider=%s symbol=%s lookback=%s', source, symbol_upper, lookback_days)
        return None
    try:
        frame = quote_client.history(
            start=start.isoformat(),
            end=today.isoformat(),
            interval='1D',
            show_log=False,
        )
    except Exception as exc:
        last_error = exc
        frame = None
    elapsed_ms = (time.perf_counter() - started) * 1000
    if frame is None or frame.empty:
        if last_error is not None:
            logger.warning(
                'realtime price empty for %s via %s after lookback: %s',
                symbol_upper,
                source,
                last_error,
            )
        if record_outcome:
            record_provider_failure(source, str(last_error or 'empty frame'))
        return None
    if record_outcome:
        record_provider_success(source, elapsed_ms)

    row = _pick_latest_bar(frame)
    return {
        'symbol': symbol_upper,
        'close': float(row['close']),
        'open': float(row.get('open') or row['close']),
        'high': float(row.get('high') or row['close']),
        'low': float(row.get('low') or row['close']),
        'volume': int(row.get('volume') or 0),
        'fetched_at': now().isoformat(),
        'source': source,
    }

def fetch_realtime_price(symbol: str, *, source: str | None = None) -> dict[str, Any] | None:
    """
    Lấy giá realtime (live bar hôm nay) cho một symbol qua provider được chỉ định.
    SSOT cho tất cả live-price reads — không gọi quote class trực tiếp ngoài hàm này.

    Trả về dict với keys: symbol, close, open, high, low, volume, fetched_at, source
    hoặc None nếu vnbroker không trả dữ liệu.
    """
    symbol_upper = symbol.strip().upper()
    # S4 (B4 #1): routing domain là price_board (VCI->KBS); circuit/budget/metrics
    # vẫn giữ domain `realtime_price` như hiện hữu.
    normalized_source = _resolve_realtime_source(source, domain='price_board')
    # Circuit breaker: provider đang bị NGẮT thì không gọi (tiết kiệm + tránh
    # nghẽn thêm). Đây là nơi `circuit_breaker_threshold` / `_cooldown_seconds`
    # trong config SOC có hiệu lực thật.
    probe_acquired = acquire_probe(normalized_source, domain='realtime_price')
    probe_owned = is_probe_owner()
    if not probe_acquired:
        logger.warning(
            'fetch_realtime_price skipped: circuit gate not acquired for provider %s', normalized_source
        )
        return None
    try:
        quote_class = _load_quote_class(normalized_source)
        result = _fetch_realtime_price_with_quote_class(symbol_upper, normalized_source, quote_class, record_outcome=False)
        if result:
            record_provider_success(normalized_source, latency_ms=None, domain='realtime_price', probe_owned=probe_owned)
        else:
            _record_empty(normalized_source, 'realtime_price', probe_owned)
        try:
            from market_data.provider_metrics import record_provider_call
            record_provider_call(normalized_source, 'realtime_price', 'success' if result else 'empty')
        except Exception:
            pass
        return result
    except VnbrokerAdapterError as exc:
        err_class = classify_provider_error(exc)
        record_provider_failure(normalized_source, str(exc), rate_limited=(err_class == 'rate_limited'), domain='realtime_price', error_class=err_class, probe_owned=probe_owned)
        try:
            from market_data.provider_metrics import record_provider_call
            record_provider_call(normalized_source, 'realtime_price', 'error')
        except Exception:
            pass
        logger.warning('fetch_realtime_price skipped for %s: %s', symbol_upper, exc)
        return None
    except Exception as exc:
        err_class = classify_provider_error(exc)
        record_provider_failure(normalized_source, str(exc), rate_limited=(err_class == 'rate_limited'), domain='realtime_price', error_class=err_class, probe_owned=probe_owned)
        try:
            from market_data.provider_metrics import record_provider_call
            record_provider_call(normalized_source, 'realtime_price', 'error')
        except Exception:
            pass
        logger.warning(
            'fetch_realtime_price failed for %s via %s: %s',
            symbol_upper,
            normalized_source,
            exc,
        )
        return None
    finally:
        release_probe(normalized_source, domain='realtime_price')



_EQUITY_SYMBOL_RE = re.compile(r'^[A-Z]{2,3}[0-9]{0,2}$')


def filter_fetchable_symbols(symbols: list[str]) -> list[str]:
    """Chỉ giữ mã cổ phiếu thường — loại phái sinh/trái phiếu trước khi gọi provider.

    Dùng `fullmatch` (KHÔNG phải `match`/`search`): `re.match` với
    `CMWG2613`/`BAB122032` sẽ khớp tiền tố `CMW`/`BAB12` và để lọt mã gây
    `Invalid derivative or bond symbol` (Entry 740, probe 1.942 vs 1.413).
    Giữ `NT2` (2 chữ + 1 số) và mọi mã 3 chữ của StockProfile (0 mã bị cắt).
    """
    result: list[str] = []
    seen: set[str] = set()
    for raw in symbols:
        symbol = str(raw or '').strip().upper()
        if not symbol or symbol in seen or not _EQUITY_SYMBOL_RE.fullmatch(symbol):
            continue
        seen.add(symbol)
        result.append(symbol)
    return sorted(result)

def fetch_price_board_snapshots_batch(symbols: list[str], *, source: str | None = None) -> dict[str, dict[str, Any]]:
    """
    Fetch realtime snapshot for a list of symbols in batch using async fetch_multiple.
    Returns a dict mapping symbol -> snapshot dict:
    {
        'FPT': {
            'symbol': 'FPT',
            'close': 74000.0,
            'open': 73600.0,
            'high': 74300.0,
            'low': 73500.0,
            'volume': 2987500,
            'fetched_at': '...',
            'source': '...'
        }
    }
    """
    import asyncio
    from datetime import date as dt_date
    today = dt_date.today()

    cleaned_symbols = filter_fetchable_symbols(symbols)
    if not cleaned_symbols:
        logger.warning(
            'fetch_price_board_snapshots_batch: no fetchable equity symbols '
            '(filtered %d raw symbols)', len(symbols),
        )
        return {}
    if len(cleaned_symbols) != len(symbols):
        logger.info(
            'fetch_price_board_snapshots_batch filtered %d non-equity symbols',
            len(symbols) - len(cleaned_symbols),
        )

    # S3 (Entry 740): realtime price-board CHỈ VCI/KBS. DNSE/SSI không được
    # dùng ở đường này (khác daily-history) ⇒ override về VCI, log rõ.
    if routing_v2_enabled():
        # S4: chain theo bảng SSOT (price_board = VCI->KBS); preferred chỉ filter.
        candidates = get_provider_chain(
            'price_board', preferred=source, soc_config=get_soc_vnbroker_config(),
        )
    else:
        primary = str(_resolve_realtime_source(source) or '').strip().upper()
        if primary not in _DAILY_HISTORY_ALLOWED_SOURCES:
            logger.warning(
                'fetch_price_board_snapshots_batch: realtime source %s unsupported — override VCI',
                primary,
            )
            primary = _DAILY_HISTORY_FALLBACK_SOURCE
        candidates = [primary]
        for fallback in _DAILY_HISTORY_ALLOWED_SOURCES:
            if fallback != primary:
                candidates.append(fallback)
        candidates = candidates[:2]  # runtime cap: primary + 1 fallback

    skipped: list[str] = []
    attempted = 0
    for provider in candidates:
        if not _provider_available(provider):
            skipped.append(provider)
            continue
        probe_acquired = acquire_probe(provider, domain='price_board')
        probe_owned = is_probe_owner()
        if not probe_acquired:
            logger.warning(
                'fetch_price_board_snapshots_batch skipped: circuit gate not acquired for provider %s',
                provider,
            )
            skipped.append(provider)
            continue
        # budget: 1 token per symbol (plan §5)
        allowed_symbols = []
        for _sym in cleaned_symbols:
            if acquire_provider_budget(provider, domain='price_board', priority='normal'):
                allowed_symbols.append(_sym)
            else:
                logger.warning('price_board budget denied provider=%s symbol=%s', provider, _sym)
        if not allowed_symbols:
            logger.warning('fetch_price_board_snapshots_batch: all symbols budget-denied for %s', provider)
            release_probe(provider, domain='price_board')
            continue
        logger.info('Fetching batch price board snapshot from %s for %d symbols.', provider, len(allowed_symbols))

        # A5 (v34 upgrade): max_concurrency 8
        try:
            quote_class = _load_quote_class(provider)
            raw_res = quote_class.fetch_multiple(
                symbols=allowed_symbols,
                start=today.isoformat(),
                end=today.isoformat(),
                interval='1D',
                show_log=False,
                max_concurrency=8,
            )
            if asyncio.iscoroutine(raw_res):
                from asgiref.sync import async_to_sync
                async def _wait_coro():
                    return await raw_res
                dfs = async_to_sync(_wait_coro)()
            else:
                dfs = raw_res
        except Exception as exc:
            logger.error('fetch_price_board_snapshots_batch failed via %s: %s', provider, exc)
            err_class = classify_provider_error(exc)
            record_provider_failure(provider, str(exc), rate_limited=(err_class == 'rate_limited'), domain='price_board', error_class=err_class, probe_owned=probe_owned)
            release_probe(provider, domain='price_board')
            try:
                from market_data.provider_metrics import record_provider_call
                _outcome = 'rate_limited' if err_class == 'rate_limited' else 'error'
                record_provider_call(provider, 'price_board', _outcome)
            except Exception:
                pass
            continue

        results: dict[str, dict[str, Any]] = {}
        for df in dfs:
            if df is not None and not df.empty:
                symbol = ''
                if hasattr(df, 'attrs') and isinstance(df.attrs, dict):
                    symbol = df.attrs.get('symbol') or ''
                if not symbol:
                    symbol = getattr(df, 'name', '') or getattr(df, 'symbol', '')
                symbol = str(symbol).strip().upper()
                if not symbol:
                    continue
                row = df.iloc[-1]
                results[symbol] = {
                    'symbol': symbol,
                    'close': float(row['close']),
                    'open': float(row.get('open') or row['close']),
                    'high': float(row.get('high') or row['close']),
                    'low': float(row.get('low') or row['close']),
                    'volume': int(row['volume']),
                    'fetched_at': now().isoformat(),
                    'source': provider,
                }
        if results:
            record_provider_success(provider, latency_ms=None, domain='price_board', probe_owned=probe_owned)
            try:
                from market_data.provider_metrics import record_provider_call
                record_provider_call(provider, 'price_board', 'success')
            except Exception:
                pass
            return results
        _record_empty(provider, 'price_board', probe_owned, legacy_error='batch trả về rỗng')
        try:
            from market_data.provider_metrics import record_provider_call
            record_provider_call(provider, 'price_board', 'empty')
        except Exception:
            pass

    logger.warning('fallback_exhausted: attempted=%d skipped=%s', attempted, skipped)
    return {}



def fetch_price_board_snapshot(symbols: list[str], *, source: str | None = None) -> list[dict[str, Any]]:
    """
    Lấy snapshot giá realtime cho danh sách symbol qua provider được chỉ định.
    Sử dụng batch fetch để tránh rate limit 429 và tối ưu hiệu năng.
    """
    normalized_source = _resolve_realtime_source(source, domain='price_board')
    logger.info('Fetching price board snapshot from %s for %d symbols in batch.', normalized_source, len(symbols))

    snapshots = fetch_price_board_snapshots_batch(symbols, source=normalized_source)
    results = []
    for symbol in symbols:
        sym_upper = symbol.strip().upper()
        live = snapshots.get(sym_upper)
        if live is None:
            logger.debug('fetch_price_board_snapshot: no live data for %s — skipped', symbol)
            continue
        results.append({
            'symbol': live['symbol'],
            'price': live['close'],
            'price_change': 0.0,       # caller (materializer) computes delta vs reference
            'price_change_pct': 0.0,
            'volume': live['volume'],
            'source': live.get('source', normalized_source),
            'fetched_at': live['fetched_at'],
        })

    return results


def fetch_daily_history(
    symbol: str,
    days: int = 365,
    *,
    source: str | None = None,
    start_date: dt_date | None = None,
    end_date: dt_date | None = None,
) -> list[dict[str, Any]]:
    """
    Lấy lịch sử giá ngày (OHLCV) cho một symbol qua provider được chỉ định (có fallback).
    Trả về list dict chuẩn hoá để ghi vào DailyPrice.
    """
    symbol_upper = symbol.strip().upper()
    primary_source = _resolve_daily_history_source(source, domain='daily')
    if not primary_source:
        return []

    # Build fallback candidates list (primary first, then the fallback chain).
    # ƯU TIÊN chuỗi fallback trong config SOC (`fallback_providers`) — nếu không
    # có thì dùng roster mặc định. DNSE vẫn bị loại vì daily OHLCV hard-disable.
    soc_config = get_soc_vnbroker_config()
    if routing_v2_enabled():
        # S4: chain SSOT daily = VCI->KBS; fallback_providers SOC chỉ filter/log.
        sources_to_try = get_provider_chain('daily', preferred=source, soc_config=soc_config)
    else:
        configured_fallbacks = [
            str(item or '').strip().upper()
            for item in (soc_config.get('fallback_providers') or [])
        ]
        fallback_chain = [
            item for item in configured_fallbacks if item in _DAILY_HISTORY_ALLOWED_SOURCES
        ]
        for allowed in _DAILY_HISTORY_ALLOWED_SOURCES:
            if allowed not in fallback_chain:
                fallback_chain.append(allowed)

        sources_to_try = [primary_source]
        for allowed in fallback_chain:
            if allowed != primary_source and allowed not in sources_to_try:
                sources_to_try.append(allowed)

    normalized_end_date = end_date or timezone.now().date()
    normalized_days = max(int(days or 1), 1)
    normalized_start_date = start_date or (normalized_end_date - dt_timedelta(days=normalized_days))
    if normalized_start_date > normalized_end_date:
        logger.warning(
            'fetch_daily_history ignored for %s due to invalid date range (%s > %s).',
            symbol_upper,
            normalized_start_date,
            normalized_end_date,
        )
        return []

    last_error = None
    for current_source in sources_to_try:
        probe_acquired = acquire_probe(current_source, domain='daily')
        probe_owned = is_probe_owner()
        if not probe_acquired:
            logger.warning(
                'fetch_daily_history skipped %s: circuit gate not acquired', current_source
            )
            continue
        if not acquire_provider_budget(current_source, domain='daily', priority='normal'):
            logger.warning('fetch_daily_history skipped %s: provider budget denied', current_source)
            release_probe(current_source, domain='daily')
            continue
        started = time.perf_counter()
        try:
            quote_class = _load_quote_class(current_source)
            quote_client = quote_class(symbol=symbol_upper)
            df = quote_client.history(
                start=normalized_start_date.isoformat(),
                end=normalized_end_date.isoformat(),
                interval='1D',
                show_log=False,
            )

            if df is None or df.empty:
                logger.warning('fetch_daily_history %s returned empty DataFrame for %s (range: %s to %s)',
                               current_source, symbol_upper, normalized_start_date, normalized_end_date)
                _record_empty(current_source, 'daily', probe_owned, legacy_error='empty DataFrame')
                try:
                    from market_data.provider_metrics import record_provider_call
                    record_provider_call(current_source, 'daily', 'empty')
                except Exception:
                    pass
                continue

            rows: list[dict[str, Any]] = []
            for _, row in df.iterrows():
                try:
                    trade_date = pd.to_datetime(row['time']).date() if not isinstance(row['time'], dt_date) else row['time']
                    rows.append({
                        'symbol': symbol_upper,
                        'date': trade_date,
                        'open': float(row['open']),
                        'high': float(row['high']),
                        'low': float(row['low']),
                        'close': float(row['close']),
                        'volume': int(row['volume']),
                        'source': current_source,
                    })
                except (KeyError, TypeError, ValueError) as exc:
                    logger.debug('Skipping malformed OHLCV row for %s via %s: %s', symbol_upper, current_source, exc)
                    continue

            if rows:
                record_provider_success(current_source, (time.perf_counter() - started) * 1000, domain='daily', probe_owned=probe_owned)
                try:
                    from market_data.provider_metrics import record_provider_call
                    record_provider_call(current_source, 'daily', 'success')
                except Exception:
                    pass
                if current_source != primary_source:
                    logger.info('fetch_daily_history primary source %s failed; fallback to %s succeeded for %s',
                                primary_source, current_source, symbol_upper)
                return rows
            _record_empty(current_source, 'daily', probe_owned, legacy_error='all OHLCV rows invalid')
            try:
                from market_data.provider_metrics import record_provider_call
                record_provider_call(current_source, 'daily', 'empty')
            except Exception:
                pass
        except Exception as exc:
            last_error = exc
            err_class = classify_provider_error(exc)
            if _is_rate_limited_exception(exc):
                err_class = 'rate_limited'
            record_provider_failure(current_source, str(exc), rate_limited=(err_class == 'rate_limited'), domain='daily', error_class=err_class, probe_owned=probe_owned)
            release_probe(current_source, domain='daily')
            try:
                from market_data.provider_metrics import record_provider_call
                record_provider_call(current_source, 'daily', 'rate_limited' if err_class == 'rate_limited' else 'error')
            except Exception:
                pass
            if err_class == 'rate_limited':
                logger.warning('fetch_daily_history %s rate-limited for %s: %s', current_source, symbol_upper, exc)
                raise VnbrokerRateLimitError(f'{current_source} rate limited for {symbol_upper}: {exc}') from exc
            logger.warning('fetch_daily_history %s failed for %s: %s', current_source, symbol_upper, exc)
            continue


    if last_error:
        logger.warning('fetch_daily_history exhausted all sources for %s. Last error: %s', symbol_upper, last_error)
    return []


def _listing_chain(preferred: str | None) -> list[str]:
    """Chain provider cho listing. Legacy: 1 source resolve như cũ."""
    if routing_v2_enabled():
        return get_provider_chain('listing', preferred=preferred, soc_config=get_soc_vnbroker_config())
    return [_resolve_realtime_source(preferred)]


def _resolve_dnse_listing_credentials():
    """Credential SSOT cho DNSE listing leg (purpose `listing`). None = không có."""
    try:
        from identity_access.broker_credentials import resolve_dnse_credentials
        return resolve_dnse_credentials('listing')
    except Exception:
        return None


def _build_listing_client(provider: str):
    """Tạo Listing client cho provider; DNSE cần credential SSOT (purpose listing).

    Trả None khi DNSE thiếu credential => caller skip leg, không fail toàn chain.
    """
    listing_class = _load_listing_adapter_class()
    if provider == 'DNSE':
        resolved = _resolve_dnse_listing_credentials()
        if resolved is None:
            logger.warning(
                'DNSE_LISTING_CREDENTIAL_UNAVAILABLE: skip DNSE listing leg '
                '(purpose=listing chưa cấu hình / chưa nằm allowed_purposes).',
            )
            return None
        return listing_class(source=provider, api_key=resolved[0], api_secret=resolved[1])
    return listing_class(source=provider)


def _fetch_listing_rows(listing_client, provider: str) -> list[dict[str, Any]]:
    """Đọc listing rows từ 1 client (dùng chung legacy + routed path)."""
    try:
        raw_data = listing_client.symbols_by_exchange('HOSE')
    except Exception as exchange_exc:
        logger.info('symbols_by_exchange failed, falling back to all_symbols: %s', exchange_exc)
        raw_data = listing_client.all_symbols()

    ind_map = {}
    try:
        if hasattr(listing_client, 'symbols_by_industries'):
            df_ind = listing_client.symbols_by_industries()
            if df_ind is not None and not df_ind.empty:
                ind_map = dict(zip(df_ind['symbol'], df_ind['industry_name']))
    except Exception as ind_exc:
        logger.warning('Failed to fetch industry mapping from symbols_by_industries: %s', ind_exc)

    listing_rows = _normalize_listing_rows(raw_data, provider)
    if listing_rows:
        for row in listing_rows:
            industry = ind_map.get(row['symbol'])
            if industry:
                row['industry'] = industry
    return listing_rows


def _acquire_listing_gate(provider: str) -> tuple[bool, bool]:
    """Circuit + budget gate cho domain listing. Trả (ok, probe_owned)."""
    # F6 (B8): kiểm credential DNSE TRƯỚC khi acquire probe/budget để khỏi tốn token.
    if provider == 'DNSE' and _resolve_dnse_listing_credentials() is None:
        logger.warning(
            'DNSE_LISTING_CREDENTIAL_UNAVAILABLE: skip DNSE listing leg '
            '(purpose=listing chưa cấu hình / chưa nằm allowed_purposes).',
        )
        return False, False
    # S2: acquire_probe là owner duy nhất của transition open->half_open; không
    # pre-filter bằng is_circuit_open (sẽ chặn probe hồi phục).
    if not acquire_probe(provider, domain='listing'):
        logger.info('listing %s skipped: circuit probe not acquired', provider)
        return False, False
    probe_owned = is_probe_owner()
    if not acquire_provider_budget(provider, domain='listing', priority='normal'):
        logger.warning('listing %s skipped: provider budget denied', provider)
        release_probe(provider, domain='listing')
        return False, probe_owned
    return True, probe_owned


def _record_listing_failure(provider: str, exc: Exception, probe_owned: bool) -> None:
    err_class = classify_provider_error(exc)
    record_provider_failure(
        provider, str(exc)[:500], rate_limited=(err_class == 'rate_limited'),
        domain='listing', error_class=err_class, probe_owned=probe_owned,
    )
    _record_provider_metric(provider, 'listing', 'rate_limited' if err_class == 'rate_limited' else 'error')


def _group_fallback_symbols(group_id: str, listing_rows: list[dict[str, Any]]) -> list[str]:
    """Slice listing universe theo group (HNX30/exchange/all-market); [] nếu không khớp."""
    # HNX30 slice fallback: only take HNX symbols and limit to 30
    if group_id == 'hnx30':
        hnx_symbols = [
            row['symbol'] for row in listing_rows
            if row.get('symbol') and str(row.get('exchange') or '').upper() == 'HNX'
        ]
        if hnx_symbols:
            return hnx_symbols[:30]

    # Exchange-based groups: filter by exchange field in listing rows
    if group_id in _EXCHANGE_BASED_GROUPS:
        exchange_upper = group_id.upper()
        exchange_symbols = [
            row['symbol'] for row in listing_rows
            if row.get('symbol') and str(row.get('exchange') or '').upper() == exchange_upper
        ]
        if exchange_symbols:
            return exchange_symbols

    # Chỉ group đại diện toàn thị trường mới được trả toàn bộ universe.
    if group_id in _ALL_MARKET_GROUP_IDS:
        return _slice_listing_symbols(
            [row['symbol'] for row in listing_rows if row.get('symbol')], group_id,
        )
    return []


def fetch_listing_symbols(*, source: str | None = None) -> list[dict[str, Any]]:
    """
    Lấy danh sách mã niêm yết từ nguồn dữ liệu.
    Ưu tiên vnbroker Listing adapter theo provider được chỉ định.
    Fallback về seed universe nếu upstream không sẵn sàng.
    """
    if routing_v2_enabled():
        return _fetch_listing_symbols_routed(source)

    normalized_source = _resolve_realtime_source(source)

    logger.info('Fetching listing symbols from %s.', normalized_source)

    try:
        listing_client = _build_listing_client(normalized_source)
        listing_rows = _fetch_listing_rows(listing_client, normalized_source)
        if listing_rows:
            return listing_rows
    except Exception as exc:
        logger.warning('fetch_listing_symbols %s failed: %s', normalized_source, exc)

    return _build_listing_seed_rows(normalized_source)


def _fetch_listing_symbols_routed(source: str | None) -> list[dict[str, Any]]:
    """Listing theo chain SSOT VCI->KBS->DNSE, có circuit/budget/metrics từng leg."""
    for provider in _listing_chain(source):
        gate_ok, probe_owned = _acquire_listing_gate(provider)
        if not gate_ok:
            continue
        try:
            listing_client = _build_listing_client(provider)
            if listing_client is None:
                continue
            logger.info('Fetching listing symbols from %s.', provider)
            listing_rows = _fetch_listing_rows(listing_client, provider)
            if listing_rows:
                record_provider_success(provider, latency_ms=None, domain='listing', probe_owned=probe_owned)
                _record_provider_metric(provider, 'listing', 'success')
                return listing_rows
            _record_empty(provider, 'listing', probe_owned)
            _record_provider_metric(provider, 'listing', 'empty')
        except Exception as exc:
            _record_listing_failure(provider, exc, probe_owned)
            logger.warning('fetch_listing_symbols %s failed: %s', provider, exc)
        finally:
            release_probe(provider, domain='listing')

    return _build_listing_seed_rows('VCI')



# Các group đại diện cho TOÀN BỘ thị trường — chỉ những group này mới được
# fallback trả về toàn bộ universe. Mọi group khác (BOND, ETF, CW, sector...)
# phải lấy danh sách thành viên thực tế, nếu không có thì trả rỗng (không pollute).
_ALL_MARKET_GROUP_IDS = frozenset({'all', 'toan-thi-truong', 'toanbo', 'vnall', 'vnxall'})


def fetch_symbol_group_members(symbol_group_id: str, *, source: str | None = None) -> list[str]:
    group_id = str(symbol_group_id or '').strip().lower()
    if group_id == 'top100':
        group_id = 'vn100'

    # Custom groups: 'custom_<slug>' → query CustomSymbolGroup model
    if group_id.startswith('custom_'):
        slug = group_id[len('custom_'):]
        try:
            from service_ops.models import (
                CustomSymbolGroup,  # lazy import to avoid circular dep
            )
            custom_group = CustomSymbolGroup.objects.get(slug=slug, is_active=True)
            symbols = custom_group.clean_symbols()
            if symbols:
                return symbols
        except Exception as exc:
            logger.warning('fetch_symbol_group_members custom group %s failed: %s', slug, exc)
        return []

    # Candidate group names to probe the listing adapter with. Prefer the
    # canonical vnbroker alias, then fall back to the raw id / its uppercase form
    # (vnbroker supports arbitrary group names such as BOND, ETF, CW, FU_INDEX).
    candidate_groups: list[str] = []
    group_alias = _LISTING_GROUP_ALIASES.get(group_id)
    if group_alias:
        candidate_groups.append(group_alias)
    else:
        candidate_groups.extend([group_id, group_id.upper()])

    if routing_v2_enabled():
        return _fetch_symbol_group_members_routed(group_id, candidate_groups, source)

    normalized_source = _resolve_realtime_source(source)
    listing_class = _load_listing_adapter_class()
    for candidate in candidate_groups:
        if not candidate:
            continue
        try:
            logger.info('Fetching symbol group %s from %s.', candidate, normalized_source)
            listing_client = listing_class(source=normalized_source)
            group_symbols = _normalize_listing_rows(
                listing_client.symbols_by_group(group=candidate),
                normalized_source,
            )
            symbols = [row['symbol'] for row in group_symbols if row.get('symbol')]
            if symbols:
                return symbols
        except Exception as exc:
            logger.warning(
                'fetch_symbol_group_members %s via %s failed: %s',
                candidate,
                normalized_source,
                exc,
            )

    logger.info('Falling back to listing universe slice for %s from %s.', group_id, normalized_source)
    listing_rows = fetch_listing_symbols(source=normalized_source)
    result = _group_fallback_symbols(group_id, listing_rows)
    if result or group_id in _ALL_MARKET_GROUP_IDS:
        return result

    logger.warning(
        'fetch_symbol_group_members %s returned empty: no real members resolved.',
        group_id,
    )
    return []


def _fetch_symbol_group_members_routed(
    group_id: str, candidate_groups: list[str], source: str | None,
) -> list[str]:
    """Group members theo chain SSOT listing, có circuit/budget/metrics từng leg."""
    for provider in _listing_chain(source):
        gate_ok, probe_owned = _acquire_listing_gate(provider)
        if not gate_ok:
            continue
        try:
            listing_client = _build_listing_client(provider)
            if listing_client is None:
                continue
            for candidate in candidate_groups:
                if not candidate:
                    continue
                logger.info('Fetching symbol group %s from %s.', candidate, provider)
                group_symbols = _normalize_listing_rows(
                    listing_client.symbols_by_group(group=candidate), provider,
                )
                symbols = [row['symbol'] for row in group_symbols if row.get('symbol')]
                if symbols:
                    record_provider_success(provider, latency_ms=None, domain='listing', probe_owned=probe_owned)
                    _record_provider_metric(provider, 'listing', 'success')
                    return symbols
            _record_empty(provider, 'listing', probe_owned)
            _record_provider_metric(provider, 'listing', 'empty')
        except Exception as exc:
            _record_listing_failure(provider, exc, probe_owned)
            logger.warning('fetch_symbol_group_members via %s failed: %s', provider, exc)
        finally:
            release_probe(provider, domain='listing')

    logger.info('Falling back to listing universe slice for %s (routed).', group_id)
    listing_rows = fetch_listing_symbols(source=source)
    result = _group_fallback_symbols(group_id, listing_rows)
    if result or group_id in _ALL_MARKET_GROUP_IDS:
        return result
    logger.warning(
        'fetch_symbol_group_members %s returned empty: no real members resolved.',
        group_id,
    )
    return []



def fetch_intraday_ohlcv(symbol: str, timeframe: str = '1H', days: int = 180) -> dict[str, Any]:
    """
    Fetch intraday OHLCV bars from native IntradayBar model.
    Phase 2: Direct DB query (no vnbroker API call yet).
    """
    from datetime import timedelta

    from .models import IntradayBar
    
    symbol_upper = symbol.upper()
    qs = IntradayBar.objects.filter(
        symbol=symbol_upper,
        timeframe=timeframe,
    ).order_by('-datetime')
    
    # Limit to last N days using date range filter
    if days:
        cutoff_date = timezone.now() - timedelta(days=days)
        qs = qs.filter(datetime__gte=cutoff_date)
    
    # Reverse to chronological order
    bars = list(qs.order_by('datetime'))
    
    return {
        'symbol': symbol_upper,
        'timeframe': timeframe,
        'bars': [
            {
                'datetime': bar.datetime.isoformat(),
                'open': float(bar.open),
                'high': float(bar.high),
                'low': float(bar.low),
                'close': float(bar.close),
                'volume': bar.volume,
            }
            for bar in bars
        ]
    }


def fetch_intraday_tape(symbol: str, page_size: int = 50, bypass_cache: bool = False) -> dict[str, Any]:
    """
    Fetch intraday tick trades from Redis cache (5 min TTL) or DB fallback.
    Phase 2: Native storage with caching.

    Note: Cache is keyed by symbol only. For different page_sizes,
    the cached result will contain whatever was cached first.
    """
    symbol_upper = symbol.upper()
    cache_key = f'intraday_tape:{symbol_upper}'

    # Try Redis cache first
    if not bypass_cache:
        cached = cache.get(cache_key)
        if cached:
            logger.debug(f"Cache HIT for {cache_key}")
            cached_data = cached if isinstance(cached, dict) else json.loads(cached)
            # If cached data has more items than requested page_size,
            # return the last page_size items (most recent)
            if len(cached_data['trades']) > page_size:
                cached_data['trades'] = cached_data['trades'][-page_size:]
            return cached_data
    
    # Cache miss — query native vnbroker and persist the response in Redis.
    logger.debug(f"Cache MISS for {cache_key} — fetching native intraday frame")
    frame, source = _fetch_intraday_frame(symbol_upper, page_size=page_size)
    trade_list = _normalize_intraday_trade_rows(frame, symbol_upper)
    result = {
        'symbol': symbol_upper,
        'trades': trade_list,
        'total': len(trade_list),
        'source': source or 'native',
        'stale': False,
        'fetched_at': now().isoformat(),
    }

    _publish_intraday_stream(symbol_upper, trade_list,
                             source=f"rest_{str(source or 'native').lower()}")
    
    # Cache for 5 minutes (300 seconds)
    cache.set(cache_key, result, timeout=300)
    
    return result


# ---------------------------------------------------------------------------
# DNSE Historical Tape — SSOT (D01)
# ---------------------------------------------------------------------------
# SSOT duy nhất cho DNSE historical tape. Factory `_dnse_quote(...)` là điểm
# duy nhất được import/khởi tạo DNSEQuote (dùng cho cả realtime và history).
# ---------------------------------------------------------------------------

_DNSE_SIDE_BUY = frozenset({'bu', 'b', 'buy', '+', 'side_buy'})
_DNSE_SIDE_SELL = frozenset({'sd', 's', 'sell', '-', 'side_sell'})
_DNSE_PUT_THROUGH_BOARDS = frozenset({'T1', 'T3', 'T4', 'T6'})


def _normalize_dnse_raw_side(raw_side: Any) -> str:
    norm = str(raw_side or '').strip().lower()
    if norm in _DNSE_SIDE_BUY:
        return 'BUY'
    if norm in _DNSE_SIDE_SELL:
        return 'SELL'
    return 'UNKNOWN'


def _parse_dnse_trade_timestamp(ts_raw: Any):
    if ts_raw is None:
        return None
    if isinstance(ts_raw, (int, float)) and not isinstance(ts_raw, bool):
        if pd.isna(ts_raw):
            return None
        epoch = float(ts_raw)
        if epoch > 1e12:
            epoch /= 1000.0
        from datetime import datetime as _dt
        return _dt.fromtimestamp(epoch, tz=_dt_timezone.utc)
    if pd.isna(ts_raw):
        return None
    ts = pd.Timestamp(ts_raw)
    if pd.isna(ts):
        return None
    if ts.tzinfo is None:
        return ts.to_pydatetime().replace(tzinfo=_VN_TZ).astimezone(_dt_timezone.utc)
    return ts.to_pydatetime().astimezone(_dt_timezone.utc)


def _extract_dnse_trade_records(body: Any) -> list[dict[str, Any]]:
    if isinstance(body, list):
        return [r for r in body if isinstance(r, dict)]
    if isinstance(body, dict):
        for key in ('trades', 'data', 'items'):
            val = body.get(key)
            if isinstance(val, list):
                return [r for r in val if isinstance(r, dict)]
    return []


def _fetch_dnse_raw_trades(q: Any, symbol_upper: str, trade_date_str: str, *, priority: str = 'backfill') -> list[dict[str, Any]] | None:
    """Fetch paginated raw DNSE trades preserving boardId; return None if _market.get_trades unavailable."""
    market = getattr(q, '_market', None)
    get_trades = getattr(market, 'get_trades', None)
    if not callable(get_trades):
        return None
    from vnbroker.explorer.dnse.quote import _to_vn_day_bounds

    from_ts, to_ts = _to_vn_day_bounds(trade_date_str)
    all_records: list[dict[str, Any]] = []
    next_token: str | None = None
    seen_tokens: set[str] = set()
    for _ in range(500):
        if not acquire_provider_budget('DNSE', domain='intraday_tape_history', priority=priority):
            raise ProviderBudgetExhausted(f'budget denied for DNSE intraday_tape_history symbol={symbol_upper} date={trade_date_str}')
        _, body = get_trades(
            symbol=symbol_upper,
            from_date=from_ts,
            to_date=to_ts,
            limit=1000,
            order='asc',
            next_page_token=next_token,
        )
        if body is None:
            break
        records = _extract_dnse_trade_records(body)
        if not records:
            break
        all_records.extend(records)
        if not isinstance(body, dict):
            break
        token = body.get('nextPageToken') or body.get('next_page_token')
        if not token or str(token) in seen_tokens:
            break
        seen_tokens.add(str(token))
        next_token = str(token)
    return all_records


def fetch_intraday_tape_history(
    symbol: str,
    trade_date: str,
    api_key: str | None = None,
    api_secret: str | None = None,
    *,
    source: str = 'dnse',
    priority: str = 'backfill',
) -> list[dict[str, Any]]:
    """
    Fetch historical intraday tape từ DNSE cho một ngày giao dịch cụ thể.

    SSOT duy nhất cho DNSE historical tape. DNSEQuote chỉ được import/khởi tạo
    qua factory `_dnse_quote(...)` (điểm duy nhất trong module này).

    Args:
        symbol:     Mã CK, e.g. 'HPG'.
        trade_date: Ngày giao dịch 'YYYY-MM-DD'.
        api_key:    DNSE API key (None → public endpoint, dữ liệu có thể giới hạn).
        api_secret: DNSE API secret.
        source:     Label ghi vào field 'source' của mỗi tick, e.g. 'dnse_system' / 'dnse_user'.

    Returns:
        list[dict] với keys: timestamp (UTC-aware datetime), price (float),
        volume (int), side ('buy'/'sell'/'unknown'), match_type (str), source (str).
        Trả về [] nếu không có dữ liệu hoặc lỗi. Không raise exception.

    Security:
        api_key và api_secret tuyệt đối không được log.
        Chỉ log symbol, trade_date, result count.
    """
    symbol_upper = symbol.strip().upper()
    # DNSEQuote.intraday() chỉ nhận string 'YYYY-MM-DD', không nhận datetime.date
    trade_date_str = trade_date.strftime('%Y-%m-%d') if hasattr(trade_date, 'strftime') else str(trade_date)
    # v2 circuit gate: acquire_probe is the only half_open owner. Legacy keeps old behavior
    # (no circuit check on this path before S2).
    v2 = circuit_v2_enabled()
    probe_owned = False
    if v2:
        if not acquire_probe('DNSE', domain='intraday_history'):
            logger.info('fetch_intraday_tape_history: circuit gate not acquired symbol=%s date=%s', symbol_upper, trade_date_str)
            return []
        probe_owned = is_probe_owner()
    try:
        q = _dnse_quote(symbol_upper, api_key=api_key, api_secret=api_secret)
        # Intercept vnbroker rate-limit WARNING log để phân biệt "no data" vs "rate limited"
        _watcher = _RateLimitWatcher()
        _vnbroker_log = logging.getLogger('vnbroker')
        _vnbroker_log.addHandler(_watcher)
        raw_records: list[dict[str, Any]] | None = None
        df = None
        try:
            raw_records = _fetch_dnse_raw_trades(q, symbol_upper, trade_date_str, priority=priority)
            if raw_records is None:
                if not acquire_provider_budget('DNSE', domain='intraday_tape_history', priority=priority):
                    raise ProviderBudgetExhausted(f'budget denied for DNSE intraday_tape_history symbol={symbol_upper} date={trade_date_str}')
                df = q.intraday(date=trade_date_str, get_all=True, page_size=1000)
        except ProviderBudgetExhausted:
            raise
        except Exception as exc:
            if type(exc).__name__ == 'RateLimitError' or 'rate limit' in str(exc).lower():
                raise DnseRateLimitError(f'DNSE rate limit exceeded: symbol={symbol_upper} date={trade_date_str}') from exc
            raise
        finally:
            _vnbroker_log.removeHandler(_watcher)
        if _watcher.triggered:
            raise DnseRateLimitError(f'DNSE rate limit exceeded: symbol={symbol_upper} date={trade_date_str}')

        if raw_records is not None:
            if not raw_records:
                logger.info(
                    'fetch_intraday_tape_history: no data — symbol=%s date=%s',
                    symbol_upper, trade_date_str,
                )
                if v2:
                    record_provider_outcome('DNSE', domain='intraday_history', outcome='empty', probe_owned=probe_owned)
                return []
        elif df is None or df.empty:
            logger.info(
                'fetch_intraday_tape_history: no data — symbol=%s date=%s',
                symbol_upper, trade_date_str,
            )
            if v2:
                record_provider_outcome('DNSE', domain='intraday_history', outcome='empty', probe_owned=probe_owned)
            return []

        # NEW-01/AUD-01: resolve ref_close once per symbol+date (no N+1), use SSOT effective_close.
        _ref_close = None
        try:
            from market_data.models import DailyPrice
            from market_data.pricing import effective_close
            _dp = DailyPrice.objects.filter(symbol=symbol_upper, date__lte=trade_date_str).order_by('-date').first()
            if _dp is not None:
                _ec = effective_close(_dp)
                if _ec is not None:
                    _ref_close = float(_ec)
        except Exception:
            _ref_close = None

        from market_data.session_phase import normalize_tick_side, resolve_session_phase

        results: list[dict[str, Any]] = []
        if raw_records is not None:
            for rec in raw_records:
                utc_ts = _parse_dnse_trade_timestamp(rec.get('time') or rec.get('tradingTime') or rec.get('t'))
                if utc_ts is None:
                    continue
                board_id = str(rec.get('boardId') or rec.get('board_id') or '').strip().upper()
                raw_qty = int(float(rec.get('matchQtty') or rec.get('volume') or rec.get('qty') or rec.get('q') or rec.get('v') or 0))
                if board_id == 'G4':
                    vol_val = raw_qty
                    raw_match = 'ODD_LOT'
                elif board_id in _DNSE_PUT_THROUGH_BOARDS:
                    vol_val = raw_qty * 10
                    raw_match = 'PUT_THROUGH'
                else:
                    vol_val = raw_qty * 10
                    raw_match = rec.get('matchType') or rec.get('match_type')
                raw_side = _normalize_dnse_raw_side(rec.get('side') or rec.get('s') or rec.get('bs'))
                side, phase = normalize_tick_side(raw_side, utc_ts, raw_match)
                price_val = float(rec.get('matchPrice') or rec.get('price') or rec.get('p') or 0)
                if _ref_close is not None and _ref_close >= 5000 and 0 < price_val < 1000 and (_ref_close / price_val) >= 100:
                    price_val = price_val * 1000
                results.append({
                    'timestamp': utc_ts,
                    'price': price_val,
                    'volume': vol_val,
                    'side': side.lower(),
                    'match_type': raw_match or phase,
                    'session_phase': phase,
                    'source': source,
                })
        else:
            for _, row in df.iterrows():
                utc_ts = _parse_dnse_trade_timestamp(row.get('time'))
                if utc_ts is None:
                    continue
                raw_match = row.get('match_type')
                raw_side = _normalize_dnse_raw_side(row.get('side'))
                side, _phase = normalize_tick_side(raw_side, utc_ts, raw_match)
                price_val = float(row.get('price') or 0)
                if _ref_close is not None and _ref_close >= 5000 and 0 < price_val < 1000 and (_ref_close / price_val) >= 100:
                    price_val = price_val * 1000
                results.append({
                    'timestamp': utc_ts,
                    'price': price_val,
                    'volume': int(row.get('volume') or 0),
                    'side': side.lower(),
                    'match_type': raw_match or _phase,
                    'session_phase': _phase,
                    'source': source,
                })

        logger.info(
            'fetch_intraday_tape_history: symbol=%s date=%s ticks=%d source=%s',
            symbol_upper, trade_date_str, len(results), source,
        )
        try:
            from market_data.provider_metrics import record_provider_call
            record_provider_call('DNSE', 'intraday_tape_history', 'success' if results else 'empty')
        except Exception:
            pass
        if v2:
            if results:
                record_provider_success('DNSE', latency_ms=None, domain='intraday_history', probe_owned=probe_owned)
            else:
                record_provider_outcome('DNSE', domain='intraday_history', outcome='empty', probe_owned=probe_owned)
        return results

    except ProviderBudgetExhausted:
        try:
            from market_data.provider_metrics import record_provider_call
            record_provider_call('DNSE', 'intraday_tape_history', 'rate_limited')
        except Exception:
            pass
        raise
    except DnseRateLimitError:
        if v2:
            record_provider_outcome('DNSE', domain='intraday_history', outcome='failure', error='DNSE rate limit', error_class='rate_limited', probe_owned=probe_owned)
        try:
            from market_data.provider_metrics import record_provider_call
            record_provider_call('DNSE', 'intraday_tape_history', 'rate_limited')
        except Exception:
            pass
        raise  # Propagate rate limit — caller (Celery task) sẽ retry
    except Exception as exc:
        if v2:
            record_provider_outcome('DNSE', domain='intraday_history', outcome='failure', error=str(exc)[:500], error_class=classify_provider_error(exc), probe_owned=probe_owned)
        # Không log exception message nếu nó chứa credential info.
        # Chỉ log symbol và date.
        try:
            from market_data.provider_metrics import record_provider_call
            record_provider_call('DNSE', 'intraday_tape_history', 'error')
        except Exception:
            pass
        logger.warning(
            'fetch_intraday_tape_history failed: symbol=%s date=%s',
            symbol_upper, trade_date_str,
        )
        return []
    finally:
        if v2:
            release_probe('DNSE', domain='intraday_history')


def _company_domain_chain(source: str | None, domain: str) -> list[str]:
    """Chain provider cho company/financials; legacy giữ 1 source resolve như hiện hữu."""
    if routing_v2_enabled():
        return get_provider_chain(domain, preferred=source, soc_config=get_soc_vnbroker_config())
    return [_resolve_realtime_source(source)]


def fetch_company_info(symbol: str, source: str = 'KBS') -> dict:
    """
    Fetch company profile details (overview, officers, shareholders, events) from vnbroker.

    S4: thử lần lượt chain SSOT `company` (KBS->VCI); provider fail/rỗng theo ma trận
    §2.2 thì sang provider kế. Hết chain => contract cũ: dict rỗng, không raise.
    """
    symbol_upper = symbol.upper()
    for provider in _company_domain_chain(source, 'company'):
        payload = _fetch_company_info_from_provider(symbol_upper, provider)
        if payload is not None:
            return payload
    return {'overview': {}, 'officers': [], 'shareholders': [], 'events': []}


def _fetch_company_info_from_provider(symbol_upper: str, source: str) -> dict | None:
    """Một provider cho company; None = fail/rỗng để caller thử provider kế."""
    v2 = circuit_v2_enabled()
    probe_owned = False
    if v2:
        if not acquire_probe(source, domain='company'):
            logger.warning('fetch_company_info skipped: circuit gate not acquired source=%s symbol=%s', source, symbol_upper)
            return None
        probe_owned = is_probe_owner()
    agg_error: Exception | None = None
    try:
        from vnbroker.api.company import Company
        company = Company(symbol=symbol_upper, source=source)
        
        # 1. overview
        try:
            if not acquire_provider_budget(source, domain='company', priority='normal'):
                raise ProviderBudgetExhausted('budget denied company overview')
            overview_df = company.overview()
            if overview_df is not None and not overview_df.empty:
                overview_df = overview_df.loc[:, ~overview_df.columns.duplicated()]
                overview_df = overview_df.where(pd.notnull(overview_df), None)
                overview = overview_df.to_dict(orient='records')[0]
            else:
                overview = {}
        except Exception as e:
            logger.error('Error fetching company overview for %s from vnbroker: %s', symbol_upper, e)
            agg_error = e
            overview = {}

        # 2. officers
        try:
            if not acquire_provider_budget(source, domain='company', priority='normal'):
                raise ProviderBudgetExhausted('budget denied company officers')
            officers_df = company.officers()
            if officers_df is not None and not officers_df.empty:
                officers_df = officers_df.loc[:, ~officers_df.columns.duplicated()]
                officers_df = officers_df.where(pd.notnull(officers_df), None)
                officers = officers_df.to_dict(orient='records')
            else:
                officers = []
        except Exception as e:
            logger.error('Error fetching company officers for %s from vnbroker: %s', symbol_upper, e)
            agg_error = e
            officers = []

        # 3. shareholders
        try:
            if not acquire_provider_budget(source, domain='company', priority='normal'):
                raise ProviderBudgetExhausted('budget denied company shareholders')
            shareholders_df = company.shareholders()
            if shareholders_df is not None and not shareholders_df.empty:
                shareholders_df = shareholders_df.loc[:, ~shareholders_df.columns.duplicated()]
                shareholders_df = shareholders_df.where(pd.notnull(shareholders_df), None)
                shareholders = shareholders_df.to_dict(orient='records')
            else:
                shareholders = []
        except Exception as e:
            logger.error('Error fetching company shareholders for %s from vnbroker: %s', symbol_upper, e)
            agg_error = e
            shareholders = []

        # 4. events
        try:
            if not acquire_provider_budget(source, domain='company', priority='normal'):
                raise ProviderBudgetExhausted('budget denied company events')
            events_df = company.events()
            if events_df is not None and not events_df.empty:
                events_df = events_df.loc[:, ~events_df.columns.duplicated()]
                events_df = events_df.where(pd.notnull(events_df), None)
                events = events_df.to_dict(orient='records')
            else:
                events = []
        except Exception as e:
            logger.error('Error fetching company events for %s from vnbroker: %s', symbol_upper, e)
            agg_error = e
            events = []

        try:
            from market_data.provider_metrics import record_provider_call
            record_provider_call(source, 'company', 'success')
        except Exception:
            pass
        _any = any([bool(overview), bool(officers), bool(shareholders), bool(events)])
        # Aggregate outcome worst-of: partial error => failure; all empty => empty; else success (plan §3.3).
        if v2:
            if agg_error is not None:
                err_class = classify_provider_error(agg_error)
                record_provider_failure(source, str(agg_error)[:500], rate_limited=(err_class == 'rate_limited'), domain='company', error_class=err_class, probe_owned=probe_owned)
            elif not _any:
                record_provider_outcome(source, domain='company', outcome='empty', probe_owned=probe_owned)
            else:
                record_provider_success(source, latency_ms=None, domain='company', probe_owned=probe_owned)
        if not _any:
            return None
        return {
            'overview': overview,
            'officers': officers,
            'shareholders': shareholders,
            'events': events,
        }
    except Exception as e:
        try:
            from market_data.provider_metrics import record_provider_call
            record_provider_call(source, 'company', 'error')
        except Exception:
            pass
        if v2:
            err_class = classify_provider_error(e)
            record_provider_failure(source, str(e)[:500], rate_limited=(err_class == 'rate_limited'), domain='company', error_class=err_class, probe_owned=probe_owned)
        logger.error('Failed to fetch company info for %s from vnbroker: %s', symbol_upper, e)
        return None
    finally:
        if v2:
            release_probe(source, domain='company')


def fetch_company_financials(symbol: str, source: str = 'KBS', period: str = 'quarter') -> dict:
    """
    Fetch company ratios, income statement, and balance sheet from vnbroker.

    S4: thử lần lượt chain SSOT `financials` (KBS->VCI); provider fail/rỗng theo
    ma trận §2.2 thì sang provider kế. Hết chain => contract cũ: dict rỗng.
    """
    symbol_upper = symbol.upper()
    period_token = str(period or 'quarter').strip().lower() or 'quarter'
    for provider in _company_domain_chain(source, 'financials'):
        payload = _fetch_company_financials_from_provider(symbol_upper, provider, period_token)
        if payload is not None:
            return payload
    return {'ratio': [], 'income_statement': [], 'balance_sheet': []}


def _fetch_company_financials_from_provider(symbol_upper: str, source: str, period_token: str) -> dict | None:
    """Một provider cho financials; None = fail/rỗng để caller thử provider kế."""
    v2 = circuit_v2_enabled()
    probe_owned = False
    if v2:
        if not acquire_probe(source, domain='financials'):
            logger.warning('fetch_company_financials skipped: circuit gate not acquired source=%s symbol=%s', source, symbol_upper)
            return None
        probe_owned = is_probe_owner()
    agg_error: Exception | None = None
    try:
        from vnbroker.api.financial import Finance
        finance = Finance(symbol=symbol_upper, source=source)

        # 1. ratios
        try:
            if not acquire_provider_budget(source, domain='financials', priority='normal'):
                raise ProviderBudgetExhausted('budget denied financials ratio')
            ratios_df = finance.ratio(period=period_token)
            if ratios_df is not None and not ratios_df.empty:
                ratios_df = ratios_df.loc[:, ~ratios_df.columns.duplicated()]
                ratios_df = ratios_df.where(pd.notnull(ratios_df), None)
                ratios = ratios_df.to_dict(orient='records')
            else:
                ratios = []
        except Exception as e:
            logger.error('Error fetching ratios for %s from vnbroker: %s', symbol_upper, e)
            agg_error = e
            ratios = []

        # 2. income statement
        try:
            if not acquire_provider_budget(source, domain='financials', priority='normal'):
                raise ProviderBudgetExhausted('budget denied financials income')
            income_df = finance.income_statement(period=period_token)
            if income_df is not None and not income_df.empty:
                income_df = income_df.loc[:, ~income_df.columns.duplicated()]
                income_df = income_df.where(pd.notnull(income_df), None)
                income = income_df.to_dict(orient='records')
            else:
                income = []
        except Exception as e:
            logger.error('Error fetching income statement for %s from vnbroker: %s', symbol_upper, e)
            agg_error = e
            income = []

        # 3. balance sheet
        try:
            if not acquire_provider_budget(source, domain='financials', priority='normal'):
                raise ProviderBudgetExhausted('budget denied financials balance')
            balance_df = finance.balance_sheet(period=period_token)
            if balance_df is not None and not balance_df.empty:
                balance_df = balance_df.loc[:, ~balance_df.columns.duplicated()]
                balance_df = balance_df.where(pd.notnull(balance_df), None)
                balance = balance_df.to_dict(orient='records')
            else:
                balance = []
        except Exception as e:
            logger.error('Error fetching balance sheet for %s from vnbroker: %s', symbol_upper, e)
            agg_error = e
            balance = []

        try:
            from market_data.provider_metrics import record_provider_call
            record_provider_call(source, 'financials', 'success')
        except Exception:
            pass
        _any = any([bool(ratios), bool(income), bool(balance)])
        if v2:
            if agg_error is not None:
                err_class = classify_provider_error(agg_error)
                record_provider_failure(source, str(agg_error)[:500], rate_limited=(err_class == 'rate_limited'), domain='financials', error_class=err_class, probe_owned=probe_owned)
            elif not _any:
                record_provider_outcome(source, domain='financials', outcome='empty', probe_owned=probe_owned)
            else:
                record_provider_success(source, latency_ms=None, domain='financials', probe_owned=probe_owned)
        if not _any:
            return None
        return {
            'ratio': ratios,
            'income_statement': income,
            'balance_sheet': balance,
        }
    except Exception as e:
        try:
            from market_data.provider_metrics import record_provider_call
            record_provider_call(source, 'financials', 'error')
        except Exception:
            pass
        if v2:
            err_class = classify_provider_error(e)
            record_provider_failure(source, str(e)[:500], rate_limited=(err_class == 'rate_limited'), domain='financials', error_class=err_class, probe_owned=probe_owned)
        logger.error('Failed to fetch company financials for %s from vnbroker: %s', symbol_upper, e)
        return None
    finally:
        if v2:
            release_probe(source, domain='financials')


def fetch_rss_news(symbol: str) -> list[dict]:
    """
    Fetch news for a symbol using Google News RSS search feed.
    """
    symbol_upper = symbol.upper()
    url = f"https://news.google.com/rss/search?q={symbol_upper}&hl=vi&gl=VN&ceid=VN:vi"
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}
    try:
        import xml.etree.ElementTree as ET
        response = httpx.get(url, headers=headers, timeout=10.0)
        if response.status_code != 200:
            return []
        root = ET.fromstring(response.content)
        news_items = []
        for item in root.findall(".//item"):
            title = item.find("title").text if item.find("title") is not None else ""
            link = item.find("link").text if item.find("link") is not None else ""
            pub_date = item.find("pubDate").text if item.find("pubDate") is not None else ""
            # Clean title (remove trailing source name like "- CafeF")
            clean_title = title.rsplit(" - ", 1)[0] if " - " in title else title
            news_items.append({
                'news_id': f"rss:{hash(link)}",
                'title': clean_title,
                'summary': '',
                'url': link,
                'published_at': pub_date,
                'source': 'Google News',
            })
        return news_items
    except Exception as e:
        logger.error('Error fetching Google News RSS for %s: %s', symbol_upper, e)
        return []


def _clean_financials_nan(obj):
    """Recursively replace NaN/Inf with None so cached payloads are JSON-safe."""
    import math
    if isinstance(obj, dict):
        return {k: _clean_financials_nan(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean_financials_nan(x) for x in obj]
    if isinstance(obj, float) and (math.isnan(obj) or math.isinf(obj)):
        return None
    return obj


def _coerce_financial_number(value):
    """Số là number, thiếu là None (không ""). Non-numeric giữ nguyên."""
    if value is None:
        return None
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        try:
            import math
            if isinstance(value, float) and (math.isnan(value) or math.isinf(value)):
                return None
        except Exception:
            return None
        return value
    if isinstance(value, str):
        text = value.strip()
        if text == '':
            return None
        try:
            num = float(text)
            import math
            if math.isnan(num) or math.isinf(num):
                return None
            return int(num) if num.is_integer() else num
        except (TypeError, ValueError):
            return value
    return value


def _typed_financial_record(raw, period):
    """Chuẩn hoá 1 record: 5 key cố định (period/year/quarter/report_date/items)."""
    raw = raw if isinstance(raw, dict) else {}
    try:
        year = raw.get('year')
        year = int(year) if year is not None and str(year).strip() != '' else None
    except (TypeError, ValueError):
        year = None
    quarter = raw.get('quarter')
    quarter = str(quarter).strip() if quarter is not None and str(quarter).strip() != '' else None
    report_date = raw.get('report_date')
    report_date = str(report_date).strip() if report_date is not None and str(report_date).strip() != '' else None
    return {
        'period': period,
        'year': year,
        'quarter': quarter,
        'report_date': report_date,
        'items': {k: _coerce_financial_number(v) for k, v in raw.items()},
    }


def get_company_financials_response(symbol: str, force: bool = False, period: str = 'quarter') -> dict:
    """
    SSOT: canonical cached fetch of company financials from vnbroker.

    Single gateway for all vnbroker financials data (ratio / income_statement /
    balance_sheet). Caches 12h in Django cache under ``stock_financials:{symbol}:{period}``
    — the same key consumed by StockManagementFinancialsView — so every consumer
    shares one source of truth and one cache. Returns the cached response payload
    ``{symbol, period, financials, cash_flow, note}``. On failure returns an empty-but-valid payload
    (graceful, no crash) and does NOT cache the failure (allows retry on next call).
    """
    from django.core.cache import cache

    symbol = symbol.upper()
    period_token = str(period or 'quarter').strip().lower() or 'quarter'
    cache_key = f"stock_financials:{symbol}:{period_token}"

    if not force:
        cached = cache.get(cache_key)
        if cached is not None:
            return cached

    try:
        fin = fetch_company_financials(symbol, source=_resolve_realtime_source('KBS', domain='financials'), period=period_token)
    except Exception as e:
        logger.error('get_company_financials_response: fetch failed for %s: %s', symbol, e)
        fin = {'ratio': [], 'income_statement': [], 'balance_sheet': []}

    response_data = _clean_financials_nan({
        'symbol': symbol,
        'period': period_token,
        'financials': {
            'ratio': [_typed_financial_record(r, period_token) for r in (fin.get('ratio') or [])],
            'income_statement': [_typed_financial_record(r, period_token) for r in (fin.get('income_statement') or [])],
            'balance_sheet': [_typed_financial_record(r, period_token) for r in (fin.get('balance_sheet') or [])],
        },
        'cash_flow': None,
        'note': 'financials_loaded_successfully',
    })

    cache.set(cache_key, response_data, timeout=43200)  # 12 hours
    return response_data


# ---------------------------------------------------------------------------
# CachedSymbolGroup sync — SSOT cho nhóm thị trường
# ---------------------------------------------------------------------------

_PROVIDER_SYNC_ORDER = ('KBS', 'VCI', 'TCBS')

# Static display metadata — vnbroker chỉ trả category/group_name, KHÔNG trả color/order/group_type.
# Map này cung cấp visual properties cho UI, giữ nguyên khi provider thay đổi.
_GROUP_METADATA: dict[str, dict[str, Any]] = {
    # ── Sector groups (hardcoded ở backend, frontend chỉ hiển thị) ──
    'Ngân hàng':             {'group_type': 'SECTOR', 'color': '#3b82f6', 'display_order': 1},
    'Bất động sản':          {'group_type': 'SECTOR', 'color': '#f59e0b', 'display_order': 2},
    'Thép & Vật liệu':       {'group_type': 'SECTOR', 'color': '#ef4444', 'display_order': 3},
    'Dầu khí':               {'group_type': 'SECTOR', 'color': '#8b5cf6', 'display_order': 4},
    'Công nghệ':             {'group_type': 'SECTOR', 'color': '#22c55e', 'display_order': 5},
    'Bán lẻ & Tiêu dùng':   {'group_type': 'SECTOR', 'color': '#ec4899', 'display_order': 6},
    # ── Index groups (từ vnbroker) ──
    'VN30':                  {'group_type': 'INDEX',  'color': '#6366f1', 'display_order': 10},
    'VN50':                  {'group_type': 'INDEX',  'color': '#818cf8', 'display_order': 11},
    'VN100':                 {'group_type': 'INDEX',  'color': '#14b8a6', 'display_order': 12},
    'VNX50':                 {'group_type': 'INDEX',  'color': '#0ea5e9', 'display_order': 13},
    'VNXALL':                {'group_type': 'INDEX',  'color': '#06b6d4', 'display_order': 14},
    'VNALL':                 {'group_type': 'INDEX',  'color': '#0891b2', 'display_order': 15},
    'VNSmallCap':            {'group_type': 'INDEX',  'color': '#a78bfa', 'display_order': 16},
    'VNMidCap':              {'group_type': 'INDEX',  'color': '#c084fc', 'display_order': 17},
    'VNSI':                  {'group_type': 'INDEX',  'color': '#e879f9', 'display_order': 18},
    'HNX30':                 {'group_type': 'INDEX',  'color': '#f43f5e', 'display_order': 19},
    # ── Exchange groups (từ vnbroker) ──
    'HOSE':                  {'group_type': 'EXCHANGE', 'color': '#10b981', 'display_order': 30},
    'HNX':                   {'group_type': 'EXCHANGE', 'color': '#6366f1', 'display_order': 31},
    'UPCOM':                 {'group_type': 'EXCHANGE', 'color': '#ec4899', 'display_order': 32},
    # ── Other groups (từ vnbroker) ──
    'ETF':                   {'group_type': 'ETF',      'color': '#f59e0b', 'display_order': 40},
    'CW':                    {'group_type': 'CW',       'color': '#8b5cf6', 'display_order': 41},
    'BOND':                  {'group_type': 'BOND',     'color': '#22c55e', 'display_order': 42},
    'FU_INDEX':              {'group_type': 'DERIVATIVE', 'color': '#ef4444', 'display_order': 43},
    # ── VCI extended groups ──
    'HNXCon':                {'group_type': 'INDEX',  'color': '#fb923c', 'display_order': 20},
    'HNXFin':                {'group_type': 'INDEX',  'color': '#fb923c', 'display_order': 21},
    'HNXLCap':               {'group_type': 'INDEX',  'color': '#fb923c', 'display_order': 22},
    'HNXMSCap':              {'group_type': 'INDEX',  'color': '#fb923c', 'display_order': 23},
    'HNXMan':                {'group_type': 'INDEX',  'color': '#fb923c', 'display_order': 24},
}

# Sector groups — hardcoded ở backend, không sync từ vnbroker (provider không có sector).
_SECTOR_GROUPS: list[dict[str, Any]] = [
    {
        'group_name': 'Ngân hàng',
        'group_code': 'SECTOR_BANK',
        'category': 'Sector — VN',
        'description': 'Nhóm ngân hàng',
        'group_type': 'SECTOR',
        'color': '#3b82f6',
        'display_order': 1,
    },
    {
        'group_name': 'Bất động sản',
        'group_code': 'SECTOR_RE',
        'category': 'Sector — VN',
        'description': 'Nhóm bất động sản',
        'group_type': 'SECTOR',
        'color': '#f59e0b',
        'display_order': 2,
    },
    {
        'group_name': 'Thép & Vật liệu',
        'group_code': 'SECTOR_MAT',
        'category': 'Sector — VN',
        'description': 'Nhóm thép và vật liệu xây dựng',
        'group_type': 'SECTOR',
        'color': '#ef4444',
        'display_order': 3,
    },
    {
        'group_name': 'Dầu khí',
        'group_code': 'SECTOR_OG',
        'category': 'Sector — VN',
        'description': 'Nhóm dầu khí và năng lượng',
        'group_type': 'SECTOR',
        'color': '#8b5cf6',
        'display_order': 4,
    },
    {
        'group_name': 'Công nghệ',
        'group_code': 'SECTOR_TECH',
        'category': 'Sector — VN',
        'description': 'Nhóm công nghệ và viễn thông',
        'group_type': 'SECTOR',
        'color': '#22c55e',
        'display_order': 5,
    },
    {
        'group_name': 'Bán lẻ & Tiêu dùng',
        'group_code': 'SECTOR_RET',
        'category': 'Sector — VN',
        'description': 'Nhóm bán lẻ và hàng tiêu dùng',
        'group_type': 'SECTOR',
        'color': '#ec4899',
        'display_order': 6,
    },
]


def sync_cached_symbol_groups(*, source: str | None = None) -> dict[str, Any]:
    """Sync nhóm thị trường từ vnbroker provider + sector groups vào CachedSymbolGroup.

    1. Upsert sector groups (hardcoded) — luôn sync, không phụ thuộc provider.
    2. Gọi listing.get_supported_groups() → upsert vào DB.
    3. Với mỗi group, populate group_type/color/display_order từ _GROUP_METADATA.
    4. Soft-deactivate groups không còn ở provider (giữ sector groups).

    Returns:
        dict: {synced: int, deactivated: int, source: str, error: str|None}
    """
    from service_ops.models import CachedSymbolGroup  # lazy import — cross package

    imported_names: set[str] = set()
    synced = 0

    # ── Step 1: Upsert sector groups (hardcoded, không phụ thuộc provider) ──
    for sg in _SECTOR_GROUPS:
        meta = _GROUP_METADATA.get(sg['group_name'], {})
        CachedSymbolGroup.objects.update_or_create(
            group_name=sg['group_name'],
            defaults={
                'group_code': sg['group_code'],
                'category': sg['category'],
                'description': sg['description'],
                'source_provider': 'SECTOR',
                'group_type': meta.get('group_type', sg.get('group_type', 'SECTOR')),
                'color': meta.get('color', sg.get('color', '')),
                'display_order': meta.get('display_order', sg.get('display_order', 999)),
                'symbol_count': None,
                'is_active': True,
            },
        )
        imported_names.add(sg['group_name'])
        synced += 1

    # ── Step 2: Sync từ vnbroker provider ──
    providers_to_try = [source.upper()] if source else list(_PROVIDER_SYNC_ORDER)
    provider_source = None

    for prov in providers_to_try:
        try:
            normalized = _resolve_realtime_source(prov, domain='listing')
            listing_class = _load_listing_adapter_class()
            client = listing_class(source=normalized)

            groups_df = client.get_supported_groups()
            if groups_df is None or (hasattr(groups_df, 'empty') and groups_df.empty):
                logger.warning('sync_cached_symbol_groups: %s trả về empty groups', normalized)
                continue

            provider_source = normalized

            for _, row in groups_df.iterrows():
                group_name = str(row.get('group_name', '')).strip()
                if not group_name:
                    continue

                group_code = str(row.get('group_code', '')).strip()
                category = str(row.get('category', '')).strip()
                description = str(row.get('description', '')).strip()

                meta = _GROUP_METADATA.get(group_name, {})

                # Đếm symbols — lazy, có thể fail
                symbol_count = None
                try:
                    symbols = client.symbols_by_group(group=group_name)
                    if symbols is not None and hasattr(symbols, '__len__'):
                        symbol_count = len(symbols)
                except Exception:
                    pass

                CachedSymbolGroup.objects.update_or_create(
                    group_name=group_name,
                    defaults={
                        'group_code': group_code,
                        'category': category,
                        'description': description,
                        'source_provider': normalized,
                        'symbol_count': symbol_count,
                        'group_type': meta.get('group_type', ''),
                        'color': meta.get('color', ''),
                        'display_order': meta.get('display_order', 999),
                        'is_active': True,
                    },
                )
                imported_names.add(group_name)
                synced += 1

            # Soft-deactivate provider groups không còn ở provider này
            deactivated = CachedSymbolGroup.objects.filter(
                is_active=True,
                source_provider=normalized,
            ).exclude(
                group_name__in=imported_names,
            ).update(is_active=False)

            logger.info(
                'sync_cached_symbol_groups: synced=%d, deactivated=%d, source=%s',
                synced, deactivated, normalized,
            )
            return {'synced': synced, 'deactivated': deactivated, 'source': normalized, 'error': None}

        except Exception as exc:
            logger.warning('sync_cached_symbol_groups: provider %s fail: %s', prov, exc)
            continue

    # Sector groups synced even if all providers fail
    if synced > 0:
        return {'synced': synced, 'deactivated': 0, 'source': 'SECTOR', 'error': None}

    return {
        'synced': 0,
        'deactivated': 0,
        'source': 'none',
        'error': 'Tất cả vnbroker providers đều không khả dụng',
    }




def _daily_bars(symbol: str, start, end, *, basis: str = "both"):
    """Thin wrapper to vnbroker 3.9.0 daily_bars (mockable seam)."""
    from vnbroker import Vnbroker

    return Vnbroker().daily_bars(
        symbol, start.isoformat(), end.isoformat(), basis=basis,
    )


def fetch_dual_write_bars(symbol: str, start, end) -> list[dict]:
    """P2 dual-write: tra dict close_raw/close_adjusted tu vnbroker 3.9.0.

    Flag DUAL_WRITE_PRICE_ENABLED bat (mock, 0 request that when tested);
    khong ghi DB, khong doi DailyPrice.close.
    """
    import os

    if os.getenv('DUAL_WRITE_PRICE_ENABLED', '0') != '1':
        return []
    from market_data.cafef_dual_write import map_frame_to_rows

    frame = _daily_bars(symbol.upper(), start, end, basis='both')
    return map_frame_to_rows(frame, symbol.upper())
