"""Live-fix 23/12 (DNSE-WS-LIVE-FIX-1221): bridge starvation queue + trade_extra side/match_type."""
from django.test import SimpleTestCase


class _RedisStub:
    def __init__(self):
        self.counters = {}

    def incrby(self, key, amount=1):
        self.counters[key] = self.counters.get(key, 0) + int(amount)
        return self.counters[key]


class _WriterStub:
    def __init__(self):
        self.ticks = []

    def enqueue_tick(self, symbol, fields, *, depth_fields=None):
        self.ticks.append((symbol, fields))
        return True


def _service():
    from market_data.dnse_ws_stream import DNSEWSService

    svc = DNSEWSService(
        cfg={'hot_symbols': ['VNM'], 'boards': ['G1'], 'channels_per_symbol': 2},
        redis=_RedisStub(),
    )
    writer = _WriterStub()
    svc.writer = writer
    return svc, writer


class BridgeQueueRoutingTests(SimpleTestCase):
    def test_bridge_route_is_realtime_stream(self):
        from vninvest_core.celery import app
        from vninvest_core.queue_policy import SCHEDULER_QUEUE_MAP, TASK_ROUTES

        self.assertEqual(TASK_ROUTES['market_data.tasks.bridge_dnse_ws_ticks']['queue'], 'realtime_stream')
        self.assertEqual(SCHEDULER_QUEUE_MAP['bridge-dnse-ws-ticks-5s'], 'realtime_stream')
        route = app.amqp.router.route({}, 'market_data.tasks.bridge_dnse_ws_ticks')
        self.assertEqual(getattr(route.get('queue'), 'name', route.get('queue')), 'realtime_stream')

    def test_subscription_uses_trade_extra_only(self):
        svc, _ = _service()
        batches = svc._subscription_batches()
        self.assertEqual(batches[0]['channels'], ['trade_extra', 'quote'])
        self.assertNotIn('trade', batches[0]['channels'])


class SessionMappingTests(SimpleTestCase):
    def _tick(self, **over):
        svc, writer = _service()
        frame = {
            'T': 'te', 'symbol': 'VNM', 'side': 'SELL', 'matchPrice': 52.8, 'matchQtty': 100,
            'tradingSessionId': '40', 'time': {'Seconds': 1797914617, 'Nanos': 0},
        }
        frame.update(over)
        svc._on_message({'T': frame['T'], 'data': frame})
        self.assertEqual(len(writer.ticks), 1)
        return writer.ticks[0][1]

    def test_trading_session_id_mapping(self):
        for sid, expected in (('10', 'ATO'), ('30', 'ATC'), ('40', 'NormalMatch'), ('80', 'HALT'), ('99', 'CLOSED')):
            with self.subTest(sid=sid):
                self.assertEqual(self._tick(tradingSessionId=sid)['match_type'], expected)

    def test_side_from_te_frame(self):
        self.assertEqual(self._tick(tradingSessionId='40')['side'], 'sell')
        self.assertEqual(self._tick(tradingSessionId='10')['side'], 'sell')  # raw; bridge normalizes
        self.assertEqual(self._tick(tradingSessionId='80')['side'], '')
        self.assertEqual(self._tick(tradingSessionId='99')['side'], '')


class BridgeSideNormalizationTests(SimpleTestCase):
    def _row(self, **over):
        from market_data.dnse_ws_stream import _build_tick_row_from_stream

        fields = {
            'symbol': 'VNM', 'timestamp': '2026-12-21T10:00:00+07:00', 'time': '10:00:00',
            'price': '52.8', 'volume': '100', 'side': 'sell', 'match_type': 'NormalMatch',
            'source': 'dnse_ws', 'leader_fence': '1',
        }
        fields.update(over)
        return _build_tick_row_from_stream('VNM', '1-0', fields)

    def test_auction_match_types_force_unknown(self):
        self.assertEqual(self._row(match_type='ATO')['side'], 'UNKNOWN')
        self.assertEqual(self._row(match_type='ATC')['side'], 'UNKNOWN')

    def test_continuous_keeps_side(self):
        self.assertEqual(self._row()['side'], 'SELL')

    def test_time_fallback_ato_window_unknown(self):
        self.assertEqual(self._row(timestamp='2026-12-21T09:05:00+07:00')['side'], 'UNKNOWN')