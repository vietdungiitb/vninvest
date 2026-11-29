"""Slice: bỏ key `close` khỏi mọi payload giá (chỉ còn `adj_close`)."""
from datetime import date, datetime, time
from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase

from market_data.serializers import DailyPriceSerializer
from market_data.stock_mgmt_native_views import _serialize_price_point


class CloseKeyContractTests(SimpleTestCase):
    def _point(self):
        return _serialize_price_point(
            datetime.combine(date(2022, 1, 4), time.min),
            Decimal('43000'), Decimal('43500'), Decimal('42000'),
            Decimal('17940'), 1000,
            adj_close=Decimal('17940'), adj_factor=Decimal('1'),
            price_source='cafef', raw_close=Decimal('42750'),
        )

    def test_price_point_has_no_close_key(self):
        point = self._point()
        self.assertNotIn('close', point)
        self.assertEqual(point['adj_close'], Decimal('17940'))
        self.assertEqual(point['raw_close'], Decimal('42750'))

    def test_serializer_has_no_close_key(self):
        obj = SimpleNamespace(
            symbol='TPB', date=date(2022, 1, 4),
            open=Decimal('43000'), high=Decimal('43500'), low=Decimal('42000'),
            raw_close=Decimal('42750'), adj_close=Decimal('17940'),
            adj_factor=Decimal('1'), volume=1000, value=None, change_pct=None,
            source='cafef', is_adjusted=True, price_source='cafef',
            adj_basis='anchor_provider', base_as_of=None, adj_as_of=None,
            adj_version=1, created_at=None,
        )
        data = DailyPriceSerializer(obj).data
        self.assertNotIn('close', data)
        self.assertEqual(Decimal(str(data['adj_close'])), Decimal('17940'))
