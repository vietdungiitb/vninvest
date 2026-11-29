"""M6b R1 — dòng unmapped_cafef phải bị LOẠI khỏi cửa sổ adjusted (TDD)."""
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from market_data.pricing import effective_close, effective_ohlc


def row(source='unmapped_cafef'):
    return SimpleNamespace(
        date=date(2022, 1, 4), open=Decimal('43000'), high=Decimal('43500'),
        low=Decimal('42000'), close=Decimal('42750'), raw_close=None,
        adj_close=None, adj_factor=None, price_source=source,
    )


class M6bPricingSkipTests(SimpleTestCase):
    @patch.dict('os.environ', {'PRICE_ADJUSTED_DISPLAY': 'true'})
    def test_unmapped_row_is_skipped_when_enabled(self):
        self.assertIsNone(effective_close(row()))
        self.assertIsNone(effective_ohlc(row()))

    @patch.dict('os.environ', {'PRICE_ADJUSTED_DISPLAY': 'true'})
    def test_legacy_row_without_adj_or_raw_is_skipped(self):
        r = row('vnbroker_legacy')
        self.assertIsNone(effective_close(r))
        self.assertIsNone(effective_ohlc(r))

    @patch.dict('os.environ', {'PRICE_ADJUSTED_DISPLAY': 'true'})
    def test_any_source_with_adjustment_uses_adj_close(self):
        """F1: sau Anchor A nguồn là vnbroker_fallback, không còn 'cafef'."""
        r = row('vnbroker_fallback')
        r.adj_close = Decimal('17940')
        r.adj_factor = Decimal('0.4196491228')
        self.assertEqual(effective_close(r), Decimal('17940'))
        self.assertEqual(effective_ohlc(r)[3], Decimal('17940'))

    @patch.dict('os.environ', {'PRICE_ADJUSTED_DISPLAY': 'false'})
    def test_unmapped_row_without_adj_or_raw_is_skipped_even_when_flag_off(self):
        self.assertIsNone(effective_close(row()))

    def test_adj_close_is_ssot_even_when_flag_off(self):
        r = row('vnbroker_legacy')
        r.adj_close = Decimal('17940')
        r.adj_factor = None  # Slice D: suy từ adj_close/raw_close, fallback adj_close
        self.assertEqual(effective_close(r), Decimal('17940'))
        self.assertEqual(effective_ohlc(r)[3], Decimal('17940'))
        # Không còn cột close và cũng không có raw_close ⇒ factor=1 (fallback
        # adj_close) — giữ O/H/L raw, close vẫn là adj_close (SSOT).
        self.assertEqual(effective_ohlc(r)[0], Decimal('43000'))

    def test_no_close_no_adj_returns_none_instead_of_raising(self):
        r = row('vnbroker_legacy')
        r.close = None
        self.assertIsNone(effective_close(r))
        self.assertIsNone(effective_ohlc(r))

    def test_dict_values_row_is_supported(self):
        r = {'price_source': 'vnbroker_fallback', 'open': Decimal('10'),
             'high': Decimal('12'), 'low': Decimal('9'), 'close': Decimal('11'),
             'adj_close': Decimal('5.5'), 'adj_factor': Decimal('0.5')}
        self.assertEqual(effective_close(r), Decimal('5.5'))
        self.assertEqual(effective_ohlc(r)[3], Decimal('5.5'))
        self.assertEqual(effective_ohlc(r)[1], Decimal('6'))
