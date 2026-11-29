"""C2 / True CVD Candles — fail-before: module/field chua ton tai."""
from __future__ import annotations

from datetime import date, datetime, time, timezone as dt_timezone
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from market_data.models import IntradayTick
from market_serving.session_facts_engine import (
    _aggregate_market_from_rows,
    compute_cvd_candle,
)


class CvdCandleTests(TestCase):
    def setUp(self) -> None:
        self.day = date(2026, 11, 25)
        self.t = timezone.make_aware(datetime.combine(self.day, time(10, 0)), dt_timezone.utc)

    def test_excursion_from_four_ticks(self) -> None:
        rows = []
        for i, (side, value) in enumerate((('BUY', 100), ('BUY', 200), ('SELL', 400), ('BUY', 50))):
            rows.append({
                'pk': i + 1,
                'timestamp': self.t,
                'price': Decimal('1000'),
                'volume': value * 1_000_000 // 1000,
                'side': side,
                'match_type': 'Continuous',
            })
        # value rng: +100M,+200M,-400M,+50M -> high +300M, low -100M, close -50M.
        result = _aggregate_market_from_rows(rows, 15)
        bucket = next(iter(result['buckets'].values()))
        self.assertEqual(bucket['market_delta_high'], 300_000_000)
        self.assertEqual(bucket['market_delta_low'], -100_000_000)
        self.assertTrue(bucket['has_intrabar_excursion'])

    def test_cvd_candle_ohlc(self) -> None:
        c = compute_cvd_candle(0, -50_000_000, 300_000_000, -100_000_000, True)
        self.assertEqual(c['cvd_open'], 0)
        self.assertEqual(c['cvd_high'], 300_000_000)
        self.assertEqual(c['cvd_low'], -100_000_000)
        self.assertEqual(c['cvd_close'], -50_000_000)
        self.assertTrue(c['cvd_ohlc_exact'])

    def test_pre_c2_fallback_clamps(self) -> None:
        c = compute_cvd_candle(0, 400_000_000, 0, 0, False)
        self.assertEqual(c['cvd_high'], 400_000_000)
        self.assertEqual(c['cvd_low'], 0)
        self.assertFalse(c['cvd_ohlc_exact'])

    def test_invariant_never_broken(self) -> None:
        for args in ((0, -50_000_000, 300_000_000, -100_000_000, True),
                     (100, 400_000_000, 0, 0, False)):
            c = compute_cvd_candle(*args)
            self.assertLessEqual(c['cvd_low'], min(c['cvd_open'], c['cvd_close']))
            self.assertGreaterEqual(c['cvd_high'], max(c['cvd_open'], c['cvd_close']))
