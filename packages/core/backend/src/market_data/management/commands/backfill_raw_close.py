"""Slice B — backfill `raw_close` từ `CafefDailyPrice.close_raw`.

Ops command, không phải migration. Mặc định `--dry-run` (0 ghi).
Owner chốt: phần CafeF không phủ (15% của 53 mã) để NULL — không vá bằng close.
"""
from __future__ import annotations

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import OuterRef, Subquery

from market_data.management.commands.anchor_a_relabel import iter_keyset_batches
from market_data.models import CafefDailyPrice, DailyPrice

BACKUP_TABLE = 'market_data_rawclose_backup_20261129'


def build_raw_plan(rows):
    """Trả (updates, skipped_ids) — chỉ lấy raw từ CafeF, KHÔNG suy từ close."""
    updates, skipped = [], []
    for row in rows:
        raw = getattr(row, 'cafef_raw', None)
        if row.raw_close is not None or raw is None:
            skipped.append(row.id)
            continue
        row.raw_close = raw
        updates.append(row)
    return updates, skipped


def _table_exists(name: str) -> bool:
    with connection.cursor() as cur:
        cur.execute(
            'SELECT 1 FROM information_schema.tables '
            'WHERE table_name = %s AND table_schema = current_schema()',
            [name],
        )
        return cur.fetchone() is not None


def _backup_stats():
    """(row_count, sum_id, sum_close) để so checksum trước apply."""
    with connection.cursor() as cur:
        cur.execute(
            f'SELECT COUNT(*), COALESCE(SUM(id),0), COALESCE(SUM(close),0) '
            f'FROM {BACKUP_TABLE}'
        )
        return cur.fetchone()


def _target_stats(qs):
    from django.db.models import Sum
    # Slice D: cột `close` đã xoá — checksum dùng adj_close (giá hệ thống).
    agg = qs.aggregate(sum_id=Sum('id'), sum_close=Sum('adj_close'))
    return qs.count(), agg['sum_id'] or 0, agg['sum_close'] or 0


class Command(BaseCommand):
    help = 'Backfill DailyPrice.raw_close từ CafeF close_raw (có backup).'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--backup', action='store_true')
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--rollback-sql', action='store_true')
        parser.add_argument('--limit', type=int, default=0)

    def _target_qs(self):
        cafef = CafefDailyPrice.objects.filter(
            symbol=OuterRef('symbol'), date=OuterRef('date'),
        ).values('close_raw')[:1]
        return (
            DailyPrice.objects.filter(raw_close__isnull=True)
            .annotate(cafef_raw=Subquery(cafef))
            .filter(cafef_raw__isnull=False)
        )

    def handle(self, *args, **opts):
        qs = self._target_qs()
        if opts['rollback_sql']:
            self.stdout.write(
                f'UPDATE market_data_dailyprice d SET raw_close=b.raw_close '
                f'FROM {BACKUP_TABLE} b WHERE d.id=b.id;'
            )
            return

        if opts['backup']:
            if _table_exists(BACKUP_TABLE):
                raise CommandError(f'{BACKUP_TABLE} already exists — refuse to overwrite')
            with connection.cursor() as cur:
                cur.execute(
                    f'CREATE TABLE {BACKUP_TABLE} AS '
                    f'SELECT d.id, d.raw_close, d.adj_close AS close FROM market_data_dailyprice d '
                    f'WHERE d.raw_close IS NULL AND EXISTS ('
                    f'SELECT 1 FROM market_data_cafefdailyprice c '
                    f'WHERE c.symbol=d.symbol AND c.date=d.date'
                    f')'
                )
            self.stdout.write(self.style.SUCCESS(f'backup rows={_backup_stats()[0]}'))
            return

        if opts['apply']:
            if opts['limit']:
                raise CommandError('--limit chỉ dùng cho --dry-run')
            if not _table_exists(BACKUP_TABLE):
                raise CommandError(f'{BACKUP_TABLE} missing — refuse to apply')
            backed = _backup_stats()
            current = _target_stats(qs)
            if tuple(backed) != tuple(current):
                raise CommandError(
                    f'backup/checksum lệch: backup={backed} current={current}'
                )
            # Không guard theo "có raw_close" toàn bảng: writer slice A đã ghi
            # raw_close cho dòng T+0. Re-run an toàn vì qs chỉ lấy dòng NULL.
            applied = 0
            with transaction.atomic():
                for chunk in iter_keyset_batches(qs, batch=5000):
                    updates, _ = build_raw_plan(chunk)
                    if updates:
                        DailyPrice.objects.bulk_update(updates, ['raw_close'], batch_size=1000)
                        applied += len(updates)
            self.stdout.write(self.style.SUCCESS(f'applied rows={applied}'))
            return

        rows = list(qs[: opts['limit'] or 2000])
        updates, skips = build_raw_plan(rows)
        self.stdout.write(
            f'dry_run sample={len(rows)} would_update={len(updates)} '
            f'skip={len(skips)} backup_exists={_table_exists(BACKUP_TABLE)}'
        )
