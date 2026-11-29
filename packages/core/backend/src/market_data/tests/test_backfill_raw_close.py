"""Slice B — backfill raw_close từ CafeF (Entry 706)."""
from datetime import date
from decimal import Decimal
from io import StringIO
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from market_data.management.commands.backfill_raw_close import (
    BACKUP_TABLE, build_raw_plan,
)

CMD = 'market_data.management.commands.backfill_raw_close'


def row(raw=None):
    return SimpleNamespace(id=1, raw_close=raw, cafef_raw=Decimal('24800.00'))


class RawBackfillTests(SimpleTestCase):
    def test_plan_uses_cafef_raw_only(self):
        item = row()
        already = SimpleNamespace(id=2, raw_close=Decimal('1'), cafef_raw=Decimal('24800'))
        updates, skips = build_raw_plan([item, already])
        self.assertEqual(len(updates), 1)
        self.assertEqual(updates[0].raw_close, Decimal('24800.00'))
        self.assertEqual(skips, [2])

    def test_plan_skips_missing_cafef_raw(self):
        item = row()
        item.cafef_raw = None
        self.assertEqual(build_raw_plan([item]), ([], [1]))

    def test_dry_run_never_writes(self):
        qs = MagicMock()
        qs.__getitem__.return_value = [row()]
        with patch(f'{CMD}.Command._target_qs', return_value=qs), \
             patch(f'{CMD}._table_exists', return_value=False), \
             patch(f'{CMD}.DailyPrice.objects.bulk_update') as bulk:
            out = StringIO()
            call_command('backfill_raw_close', stdout=out)
        bulk.assert_not_called()
        self.assertIn('dry_run', out.getvalue())
        self.assertEqual(BACKUP_TABLE, 'market_data_rawclose_backup_20261129')

    def test_apply_refuses_missing_backup(self):
        with patch(f'{CMD}._table_exists', return_value=False):
            with self.assertRaises(CommandError):
                out = StringIO()
                call_command('backfill_raw_close', '--apply', stdout=out)

    def test_backup_uses_same_set_as_target_queryset(self):
        fake_cursor = MagicMock()
        fake_conn = MagicMock()
        fake_conn.cursor.return_value.__enter__.return_value = fake_cursor
        fake_cursor.fetchone.return_value = (10,)
        with patch(f'{CMD}._table_exists', return_value=False), \
             patch(f'{CMD}.connection', fake_conn):
            out = StringIO()
            call_command('backfill_raw_close', '--backup', stdout=out)
        sql = ' '.join(str(call[0][0]) for call in fake_cursor.execute.call_args_list)
        self.assertIn('EXISTS', sql)
        self.assertIn('c.symbol=d.symbol AND c.date=d.date', sql)

    def test_apply_refuses_checksum_mismatch(self):
        with patch(f'{CMD}._table_exists', return_value=True), \
             patch(f'{CMD}._backup_stats', return_value=(1, 1, Decimal('1'))), \
             patch(f'{CMD}._target_stats', return_value=(2, 2, Decimal('2'))), \
             patch(f'{CMD}.Command._target_qs', return_value=MagicMock()):
            with self.assertRaises(CommandError):
                out = StringIO()
                call_command('backfill_raw_close', '--apply', stdout=out)

    def test_rollback_sql_uses_unqualified_set(self):
        out = StringIO()
        call_command('backfill_raw_close', '--rollback-sql', stdout=out)
        self.assertIn('SET raw_close=b.raw_close', out.getvalue())
        self.assertNotIn('SET d.raw_close', out.getvalue())
