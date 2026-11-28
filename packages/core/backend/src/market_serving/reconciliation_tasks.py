"""Celery task: đối soát 6 bất biến cuối phiên 15:15 ICT (S6 / REQ-BE-M09)."""
from __future__ import annotations

import logging
from datetime import date, datetime, timedelta

from celery import shared_task
from django.db.models import Count, Sum

logger = logging.getLogger(__name__)


def _notify_soc(symbol: str, violations: list[dict]) -> None:
    """Phat SOC alert qua ops_audit.AuditEvent (resource_type='soc_alert')."""
    from ops_audit.models import AuditEvent

    AuditEvent.objects.create(
        actor_label='reconciliation',
        action=AuditEvent.ActionChoices.UPDATE,
        resource_type='soc_alert',
        resource_id=symbol,
        metadata={'source': 'market_data_reconciliation', 'violations': violations},
    )
    logger.warning('SOC market-data reconciliation: symbol=%s violations=%s', symbol, violations)


def _build_payload(symbol: str, session_date: date) -> dict:
    """Doc du lieu da materialize de kiem tra — fail-closed neu thieu."""
    from django.utils import timezone

    from market_data.models import DailyPrice, GlobalSymbolCoverage, IntradayBar
    from market_serving.models import SessionFactsBucket
    from market_serving.reconciliation import _atc_window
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
    # N1 (re-audit v2): I-2 phai so BAR va DAILY CUNG Mot ngay. Beat 15:15 chay
    # truoc writer DailyPrice 17:05, nen chon ngay gan nhat co CA HAI (bar+daily).
    paired_volume = 0
    paired_date = None
    for candidate in DailyPrice.objects.filter(
        symbol=symbol, date__lte=session_date
    ).order_by('-date').values_list('date', flat=True)[:5]:
        start = timezone.make_aware(datetime.combine(candidate, datetime.min.time()))
        volume = int(IntradayBar.objects.filter(
            symbol=symbol, timeframe='1H',
            datetime__gte=start, datetime__lt=start + timedelta(days=1),
        ).aggregate(total=Sum('volume'))['total'] or 0)
        if volume:
            paired_date, paired_volume = candidate, volume
            break
    daily = DailyPrice.objects.filter(symbol=symbol, date=paired_date).first() if paired_date else None
    coverage = GlobalSymbolCoverage.objects.filter(registry__symbol=symbol).first()

    # R3: tinh sell ratio cho 5 phien gan nhat co whale data.
    five_days = list(WhaleAlertCanonical.objects.filter(symbol=symbol, session_date__lte=session_date)
                     .order_by('-session_date').values_list('session_date', flat=True).distinct()[:5])
    sell_ratios = []
    for day in reversed(five_days):
        rows = WhaleAlertCanonical.objects.filter(
            symbol=symbol, session_date=day, side__in=('buy', 'sell')
        ).values('side').annotate(n=Count('pk'))
        counts = {r['side']: r['n'] for r in rows}
        total = counts.get('buy', 0) + counts.get('sell', 0)
        if total:
            sell_ratios.append(counts.get('sell', 0) / total)

    return {
        'bar_close': float(bars[0]['close']) if bars else 0.0,
        'bar_volume': sum(int(b['volume'] or 0) for b in bars),
        'market_buy': sum(int(b['market_buy_value'] or 0) for b in buckets),
        'market_sell': sum(int(b['market_sell_value'] or 0) for b in buckets),
        'whale_buy': sum(int(b['whale_buy_value'] or 0) for b in buckets),
        'whale_sell': sum(int(b['whale_sell_value'] or 0) for b in buckets),
        'bar_volume_daily': paired_volume,
        'daily_price_volume': int(daily.volume or 0) if daily else 0,
        # R1: dung cung helper ICT voi S4, khong loc theo gio UTC.
        'auction_aggressor_rows': [
            r['executed_at'] for r in whale_rows
            if r['side'] in ('buy', 'sell') and _atc_window(r['executed_at'])
        ],
        'sell_ratios_5d': sell_ratios,
        'matched_values': [
            (float(r['price']), int(r['volume']), int(r['matched_value'])) for r in whale_rows
        ],
        'coverage_from': (
            coverage.latest_available_at.date() if coverage and coverage.latest_available_at else None
        ),
        'first_bucket_dates': [b['bucket_ts'].date() for b in buckets],
        # R4: payload thieu du lieu khong duoc bao verified.
        'has_data': bool(bars or buckets or whale_rows),
    }


@shared_task(name='market_serving.reconcile_market_data_invariants')
def reconcile_market_data_invariants(symbol: str, session_date: str) -> dict:
    from market_serving.reconciliation import check_invariants

    day = date.fromisoformat(session_date)
    payload = _build_payload(symbol.upper(), day)
    violations = list(check_invariants(payload))
    # R4: khong co du lieu -> partial, KHONG verified (fail-closed).
    if not payload.get('has_data'):
        violations.append({'code': 'I-0', 'detail': 'no materialized data for symbol/date'})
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
