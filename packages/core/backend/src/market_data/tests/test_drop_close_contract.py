"""Slice D contract — xoá close nhưng giữ payload key close = adj_close."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase

from market_data.models import DailyPrice
from market_data.serializers import DailyPriceSerializer
from market_data.pricing import effective_close, rebase_base_close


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

    def test_fallback_never_uses_removed_close(self):
        row = {'adj_close': Decimal('17940'), 'raw_close': None}
        self.assertEqual(effective_close(row), Decimal('17940'))
        self.assertEqual(rebase_base_close(row), Decimal('17940'))
