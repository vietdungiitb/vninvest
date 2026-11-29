"""Slice D contract — xoá close nhưng giữ payload key close = adj_close."""
import importlib
import os
from datetime import date
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from market_data.cafef.integrity import audit_rows
from market_data.corporate_actions.adjustment import apply_adjustments
from market_data.models import DailyPrice
from market_data.pricing import effective_close, rebase_base_close
from market_data.serializers import DailyPriceSerializer


class DropCloseContractTests(SimpleTestCase):
    def test_model_no_longer_has_close_field(self):
        names = {f.name for f in DailyPrice._meta.fields}
        self.assertNotIn('close', names)
        self.assertIn('raw_close', names)
        self.assertIn('adj_close', names)

    def test_serializer_keeps_close_key_from_adj_close(self):
        obj = SimpleNamespace(
            symbol='TPB', date=date(2022, 1, 4),
            open=Decimal('43000'), high=Decimal('43500'), low=Decimal('42000'),
            close=None, raw_close=Decimal('42750'),
            adj_close=Decimal('17940'), adj_factor=Decimal('1'),
            volume=1000, value=None, change_pct=None, source='cafef',
            is_adjusted=True, price_source='cafef', adj_basis='anchor_provider',
        )
        data = DailyPriceSerializer(obj).data
        self.assertIn('close', data)
        self.assertEqual(Decimal(str(data['close'])), Decimal('17940'))

    def test_legacy_close_kwarg_maps_to_raw_close(self):
        # ~20 file test DB vẫn tạo DailyPrice(close=...) — property giữ chúng chạy
        # mà không khôi phục cột close (KHÔNG query được qua ORM).
        obj = DailyPrice(symbol='X', date=date(2024, 1, 1), close=Decimal('100'), volume=1)
        self.assertEqual(obj.raw_close, Decimal('100'))
        self.assertEqual(obj.close, Decimal('100'))
        self.assertNotIn('close', {f.name for f in DailyPrice._meta.fields})

    def test_fallback_never_uses_removed_close(self):
        row = {'adj_close': Decimal('17940'), 'raw_close': None}
        self.assertEqual(effective_close(row), Decimal('17940'))
        self.assertEqual(rebase_base_close(row), Decimal('17940'))

    def test_rebase_base_close_is_adjusted_not_raw(self):
        row = {'adj_close': Decimal('17940'), 'raw_close': Decimal('42750')}
        # Base hệ số = adj_close (đã adjusted tới base_as_of), KHÔNG phải raw.
        self.assertEqual(rebase_base_close(row), Decimal('17940'))

    def test_reference_price_uses_effective_close(self):
        from market_serving.session_facts_engine import _ref_close

        row = SimpleNamespace(
            raw_close=Decimal('42750'), adj_close=Decimal('17940'),
            price_source='cafef',
        )
        # ref = 17940 (adjusted), KHÔNG phải raw 42750.
        self.assertEqual(_ref_close(row), 17940.0)

    def test_ceiling_floor_follow_adjusted(self):
        from market_serving.session_facts_engine import _ref_close
        from market_serving.vnbroker_materializer import (
            _round_ceiling_price, _round_floor_price,
        )

        row = SimpleNamespace(
            raw_close=Decimal('42750'), adj_close=Decimal('17940'),
            price_source='cafef',
        )
        ref = Decimal(str(_ref_close(row)))
        ceiling = _round_ceiling_price(ref * Decimal('1.07'))
        floor = _round_floor_price(ref * Decimal('0.93'))
        raw_ref = Decimal('42750')
        self.assertEqual(ref, Decimal('17940'))
        # Trần/sàn theo adjusted KHÁC trần/sàn tính từ raw — chứng minh không
        # còn nhảy basis 42750 vs 17940.
        self.assertNotEqual(ceiling, _round_ceiling_price(raw_ref * Decimal('1.07')))
        self.assertNotEqual(floor, _round_floor_price(raw_ref * Decimal('0.93')))

    @patch.dict(os.environ, {'PRICE_ADJUSTMENT_WRITES_ENABLED': '1'})
    def test_apply_adjustments_idempotent_with_vintage(self):
        factor = SimpleNamespace(
            ex_date=date(2024, 9, 24), status='computed',
            factor_total=Decimal('0.9900000000'),
        )
        price = SimpleNamespace(
            date=date(2024, 9, 23), base_as_of=None,
            adj_close=Decimal('100000'), is_adjusted=False,
            adj_basis='self_computed', save=MagicMock(),
        )
        factor_qs = MagicMock()
        factor_qs.order_by.return_value = [factor]
        price_qs = MagicMock()
        price_qs.order_by.return_value = [price]

        with patch(
            'market_data.corporate_actions.adjustment.AdjFactor.objects.filter',
            return_value=factor_qs,
        ), patch(
            'market_data.corporate_actions.adjustment.DailyPrice.objects.filter',
            return_value=price_qs,
        ):
            self.assertEqual(apply_adjustments('TPB'), 1)
            self.assertEqual(price.save.call_count, 1)
            self.assertEqual(price.base_as_of, date(2024, 9, 24))
            # Lần 2: vintage đã phản ánh sự kiện ⇒ 0 UPDATE, KHÔNG double-adjust.
            self.assertEqual(apply_adjustments('TPB'), 0)
            self.assertEqual(price.save.call_count, 1)
            self.assertEqual(price.adj_close, Decimal('99000.00'))

    def test_integrity_skips_factor_without_base(self):
        row = {
            'symbol': 'TPB', 'date': date(2022, 1, 4),
            'price_source': 'cafef', 'adj_basis': 'anchor_provider',
            'raw_close': None, 'adj_close': Decimal('17940'),
            'adj_factor': Decimal('0.5'),
        }
        # Không có raw/close ⇒ không có base độc lập ⇒ KHÔNG mark mismatch.
        report = audit_rows([row])
        self.assertNotIn('factor_close_mismatch', report['violations'])

        # Có raw + factor sai ⇒ VẪN mark (không mất khả năng phát hiện).
        with_base = dict(row, raw_close=Decimal('42750'))
        report = audit_rows([with_base])
        self.assertIn('factor_close_mismatch', report['violations'])

    def test_writer_update_fields_and_integrity_key_have_no_close(self):
        tasks = Path(__file__).resolve().parents[2] / 'data_ingest' / 'tasks.py'
        text = tasks.read_text(encoding='utf-8')
        self.assertIn("'open', 'high', 'low', 'raw_close', 'volume', 'source'", text)
        self.assertIn("'raw_close': getattr(row, 'raw_close', None)", text)

    def test_migration_guard_refuses_drop_without_matching_backup(self):
        mod = importlib.import_module('market_data.migrations.0019_remove_dailyprice_close')
        conn = MagicMock()
        conn.introspection.table_names.return_value = ['market_data_dailyprice']
        cur = MagicMock()
        cur.fetchone.side_effect = [(10,), (9,)]
        conn.cursor.return_value.__enter__.return_value = cur
        editor = MagicMock(connection=conn)
        with self.assertRaises(RuntimeError):
            mod._guard_backup_before_drop(None, editor)
