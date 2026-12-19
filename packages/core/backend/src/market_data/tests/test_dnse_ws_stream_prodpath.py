"""Production-path tests (B8 X1/X2, R2-B1): dùng vnbroker thật trong container, không connect mạng."""
import asyncio
from unittest.mock import patch

from django.test import SimpleTestCase

from market_data.dnse_ws_stream import DNSEWSService


class RealVnbrokerClientPathTests(SimpleTestCase):
    def _real_client_classes(self):
        try:
            from vnbroker.connector.dnse.core.config import DNSEConfig
            from vnbroker.connector.dnse.websocket import DNSEWebSocketClient
        except Exception as exc:
            self.skipTest(f'vnbroker not installed: {exc}')
        return DNSEConfig, DNSEWebSocketClient

    def test_build_vnbroker_client_constructs_real_client(self):
        # X1: constructor must accept DNSEConfig (vnbroker 3.11.0 real signature)
        DNSEConfig, DNSEWebSocketClient = self._real_client_classes()
        from market_data.dnse_ws_stream import _build_vnbroker_client

        client = _build_vnbroker_client(api_key='k', api_secret='s', on_message=lambda m: None)
        self.assertIsInstance(client, DNSEWebSocketClient)
        # config must carry creds (no network)
        self.assertEqual(client._config.api_key, 'k')
        self.assertEqual(client._config.api_secret, 's')

    def test_subscription_builder_matches_real_wire_names(self):
        # X2: wire format must match real client (_wire_names)
        DNSEConfig, DNSEWebSocketClient = self._real_client_classes()
        svc = DNSEWSService(cfg={
            'hot_symbols': ['VNM', 'VCB'], 'boards': ['G1'], 'channels_per_symbol': 2, 'max_symbols_per_conn': 50,
            'enabled': True, 'session_only': False,
        }, redis=object())
        batches = svc._subscription_batches()
        self.assertTrue(batches)
        # verify against real client's wire name builder
        real = DNSEWebSocketClient(DNSEConfig(api_key='k', api_secret='s'))
        for b in batches:
            channels = b['channels']
            symbols = b['symbols']
            board_id = b.get('board_id', 'G1')
            wire = real._wire_names(channels, board_id=board_id, resolution=None, market_index=None, product_group_id=None)
            self.assertEqual(wire, ['tick.G1.json', 'top_price.G1.json'])
            self.assertEqual(symbols, ['VNM', 'VCB'])


class RealFrameDispatchTests(SimpleTestCase):
    """R2-B1: decoded data frames from the real client must reach the service writer."""

    def _real_client_classes(self):
        try:
            from vnbroker.connector.dnse.core.config import DNSEConfig
            from vnbroker.connector.dnse.websocket import DNSEWebSocketClient
        except Exception as exc:
            self.skipTest(f'vnbroker not installed: {exc}')
        return DNSEConfig, DNSEWebSocketClient

    def test_real_client_data_frame_reaches_service_writer(self):
        _, DNSEWebSocketClient = self._real_client_classes()
        from market_data.dnse_ws_stream import DNSEWSService, _build_vnbroker_client

        captured = []

        class _Writer:
            def enqueue_tick(self, symbol, fields, *, depth_fields=None):
                captured.append((symbol, fields, depth_fields))
                return True

        svc = DNSEWSService(cfg={'enabled': True, 'session_only': False, 'hot_symbols': ['VNM']}, redis=object())
        svc.writer = _Writer()
        client = _build_vnbroker_client(api_key='k', api_secret='s', on_message=svc._on_message)
        self.assertIsInstance(client, DNSEWebSocketClient)

        # control frame: watchdog stamped, no tick delivered
        asyncio.run(client._handle_message({'action': 'pong'}))
        self.assertGreater(svc._last_frame_ts, 0)
        self.assertEqual(captured, [])

        # decoded data frame: _dispatch_data -> _message_handler -> service -> writer
        frame = {'T': 'trade', 'symbol': 'VNM', 'price': 85000, 'qtty': 100,
                 'side': 'B', 'time': 1766123456789, 'boardId': 'G1'}
        asyncio.run(client._handle_message(frame))
        self.assertEqual(len(captured), 1)
        symbol, fields, _depth = captured[0]
        self.assertEqual(symbol, 'VNM')
        self.assertEqual(fields['price'], '85000')
        self.assertEqual(fields['volume'], '100')
        self.assertEqual(fields['source'], 'dnse_ws')
