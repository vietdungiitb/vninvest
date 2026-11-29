"""C1 / SR-01+SR-03 — API coverage thật & top-level history (fail-before chua co helpers)."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone as dt_timezone
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from market_data.models import DailyPrice
from market_serving.models import SessionFacts, SessionFactsBucket


def _add_day(symbol: str, day: date, *, shares: int, volume: int,
             coverage: float, source: str, trade_count: int) -> None:
    facts = SessionFacts.objects.create(
        symbol=symbol, session_date=day,
        cvd_normalized=50.0, buy_strength=50.0, institutional_strength=50.0,
        whale_net_flow=0, dark_flow_score=0.0,
        total_buy_volume=shares * 1000, total_sell_volume=0,
        source=SessionFacts.SourceChoices.COMPUTED, stale=False,
    )
    SessionFactsBucket.objects.create(
        session_facts=facts, symbol=symbol, session_date=day,
        window='1D', bucket_minutes=1440,
        bucket_ts=timezone.make_aware(datetime.combine(day, time.min), dt_timezone.utc),
        cumulative_cvd=0, buy_strength=50.0, institutional_strength=50.0,
        buy_volume=shares * 1000, sell_volume=0,
        market_buy_value=shares * 1000, market_sell_value=0, auction_value=0,
        trade_count=trade_count, cvd_source=source, coverage_ratio=coverage,
    )
    DailyPrice.objects.create(
        symbol=symbol, date=day, open=1000, high=1000, low=1000, close=1000, volume=volume,
    )


class C1ApiTests(TestCase):
    def setUp(self) -> None:
        user = get_user_model().objects.create_user(
            username='c1-reader', email='c1@test.local', password='pass123'
        )
        self.client = APIClient()
        self.client.force_authenticate(user=user)
        self.today = timezone.localdate()

    def test_single_session_true_coverage_and_quality(self) -> None:
        _add_day('VHM', self.today, shares=651_700, volume=3_123_700,
                 coverage=0.2086, source='partial_tick', trade_count=10)
        payload = self.client.get(
            '/core/v1/session-facts/VHM/cvd/?window=1D&metric=market'
        ).json()
        self.assertAlmostEqual(payload['coverage_ratio'], 0.2086, places=4)
        self.assertEqual(payload['cvd_source'], 'partial_tick')
        self.assertEqual(payload['data_quality'], 'partial_tick')

    def test_history_averages_only_tick_days(self) -> None:
        d1 = self.today - timedelta(days=2)
        d2 = self.today - timedelta(days=1)
        # ngay 1: whale fallback (fill tu DailyPrice), khong co tick.
        _add_day('VIC', d1, shares=0, volume=1000, coverage=0.0,
                 source='whale_fallback_only', trade_count=0)
        _add_day('VIC', d2, shares=500, volume=1000, coverage=0.5,
                 source='partial_tick', trade_count=25)
        _add_day('VIC', self.today, shares=1000, volume=1000, coverage=1.0,
                 source='full_tick', trade_count=10)
        payload = self.client.get(
            '/core/v1/session-facts/VIC/cvd/?window=1D&period=1M&metric=market'
        ).json()
        self.assertAlmostEqual(payload['coverage_ratio'], 0.75, places=4)
        self.assertEqual(payload['cvd_source'], 'partial_tick')
        self.assertEqual(payload['trade_count'], 35)
        self.assertEqual(payload['data_quality'], 'partial_tick')

    def test_whale_metric_keeps_legacy_quality(self) -> None:
        _add_day('VIC', self.today, shares=1000, volume=1000, coverage=1.0,
                 source='full_tick', trade_count=10)
        payload = self.client.get('/core/v1/session-facts/VIC/cvd/?window=1D').json()
        self.assertEqual(payload['metric'], 'whale')
        self.assertEqual(payload['data_quality'], 'derived_from_whale_alerts')
