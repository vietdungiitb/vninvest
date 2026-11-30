"""S1 — lọc symbol phái sinh/trái phiếu TRƯỚC khi gọi provider batch."""
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from market_data.vnbroker_adapter import filter_fetchable_symbols


class BatchSymbolFilterTests(SimpleTestCase):
    def test_filters_derivative_and_bond_symbols(self):
        raw = ['TPB', '41B5G9000', 'CMWG2613', 'BAB122032', 'NT2']
        # fullmatch, không phải match — re.match('CMWG2613') khớp 'CMW' → lọt.
        self.assertEqual(filter_fetchable_symbols(raw), ['NT2', 'TPB'])

    def test_positive_control_valid_universe_untouched(self):
        valid = [f'{chr(65 + i // 26)}{chr(65 + i % 26)}' for i in range(676)]
        self.assertEqual(filter_fetchable_symbols(valid), valid)

    @patch('market_data.vnbroker_adapter.record_provider_success')
    @patch('market_data.vnbroker_adapter.record_provider_failure')
    @patch('market_data.vnbroker_provider_health.get_soc_vnbroker_config', return_value={})
    @patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={})
    @patch('market_data.vnbroker_adapter._load_quote_class')
    @patch('market_data.vnbroker_adapter.is_circuit_open', return_value=False)
    @patch('market_data.vnbroker_adapter._resolve_realtime_source', return_value='VCI')
    def test_batch_sends_only_fetchable_symbols_to_provider(
        self, _source_mock, _circuit_mock, load_cls_mock, _soc_mock,
        _health_soc_mock, _fail_mock, _success_mock,
    ):
        from market_data.vnbroker_adapter import fetch_price_board_snapshots_batch

        quote_cls = MagicMock()
        quote_cls.fetch_multiple.return_value = []
        load_cls_mock.return_value = quote_cls
        fetch_price_board_snapshots_batch(
            ['TPB', '41B5G9000', 'CMWG2613', 'BAB122032', 'NT2'],
        )
        sent = quote_cls.fetch_multiple.call_args.kwargs.get('symbols')
        self.assertEqual(sent, ['NT2', 'TPB'])
