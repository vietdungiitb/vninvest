"""BE-S1 AC-1/AC-2: bucket union (I-8) + single-session cumulative_cvd metric-aware (I-7)."""
from __future__ import annotations

from datetime import datetime, time, timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from market_data.models import DailyPrice, IntradayTick
from market_serving.models import SessionFacts, SessionFactsBucket
from market_serving.session_facts_engine import compute_session_facts_for_all_active


class CvdBeS1BucketUnionTests(TestCase):
    def setUp(self):
        self.day = timezone.localdate()
        tz = timezone.get_current_timezone()
        # Whale at 14:00, ticks at 10:00,10:15,10:30 (continuous, below whale threshold semantics handled by engine market aggregate)
        base_10 = timezone.make_aware(datetime.combine(self.day, time(10, 0)), tz)
        base_14 = timezone.make_aware(datetime.combine(self.day, time(14, 0)), tz)
        IntradayTick.objects.bulk_create([
            IntradayTick(symbol='VIC', timestamp=base_10, price=Decimal('237000'), volume=100,
                         side='BUY', match_type='Continuous', source='vnbroker_intraday'),
            IntradayTick(symbol='VIC', timestamp=base_10 + timedelta(minutes=15), price=Decimal('237000'), volume=100,
                         side='SELL', match_type='Continuous', source='vnbroker_intraday'),
            IntradayTick(symbol='VIC', timestamp=base_10 + timedelta(minutes=30), price=Decimal('237000'), volume=100,
                         side='BUY', match_type='Continuous', source='vnbroker_intraday'),
            IntradayTick(symbol='VIC', timestamp=base_14, price=Decimal('237000'), volume=5000,
                         side='BUY', match_type='Continuous', source='vnbroker_intraday'),
        ])
        DailyPrice.objects.create(symbol='VIC', date=self.day, open=237000, high=238000, low=236000, close=237000, volume=100000)

    def test_i8_market_only_buckets_not_dropped(self):
        compute_session_facts_for_all_active(session_date=self.day, symbol='VIC')
        buckets = list(SessionFactsBucket.objects.filter(symbol='VIC', session_date=self.day, window='15m').order_by('bucket_ts'))
        ts_set = {timezone.localtime(b.bucket_ts).strftime('%H:%M') for b in buckets}
        # Market tick buckets must exist even when no whale row at same bucket.
        self.assertIn('10:00', ts_set)
        self.assertIn('10:15', ts_set)
        self.assertIn('10:30', ts_set)


class CvdBeS1SingleSessionApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = self._mk_user()
        self.client.force_authenticate(self.user)
        self.day = timezone.localdate()
        tz = timezone.get_current_timezone()
        t0 = timezone.make_aware(datetime.combine(self.day, time(9, 15)), tz)
        t1 = timezone.make_aware(datetime.combine(self.day, time(9, 30)), tz)
        facts = SessionFacts.objects.create(
            symbol='VIC', session_date=self.day,
            cvd_normalized=50.0, buy_strength=50.0, institutional_strength=50.0,
            whale_net_flow=-2_000_000_000, dark_flow_score=0.0,
            total_buy_volume=0, total_sell_volume=2_000_000_000,
            source=SessionFacts.SourceChoices.COMPUTED, stale=False,
        )
        SessionFactsBucket.objects.bulk_create([
            SessionFactsBucket(
                session_facts=facts, symbol='VIC', session_date=self.day, window='15m', bucket_minutes=15,
                bucket_ts=t0, cumulative_cvd=-2_000_000_000.0,
                buy_strength=50.0, institutional_strength=50.0,
                buy_volume=0, sell_volume=2_000_000_000,
                market_buy_value=10_000_000_000, market_sell_value=0,
                market_buy_shares=0, market_sell_shares=0,
                market_delta_high=10_000_000_000, market_delta_low=0,
                has_intrabar_excursion=True, auction_value=0, trade_count=1,
                whale_buy_value=0, whale_sell_value=2_000_000_000,
                cvd_source='full_tick', coverage_ratio=1.0, over_coverage_detected=False,
            ),
            SessionFactsBucket(
                session_facts=facts, symbol='VIC', session_date=self.day, window='15m', bucket_minutes=15,
                bucket_ts=t1, cumulative_cvd=-2_000_000_000.0,
                buy_strength=50.0, institutional_strength=50.0,
                buy_volume=0, sell_volume=0,
                market_buy_value=5_000_000_000, market_sell_value=0,
                market_buy_shares=0, market_sell_shares=0,
                market_delta_high=5_000_000_000, market_delta_low=0,
                has_intrabar_excursion=True, auction_value=0, trade_count=1,
                whale_buy_value=0, whale_sell_value=0,
                cvd_source='full_tick', coverage_ratio=1.0, over_coverage_detected=False,
            ),
        ])

    def _mk_user(self):
        from django.contrib.auth.models import User
        return User.objects.create_user(username='cvd_be_s1', password='pass')

    def test_i7_market_cumulative_matches_running_close(self):
        res = self.client.get('/core/v1/session-facts/VIC/cvd/?window=15m&metric=market&anchor=1D')
        self.assertEqual(res.status_code, 200)
        data = res.json()
        series = data['cvd_series']
        self.assertEqual(len(series), 2)
        self.assertEqual(series[1]['cumulative_cvd'], 15_000_000_000.0)
        self.assertEqual(series[1]['cvd_close'], 15_000_000_000.0)
        self.assertEqual(data['delta'], 15_000_000_000)
