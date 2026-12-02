"""S1 — rescale O/H/L cho dòng `cafef` có adj_factor != 1 (materialize basis).

Ops command, KHÔNG phải migration. Mặc định --dry-run (0 ghi).
Sau apply: open/high/low ở basis adjusted, adj_factor = 1, adj_close giữ nguyên.
Backup bắt buộc trước --apply.
"""
from __future__ import annotations

from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import F

from market_data.management.commands.anchor_a_relabel import iter_keyset_batches
from market_data.models import DailyPrice

BACKUP_TABLE = 'market_data_cafef_ohlc_backup_20261201'
WRITE_FIELDS = ('open', 'high', 'low', 'adj_factor')
EXPECTED_ROWS = 519979  # do staging 2026-12-02 (audit 2026-12-01 ghi 519978; +1 dòng mới)
Q2 = Decimal('0.01')


def target_qs():
    return DailyPrice.objects.filter(
        price_source='cafef',
    ).exclude(adj_factor__isnull=True).exclude(adj_factor=Decimal('1'))


def build_plan(rows):
    updates = []
    for row in rows:
        f = row.adj_factor
        if f is None or f == 1:
            continue
        fd = Decimal(str(f))
        row.open = (Decimal(str(row.open)) * fd).quantize(Q2)
        row.high = (Decimal(str(row.high)) * fd).quantize(Q2)
        row.low = (Decimal(str(row.low)) * fd).quantize(Q2)
        row.adj_factor = Decimal('1')
        updates.append(row)
    return updates


def _backup_exists():
    with connection.cursor() as cur:
        cur.execute(
            "SELECT 1 FROM information_schema.tables "
            "WHERE table_name = %s AND table_schema = current_schema()",
            [BACKUP_TABLE],
        )
        return cur.fetchone() is not None


def _backup_count():
    with connection.cursor() as cur:
        cur.execute(f'SELECT COUNT(*) FROM {BACKUP_TABLE}')
        return cur.fetchone()[0]


class Command(BaseCommand):
    help = 'S1: materialize O/H/L cho dòng cafef (adj_factor != 1).'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--backup', action='store_true')
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--rollback-sql', action='store_true')
        parser.add_argument('--limit', type=int, default=0)

    def handle(self, *args, **opts):
        qs = target_qs()
        total = qs.count()
        self.stdout.write(f'target_rows={total} (expected {EXPECTED_ROWS})')

        if opts['rollback_sql']:
            self.stdout.write(
                f'UPDATE market_data_dailyprice d SET '
                f'open=b.open, high=b.high, low=b.low, adj_factor=b.adj_factor '
                f'FROM {BACKUP_TABLE} b WHERE d.id=b.id;'
            )
            return

        if opts['backup']:
            if _backup_exists():
                raise CommandError(f'backup {BACKUP_TABLE} already exists')
            with connection.cursor() as cur:
                cur.execute(
                    f'CREATE TABLE {BACKUP_TABLE} AS '
                    f'SELECT d.id, d.open, d.high, d.low, d.adj_factor '
                    f'FROM market_data_dailyprice d '
                    f"WHERE d.price_source='cafef' AND d.adj_factor IS NOT NULL "
                    f'AND d.adj_factor <> 1'
                )
            self.stdout.write(self.style.SUCCESS(f'backup rows={_backup_count()}'))
            return

        if opts['apply']:
            if opts['limit']:
                raise CommandError('--limit chỉ dùng cho --dry-run, không cho --apply')
            if not _backup_exists():
                raise CommandError(f'backup {BACKUP_TABLE} missing')
            backed = _backup_count()
            if backed != EXPECTED_ROWS:
                raise CommandError(f'backup rows={backed} != expected {EXPECTED_ROWS}')
            if backed != total:
                raise CommandError(f'backup rows={backed} != target rows={total}')
            applied = 0
            with transaction.atomic():
                for chunk in iter_keyset_batches(qs, batch=5000):
                    updates = build_plan(chunk)
                    if not updates:
                        continue
                    DailyPrice.objects.bulk_update(updates, WRITE_FIELDS, batch_size=1000)
                    applied += len(updates)
            self.stdout.write(self.style.SUCCESS(f'applied rows={applied}'))
            return

        # dry-run
        sample = list(qs[:2000])
        updates = build_plan(sample)
        self.stdout.write(
            f'dry_run sample=2000 would_update={len(updates)} '
            f'backup_exists={_backup_exists()}'
        )
