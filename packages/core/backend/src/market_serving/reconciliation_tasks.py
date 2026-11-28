"""Celery task: đối soát 6 bất biến cuối phiên 15:15 ICT (S6 / REQ-BE-M09)."""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from celery import shared_task

logger = logging.getLogger(__name__)


def _notify_soc(symbol: str, violations: list[dict]) -> None:
    """Hook cảnh báo SOC — thay bằng emitter thật khi có SOC alert channel."""
    logger.warning('SOC market-data reconciliation: symbol=%s violations=%s', symbol, violations)


def _build_payload(symbol: str, session_date: date) -> dict:
    """Doc du lieu da materialize de kiem tra — fail-closed neu thieu."""
    from django.utils import timezone

    from market_data.models import DailyPrice, GlobalSymbolCoverage, IntradayBar
    from market_serving.models import SessionFactsBucket
    from signal_intelligence.models import WhaleAlertCanonical

    day_start = timezone.make_aware(datetime.combine(session_date, datetime.min.time()))
    bars = list(IntradayBar.objects.filter(
        symbol=symbol, datetime__gte=day_start, datetime__lt=day_start + timedelta(days=1),
        timeframe='1H',
    ).values('close', 'volume'))
    whale_rows = list(WhaleAlertCanonical.objects.filter(
        symbol=symbol, session_date=session_date,
    ).values('side', 'executed_at', 'price', 'volume', 'matched_value'))
    buckets = list(SessionFactsBucket.objects.filter(
        symbol=symbol, session_date=session_date,
    ).values('market_buy_value', 'market_sell_value', 'whale_buy_value',
             'whale_sell_value', 'bucket_ts'))
    daily = DailyPrice.objects.filter(symbol=symbol, date=session_date).first()
    coverage = GlobalSymbolCoverage.objects.filter(registry__symbol=symbol).first()

    return {
        'bar_close': float(bars[0]['close']) if bars else 0.0,
        'bar_volume': sum(int(b['volume'] or 0) for b in bars),
        'market_buy': sum(int(b['market_buy_value'] or 0) for b in buckets),
        'market_sell': sum(int(b['market_sell_value'] or 0) for b in buckets),
        'whale_buy': sum(int(b['whale_buy_value'] or 0) for b in buckets),
        'whale_sell': sum(int(b['whale_sell_value'] or 0) for b in buckets),
        'daily_price_volume': int(daily.volume or 0) if daily else 0,
        'auction_aggressor_rows': [
            r['executed_at'] for r in whale_rows
            if r['side'] in ('buy', 'sell') and 14 <= r['executed_at'].hour <= 15
        ],
        'sell_ratios_5d': [],  # canary 5 phien — du lieu lich su, de trong neu thieu
        'matched_values': [
            (float(r['price']), int(r['volume']), int(r['matched_value'])) for r in whale_rows
        ],
        'coverage_from': (
            coverage.latest_available_at.date() if coverage and coverage.latest_available_at else None
        ),
        'first_bucket_dates': [b['bucket_ts'].date() for b in buckets],
    }


@shared_task(name='market_serving.reconcile_market_data_invariants')
def reconcile_market_data_invariants(symbol: str, session_date: str) -> dict:
    from market_serving.reconciliation import check_invariants

    day = date.fromisoformat(session_date)
    violations = check_invariants(_build_payload(symbol.upper(), day))
    data_quality = 'degraded' if violations else 'verified'
    result = {
        'symbol': symbol.upper(),
        'session_date': session_date,
        'data_quality': data_quality,
        'violations': len(violations),
        'detail': violations,
    }
    if violations:
        _notify_soc(symbol.upper(), violations)

    from market_data.models import GlobalSymbolCoverage
    coverage = GlobalSymbolCoverage.objects.filter(registry__symbol=symbol.upper()).first()
    if coverage:
        detail = dict(coverage.detail or {})
        detail['data_quality'] = data_quality
        detail['coverage_ratio'] = 0.0 if violations else 1.0
        coverage.detail = detail
        coverage.save(update_fields=['detail'])
    return result


@shared_task(name='market_serving.reconcile_market_data_invariants_daily')
def reconcile_market_data_invariants_daily() -> dict:
    """Beat 15:15 ICT — quet cac symbol active cua phien hien tai."""
    from django.utils import timezone

    from market_data.models import GlobalSymbolRegistry

    symbols = list(
        GlobalSymbolRegistry.objects.filter(is_active=True)
        .order_by().values_list('symbol', flat=True).distinct()
    )
    session_date = timezone.localdate().isoformat()
    results = [reconcile_market_data_invariants(s, session_date) for s in symbols]
    return {
        'session_date': session_date,
        'symbols': len(symbols),
        'degraded': sum(1 for r in results if r['data_quality'] == 'degraded'),
    }
