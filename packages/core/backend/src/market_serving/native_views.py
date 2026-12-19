"""
C2 — Native realtime views for market_serving.

Includes unified-alerts / whale-feed-aggregate / whale-campaigns contracts
relocated from legacy_views.py (COMPAT-001 + COMPAT-002). All views read from
native core signal tables (UnifiedAlert, WhaleAlertCanonical); no legacy shim
remains.

All views require IsAuthenticated; symbol param is always uppercased.
"""
import base64
import hashlib
import json
import logging
import os
from datetime import date, datetime, time, timedelta

from django.db import DatabaseError
from django.core.cache import cache as _django_cache
from django.db.models import Avg, Max, Prefetch, Q, Sum

try:
    from .views import MarketDataThrottle
except Exception:  # pragma: no cover - fallback for isolated import
    from rest_framework.throttling import UserRateThrottle

    class MarketDataThrottle(UserRateThrottle):
        scope = 'market_data'
        rate = '120/min'
from django.utils import timezone
from drf_spectacular.openapi import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

from market_data.models import IntradayTick
from market_data.pricing import effective_close

from .models import SymbolSnapshot

logger = logging.getLogger(__name__)


def _num(value):
    """Decimal -> JSON number; None stays None (never "")."""
    if value is None:
        return None
    return float(value)


class RealtimeDataThrottle(UserRateThrottle):
    """Independent bucket for realtime ticker polling — does not share the global 'user' quota."""
    scope = 'realtime_data'


