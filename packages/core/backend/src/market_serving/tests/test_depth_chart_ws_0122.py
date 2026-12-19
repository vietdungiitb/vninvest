"""S7 DEPTH-CHART-0122 - depth chart doc Redis hash depth cua S3 (DNSE WS top_price).

Fail-before: view cu (native_views.py) luon tra rong => assert level DO.
Pass-after: hash hop le => levels that (price/volume/size); moi ca hong => unavailable/partial
dung taxonomy, khong sinh so gia.

Chay tren VPS staging (Postgres tam) theo docs/PLAN_DEPTH_CHART_0122.md §9.2.
Integration Redis chi chay khi DEPTH_CHART_REDIS_INTEGRATION=1 va REDIS_URL that (db 3 staging).
"""
import os
import unittest
from datetime import datetime, timedelta
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from market_serving import depth_source
from market_serving.depth_source import reset_redis_client

User = get_user_model()

DEPTH_URL = '/core/v1/realtime/depth-chart/{symbol}/'
GOOD_OFFER = "[{'price': 100100, 'qtty': 300}]"


class _FakeRedis:
    """Fake hgetall - du cho unit test view/depth_source."""

    def __init__(self, mapping=None, error=None):
        self.mapping = mapping or {}
        self.error = error
        self.hgetall_calls = []

    def hgetall(self, key):
        self.hgetall_calls.append(key)
        if self.error is not None:
            raise self.error
        return dict(self.mapping)


def _iso(offset_seconds=0):
    return (timezone.now() + timedelta(seconds=offset_seconds)).isoformat()


def _depth_hash(*, bid=None, offer=None, updated_at='fresh', **extra):
    data = {}
    if updated_at == 'fresh':
        data['updated_at'] = _iso(-5)
    elif updated_at is not None:
        data['updated_at'] = updated_at
    if bid is not None:
        data['bid'] = bid
    if offer is not None:
        data['offer'] = offer
    data.update(extra)
    data.setdefault('symbol', 'VNM')
    data.setdefault('source', 'dnse_ws')
    data.setdefault('leader_fence', '0')
    return data


