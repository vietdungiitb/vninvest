import logging
from datetime import datetime, time, timedelta, timezone as dt_timezone

from django.core.cache import cache
from django.db.models import Max
from django.utils import timezone as dj_timezone
from django.utils.dateparse import parse_date, parse_datetime
from drf_spectacular.openapi import OpenApiParameter, OpenApiTypes
from drf_spectacular.utils import OpenApiExample, extend_schema
from rest_framework import generics, permissions, status
from rest_framework.exceptions import NotFound, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import UserRateThrottle
from rest_framework.views import APIView

logger = logging.getLogger(__name__)

from vninvest_core.pagination import SnapshotCursorPagination

from .models import SessionFacts, SessionFactsBucket, SymbolSnapshot
from .session_facts_engine import compute_cvd_candle
from .serializers import SessionFactsSerializer, SymbolSnapshotSerializer

_SNAPSHOT_TTL = 15   # seconds — SM-P2.4 cache TTL for market data
_SESSION_FACTS_TTL = 30
_CVD_META_TTL = 15   # T-07: (session_date, revision, summary) — cache hit = 0 DB query
_CVD_META_PREFIX = 'core:cvd_meta:v1'


def _snapshot_cache_key(symbol: str, session_date) -> str:
    return f'core:snapshot:{symbol.upper()}:{session_date}'


def _session_facts_cache_key(symbol: str, session_date) -> str:
    return f'core:session_facts:{symbol.upper()}:{session_date}'


def _cvd_meta_cache_key(symbol: str, trade_date=None) -> str:
    suffix = trade_date.isoformat() if trade_date is not None else 'latest'
    return f'{_CVD_META_PREFIX}:{symbol.upper()}:{suffix}'


def _freshness_fields(data_as_of):
    """(ISO localtime, freshness_seconds) — (None, None) khi không có dữ liệu."""
    if data_as_of is None:
        return None, None
    if isinstance(data_as_of, str):
        data_as_of = parse_datetime(data_as_of)
        if data_as_of is None:
            return None, None
    if data_as_of.tzinfo is None:
        data_as_of = data_as_of.replace(tzinfo=dt_timezone.utc)
    fresh = max(0, int((dj_timezone.now() - data_as_of).total_seconds()))
    return dj_timezone.localtime(data_as_of).isoformat(), fresh


def _with_freshness(payload: dict) -> dict:
    """Tính lại freshness tại thời điểm serve (kể cả cache-hit) thay vì đóng băng TTL."""
    data_as_of, freshness = _freshness_fields(payload.get('data_as_of'))
    return {**payload, 'data_as_of': data_as_of, 'freshness_seconds': freshness}


def _parse_trade_date_param(request):
    raw_trade_date = str(request.query_params.get('trade_date') or '').strip()
    if not raw_trade_date:
        return None

    try:
        parsed_trade_date = parse_date(raw_trade_date)
    except ValueError:
        parsed_trade_date = None
    if parsed_trade_date is None:
        raise ValidationError({
            'detail': 'trade_date phải theo định dạng YYYY-MM-DD.',
            'code': 'invalid_trade_date',
            'field_errors': {
                'trade_date': ['Định dạng không hợp lệ.'],
            },
        })
    return parsed_trade_date


def _parse_cvd_history_period(value):
    """SSOT: `_DARK_MONEY_PERIOD_DAYS`. Import tại function scope để tránh import vòng."""
    from market_data.stock_mgmt_native_views import _DARK_MONEY_PERIOD_DAYS

    raw = str(value or '').strip().upper()
    if raw not in _DARK_MONEY_PERIOD_DAYS:
        return None, None
    return raw, int(_DARK_MONEY_PERIOD_DAYS[raw])


def _cvd_history_candle_dates(symbol: str, start_date, end_date) -> list:
    """Import DailyPrice tại function scope — tránh UnboundLocalError kiểu hotfix :2105-2107."""
    from market_data.models import DailyPrice

    return list(
        DailyPrice.objects.filter(symbol=symbol, date__range=(start_date, end_date))
        .values_list('date', flat=True)
    )


def _get_materialized_session_facts(symbol: str, trade_date=None) -> SessionFacts | None:
    normalized_symbol = symbol.upper()

    if trade_date is not None:
        return SessionFacts.objects.filter(symbol=normalized_symbol, session_date=trade_date).first()

    # T-07: 1 query duy nhất; localdate() (ICT) thay now().date() (UTC) — đúng phiên lúc 00:30 ICT.
    today = dj_timezone.localdate()
    return (
        SessionFacts.objects
        .filter(symbol=normalized_symbol, session_date__lte=today)
        .order_by('-session_date', '-pk')
        .first()
    )


def _delta_strength_pct_from_facts(obj: SessionFacts) -> float:
    total = (obj.total_buy_volume or 0) + (obj.total_sell_volume or 0)
    if total == 0:
        return 0.0
    return round((obj.whale_net_flow or 0) / total * 100.0, 4)


def _reconciliation_quality(symbol: str, fallback: str) -> str:
    """S6: phan anh ket qua doi soat that thay vi hard-code verified."""
    from market_data.models import GlobalSymbolCoverage

    row = GlobalSymbolCoverage.objects.filter(registry__symbol=symbol).first()
    if row and isinstance(row.detail, dict) and row.detail.get('data_quality'):
        return str(row.detail['data_quality'])
    return fallback


def _c1_tick_days(buckets: list[dict]) -> list[dict]:
    """PLAN §66: chi ngay CO tick duoc tinh vao top-level history."""
    return [
        b for b in buckets
        if (int(b.get('trade_count') or 0) > 0
            or int(b.get('market_buy_value') or 0) > 0
            or int(b.get('market_sell_value') or 0) > 0
            or int(b.get('auction_value') or 0) > 0)
    ]


