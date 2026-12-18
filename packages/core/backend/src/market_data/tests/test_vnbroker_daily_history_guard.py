from types import SimpleNamespace
from unittest.mock import Mock, patch

import pandas as pd
from django.test import TestCase

from market_data.vnbroker_adapter import fetch_daily_history


class VnbrokerDailyHistoryGuardTests(TestCase):
    @patch.dict('os.environ', {'PROVIDER_ROUTING_V2_ENABLED': 'false'})
    @patch('market_data.vnbroker_adapter.import_module')
    def test_explicit_dnse_source_is_hard_disabled_and_never_reaches_provider(self, import_module_mock):
        with self.assertLogs('market_data.vnbroker_adapter', level='WARNING') as logs:
            result = fetch_daily_history('acb', days=5, source='DNSE')

        self.assertEqual(result, [])
        import_module_mock.assert_not_called()
        self.assertTrue(any('DNSE_DAILY_OHLCV_DISABLED' in line for line in logs.output))

    @patch.dict('os.environ', {'PROVIDER_ROUTING_V2_ENABLED': 'false'})
    @patch('market_data.vnbroker_adapter.import_module')
    @patch('market_data.vnbroker_adapter.get_active_config')
    @patch('market_data.vnbroker_adapter.get_soc_vnbroker_config')
    def test_runtime_dnse_source_falls_back_to_vci_for_daily_history(
        self,
        get_soc_vnbroker_config_mock,
        get_active_config_mock,
        import_module_mock,
    ):
        # Từ 2026-10-19 config SOC (control plane của console VNBroker) là nguồn
        # quyết định provider chính — `VnbrokerRuntimeConfig` chỉ còn là fallback
        # (audit Entry 384 F-26: trước đó config SOC không có hiệu lực runtime).
        # Kịch bản của test vẫn giữ nguyên: provider DNSE KHÔNG BAO GIỜ được dùng
        # cho daily OHLCV và phải log mã disable.
        get_soc_vnbroker_config_mock.return_value = {
            'preferred_provider': 'DNSE',
            'fallback_providers': [],
        }
        get_active_config_mock.return_value = SimpleNamespace(data_source='DNSE')

        quote_client = Mock()
        quote_client.history.return_value = pd.DataFrame([
            {
                'time': '2026-05-14',
                'open': 12.0,
                'high': 12.5,
                'low': 11.8,
                'close': 12.3,
                'volume': 4567,
            }
        ])
        quote_class = Mock(return_value=quote_client)
        import_module_mock.return_value = SimpleNamespace(Quote=quote_class)

        with self.assertLogs('market_data.vnbroker_adapter', level='WARNING') as logs:
            result = fetch_daily_history('acb', days=5)

        import_module_mock.assert_called_once_with('vnbroker.explorer.vci.quote')
        quote_class.assert_called_once_with(symbol='ACB')
        self.assertEqual(result[0]['source'], 'VCI')
        self.assertTrue(any('DNSE_DAILY_OHLCV_DISABLED' in line for line in logs.output))


class IntradayCandidateOrderCircuitTests(TestCase):
    def test_candidates_do_not_prefilter_by_circuit_open(self):
        # S2 constraint 1: acquire_probe is the only transition owner; candidate builder must not pre-filter by is_circuit_open.
        # S4: thứ tự theo bảng SSOT khi v2 bật; legacy giữ preferred-first.
        from market_data.provider_routing import routing_v2_enabled
        from market_data.vnbroker_adapter import _build_intraday_source_candidates

        expected = ['DNSE', 'VCI', 'KBS'] if routing_v2_enabled() else ['KBS', 'VCI', 'DNSE']
        with patch('market_data.vnbroker_adapter._provider_available', side_effect=lambda s: str(s).upper() != 'SSI'):
            with patch('market_data.vnbroker_adapter.is_circuit_open', side_effect=lambda s: str(s).upper() == 'KBS') as m:
                self.assertEqual(_build_intraday_source_candidates('KBS'), expected)
                m.assert_not_called()
            with patch('market_data.vnbroker_adapter.is_circuit_open', return_value=False) as m2:
                result = _build_intraday_source_candidates('KBS')
                self.assertEqual(result, expected)
                m2.assert_not_called()


