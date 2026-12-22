"""DNSE-WS-PROVENANCE-FIX-1222: REST cache-miss publish khong duoc gan nhan dnse_ws.

PR #747 (live-fix-2) gan `source='dnse_ws'` + `leader_fence` trong
`_publish_intraday_stream` (duong REST cache-miss) lam bridge di nhanh
`ws:{symbol}:{entry_id}` thay vi `rest:` dedup -> ~2585 row / 215 duplicate groups
ngay 22/12. WS writer that `_build_stream_fields` van giu `source='dnse_ws'`.
"""
import os
import socket
from unittest.mock import patch

from django.conf import settings
from django.test import SimpleTestCase, TransactionTestCase


class _FakeRedis:
    def __init__(self):
        self.added = []
        self.gets = []

    def get(self, key):
        self.gets.append(key)
        return None

    def xadd(self, key, fields, maxlen=None, approximate=None):
        self.added.append((key, dict(fields)))


class _R:
    def incrby(self, key, amount=1):
        return amount


class _ConsumerRedis:
    def __init__(self):
        self.consumers = []
        self.claimed = False

    def scan_iter(self, match=None, count=None):
        return [b'vninvest:ticks:ZZCONS']

    def xautoclaim(self, key, group, consumer, **kwargs):
        self.consumers.append(consumer)
        self.claimed = True
        return ('0-0', [], [])

    def xreadgroup(self, group, consumer, streams, count=None, block=None):
        self.consumers.append(consumer)
        return []


