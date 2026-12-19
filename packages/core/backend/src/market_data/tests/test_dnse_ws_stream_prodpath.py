"""Production-path tests (B8 X1/X2): dùng vnbroker thật trong container, không connect mạng."""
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
