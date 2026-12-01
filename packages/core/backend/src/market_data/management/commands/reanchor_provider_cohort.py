"""S2 — re-anchor cohort `vnbroker_fallback|anchor_provider` theo giá VCI/KBS hiện tại.

Ops command, KHÔNG phải migration. Mặc định --dry-run (0 ghi).
Với mỗi symbol: lấy provider history (phân trang bằng end_date), tính
ratio = provider_close / adj_close theo từng ngày, ghi O/H/L/adj_close ×= ratio,
adj_factor=1, adj_basis='provider_current'. Ngày provider không phủ ⇒ giữ nguyên
+ đếm `uncovered` (không nội suy).
"""
from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from market_data.models import DailyPrice
from market_data.vnbroker_adapter import fetch_daily_history

BACKUP_TABLE = 'market_data_reanchor_backup_20261201'
WRITE_FIELDS = ('open', 'high', 'low', 'adj_close', 'adj_factor', 'adj_basis')
Q4 = Decimal('0.0001')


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
        except Exception:  # noqa: BLE001 - probe must not crash whole run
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


def target_symbols(limit=0, resume_from=None):
    qs = DailyPrice.objects.filter(
        price_source='vnbroker_fallback', adj_basis='anchor_provider',
    ).values_list('symbol', flat=True).distinct().order_by('symbol')
    syms = list(qs)
    if resume_from:
        syms = [s for s in syms if s >= resume_from]
    if limit:
        syms = syms[:limit]
    return syms


class Command(BaseCommand):
    help = 'S2: re-anchor cohort vnbroker_fallback|anchor_provider theo provider.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--backup', action='store_true')
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--rollback-sql', action='store_true')
        parser.add_argument('--symbols', type=int, default=0,
                            help='Giới hạn số symbol (0 = tất cả).')
        parser.add_argument('--resume-from', type=str, default='')
        parser.add_argument('--min-coverage', type=float, default=0.80)

    def handle(self, *args, **opts):
        syms = target_symbols(limit=opts['symbols'], resume_from=opts['resume_from'] or None)
        self.stdout.write(f'symbols={len(syms)}')

        if opts['rollback_sql']:
            self.stdout.write(
                f'UPDATE market_data_dailyprice d SET '
                f'open=b.open, high=b.high, low=b.low, adj_close=b.adj_close, '
                f'adj_factor=b.adj_factor, adj_basis=b.adj_basis '
                f'FROM {BACKUP_TABLE} b WHERE d.id=b.id;'
            )
            return

        if opts['backup']:
            # backup întreg cohort (chỉ 1 lần)
            with connection.cursor() as cur:
                cur.execute(
                    f'CREATE TABLE IF NOT EXISTS {BACKUP_TABLE} AS '
                    f'SELECT d.id, d.open, d.high, d.low, d.adj_close, '
                    f'd.adj_factor, d.adj_basis FROM market_data_dailyprice d '
                    f"WHERE d.price_source='vnbroker_fallback' "
                    f"AND d.adj_basis='anchor_provider'"
                )
            with connection.cursor() as cur:
                cur.execute(f'SELECT COUNT(*) FROM {BACKUP_TABLE}')
                n = cur.fetchone()[0]
            self.stdout.write(self.style.SUCCESS(f'backup rows={n}'))
            return

        total_rows = 0
        total_covered = 0
        total_uncovered = 0
        for sym in syms:
            qs = DailyPrice.objects.filter(
                symbol=sym, price_source='vnbroker_fallback', adj_basis='anchor_provider',
            )
            rows = list(qs.order_by('date'))
            if not rows:
                continue
            min_date = min(r.date for r in rows)
            prov = fetch_provider_close_map(sym, min_date)
            covered = 0
            uncovered = 0
            plan = []
            for r in rows:
                pc = prov.get(r.date)
                if pc is None or r.adj_close in (None, 0):
                    uncovered += 1
                    continue
                ratio = pc / Decimal(str(r.adj_close))
                r.open = (Decimal(str(r.open)) * ratio).quantize(Q4) if r.open is not None else r.open
                r.high = (Decimal(str(r.high)) * ratio).quantize(Q4) if r.high is not None else r.high
                r.low = (Decimal(str(r.low)) * ratio).quantize(Q4) if r.low is not None else r.low
                r.adj_close = (Decimal(str(r.adj_close)) * ratio).quantize(Q4)
                r.adj_factor = Decimal('1')
                r.adj_basis = 'provider_current'
                plan.append(r)
                covered += 1
            total_rows += len(rows)
            total_covered += covered
            total_uncovered += uncovered

            if opts['apply']:
                with transaction.atomic():
                    if plan:
                        DailyPrice.objects.bulk_update(plan, WRITE_FIELDS, batch_size=500)
            else:
                self.stdout.write(
                    f'{sym}: rows={len(rows)} covered={covered} uncovered={uncovered} '
                    f'provider_dates={len(prov)}'
                )

        cov_pct = (total_covered / total_rows * 100) if total_rows else 0
        self.stdout.write(
            f'TOTAL rows={total_rows} covered={total_covered} uncovered={total_uncovered} '
            f'coverage={cov_pct:.2f}%'
        )
        if opts['apply']:
            self.stdout.write(self.style.SUCCESS('apply done'))
        if cov_pct < opts['min_coverage'] * 100:
            raise CommandError(
                f'coverage {cov_pct:.2f}% < min {opts["min_coverage"]*100:.0f}%'
            )
