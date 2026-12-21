NOTE (claim scope): file nay tam luu o evidence vi claim DNSE-WS-LIVE-FIX-1221 chua gom `market_data/tests/`.
Khi coordinator mo rong claim: copy ve `packages/core/backend/src/market_data/tests/` va chay
`market_data.tests.test_dnse_ws_stream_live_frames`.
"""Live-fix tests (DNSE-WS-LIVE-FIX-1221): real DNSE WS frame mapping, S7 depth schema, bridge dead-letter, E2E chain."""
import os
from datetime import datetime, timezone as dt_timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.conf import settings
from django.test import SimpleTestCase, TransactionTestCase

from market_data.dnse_ws_stream import DNSEWSService

VN_TZ = ZoneInfo('Asia/Ho_Chi_Minh')


class _MetricsRedis:
    def __init__(self):
        self.counters = {}

    def incrby(self, key, amount=1):
        self.counters[key] = self.counters.get(key, 0) + int(amount)
        return self.counters[key]


class _Writer:
    def __init__(self):
        self.ticks = []
        self.depths = []

    def enqueue_tick(self, symbol, fields, *, depth_fields=None):
        self.ticks.append((symbol, fields))
        return True

    def enqueue_depth(self, symbol, depth_fields):
        self.depths.append((symbol, depth_fields))
        return True


class BeatConfigTests(SimpleTestCase):
    def test_bridge_beat_has_no_expire_seconds(self):
        # live 2026-12-21: expiry made Celery discard bridge messages as "revoked"
        entry = settings.CELERY_BEAT_SCHEDULE['bridge-dnse-ws-ticks-5s']
        self.assertNotIn('expire_seconds', entry)


class FrameMappingTests(SimpleTestCase):
    def _svc(self):
        r = _MetricsRedis()
        svc = DNSEWSService(cfg={}, redis=r)
        w = _Writer()
        svc.writer = w
        return svc, w, r

    def test_trade_frame_go_time_dict_maps_canonical(self):
        svc, w, r = self._svc()
        frame = {
            'T': 't', 'symbol': 'VNM', 'matchPrice': 52.8, 'matchQtty': 100,
            'time': {'Seconds': 1766123456, 'Nanos': 789000000}, 'boardId': 'G1',
        }
        svc._on_message({'T': 't', 'data': frame})
        self.assertEqual(len(w.ticks), 1)
        symbol, fields = w.ticks[0]
        self.assertEqual(symbol, 'VNM')
        expected = datetime.fromtimestamp(1766123456.789, tz=dt_timezone.utc).astimezone(VN_TZ)
        self.assertEqual(fields['timestamp'], expected.isoformat())
        self.assertEqual(fields['time'], expected.strftime('%H:%M:%S'))
        self.assertEqual(fields['price'], '52.8')
        self.assertEqual(fields['volume'], '100')
        self.assertEqual(fields['match_type'], '')
        self.assertEqual(fields['source'], 'dnse_ws')
        self.assertEqual(r.counters.get('core:1:metrics:dnse_ws:frames_trade'), 1)

    def test_quote_frame_writes_depth_not_tick(self):
        svc, w, r = self._svc()
        frame = {
            'T': 'q', 'symbol': 'VNM',
            'bid': [{'price': 52.7, 'qtty': 100}], 'offer': [{'price': 52.9, 'qtty': 200}],
            'time': {'Seconds': 1766123456, 'Nanos': 0}, 'boardId': 'G1',
        }
        svc._on_message({'T': 'q', 'data': frame})
        self.assertEqual(w.ticks, [])
        self.assertEqual(len(w.depths), 1)
        symbol, depth = w.depths[0]
        self.assertEqual(symbol, 'VNM')
        self.assertIn('52.7', depth['bid'])
        self.assertIn('52.9', depth['offer'])
        self.assertTrue(depth['updated_at'])
        self.assertEqual(r.counters.get('core:1:metrics:dnse_ws:frames_quote'), 1)

    def test_unknown_frame_skipped_with_metric(self):
        svc, w, r = self._svc()
        svc._on_message({'T': 'x', 'data': {'symbol': 'VNM', 'foo': 'bar'}})
        self.assertEqual(w.ticks, [])
        self.assertEqual(w.depths, [])
        self.assertEqual(r.counters.get('core:1:metrics:dnse_ws:frames_skipped'), 1)

    def test_s7_depth_source_reads_written_hash(self):
        from market_serving import depth_source

        svc, w, _ = self._svc()
        now_s = int(datetime.now(dt_timezone.utc).timestamp())
        frame = {'T': 'q', 'symbol': 'VNM', 'bid': [{'price': 52.7, 'qtty': 100}],
                 'offer': [{'price': 52.9, 'qtty': 200}], 'time': {'Seconds': now_s, 'Nanos': 0}}
        svc._on_message({'T': 'q', 'data': frame})
        _, depth = w.depths[0]

        class _R:
            def hgetall(self, key):
                return depth

        with patch.object(depth_source, '_get_redis_client', return_value=_R()):
            snap = depth_source.get_depth_snapshot('VNM')
        self.assertEqual(snap['data_quality'], 'realtime')
        self.assertEqual(snap['bids'][0]['price'], 52.7)
        self.assertEqual(snap['asks'][0]['price'], 52.9)
        self.assertEqual(snap['bids'][0]['volume'], 100)


