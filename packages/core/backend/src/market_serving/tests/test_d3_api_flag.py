"""S1 / D-3 — fail-before: co over_coverage_detected phai di tien DB -> API -> analytics.

Test chay khong can DB: patch o muc queryset (.values) de chinh field duoc chon,
roi goi view that. ASSERT GIA TRI THAT (True / over_coverage_blocked), khong assert None.
"""
from __future__ import annotations

import os
import unittest
from datetime import datetime, timezone as dt_timezone
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'vninvest_core.settings')
os.environ.setdefault('DJANGO_DEBUG', '1')
os.environ.setdefault('DJANGO_ALLOWED_HOSTS', 'localhost,127.0.0.1,testserver')

import django

django.setup()

from django.utils import timezone

from market_serving import views
from market_serving.cvd_analytics import compute_cvd_analytics
from market_serving.models import SessionFactsBucket


class _FakeValuesQuerySet:
    """Tra cac row CHI voi nhung field ma .values() that su yeu cau."""

    def __init__(self, base_row):
        self._base_row = base_row
        self._fields = ()

    def values(self, *fields):
        self._fields = fields
        return self

    def __iter__(self):
        return iter([{k: self._base_row[k] for k in self._fields if k in self._base_row}])


class _FakeBucketManager:
    """Mo phong ORM: khong tra field nao ngoai danh sach .values()."""

    def __init__(self, base_row):
        self._base_row = base_row
        self.values_calls = []

    def filter(self, **kwargs):
        return self

    def order_by(self, *args):
        return self

    def values(self, *fields):
        self.values_calls.append(tuple(fields))
        return _FakeValuesQuerySet(self._base_row).values(*fields)


class D3ApiFlagTests(unittest.TestCase):
    """AC-S1.1 + AC-S1.2: flag True tu DB phai len top-level VA tung bucket."""

    @staticmethod
    def _base_bucket_row():
        return {
            'bucket_ts': timezone.make_aware(datetime(2026, 11, 30, 10, 0), dt_timezone.utc),
            'cumulative_cvd': 0,
            'buy_strength': 50.0, 'institutional_strength': 50.0,
            'buy_volume': 100, 'sell_volume': 0,
            'market_buy_value': 100, 'market_sell_value': 0,
            'market_buy_shares': 10, 'market_sell_shares': 0,
            'market_delta_high': 0, 'market_delta_low': 0,
            'has_intrabar_excursion': False,
            'auction_value': 0, 'trade_count': 1,
            'cvd_source': 'full_tick', 'coverage_ratio': 1.10,
            'over_coverage_detected': True,
        }

    @staticmethod
    def _facts():
        return SimpleNamespace(
            session_date=timezone.localdate(),
            computed_at=timezone.now(),
            cvd_normalized=50.0, whale_net_flow=0,
            total_buy_volume=100, total_sell_volume=0,
        )

    @staticmethod
    def _analytics_stub(symbol, window, rows, metric='whale'):
        return [{
            'analytics_status': 'active',
            'absorption_signal': None, 'divergence_signal': None,
            'bullish_divergence': False, 'bearish_divergence': False,
            'divergence_score': None,
        } for _ in rows]

    def test_payload_returns_real_flag_from_db(self):
        manager = _FakeBucketManager(self._base_bucket_row())
        request = SimpleNamespace(query_params={})
        with patch.object(SessionFactsBucket, 'objects', manager), \
                patch.object(views, '_get_materialized_session_facts', return_value=self._facts()), \
                patch.object(views, '_analytics_for_rows', side_effect=self._analytics_stub), \
                patch.object(views.cache, 'get', return_value=None), \
                patch.object(views.cache, 'set'):
            response = views.SessionFactsCvdView().get(request, 'VIC')

        payload = response.data
        self.assertTrue(manager.values_calls,
                        'truy van materialized bucket phai duoc goi')
        self.assertIn('over_coverage_detected', manager.values_calls[0],
                      '.values() phai chon field over_coverage_detected')
        self.assertIs(payload['over_coverage_detected'], True)
        self.assertEqual(len(payload['cvd_series']), 1)
        self.assertIs(payload['cvd_series'][0]['over_coverage_detected'], True)


class D3AnalyticsFlagTests(unittest.TestCase):
    """AC-S1.3: flag chan dung bar duoc gan, khong lam anh huong bar khac."""

    @staticmethod
    def _bars(n):
        return [
            {'open': 100 + i, 'high': 102 + i, 'low': 99 + i, 'adj_close': 101 + i}
            for i in range(n)
        ]

    def test_list_flag_blocks_only_flagged_bar(self):
        result = compute_cvd_analytics(
            continuous_cvd=[0.0, 1.0], deltas=[1.0, 1.0], bars=self._bars(2),
            cvd_source='full_tick', coverage_ratio=0.99, window='1D',
            over_coverage_detected=[True, False],
        )
        self.assertEqual(result[0]['analytics_status'], 'over_coverage_blocked')
        self.assertEqual(result[1]['analytics_status'], 'active')

    def test_scalar_flag_blocks_every_bar(self):
        result = compute_cvd_analytics(
            continuous_cvd=[0.0, 1.0], deltas=[1.0, 1.0], bars=self._bars(2),
            cvd_source='full_tick', coverage_ratio=0.99, window='1D',
            over_coverage_detected=True,
        )
        self.assertEqual(
            [item['analytics_status'] for item in result],
            ['over_coverage_blocked', 'over_coverage_blocked'],
        )


if __name__ == '__main__':
    unittest.main()