class VnbrokerDailyHistoryRateLimitTests(TestCase):
    def _mock_quote_client(self, *, side_effect=None, return_value=None):
        quote_client = Mock()
        if side_effect is not None:
            quote_client.history.side_effect = side_effect
        else:
            quote_client.history.return_value = return_value
        quote_class = Mock(return_value=quote_client)
        return quote_class

    @patch('market_data.vnbroker_adapter.record_provider_success')
    @patch('market_data.vnbroker_adapter.record_provider_failure')
    @patch('market_data.vnbroker_adapter.is_probe_owner', return_value=False)
    @patch('market_data.vnbroker_adapter.acquire_probe', return_value=True)
    @patch('market_data.vnbroker_adapter.get_active_config', return_value=SimpleNamespace(data_source='VCI'))
    @patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={'preferred_provider': 'VCI', 'fallback_providers': ['KBS']})
    @patch('market_data.vnbroker_adapter.import_module')
    def test_fetch_daily_history_records_rate_limited_on_429(
        self,
        import_module_mock,
        _get_soc,
        _get_active_config,
        _acquire_probe,
        _is_probe_owner,
        record_failure_mock,
        _record_success_mock,
    ):
        exc = Exception('HTTP 429 Too Many Requests')
        exc.status_code = 429
        quote_class = self._mock_quote_client(side_effect=exc)
        import_module_mock.return_value = SimpleNamespace(Quote=quote_class)

        try:
            fetch_daily_history('acb', days=5, source='VCI')
        except Exception:
            # New impl may raise VnbrokerRateLimitError; that's fine for this assertion.
            pass

        found = False
        for c in record_failure_mock.call_args_list:
            args, kwargs = c
            if args[:2] == ('VCI', str(exc)) and kwargs.get('rate_limited') is True:
                found = True
                break
        self.assertTrue(found, record_failure_mock.call_args_list)

    @patch('market_data.vnbroker_adapter.record_provider_success')
    @patch('market_data.vnbroker_adapter.record_provider_failure')
    @patch('market_data.vnbroker_adapter.is_probe_owner', return_value=False)
    @patch('market_data.vnbroker_adapter.acquire_probe', return_value=True)
    @patch('market_data.vnbroker_adapter.get_active_config', return_value=SimpleNamespace(data_source='VCI'))
    @patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={'preferred_provider': 'VCI', 'fallback_providers': ['KBS']})
    @patch('market_data.vnbroker_adapter.import_module')
    def test_fetch_daily_history_records_rate_limited_on_418(
        self,
        import_module_mock,
        _get_soc,
        _get_active_config,
        _acquire_probe,
        _is_probe_owner,
        record_failure_mock,
        _record_success_mock,
    ):
        exc = Exception('teapot')
        exc.status_code = 418
        quote_class = self._mock_quote_client(side_effect=exc)
        import_module_mock.return_value = SimpleNamespace(Quote=quote_class)

        try:
            fetch_daily_history('acb', days=5, source='VCI')
        except Exception:
            pass

        found = False
        for c in record_failure_mock.call_args_list:
            args, kwargs = c
            if args[:2] == ('VCI', str(exc)) and kwargs.get('rate_limited') is True:
                found = True
                break
        self.assertTrue(found, record_failure_mock.call_args_list)

    @patch('market_data.vnbroker_adapter.record_provider_success')
    @patch('market_data.vnbroker_adapter.record_provider_failure')
    @patch('market_data.vnbroker_adapter.is_probe_owner', return_value=False)
    @patch('market_data.vnbroker_adapter.acquire_probe', return_value=True)
    @patch('market_data.vnbroker_adapter.get_active_config', return_value=SimpleNamespace(data_source='VCI'))
    @patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={'preferred_provider': 'VCI', 'fallback_providers': ['KBS']})
    @patch('market_data.vnbroker_adapter.import_module')
    def test_fetch_daily_history_records_rate_limited_on_phrase(
        self,
        import_module_mock,
        _get_soc,
        _get_active_config,
        _acquire_probe,
        _is_probe_owner,
        record_failure_mock,
        _record_success_mock,
    ):
        exc = Exception('Too Many Requests from upstream')
        quote_class = self._mock_quote_client(side_effect=exc)
        import_module_mock.return_value = SimpleNamespace(Quote=quote_class)

        try:
            fetch_daily_history('acb', days=5, source='VCI')
        except Exception:
            pass

        found = False
        for c in record_failure_mock.call_args_list:
            args, kwargs = c
            if args[:2] == ('VCI', str(exc)) and kwargs.get('rate_limited') is True:
                found = True
                break
        self.assertTrue(found, record_failure_mock.call_args_list)

    @patch('market_data.vnbroker_adapter.record_provider_success')
    @patch('market_data.vnbroker_adapter.record_provider_failure')
    @patch('market_data.vnbroker_adapter.is_probe_owner', return_value=False)
    @patch('market_data.vnbroker_adapter.acquire_probe', return_value=True)
    @patch('market_data.vnbroker_adapter.get_active_config', return_value=SimpleNamespace(data_source='VCI'))
    @patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={'preferred_provider': 'VCI', 'fallback_providers': ['KBS']})
    @patch('market_data.vnbroker_adapter.import_module')
    def test_fetch_daily_history_negative_no_rate_limit_on_bare_numbers(
        self,
        import_module_mock,
        _get_soc,
        _get_active_config,
        _acquire_probe,
        _is_probe_owner,
        record_failure_mock,
        _record_success_mock,
    ):
        for message in ('timeout after 429ms', 'connection refused port 4290', 'count 418 rows', 'code 4290', 'error 4290'):
            record_failure_mock.reset_mock()
            import_module_mock.reset_mock()
            quote_class = self._mock_quote_client(side_effect=Exception(message))
            import_module_mock.return_value = SimpleNamespace(Quote=quote_class)

            fetch_daily_history('acb', days=5, source='VCI')

            for call in record_failure_mock.call_args_list:
                self.assertNotEqual(call.kwargs.get('rate_limited'), True, msg=message)

    @patch('market_data.vnbroker_adapter.record_provider_success')
    @patch('market_data.vnbroker_adapter.record_provider_failure')
    @patch('market_data.vnbroker_adapter.is_probe_owner', return_value=False)
    @patch('market_data.vnbroker_adapter.acquire_probe', return_value=True)
    @patch('market_data.vnbroker_adapter.get_active_config', return_value=SimpleNamespace(data_source='VCI'))
    @patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={'preferred_provider': 'VCI', 'fallback_providers': ['KBS']})
    @patch('market_data.vnbroker_adapter.import_module')
    def test_fetch_daily_history_normal_error_not_rate_limited(
        self,
        import_module_mock,
        _get_soc,
        _get_active_config,
        _acquire_probe,
        _is_probe_owner,
        record_failure_mock,
        _record_success_mock,
    ):
        quote_class = self._mock_quote_client(side_effect=Exception('connection timeout'))
        import_module_mock.return_value = SimpleNamespace(Quote=quote_class)

        fetch_daily_history('acb', days=5, source='VCI')

        for call in record_failure_mock.call_args_list:
            self.assertNotEqual(call.kwargs.get('rate_limited'), True)

    @patch('market_data.vnbroker_adapter.record_provider_success')
    @patch('market_data.vnbroker_adapter.record_provider_failure')
    @patch('market_data.vnbroker_adapter.is_probe_owner', return_value=False)
    @patch('market_data.vnbroker_adapter.acquire_probe', return_value=True)
    @patch('market_data.vnbroker_adapter.get_active_config', return_value=SimpleNamespace(data_source='VCI'))
    @patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={'preferred_provider': 'VCI', 'fallback_providers': ['KBS']})
    @patch('market_data.vnbroker_adapter.import_module')
    def test_fetch_daily_history_rate_limit_no_fallback_to_kbs(
        self,
        import_module_mock,
        _get_soc,
        _get_active_config,
        _acquire_probe,
        _is_probe_owner,
        record_failure_mock,
        _record_success_mock,
    ):
        try:
            from market_data.vnbroker_adapter import VnbrokerRateLimitError
        except ImportError:
            self.fail('VnbrokerRateLimitError chưa tồn tại (RED contract)')

        exc = Exception('HTTP 429 Too Many Requests')
        exc.status_code = 429
        quote_class = self._mock_quote_client(side_effect=exc)
        import_module_mock.return_value = SimpleNamespace(Quote=quote_class)

        with self.assertRaises(VnbrokerRateLimitError):
            fetch_daily_history('acb', days=5, source='VCI')

        self.assertEqual(import_module_mock.call_count, 1)
        vci_calls = [call for call in record_failure_mock.call_args_list if call.args and call.args[0] == 'VCI']
        self.assertTrue(vci_calls)
        self.assertTrue(all(call.kwargs.get('rate_limited') is True for call in vci_calls))

    @patch('market_data.vnbroker_adapter.record_provider_success')
    @patch('market_data.vnbroker_adapter.record_provider_failure')
    @patch('market_data.vnbroker_adapter.is_probe_owner', return_value=False)
    @patch('market_data.vnbroker_adapter.acquire_probe', return_value=True)
    @patch('market_data.vnbroker_adapter.get_active_config', return_value=SimpleNamespace(data_source='VCI'))
    @patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={'preferred_provider': 'VCI', 'fallback_providers': ['KBS']})
    @patch('market_data.vnbroker_adapter.import_module')
    def test_fetch_daily_history_normal_error_falls_back_to_kbs(
        self,
        import_module_mock,
        _get_soc,
        _get_active_config,
        _acquire_probe,
        _is_probe_owner,
        record_failure_mock,
        _record_success_mock,
    ):
        failing_quote = self._mock_quote_client(side_effect=Exception('connection timeout'))
        kbs_rows = pd.DataFrame([
            {
                'time': '2026-05-14',
                'open': 12.0,
                'high': 12.5,
                'low': 11.8,
                'close': 12.3,
                'volume': 4567,
            }
        ])
        ok_quote = self._mock_quote_client(return_value=kbs_rows)

        def _import_side_effect(name):
            if name.endswith('.vci.quote'):
                return SimpleNamespace(Quote=failing_quote)
            if name.endswith('.kbs.quote'):
                return SimpleNamespace(Quote=ok_quote)
            raise AssertionError(f'unexpected import {name}')

        import_module_mock.side_effect = _import_side_effect

        result = fetch_daily_history('acb', days=5, source='VCI')

        self.assertEqual(import_module_mock.call_count, 2)
        self.assertEqual(result[0]['source'], 'KBS')
