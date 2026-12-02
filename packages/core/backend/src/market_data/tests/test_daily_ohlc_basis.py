"""S5 — bất biến basis O/H/L vs adj_close cho daily chart (TDD fail-before).

Trước S0: VIC-like fixture (open raw 206000, adj_close 103900, factor 0.5)
vi phạm `low <= adj_close <= high`. Sau S0: O/H/L được scale theo factor
trước khi serialize ⇒ bất biến holds.
"""
from datetime import date
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from market_data.stock_mgmt_native_views import (
    _aggregate_daily_rows,
    _aggregate_daily_to_ohlcv_bars,
    _display_ohlc,
    _serialize_price_point,
)


def _row(day, open_='43000', high='43500', low='42000', close='42750',
         adj_close='17940', factor='0.4199', source='cafef', raw_close='42750'):
    return SimpleNamespace(
        date=date.fromisoformat(day),
        open=open_, high=high, low=low, close=close, volume='1000',
        adj_close=adj_close, adj_factor=factor, price_source=source,
        raw_close=raw_close,
    )


class DailyOhlcBasisTests(SimpleTestCase):
    def test_vic_like_bar_satisfies_ohlc_invariant(self):
        # Fixture VIC 2025-11-06: O/H/L raw, C adjusted, factor 0.5
        rows = [_row('2025-11-06', open_='206000', high='211500', low='203800',
                     close='207800', adj_close='103900', factor='0.5', raw_close='207800')]
        points = _aggregate_daily_rows(rows, 'D')
        self.assertEqual(len(points), 1)
        p = points[0]
        self.assertLessEqual(p['low'], p['open'])
        self.assertLessEqual(p['low'], p['adj_close'])
        self.assertGreaterEqual(p['high'], p['open'])
        self.assertGreaterEqual(p['high'], p['adj_close'])
        # scale đúng: open = 206000 * 0.5
        self.assertAlmostEqual(p['open'], 103000.0, places=2)

    def test_provider_row_is_not_rescaled(self):
        # factor=1, adj_close != raw_close (vnbroker_legacy relabel) ⇒ O/H/L giữ nguyên
        rows = [_row('2022-06-13', open_='43000', high='43500', low='42000',
                     close='42750', adj_close='17940', factor='1', source='vnbroker_legacy',
                     raw_close='42750')]
        points = _aggregate_daily_rows(rows, 'D')
        self.assertEqual(points[0]['open'], 43000.0)
        self.assertEqual(points[0]['high'], 43500.0)
        self.assertEqual(points[0]['low'], 42000.0)

    def test_weekly_bucket_scales_before_aggregate(self):
        rows = [
            _row('2022-06-13', open_='43000', high='43500', low='42000',
                 adj_close='17940', factor='0.4199'),
            _row('2022-06-17', open_='43100', high='43800', low='42500',
                 adj_close='18080', factor='0.4195'),
        ]
        points = _aggregate_daily_rows(rows, 'W')
        self.assertEqual(len(points), 1)
        p = points[0]
        self.assertLessEqual(p['low'], p['adj_close'])
        self.assertGreaterEqual(p['high'], p['adj_close'])

    def test_points_and_bars_agree_on_daily(self):
        rows = [
            _row('2022-06-13', open_='43000', high='43500', low='42000',
                 adj_close='17940', factor='0.4199'),
            _row('2022-06-14', open_='43100', high='43800', low='42500',
                 adj_close='18080', factor='0.4195'),
        ]
        pts = _aggregate_daily_rows(rows, 'D')
        bars = _aggregate_daily_to_ohlcv_bars(rows, 'W')
        # daily points count == input rows
        self.assertEqual(len(pts), 2)
        # bars aggregate into one weekly bucket
        self.assertEqual(len(bars), 1)
        # bar OHLC derived from scaled daily values (not raw)
        self.assertLess(bars[0]['open'], 43000.0)

    def test_unmapped_cafef_still_rendered_daily(self):
        rows = [_row('2022-06-13', open_='43000', high='43500', low='42000',
                     adj_close='17940', factor='1', source='unmapped_cafef')]
        points = _aggregate_daily_rows(rows, 'D')
        self.assertEqual(len(points), 1)
        self.assertEqual(points[0]['adj_close'], 17940.0)

    def test_display_ohlc_no_factor(self):
        r = _row('2022-06-13', open_='100', high='120', low='90',
                 adj_close='50', factor=None, source='vnbroker_legacy', raw_close='100')
        o, h, l = _display_ohlc(r)
        self.assertEqual((o, h, l), (100.0, 120.0, 90.0))
