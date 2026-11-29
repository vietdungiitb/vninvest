"""Slice D (2026-11-29) — backup cột `close` trước khi xoá (maintenance window).

Mặc định `--dry-run` (KHÔNG ghi). `--backup` tạo bảng backup. `--apply` khoá
bảng, so checksum (row_count + sum(id) + sum(close)), rồi DROP COLUMN.
`--rollback-sql` in lệnh khôi phục. Không có checksum khớp ⇒ HALT.
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction

SOURCE_TABLE = 'market_data_dailyprice'
BACKUP_TABLE = 'market_data_close_backup_final_20261129'
BACKUP_COLUMNS = (
    'id', 'close', 'adj_close', 'price_source', 'adj_basis', 'raw_close',
)


def _table_exists(name: str) -> bool:
    with connection.cursor() as cur:
        cur.execute(
            'SELECT 1 FROM information_schema.tables '
            'WHERE table_name = %s AND table_schema = current_schema()',
            [name],
        )
        return cur.fetchone() is not None


def _stats(table: str) -> tuple:
    """(row_count, sum(id), sum(close)) — checksum bắt buộc trước DROP."""
    with connection.cursor() as cur:
        cur.execute(
            f'SELECT COUNT(*), COALESCE(SUM(id),0), COALESCE(SUM(close),0) '
            f'FROM {table}'
        )
        return cur.fetchone()


class Command(BaseCommand):
    help = 'Backup/DROP cột DailyPrice.close có checksum + ACCESS EXCLUSIVE lock.'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--backup', action='store_true')
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--stats', action='store_true')
        parser.add_argument('--rollback-sql', action='store_true')

    def _print_stats(self, label: str, stats: tuple) -> None:
        row_count, sum_id, sum_close = stats
        self.stdout.write(
            f'{label}: row_count={row_count} sum(id)={sum_id} sum(close)={sum_close}'
        )

    def handle(self, *args, **opts):
        if opts['rollback_sql']:
            self.stdout.write(
                f'ALTER TABLE {SOURCE_TABLE} ADD COLUMN close numeric(18,2);'
            )
            self.stdout.write(
                f'UPDATE {SOURCE_TABLE} d SET close=b.close '
                f'FROM {BACKUP_TABLE} b WHERE d.id=b.id;'
            )
            return

        if opts['stats'] or (opts['dry_run'] and not (opts['backup'] or opts['apply'])):
            self._print_stats('source', _stats(SOURCE_TABLE))
            if _table_exists(BACKUP_TABLE):
                self._print_stats('backup', _stats(BACKUP_TABLE))
            else:
                self.stdout.write(f'backup: MISSING ({BACKUP_TABLE})')
            return

        if opts['backup']:
            if _table_exists(BACKUP_TABLE):
                raise CommandError(
                    f'{BACKUP_TABLE} already exists — refuse to overwrite'
                )
            with connection.cursor() as cur:
                cur.execute(
                    f'CREATE TABLE {BACKUP_TABLE} AS '
                    + ', '.join(f'd.{col}' for col in BACKUP_COLUMNS)
                    + f' FROM {SOURCE_TABLE} d'
                )
            self._print_stats('backup', _stats(BACKUP_TABLE))
            return

        if opts['apply']:
            if not _table_exists(BACKUP_TABLE):
                raise CommandError(
                    f'{BACKUP_TABLE} missing — refuse to DROP close'
                )
            with transaction.atomic():
                with connection.cursor() as cur:
                    # Giữ lock access-exclusive từ checksum tới DROP xong.
                    cur.execute(
                        f'LOCK TABLE {SOURCE_TABLE} IN ACCESS EXCLUSIVE MODE'
                    )
                    source_stats = _stats(SOURCE_TABLE)
                    backup_stats = _stats(BACKUP_TABLE)
                    self._print_stats('source', source_stats)
                    self._print_stats('backup', backup_stats)
                    if source_stats != backup_stats:
                        raise CommandError(
                            'backup count/sum mismatch — HALT, close NOT dropped'
                        )
                    cur.execute(f'ALTER TABLE {SOURCE_TABLE} DROP COLUMN close')
            self.stdout.write(self.style.SUCCESS(
                'DROP COLUMN close done. '
                'Đánh dấu migration RemoveField là applied bằng migrate --fake '
                'trước khi chạy lệnh khác.'
            ))
            return

        self.stdout.write(
            'Không có action — dùng một trong: '
            '--dry-run | --backup | --stats | --apply | --rollback-sql'
        )
