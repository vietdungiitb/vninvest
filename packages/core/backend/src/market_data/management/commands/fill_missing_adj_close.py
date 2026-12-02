"""S3 — lấp adj_close còn thiếu cho dòng vnbroker (O/H/L đã adjusted).

Ops command, KHÔNG phải migration. Mặc định --dry-run (0 ghi).
Chỉ xử lý dòng có price_source thuộc vnbroker_* và adj_close IS NULL.
unmapped_cafef giữ NULL (không có basis adjusted) — không bịa giá.
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from market_data.models import DailyPrice
from market_data.vnbroker_adapter import fetch_daily_history


def _as_date(value):
    if hasattr(value, 'date') and not isinstance(value, date):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def fetch_provider_close_map(symbol, min_date):
    result = {}
    end = date.today()
    guard = 0
    while guard < 50:
        guard += 1
        start = max(min_date, end - timedelta(days=900))
        try:
            rows = fetch_daily_history(symbol, source='VCI', start_date=start, end_date=end)
        except Exception:  # noqa: BLE001
            rows = []
        if not rows:
            break
        for r in rows:
            d = _as_date(r['date'])
            if d >= min_date and r.get('close') is not None:
                result[d] = Decimal(str(r['close']))
        earliest = min(_as_date(r['date']) for r in rows)
        if earliest <= min_date:
            break
        end = earliest - timedelta(days=1)
        if end < min_date:
            break
    return result


class Command(BaseCommand):
    help = 'S3: lấp adj_close còn thiếu cho dòng vnbroker.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--symbols', type=int, default=0)

    def handle(self, *args, **opts):
        qs = DailyPrice.objects.filter(
            adj_close__isnull=True,
            price_source__in=('vnbroker_legacy', 'vnbroker_fallback'),
        )
        syms = list(qs.values_list('symbol', flat=True).distinct().order_by('symbol'))
        if opts['symbols']:
            syms = syms[:opts['symbols']]
        self.stdout.write(f'symbols={len(syms)}')

        total = 0
        filled = 0
        for sym in syms:
            rows = list(DailyPrice.objects.filter(
                symbol=sym, adj_close__isnull=True,
                price_source__in=('vnbroker_legacy', 'vnbroker_fallback'),
            ).order_by('date'))
            if not rows:
                continue
            min_date = min(r.date for r in rows)
            prov = fetch_provider_close_map(sym, min_date)
            plan = []
            for r in rows:
                pc = prov.get(r.date)
                if pc is None:
                    continue
                r.adj_close = pc
                r.adj_factor = Decimal('1')
                r.adj_basis = 'provider_current'
                plan.append(r)
                filled += 1
            total += len(rows)
            if opts['apply'] and plan:
                with transaction.atomic():
                    DailyPrice.objects.bulk_update(plan, ('adj_close', 'adj_factor', 'adj_basis'), batch_size=500)
            self.stdout.write(f'{sym}: rows={len(rows)} filled={len(plan)}')

        self.stdout.write(f'TOTAL rows={total} filled={filled}')
        if opts['apply']:
            self.stdout.write(self.style.SUCCESS('apply done'))