@override_settings(DEPTH_CHART_WS_ENABLED=True)
class DepthChartWsViewTests(TestCase):
    """Unit tests AC1-AC7 qua view that voi Redis fake."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username='depth-0122', password='x')

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.fake = _FakeRedis()
        patcher = patch.object(depth_source, '_get_redis_client', return_value=self.fake)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.addCleanup(reset_redis_client)

    def _set(self, **kwargs):
        self.fake.mapping = _depth_hash(**kwargs)

    def _get(self, symbol='VNM'):
        response = self.client.get(DEPTH_URL.format(symbol=symbol))
        self.assertEqual(response.status_code, 200)
        return response.json()

    def _assert_bid_skipped(self, bid_value):
        self._set(bid=bid_value, offer=GOOD_OFFER)
        data = self._get()
        self.assertEqual(data['bids'], [])
        self.assertEqual(len(data['asks']), 1)
        self.assertEqual(data['data_quality'], 'partial')
        self.assertEqual(data['note'], 'dnse_ws_top_price_partial')

    def _assert_bid_accepted(self, bid_value, expected_qty):
        self._set(bid=bid_value, offer=GOOD_OFFER)
        data = self._get()
        self.assertEqual(
            data['bids'],
            [{'price': 100000.0, 'volume': expected_qty, 'size': expected_qty}],
        )
        self.assertEqual(data['data_quality'], 'realtime')

    # ---- AC1: depth tuoi => shape cu voi so lieu that ----
    def test_fresh_hash_returns_levels_with_real_values(self):
        self._set(
            bid="[{'price': 100000, 'qtty': 500}]",
            offer="[{'price': 100100, 'qtty': 300}]",
        )
        data = self._get()
        self.assertEqual(data['symbol'], 'VNM')
        self.assertEqual(data['bids'], [{'price': 100000.0, 'volume': 500, 'size': 500}])
        self.assertEqual(data['asks'], [{'price': 100100.0, 'volume': 300, 'size': 300}])
        self.assertEqual(data['spread'], 100.0)
        self.assertEqual(data['timestamp'], self.fake.mapping['updated_at'])
        self.assertEqual(data['data_quality'], 'realtime')
        self.assertEqual(data['note'], 'dnse_ws_top_price')

    # ---- AC2: khong co key => unavailable, 0 du lieu gia ----
    def test_missing_key_unavailable(self):
        self.fake.mapping = {}
        data = self._get()
        self.assertEqual(data['bids'], [])
        self.assertEqual(data['asks'], [])
        self.assertIsNone(data['spread'])
        self.assertEqual(data['data_quality'], 'unavailable')
        self.assertEqual(data['note'], 'orderbook_not_available')
        self.assertIsInstance(data['timestamp'], str)

    # ---- AC3: stale + bien + tuong lai ----
    def test_age_61s_unavailable(self):
        self._set(
            bid="[{'price': 100000, 'qtty': 500}]",
            offer=GOOD_OFFER,
            updated_at=_iso(-61),
        )
        data = self._get()
        self.assertEqual(data['data_quality'], 'unavailable')
        self.assertEqual(data['note'], 'orderbook_stale')
        self.assertEqual(data['bids'], [])
        self.assertEqual(data['asks'], [])

    def test_age_59s_available(self):
        self._set(
            bid="[{'price': 100000, 'qtty': 500}]",
            offer=GOOD_OFFER,
            updated_at=_iso(-59),
        )
        data = self._get()
        self.assertEqual(data['data_quality'], 'realtime')
        self.assertEqual(data['timestamp'], self.fake.mapping['updated_at'])

    @override_settings(DEPTH_CHART_STALE_SECONDS=5)
    def test_stale_threshold_env_override(self):
        self._set(
            bid="[{'price': 100000, 'qtty': 500}]",
            offer=GOOD_OFFER,
            updated_at=_iso(-6),
        )
        data = self._get()
        self.assertEqual(data['data_quality'], 'unavailable')
        self.assertEqual(data['note'], 'orderbook_stale')

    def test_far_future_timestamp_unavailable(self):
        self._set(
            bid="[{'price': 100000, 'qtty': 500}]",
            offer=GOOD_OFFER,
            updated_at=_iso(65),
        )
        data = self._get()
        self.assertEqual(data['data_quality'], 'unavailable')
        self.assertEqual(data['bids'], [])
        self.assertEqual(data['asks'], [])

    def test_near_future_timestamp_clamped_available(self):
        # B4 rang buoc 4 / D2: tuong lai trong nguong => clamp age 0, van tra du lieu.
        self._set(
            bid="[{'price': 100000, 'qtty': 500}]",
            offer=GOOD_OFFER,
            updated_at=_iso(5),
        )
        data = self._get()
        self.assertEqual(data['data_quality'], 'realtime')
        self.assertEqual(data['timestamp'], self.fake.mapping['updated_at'])

    def test_missing_updated_at_unavailable(self):
        for updated_at in (None, 'not-a-timestamp'):
            with self.subTest(updated_at=updated_at):
                self._set(
                    bid="[{'price': 100000, 'qtty': 500}]",
                    offer=GOOD_OFFER,
                    updated_at=updated_at,
                )
                data = self._get()
                self.assertEqual(data['data_quality'], 'unavailable')
                self.assertEqual(data['note'], 'orderbook_invalid_payload')

    # ---- AC4: validate qtty/price tung cap ----
    def test_qtty_missing_skips_level(self):
        self._assert_bid_skipped("[{'price': 100000}]")

    def test_qtty_invalid_does_not_fallback_to_quantity(self):
        # Key uu tien CO MAT nhung hong => bo cap, KHONG thu key sau.
        self._assert_bid_skipped("[{'price': 100000, 'qtty': 'abc', 'quantity': 250}]")

    def test_qtty_negative_skips_level(self):
        self._assert_bid_skipped("[{'price': 100000, 'qtty': -100}]")

    def test_qtty_zero_skips_level(self):
        self._assert_bid_skipped("[{'price': 100000, 'qtty': 0}]")

    def test_qtty_float_string_accepted(self):
        self._assert_bid_accepted("[{'price': 100000, 'qtty': '100.0'}]", 100)

    def test_quantity_fallback_when_qtty_absent(self):
        self._assert_bid_accepted("[{'price': 100000, 'quantity': 250}]", 250)

    def test_q_fallback_when_qtty_quantity_absent(self):
        self._assert_bid_accepted("[{'price': 100000, 'q': 150}]", 150)

    def test_volume_fallback_when_qtty_quantity_q_absent(self):
        # B4 rang buoc 1: volume nam cuoi chuoi fallback.
        self._assert_bid_accepted("[{'price': 100000, 'volume': 175}]", 175)

    def test_matchqtty_fallback_when_others_absent(self):
        self._assert_bid_accepted("[{'price': 100000, 'matchQtty': 90}]", 90)

    def test_qtty_bool_skips_level(self):
        self._assert_bid_skipped("[{'price': 100000, 'qtty': True}]")

    def test_price_bool_skips_level(self):
        self._assert_bid_skipped("[{'price': True, 'qtty': 100}]")

    def test_nested_non_literal_unavailable(self):
        self._set(
            bid="[{'price': 100000, 'qtty': nan}]",
            offer="[{'price': 100000, 'qtty': nan}]",
        )
        data = self._get()
        self.assertEqual(data['data_quality'], 'unavailable')
        self.assertEqual(data['note'], 'orderbook_invalid_payload')
        self.assertEqual(data['bids'], [])
        self.assertEqual(data['asks'], [])

    def test_partial_side_served_non_literal(self):
        # Hy4 N1 ca A: 1 phia non-literal, phia tot van duoc tra.
        self._set(bid='not-a-list', offer=GOOD_OFFER)
        data = self._get()
        self.assertEqual(data['bids'], [])
        self.assertEqual(data['asks'], [{'price': 100100.0, 'volume': 300, 'size': 300}])
        self.assertEqual(data['data_quality'], 'partial')
        self.assertEqual(data['note'], 'dnse_ws_top_price_partial')

    def test_partial_side_served_invalid_levels(self):
        # Hy4 N1 ca B: 1 phia toan cap hong, phia tot van duoc tra.
        self._set(bid="[{'price': 0, 'qtty': 100}]", offer=GOOD_OFFER)
        data = self._get()
        self.assertEqual(data['bids'], [])
        self.assertEqual(len(data['asks']), 1)
        self.assertEqual(data['data_quality'], 'partial')

    def test_all_levels_invalid_unavailable(self):
        self._set(
            bid="[{'price': -5, 'qtty': 100}]",
            offer="[{'price': 0, 'qtty': 100}]",
        )
        data = self._get()
        self.assertEqual(data['data_quality'], 'unavailable')
        self.assertEqual(data['note'], 'orderbook_invalid_payload')

    def test_empty_book_unavailable(self):
        self._set(bid='[]', offer='[]')
        data = self._get()
        self.assertEqual(data['data_quality'], 'unavailable')
        self.assertEqual(data['note'], 'orderbook_not_available')

    def test_partial_when_level_dropped(self):
        self._set(
            bid="[{'price': 100000, 'qtty': 500}, {'price': 99900, 'qtty': -1}]",
            offer=GOOD_OFFER,
        )
        data = self._get()
        self.assertEqual(len(data['bids']), 1)
        self.assertEqual(data['data_quality'], 'partial')
        self.assertEqual(data['note'], 'dnse_ws_top_price_partial')

    def test_realtime_when_all_levels_valid(self):
        self._set(
            bid="[{'price': 100000, 'qtty': 500}]",
            offer="[{'price': 100100, 'qtty': 300}]",
        )
        data = self._get()
        self.assertEqual(data['data_quality'], 'realtime')
        self.assertEqual(data['note'], 'dnse_ws_top_price')

    def test_no_fake_zero_volume(self):
        cases = [
            _depth_hash(bid="[{'price': 100000, 'qtty': 500}]", offer=GOOD_OFFER),
            _depth_hash(bid="[{'price': 100000, 'qtty': 0}]", offer=GOOD_OFFER),
            _depth_hash(bid="[{'price': 100000}]", offer=GOOD_OFFER),
        ]
        for mapping in cases:
            with self.subTest(mapping=mapping.get('bid')):
                self.fake.mapping = mapping
                data = self._get()
                for level in data['bids'] + data['asks']:
                    self.assertGreater(level['volume'], 0)
                    self.assertGreater(level['size'], 0)

    # ---- AC5: Redis loi => unavailable sach, khong 500 ----
    def test_redis_error_unavailable(self):
        import redis as redis_module
        errors = [
            redis_module.ConnectionError('redis://user:secret@host:6379/3'),
            OSError('boom'),
        ]
        for error in errors:
            with self.subTest(error=type(error).__name__):
                self.fake.error = error
                with self.assertLogs('market_serving.depth_source', level='WARNING') as logs:
                    response = self.client.get(DEPTH_URL.format(symbol='VNM'))
                self.assertEqual(response.status_code, 200)
                data = response.json()
                self.assertEqual(data['data_quality'], 'unavailable')
                self.assertEqual(data['note'], 'orderbook_redis_unavailable')
                self.assertEqual(data['bids'], [])
                self.assertEqual(data['asks'], [])
                joined = ' '.join(logs.output)
                self.assertNotIn('redis://', joined)
                self.assertNotIn('secret', joined)

    # ---- AC6: flag tat => duong cu nguyen ven ----
    @override_settings(DEPTH_CHART_WS_ENABLED=False)
    def test_flag_off_legacy_payload_parity(self):
        self._set(
            bid="[{'price': 100000, 'qtty': 500}]",
            offer=GOOD_OFFER,
        )
        before = timezone.now()
        data = self._get()
        self.assertEqual(data['symbol'], 'VNM')
        self.assertEqual(data['bids'], [])
        self.assertEqual(data['asks'], [])
        self.assertIsNone(data['spread'])
        self.assertEqual(data['data_quality'], 'unavailable')
        self.assertEqual(data['note'], 'orderbook_not_available')
        ts = datetime.fromisoformat(data['timestamp'])
        self.assertGreaterEqual(ts, before - timedelta(seconds=1))
        self.assertLessEqual(ts, timezone.now() + timedelta(seconds=1))

    @override_settings(DEPTH_CHART_WS_ENABLED=False)
    def test_flag_off_does_not_read_redis(self):
        self._set(
            bid="[{'price': 100000, 'qtty': 500}]",
            offer=GOOD_OFFER,
        )
        self._get()
        self.assertEqual(self.fake.hgetall_calls, [])

    # ---- AC7: shape parity voi consumer hien huu (BE-only) ----
    def test_response_shape_contract(self):
        expected = {'symbol', 'bids', 'asks', 'spread', 'timestamp', 'data_quality', 'note'}
        self._set(
            bid="[{'price': 100000, 'qtty': 500}]",
            offer=GOOD_OFFER,
        )
        self.assertEqual(set(self._get().keys()), expected)
        self.fake.mapping = {}
        self.assertEqual(set(self._get().keys()), expected)

    def test_levels_sorted_and_spread(self):
        self._set(
            bid="[{'price': 99900, 'qtty': 100}, {'price': 100000, 'qtty': 200}]",
            offer="[{'price': 100200, 'qtty': 100}, {'price': 100100, 'qtty': 300}]",
        )
        data = self._get()
        self.assertEqual([lv['price'] for lv in data['bids']], [100000.0, 99900.0])
        self.assertEqual([lv['price'] for lv in data['asks']], [100100.0, 100200.0])
        self.assertEqual(data['spread'], 100.0)

    def test_level_carries_size_equal_volume(self):
        self._set(
            bid="[{'price': 100000, 'qtty': 500}]",
            offer=GOOD_OFFER,
        )
        data = self._get()
        for level in data['bids'] + data['asks']:
            self.assertEqual(set(level.keys()), {'price', 'volume', 'size'})
            self.assertEqual(level['size'], level['volume'])


@unittest.skipUnless(
    os.environ.get('DEPTH_CHART_REDIS_INTEGRATION') == '1',
    'set DEPTH_CHART_REDIS_INTEGRATION=1 + REDIS_URL (db 3 staging) de chay integration',
)
@override_settings(DEPTH_CHART_WS_ENABLED=True)
class DepthChartRedisIntegrationTests(TestCase):
    """AC1 integration: seed Redis that ZZTEST, goi view that, teardown DEL + EXISTS 0."""

    KEY = 'vninvest:depth:ZZTEST'

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username='depth-0122-int', password='x')

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        reset_redis_client()

    def test_redis_integration_roundtrip(self):
        client = depth_source._get_redis_client()
        updated_at = timezone.now().isoformat()
        client.hset(
            self.KEY,
            mapping={
                'symbol': 'ZZTEST',
                'source': 'dnse_ws',
                'leader_fence': '0',
                'updated_at': updated_at,
                'bid': str([{'price': 100000, 'qtty': 500}]),
                'offer': str([{'price': 100100, 'qtty': 300}]),
            },
        )
        client.expire(self.KEY, 60)
        try:
            response = self.client.get(DEPTH_URL.format(symbol='ZZTEST'))
            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertEqual(
                data['bids'], [{'price': 100000.0, 'volume': 500, 'size': 500}]
            )
            self.assertEqual(
                data['asks'], [{'price': 100100.0, 'volume': 300, 'size': 300}]
            )
            self.assertEqual(data['spread'], 100.0)
            self.assertEqual(data['timestamp'], updated_at)
            self.assertEqual(data['data_quality'], 'realtime')
            self.assertEqual(data['note'], 'dnse_ws_top_price')
        finally:
            client.delete(self.KEY)
            self.assertEqual(client.exists(self.KEY), 0)
            reset_redis_client()