class PublishSourceTests(SimpleTestCase):
    def _trades(self):
        return [{
            'timestamp': '2026-12-22T10:17:01.576000', 'time': '10:17:01',
            'price': 53.5, 'volume': 100, 'side': 'sell', 'match_type': 'NormalMatch',
        }]

    def test_publish_intraday_stream_does_not_label_dnse_ws(self):
        from market_data.vnbroker_adapter import _publish_intraday_stream

        r = _FakeRedis()
        with patch('redis.from_url', return_value=r):
            _publish_intraday_stream('VNM', self._trades())
        self.assertEqual(len(r.added), 1)
        key, fields = r.added[0]
        self.assertEqual(key, 'vninvest:ticks:VNM')
        self.assertEqual(fields['source'], 'rest')
        self.assertNotIn('leader_fence', fields)
        self.assertEqual(r.gets, [])
        self.assertEqual(fields['match_type'], 'NormalMatch')

    def test_publish_rejects_dnse_ws_from_rest_caller(self):
        from market_data.vnbroker_adapter import _publish_intraday_stream

        r = _FakeRedis()
        with patch('redis.from_url', return_value=r), \
             self.assertLogs('market_data.vnbroker_adapter', level='WARNING') as logs:
            _publish_intraday_stream('VNM', self._trades(), source='DNSE_WS')
        self.assertEqual(r.added[0][1]['source'], 'rest')
        self.assertNotIn('leader_fence', r.added[0][1])
        self.assertTrue(any('dnse_ws' in msg for msg in logs.output))

    def test_fetch_intraday_tape_passes_rest_native_source(self):
        import pandas as pd

        from market_data import vnbroker_adapter

        frame = pd.DataFrame([{
            'time': '2026-12-22 10:17:01', 'price': 53.5, 'volume': 100,
            'side': 'sell', 'match_type': 'NormalMatch',
        }])
        for native, expected in (('VCI', 'rest_vci'), (None, 'rest_native')):
            with self.subTest(native=native):
                calls = []
                with patch.object(vnbroker_adapter, 'cache') as mock_cache, \
                     patch.object(vnbroker_adapter, '_fetch_intraday_frame', return_value=(frame, native)), \
                     patch.object(vnbroker_adapter, '_publish_intraday_stream',
                                  side_effect=lambda sym, trades, **kw: calls.append((sym, kw))):
                    mock_cache.get.return_value = None
                    vnbroker_adapter.fetch_intraday_tape('VNM')
                self.assertEqual(calls, [('VNM', {'source': expected})])

    def test_default_consumer_name_has_no_pid(self):
        from market_data import dnse_ws_stream

        r = _ConsumerRedis()
        with patch.object(dnse_ws_stream, 'ensure_consumer_group'):
            dnse_ws_stream.bridge_consume_once(r, block_ms=None)
        expected = f'bridge-{socket.gethostname()}'
        self.assertTrue(r.claimed)
        self.assertEqual(set(r.consumers), {expected})

    def test_frames_skipped_log_throttled(self):
        from market_data import dnse_ws_stream

        clock = [1000.0]
        svc = dnse_ws_stream.DNSEWSService(cfg={}, redis=_R(), now_fn=lambda: clock[0])
        frame = {'T': 'status', 'symbol': 'VNM', 'secret_value': 'SENTINEL_SECRET_VALUE'}
        with patch.object(dnse_ws_stream, '_last_skipped_log_ts', None), \
             self.assertLogs('market_data.dnse_ws_stream', level='INFO') as logs:
            svc._on_message(frame)
            clock[0] = 1059.0
            svc._on_message(frame)
            self.assertEqual(len(logs.output), 1)
            clock[0] = 1061.0
            svc._on_message(frame)
            self.assertEqual(len(logs.output), 2)
        for msg in logs.output:
            self.assertIn('frames_skipped', msg)
            self.assertIn('status', msg)
            self.assertIn('secret_value', msg)
            self.assertNotIn('SENTINEL_SECRET_VALUE', msg)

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
    """REST publish / WS writer -> Redis db15 stream -> bridge -> IntradayTick."""

    @staticmethod
    def _decode_fields(raw):
        return {k.decode() if isinstance(k, (bytes, bytearray)) else k:
                v.decode() if isinstance(v, (bytes, bytearray)) else v for k, v in raw.items()}

    def _setup_chain(self, symbol):
        if os.environ.get('DNSE_LIVE_FIX_REAL_REDIS') != '1':
            self.skipTest('DNSE_LIVE_FIX_REAL_REDIS not enabled')
        self.assertIn('/15', str(settings.REDIS_URL))
        from market_data.dnse_ws_stream import BRIDGE_GROUP, _redis_client, bridge_consume_once
        from market_data.models import IntradayTick

        r = _redis_client()
        stream_key = f'vninvest:ticks:{symbol}'
        r.delete(stream_key)
        IntradayTick.objects.filter(symbol=symbol).delete()
        return r, stream_key, bridge_consume_once, BRIDGE_GROUP, IntradayTick

    def test_rest_publish_to_bridge_db_chain(self):
        from market_data.dnse_ws_stream import _build_tick_row_from_stream
        from market_data.vnbroker_adapter import _publish_intraday_stream

        symbol = 'ZZPUB15'
        r, stream_key, consume, group, IntradayTick = self._setup_chain(symbol)
        trades = [{
            'timestamp': '2026-12-22T10:17:01+07:00', 'time': '10:17:01',
            'price': 53.5, 'volume': 100, 'side': 'sell', 'match_type': 'NormalMatch',
        }]
        try:
            keys = []
            for _ in range(2):
                _publish_intraday_stream(symbol, trades)
                entry_id, raw = r.xrange(stream_key)[-1]
                fields = self._decode_fields(raw)
                self.assertTrue(fields.get('source', '').startswith('rest'))
                self.assertNotIn('leader_fence', fields)
                key = _build_tick_row_from_stream(
                    symbol, entry_id.decode() if isinstance(entry_id, (bytes, bytearray)) else str(entry_id),
                    fields)['dedup_key']
                keys.append(key)
                consume(r, group=group, consumer='e2e-pub', block_ms=None, stream_keys=[stream_key])
            self.assertTrue(keys[0].startswith('rest:'))
            self.assertEqual(keys[0], keys[1])
            rows = list(IntradayTick.objects.filter(symbol=symbol))
            self.assertEqual(len(rows), 1)
            self.assertEqual(str(rows[0].price), '53.50')
            self.assertNotEqual(rows[0].source, 'dnse_ws')
            self.assertEqual(rows[0].dedup_key, keys[0])
        finally:
            r.delete(stream_key)
            IntradayTick.objects.filter(symbol=symbol).delete()

    def test_ws_writer_to_bridge_db_chain(self):
        from market_data.dnse_ws_stream import DNSEWSService, StreamWriter

        symbol = 'ZZWS15'
        r, stream_key, consume, group, IntradayTick = self._setup_chain(symbol)
        try:
            svc = DNSEWSService(cfg={}, redis=r)
            fields = svc._build_stream_fields(symbol, {
                'symbol': symbol, 'time': {'Seconds': 1797914617, 'Nanos': 0},
                'matchPrice': 53.5, 'matchQtty': 100, 'side': 'sell', 'matchType': 'NormalMatch',
            })
            self.assertEqual(fields['source'], 'dnse_ws')
            writer = StreamWriter(r)
            writer.enqueue_tick(symbol, fields)
            writer._write_one(writer.q.get_nowait())
            entry_id, _ = r.xrange(stream_key)[0]
            consume(r, group=group, consumer='e2e-ws', block_ms=None, stream_keys=[stream_key])
            row = IntradayTick.objects.get(symbol=symbol)
            self.assertEqual(row.source, 'dnse_ws')
            self.assertEqual(row.dedup_key, f'ws:{symbol}:{entry_id.decode()}')
        finally:
            r.delete(stream_key)
            IntradayTick.objects.filter(symbol=symbol).delete()
