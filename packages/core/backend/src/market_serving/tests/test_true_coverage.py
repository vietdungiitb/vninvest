"""C1 / SR-01..SR-04 — coverage thật & phân loại nguồn CVD (fail-before: helper chua co)."""
from __future__ import annotations

from datetime import date, datetime, time, timezone as dt_timezone
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from market_data.models import DailyPrice, IntradayTick
from market_serving.session_facts_engine import (
    _aggregate_market_from_rows,
    classify_cvd_source,
    compute_coverage_ratio,
    is_unit_mismatch,
)


class TrueCoverageTests(TestCase):
    def setUp(self) -> None:
        self.day = date(2026, 11, 25)
        self.ts = timezone.make_aware(datetime.combine(self.day, time(10, 0)), dt_timezone.utc)

    def test_coverage_ratio_and_source(self) -> None:
        self.assertEqual(compute_coverage_ratio(800, 1000), 0.8)
        self.assertEqual(compute_coverage_ratio(1500, 1000), 1.0)
        self.assertEqual(classify_cvd_source(800, 1000), 'full_tick')
        self.assertEqual(classify_cvd_source(500, 1000), 'partial_tick')
        self.assertEqual(classify_cvd_source(0, 1000), 'whale_fallback_only')
        self.assertEqual(classify_cvd_source(1500, 1000), 'partial_tick')

    def test_aggregate_uses_daily_volume(self) -> None:
        rows = [{
            'timestamp': self.ts, 'price': Decimal('100000'), 'volume': 80,
            'side': 'BUY', 'match_type': 'Continuous',
        }]
        result = _aggregate_market_from_rows(rows, 15, daily_volume=100)
        self.assertEqual(result['coverage_ratio'], 0.8)
        self.assertEqual(result['cvd_source'], 'full_tick')
        self.assertFalse(result['over_coverage_detected'])
        self.assertEqual(result['market_buy_shares'], 80)

    def test_naive_datetime_is_aware_after_load(self) -> None:
        IntradayTick.objects.create(
            symbol='VIC', timestamp=self.ts, price=Decimal('100000'), volume=100,
            side='BUY', match_type='Continuous',
        )
        from market_serving.session_facts_engine import _load_intraday_tick_values

        rows = _load_intraday_tick_values('VIC', self.day)
        self.assertTrue(rows and rows[0]['timestamp'].tzinfo is not None)

    def test_sr04_unit_normalization_in_value(self) -> None:
        # (a) ref_close=50000, tick price=50 -> *1000 -> value=5_000_000.
        a = _aggregate_market_from_rows([{
            'timestamp': self.ts, 'price': Decimal('50'), 'volume': 100,
            'side': 'BUY', 'match_type': 'Continuous',
        }], 15, ref_close=50000.0)
        self.assertEqual(a['market_buy_value'], 5_000_000)
        # (b) control penny/CW: ref_close=500, price=500 -> khong nhan 1000.
        b = _aggregate_market_from_rows([{
            'timestamp': self.ts, 'price': Decimal('500'), 'volume': 100,
            'side': 'BUY', 'match_type': 'Continuous',
        }], 15, ref_close=500.0)
        self.assertEqual(b['market_buy_value'], 50_000)

    def test_missing_daily_volume_with_ticks_is_partial(self) -> None:
        self.assertEqual(classify_cvd_source(100, 0), 'partial_tick')

    def test_unit_guard_is_proportional_not_absolute(self) -> None:
        DailyPrice.objects.create(
            symbol='PENNY', date=self.day, open=500, high=500, low=500, close=500, volume=1000,
        )
        # Gia 300 (<1000) nhung bang ~60% DailyPrice.close -> hop le, khong bao loi.
        self.assertFalse(is_unit_mismatch(300, 500))
        # Gia 300000 (=600x close) -> loi don vi.
        self.assertTrue(is_unit_mismatch(300000, 500))