def _c1_history_source(buckets: list[dict]) -> str:
    days = _c1_tick_days(buckets)
    if not days:
        return 'whale_fallback_only'
    return 'full_tick' if all(
        b.get('cvd_source', 'whale_fallback_only') == 'full_tick' for b in days
    ) else 'partial_tick'


def _c1_history_coverage(buckets: list[dict]) -> float:
    days = _c1_tick_days(buckets)
    if not days:
        return 0.0
    return round(sum(float(b.get('coverage_ratio') or 0.0) for b in days) / len(days), 4)


def _c1_data_quality(metric: str, cvd_source: str) -> str:
    """PLAN §57-61: 3 trang thai API, tuong thich S6 (verified/degraded)."""
    if metric == 'whale':
        return 'derived_from_whale_alerts'
    return {
        'full_tick': 'verified',
        'partial_tick': 'partial_tick',
        'whale_fallback_only': 'degraded',
    }.get(cvd_source, 'degraded')


def _analytics_for_rows(symbol: str, window: str, rows: list[dict], metric: str = 'whale') -> list[dict]:
    """F-01: chay engine that voi OHLC tu DailyPrice/IntradayBar + warm-up 20 bucket."""
    from .cvd_analytics import compute_cvd_analytics, running_by_anchor
    from market_data.models import DailyPrice, IntradayBar
    from market_serving.models import SessionFactsBucket

    n = len(rows)
    if n == 0:
        return []
    stub = {
        'absorption_signal': None, 'divergence_signal': None,
        'bullish_divergence': False, 'bearish_divergence': False,
        'divergence_score': None, 'analytics_status': 'active',
    }
    if window not in ('1D', '1h'):
        return [{**stub, 'analytics_status': 'unsupported_window'} for _ in rows]
    # BE-S3: do not short-circuit on rows[0]; compute_cvd_analytics gates per-bar via sources/coverages.
    sources = [str(r.get('cvd_source') or 'whale_fallback_only') for r in rows]
    coverages = [float(r.get('coverage_ratio') or 0.0) for r in rows]
    over_coverages = [bool(r.get('over_coverage_detected') or False) for r in rows]
    if not any(s == 'full_tick' and c >= 0.80 for s, c in zip(sources, coverages)):
        return [{**stub, 'analytics_status': 'skipped_low_coverage'} for _ in rows]

    def _bar(ts):
        local = dj_timezone.localtime(ts)
        if window == '1D':
            from market_data.pricing import effective_ohlc

            dp = DailyPrice.objects.filter(symbol=symbol, date=local.date()).first()
            if dp is None:
                return None
            # Owner chot: moi consumer phai dung adj_close SSOT qua effective_ohlc().
            ohlc = effective_ohlc(dp)
            if ohlc is None or any(x is None for x in ohlc):
                return None
            return {'open': float(ohlc[0]), 'high': float(ohlc[1]),
                    'low': float(ohlc[2]), 'adj_close': float(ohlc[3])}
        hour = local.replace(minute=0, second=0, microsecond=0)
        ib = IntradayBar.objects.filter(symbol=symbol, timeframe='1H', datetime=hour).first()
        if ib is None:
            # N-F3: rollup that cac bar 1m trong gio — khong lay .first().
            minutes = list(IntradayBar.objects.filter(
                symbol=symbol, timeframe='1m',
                datetime__gte=hour, datetime__lt=hour + timedelta(hours=1),
            ).order_by('datetime'))
            if not minutes:
                return None
            return {
                'open': float(minutes[0].open or 0),
                'high': max(float(m.high or 0) for m in minutes),
                'low': min(float(m.low or 0) for m in minutes),
                'adj_close': float(minutes[-1].close or 0),
            }
        return {'open': float(ib.open or 0), 'high': float(ib.high or 0),
                'low': float(ib.low or 0), 'adj_close': float(ib.close or 0)}

    # Warm-up: 20 bucket truoc do (PLAN §121), lay delta that de median co y ngha.
    first_ts = rows[0]['bucket_ts']
    warm_qs = SessionFactsBucket.objects.filter(
        symbol=symbol, window=window, bucket_ts__lt=first_ts,
    ).order_by('-bucket_ts')[:20]
    warm_rows = list(reversed(list(warm_qs.values(
        'bucket_ts', 'market_buy_value', 'market_sell_value',
        'buy_volume', 'sell_volume', 'cvd_source', 'coverage_ratio',
        'over_coverage_detected',
    ))))
    all_rows = warm_rows + rows

    def _delta_of(r):
        if 'delta' in r:
            return float(r['delta'])
        if metric == 'market':
            return float(int(r.get('market_buy_value') or 0) - int(r.get('market_sell_value') or 0))
        return float(int(r.get('buy_volume') or 0) - int(r.get('sell_volume') or 0))

    deltas = [_delta_of(r) for r in all_rows]
    continuous = [float(x) for x in running_by_anchor(
        [r['bucket_ts'] for r in all_rows], deltas, 'none'
    )]
    bars = []
    for r in all_rows:
        bar = _bar(r['bucket_ts'])
        if bar is None:
            return [{**stub, 'analytics_status': 'skipped_low_coverage'} for _ in rows]
        bars.append(bar)
    # N-F1: truyen source/coverage CUA TUNG BAR (sau warm-up) de gate dung cho moi ngay.
    sources = [str(r.get('cvd_source') or 'whale_fallback_only') for r in all_rows]
    coverages = [float(r.get('coverage_ratio') or 0.0) for r in all_rows]
    over_coverages = [bool(r.get('over_coverage_detected', False)) for r in all_rows]
    result = compute_cvd_analytics(
        continuous, deltas, bars, sources, coverages, window, over_coverages,
    )
    return result[-n:]


