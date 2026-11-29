"""C3 / Anchor Reset & Absorption/Divergence — fail-before: module chua ton tai."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone


from market_serving.cvd_analytics import (
    anchor_key,
    compute_cvd_analytics,
    running_by_anchor,
)


class CvdAnalyticsTests(TestCase):
    def test_anchor_month_resets_running(self) -> None:
        days = [date(2026, 10, 30), date(2026, 11, 2), date(2026, 11, 3)]
        deltas = [100, 200, -50]
        result = running_by_anchor(days, deltas, '1M')
        self.assertEqual(result, [100, 200, 150])
        self.assertEqual(anchor_key(datetime(2026, 10, 30, 9), '1M'), (2026, 10))
        self.assertEqual(anchor_key(datetime(2026, 11, 2, 9), '1M'), (2026, 11))

    def test_anchor_none_is_continuous(self) -> None:
        days = [date(2026, 10, 30), date(2026, 11, 2), date(2026, 11, 3)]
        self.assertEqual(running_by_anchor(days, [100, 200, -50], 'none'), [100, 300, 250])

    def test_low_coverage_bar_is_skipped(self) -> None:
        bars = [{'open': 100, 'high': 102, 'low': 99, 'adj_close': 101} for _ in range(25)]
        result = compute_cvd_analytics(
            continuous_cvd=[float(i) for i in range(25)],
            deltas=[1.0] * 25, bars=bars,
            cvd_source='partial_tick', coverage_ratio=0.45, window='1D',
        )
        self.assertEqual(result[-1]['analytics_status'], 'skipped_low_coverage')
        self.assertIsNone(result[-1]['absorption_signal'])
        self.assertIsNone(result[-1]['divergence_signal'])

    def test_per_bar_coverage_gate(self) -> None:
        bars = [{'open': 100 + i, 'high': 102 + i, 'low': 99 + i, 'adj_close': 101 + i}
                for i in range(25)]
        result = compute_cvd_analytics(
            continuous_cvd=[float(i) for i in range(25)],
            deltas=[1.0] * 25, bars=bars,
            cvd_source=['full_tick'] * 24 + ['partial_tick'],
            coverage_ratio=[0.99] * 24 + [0.45],
            window='1D',
        )
        self.assertEqual(result[23]['analytics_status'], 'active')
        self.assertEqual(result[24]['analytics_status'], 'skipped_low_coverage')
        self.assertIsNone(result[24]['absorption_signal'])

    def test_unsupported_window(self) -> None:
        bars = [{'open': 100, 'high': 102, 'low': 99, 'adj_close': 101} for _ in range(25)]
        result = compute_cvd_analytics(
            continuous_cvd=[float(i) for i in range(25)],
            deltas=[1.0] * 25, bars=bars,
            cvd_source='full_tick', coverage_ratio=0.99, window='15m',
        )
        self.assertEqual(result[-1]['analytics_status'], 'unsupported_window')

    def test_bullish_absorption_known_answer(self) -> None:
        # 20 phien nen on dinh + phien cuoi delta=-3*median, range=0.3*median, close>open.
        bars = []
        for i in range(24):
            bars.append({'open': 100 + i, 'high': 102 + i, 'low': 99 + i, 'adj_close': 101 + i})
        bars.append({'open': 130, 'high': 130.3, 'low': 129.7, 'adj_close': 130.2})
        result = compute_cvd_analytics(
            continuous_cvd=[float(i) for i in range(25)],
            deltas=[1.0] * 24 + [-3.0], bars=bars,
            cvd_source='full_tick', coverage_ratio=0.99, window='1D',
        )
        self.assertEqual(result[-1]['absorption_signal'], 'bullish_absorption')

    def test_no_false_divergence_through_anchor(self) -> None:
        # Gia va CVD cung tang deu qua ranh giới thang — khong bao divergence.
        bars = [{'open': 100 + i, 'high': 102 + i, 'low': 99 + i, 'adj_close': 101 + i}
                for i in range(25)]
        result = compute_cvd_analytics(
            continuous_cvd=[float(i) for i in range(25)],
            deltas=[1.0] * 25, bars=bars,
            cvd_source='full_tick', coverage_ratio=0.99, window='1D',
        )
        self.assertFalse(result[-1]['bullish_divergence'])
        self.assertFalse(result[-1]['bearish_divergence'])

    def test_bullish_divergence_positive_control(self) -> None:
        # 20 phien nen tang, sau do gia tao Lower Low trong while CVD tao Higher Low.
        bars = [{'open': 100 + i, 'high': 102 + i, 'low': 99 + i, 'adj_close': 101 + i}
                for i in range(24)]
        bars.append({'open': 122, 'high': 123, 'low': 90, 'adj_close': 122})
        cvd = [float(i) for i in range(24)] + [30.0]
        result = compute_cvd_analytics(
            continuous_cvd=cvd, deltas=[1.0] * 24 + [7.0], bars=bars,
            cvd_source='full_tick', coverage_ratio=0.99, window='1D',
        )
        self.assertTrue(result[-1]['bullish_divergence'])
        self.assertEqual(result[-1]['divergence_signal'], 'bullish_divergence')

    def test_api_anchor_case_insensitive_and_cache_key(self) -> None:
        from unittest.mock import patch

        from django.contrib.auth import get_user_model
        from rest_framework.test import APIClient

        user = get_user_model().objects.create_user(
            username='anchor-ci', email='anchor-ci@test.local', password='pass123'
        )
        from datetime import date as _date, datetime as _dt, time as _time, timezone as _utc
        from decimal import Decimal

        from market_serving.models import SessionFacts, SessionFactsBucket

        day = timezone.localdate()
        facts = SessionFacts.objects.create(
            symbol='VIC', session_date=day,
            cvd_normalized=50.0, buy_strength=50.0, institutional_strength=50.0,
            whale_net_flow=0, dark_flow_score=0.0,
            total_buy_volume=1000, total_sell_volume=0,
            source=SessionFacts.SourceChoices.COMPUTED, stale=False,
        )
        SessionFactsBucket.objects.create(
            session_facts=facts, symbol='VIC', session_date=day,
            window='1h', bucket_minutes=60,
            bucket_ts=timezone.make_aware(_dt.combine(day, _time(10, 0)), _utc.utc),
            cumulative_cvd=0, buy_strength=50.0, institutional_strength=50.0,
            buy_volume=1000, sell_volume=0, market_buy_value=1000,
            market_sell_value=0, market_buy_shares=10, market_sell_shares=0,
            market_delta_high=0, market_delta_low=0, has_intrabar_excursion=False,
            auction_value=0, trade_count=1, cvd_source='full_tick', coverage_ratio=0.95,
        )
        client = APIClient()
        client.force_authenticate(user=user)
        with patch('market_serving.views.cache.set') as mock_set:
            r1 = client.get('/core/v1/session-facts/VIC/cvd/?window=1h&anchor=1M')
            r2 = client.get('/core/v1/session-facts/VIC/cvd/?window=1h&anchor=1m')
        self.assertEqual(r1.status_code, r2.status_code)
        keys = [str(call[0][0]) for call in mock_set.call_args_list if 'cvd_series' in str(call[0][0])]
        self.assertTrue(keys)
        self.assertTrue(all(':1M:' in k for k in keys), keys)

    def test_api_rejects_bad_anchor(self) -> None:
        from django.contrib.auth import get_user_model
        from rest_framework.test import APIClient

        user = get_user_model().objects.create_user(
            username='anchor-reader', email='anchor@test.local', password='pass123'
        )
        client = APIClient()
        client.force_authenticate(user=user)
        response = client.get('/core/v1/session-facts/VIC/cvd/?window=1h&anchor=bad')
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()['code'], 'UNSUPPORTED_ANCHOR')