@extend_schema(
    summary='RealtimeTickerView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    responses={
        200: OpenApiTypes.OBJECT,
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class RealtimeTickerView(APIView):
    """GET /api/realtime/ticker/<symbol>/ — latest snapshot for a single symbol."""
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [RealtimeDataThrottle]

    def get(self, request, symbol):
        from identity_access.permissions import require_pat_scopes_or_human_session
        require_pat_scopes_or_human_session(request, 'market:read')
        symbol = symbol.upper()
        today = date.today()
        snap = SymbolSnapshot.objects.filter(symbol=symbol, session_date=today).first()
        if not snap:
            snap = SymbolSnapshot.objects.filter(symbol=symbol).order_by('-session_date', '-fetched_at').first()
        if not snap:
            return Response({
                'symbol': symbol,
                'price': None,
                'stale': True,
                'source': 'no_data',
            })
        return Response({
            'symbol': snap.symbol,
            'price': _num(snap.price),
            'current_price': _num(snap.price),
            'prev_price': _num(snap.reference_price),
            'price_change': _num(snap.price_change),
            'change_value': _num(snap.price_change),
            'price_change_pct': _num(snap.price_change_pct),
            'change_pct': float(snap.price_change_pct),
            'volume': snap.volume,
            'market_status': snap.market_status,
            'stale': snap.stale,
            'source': snap.source,
            'fetched_at': snap.fetched_at.isoformat(),
        })


@extend_schema(
    summary='RealtimeTickerListView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    responses={
        200: OpenApiTypes.OBJECT,
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class RealtimeTickerListView(APIView):
    """GET /api/realtime/tickers/?symbols=VCB,HPG — batch snapshot lookup."""
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [RealtimeDataThrottle]

    _MAX_SYMBOLS = 100

    def get(self, request):
        from identity_access.permissions import require_pat_scopes_or_human_session
        require_pat_scopes_or_human_session(request, 'market:read')
        today = date.today()
        max_date = SymbolSnapshot.objects.aggregate(max_date=Max('session_date'))['max_date']
        target_date = max_date or today

        symbols_raw = request.query_params.get('symbols', '')
        if symbols_raw:
            symbols = [s.strip().upper() for s in symbols_raw.split(',') if s.strip()][:self._MAX_SYMBOLS]
            # Fetch latest session_date per symbol so symbols missing on the
            # global target_date still return their most recent snapshot.
            latest_dates = (
                SymbolSnapshot.objects.filter(symbol__in=symbols)
                .values('symbol')
                .annotate(latest_date=Max('session_date'))
            )
            q_filter = Q()
            for entry in latest_dates:
                q_filter |= Q(symbol=entry['symbol'], session_date=entry['latest_date'])
            qs = SymbolSnapshot.objects.filter(q_filter) if q_filter else SymbolSnapshot.objects.none()
        else:
            qs = SymbolSnapshot.objects.filter(session_date=target_date).order_by('symbol')[:self._MAX_SYMBOLS]
        # Return as dict keyed by symbol so frontend can do Object.values(tickersMap)
        result = {}
        for s in qs:
            result[s.symbol] = {
                'symbol': s.symbol,
                'price': _num(s.price),
                'current_price': _num(s.price),
                'prev_price': _num(s.reference_price),
                'price_change': _num(s.price_change),
                'change_value': _num(s.price_change),
                'price_change_pct': _num(s.price_change_pct),
                'change_pct': float(s.price_change_pct),
                'volume': s.volume,
                'reference_price': _num(s.reference_price),
                'ceiling': _num(s.ceiling) if s.ceiling else None,
                'floor': _num(s.floor) if s.floor else None,
                'high_price': _num(s.high) if s.high else None,
                'low_price': _num(s.low) if s.low else None,
                'open_price': _num(s.open) if s.open else None,
                'market_status': s.market_status,
                'stale': s.stale,
            }
        return Response(result)


_INTRADAY_SIDE_MAP = {'B': 'BUY', 'S': 'SELL', 'BUY': 'BUY', 'SELL': 'SELL'}


def _normalize_trade(t: dict) -> dict:
    return {
        'time': t.get('ts') or t.get('time') or t.get('datetime', ''),
        'price': float(t.get('price', 0)),
        'volume': int(t.get('volume', 0)),
        'side': _INTRADAY_SIDE_MAP.get(str(t.get('side', '')).upper(), 'NO'),
    }


def _serialize_intraday_tick(tick: IntradayTick) -> dict:
    return {
        'time': timezone.localtime(tick.timestamp).strftime('%H:%M:%S'),
        'price': float(tick.price),
        'volume': int(tick.volume),
        'side': _INTRADAY_SIDE_MAP.get(str(tick.side).upper(), 'NO'),
    }


@extend_schema(
    summary='RealtimeIntradayView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    responses={
        200: OpenApiTypes.OBJECT,
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class RealtimeIntradayView(APIView):
    """GET /core/v1/realtime/intraday/<symbol>/ — [LEGACY/COMPAT] flat intraday trades (bars=trades). Canonical endpoint: GET /core/v1/market-data/intraday-tape/<symbol>/ (IntradayTapeView, envelope with match_type/ts)."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, symbol):
        from identity_access.permissions import require_pat_scopes_or_human_session
        require_pat_scopes_or_human_session(request, 'market:read')
        symbol = symbol.upper()
        try:
            page_size = max(1, min(int(request.query_params.get('page_size', 50)), 200))
        except (TypeError, ValueError):
            page_size = 50

        served_at = timezone.now()
        latest_tick = (
            IntradayTick.objects.filter(symbol=symbol)
            .only('timestamp', 'created_at')
            .order_by('-timestamp')
            .first()
        )
        if latest_tick is None:
            return Response({
                'symbol': symbol,
                'trades': [],
                'bars': [],
                'total': 0,
                'source': 'intraday_tick_db_missing',
                'stale': True,
                'fetched_at': None,
                'source_event_at': None,
                'served_at': served_at.isoformat(),
                'age_seconds': None,
                'stale_over_threshold': False,
                'stale_threshold_seconds': None,
                'rate_limited': False,
            })

        latest_trade_date = timezone.localdate(latest_tick.timestamp)
        _day_start = timezone.make_aware(datetime.combine(latest_trade_date, time.min))
        _day_end = _day_start + timedelta(days=1)
        tick_rows = list(
            IntradayTick.objects.filter(symbol=symbol, timestamp__gte=_day_start, timestamp__lt=_day_end)
            .order_by('-timestamp')[:page_size]
        )
        trades = [_serialize_intraday_tick(tick) for tick in tick_rows]
        age_seconds = max(int((served_at - latest_tick.timestamp).total_seconds()), 0)

        return Response({
            'symbol': symbol,
            'trades': trades,
            'bars': trades,
            'total': len(trades),
            'source': 'intraday_tick_db',
            'stale': latest_trade_date != timezone.localdate(),
            'fetched_at': latest_tick.created_at.isoformat() if latest_tick.created_at else latest_tick.timestamp.isoformat(),
            'source_event_at': latest_tick.timestamp.isoformat(),
            'served_at': served_at.isoformat(),
            'age_seconds': age_seconds,
            'stale_over_threshold': False,
            'stale_threshold_seconds': None,
            'rate_limited': False,
        })


@extend_schema(
    summary='RealtimePriceBoardView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    responses={
        200: OpenApiTypes.OBJECT,
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class RealtimePriceBoardView(APIView):
    """GET /api/realtime/price-board/<symbol>/ — price board snapshot."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, symbol):
        from identity_access.permissions import require_pat_scopes_or_human_session
        require_pat_scopes_or_human_session(request, 'market:read')
        symbol = symbol.upper()
        today = date.today()
        snap = SymbolSnapshot.objects.filter(symbol=symbol, session_date=today).first()
        if not snap:
            snap = SymbolSnapshot.objects.filter(symbol=symbol).order_by('-session_date', '-fetched_at').first()
        if not snap:
            return Response({'symbol': symbol, 'data': None, 'stale': True})
        return Response({
            'symbol': snap.symbol,
            'price': _num(snap.price),
            'current_price': _num(snap.price),
            'prev_price': _num(snap.reference_price),
            'price_change': _num(snap.price_change),
            'price_change_pct': _num(snap.price_change_pct),
            'volume': snap.volume,
            'market_status': snap.market_status,
            'stale': snap.stale,
            'fetched_at': snap.fetched_at.isoformat(),
        })


@extend_schema(
    summary='RealtimeBreadthView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    responses={
        200: OpenApiTypes.OBJECT,
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class RealtimeBreadthView(APIView):
    """GET /api/realtime/breadth/<symbol>/ — market breadth aggregate."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, symbol):
        from identity_access.permissions import require_pat_scopes_or_human_session
        require_pat_scopes_or_human_session(request, 'market:read')
        # symbol param is accepted but breadth is market-wide aggregate
        today = date.today()
        max_date = SymbolSnapshot.objects.aggregate(max_date=Max('session_date'))['max_date']
        target_date = max_date or today
        qs = SymbolSnapshot.objects.filter(session_date=target_date)
        total = qs.count()
        advancing = qs.filter(price_change__gt=0).count()
        declining = qs.filter(price_change__lt=0).count()
        return Response({
            'symbol': symbol.upper(),
            'total': total,
            'advancing': advancing,
            'declining': declining,
            'unchanged': total - advancing - declining,
        })


# ── Whale feed contract REV.2.1 ─────────────────────────────────────────────
# Only per-tick rows belong in whale_orders[]. WhaleAlertCanonical also receives
# session aggregates (`tick_session:` from detect_and_store_global_whale_alerts →
# materialize_whale_feed_aggregate) whose matched_value is clamped at 5B and whose
# executed_at is the Celery run time — including them would draw fake whale
# bubbles and double-count the summary. G0 probe 2026-11-24: 6.290 such rows.
_WHALE_TICK_SOURCE_PREFIX = 'whale_tick:'
# Whale bubble UX: default (caller khong truyen min_value) van 500M de giu
# hop dong cu; floor/ceiling la clamp cho cac caller moi. Cap env la nut
# overload thuc (khong doi contract).
_WHALE_DEFAULT_MIN_VALUE = int(os.getenv('VNI_WHALE_DEFAULT_MIN_VALUE', '500000000'))
_WHALE_MIN_VALUE_FLOOR = int(os.getenv('VNI_WHALE_MIN_VALUE_FLOOR', '50000'))
_WHALE_MAX_MIN_VALUE = int(os.getenv('VNI_WHALE_MAX_MIN_VALUE', '100000000000'))
_WHALE_TICK_QUERY_CAP = int(os.getenv('VNI_WHALE_TICK_QUERY_CAP', '200000'))
_WHALE_SHARK_MIN = 1_000_000_000
_WHALE_WHALE_MIN = 5_000_000_000
_WHALE_SUMMARY_KEYS = (
    'buy_value', 'sell_value', 'whale_buy', 'whale_sell',
    'shark_buy', 'shark_sell', 'small_buy', 'small_sell',
)


def _whale_size_class(matched_value: int) -> str:
    if matched_value >= _WHALE_WHALE_MIN:
        return 'whale'
    if matched_value >= _WHALE_SHARK_MIN:
        return 'shark'
    return 'small'


def _whale_local_iso(value):
    if value is None:
        return None
    if timezone.is_aware(value):
        value = timezone.localtime(value)
    return value.isoformat()


def _empty_whale_summary() -> dict:
    return {key: 0 for key in _WHALE_SUMMARY_KEYS}


def _parse_iso_param(raw):
    if not raw:
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace('Z', '+00:00'))
        if timezone.is_naive(parsed):
            parsed = timezone.make_aware(parsed, timezone.get_default_timezone())
        return parsed
    except (TypeError, ValueError):
        return None


def build_whale_feed_payload(symbol, *, from_dt=None, to_dt=None,
                             min_value=_WHALE_DEFAULT_MIN_VALUE, limit=50,
                             cursor=None, alert_limit=50) -> dict:
    """Contract SSOT for /core/v1/realtime/whale-feed/<symbol>/ (flat, +07:00)."""
    from signal_intelligence.models import WhaleAlertCanonical

    symbol = symbol.upper()

    # Version token (Redis) — fail-open.
    rev_key = f'core:whale_rev:{symbol}'
    try:
        rev = _django_cache.get(rev_key)
        if rev is None:
            rev = 0
            _django_cache.set(rev_key, 0, timeout=30)
    except Exception:
        rev = 0

    scope_hash = hashlib.md5(f'{from_dt}|{to_dt}'.encode('utf-8', 'replace')).hexdigest()[:8]
    cursor_hash = hashlib.md5(str(cursor or '').encode('utf-8', 'replace')).hexdigest()[:8]
    cache_key = f'core:whale_feed:v1:{symbol}:{rev}:{scope_hash}:m{min_value}:l{limit}:c{cursor_hash}'

    try:
        cached = _django_cache.get(cache_key)
        if cached is not None:
            return cached
    except Exception:
        pass

    from signal_intelligence.models import WhaleAlertCanonical, UnifiedAlert

    base_qs = WhaleAlertCanonical.objects.filter(
        symbol=symbol,
        alert__source_ref__startswith=_WHALE_TICK_SOURCE_PREFIX,
        matched_value__gte=min_value,
    )

    if from_dt is None and to_dt is None:
        latest_session = base_qs.aggregate(latest=Max('session_date'))['latest']
        if latest_session is not None:
            base_qs = base_qs.filter(session_date=latest_session)
    else:
        if from_dt is not None:
            base_qs = base_qs.filter(
                executed_at__gte=from_dt,
                session_date__gte=timezone.localtime(from_dt).date(),
            )
        if to_dt is not None:
            base_qs = base_qs.filter(
                executed_at__lte=to_dt,
                session_date__lte=timezone.localtime(to_dt).date(),
            )

    agg = base_qs.aggregate(
        max_executed_at=Max('executed_at'),
        buy_value=Sum('matched_value', filter=Q(side='buy')),
        sell_value=Sum('matched_value', filter=Q(side='sell')),
        whale_buy=Sum('matched_value', filter=Q(side='buy', matched_value__gte=_WHALE_WHALE_MIN)),
        whale_sell=Sum('matched_value', filter=Q(side='sell', matched_value__gte=_WHALE_WHALE_MIN)),
        shark_buy=Sum('matched_value', filter=Q(side='buy', matched_value__gte=_WHALE_SHARK_MIN, matched_value__lt=_WHALE_WHALE_MIN)),
        shark_sell=Sum('matched_value', filter=Q(side='sell', matched_value__gte=_WHALE_SHARK_MIN, matched_value__lt=_WHALE_WHALE_MIN)),
        small_buy=Sum('matched_value', filter=Q(side='buy', matched_value__lt=_WHALE_SHARK_MIN)),
        small_sell=Sum('matched_value', filter=Q(side='sell', matched_value__lt=_WHALE_SHARK_MIN)),
    )
    summary = _empty_whale_summary()
    for key in _WHALE_SUMMARY_KEYS:
        summary[key] = int(agg.get(key) or 0)
    summary['buy_value'] = int(agg.get('buy_value') or 0)
    summary['sell_value'] = int(agg.get('sell_value') or 0)

    updated_at = agg.get('max_executed_at')
    revision = int(updated_at.timestamp()) if updated_at is not None else 0

    page_qs = base_qs
    if cursor:
        try:
            decoded = json.loads(base64.urlsafe_b64decode(cursor.encode('ascii')).decode('ascii'))
            last_ts = datetime.fromisoformat(decoded['ts'])
            last_pk = int(decoded['id'])
            page_qs = page_qs.filter(
                Q(executed_at__lt=last_ts) | Q(executed_at=last_ts, pk__lt=last_pk)
            )
        except (KeyError, TypeError, ValueError, UnicodeDecodeError):
            pass  # opaque cursor: bad input means first page, never an error

    page_qs = page_qs.order_by('-executed_at', '-pk')
    fetch_n = min(limit, _WHALE_TICK_QUERY_CAP) + 1
    page_rows_with_probe = list(page_qs[:fetch_n])
    cap_hit = _WHALE_TICK_QUERY_CAP <= limit and len(page_rows_with_probe) > _WHALE_TICK_QUERY_CAP
    if cap_hit:
        page_rows_with_probe = page_rows_with_probe[:_WHALE_TICK_QUERY_CAP]
    page_rows = page_rows_with_probe[:limit]
    truncated = cap_hit

    orders = [{
        'order_id': row.order_id or str(row.pk),
        'ts': _whale_local_iso(row.executed_at),
        'price': float(row.price),
        'volume': int(row.volume),
        'matched_value': int(row.matched_value),
        'side': row.side,
        'size_class': _whale_size_class(row.matched_value),
        'buyer_broker': None,
        'seller_broker': None,
    } for row in page_rows]

    next_cursor = None
    if len(page_rows_with_probe) > limit and page_rows:
        last = page_rows[-1]
        next_cursor = base64.urlsafe_b64encode(json.dumps({
            'ts': last.executed_at.isoformat(), 'id': str(last.pk),
        }).encode('ascii')).decode('ascii')

    alerts_key = f'core:whale_alerts_top:{symbol}:{alert_limit}:{rev}'
    try:
        alerts = _django_cache.get(alerts_key)
        if alerts is None:
            alert_rows = UnifiedAlert.objects.filter(symbol=symbol).order_by('-triggered_at')[:alert_limit]
            alerts = [{
                'id': str(a.alert_id),
                'alert_type': a.alert_type,
                'severity': a.severity,
                'title': a.title,
                'value': str(a.value) if a.value is not None else None,
                'direction': a.direction,
                'triggered_at': a.triggered_at.isoformat(),
            } for a in alert_rows]
            _django_cache.set(alerts_key, alerts, timeout=20)
    except Exception:
        alert_rows = UnifiedAlert.objects.filter(symbol=symbol).order_by('-triggered_at')[:alert_limit]
        alerts = [{
            'id': str(a.alert_id),
            'alert_type': a.alert_type,
            'severity': a.severity,
            'title': a.title,
            'value': str(a.value) if a.value is not None else None,
            'direction': a.direction,
            'triggered_at': a.triggered_at.isoformat(),
        } for a in alert_rows]

    data_as_of = _whale_local_iso(updated_at) if updated_at else None
    freshness_seconds = None
    if updated_at is not None:
        _ua = updated_at
        if timezone.is_naive(_ua):
            _ua = timezone.make_aware(_ua, timezone.get_current_timezone())
        freshness_seconds = max(0, int((timezone.now() - _ua).total_seconds()))

    payload = {
        'symbol': symbol,
        'revision': revision,
        'updated_at': _whale_local_iso(updated_at),
        'data_as_of': data_as_of,
        'freshness_seconds': freshness_seconds,
        'whale_orders': orders,
        'alerts': alerts,
        'summary': summary,
        'next_cursor': next_cursor,
        'source': 'whale_alert_canonical',
        'data_quality': 'truncated' if truncated else 'provider_side_from_tick',
        'freshness_by_tier': {'hot': '<=300s', 'warm': '<=900s', 'cold': 'backfill_only'},
        'retention_days': 365,
    }

    today = timezone.localdate()
    if to_dt is not None and timezone.localtime(to_dt).date() < today:
        ttl = 120
    else:
        ttl = 20

    try:
        _django_cache.set(cache_key, payload, timeout=ttl)
    except Exception:
        pass

    return payload


_WHALE_BUCKET_WINDOWS = {
    '1h': 60,
    '4h': 240,
    '1D': 1440,
    '1W': 10080,
}


def _whale_bucket_key(dt_value, window):
    if window == '1h':
        return dt_value.replace(minute=0, second=0, microsecond=0)
    if window == '4h':
        return dt_value.replace(hour=(dt_value.hour // 4) * 4, minute=0, second=0, microsecond=0)
    if window == '1W':
        # Monday 00:00 of the ISO week
        monday = dt_value.date() - timedelta(days=dt_value.weekday())
        return datetime.combine(monday, time.min, tzinfo=dt_value.tzinfo)
    # 1D
    return datetime.combine(dt_value.date(), time.min, tzinfo=dt_value.tzinfo)


def build_whale_buckets(symbol, window, from_dt=None, to_dt=None, min_value=_WHALE_DEFAULT_MIN_VALUE):
    """Aggregate per-tick WhaleAlertCanonical into buckets for 4h/1D/1W.

    Returns list of dicts: {bucket_ts (ISO +07:00), ts (unix), price, net_value, dominance, size_class, count}.
    Bucket rong duoc fill tu DailyPrice (count=0, dominance='neutral') de truc lien tuc.
    Luu y: window=4h/1W chi tao 1 bucket moc/ngay (00:00 / Monday); widget team can fill
    cac bucket 4h trung gian tu truc candle (xem handoff R-03).
    """
    from signal_intelligence.models import WhaleAlertCanonical
    from market_data.models import DailyPrice

    symbol = symbol.upper()
    if window not in _WHALE_BUCKET_WINDOWS:
        return []

    # Default ranges when missing both bounds.
    _default_days = {'4h': 30, '1D': 90, '1W': 365}.get(window, 30)
    if from_dt is None and to_dt is None:
        to_dt = timezone.now()
        from_dt = to_dt - timedelta(days=_default_days)

    # Clamp max 365d.
    if from_dt is not None and to_dt is not None:
        if (to_dt - from_dt) > timedelta(days=365):
            from_dt = to_dt - timedelta(days=365)

    # Cache key + fail-open read.
    rev_key = f'core:whale_rev:{symbol}'
    try:
        rev = _django_cache.get(rev_key)
        if rev is None:
            rev = 0
            _django_cache.set(rev_key, 0, timeout=30)
    except Exception:
        rev = 0
    d_from = from_dt.date() if from_dt is not None else (timezone.localdate() - timedelta(days=365))
    d_to = to_dt.date() if to_dt is not None else timezone.localdate()
    from_key = from_dt.isoformat() if from_dt is not None else str(d_from)
    to_key = to_dt.isoformat() if to_dt is not None else str(d_to)
    cache_key = f'core:whale_buckets:v1:{symbol}:{window}:{from_key}:{to_key}:{min_value}:{rev}'
    try:
        cached = _django_cache.get(cache_key)
        if cached is not None:
            return cached
    except Exception:
        pass

    qs = WhaleAlertCanonical.objects.filter(
        symbol=symbol,
        alert__source_ref__startswith=_WHALE_TICK_SOURCE_PREFIX,
        matched_value__gte=min_value,
    )
    if from_dt is not None:
        qs = qs.filter(executed_at__gte=from_dt)
        qs = qs.filter(session_date__gte=timezone.localtime(from_dt).date())
    if to_dt is not None:
        qs = qs.filter(executed_at__lte=to_dt)
        qs = qs.filter(session_date__lte=timezone.localtime(to_dt).date())
    if from_dt is not None and to_dt is not None:
        qs = qs.filter(session_date__range=(d_from, d_to))

    # Query-level cap, newest-first, then reverse into chronological order for bucketing.
    capped = list(qs.order_by('-executed_at', '-pk').values(
        'side', 'matched_value', 'executed_at', 'price',
    )[:_WHALE_TICK_QUERY_CAP + 1])
    truncated = len(capped) > _WHALE_TICK_QUERY_CAP
    if truncated:
        capped = capped[:_WHALE_TICK_QUERY_CAP]
    rows = list(reversed(capped))
    buckets = {}  # key datetime -> {buy, sell, count, max_date}
    for row in rows:
        executed_at = row.get('executed_at')
        if executed_at is None:
            continue
        if executed_at.tzinfo is None:
            executed_at = timezone.make_aware(executed_at, timezone=timezone.get_current_timezone())
        executed_at = timezone.localtime(executed_at)
        key = _whale_bucket_key(executed_at, window)
        bucket = buckets.get(key)
        if bucket is None:
            bucket = {'buy': 0, 'sell': 0, 'count': 0, 'date': executed_at.date()}
            buckets[key] = bucket
        value = int(row.get('matched_value') or 0)
        side = str(row.get('side') or '').strip().lower()
        if side == 'buy':
            bucket['buy'] += value
        elif side == 'sell':
            bucket['sell'] += value
        bucket['count'] += 1
        if executed_at.date() > bucket['date']:
            bucket['date'] = executed_at.date()

    # R-03: fill empty buckets tu lich candle (DailyPrice) de truc lien tuc, khong gap.
    # DailyPrice co `date`, KHONG co `executed_at` — chi query `date__range`.
    d_from = from_dt.date() if from_dt is not None else (timezone.localdate() - timedelta(days=365))
    d_to = to_dt.date() if to_dt is not None else timezone.localdate()
    try:
        candle_dates = list(
            DailyPrice.objects.filter(symbol=symbol, date__range=(d_from, d_to))
            .values_list('date', flat=True)
        )
    except DatabaseError:
        candle_dates = []
    for cd in candle_dates:
        key_dt = datetime.combine(cd, time.min)
        key_dt = timezone.make_aware(key_dt, timezone.get_current_timezone()) if timezone.is_naive(key_dt) else key_dt
        key = _whale_bucket_key(key_dt, window)
        if key not in buckets:
            buckets[key] = {'buy': 0, 'sell': 0, 'count': 0, 'date': cd}

    # price = close cua ngay (DailyPrice) cho bucket — 1 query bulk, khong N+1.
    price_map = {}
    bucket_dates = {b['date'] for b in buckets.values()}
    try:
        for dp in DailyPrice.objects.filter(symbol=symbol, date__in=bucket_dates):
            eff = effective_close(dp)
            if eff is not None:
                price_map[dp.date] = float(eff)
    except DatabaseError:
        pass

    # BE-S3: live session fallback khi DailyPrice ngay hien tai chua EOD.
    missing_dates = bucket_dates - set(price_map.keys())
    if missing_dates:
        try:
            from market_data.models import IntradayTick
            t_min = timezone.make_aware(datetime.combine(min(missing_dates), time.min))
            t_max = timezone.make_aware(datetime.combine(max(missing_dates) + timedelta(days=1), time.min))
            for tick in IntradayTick.objects.filter(
                symbol=symbol, timestamp__gte=t_min, timestamp__lt=t_max,
            ).values('timestamp', 'price').order_by('timestamp', 'pk'):
                t_day = timezone.localtime(tick['timestamp']).date()
                if t_day in missing_dates and tick.get('price'):
                    price_map[t_day] = float(tick['price'])
        except Exception:
            pass
        for row in rows:
            ex = row.get('executed_at')
            if ex is not None and row.get('price'):
                ex_dt = timezone.make_aware(ex) if timezone.is_naive(ex) else ex
                ex_day = timezone.localtime(ex_dt).date()
                if ex_day in missing_dates and ex_day not in price_map:
                    price_map[ex_day] = float(row['price'])
        for d in sorted(bucket_dates - set(price_map.keys())):
            try:
                prev_dp = DailyPrice.objects.filter(symbol=symbol, date__lte=d).order_by('-date').first()
                if prev_dp is not None:
                    eff = effective_close(prev_dp)
                    if eff is not None:
                        price_map[d] = float(eff)
            except Exception:
                break

    ordered = sorted(buckets.items(), key=lambda kv: kv[0])
    result = []
    for key_dt, bucket in ordered:
        net = bucket['buy'] - bucket['sell']
        # F-09: net = 0 (ke ca bucket rong count=0) phai la neutral, khong phai 'mua'.
        dominance = 'neutral' if net == 0 else ('buy' if net > 0 else 'sell')
        size_class = _whale_size_class(abs(net)) if abs(net) >= _WHALE_MIN_VALUE_FLOOR else 'small'
        price = price_map.get(bucket['date'])
        if price is None:
            price = 0.0
        result.append({
            'bucket_ts': key_dt.isoformat(),
            'ts': int(key_dt.timestamp()),
            'price': price,
            'buy_value': bucket['buy'],
            'sell_value': bucket['sell'],
            'net_value': net,
            'dominance': dominance,
            'size_class': size_class,
            'count': bucket['count'],
            'data_quality': 'truncated' if truncated else 'provider_side_from_tick',
        })
    # Cache store (fail-open).
    try:
        ttl = 30 if d_to >= timezone.localdate() else 300
        _django_cache.set(cache_key, result, timeout=ttl)
    except Exception:
        pass
    return result


@extend_schema(
    summary='RealtimeWhaleFeedView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    responses={
        200: OpenApiTypes.OBJECT,
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class RealtimeWhaleFeedView(APIView):
    """GET /core/v1/realtime/whale-feed/<symbol>/ — per-tick whale feed."""
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [MarketDataThrottle]

    def get(self, request, symbol):
        from identity_access.permissions import require_pat_scopes_or_human_session
        require_pat_scopes_or_human_session(request, 'market:read')

        raw_min = request.query_params.get('min_value')
        if raw_min is not None:
            try:
                min_value = int(raw_min)
            except (TypeError, ValueError):
                return Response({'code': 'INVALID_MIN_VALUE', 'detail': 'min_value phải là số.'},
                                status=status.HTTP_400_BAD_REQUEST)
            if min_value < _WHALE_MIN_VALUE_FLOOR:
                return Response({'code': 'MIN_VALUE_BELOW_FLOOR',
                                 'detail': f'min_value phải >= {_WHALE_MIN_VALUE_FLOOR} VND.'},
                                status=status.HTTP_400_BAD_REQUEST)
            if min_value > _WHALE_MAX_MIN_VALUE:
                return Response({'code': 'MIN_VALUE_ABOVE_CEILING',
                                 'detail': f'min_value phải <= {_WHALE_MAX_MIN_VALUE} VND.'},
                                status=status.HTTP_400_BAD_REQUEST)
        else:
            min_value = _WHALE_DEFAULT_MIN_VALUE

        raw_limit = request.query_params.get('limit', 50)
        try:
            limit = int(raw_limit)
        except (TypeError, ValueError):
            return Response({'code': 'INVALID_LIMIT', 'detail': 'limit phải là số nguyên.'},
                            status=status.HTTP_400_BAD_REQUEST)
        if limit <= 0:
            return Response({'code': 'INVALID_LIMIT', 'detail': 'limit phải là số nguyên dương.'},
                            status=status.HTTP_400_BAD_REQUEST)
        if limit > 1000:
            return Response({'code': 'LIMIT_EXCEEDED', 'detail': 'limit phải <= 1000.'},
                            status=status.HTTP_400_BAD_REQUEST)

        raw_window = str(request.query_params.get('window') or '').strip()
        if raw_window:
            # F-02: canonical hoa window (lower-case + alias 1d/1w), dong nhat voi
            # CVD endpoint; window khong hop le tra 400 thay vi fallback am thay shape.
            _WHALE_WINDOW_CANONICAL = {'1h': '1h', '4h': '4h', '1d': '1D', '1w': '1W'}
            canonical = _WHALE_WINDOW_CANONICAL.get(raw_window.lower())
            if canonical is None or canonical not in _WHALE_BUCKET_WINDOWS:
                return Response({
                    'code': 'UNSUPPORTED_WINDOW',
                    'detail': 'window chi nhan 1h | 4h | 1D | 1W.',
                }, status=status.HTTP_400_BAD_REQUEST)
            buckets = build_whale_buckets(
                symbol,
                canonical,
                from_dt=_parse_iso_param(request.query_params.get('from')),
                to_dt=_parse_iso_param(request.query_params.get('to')),
                min_value=min_value,
            )
            return Response({
                'symbol': symbol.upper(),
                'window': canonical,
                'whale_buckets': buckets,
                'source': 'whale_alert_canonical',
                'data_quality': 'truncated' if any(
                    b.get('data_quality') == 'truncated' for b in buckets
                ) else 'provider_side_from_tick',
            })

        payload = build_whale_feed_payload(
            symbol,
            from_dt=_parse_iso_param(request.query_params.get('from')),
            to_dt=_parse_iso_param(request.query_params.get('to')),
            min_value=min_value,
            limit=limit,
            cursor=request.query_params.get('cursor'),
        )
        return Response(payload)


class NotProvisionedView(APIView):
    """Live-aggressor endpoints are intentionally unprovisioned (Rule 15)."""
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = []

    @extend_schema(responses={status.HTTP_501_NOT_IMPLEMENTED: OpenApiTypes.OBJECT})
    def get(self, request, symbol):
        return Response({'reason': 'not_provisioned', 'source': 'live_aggressor'},
                        status=status.HTTP_501_NOT_IMPLEMENTED)


@extend_schema(
    summary='RealtimeSymbolInvestigationView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    responses={
        200: OpenApiTypes.OBJECT,
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class RealtimeSymbolInvestigationView(APIView):
    """GET /api/realtime/symbol-investigation/<symbol>/ — combined profile + snapshot."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, symbol):
        from identity_access.permissions import require_pat_scopes_or_human_session
        require_pat_scopes_or_human_session(request, 'market:read')
        from market_data.models import StockProfile
        symbol = symbol.upper()
        try:
            profile = StockProfile.objects.get(symbol=symbol)
        except StockProfile.DoesNotExist:
            return Response({'symbol': symbol, 'found': False})
        snap = SymbolSnapshot.objects.filter(symbol=symbol).order_by('-fetched_at').first()
        return Response({
            'symbol': symbol,
            'found': True,
            'company_name': profile.company_name,
            'exchange': profile.exchange,
            'industry': profile.industry,
            'outstanding_shares': profile.outstanding_shares,
            'price': _num(snap.price) if snap else None,
            'volume': snap.volume if snap else None,
            'stale': snap.stale if snap else True,
        })


@extend_schema(
    summary='RealtimeRvolView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    responses={
        200: OpenApiTypes.OBJECT,
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class RealtimeRvolView(APIView):
    """GET /api/realtime/rvol/<symbol>/ — relative volume vs 20-day average."""
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, symbol):
        from identity_access.permissions import require_pat_scopes_or_human_session
        require_pat_scopes_or_human_session(request, 'market:read')
        from market_data.models import DailyPrice
        symbol = symbol.upper()
        today = date.today()
        snap = SymbolSnapshot.objects.filter(symbol=symbol, session_date=today).first()
        today_vol = snap.volume if snap else 0
        avg_result = (
            DailyPrice.objects.filter(symbol=symbol)
            .order_by('-date')[:20]
            .aggregate(avg=Avg('volume'))
        )
        avg_vol = avg_result['avg'] or 1
        rvol = round(today_vol / avg_vol, 2) if avg_vol else 0
        return Response({
            'symbol': symbol,
            'rvol': rvol,
            'today_volume': today_vol,
            'avg_volume_20d': round(avg_vol, 0),
        })


@extend_schema(
    summary='RealtimeDepthChartView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    responses={
        200: OpenApiTypes.OBJECT,
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class RealtimeDepthChartView(APIView):
    """GET /api/realtime/depth-chart/<symbol>/ — order book depth.

    D1(b) + S2.1 (2026-11-13): backend KHONG co nguon so lenh that (vnbroker
    khong cung cap order book) => tra rong TRUNG THUC, khong sinh so gia.
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, symbol):
        from identity_access.permissions import require_pat_scopes_or_human_session
        require_pat_scopes_or_human_session(request, 'market:read')
        symbol = symbol.upper()
        from django.conf import settings as django_settings
        if getattr(django_settings, 'DEPTH_CHART_WS_ENABLED', False):
            # S7 DEPTH-CHART-0122: doc hash depth S3; fail-closed trong depth_source.
            from market_serving.depth_source import get_depth_snapshot
            return Response({'symbol': symbol, **get_depth_snapshot(symbol)})
        return Response({
            'symbol': symbol,
            'bids': [],
            'asks': [],
            'spread': None,
            'timestamp': timezone.now().isoformat(),
            'data_quality': 'unavailable',
            'note': 'orderbook_not_available',
        })
class RealtimeUnifiedAlertsView(APIView):
    """Serve legacy unified-alerts contract from native core signal tables."""

    permission_classes = [permissions.IsAuthenticated]

    _WINDOW_DELTAS = {
        '5m': timedelta(minutes=5),
        '15m': timedelta(minutes=15),
        '1h': timedelta(hours=1),
        '5d': timedelta(days=5),
    }
    _SEVERITY_RANK = {
        'low': 1,
        'medium': 2,
        'high': 3,
        'critical': 4,
    }

    def get(self, request, **kwargs):
        from identity_access.permissions import require_pat_scopes_or_human_session
        require_pat_scopes_or_human_session(request, 'market:read')
        from signal_intelligence.models import UnifiedAlert

        try:
            limit = self._parse_limit(request.query_params.get('limit', 20))
            window = self._parse_window(request.query_params.get('window', 'session'))
            severity_min = self._parse_severity_min(request.query_params.get('severity_min', 'low'))
            include_market_top_tier = self._parse_boolean_flag(
                request.query_params.get('include_market_top_tier'),
                default=True,
            )
            cursor_payload = self._decode_cursor(request.query_params.get('cursor'))
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        if request.query_params.get('cursor') and cursor_payload is None:
            return Response({'detail': 'cursor không hợp lệ cho unified alerts.'}, status=status.HTTP_400_BAD_REQUEST)
        if cursor_payload is not None and str(cursor_payload.get('window') or '') != window:
            return Response({'detail': 'cursor không hợp lệ cho window hiện tại.'}, status=status.HTTP_400_BAD_REQUEST)
        if cursor_payload is not None and str(cursor_payload.get('severity_min') or '') != severity_min:
            return Response({'detail': 'cursor không hợp lệ cho severity_min hiện tại.'}, status=status.HTTP_400_BAD_REQUEST)

        now = timezone.now()
        symbols, scope, watchlist_group_ids, scope_source = self._resolve_scope(request)

        severity_values = [
            value for value, rank in self._SEVERITY_RANK.items()
            if rank >= self._SEVERITY_RANK[severity_min]
        ]

        base_queryset = UnifiedAlert.objects.filter(
            alert_type__in=[
                UnifiedAlert.AlertTypeChoices.WHALE,
                UnifiedAlert.AlertTypeChoices.DARK_FLOW,
            ],
            severity__in=severity_values,
        ).select_related('whale_detail').prefetch_related(
            Prefetch('order_flow_events')
        )

        scoped_items = self._serialize_alerts(
            queryset=self._apply_window_filter(base_queryset, window, now).filter(symbol__in=symbols) if symbols else base_queryset.none(),
            watchlist_symbol=True,
            market_wide=False,
        )

        market_top_tier_items = []
        if include_market_top_tier:
            market_top_tier_items = self._serialize_alerts(
                queryset=self._apply_window_filter(base_queryset, window, now)
                .filter(alert_type=UnifiedAlert.AlertTypeChoices.WHALE)
                .exclude(symbol__in=symbols)
                .order_by('-triggered_at', '-pk')[: max(limit * 2, 10)],
                watchlist_symbol=False,
                market_wide=True,
            )

        combined = scoped_items + market_top_tier_items
        combined.sort(
            key=lambda item: (
                int(item.get('_priority_rank') or 1),
                self._safe_parse_ts(item.get('ts')),
                str(item.get('event_id') or ''),
            ),
            reverse=True,
        )

        seen = set()
        deduped = []
        for item in combined:
            event_id = str(item.get('event_id') or '')
            if event_id in seen:
                continue
            seen.add(event_id)
            deduped.append(item)

        if cursor_payload is not None:
            deduped = self._apply_cursor(deduped, cursor_payload)

        has_more = len(deduped) > limit
        page_items = deduped[:limit]
        next_cursor = self._build_next_cursor(page_items[-1], window=window, severity_min=severity_min) if has_more and page_items else None
        results = [self._sanitize_item(item) for item in page_items]

        return Response({
            'results': results,
            'server_time': now.isoformat(),
            'filters': {
                'scope': scope,
                'scope_source': scope_source,
                'symbols': symbols,
                'watchlist_group_ids': watchlist_group_ids,
                'window': window,
                'limit': limit,
                'severity_min': severity_min,
            },
            'next_cursor': next_cursor,
            'has_more': has_more,
            'meta': {
                'contract_version': '2.0',
                'source_mix': {
                    'whale': len([item for item in results if item.get('source') == 'whale']),
                    'dark_flow': len([item for item in results if item.get('source') == 'dark_flow']),
                },
                'market_top_tier': {
                    'enabled': include_market_top_tier,
                    'count': len([item for item in results if item.get('market_wide') is True]),
                },
                'pagination': {
                    'limit': limit,
                    'has_more': has_more,
                    'next_cursor': next_cursor,
                },
            },
        })

    def _resolve_scope(self, request):
        from user_workspace.models import WatchlistItem

        scope_raw = str(request.query_params.get('scope', '') or '').strip().lower()
        explicit_symbols = str(request.query_params.get('symbols', '') or '')
        watchlist_group_ids_raw = str(request.query_params.get('watchlist_group_ids', '') or '')

        if scope_raw in {'custom', 'symbols'} or explicit_symbols:
            symbols = self._normalize_symbols(explicit_symbols.split(','))
            return symbols, 'custom', [], 'symbols_param' if explicit_symbols else 'query_scope'

        group_ids = self._parse_watchlist_group_ids(watchlist_group_ids_raw)
        if scope_raw == 'watchlist' or group_ids:
            qs = WatchlistItem.objects.filter(watchlist__user=request.user)
            if group_ids:
                qs = qs.filter(
                    Q(watchlist_id__in=group_ids) |
                    Q(watchlist__legacy_group_id__in=group_ids)
                )
            symbols = self._normalize_symbols(qs.values_list('symbol', flat=True))
            return symbols, 'watchlist', group_ids, 'watchlist_param' if group_ids else 'query_scope'

        symbols = self._normalize_symbols(
            WatchlistItem.objects.filter(watchlist__user=request.user).values_list('symbol', flat=True)
        )
        return symbols, 'watchlist', [], 'default_watchlists'

    def _serialize_alerts(self, queryset, *, watchlist_symbol, market_wide):
        items = []
        for alert in queryset:
            source = 'whale' if alert.alert_type == 'whale' else 'dark_flow'
            direction = str(alert.direction or '').lower()
            if source == 'whale':
                alert_type = 'buy' if direction == 'buy' else 'sell' if direction == 'sell' else 'neutral'
                whale_detail = getattr(alert, 'whale_detail', None)
                matched_value = float(
                    getattr(whale_detail, 'matched_value', None)
                    or alert.value
                    or 0
                )
                confidence = None
                if isinstance(alert.metadata, dict):
                    confidence = alert.metadata.get('display_score') or alert.metadata.get('event_score')
                headline = alert.title or (
                    'Large buy flow detected' if alert_type == 'buy' else 'Large sell flow detected'
                )
                detail = alert.body or f'Matched value: {round(matched_value, 2)}'
            else:
                alert_type = 'flow'
                order_flow_events = list(alert.order_flow_events.all())
                latest_event = order_flow_events[0] if order_flow_events else None
                confidence = float(getattr(latest_event, 'strength', 0.0) or 0.0) if latest_event is not None else None
                headline = alert.title or 'Dark money signal detected'
                detail = alert.body or (
                    f"Signal {latest_event.signal_type} | strength={round(float(latest_event.strength or 0.0), 1)}"
                    if latest_event is not None else 'Dark money signal detected'
                )

            items.append({
                'event_id': str(alert.alert_id),
                'symbol': str(alert.symbol or '').upper(),
                'source': source,
                'severity': self._normalize_severity(alert.severity),
                'type': alert_type,
                'confidence': confidence,
                'headline': headline,
                'detail': detail,
                'ts': alert.triggered_at.isoformat(),
                'to': f"/whale-alerts/{alert.symbol}" if source == 'whale' else f"/stocks/{alert.symbol}",
                'market_wide': market_wide,
                'watchlist_symbol': watchlist_symbol,
                '_priority_rank': self._compute_priority_rank(
                    severity=str(alert.severity or ''),
                    watchlist_symbol=watchlist_symbol,
                    market_wide=market_wide,
                ),
            })
        return items

    def _apply_window_filter(self, queryset, window, now):
        if window == 'session':
            latest_session = queryset.aggregate(latest_session=Max('session_date')).get('latest_session')
            return queryset.filter(session_date=latest_session) if latest_session is not None else queryset.none()
        delta = self._WINDOW_DELTAS.get(window)
        if delta is None:
            return queryset
        return queryset.filter(triggered_at__gte=now - delta)

    def _apply_cursor(self, items, cursor_payload):
        cursor_rank = int(cursor_payload.get('priority_rank'))
        cursor_ts = self._safe_parse_ts(cursor_payload.get('ts'))
        cursor_event_id = str(cursor_payload.get('event_id') or '')
        filtered = []
        for item in items:
            item_rank = int(item.get('_priority_rank') or 1)
            item_ts = self._safe_parse_ts(item.get('ts'))
            item_event_id = str(item.get('event_id') or '')
            if item_rank < cursor_rank:
                filtered.append(item)
                continue
            if item_rank == cursor_rank and item_ts < cursor_ts:
                filtered.append(item)
                continue
            if item_rank == cursor_rank and item_ts == cursor_ts and item_event_id < cursor_event_id:
                filtered.append(item)
        return filtered

    def _build_next_cursor(self, item, *, window, severity_min):
        payload = {
            'priority_rank': int(item.get('_priority_rank') or 1),
            'event_id': str(item.get('event_id') or ''),
            'ts': str(item.get('ts') or ''),
            'window': str(window),
            'severity_min': str(severity_min),
        }
        encoded = base64.urlsafe_b64encode(json.dumps(payload).encode('utf-8')).decode('ascii')
        return encoded.rstrip('=')

    def _decode_cursor(self, raw_cursor):
        if not raw_cursor:
            return None
        try:
            padded = str(raw_cursor) + '=' * (-len(str(raw_cursor)) % 4)
            payload = json.loads(base64.urlsafe_b64decode(padded.encode('ascii')).decode('utf-8'))
            priority_rank = int(payload.get('priority_rank') or payload.get('severity_rank'))
            event_id = str(payload.get('event_id') or '')
            ts = str(payload.get('ts') or '')
            window = str(payload.get('window') or '')
            severity_min = str(payload.get('severity_min') or '')
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
            logger.debug('_decode_cursor (alerts) failed to parse cursor: %s', e)
            return None
            return None
        if not event_id or not ts or not window or not severity_min:
            return None
        return {
            'priority_rank': priority_rank,
            'event_id': event_id,
            'ts': ts,
            'window': window,
            'severity_min': severity_min,
        }

    def _sanitize_item(self, item):
        sanitized = dict(item)
        sanitized.pop('_priority_rank', None)
        return sanitized

    def _normalize_symbols(self, raw_symbols):
        return sorted({
            str(symbol).strip().upper()
            for symbol in raw_symbols
            if str(symbol).strip()
        })

    def _parse_watchlist_group_ids(self, raw_value):
        parsed_ids = []
        for chunk in str(raw_value or '').split(','):
            chunk = str(chunk).strip()
            if not chunk:
                continue
            try:
                parsed_ids.append(int(chunk))
            except (TypeError, ValueError):
                continue
        return sorted(set(parsed_ids))

    def _parse_limit(self, limit_raw):
        try:
            limit = int(limit_raw)
        except (TypeError, ValueError):
            raise ValueError('limit phải là số nguyên trong khoảng [1, 50].')
        if limit < 1 or limit > 50:
            raise ValueError('limit phải là số nguyên trong khoảng [1, 50].')
        return limit

    def _parse_window(self, window_raw):
        window = str(window_raw or 'session').strip().lower() or 'session'
        if window not in {'5m', '15m', '1h', 'session', '5d'}:
            raise ValueError("window không hợp lệ. Chỉ hỗ trợ: '5m', '15m', '1h', 'session', '5d'.")
        return window

    def _parse_severity_min(self, severity_raw):
        severity = str(severity_raw or 'low').strip().lower()
        if severity not in self._SEVERITY_RANK:
            raise ValueError("severity_min không hợp lệ. Chỉ hỗ trợ: 'low', 'medium', 'high', 'critical'.")
        return severity

    def _parse_boolean_flag(self, raw_value, *, default=False):
        if raw_value is None:
            return default
        normalized = str(raw_value).strip().lower()
        if normalized in {'1', 'true', 'yes', 'on'}:
            return True
        if normalized in {'0', 'false', 'no', 'off'}:
            return False
        return default

    def _normalize_severity(self, raw_severity):
        normalized = str(raw_severity or '').strip().lower()
        return normalized if normalized in self._SEVERITY_RANK else 'medium'

    def _compute_priority_rank(self, *, severity, watchlist_symbol, market_wide):
        rank = self._SEVERITY_RANK.get(self._normalize_severity(severity), 1)
        if watchlist_symbol:
            rank += 2
        if market_wide:
            rank = max(rank - 1, 1)
        return min(rank, 8)

    def _safe_parse_ts(self, ts_raw):
        if not ts_raw:
            return timezone.datetime.min.replace(tzinfo=timezone.UTC)
        try:
            parsed = timezone.datetime.fromisoformat(str(ts_raw).replace('Z', '+00:00'))
            if timezone.is_naive(parsed):
                return timezone.make_aware(parsed, timezone.get_current_timezone())
            return parsed
        except (ValueError, TypeError) as e:
            logger.debug('_safe_parse_ts failed to parse %r: %s', ts_raw, e)
            return timezone.datetime.min.replace(tzinfo=timezone.UTC)




@extend_schema(
    summary='RealtimeWhaleFeedAggregateView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    responses={
        200: OpenApiTypes.OBJECT,
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class RealtimeWhaleFeedAggregateView(RealtimeUnifiedAlertsView):
    """Serve legacy whale-feed aggregate contract from core signal tables."""
    throttle_classes = [MarketDataThrottle]

    def get(self, request, **kwargs):
        from identity_access.permissions import require_pat_scopes_or_human_session
        require_pat_scopes_or_human_session(request, 'market:read')
        from signal_intelligence.models import WhaleAlertCanonical

        try:
            limit = self._parse_limit(request.query_params.get('limit', 20))
            sort = self._parse_sort(request.query_params.get('sort', 'ts'))
            window = self._parse_window(request.query_params.get('window', 'session'))
            cursor_payload = self._decode_cursor(request.query_params.get('cursor'), sort=sort)
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        if request.query_params.get('cursor') and cursor_payload is None:
            return Response({'detail': 'cursor không hợp lệ.'}, status=status.HTTP_400_BAD_REQUEST)
        if cursor_payload is not None and str(cursor_payload.get('sort') or '') != sort:
            return Response({'detail': 'cursor không hợp lệ cho sort hiện tại.'}, status=status.HTTP_400_BAD_REQUEST)
        if cursor_payload is not None and str(cursor_payload.get('window') or '') != window:
            return Response({'detail': 'cursor không hợp lệ cho window hiện tại.'}, status=status.HTTP_400_BAD_REQUEST)

        # T1.2: session_date filter — validate YYYY-MM-DD, 400 nếu invalid
        session_date_raw = request.query_params.get('session_date')
        session_date = None
        if session_date_raw is not None:
            raw = str(session_date_raw).strip()
            if raw:
                try:
                    session_date = datetime.strptime(raw, "%Y-%m-%d").date()
                except ValueError:
                    return Response({'detail': 'session_date không hợp lệ. Định dạng YYYY-MM-DD.'}, status=status.HTTP_400_BAD_REQUEST)

        now = timezone.now()
        
        # Support symbol from URL path (kwargs) for direct symbol access
        symbol_kwarg = kwargs.get('symbol')
        if symbol_kwarg:
            symbols = [symbol_kwarg.upper()]
            scope = 'custom'
            watchlist_group_ids = []
            scope_source = 'kwarg'
        else:
            symbols, scope, watchlist_group_ids, scope_source = self._resolve_scope(request)
        explicit_scope = self._has_explicit_scope(request)
        entitlements = self._build_entitlements(request)

        cacheable = scope == 'custom'
        cache_key = None
        if cacheable:
            cache_key = 'core:whale_feed_agg:v1:' + hashlib.md5(json.dumps({
                'symbols': symbols,
                'session_date': session_date.isoformat() if session_date else None,
                'window': window,
                'sort': sort,
                'limit': limit,
                'cursor': request.query_params.get('cursor'),
            }, sort_keys=True).encode('utf-8')).hexdigest()

        if cacheable and cache_key:
            try:
                cached = _django_cache.get(cache_key)
            except Exception:
                cached = None
            if cached is not None:
                return Response(
                    self._build_response(
                        results=cached['results'],
                        next_cursor=cached['next_cursor'],
                        has_more=cached['has_more'],
                        source='canonical_event_store',
                        weights_version=cached.get('weights_version', 'core-materialized'),
                        entitlements=entitlements,
                        scope=scope,
                        scope_source=scope_source,
                        symbols=symbols,
                        watchlist_group_ids=watchlist_group_ids,
                        sort=sort,
                        window=window,
                        limit=limit,
                        session_date=session_date.isoformat() if session_date else None,
                    )
                )

        if not symbols:
            if explicit_scope or scope == 'tracked':
                return Response(
                    self._build_response(
                        results=[],
                        next_cursor=None,
                        has_more=False,
                        source='canonical_event_store',
                        weights_version='core-materialized',
                        entitlements=entitlements,
                        scope=scope,
                        scope_source=scope_source,
                        symbols=symbols,
                        watchlist_group_ids=watchlist_group_ids,
                        sort=sort,
                        window=window,
                        limit=limit,
                        session_date=session_date.isoformat() if session_date else None,
                    )
                )

            return Response(
                self._build_response(
                    results=[],
                    next_cursor=None,
                    has_more=False,
                    source='canonical_event_store',
                    weights_version='core-materialized',
                    entitlements=entitlements,
                    scope=scope,
                    scope_source=scope_source,
                    symbols=symbols,
                    watchlist_group_ids=watchlist_group_ids,
                    sort=sort,
                    window=window,
                    limit=limit,
                    session_date=session_date.isoformat() if session_date else None,
                )
            )

        queryset = WhaleAlertCanonical.objects.select_related('alert').filter(symbol__in=symbols)
        # T1.2: session_date là filter mạnh hơn window — khi có session_date thì bỏ qua window filter
        if session_date is not None:
            queryset = queryset.filter(session_date=session_date)
        else:
            queryset = self._apply_whale_window_filter(queryset, window, now)

        if sort == 'matched_value':
            if cursor_payload is not None:
                cursor_value = float(cursor_payload['matched_value'])
                cursor_id = int(cursor_payload['id'])
                queryset = queryset.filter(
                    Q(matched_value__lt=cursor_value)
                    | Q(matched_value=cursor_value, alert_id__lt=cursor_id)
                )
            queryset = queryset.order_by('-matched_value', '-alert_id')
        else:
            if cursor_payload is not None:
                cursor_dt = self._cursor_datetime(cursor_payload)
                cursor_id = int(cursor_payload['id'])
                queryset = queryset.filter(
                    Q(executed_at__lt=cursor_dt)
                    | Q(executed_at=cursor_dt, alert_id__lt=cursor_id)
                )
            queryset = queryset.order_by('-executed_at', '-alert_id')

        page_rows_with_probe = list(queryset[:limit + 1])
        has_more = len(page_rows_with_probe) > limit
        page_rows = page_rows_with_probe[:limit]

        results = [self._serialize_whale_record(row, now=now) for row in page_rows]
        next_cursor = None
        if has_more and page_rows:
            next_cursor = self._build_next_cursor(page_rows[-1], sort=sort, window=window)

        weights_version = 'core-materialized'
        if results:
            weights_version = str(results[0].get('weights_version') or weights_version)

        if cacheable and cache_key:
            try:
                _django_cache.set(cache_key, {
                    'results': results,
                    'next_cursor': next_cursor,
                    'has_more': has_more,
                    'weights_version': weights_version,
                }, timeout=15)
            except Exception:
                pass

        return Response(
            self._build_response(
                results=results,
                next_cursor=next_cursor,
                has_more=has_more,
                source='canonical_event_store',
                weights_version=weights_version,
                entitlements=entitlements,
                scope=scope,
                scope_source=scope_source,
                symbols=symbols,
                watchlist_group_ids=watchlist_group_ids,
                sort=sort,
                window=window,
                limit=limit,
                session_date=session_date.isoformat() if session_date else None,
            )
        )

    def _resolve_scope(self, request):
        scope_raw = str(request.query_params.get('scope', '') or '').strip().lower()
        explicit_symbols = str(request.query_params.get('symbols', '') or '')
        watchlist_group_ids_raw = str(request.query_params.get('watchlist_group_ids', '') or '')

        if scope_raw in {'custom', 'symbols'}:
            symbols = self._normalize_symbols(explicit_symbols.split(','))
            return symbols, 'custom', [], 'query_scope'

        if scope_raw == 'watchlist':
            group_ids = self._parse_watchlist_group_ids(watchlist_group_ids_raw)
            symbols = self._resolve_watchlist_symbols(request.user, group_ids)
            return symbols, 'watchlist', group_ids, 'query_scope'

        if scope_raw == 'tracked':
            symbols = self._resolve_tracked_symbols(request)
            return symbols, 'tracked', [], 'query_scope'

        if explicit_symbols:
            symbols = self._normalize_symbols(explicit_symbols.split(','))
            return symbols, 'custom', [], 'symbols_param'

        if watchlist_group_ids_raw:
            group_ids = self._parse_watchlist_group_ids(watchlist_group_ids_raw)
            symbols = self._resolve_watchlist_symbols(request.user, group_ids)
            return symbols, 'watchlist', group_ids, 'watchlist_param'

        symbols = self._resolve_tracked_symbols(request)
        return symbols, 'tracked', [], 'default_tracked'

    def _resolve_watchlist_symbols(self, user, group_ids):
        from user_workspace.models import WatchlistItem

        if not group_ids:
            return []

        queryset = WatchlistItem.objects.filter(watchlist__user=user).filter(
            Q(watchlist_id__in=group_ids) |
            Q(watchlist__legacy_group_id__in=group_ids)
        )
        return self._normalize_symbols(queryset.values_list('symbol', flat=True))

    def _resolve_tracked_symbols(self, request):
        from user_workspace.models import WatchlistItem
        user = request.user
        if not user or not user.is_authenticated:
            return []
        symbols = (
            WatchlistItem.objects
            .filter(watchlist__user=user)
            .values_list('symbol', flat=True)
        )
        return self._normalize_symbols(symbols)

    def _extract_tracked_symbols(self, payload):
        if isinstance(payload, list):
            items = payload
        elif isinstance(payload, dict):
            if isinstance(payload.get('results'), list):
                items = payload.get('results') or []
            elif isinstance(payload.get('items'), list):
                items = payload.get('items') or []
            elif isinstance(payload.get('data'), list):
                items = payload.get('data') or []
            else:
                items = [payload]
        else:
            items = []

        symbols = []
        for item in items:
            if isinstance(item, dict):
                symbol = item.get('symbol') or item.get('ticker') or item.get('code')
            else:
                symbol = item
            if symbol:
                symbols.append(symbol)
        return self._normalize_symbols(symbols)

    def _has_explicit_scope(self, request):
        return any(
            str(request.query_params.get(key, '') or '').strip()
            for key in ('scope', 'symbols', 'watchlist_group_ids')
        )

    def _apply_whale_window_filter(self, queryset, window, now):
        if window == 'session':
            latest_session = queryset.aggregate(latest_session=Max('session_date')).get('latest_session')
            return queryset.filter(session_date=latest_session) if latest_session is not None else queryset.none()
        delta = self._WINDOW_DELTAS.get(window)
        if delta is None:
            return queryset
        return queryset.filter(executed_at__gte=now - delta)

    def _parse_sort(self, sort_raw):
        sort = str(sort_raw or 'ts').strip().lower() or 'ts'
        if sort not in {'ts', 'matched_value'}:
            raise ValueError("sort không hợp lệ. Chỉ hỗ trợ: 'ts', 'matched_value'.")
        return sort

    def _decode_cursor(self, raw_cursor, *, sort):
        if not raw_cursor:
            return None
        try:
            padded = str(raw_cursor) + '=' * (-len(str(raw_cursor)) % 4)
            payload = json.loads(base64.urlsafe_b64decode(padded.encode('ascii')).decode('utf-8'))
        except (ValueError, json.JSONDecodeError) as e:
            logger.debug('_decode_cursor (whale-feed) failed to parse cursor: %s', e)
            return None
            return None

        if sort == 'matched_value':
            expected_keys = {'sort', 'matched_value', 'id'}
            extra_keys = set(payload.keys()) - expected_keys
            if extra_keys and extra_keys != {'window'}:
                return None
            try:
                return {
                    'sort': str(payload['sort']),
                    'matched_value': float(payload['matched_value']),
                    'id': int(payload['id']),
                    'window': str(payload.get('window') or ''),
                }
            except (KeyError, TypeError, ValueError):
                return None

        expected_keys = {'sort', 'trade_date', 'trade_time', 'id'}
        extra_keys = set(payload.keys()) - expected_keys
        if extra_keys and extra_keys != {'window'}:
            return None
        try:
            datetime.fromisoformat(f"{payload['trade_date']}T{payload['trade_time']}")
            return {
                'sort': str(payload['sort']),
                'trade_date': str(payload['trade_date']),
                'trade_time': str(payload['trade_time']),
                'id': int(payload['id']),
                'window': str(payload.get('window') or ''),
            }
        except (KeyError, TypeError, ValueError):
            return None

    def _cursor_datetime(self, cursor_payload):
        parsed = datetime.fromisoformat(
            f"{cursor_payload['trade_date']}T{cursor_payload['trade_time']}"
        )
        if timezone.is_naive(parsed):
            return timezone.make_aware(parsed, timezone.get_current_timezone())
        return parsed

    def _build_next_cursor(self, row, *, sort, window):
        if sort == 'matched_value':
            payload = {
                'sort': sort,
                'matched_value': float(row.matched_value or 0),
                'id': int(row.alert_id),
                'window': str(window),
            }
        else:
            executed_at = row.executed_at
            if timezone.is_naive(executed_at):
                executed_at = timezone.make_aware(executed_at, timezone.get_current_timezone())
            payload = {
                'sort': sort,
                'trade_date': executed_at.date().isoformat(),
                'trade_time': executed_at.time().isoformat(),
                'id': int(row.alert_id),
                'window': str(window),
            }
        encoded = base64.urlsafe_b64encode(json.dumps(payload).encode('utf-8')).decode('ascii')
        return encoded.rstrip('=')

    def _serialize_whale_record(self, row, *, now):
        alert = row.alert
        metadata = alert.metadata if isinstance(alert.metadata, dict) else {}
        occurred_at = row.executed_at or alert.triggered_at or now
        if timezone.is_naive(occurred_at):
            occurred_at = timezone.make_aware(occurred_at, timezone.get_current_timezone())
        ts = occurred_at.isoformat()
        alert_first_seen_at = str(metadata.get('alert_first_seen_at') or ts)
        alert_age_seconds = metadata.get('alert_age_seconds')
        if alert_age_seconds is None:
            alert_age_seconds = max((now - occurred_at).total_seconds(), 0.0)

        matched_value = float(row.matched_value or alert.value or 0)
        return {
            'id': int(row.alert_id),
            'event_id': str(metadata.get('event_id') or alert.source_ref or alert.alert_id),
            'contract_version': '1.0',
            'config_version': str(metadata.get('config_version') or 'core-materialized'),
            'weights_version': str(metadata.get('weights_version') or 'core-materialized'),
            'symbol': str(row.symbol or alert.symbol or '').upper(),
            'side': str(row.side or 'buy').lower(),
            'matched_value': round(matched_value, 2),
            'volume': int(row.volume or 0),
            'threshold': float(metadata.get('threshold') or 0.0),
            'size_class': str(metadata.get('size_class') or self._classify_signal_size(matched_value)),
            'ts': ts,
            'alert_at': ts,
            'alert_first_seen_at': alert_first_seen_at,
            'alert_age_seconds': float(alert_age_seconds or 0.0),
            'source': str(metadata.get('source') or 'canonical_event_store'),
            'threshold_source': str(metadata.get('threshold_source') or 'discovery_global'),
            'event_score': metadata.get('event_score'),
            'display_score': metadata.get('display_score'),
            'severity': self._normalize_severity(metadata.get('severity') or alert.severity),
            'score_breakdown': metadata.get('score_breakdown') or {},
            'normalized_features': metadata.get('normalized_features') or {},
            'raw_features': metadata.get('raw_features') or {},
            'score_decay': metadata.get('score_decay') or {
                'age_seconds': float(alert_age_seconds or 0.0),
                'decay_factor': None,
            },
            'abnormality_score': metadata.get('abnormality_score', 50.0),
            'session_percentile': metadata.get('session_percentile', 50.0),
            'baseline_context': metadata.get('baseline_context') or {},
        }

    def _classify_signal_size(self, matched_value):
        if matched_value >= 5_000_000_000:
            return 'whale'
        if matched_value >= 1_000_000_000:
            return 'shark'
        if matched_value >= 500_000_000:
            return 'big'
        return 'normal'

    def _build_entitlements(self, request):
        from identity_access.models import CoreTenant

        try:
            tenant = request.user.core_tenant
        except CoreTenant.DoesNotExist:
            return {}

        advisory_plans = {
            CoreTenant.PlanChoices.PRO,
            CoreTenant.PlanChoices.ENTERPRISE,
            CoreTenant.PlanChoices.CUSTOM,
            CoreTenant.PlanChoices.INTERNAL,
        }
        advisory_detail_plans = {
            CoreTenant.PlanChoices.ENTERPRISE,
            CoreTenant.PlanChoices.CUSTOM,
            CoreTenant.PlanChoices.INTERNAL,
        }
        plan = str(tenant.plan or CoreTenant.PlanChoices.FREE)

        return {
            'plan': plan,
            'status': str(tenant.status or ''),
            'tenant_id': str(tenant.public_id),
            'tenant_code': tenant.tenant_code,
            'trial_ends_at': tenant.trial_ends_at.isoformat() if tenant.trial_ends_at else None,
            'can_read_whale_feed': True,
            'can_read_whale_advisory': plan in advisory_plans,
            'can_read_whale_advisory_detail': plan in advisory_detail_plans,
        }

    def _build_response(
        self,
        *,
        results,
        next_cursor,
        has_more,
        source,
        weights_version,
        entitlements,
        scope,
        scope_source,
        symbols,
        watchlist_group_ids,
        sort,
        window,
        limit,
        session_date=None,
    ):
        threshold_vnd = 0.0
        if results:
            thresholds = [float(item.get('threshold') or 0.0) for item in results]
            threshold_vnd = min(thresholds) if thresholds else 0.0
        return {
            'results': results,
            'next_cursor': next_cursor,
            'has_more': has_more,
            'server_time': timezone.now().isoformat(),
            'source': source,
            'weights_version': weights_version,
            'filters': {
                'scope': scope,
                'scope_source': scope_source,
                'symbols': symbols,
                'watchlist_group_ids': watchlist_group_ids,
                'sort': sort,
                'window': window,
                'limit': limit,
                'threshold': threshold_vnd,
                'session_date': session_date,
            },
            'meta': {
                'contract_version': '1.1',
                'pagination': {
                    'sort': sort,
                    'limit': limit,
                    'has_more': has_more,
                    'next_cursor': next_cursor,
                },
                'scope': {
                    'value': scope,
                    'source': scope_source,
                },
            },
            'entitlements': entitlements,
        }



class RealtimeWhaleCampaignsView(RealtimeWhaleFeedAggregateView):
    """Serve legacy whale-campaigns contract from core canonical whale events."""

    def get(self, request, **kwargs):
        from identity_access.permissions import require_pat_scopes_or_human_session
        require_pat_scopes_or_human_session(request, 'market:read')
        from signal_intelligence.models import WhaleAlertCanonical

        try:
            campaign_limit = self._parse_campaign_limit(request.query_params.get('campaign_limit', 25))
            campaign_sort = self._parse_campaign_sort(request.query_params.get('campaign_sort', 'strength'))
            campaign_cursor = self._decode_campaign_cursor(request.query_params.get('cursor'))
            window = self._parse_window(request.query_params.get('window', 'session'))
            max_gap_minutes = self._resolve_campaign_gap_minutes(
                window_raw=window,
                gap_raw=request.query_params.get('campaign_gap_minutes'),
            )
            aggregate_limit_raw = request.query_params.get('limit')
            aggregate_limit = (
                self._parse_limit(aggregate_limit_raw)
                if aggregate_limit_raw
                else min(max(campaign_limit * 2, 30), 50)
            )
        except ValueError as exc:
            return Response({'detail': str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        if request.query_params.get('cursor') and campaign_cursor is None:
            return Response({'detail': 'campaign cursor không hợp lệ.'}, status=status.HTTP_400_BAD_REQUEST)
        if campaign_cursor is not None:
            cursor_sort = str(campaign_cursor.get('campaign_sort') or '').strip().lower()
            if cursor_sort and cursor_sort != campaign_sort:
                return Response(
                    {'detail': 'campaign cursor không hợp lệ cho campaign_sort hiện tại.'},
                    status=status.HTTP_400_BAD_REQUEST,
                )

        now = timezone.now()
        # B-1: symbol trong PATH phải CÓ TÁC DỤNG — mirror class cha
        # (RealtimeWhaleFeedAggregateView.get, :944-950). Không có bước này thì
        # URL /whale-campaigns/<symbol>/ bị bỏ qua và widget nhận campaigns của
        # scope khác (tracked/watchlist) ⇒ sai dữ liệu.
        symbol_kwarg = kwargs.get('symbol')
        if symbol_kwarg:
            symbols = [symbol_kwarg.upper()]
            scope = 'custom'
            watchlist_group_ids = []
            scope_source = 'kwarg'
        else:
            symbols, scope, watchlist_group_ids, scope_source = self._resolve_scope(request)
        explicit_scope = self._has_explicit_scope(request)
        entitlements = self._build_entitlements(request)

        if not symbols:
            if explicit_scope or scope == 'tracked':
                return Response(
                    self._build_campaign_response(
                        results=[],
                        next_cursor=None,
                        has_more=False,
                        source='canonical_event_store',
                        weights_version='core-materialized',
                        entitlements=entitlements,
                        scope=scope,
                        scope_source=scope_source,
                        symbols=symbols,
                        watchlist_group_ids=watchlist_group_ids,
                        window=window,
                        aggregate_limit=aggregate_limit,
                        campaign_limit=campaign_limit,
                        campaign_sort=campaign_sort,
                        campaign_gap_minutes=max_gap_minutes,
                        cursor=request.query_params.get('cursor') or None,
                        threshold_vnd=0.0,
                    )
                )

            return Response(
                self._build_campaign_response(
                    results=[],
                    next_cursor=None,
                    has_more=False,
                    source='canonical_event_store',
                    weights_version='core-materialized',
                    entitlements=entitlements,
                    scope=scope,
                    scope_source=scope_source,
                    symbols=symbols,
                    watchlist_group_ids=watchlist_group_ids,
                    window=window,
                    aggregate_limit=aggregate_limit,
                    campaign_limit=campaign_limit,
                    campaign_sort=campaign_sort,
                    campaign_gap_minutes=max_gap_minutes,
                    cursor=request.query_params.get('cursor') or None,
                    threshold_vnd=0.0,
                )
            )

        queryset = WhaleAlertCanonical.objects.select_related('alert').filter(symbol__in=symbols)
        queryset = self._apply_whale_window_filter(queryset, window, now).order_by('-executed_at', '-alert_id')

        page_rows = list(queryset[:aggregate_limit])

        events = [self._serialize_whale_record(row, now=now) for row in page_rows]
        campaigns = self._group_events_into_campaigns(events, max_gap_minutes=max_gap_minutes)

        if campaign_sort == 'latest':
            campaigns.sort(
                key=lambda item: (
                    str(item.get('last_event_at') or ''),
                    str(item.get('campaign_id') or ''),
                ),
                reverse=True,
            )
        elif campaign_sort == 'value':
            campaigns.sort(
                key=lambda item: (
                    float(item.get('total_matched_value') or 0.0),
                    str(item.get('campaign_id') or ''),
                ),
                reverse=True,
            )
        else:
            campaigns.sort(
                key=lambda item: (
                    float(item.get('campaign_strength') or 0.0),
                    str(item.get('campaign_id') or ''),
                ),
                reverse=True,
            )

        if campaign_cursor is not None:
            campaigns = self._apply_campaign_cursor(
                campaigns,
                campaign_sort=campaign_sort,
                cursor_payload=campaign_cursor,
            )

        has_more = len(campaigns) > campaign_limit
        campaign_rows = campaigns[:campaign_limit]
        next_cursor = None
        if has_more and campaign_rows:
            next_cursor = self._build_campaign_next_cursor(campaign_rows[-1], campaign_sort)

        weights_version = 'core-materialized'
        if events:
            weights_version = str(events[0].get('weights_version') or weights_version)
        threshold_vnd = 0.0
        if events:
            threshold_values = [float(item.get('threshold') or 0.0) for item in events]
            threshold_vnd = min(threshold_values) if threshold_values else 0.0

        return Response(
            self._build_campaign_response(
                results=campaign_rows,
                next_cursor=next_cursor,
                has_more=has_more,
                source='canonical_event_store',
                weights_version=weights_version,
                entitlements=entitlements,
                scope=scope,
                scope_source=scope_source,
                symbols=symbols,
                watchlist_group_ids=watchlist_group_ids,
                window=window,
                aggregate_limit=aggregate_limit,
                campaign_limit=campaign_limit,
                campaign_sort=campaign_sort,
                campaign_gap_minutes=max_gap_minutes,
                cursor=request.query_params.get('cursor') or None,
                threshold_vnd=threshold_vnd,
            )
        )

    def _build_campaign_response(
        self,
        *,
        results,
        next_cursor,
        has_more,
        source,
        weights_version,
        entitlements,
        scope,
        scope_source,
        symbols,
        watchlist_group_ids,
        window,
        aggregate_limit,
        campaign_limit,
        campaign_sort,
        campaign_gap_minutes,
        cursor,
        threshold_vnd,
    ):
        return {
            'results': results,
            'next_cursor': next_cursor,
            'has_more': has_more,
            'server_time': timezone.now().isoformat(),
            'source': source,
            'weights_version': weights_version,
            'filters': {
                'scope': scope,
                'scope_source': scope_source,
                'symbols': symbols,
                'watchlist_group_ids': watchlist_group_ids,
                'sort': 'ts',
                'window': window,
                'limit': aggregate_limit,
                'threshold': threshold_vnd,
                'campaign_limit': campaign_limit,
                'campaign_sort': campaign_sort,
                'campaign_gap_minutes': campaign_gap_minutes,
                'cursor': cursor,
            },
            'meta': {
                'contract_version': '1.0',
                'campaign_count': len(results),
                'has_more': has_more,
                'next_cursor': next_cursor,
            },
            'entitlements': entitlements,
        }

    def _build_campaign_next_cursor(self, campaign_item, campaign_sort):
        payload = {
            'campaign_sort': campaign_sort,
            'campaign_id': str(campaign_item.get('campaign_id') or ''),
        }
        if campaign_sort == 'latest':
            payload['last_event_at'] = str(campaign_item.get('last_event_at') or '')
        elif campaign_sort == 'value':
            payload['total_matched_value'] = float(campaign_item.get('total_matched_value') or 0.0)
        else:
            payload['campaign_strength'] = float(campaign_item.get('campaign_strength') or 0.0)

        raw = json.dumps(payload, separators=(',', ':')).encode('utf-8')
        return base64.urlsafe_b64encode(raw).decode('ascii')

    def _decode_campaign_cursor(self, raw_cursor):
        if not raw_cursor:
            return None
        try:
            padded = str(raw_cursor) + '=' * (-len(str(raw_cursor)) % 4)
            decoded = base64.urlsafe_b64decode(padded.encode('ascii')).decode('utf-8')
            payload = json.loads(decoded)
        except (ValueError, TypeError, json.JSONDecodeError):
            return None
        return payload if isinstance(payload, dict) else None

    def _apply_campaign_cursor(self, campaigns, campaign_sort, cursor_payload):
        cursor_campaign_id = str(cursor_payload.get('campaign_id') or '')
        if not cursor_campaign_id:
            return []

        if campaign_sort == 'latest':
            cursor_ts = str(cursor_payload.get('last_event_at') or '')
            if not cursor_ts:
                return []
            return [
                item for item in campaigns
                if (
                    str(item.get('last_event_at') or '') < cursor_ts
                    or (
                        str(item.get('last_event_at') or '') == cursor_ts
                        and str(item.get('campaign_id') or '') < cursor_campaign_id
                    )
                )
            ]

        if campaign_sort == 'value':
            try:
                cursor_value = float(cursor_payload.get('total_matched_value'))
            except (TypeError, ValueError):
                return []
            return [
                item for item in campaigns
                if (
                    float(item.get('total_matched_value') or 0.0) < cursor_value
                    or (
                        float(item.get('total_matched_value') or 0.0) == cursor_value
                        and str(item.get('campaign_id') or '') < cursor_campaign_id
                    )
                )
            ]

        try:
            cursor_strength = float(cursor_payload.get('campaign_strength'))
        except (TypeError, ValueError):
            return []
        return [
            item for item in campaigns
            if (
                float(item.get('campaign_strength') or 0.0) < cursor_strength
                or (
                    float(item.get('campaign_strength') or 0.0) == cursor_strength
                    and str(item.get('campaign_id') or '') < cursor_campaign_id
                )
            )
        ]

    def _parse_campaign_limit(self, limit_raw):
        try:
            limit = int(limit_raw)
        except (TypeError, ValueError):
            raise ValueError('campaign_limit phải là số nguyên trong khoảng [1, 100].')
        if limit < 1 or limit > 100:
            raise ValueError('campaign_limit phải là số nguyên trong khoảng [1, 100].')
        return limit

    def _parse_campaign_sort(self, sort_raw):
        sort = str(sort_raw or 'strength').strip().lower()
        if sort not in {'strength', 'latest', 'value'}:
            raise ValueError("campaign_sort không hợp lệ. Chỉ hỗ trợ: 'strength', 'latest', 'value'.")
        return sort

    def _resolve_campaign_gap_minutes(self, window_raw, gap_raw):
        window = self._parse_window(window_raw)
        if gap_raw in (None, ''):
            default_by_window = {
                '5m': 3,
                '15m': 8,
                '1h': 20,
                'session': 45,
                '5d': 180,
            }
            return default_by_window.get(window, 45)
        try:
            gap = int(gap_raw)
        except (TypeError, ValueError):
            raise ValueError('campaign_gap_minutes phải là số nguyên trong khoảng [1, 240].')
        if gap < 1 or gap > 240:
            raise ValueError('campaign_gap_minutes phải là số nguyên trong khoảng [1, 240].')
        return gap

    def _group_events_into_campaigns(self, events, max_gap_minutes):
        normalized_events = []
        for event in events:
            if not isinstance(event, dict):
                continue
            symbol = str(event.get('symbol') or '').strip().upper()
            side = str(event.get('side') or 'neutral').strip().lower() or 'neutral'
            ts_raw = event.get('ts')
            if not symbol or not ts_raw:
                continue
            try:
                ts_value = datetime.fromisoformat(str(ts_raw).replace('Z', '+00:00'))
            except (ValueError, TypeError) as e:
                logger.debug('_cluster_events ts parse failed for ts_raw=%r: %s', ts_raw, e)
                continue
                ts_value = timezone.make_aware(ts_value, timezone.get_current_timezone())
            normalized_events.append({
                'event': event,
                'symbol': symbol,
                'side': side,
                'ts': ts_value,
            })

        normalized_events.sort(key=lambda item: (item['symbol'], item['side'], item['ts']))

        clusters = []
        for item in normalized_events:
            if not clusters:
                clusters.append([item])
                continue
            current_cluster = clusters[-1]
            last_item = current_cluster[-1]
            if item['symbol'] != last_item['symbol'] or item['side'] != last_item['side']:
                clusters.append([item])
                continue
            gap_seconds = (item['ts'] - last_item['ts']).total_seconds()
            if gap_seconds > max_gap_minutes * 60:
                clusters.append([item])
            else:
                current_cluster.append(item)

        campaigns = []
        for cluster in clusters:
            if not cluster:
                continue
            first_item = cluster[0]
            last_item = cluster[-1]
            symbol = first_item['symbol']
            side = first_item['side']
            cluster_events = [item['event'] for item in cluster]

            total_value = float(sum(float(event.get('matched_value') or 0.0) for event in cluster_events))
            avg_event_score = (
                sum(float(event.get('event_score') or 0.0) for event in cluster_events) / len(cluster_events)
                if cluster_events else 0.0
            )
            duration_seconds = max(int((last_item['ts'] - first_item['ts']).total_seconds()), 0)
            strength = min(
                100.0,
                round(
                    (len(cluster_events) * 8.0)
                    + min(total_value / 1_000_000_000.0, 20.0) * 2.5
                    + avg_event_score * 0.45,
                    2,
                ),
            )

            campaign_seed = '|'.join([
                symbol,
                side,
                first_item['ts'].isoformat(),
                last_item['ts'].isoformat(),
                str(len(cluster_events)),
                str(round(total_value, 2)),
            ])
            campaign_id = f"camp:{hashlib.md5(campaign_seed.encode('utf-8')).hexdigest()[:16]}"

            if side == 'buy':
                campaign_type = 'accumulation'
            elif side == 'sell':
                campaign_type = 'distribution'
            else:
                campaign_type = 'mixed'

            events_payload = [
                {
                    'event_id': event.get('event_id'),
                    'symbol': event.get('symbol'),
                    'side': event.get('side'),
                    'ts': event.get('ts'),
                    'matched_value': event.get('matched_value'),
                    'source': event.get('source'),
                    'event_score': event.get('event_score'),
                    'display_score': event.get('display_score'),
                    'threshold_source': event.get('threshold_source'),
                    'size_class': event.get('size_class'),
                }
                for event in cluster_events
            ]

            source_mix = {}
            for event in cluster_events:
                source = str(event.get('source') or 'unknown')
                source_mix[source] = int(source_mix.get(source, 0)) + 1

            campaigns.append({
                'campaign_id': campaign_id,
                'contract_version': '1.0',
                'symbol': symbol,
                'side_bias': side,
                'campaign_type': campaign_type,
                'campaign_strength': strength,
                'event_count': len(cluster_events),
                'total_matched_value': round(total_value, 2),
                'avg_event_score': round(avg_event_score, 2),
                'duration_seconds': duration_seconds,
                'created_at': first_item['ts'].isoformat(),
                'last_event_at': last_item['ts'].isoformat(),
                'source_mix': source_mix,
                'events': events_payload,
            })

        return campaigns


