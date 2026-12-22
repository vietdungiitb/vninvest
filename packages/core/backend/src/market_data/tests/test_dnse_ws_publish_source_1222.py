"""live-fix-2 (2026-12-22): XADD tick phi WS phai co source/leader_fence.

Bang chung live: cac entry `vninvest:ticks:VNM` 10:17/11:28 co ISO timestamp,
price/side/match_type=NormalMatch nhung KHONG co `source` -> bridge gan `rest`
va di dedup `rest:` thay vi `ws:{symbol}:{entry}`. Diem lech la XADD cua
`_publish_intraday_stream`, khong phai `_build_stream_fields` (da co source).
"""
import os

from django.conf import settings
from django.test import SimpleTestCase, TransactionTestCase


class _FakeRedis:
    def __init__(self, fence=3):
        self.added = []
        self.fence = str(fence)

    def get(self, key):
        return self.fence if key == 'dnse:ws:fence' else None

    def xadd(self, key, fields, maxlen=None, approximate=None):
        self.added.append((key, dict(fields)))


class PublishSourceTests(SimpleTestCase):
    def test_publish_intraday_stream_xadd_carries_source_and_fence(self):
        from unittest.mock import patch

        from market_data.vnbroker_adapter import _publish_intraday_stream

        r = _FakeRedis()
        trades = [{
            'timestamp': '2026-12-22T10:17:01.576000', 'time': '10:17:01',
            'price': 53.5, 'volume': 100, 'side': 'sell', 'match_type': 'NormalMatch',
        }]
        with patch('redis.from_url', return_value=r):
            _publish_intraday_stream('VNM', trades)
        self.assertEqual(len(r.added), 1)
        key, fields = r.added[0]
        self.assertEqual(key, 'vninvest:ticks:VNM')
        self.assertEqual(fields['source'], 'dnse_ws')
        self.assertEqual(fields['leader_fence'], '3')
        self.assertEqual(fields['match_type'], 'NormalMatch')

    def test_bridge_uses_ws_dedup_for_labelled_entry(self):
        from market_data.dnse_ws_stream import _build_tick_row_from_stream

        row = _build_tick_row_from_stream('VNM', '1797914617687-0', {
            'symbol': 'VNM', 'timestamp': '2026-12-22T10:17:01+07:00',
            'price': '53.5', 'volume': '100', 'side': 'sell',
            'match_type': 'NormalMatch', 'source': 'dnse_ws', 'leader_fence': '3',
        })
        self.assertIsNotNone(row)
        self.assertEqual(row['dedup_key'], 'ws:VNM:1797914617687-0')

    def test_flat_top_price_frame_writes_s7_depth_fields(self):
        """Frame that dai dien top_price that (bid/offer top-level, qtty)."""
        from market_data.dnse_ws_stream import DNSEWSService

        class _Writer:
            def __init__(self):
                self.depths = []

            def enqueue_depth(self, symbol, depth_fields):
                self.depths.append((symbol, depth_fields))
                return True

        class _R:
            def incrby(self, key, amount=1):
                return amount

        svc = DNSEWSService(cfg={}, redis=_R())
        w = _Writer()
        svc.writer = w
        svc._on_message({'T': 'q', 'data': {
            'T': 'q', 'symbol': 'VNM', 'boardId': 'G1',
            'bid': [{'price': 53.4, 'qtty': 1200}],
            'offer': [{'price': 53.5, 'qtty': 800}],
            'time': {'Seconds': 1797914617, 'Nanos': 0},
        }})
        self.assertEqual(len(w.depths), 1)
        _, depth = w.depths[0]
        self.assertEqual(depth['source'], 'dnse_ws')
        self.assertIn('53.4', depth['bid'])
        self.assertIn('53.5', depth['offer'])
        self.assertTrue(depth['updated_at'])


class RealRedisPublishChainTests(TransactionTestCase):
    """_publish_intraday_stream -> Redis db15 stream -> bridge -> IntradayTick."""

    def test_publish_to_bridge_db_chain(self):
        if os.environ.get('DNSE_LIVE_FIX_REAL_REDIS') != '1':
            self.skipTest('DNSE_LIVE_FIX_REAL_REDIS not enabled')
        self.assertIn('/15', str(settings.REDIS_URL))
        from market_data.dnse_ws_stream import BRIDGE_GROUP, _redis_client, bridge_consume_once
        from market_data.models import IntradayTick
        from market_data.vnbroker_adapter import _publish_intraday_stream

        symbol = 'ZZPUB15'
        r = _redis_client()
        stream_key = f'vninvest:ticks:{symbol}'
        r.delete(stream_key)
        IntradayTick.objects.filter(symbol=symbol).delete()
        try:
            _publish_intraday_stream(symbol, [{
                'timestamp': '2026-12-22T10:17:01+07:00', 'time': '10:17:01',
                'price': 53.5, 'volume': 100, 'side': 'sell', 'match_type': 'NormalMatch',
            }])
            entry_id, raw = r.xrange(stream_key)[0]
            fields = {k.decode() if isinstance(k, bytes) else k:
                      v.decode() if isinstance(v, bytes) else v for k, v in raw.items()}
            self.assertEqual(fields.get('source'), 'dnse_ws')
            self.assertTrue(fields.get('leader_fence', '').isdigit())
            bridge_consume_once(r, group=BRIDGE_GROUP, consumer='e2e-pub', block_ms=None,
                                stream_keys=[stream_key])
            row = IntradayTick.objects.get(symbol=symbol, source='dnse_ws')
            self.assertEqual(str(row.price), '53.50')
            self.assertEqual(row.dedup_key, f'ws:{symbol}:{entry_id.decode()}')
        finally:
            r.delete(stream_key)
            IntradayTick.objects.filter(symbol=symbol).delete()
