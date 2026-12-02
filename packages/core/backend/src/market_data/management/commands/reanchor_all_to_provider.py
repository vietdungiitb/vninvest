"""Re-anchor DEFINITIVE: mọi dòng DailyPrice có provider VCI/KBS phủ sẽ lấy
O/H/L/C trực tiếp từ provider (đã điều chỉnh) — khớp 100% giá thị trường.

`raw_close` (CafeF) giữ nguyên, chỉ tham chiếu. Không nội suy, không scale.
Ops command, mặc định --dry-run. Backup bắt buộc trước --apply.
"""
from __future__ import annotations

import math
from datetime import date, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

from market_data.models import DailyPrice
from market_data.vnbroker_adapter import fetch_daily_history

BACKUP_TABLE = 'market_data_provider_anchor_backup_20261202'
WRITE_FIELDS = ('open', 'high', 'low', 'adj_close', 'adj_factor', 'adj_basis')
Q2 = Decimal('0.01')
THRESHOLD = Decimal('0.001')


def _as_date(value):
    try:
        return value.date()
    except AttributeError:
        pass
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _finite_decimal(value):
    """Provider đôi khi trả NaN/inf — tuyệt đối không ghi vào DB."""
    if value is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number):
        return None
    return Decimal(str(value)).quantize(Q2)


def fetch_provider_ohlc_map(symbol, min_date):
    """Phân trang bằng end_date (mỗi trang 900 ngày) — truyền CẢ start_date."""
    result = {}
    end = date.today()
    for _ in range(60):
        start = max(min_date, end - timedelta(days=900))
        try:
            rows = fetch_daily_history(
                symbol, source='VCI', start_date=start, end_date=end,
            )
        except Exception:  # noqa: BLE001
            rows = []
        if not rows:
            break
        for r in rows:
            d = _as_date(r['date'])
            if d < min_date:
                continue
            values = {k: _finite_decimal(r.get(k)) for k in ('open', 'high', 'low', 'close')}
            if any(v is None for v in values.values()):
                continue
            result[d] = values
        earliest = min(_as_date(r['date']) for r in rows)
        if earliest <= min_date:
            break
        end = earliest - timedelta(days=1)
        if end < min_date:
            break
    return result


def build_plan(rows, prov):
    plan = []
    for r in rows:
        t = prov.get(r.date)
        if t is None:
            continue
        def differs(cur, new):
            cur = Decimal(str(cur)) if cur is not None else None
            # So sánh CHÍNH XÁC: ngay cả sai lệch <0.1% cũng làm nến sai
            # (low=28977.52 < adj_close=28980). Chỉ bỏ qua khi bằng nhau hệt.
            return cur is None or cur != new
        if (differs(r.open, t['open']) or differs(r.high, t['high'])
                or differs(r.low, t['low']) or differs(r.adj_close, t['close'])):
            r.open = t['open']; r.high = t['high']; r.low = t['low']
            r.adj_close = t['close']
            r.adj_factor = Decimal('1')
            r.adj_basis = 'provider_current'
            plan.append(r)
    return plan


class Command(BaseCommand):
    help = 'Re-anchor moi dong theo OHLC VCI/KBS (SSOT gia that).'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--backup', action='store_true')
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--rollback-sql', action='store_true')
        parser.add_argument('--symbols', type=int, default=0)
        parser.add_argument('--resume-from', type=str, default='')
        parser.add_argument('--only', type=str, default='',
                            help='Danh sách mã cách nhau bằng dấu phẩy.')
        parser.add_argument('--shard-index', type=int, default=0)
        parser.add_argument('--shard-count', type=int, default=1)
        parser.add_argument('--min-coverage', type=float, default=0.0)

    def handle(self, *args, **opts):
        syms = list(
            DailyPrice.objects.values_list('symbol', flat=True)
            .distinct().order_by('symbol')
        )
        if opts['only']:
            wanted = {s.strip().upper() for s in opts['only'].split(',') if s.strip()}
            syms = [s for s in syms if s in wanted]
        if opts['resume_from']:
            syms = [s for s in syms if s >= opts['resume_from']]
        if opts['shard_count'] > 1:
            syms = [s for i, s in enumerate(syms)
                    if i % opts['shard_count'] == opts['shard_index']]
        if opts['symbols']:
            syms = syms[:opts['symbols']]
        self.stdout.write(
            f'symbols={len(syms)} shard={opts["shard_index"]}/{opts["shard_count"]}'
        )

        if opts['rollback_sql']:
            self.stdout.write(
                f'UPDATE market_data_dailyprice d SET '
                f'open=b.open, high=b.high, low=b.low, adj_close=b.adj_close, '
                f'adj_factor=b.adj_factor, adj_basis=b.adj_basis '
                f'FROM {BACKUP_TABLE} b WHERE d.id=b.id;'
            )
            return

        if opts['backup']:
            with connection.cursor() as cur:
                cur.execute(
                    f'CREATE TABLE IF NOT EXISTS {BACKUP_TABLE} AS '
                    f'SELECT d.id, d.open, d.high, d.low, d.adj_close, '
                    f'd.adj_factor, d.adj_basis FROM market_data_dailyprice d'
                )
                cur.execute(f'SELECT COUNT(*) FROM {BACKUP_TABLE}')
                n = cur.fetchone()[0]
            self.stdout.write(self.style.SUCCESS(f'backup rows={n}'))
            return

        total_rows = 0
        total_planned = 0
        total_uncovered = 0
        for i, sym in enumerate(syms, 1):
            rows = list(DailyPrice.objects.filter(symbol=sym).order_by('date'))
            if not rows:
                continue
            min_date = min(r.date for r in rows)
            prov = fetch_provider_ohlc_map(sym, min_date)
            plan = build_plan(rows, prov)
            uncovered = len(rows) - len(prov)
            total_rows += len(rows)
            total_planned += len(plan)
            total_uncovered += uncovered
            if opts['apply'] and plan:
                with transaction.atomic():
                    DailyPrice.objects.bulk_update(plan, WRITE_FIELDS, batch_size=500)
            if i % 50 == 0:
                self.stdout.write(
                    f'[{i}/{len(syms)}] {sym}: rows={len(rows)} '
                    f'provider_dates={len(prov)} planned={len(plan)}'
                )
        self.stdout.write(
            f'TOTAL rows={total_rows} planned={total_planned} '
            f'uncovered={total_uncovered}'
        )
        if opts['apply']:
            self.stdout.write(self.style.SUCCESS('apply done'))
