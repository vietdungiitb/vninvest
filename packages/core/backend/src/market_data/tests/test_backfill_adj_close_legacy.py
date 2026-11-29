"""TDD cho lệnh backfill adj_close của dòng vnbroker_legacy (2026-11-29)."""
from datetime import date, datetime, timezone
from decimal import Decimal
from io import StringIO
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from market_data.cafef.integrity import TOLERANCE, _diff_ratio, audit_rows
from market_data.management.commands.backfill_adj_close_legacy import (
    BACKUP_TABLE, LEGACY_BASIS, TARGET_SOURCE,
    build_backfill_plan, classify_symbol, halts, provider_control_ok,
)
from market_data.pricing import PRICE_AUDIT_VALUE_FIELDS


def row(adj_close=None, close=Decimal('100'), adj_version=3):
    return SimpleNamespace(
        id=1, symbol='AST', date=date(2018, 1, 4),
        close=close, adj_close=adj_close, adj_factor=None,
        is_adjusted=False, adj_as_of=None, adj_version=adj_version,
        adj_basis='', price_source=TARGET_SOURCE,
    )


class BackfillContractTests(SimpleTestCase):
    def test_plan_relabels_only_missing_adj_close(self):
        stamp = datetime(2026, 11, 29, tzinfo=timezone.utc)
        target = row()
        already = row(adj_close=Decimal('99'))
        updates, skips = build_backfill_plan([target, already], stamp)
        self.assertEqual(len(updates), 1)
        self.assertEqual(skips, [already.id])
        self.assertEqual(updates[0].adj_close, Decimal('100'))
        self.assertEqual(updates[0].adj_factor, Decimal('1'))
        self.assertTrue(updates[0].is_adjusted)
        self.assertEqual(updates[0].adj_as_of, stamp)
        self.assertEqual(updates[0].adj_version, 4)
        self.assertEqual(updates[0].adj_basis, LEGACY_BASIS)
        # close/price_source phải giữ nguyên để rollback và truy vết
        self.assertEqual(updates[0].close, Decimal('100'))
        self.assertEqual(updates[0].price_source, TARGET_SOURCE)

    def test_plan_skips_null_close(self):
        updates, skips = build_backfill_plan([row(close=None)], datetime.now(timezone.utc))
        self.assertEqual(updates, [])
        self.assertEqual(len(skips), 1)

    def test_halt_thresholds_are_exact(self):
        # artifact: provider trả 30/30 ngày, 1/10 mã trượt ⇒ KHÔNG halt
        self.assertFalse(halts(matched=30, sampled=30, skipped=1, checked=10))
        # 29/30 ngày có provider vẫn là 96,7% ⇒ KHÔNG halt
        self.assertFalse(halts(matched=29, sampled=30, skipped=1, checked=10))
        self.assertTrue(halts(matched=26, sampled=30, skipped=1, checked=10))
        self.assertTrue(halts(matched=30, sampled=30, skipped=2, checked=10))

    def test_provider_control_distinguishes_raw_from_adjusted(self):
        self.assertTrue(provider_control_ok(Decimal('53200'), Decimal('38060')))
        self.assertFalse(provider_control_ok(Decimal('38060'), Decimal('38060')))

    def test_classify_symbol_flags_mismatch_and_provider_error(self):
        dates = [date(2018, 1, 4), date(2018, 1, 5)]
        closes = {date(2018, 1, 4): Decimal('100'), date(2018, 1, 5): Decimal('200')}
        ok_fetcher = lambda d: closes[d]
        self.assertEqual(classify_symbol(dates, closes, ok_fetcher), (2, 2, False))

        bad_fetcher = lambda d: Decimal('999') if d == dates[0] else closes[d]
        self.assertEqual(classify_symbol(dates, closes, bad_fetcher), (2, 1, True))

        empty_fetcher = lambda d: None
        self.assertEqual(classify_symbol(dates, closes, empty_fetcher), (0, 0, True))


