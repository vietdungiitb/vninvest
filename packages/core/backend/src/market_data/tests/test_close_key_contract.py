"""Slice: bỏ key `close` khỏi mọi payload giá (chỉ còn `adj_close`)."""
from datetime import date, datetime, time
from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase

from market_data.serializers import DailyPriceSerializer
from market_data.stock_mgmt_native_views import (
    _adj_close_of,
    _ohlcv_bar_from_intraday,
    _serialize_price_point,
)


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
        # S4: BE là chủ sở hữu basis — payload chỉ có 1 key giá (adj_close).
        # FE không nhận adj_factor/raw_close nên không thể scale lại lần 2.
        self.assertNotIn('adj_factor', point)
        self.assertNotIn('raw_close', point)

    def test_adj_close_helper_supports_dict_rows(self):
        # history_rows là dict từ .values() — getattr trả None, phải dùng Mapping.
        self.assertEqual(_adj_close_of({'adj_close': Decimal('17940')}), Decimal('17940'))
        self.assertEqual(_adj_close_of(SimpleNamespace(adj_close=Decimal('17940'))),
                         Decimal('17940'))
        self.assertIsNone(_adj_close_of({'raw_close': Decimal('42750')}))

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

    def test_intraday_key_rename_preserves_value(self):
        """IntradayBar chỉ có `close`: đổi TÊN key, GIỮ NGUYÊN giá trị."""
        dt = datetime(2026, 11, 29, 9, 0)
        bar = SimpleNamespace(
            datetime=dt,
            open=Decimal('118000'), high=Decimal('119000'), low=Decimal('117500'),
            close=Decimal('118500'), volume=1000,
        )
        point = _serialize_price_point(
            dt, bar.open, bar.high, bar.low, bar.close, bar.volume,
        )
        self.assertNotIn('close', point)
        # Chênh 0: adj_close lấy đúng bar.close, KHÔNG suy từ nguồn khác.
        self.assertEqual(Decimal(str(point['adj_close'])), bar.close)

        ohlcv = _ohlcv_bar_from_intraday(bar)
        self.assertNotIn('close', ohlcv)
        self.assertEqual(Decimal(str(ohlcv['adj_close'])), bar.close)
