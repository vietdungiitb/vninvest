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

    def test_api_series_exposes_cvd_candles_and_shares(self) -> None:
        from django.contrib.auth import get_user_model
        from rest_framework.test import APIClient

        from market_serving.models import SessionFacts, SessionFactsBucket

        user = get_user_model().objects.create_user(
            username='c2-reader', email='c2@test.local', password='pass123'
        )
        client = APIClient()
        client.force_authenticate(user=user)
        facts = SessionFacts.objects.create(
            symbol='VIC', session_date=self.day,
            cvd_normalized=50.0, buy_strength=50.0, institutional_strength=50.0,
            whale_net_flow=0, dark_flow_score=0.0,
            total_buy_volume=1000, total_sell_volume=0,
            source=SessionFacts.SourceChoices.COMPUTED, stale=False,
        )
        SessionFactsBucket.objects.create(
            session_facts=facts, symbol='VIC', session_date=self.day,
            window='1h', bucket_minutes=60,
            bucket_ts=self.t, cumulative_cvd=-50_000_000,
            buy_strength=50.0, institutional_strength=50.0,
            buy_volume=350_000_000, sell_volume=400_000_000,
            market_buy_value=350_000_000, market_sell_value=400_000_000,
            market_buy_shares=3500, market_sell_shares=4000,
            market_delta_high=300_000_000, market_delta_low=-100_000_000,
            has_intrabar_excursion=True, cvd_source='full_tick', coverage_ratio=0.95,
        )
        market = client.get('/core/v1/session-facts/VIC/cvd/?window=1h&metric=market').json()
        item = market['cvd_series'][0]
        self.assertEqual(item['cvd_open'], 0)
        self.assertEqual(item['cvd_high'], 300_000_000)
        self.assertEqual(item['cvd_low'], -100_000_000)
        self.assertEqual(item['cvd_close'], -50_000_000)
        self.assertTrue(item['cvd_ohlc_exact'])
        self.assertEqual(item['buy_shares'], 3500)
        self.assertEqual(item['sell_shares'], 4000)

        whale = client.get('/core/v1/session-facts/VIC/cvd/?window=1h').json()
        witem = whale['cvd_series'][0]
        for key in ('cvd_open', 'cvd_high', 'cvd_low', 'cvd_close'):
            self.assertIsNone(witem[key])
        self.assertFalse(witem['cvd_ohlc_exact'])

    def test_invariant_never_broken(self) -> None:
        for args in ((0, -50_000_000, 300_000_000, -100_000_000, True),
                     (100, 400_000_000, 0, 0, False)):
            c = compute_cvd_candle(*args)
            self.assertLessEqual(c['cvd_low'], min(c['cvd_open'], c['cvd_close']))
            self.assertGreaterEqual(c['cvd_high'], max(c['cvd_open'], c['cvd_close']))