class IntegrityCompatibilityTests(SimpleTestCase):
    def test_audit_fields_include_basis(self):
        self.assertIn('adj_basis', PRICE_AUDIT_VALUE_FIELDS)
        self.assertEqual(BACKUP_TABLE, 'market_data_adjclose_legacy_backup_20261129')

    def test_relabel_basis_is_exempt_but_other_basis_still_flagged(self):
        common = {
            'symbol': 'AST', 'date': date(2018, 1, 4),
            'price_source': 'vnbroker_legacy', 'close': Decimal('100'),
            'adj_close': Decimal('100'), 'adj_factor': Decimal('1'),
        }
        exempt = audit_rows([{**common, 'adj_basis': LEGACY_BASIS}])
        self.assertEqual(exempt['counts']['residual_adjusted_legacy'], 0)

        other = audit_rows([{**common, 'adj_basis': 'unknown_basis'}])
        self.assertEqual(other['counts']['residual_adjusted_legacy'], 1)

    def test_mixed_basis_exemption_is_basis_specific(self):
        base = {'symbol': 'AST', 'adj_factor': Decimal('1'), 'close': Decimal('100')}
        rows = [
            {**base, 'price_source': 'cafef', 'adj_close': Decimal('100'), 'adj_basis': ''},
            {**base, 'price_source': 'vnbroker_legacy', 'adj_close': Decimal('100'),
             'adj_basis': LEGACY_BASIS},
        ]
        self.assertEqual(audit_rows(rows)['counts']['mixed_basis_symbol'], 0)
        rows[1] = {**rows[1], 'adj_basis': 'other'}
        self.assertEqual(audit_rows(rows)['counts']['mixed_basis_symbol'], 1)

    def test_tolerance_helper_is_reused_not_redefined(self):
        self.assertEqual(TOLERANCE, Decimal('0.005'))
        self.assertAlmostEqual(float(_diff_ratio(Decimal('100'), Decimal('101'))), 0.01, delta=0.001)


CMD = 'market_data.management.commands.backfill_adj_close_legacy'


class BackfillHandleTests(SimpleTestCase):
    def _call(self, *args):
        out = StringIO()
        call_command('backfill_adj_close_legacy', *args, stdout=out)
        return out.getvalue()

    def test_dry_run_never_writes(self):
        qs = MagicMock()
        qs.__getitem__.return_value = [row(close=Decimal('100'))]
        with patch(f'{CMD}.Command._target_qs', return_value=qs), \
             patch(f'{CMD}._table_exists', return_value=False), \
             patch(f'{CMD}.DailyPrice.objects.bulk_update') as bulk:
            text = self._call()
        bulk.assert_not_called()
        self.assertIn('dry_run', text)
        self.assertIn('would_update=1', text)

    def test_backup_refuses_overwrite(self):
        with patch(f'{CMD}._table_exists', return_value=True):
            with self.assertRaises(CommandError):
                self._call('--backup')

    def test_apply_refuses_missing_backup(self):
        with patch(f'{CMD}._table_exists', return_value=False):
            with self.assertRaises(CommandError):
                self._call('--apply')

    def test_apply_refuses_checksum_mismatch(self):
        fake_daily = MagicMock()
        fake_daily.objects.filter.return_value.exists.return_value = False
        with patch(f'{CMD}._table_exists', return_value=True), \
             patch(f'{CMD}._backup_stats', return_value=(1, 1, Decimal('1'))), \
             patch(f'{CMD}._target_stats', return_value=(2, 2, Decimal('2'))), \
             patch(f'{CMD}.DailyPrice', fake_daily):
            with self.assertRaises(CommandError):
                self._call('--apply')

    def test_apply_halts_when_provider_verification_fails(self):
        fake_daily = MagicMock()
        fake_daily.objects.filter.return_value.exists.return_value = False
        with patch(f'{CMD}._table_exists', return_value=True), \
             patch(f'{CMD}._backup_stats', return_value=(1, 1, Decimal('100'))), \
             patch(f'{CMD}._target_stats', return_value=(1, 1, Decimal('100'))), \
             patch(f'{CMD}.Command._control', return_value=True), \
             patch(f'{CMD}.Command._run_verification',
                   return_value=(26, 30, 1, 10, ['SMA'])), \
             patch(f'{CMD}.DailyPrice', fake_daily), \
             patch(f'{CMD}.DailyPrice.objects.bulk_update') as bulk:
            with self.assertRaises(CommandError):
                self._call('--apply')
        bulk.assert_not_called()

    def test_rollback_sql_uses_unqualified_set_columns(self):
        text = self._call('--rollback-sql')
        self.assertIn('SET adj_close=b.adj_close', text)
        self.assertNotIn('SET d.adj_close', text)

    def test_apply_writes_only_eligible_rows(self):
        fake_daily = MagicMock()
        fake_daily.objects.filter.return_value.exists.return_value = False
        target = row()
        with patch(f'{CMD}._table_exists', return_value=True), \
             patch(f'{CMD}._backup_stats', return_value=(1, 1, Decimal('100'))), \
             patch(f'{CMD}._target_stats', return_value=(1, 1, Decimal('100'))), \
             patch(f'{CMD}.Command._control', return_value=True), \
             patch(f'{CMD}.Command._run_verification',
                   return_value=(30, 30, 0, 10, [])), \
             patch(f'{CMD}.iter_keyset_batches', return_value=[[target]]), \
             patch(f'{CMD}.DailyPrice', fake_daily), \
             patch(f'{CMD}.transaction.atomic', MagicMock()):
            text = self._call('--apply')
        self.assertIn('applied rows=1', text)
        fake_daily.objects.bulk_update.assert_called_once()