class BridgeDeadLetterTests(SimpleTestCase):
    def test_bad_entry_dead_letter_acked_good_entry_upserted(self):
        from market_data.dnse_ws_stream import BRIDGE_GROUP, bridge_consume_once, ensure_consumer_group
        from market_data.tests.test_dnse_ws_stream_runtime import FakeRedis

        r = FakeRedis()
        r.streams['vninvest:ticks:VNM'] = [
            ('1-0', {'symbol': 'VNM', 'timestamp': "{'Nanos': 1, 'Seconds': 2}",
                     'price': 'x', 'volume': 'y', 'source': 'dnse_ws'}),
            ('2-0', {'symbol': 'VNM', 'timestamp': '2026-12-21T09:00:01+07:00', 'time': '09:00:01',
                     'price': '85000', 'volume': '100', 'side': 'buy',
                     'match_type': 'NormalMatch', 'source': 'dnse_ws'}),
        ]
        ensure_consumer_group(r, 'vninvest:ticks:VNM', BRIDGE_GROUP)
        upserted = []
        with patch('market_data.dnse_ws_stream._upsert_tick_rows',
                   side_effect=lambda rows: (upserted.extend(rows) or len(rows))):
            stats = bridge_consume_once(r, consumer='c1', block_ms=None,
                                        stream_keys=['vninvest:ticks:VNM'])
        self.assertEqual(stats['dead_letter'], 1)
        self.assertEqual(stats['upserted'], 1)
        self.assertEqual(len(upserted), 1)
        g = r.groups[('vninvest:ticks:VNM', BRIDGE_GROUP)]
        self.assertEqual(g['pending'], {})


class RealRedisChainTests(TransactionTestCase):
    """writer -> real Redis stream -> bridge -> IntradayTick. Only on a test Redis DB."""

    def test_writer_stream_bridge_db_chain(self):
        if os.environ.get('DNSE_LIVE_FIX_REAL_REDIS') != '1':
            self.skipTest('DNSE_LIVE_FIX_REAL_REDIS not enabled')
        # safety: never touch the live db3
        self.assertIn('/15', str(settings.REDIS_URL))
        from market_data.dnse_ws_stream import (BRIDGE_GROUP, StreamWriteItem, StreamWriter,
                                                _redis_client, bridge_consume_once)
        from market_data.models import IntradayTick

        symbol = 'ZZTEST'
        r = _redis_client()
        stream_key = f'vninvest:ticks:{symbol}'
        r.delete(stream_key)
        writer = StreamWriter(r, maxlen=50)
        try:
            writer._write_one(StreamWriteItem(symbol=symbol, fields={
                'symbol': symbol, 'timestamp': '2026-12-21T09:00:01+07:00', 'time': '09:00:01',
                'price': '85000', 'volume': '100', 'side': 'buy', 'match_type': 'NormalMatch',
                'source': 'dnse_ws', 'leader_fence': '1',
            }))
            bridge_consume_once(r, group=BRIDGE_GROUP, consumer='e2e', block_ms=None,
                                stream_keys=[stream_key])
            row = IntradayTick.objects.filter(symbol=symbol, source='dnse_ws').first()
            self.assertIsNotNone(row)
            self.assertEqual(str(row.price), '85000.00')
            self.assertEqual(row.volume, 100)
        finally:
            r.delete(stream_key)
            IntradayTick.objects.filter(symbol=symbol).delete()