def _get_materialized_session_fact_buckets(facts: SessionFacts, window: str) -> list[dict]:
    return list(
        SessionFactsBucket.objects
        .filter(session_facts=facts, window=window)
        .order_by('bucket_ts', 'pk')
        .values(
            'bucket_ts',
            'cumulative_cvd',
            'buy_strength',
            'institutional_strength',
            'buy_volume',
            'sell_volume',
            'market_buy_value',
            'market_sell_value',
            'market_buy_shares',
            'market_sell_shares',
            'market_delta_high',
            'market_delta_low',
            'has_intrabar_excursion',
            'auction_value',
            'trade_count',
            'cvd_source',
            'coverage_ratio',
            'over_coverage_detected',
        )
    )


def _build_empty_cvd_payload(symbol: str, window: str, bucket_minutes: int, trade_date, detail: str, *, session_date=None, code: str = 'no_data') -> dict:
    resolved_session_date = session_date or trade_date or dj_timezone.localdate()
    return {
        'symbol': symbol,
        'metric': 'whale',
        'session_date': resolved_session_date.isoformat(),
        'window': window,
        'bucket_minutes': bucket_minutes,
        'cvd_normalized': 0.0,
        'delta_strength_pct': 0.0,
        'whale_net_flow': 0,
        'cvd_series': [],
        'bucket_count': 0,
        'data_status': code,
        'detail': detail,
        'unit': 'vnd',
        'source': 'whale_aggregate',
        'data_quality': 'derived_from_whale_alerts',
        'revision': 0,
        'updated_at': None,
        'data_as_of': None,
        'freshness_seconds': None,
        'trade_count': None,
        'delta': 0,
        'coverage_from': None,
    }


class SymbolSnapshotListView(generics.ListAPIView):
    serializer_class = SymbolSnapshotSerializer
    permission_classes = [permissions.IsAuthenticated]
    pagination_class = SnapshotCursorPagination

    def get_queryset(self):
        qs = SymbolSnapshot.objects.all().order_by('-session_date', 'symbol')
        symbol = self.request.query_params.get('symbol')
        if symbol:
            qs = qs.filter(symbol=symbol.upper())
        return qs


class SymbolSnapshotDetailView(generics.RetrieveAPIView):
    """SM-P2.4: Adds Redis cache layer with 15s TTL."""
    serializer_class = SymbolSnapshotSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_object(self):
        symbol = self.kwargs['symbol'].upper()
        obj = SymbolSnapshot.objects.filter(symbol=symbol).order_by('-session_date').first()
        if not obj:
            raise NotFound(f'No snapshot found for {symbol}')
        return obj

    def retrieve(self, request, *args, **kwargs):
        symbol = self.kwargs['symbol'].upper()
        obj = self.get_object()
        cache_key = _snapshot_cache_key(symbol, obj.session_date)

        try:
            cached = cache.get(cache_key)
        except Exception as e:
            logger.warning(f'SymbolSnapshot cache get failed: {e}')
            cached = None
        if cached is not None:
            data = cached
            data['_source'] = 'cache-hit'
            return Response(data)

        serializer = self.get_serializer(obj)
        data = serializer.data
        try:
            cache.set(cache_key, dict(data), timeout=_SNAPSHOT_TTL)
        except Exception as e:
            logger.warning(f'SymbolSnapshot cache set failed: {e}')
        data = dict(data)
        data['_source'] = 'db-read'
        return Response(data)


import os

_DEV_MODE = os.environ.get('DJANGO_DEBUG', '').strip().lower() in ('1', 'true', 'yes')


class MarketDataThrottle(UserRateThrottle):
    """Market data endpoints — higher limit in dev to avoid 429 during reload."""
    rate = '999999/day' if _DEV_MODE else '120/min'


class SessionFactsListView(generics.ListAPIView):
    """
    GET /api/market/session-facts/

    Danh sách SessionFacts (CVD + Strength) cho toàn bộ hoặc một symbol.
    Hỗ trợ filter ?symbol=VCB. Trả về cursor-paginated list.
    """
    serializer_class = SessionFactsSerializer
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [MarketDataThrottle]
    pagination_class = SnapshotCursorPagination

    def get_queryset(self):
        qs = SessionFacts.objects.all().order_by('-session_date', 'symbol')
        symbol = self.request.query_params.get('symbol')
        if symbol:
            qs = qs.filter(symbol=symbol.upper())
        return qs


