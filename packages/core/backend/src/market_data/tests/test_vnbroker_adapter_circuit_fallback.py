"""S3 — fallback provider khi circuit mở (sau S1, probe VCI 1497/1498)."""
from datetime import timedelta
from unittest.mock import MagicMock, patch

import pandas as pd
from django.test import SimpleTestCase, TestCase
from django.utils import timezone

from market_data.vnbroker_adapter import fetch_price_board_snapshots_batch


def _df(symbol='TPB', price=12150.0):
    frame = pd.DataFrame([{
        'time': '2026-11-30', 'open': price, 'high': price,
        'low': price, 'close': price, 'volume': 1000,
    }])
    frame.attrs['symbol'] = symbol
    return frame


class CircuitFallbackTests(SimpleTestCase):
    def setUp(self):
        self.patches = [
            patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={}),
            patch('market_data.vnbroker_provider_health.get_soc_vnbroker_config',
                  return_value={'circuit_breaker_cooldown_seconds': 1}),
            patch('market_data.vnbroker_adapter.record_provider_success'),
            patch('market_data.vnbroker_adapter.record_provider_failure'),
        ]
        self.mocks = [p.start() for p in self.patches]
        self.success = self.mocks[2]
        self.failure = self.mocks[3]
        self.addCleanup(self._stop_patches)

    def _stop_patches(self):
        for p in self.patches:
            p.stop()

    @patch('market_data.vnbroker_adapter._resolve_realtime_source', return_value='VCI')
    @patch('market_data.vnbroker_adapter.is_circuit_open', return_value=False)
    @patch('market_data.vnbroker_adapter._load_quote_class')
    def test_primary_healthy_uses_primary_only(self, load_cls, _circuit, _source):
        quote_cls = MagicMock()
        quote_cls.fetch_multiple.return_value = [_df()]
        load_cls.return_value = quote_cls
        result = fetch_price_board_snapshots_batch(['TPB'])
        self.assertIn('TPB', result)
        self.assertEqual(load_cls.call_count, 1)
        self.assertEqual(load_cls.call_args.args[0], 'VCI')

    @patch('market_data.vnbroker_adapter._resolve_realtime_source', return_value='KBS')
    @patch('market_data.vnbroker_adapter._load_quote_class')
    def test_falls_back_to_vci_when_primary_circuit_open(self, load_cls, _source):
        def circuit(provider):
            return provider == 'KBS'
        with patch('market_data.vnbroker_adapter.is_circuit_open', side_effect=circuit):
            quote_cls = MagicMock()
            quote_cls.fetch_multiple.return_value = [_df()]
            load_cls.return_value = quote_cls
            result = fetch_price_board_snapshots_batch(['TPB'])
        self.assertIn('TPB', result)
        self.assertEqual(load_cls.call_args.args[0], 'VCI')
        self.assertEqual(load_cls.call_count, 1)
        self.failure.assert_not_called()
        self.success.assert_called_with('VCI')

    @patch('market_data.vnbroker_adapter._resolve_realtime_source', return_value='KBS')
    @patch('market_data.vnbroker_adapter.is_circuit_open', return_value=True)
    @patch('market_data.vnbroker_adapter._load_quote_class')
    def test_all_circuits_open_returns_empty_without_fetch(self, load_cls, _circuit, _source):
        self.assertEqual(fetch_price_board_snapshots_batch(['TPB']), {})
        load_cls.assert_not_called()
        self.failure.assert_not_called()

    @patch('market_data.vnbroker_adapter._resolve_realtime_source', return_value='DNSE')
    @patch('market_data.vnbroker_adapter.is_circuit_open', return_value=False)
    @patch('market_data.vnbroker_adapter._load_quote_class')
    def test_dnse_primary_is_overridden_to_vci(self, load_cls, _circuit, _source):
        quote_cls = MagicMock()
        quote_cls.fetch_multiple.return_value = [_df()]
        load_cls.return_value = quote_cls
        fetch_price_board_snapshots_batch(['TPB'])
        self.assertEqual(load_cls.call_args.args[0], 'VCI')


class HalfOpenTransitionTests(TestCase):
    @patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={})
    @patch('market_data.vnbroker_provider_health.get_soc_vnbroker_config',
           return_value={'circuit_breaker_cooldown_seconds': 1})
    @patch('market_data.vnbroker_adapter.record_provider_success')
    @patch('market_data.vnbroker_adapter.record_provider_failure')
    @patch('market_data.vnbroker_adapter._resolve_realtime_source', return_value='VCI')
    @patch('market_data.vnbroker_adapter._load_quote_class')
    def test_half_open_transition_is_real(
        self, load_cls, _source, _failure, _success, _soc, _health_soc,
    ):
        from market_data.models import VnbrokerProviderHealth

        row = VnbrokerProviderHealth.objects.create(
            provider='vci',  # _normalize() trong provider_health trả 'vci' khi lookup
            circuit_state=VnbrokerProviderHealth.CircuitStateChoices.OPEN,
            circuit_opened_at=timezone.now() - timedelta(hours=1),
        )
        quote_cls = MagicMock()
        quote_cls.fetch_multiple.return_value = [_df()]
        load_cls.return_value = quote_cls
        result = fetch_price_board_snapshots_batch(['TPB'])
        self.assertIn('TPB', result)
        row.refresh_from_db()
        self.assertEqual(
            row.circuit_state, VnbrokerProviderHealth.CircuitStateChoices.HALF_OPEN,
        )
