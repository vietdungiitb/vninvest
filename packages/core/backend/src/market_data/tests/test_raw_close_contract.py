"""Slice A — raw_close + fail-closed fallback (Option 2, Entry 706)."""
from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase

from market_data.pricing import (
    DAILY_PRICE_VALUE_FIELDS, PRICE_AUDIT_VALUE_FIELDS,
    effective_close, effective_ohlc, rebase_base_close,
)


def daily(**overrides):
    row = {
        'symbol': 'SMA', 'date': date(2010, 10, 19),
        'price_source': 'vnbroker_legacy',
        'open': Decimal('5900'), 'high': Decimal('6000'), 'low': Decimal('5800'),
        'close': Decimal('5995.23'),
        'raw_close': None, 'adj_close': None, 'adj_factor': None,
    }
    row.update(overrides)
    return row


class RawCloseContractTests(SimpleTestCase):
    def test_field_lists_include_raw_close(self):
        self.assertIn('raw_close', DAILY_PRICE_VALUE_FIELDS)
        self.assertIn('raw_close', PRICE_AUDIT_VALUE_FIELDS)

    def test_effective_close_returns_none_when_both_missing(self):
        # Option 2: 53 mã không có adj cũng không có raw ⇒ bỏ dòng, KHÔNG dùng close
        self.assertIsNone(effective_close(daily()))

    def test_effective_close_uses_raw_close_when_adj_missing(self):
        self.assertEqual(
            effective_close(daily(raw_close=Decimal('5995.23'))),
            Decimal('5995.23'),
        )

    def test_effective_close_value_preserved_with_raw_close(self):
        row = daily(adj_close=Decimal('5595.35'), adj_factor=Decimal('0.9333'))
        before = effective_close(row)
        row['raw_close'] = Decimal('5995.23')
        self.assertEqual(effective_close(row), before)

    def test_effective_ohlc_returns_none_when_both_missing(self):
        self.assertIsNone(effective_ohlc(daily()))

    def test_effective_ohlc_factor_uses_raw_close_not_close(self):
        row = daily(
            adj_close=Decimal('5595.35'), raw_close=Decimal('6000'),
            adj_factor=None,
        )
        o, h, l, c = effective_ohlc(row)
        self.assertEqual(c, Decimal('5595.35'))
        expected = Decimal('5900') * Decimal('5595.35') / Decimal('6000')
        self.assertAlmostEqual(float(o), float(expected), places=4)
        close_based = Decimal('5900') * Decimal('5595.35') / Decimal('5995.23')
        self.assertNotAlmostEqual(float(o), float(close_based), places=2)

    def test_rebase_base_close_prefers_raw_close(self):
        row = daily(raw_close=Decimal('5995.23'))
        self.assertEqual(rebase_base_close(row), Decimal('5995.23'))