@extend_schema(
    summary='Lấy SessionFacts (CVD + Strength) cho một symbol',
    description=(
        'Trả về SessionFacts materialized cho phiên giao dịch hiện tại hoặc gần nhất. '
        'Primary path chỉ đọc read model đã materialize từ WhaleAlertCanonical, '
        'không compute on-demand trong request path. '
        'Cache Redis TTL 30 giây. Xác thực bắt buộc.'
    ),
    parameters=[
        OpenApiParameter(
            name='symbol',
            type=OpenApiTypes.STR,
            location=OpenApiParameter.PATH,
            description='Mã chứng khoán, ví dụ VCB, VPB, HPG.',
            required=True,
        ),
        OpenApiParameter(
            name='trade_date',
            type=OpenApiTypes.DATE,
            location=OpenApiParameter.QUERY,
            description='Ngày phiên cần lấy theo định dạng YYYY-MM-DD. Nếu truyền, endpoint chỉ trả đúng phiên đó hoặc 404.',
            required=False,
        )
    ],
    responses={
        200: SessionFactsSerializer,
        401: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class SessionFactsDetailView(generics.RetrieveAPIView):
    """
    GET /api/market/session-facts/<symbol>/

    Trả về SessionFacts cho symbol theo phiên gần nhất.
    Nếu truyền `trade_date`, endpoint chỉ trả đúng phiên đó hoặc 404.
    Nếu không truyền, endpoint ưu tiên phiên hôm nay rồi fallback về phiên materialized gần nhất.

    Cache TTL: 30 s (Redis).
    """
    serializer_class = SessionFactsSerializer
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [MarketDataThrottle]

    def get_object(self):
        symbol = self.kwargs['symbol'].upper()
        requested_trade_date = _parse_trade_date_param(self.request)
        obj = _get_materialized_session_facts(symbol, trade_date=requested_trade_date)
        if obj is None:
            if requested_trade_date is not None:
                raise NotFound({
                    'detail': f'Không có dữ liệu SessionFacts cho {symbol} ở phiên {requested_trade_date.isoformat()}.',
                    'code': 'not_found',
                })
            raise NotFound(f'Không có dữ liệu SessionFacts cho {symbol}')
        return obj

    def retrieve(self, request, *args, **kwargs):
        symbol = self.kwargs['symbol'].upper()
        obj = self.get_object()
        cache_key = _session_facts_cache_key(symbol, obj.session_date)

        try:
            cached = cache.get(cache_key)
        except Exception as e:
            logger.warning(f'SessionFacts cache get failed: {e}')
            cached = None
        if cached is not None:
            data = dict(cached)
            data['_source'] = 'cache-hit'
            return Response(data)

        serializer = self.get_serializer(obj)
        data = dict(serializer.data)
        try:
            cache.set(cache_key, data, timeout=_SESSION_FACTS_TTL)
        except Exception as e:
            logger.warning(f'SessionFacts cache set failed: {e}')
        data['_source'] = 'db-read'
        return Response(data)


# ── CVD Series endpoint ───────────────────────────────────

_WINDOW_TO_BUCKET_MINUTES: dict[str, int] = {
    '5m': 5, '15m': 15, '30m': 30, '1h': 60, '4h': 240, '1D': 1440, '1d': 1440,
}
_CVD_SERIES_CACHE_TTL = 30   # seconds — same as SessionFacts
# A1 history (window=1D + period). Giới hạn response cho 10Y (~3650 ngày lịch).
_CVD_HISTORY_MAX_BUCKETS = 2600


@extend_schema(
    summary='Lấy chuỗi CVD whale theo bucket thời gian (SSOT)',
    description=(
        'Trả về chuỗi CVD tích lũy theo bucket thời gian cho một symbol, '
        'được đọc từ SessionFacts materialized từ nguồn SSOT duy nhất là '
        '**WhaleAlertCanonical**. Đây là primary read path cho CVD chart, '
        'không compute on-demand trong request path. '
        'Mỗi bucket trả về `bucket_ts` (ISO 8601), `cumulative_cvd` (VND), '
        '`buy_strength`, `institutional_strength`, `buy_volume`, `sell_volume`. '
        'Cache Redis TTL 30 giây. Xác thực bắt buộc.'
    ),
    parameters=[
        OpenApiParameter(
            name='symbol',
            type=OpenApiTypes.STR,
            location=OpenApiParameter.PATH,
            description='Mã chứng khoán, ví dụ VCB, VPB, HPG.',
            required=True,
        ),
        OpenApiParameter(
            name='window',
            type=OpenApiTypes.STR,
            location=OpenApiParameter.QUERY,
            description='Độ rộng bucket: 5m | 15m (mặc định) | 30m | 1h.',
            required=False,
            enum=['5m', '15m', '30m', '1h'],
        ),
        OpenApiParameter(
            name='trade_date',
            type=OpenApiTypes.DATE,
            location=OpenApiParameter.QUERY,
            description='Ngày phiên cần lấy theo định dạng YYYY-MM-DD. Nếu truyền, endpoint khóa đúng selected session; nếu chưa có dữ liệu thì trả payload rỗng.',
            required=False,
        ),
        OpenApiParameter(
            name='period',
            type=OpenApiTypes.STR,
            location=OpenApiParameter.QUERY,
            description='Chỉ có nghĩa với window=1D: 1M | 3M | 6M | 1Y | 10Y. Trả history multi-session; trade_date thắng period.',
            required=False,
            enum=['1M', '3M', '6M', '1Y', '10Y'],
        ),
    ],
    responses={
        200: OpenApiTypes.OBJECT,
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
    },
    examples=[
        OpenApiExample(
            'VPB 15m',
            value={
                'symbol': 'VPB',
                'session_date': '2026-05-13',
                'window': '15m',
                'bucket_minutes': 15,
                'cvd_normalized': 50.0,
                'delta_strength_pct': -100.0,
                'whale_net_flow': -500000000,
                'cvd_series': [
                    {'bucket_ts': '2026-05-13T09:00:00+07:00', 'cumulative_cvd': -250000000.0,
                     'buy_strength': 41.2, 'institutional_strength': 36.5,
                     'buy_volume': 0, 'sell_volume': 250000000},
                ],
                'bucket_count': 1,
                '_source': 'db-read',
            },
        ),
    ],
)
class SessionFactsCvdView(APIView):
    """
    GET /api/market/session-facts/<symbol>/cvd/

    Chuỗi CVD theo bucket từ SSOT duy nhất (WhaleAlertCanonical).
    Dùng để render CVD chart — thay thế cvd_series từ IntradayTick.

    Query params:
      window   — 5m | 15m (default) | 30m | 1h
            trade_date — YYYY-MM-DD; nếu truyền thì khóa đúng selected session

    Response fields:
      symbol, session_date, window, bucket_minutes,
      cvd_normalized, delta_strength_pct, whale_net_flow,
            cvd_series[{bucket_ts, cumulative_cvd, buy_strength,
                                    institutional_strength, buy_volume, sell_volume}],
      bucket_count, _source
    """
    permission_classes = [permissions.IsAuthenticated]
    throttle_classes = [MarketDataThrottle]

    def _get_cvd_history(self, symbol, window, bucket_minutes, period, days):
        """A1: history đa-session cho window=1D và các khung intraday (5m..4h) — KHÔNG đụng path legacy."""
        end_date = dj_timezone.localdate()
        start_date = end_date - timedelta(days=days)

        # R1: revision là int Unix (cùng kiểu legacy), lấy max(computed_at) trong khoảng.
        # R2: start/end là khoảng truy vấn: localdate() và localdate()-period_days (inclusive).
        revision_dt = (
            SessionFacts.objects
            .filter(symbol=symbol, session_date__range=(start_date, end_date))
            .aggregate(Max('computed_at'))['computed_at__max']
        )
        revision = int(revision_dt.timestamp()) if revision_dt is not None else 0
        # S5 (O5 prior audit): cache key PHAI chua metric — neu khong ?metric=market
        # va ?metric=whale tra cung 1 payload. Bump v4 -> v5 de invalidate.
        cache_key = (
            f'core:cvd_series:v7:{symbol}:{window}:{period}:{self._metric}:{self._anchor}:'
            f'{start_date.isoformat()}:{end_date.isoformat()}:{revision}'
        )

        try:
            cached = cache.get(cache_key)
        except Exception as e:
            logger.warning('SessionFactsCvd history cache get failed: %s', e)
            cached = None
        if cached is not None:
            return Response({**_with_freshness(cached), '_source': 'cache-hit'})

        rows = list(
            SessionFactsBucket.objects
            .filter(
                session_facts__symbol=symbol,
                window=window,
                session_facts__session_date__range=(start_date, end_date),
            )
            .select_related('session_facts')
            .order_by('bucket_ts', 'pk')
        )

        by_date = {}
        for row in rows:
            by_date.setdefault(row.session_facts.session_date, []).append({
                'session_date': row.session_facts.session_date,
                'bucket_ts': row.bucket_ts,
                'buy_volume': int(row.buy_volume or 0),
                'sell_volume': int(row.sell_volume or 0),
                'market_buy_value': int(row.market_buy_value or 0),
                'market_sell_value': int(row.market_sell_value or 0),
                'market_buy_shares': int(row.market_buy_shares or 0),
                'market_sell_shares': int(row.market_sell_shares or 0),
                'market_delta_high': int(row.market_delta_high or 0),
                'market_delta_low': int(row.market_delta_low or 0),
                'has_intrabar_excursion': bool(row.has_intrabar_excursion),
                'auction_value': int(row.auction_value or 0),
                'trade_count': int(row.trade_count or 0),
                'cvd_source': row.cvd_source,
                'coverage_ratio': float(row.coverage_ratio or 0.0),
                'over_coverage_detected': bool(getattr(row, 'over_coverage_detected', False)),
                'buy_strength': row.buy_strength,
                'institutional_strength': row.institutional_strength,
                'pk': row.pk,
            })

        if not by_date:
            empty = _build_empty_cvd_payload(
                symbol, window, bucket_minutes, None,
                f'Không có dữ liệu CVD history cho {symbol} ở window {window}.',
                session_date=end_date, code='missing_cvd_buckets',
            )
            empty.update({
                'period': period,
                'history': True,
                'date_from': start_date.isoformat(),
                'date_to': end_date.isoformat(),
                'revision': revision,  # helper chung tra 0 cứng; day la revision that cua khoang
                'coverage_from': None,
            })
            empty['_source'] = 'no-data'
            return Response(empty)

        if self._metric == 'market':
            tick_dates = [
                d for d, b_list in by_date.items()
                if any(b.get('cvd_source') != 'whale_fallback_only' for b in b_list)
            ]
            if tick_dates:
                coverage_from = min(tick_dates)
                by_date = {d: b_list for d, b_list in by_date.items() if d >= coverage_from}
            else:
                coverage_from = min(by_date.keys())
        else:
            coverage_from = min(by_date.keys())

        # DailyPrice có date nhưng không có whale bucket ⇒ chỉ fill từ coverage_from trở đi
        # (giữ nguyên Rule 15: không bịa dải 0 giả trước ngày đầu tiên có dữ liệu thật).
        if window == '1D':
            for candle_day in _cvd_history_candle_dates(symbol, coverage_from, end_date):
                if candle_day < coverage_from or candle_day in by_date:
                    continue
                by_date[candle_day] = [{
                    'session_date': candle_day,
                    'bucket_ts': dj_timezone.localtime(
                        datetime.combine(candle_day, time.min, tzinfo=dt_timezone.utc)
                    ),
                    'buy_volume': 0,
                    'sell_volume': 0,
                    'market_buy_value': 0,
                    'market_sell_value': 0,
                    'market_buy_shares': 0,
                    'market_sell_shares': 0,
                    'market_delta_high': 0,
                    'market_delta_low': 0,
                    'has_intrabar_excursion': False,
                    'auction_value': 0,
                    'trade_count': 0,
                    'cvd_source': 'whale_fallback_only',
                    'coverage_ratio': 0.0,
                    'buy_strength': 0.0,
                    'institutional_strength': 0.0,
                    'pk': 0,
                }]

        buckets = []
        for day in sorted(by_date):
            buckets.extend(sorted(by_date[day], key=lambda b: (b['bucket_ts'], b['pk'])))
        if len(buckets) > _CVD_HISTORY_MAX_BUCKETS:
            buckets = buckets[-_CVD_HISTORY_MAX_BUCKETS:]

        # Invariant: cumulative = Σ delta; KHÔNG cộng dồn cumulative_cvd của từng session.
        from .cvd_analytics import running_by_anchor

        _deltas = [
            (bucket['market_buy_value'] - bucket['market_sell_value']) if self._metric == 'market'
            else (bucket['buy_volume'] - bucket['sell_volume'])
            for bucket in buckets
        ]
        cumulative = [float(x) for x in running_by_anchor(
            [b['bucket_ts'] for b in buckets], _deltas, self._anchor
        )]

        _analytics_rows = [{
            'bucket_ts': b['bucket_ts'],
            'delta': (
                int(b['market_buy_value']) - int(b['market_sell_value'])
                if self._metric == 'market'
                else int(b['buy_volume']) - int(b['sell_volume'])
            ),
            'cvd_source': b.get('cvd_source', 'whale_fallback_only'),
            'coverage_ratio': b.get('coverage_ratio', 0.0),
            'over_coverage_detected': bool(b.get('over_coverage_detected', False)),
        } for b in buckets]
        _analytics = _analytics_for_rows(symbol, window, _analytics_rows, metric=self._metric)

        latest_facts = (
            SessionFacts.objects
            .filter(symbol=symbol, session_date__range=(start_date, end_date))
            .order_by('-session_date', '-pk')
            .first()
        )
        data = {
            'symbol': symbol,
            'delta': sum(
                (b['market_buy_value'] - b['market_sell_value']) if self._metric == 'market'
                else (b['buy_volume'] - b['sell_volume']) for b in buckets
            ),
            'session_date': buckets[-1]['session_date'].isoformat(),
            'window': window,
            'bucket_minutes': bucket_minutes,
            'cvd_normalized': latest_facts.cvd_normalized if latest_facts else 0.0,
            'delta_strength_pct': _delta_strength_pct_from_facts(latest_facts) if latest_facts else 0.0,
            'whale_net_flow': latest_facts.whale_net_flow if latest_facts else 0,
            'unit': 'vnd',
            'metric': self._metric,
            'source': 'market_tick_aggregate' if self._metric == 'market' else 'whale_aggregate',
            # PLAN §64-68: history tinh TRUNG BINH tren cac ngay CO TICK, khong ke
            # ngay whale_fallback_only do chinh ta fill tu DailyPrice.
            'data_quality': _c1_data_quality(self._metric, _c1_history_source(buckets)),
            'cvd_source': _c1_history_source(buckets),
            'coverage_ratio': _c1_history_coverage(buckets),
            'revision': revision,
            'updated_at': dj_timezone.localtime(revision_dt).isoformat() if revision_dt is not None else None,
            'trade_count': sum(int(b.get('trade_count') or 0) for b in buckets) or None,
            'coverage_from': coverage_from.isoformat(),
            'cvd_series': [
                {
                    'bucket_ts': dj_timezone.localtime(b['bucket_ts']).isoformat(),
                    'cumulative_cvd': cum,
                    **(
                        compute_cvd_candle(
                            cum - (b['market_buy_value'] - b['market_sell_value']),
                            b['market_buy_value'] - b['market_sell_value'],
                            b['market_delta_high'], b['market_delta_low'],
                            b['has_intrabar_excursion'],
                        ) if self._metric == 'market' else {
                            'cvd_open': None, 'cvd_high': None, 'cvd_low': None,
                            'cvd_close': None, 'cvd_ohlc_exact': False,
                        }
                    ),
                    'buy_strength': b['buy_strength'],
                    'institutional_strength': b['institutional_strength'],
                    'buy_volume': b['market_buy_value'] if self._metric == 'market' else b['buy_volume'],
                    'sell_volume': b['market_sell_value'] if self._metric == 'market' else b['sell_volume'],
                    'buy_shares': b['market_buy_shares'] if self._metric == 'market' else None,
                    'sell_shares': b['market_sell_shares'] if self._metric == 'market' else None,
                    'auction_volume': b['auction_value'],
                    'delta': (
                        (b['market_buy_value'] - b['market_sell_value']) if self._metric == 'market'
                        else b['buy_volume'] - b['sell_volume']
                    ),
                    'trade_count': b['trade_count'] or None,
                    'cvd_source': b['cvd_source'],
                    'coverage_ratio': float(b.get('coverage_ratio') or 0.0),
                    'over_coverage_detected': bool(b.get('over_coverage_detected', False)),
                    'analytics_status': a['analytics_status'],
                    'absorption_signal': a['absorption_signal'],
                    'divergence_signal': a['divergence_signal'],
                    'bullish_divergence': a['bullish_divergence'],
                    'bearish_divergence': a['bearish_divergence'],
                    'divergence_score': a['divergence_score'],
                }
                for b, cum, a in zip(buckets, cumulative, _analytics)
            ],
            'bucket_count': len(buckets),
            'period': period,
            'history': True,
            'date_from': start_date.isoformat(),
            'date_to': end_date.isoformat(),
        }
        _dao, _fresh = _freshness_fields(revision_dt)
        data.update({'data_as_of': _dao, 'freshness_seconds': _fresh})
        try:
            cache.set(cache_key, data, timeout=_CVD_SERIES_CACHE_TTL)
        except Exception as e:
            logger.warning('SessionFactsCvd history cache set failed: %s', e)
        return Response({**data, '_source': 'db-read'})

    def get(self, request, symbol: str):
        from identity_access.permissions import require_pat_scopes_or_human_session
        from rest_framework.exceptions import ValidationError

        require_pat_scopes_or_human_session(request, 'market:read')

        symbol = symbol.strip().upper()
        if not symbol:
            raise ValidationError({'detail': 'Symbol không hợp lệ.', 'code': 'invalid_symbol'})

        raw_window = str(request.query_params.get('window', '15m')).strip()
        window_lc = raw_window.lower()
        _WINDOW_CANONICAL = {'5m': '5m', '15m': '15m', '30m': '30m', '1h': '1h', '4h': '4h', '1d': '1D'}
        if window_lc not in _WINDOW_CANONICAL:
            return Response({'code': 'UNSUPPORTED_WINDOW',
                             'detail': 'window chi nhan 5m | 15m | 30m | 1h | 4h | 1D.'},
                            status=status.HTTP_400_BAD_REQUEST)
        window = _WINDOW_CANONICAL[window_lc]
        bucket_minutes = _WINDOW_TO_BUCKET_MINUTES[window_lc]
        # S5 / Q9: default `whale` (bao ve caller cu), `market` la opt-in.
        raw_metric = str(request.query_params.get('metric') or 'whale').strip().lower()
        if raw_metric not in ('market', 'whale'):
            return Response(
                {'code': 'UNSUPPORTED_METRIC', 'detail': 'metric chi nhan market | whale.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        self._metric = raw_metric
        raw_anchor = str(request.query_params.get('anchor') or 'none').strip().lower()
        _anchors = {'none': 'none', '1d': '1D', '1w': '1W', '1m': '1M'}
        if raw_anchor not in _anchors:
            return Response(
                {'code': 'UNSUPPORTED_ANCHOR', 'detail': 'anchor chi nhan none | 1D | 1W | 1M.'},
                status=status.HTTP_400_BAD_REQUEST,
            )
        self._anchor = _anchors[raw_anchor]
        requested_trade_date = _parse_trade_date_param(request)

        # Multi-session history: 1D yêu cầu period hợp lệ (400 nếu sai), còn 5m..4h dùng khi period hợp lệ (giữ T-11).
        raw_period = str(request.query_params.get('period') or '').strip()
        if requested_trade_date is None and raw_period:
            period, days = _parse_cvd_history_period(raw_period)
            if window == '1D':
                if period is None:
                    return Response(
                        {'code': 'UNSUPPORTED_PERIOD',
                         'detail': 'period chỉ nhận 1M | 3M | 6M | 1Y | 10Y.'},
                        status=status.HTTP_400_BAD_REQUEST,
                    )
                return self._get_cvd_history(symbol, window, bucket_minutes, period, days)
            if period is not None:
                return self._get_cvd_history(symbol, window, bucket_minutes, period, days)

        # T-07: metadata cache TTL 15s — meta hit + series hit = 0 DB query.
        meta_key = _cvd_meta_cache_key(symbol, requested_trade_date)
        facts = None
        series_checked_revision = None
        try:
            meta = cache.get(meta_key)
        except Exception as e:
            logger.warning('SessionFactsCvd meta cache get failed: %s', e)
            meta = None
        meta_date = parse_date(str(meta['session_date'])) if isinstance(meta, dict) and meta.get('session_date') else None
        try:
            meta_revision = int(meta['revision']) if isinstance(meta, dict) and meta.get('revision') is not None else None
        except (TypeError, ValueError):
            meta_revision = None
        if meta_date is not None and meta_revision is not None:
            meta_cache_key = (
                f'core:cvd_series:v4:{symbol}:{meta_date}:'
                f'{bucket_minutes}:{self._metric}:{self._anchor}:{meta_revision}'
            )
            try:
                cached = cache.get(meta_cache_key)
            except Exception as e:
                logger.warning('SessionFactsCvd cache get failed: %s', e)
                cached = None
            series_checked_revision = meta_revision
            if cached is not None:
                return Response({**_with_freshness(cached), '_source': 'cache-hit'})
            facts = SessionFacts.objects.filter(symbol=symbol, session_date=meta_date).first()

        if facts is None:
            facts = _get_materialized_session_facts(symbol, trade_date=requested_trade_date)
        if facts is None:
            detail = (
                f'Không có dữ liệu SessionFacts cho {symbol} ở phiên {requested_trade_date.isoformat()}.'
                if requested_trade_date is not None
                else f'Không có dữ liệu SessionFacts cho {symbol}.'
            )
            empty_payload = _build_empty_cvd_payload(
                symbol, window, bucket_minutes, requested_trade_date, detail,
                session_date=requested_trade_date,
                code='missing_session_facts',
            )
            empty_payload['_source'] = 'no-data'
            return Response(empty_payload)

        # REV.2.1: version the cache key with the materialization timestamp so a
        # recomputed SessionFacts can never be served with a stale series/revision.
        revision = int(facts.computed_at.timestamp())
        try:
            cache.set(meta_key, {
                'session_date': facts.session_date.isoformat(),
                'revision': revision,
                'summary': {
                    'cvd_normalized': facts.cvd_normalized,
                    'whale_net_flow': facts.whale_net_flow,
                },
            }, timeout=_CVD_META_TTL)
        except Exception as e:
            logger.warning('SessionFactsCvd meta cache set failed: %s', e)
        cache_key = (
            f'core:cvd_series:v4:{symbol}:{facts.session_date}:'
            f'{bucket_minutes}:{self._metric}:{self._anchor}:{revision}'
        )

        cached = None
        if series_checked_revision != revision:
            try:
                cached = cache.get(cache_key)
            except Exception as e:
                logger.warning('SessionFactsCvd cache get failed: %s', e)
                cached = None

        if cached is not None:
            return Response({**_with_freshness(cached), '_source': 'cache-hit'})

        bucket_rows = _get_materialized_session_fact_buckets(facts, window)
        if not bucket_rows:
            detail = f'Không có dữ liệu CVD materialized cho {symbol} ở window {window}.'
            empty_payload = _build_empty_cvd_payload(
                symbol, window, bucket_minutes, requested_trade_date, detail,
                session_date=facts.session_date,
                code='missing_cvd_buckets',
            )
            empty_payload['_source'] = 'no-data'
            return Response(empty_payload)

        top_level_delta = sum(
            (
                int(row['market_buy_value']) - int(row['market_sell_value'])
                if self._metric == 'market'
                else int(row['buy_volume']) - int(row['sell_volume'])
            )
            for row in bucket_rows
        )
        # C2: tinh CVD candle tuần tự trong 1 session (open cua bucket sau = close bucket truoc).
        from .cvd_analytics import anchor_key

        _running = 0.0
        _current_anchor = None
        _series = []
        for bucket_row in bucket_rows:
            _seg = anchor_key(
                dj_timezone.localtime(bucket_row['bucket_ts']), self._anchor
            )
            if _seg != _current_anchor:
                _running = 0.0
                _current_anchor = _seg
            delta_market = int(bucket_row['market_buy_value']) - int(bucket_row['market_sell_value'])
            delta_whale = int(bucket_row['buy_volume']) - int(bucket_row['sell_volume'])
            delta = delta_market if self._metric == 'market' else delta_whale
            candle = (
                compute_cvd_candle(
                    _running, delta, bucket_row['market_delta_high'],
                    bucket_row['market_delta_low'], bucket_row['has_intrabar_excursion'],
                ) if self._metric == 'market' else {
                    'cvd_open': None, 'cvd_high': None, 'cvd_low': None,
                    'cvd_close': None, 'cvd_ohlc_exact': False,
                }
            )
            _running += delta
            _series.append({
                '_raw_ts': bucket_row['bucket_ts'],
                '_delta': delta,
                'bucket_ts': dj_timezone.localtime(bucket_row['bucket_ts']).isoformat(),
                'cumulative_cvd': round(_running, 2),
                **candle,
                'buy_strength': bucket_row['buy_strength'],
                'institutional_strength': bucket_row['institutional_strength'],
                'buy_volume': bucket_row['market_buy_value'] if self._metric == 'market' else bucket_row['buy_volume'],
                'sell_volume': bucket_row['market_sell_value'] if self._metric == 'market' else bucket_row['sell_volume'],
                'buy_shares': bucket_row['market_buy_shares'] if self._metric == 'market' else None,
                'sell_shares': bucket_row['market_sell_shares'] if self._metric == 'market' else None,
                'auction_volume': bucket_row['auction_value'],
                'delta': delta,
                'trade_count': bucket_row['trade_count'],
                'cvd_source': bucket_row['cvd_source'],
                'coverage_ratio': float(bucket_row.get('coverage_ratio') or 0.0),
                'over_coverage_detected': bool(bucket_row.get('over_coverage_detected', False)),
            })

        _analytics = _analytics_for_rows(symbol, window, [{
            'bucket_ts': r['_raw_ts'], 'delta': r['_delta'],
            'cvd_source': r['cvd_source'], 'coverage_ratio': r['coverage_ratio'],
            'over_coverage_detected': r['over_coverage_detected'],
        } for r in _series], metric=self._metric)
        for item, analytics in zip(_series, _analytics):
            item.pop('_raw_ts', None)
            item.pop('_delta', None)
            item.update({
                'analytics_status': analytics['analytics_status'],
                'absorption_signal': analytics['absorption_signal'],
                'divergence_signal': analytics['divergence_signal'],
                'bullish_divergence': analytics['bullish_divergence'],
                'bearish_divergence': analytics['bearish_divergence'],
                'divergence_score': analytics['divergence_score'],
            })

        data = {
            'symbol': symbol,
            'delta': top_level_delta,
            'session_date': facts.session_date.isoformat(),
            'window': window,
            'bucket_minutes': bucket_minutes,
            'cvd_normalized': facts.cvd_normalized,
            'delta_strength_pct': _delta_strength_pct_from_facts(facts),
            'whale_net_flow': facts.whale_net_flow,
            'unit': 'vnd',
            'metric': self._metric,
            'source': 'market_tick_aggregate' if self._metric == 'market' else 'whale_aggregate',
            # PLAN §69: single-session — moi bucket cung 1 phien chia se source/coverage.
            'cvd_source': bucket_rows[0].get('cvd_source', 'whale_fallback_only') if bucket_rows else 'whale_fallback_only',
            'coverage_ratio': float(bucket_rows[0].get('coverage_ratio') or 0.0) if bucket_rows else 0.0,
            'over_coverage_detected': bool(bucket_rows[0].get('over_coverage_detected', False)) if bucket_rows else False,
            'data_quality': _c1_data_quality(
                self._metric,
                bucket_rows[0].get('cvd_source', 'whale_fallback_only') if bucket_rows else 'whale_fallback_only',
            ),
            'revision': revision,
            'updated_at': dj_timezone.localtime(facts.computed_at).isoformat(),
            'trade_count': sum(int(b.get('trade_count') or 0) for b in bucket_rows) or None,
            'cvd_series': _series,
            'bucket_count': len(bucket_rows),
        }
        _dao, _fresh = _freshness_fields(facts.computed_at)
        data.update({'data_as_of': _dao, 'freshness_seconds': _fresh})

        try:
            cache.set(cache_key, data, timeout=_CVD_SERIES_CACHE_TTL)
        except Exception as e:
            logger.warning('SessionFactsCvd cache set failed: %s', e)

        return Response({**data, '_source': 'db-read'})

