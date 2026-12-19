"""S4 ROUTING-BY-STRENGTH-0121: bảng SSOT provider routing + sanitize + wiring.

RED-on-old-code: module `market_data.provider_routing` chưa tồn tại ở baseline
`5b10f733d` => import fail (ImportError) là dạng RED trung thực; sau khi thêm
module, các test wiring đo hành vi v2 (flag bật tường minh) và legacy (mặc định
TESTING flag OFF).
"""
import os
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

import pandas as pd
from django.test import SimpleTestCase

V2_ON = {'PROVIDER_ROUTING_V2_ENABLED': 'true'}
V2_OFF = {'PROVIDER_ROUTING_V2_ENABLED': 'false'}


def _ohlcv_frame():
    return pd.DataFrame([{
        'time': '2026-12-18', 'open': 12.0, 'high': 12.5,
        'low': 11.8, 'close': 12.3, 'volume': 4567,
    }])


class RoutingTableTests(SimpleTestCase):
    """AC1/AC4/AC5: bảng SSOT đúng 8 domain + đúng thứ tự."""

    def test_domain_provider_routing_has_eight_domains_and_exact_order(self):
        from market_data.provider_routing import DOMAIN_PROVIDER_ROUTING

        self.assertEqual(set(DOMAIN_PROVIDER_ROUTING), {
            'intraday', 'intraday_tape_history', 'daily', 'price_board',
            'company', 'financials', 'corporate_actions', 'listing',
        })
        self.assertEqual(DOMAIN_PROVIDER_ROUTING['intraday'], ('DNSE', 'VCI', 'KBS'))
        self.assertEqual(DOMAIN_PROVIDER_ROUTING['intraday_tape_history'], ('DNSE',))
        self.assertEqual(DOMAIN_PROVIDER_ROUTING['daily'], ('VCI', 'KBS'))
        self.assertEqual(DOMAIN_PROVIDER_ROUTING['price_board'], ('VCI', 'KBS'))
        self.assertEqual(DOMAIN_PROVIDER_ROUTING['company'], ('KBS', 'VCI'))
        self.assertEqual(DOMAIN_PROVIDER_ROUTING['financials'], ('KBS', 'VCI'))
        self.assertEqual(DOMAIN_PROVIDER_ROUTING['corporate_actions'], ('VCI',))
        self.assertEqual(DOMAIN_PROVIDER_ROUTING['listing'], ('VCI', 'KBS', 'DNSE'))

    def test_intraday_tape_history_single_dnse(self):
        from market_data.provider_routing import get_provider_chain

        self.assertEqual(get_provider_chain('intraday_tape_history'), ['DNSE'])

    def test_corporate_actions_chain_only_vci(self):
        from market_data.provider_routing import get_provider_chain

        self.assertEqual(get_provider_chain('corporate_actions'), ['VCI'])
        # preferred KBS/DNSE không thể mở rộng domain single-provider.
        with self.assertLogs('market_data.provider_routing', level='WARNING'):
            self.assertEqual(get_provider_chain('corporate_actions', preferred='KBS'), ['VCI'])

    def test_listing_chain_order_vci_kbs_dnse(self):
        from market_data.provider_routing import get_provider_chain

        self.assertEqual(get_provider_chain('listing'), ['VCI', 'KBS', 'DNSE'])


class GetProviderChainSanitizeTests(SimpleTestCase):
    """AC3/AC9: config tay sai => fail-closed về provider hợp lệ đầu bảng + log."""

    def test_dnse_forbidden_in_daily_company_financials(self):
        from market_data.provider_routing import DOMAIN_PROVIDER_ROUTING, get_provider_chain

        for domain in ('daily', 'company', 'financials'):
            with self.subTest(domain=domain):
                with self.assertLogs('market_data.provider_routing', level='WARNING') as logs:
                    chain = get_provider_chain(domain, preferred='DNSE')
                self.assertNotIn('DNSE', chain)
                # Đường dương tính (L-V04): provider hợp lệ đầu bảng vẫn chạy.
                self.assertEqual(chain, list(DOMAIN_PROVIDER_ROUTING[domain]))
                self.assertEqual(chain[0], DOMAIN_PROVIDER_ROUTING[domain][0])
                self.assertTrue(any('PROVIDER_ROUTING_DNSE_FORBIDDEN' in line for line in logs.output))

    def test_get_provider_chain_filters_unknown_and_unavailable(self):
        from market_data.provider_routing import get_provider_chain

        with self.assertLogs('market_data.provider_routing', level='WARNING') as logs:
            chain = get_provider_chain(
                'daily',
                preferred='BOGUS',
                soc_config={'preferred_provider': 'NOPE', 'fallback_providers': ['SSI']},
            )
        self.assertEqual(chain, ['VCI', 'KBS'])
        joined = '\n'.join(logs.output)
        self.assertIn('PROVIDER_ROUTING_UNSUPPORTED', joined)   # BOGUS/NOPE
        self.assertIn('PROVIDER_ROUTING_CONFIG_IGNORED', joined)  # SSI ngoài bảng

    def test_unknown_domain_returns_empty_and_logs(self):
        from market_data.provider_routing import get_provider_chain

        with self.assertLogs('market_data.provider_routing', level='WARNING') as logs:
            self.assertEqual(get_provider_chain('bogus_domain'), [])
        self.assertTrue(any('PROVIDER_ROUTING_UNKNOWN_DOMAIN' in line for line in logs.output))

    def test_preferred_provider_legacy_compat_is_filter_not_reorder(self):
        from market_data.provider_routing import get_provider_chain

        # preferred hợp lệ thứ 2 trong chain KHÔNG được kéo lên đầu.
        self.assertEqual(get_provider_chain('daily', preferred='KBS'), ['VCI', 'KBS'])
        self.assertEqual(get_provider_chain('company', preferred='KBS'), ['KBS', 'VCI'])

    def test_config_wrong_dnse_fail_closed_and_log(self):
        from market_data.provider_routing import get_provider_chain

        with self.assertLogs('market_data.provider_routing', level='WARNING') as logs:
            chain = get_provider_chain(
                'company',
                preferred='DNSE',
                soc_config={'preferred_provider': 'dnse', 'fallback_providers': ['dnse']},
            )
        self.assertEqual(chain[0], 'KBS')
        self.assertTrue(any('PROVIDER_ROUTING_DNSE_FORBIDDEN' in line for line in logs.output))


class RoutingFlagTests(SimpleTestCase):
    """AC10: kill-switch; TESTING mặc định OFF, v2 test phải bật tường minh."""

    def test_testing_default_flag_is_off(self):
        from market_data.provider_routing import routing_v2_enabled

        env = dict(os.environ)
        env.pop('PROVIDER_ROUTING_V2_ENABLED', None)
        with patch.dict(os.environ, env, clear=True):
            self.assertFalse(routing_v2_enabled())

    def test_flag_kill_switch_legacy_path(self):
        from market_data.vnbroker_adapter import _normalize_supported_source

        soc = {'preferred_provider': 'KBS'}
        with patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value=soc):
            with patch.dict(os.environ, V2_OFF):
                # legacy: SOC preferred vẫn quyết định như hiện hữu.
                self.assertEqual(_normalize_supported_source(None), 'KBS')
            with patch.dict(os.environ, V2_ON):
                # v2: bảng thắng => daily bắt đầu VCI, không theo preferred KBS.
                self.assertEqual(_normalize_supported_source(None, domain='daily'), 'VCI')


class AdapterRoutingWiringTests(SimpleTestCase):
    """AC2/AC3/AC5/AC6 + B4 #1/#3: entrypoint dùng đúng routing domain."""

    @patch.dict(os.environ, V2_ON)
    def test_intraday_candidates_v2_use_table_order(self):
        from market_data.vnbroker_adapter import _build_intraday_source_candidates

        with patch('market_data.vnbroker_adapter.get_soc_vnbroker_config',
                   return_value={'preferred_provider': 'KBS'}):
            self.assertEqual(
                _build_intraday_source_candidates('KBS'),
                ['DNSE', 'VCI', 'KBS'],
            )

    @patch.dict(os.environ, V2_ON)
    def test_price_board_batch_falls_through_chain_on_provider_failure(self):
        from market_data.vnbroker_adapter import fetch_price_board_snapshots_batch

        frame = _ohlcv_frame()
        frame.attrs['symbol'] = 'TPB'
        quote_cls = MagicMock()
        quote_cls.fetch_multiple.side_effect = [RuntimeError('vci down'), [frame]]
        with patch('market_data.vnbroker_adapter.get_provider_chain',
                   return_value=['VCI', 'KBS']) as chain, \
             patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={}), \
             patch('market_data.vnbroker_adapter.acquire_probe', return_value=True), \
             patch('market_data.vnbroker_adapter.is_probe_owner', return_value=False), \
             patch('market_data.vnbroker_adapter.release_probe'), \
             patch('market_data.vnbroker_adapter.record_provider_failure'), \
             patch('market_data.vnbroker_adapter.record_provider_success') as success, \
             patch('market_data.vnbroker_adapter._load_quote_class', return_value=quote_cls) as load_cls:
            result = fetch_price_board_snapshots_batch(['TPB'], source='KBS')

        self.assertIn('TPB', result)
        self.assertEqual([call.args[0] for call in load_cls.call_args_list], ['VCI', 'KBS'])
        self.assertEqual(success.call_args.args[0], 'KBS')
        chain.assert_called_once_with('price_board', preferred='KBS', soc_config={})

    @patch.dict(os.environ, V2_ON)
    def test_realtime_price_routes_price_board_but_keeps_realtime_price_telemetry(self):
        from market_data.vnbroker_adapter import fetch_realtime_price

        quote_client = Mock()
        quote_client.history.return_value = _ohlcv_frame()
        quote_class = Mock(return_value=quote_client)
        with patch('market_data.vnbroker_adapter.get_provider_chain',
                   return_value=['VCI', 'KBS']) as chain, \
             patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={}), \
             patch('market_data.vnbroker_adapter.acquire_probe', return_value=True) as probe, \
             patch('market_data.vnbroker_adapter.is_probe_owner', return_value=False), \
             patch('market_data.vnbroker_adapter.record_provider_success'), \
             patch('market_data.vnbroker_adapter.release_probe'), \
             patch('market_data.vnbroker_adapter._load_quote_class', return_value=quote_class):
            result = fetch_realtime_price('TPB', source='KBS')

        self.assertIsNotNone(result)
        chain.assert_called_once_with('price_board', preferred='KBS', soc_config={})
        self.assertEqual(probe.call_args.kwargs['domain'], 'realtime_price')

    @patch.dict(os.environ, V2_ON)
    def test_daily_chain_keeps_table_order_when_config_prefers_kbs(self):
        from market_data.vnbroker_adapter import fetch_daily_history

        quote_client = Mock()
        quote_client.history.return_value = _ohlcv_frame()
        quote_class = Mock(return_value=quote_client)
        with patch('market_data.vnbroker_adapter.get_soc_vnbroker_config',
                   return_value={'preferred_provider': 'KBS', 'fallback_providers': ['KBS']}), \
             patch('market_data.vnbroker_adapter.get_active_config',
                   return_value=SimpleNamespace(data_source='KBS')), \
             patch('market_data.vnbroker_adapter.acquire_probe', return_value=True), \
             patch('market_data.vnbroker_adapter.is_probe_owner', return_value=False), \
             patch('market_data.vnbroker_adapter.record_provider_success'), \
             patch('market_data.vnbroker_adapter.record_provider_failure'), \
             patch('market_data.vnbroker_adapter.import_module') as import_mock:
            import_mock.return_value = SimpleNamespace(Quote=quote_class)
            rows = fetch_daily_history('ACB', days=5)

        import_mock.assert_called_once_with('vnbroker.explorer.vci.quote')
        self.assertEqual(rows[0]['source'], 'VCI')

    @patch.dict(os.environ, V2_ON)
    def test_daily_explicit_dnse_never_reaches_dnse_provider(self):
        from market_data.vnbroker_adapter import fetch_daily_history

        quote_client = Mock()
        quote_client.history.return_value = pd.DataFrame()
        quote_class = Mock(return_value=quote_client)
        with patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={}), \
             patch('market_data.vnbroker_adapter.acquire_probe', return_value=True), \
             patch('market_data.vnbroker_adapter.is_probe_owner', return_value=False), \
             patch('market_data.vnbroker_adapter.record_provider_success'), \
             patch('market_data.vnbroker_adapter.record_provider_failure'), \
             patch('market_data.vnbroker_adapter.import_module') as import_mock:
            import_mock.return_value = SimpleNamespace(Quote=quote_class)
            rows = fetch_daily_history('ACB', days=5, source='DNSE')

        self.assertEqual(rows, [])
        called_modules = [call.args[0] for call in import_mock.call_args_list]
        self.assertNotIn('vnbroker.explorer.dnse.quote', called_modules)
        self.assertEqual(called_modules, ['vnbroker.explorer.vci.quote', 'vnbroker.explorer.kbs.quote'])

    @patch.dict(os.environ, V2_ON)
    def test_explicit_source_sanitizer_company_dnse_forbidden(self):
        from market_data.vnbroker_adapter import fetch_company_info

        company = MagicMock()
        company.overview.return_value = pd.DataFrame()
        company.officers.return_value = pd.DataFrame()
        company.shareholders.return_value = pd.DataFrame()
        company.events.return_value = pd.DataFrame()
        with patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={}), \
             patch('vnbroker.api.company.Company', return_value=company) as company_cls:
            fetch_company_info('TPB', source='DNSE')

        sources = [call.kwargs['source'] for call in company_cls.call_args_list]
        self.assertEqual(sources[0], 'KBS')
        self.assertNotIn('DNSE', sources)


class ListingChainTests(SimpleTestCase):
    """AC5/AC12: listing VCI->KBS->DNSE, DNSE leg dùng credential SSOT purpose listing."""

    def _patch_listing_runtime(self):
        patches = [
            patch('market_data.vnbroker_adapter._listing_chain', return_value=['VCI', 'KBS', 'DNSE']),
            patch('market_data.vnbroker_adapter._acquire_listing_gate', return_value=(True, False)),
            patch('market_data.vnbroker_adapter.release_probe'),
            patch('market_data.vnbroker_adapter.record_provider_success'),
            patch('market_data.vnbroker_adapter.record_provider_failure'),
            patch('market_data.vnbroker_adapter.record_provider_outcome'),
        ]
        mocks = [p.start() for p in patches]
        self.addCleanup(lambda: [p.stop() for p in patches])
        return mocks

    @patch.dict(os.environ, V2_ON)
    def test_listing_chain_order_vci_kbs_dnse_with_dnse_credentials(self):
        from market_data.vnbroker_adapter import fetch_listing_symbols

        self._patch_listing_runtime()
        vci_client = Mock()
        vci_client.symbols_by_exchange.side_effect = RuntimeError('vci down')
        vci_client.all_symbols.side_effect = RuntimeError('vci down')
        kbs_client = Mock()
        kbs_client.symbols_by_exchange.return_value = pd.DataFrame()
        kbs_client.symbols_by_industries.return_value = None
        dnse_client = Mock()
        dnse_client.symbols_by_exchange.return_value = pd.DataFrame(
            [{'symbol': 'ACB', 'exchange': 'HOSE'}],
        )
        dnse_client.symbols_by_industries.return_value = None
        listing_cls = Mock(side_effect=[vci_client, kbs_client, dnse_client])
        with patch('market_data.vnbroker_adapter._load_listing_adapter_class', return_value=listing_cls), \
             patch('identity_access.broker_credentials.resolve_dnse_credentials',
                   return_value=('K-X', 'S-X', 'system_broker')) as resolve:
            rows = fetch_listing_symbols()

        self.assertEqual(rows[0]['source'], 'DNSE')
        self.assertEqual(
            [call.kwargs['source'] for call in listing_cls.call_args_list],
            ['VCI', 'KBS', 'DNSE'],
        )
        self.assertEqual(
            listing_cls.call_args_list[2].kwargs,
            {'source': 'DNSE', 'api_key': 'K-X', 'api_secret': 'S-X'},
        )
        resolve.assert_called_once_with('listing')

    @patch.dict(os.environ, V2_ON)
    def test_listing_dnse_missing_credential_skips_leg_and_logs(self):
        from market_data.vnbroker_adapter import fetch_listing_symbols

        self._patch_listing_runtime()
        failing_vci = Mock()
        failing_vci.symbols_by_exchange.side_effect = RuntimeError('vci down')
        failing_vci.all_symbols.side_effect = RuntimeError('vci down')
        failing_kbs = Mock()
        failing_kbs.symbols_by_exchange.side_effect = RuntimeError('kbs down')
        failing_kbs.all_symbols.side_effect = RuntimeError('kbs down')
        listing_cls = Mock(side_effect=[failing_vci, failing_kbs])
        with patch('market_data.vnbroker_adapter._load_listing_adapter_class', return_value=listing_cls), \
             patch('identity_access.broker_credentials.resolve_dnse_credentials', return_value=None):
            with self.assertLogs('market_data.vnbroker_adapter', level='WARNING') as logs:
                rows = fetch_listing_symbols()

        # Không fail toàn chain: seed universe VCI.
        self.assertTrue(rows)
        self.assertEqual({row['source'] for row in rows}, {'VCI'})
        self.assertEqual(listing_cls.call_count, 2)  # DNSE leg không được dựng
        self.assertTrue(any('DNSE_LISTING_CREDENTIAL_UNAVAILABLE' in line for line in logs.output))


class CorporateActionsRoutingTests(SimpleTestCase):
    """AC4 + B4 #2: VCI-only, record circuit/metrics nhưng vẫn normalize + raise."""

    @patch.dict(os.environ, V2_ON)
    def test_corporate_actions_v2_records_failure_and_reraises(self):
        from datetime import date

        from market_data.corporate_actions.ingest import (
            ProviderAuthError,
            fetch_corporate_actions,
        )

        with patch('market_data.vnbroker_provider_health.is_circuit_open', return_value=False), \
             patch('market_data.vnbroker_provider_health.acquire_probe', return_value=True), \
             patch('market_data.vnbroker_provider_health.is_probe_owner', return_value=False), \
             patch('market_data.vnbroker_provider_health.record_provider_failure') as failure, \
             patch('market_data.vnbroker_provider_health.release_probe') as release, \
             patch('market_data.corporate_actions.ingest._fetch_corporate_actions_vci',
                   side_effect=ProviderAuthError('boom')):
            with self.assertRaises(ProviderAuthError):
                fetch_corporate_actions('VNM', date(2024, 1, 1))

        failure.assert_called_once()
        self.assertEqual(failure.call_args.args[0], 'VCI')
        self.assertEqual(failure.call_args.kwargs['domain'], 'corporate_actions')
        release.assert_called_once()

    @patch.dict(os.environ, V2_ON)
    def test_corporate_actions_v2_empty_records_empty_outcome(self):
        from datetime import date

        from market_data.corporate_actions.ingest import fetch_corporate_actions

        with patch('market_data.vnbroker_provider_health.is_circuit_open', return_value=False), \
             patch('market_data.vnbroker_provider_health.acquire_probe', return_value=True), \
             patch('market_data.vnbroker_provider_health.is_probe_owner', return_value=False), \
             patch('market_data.vnbroker_provider_health.record_provider_outcome') as outcome, \
             patch('market_data.vnbroker_provider_health.release_probe'), \
             patch('market_data.corporate_actions.ingest._fetch_corporate_actions_vci',
                   return_value=[]):
            self.assertEqual(fetch_corporate_actions('VNM', date(2024, 1, 1)), [])

        outcome.assert_called_once()
        self.assertEqual(outcome.call_args.kwargs['outcome'], 'empty')
        self.assertEqual(outcome.call_args.kwargs['domain'], 'corporate_actions')


class DomainIsolationTests(SimpleTestCase):
    """AC6: circuit/budget key tách theo domain, không chặn chéo."""

    def test_circuit_and_budget_keys_are_domain_scoped(self):
        from market_data.provider_budget import _bucket_name
        from market_data.vnbroker_provider_health import _state_key

        self.assertNotEqual(
            _state_key('VCI', 'price_board'),
            _state_key('VCI', 'realtime_price'),
        )
        self.assertEqual(_bucket_name('DNSE', 'intraday'), 'dnse:trades')
        self.assertEqual(_bucket_name('DNSE', 'intraday_tape_history'), 'dnse:trades')
        self.assertEqual(_bucket_name('DNSE', 'daily'), 'dnse:ohlc')
        self.assertEqual(_bucket_name('DNSE', 'company'), 'dnse:meta')
        self.assertEqual(_bucket_name('DNSE', 'financials'), 'dnse:meta')


class ProviderMetricsDomainTests(SimpleTestCase):
    """§2.3: metrics domain corporate_actions/listing là additive."""

    def test_corporate_actions_and_listing_domains_additive(self):
        from market_data import provider_metrics as pm

        self.assertIn('corporate_actions', pm.DOMAINS)
        self.assertIn('listing', pm.DOMAINS)
        self.assertEqual(pm._normalize('listing', pm.DOMAINS), 'listing')
        self.assertEqual(pm._normalize('corporate_actions', pm.DOMAINS), 'corporate_actions')


class CompanyFinancialsChainTests(SimpleTestCase):
    """B8 F1: company/financials phải fallback KBS->VCI theo chain, không chỉ sanitize."""

    def _company_clients(self):
        kbs = MagicMock()
        for method in ('overview', 'officers', 'shareholders', 'events'):
            getattr(kbs, method).side_effect = TimeoutError('kbs timeout')
        vci = MagicMock()
        vci.overview.return_value = pd.DataFrame([{'company_name': 'ACB'}])
        vci.officers.return_value = pd.DataFrame()
        vci.shareholders.return_value = pd.DataFrame()
        vci.events.return_value = pd.DataFrame()
        return {'KBS': kbs, 'VCI': vci}

    @patch.dict(os.environ, V2_ON)
    def test_company_falls_back_to_vci_when_kbs_fails(self):
        from market_data.vnbroker_adapter import fetch_company_info

        clients = self._company_clients()
        with patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={}), \
             patch('vnbroker.api.company.Company',
                   side_effect=lambda symbol, source: clients[source]) as company_cls:
            result = fetch_company_info('ACB')

        self.assertEqual(result['overview'], {'company_name': 'ACB'})
        self.assertEqual(
            [call.kwargs['source'] for call in company_cls.call_args_list],
            ['KBS', 'VCI'],
        )

    @patch.dict(os.environ, V2_ON)
    def test_company_explicit_dnse_falls_back_to_vci_never_dnse(self):
        from market_data.vnbroker_adapter import fetch_company_info

        clients = self._company_clients()
        with patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={}), \
             patch('vnbroker.api.company.Company',
                   side_effect=lambda symbol, source: clients[source]) as company_cls:
            fetch_company_info('ACB', source='DNSE')

        sources = [call.kwargs['source'] for call in company_cls.call_args_list]
        self.assertNotIn('DNSE', sources)
        self.assertEqual(sources, ['KBS', 'VCI'])

    @patch.dict(os.environ, V2_ON)
    def test_company_all_providers_fail_returns_empty_contract(self):
        from market_data.vnbroker_adapter import fetch_company_info

        kbs = MagicMock()
        vci = MagicMock()
        for client in (kbs, vci):
            for method in ('overview', 'officers', 'shareholders', 'events'):
                getattr(client, method).side_effect = TimeoutError('timeout')
        clients = {'KBS': kbs, 'VCI': vci}
        with patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={}), \
             patch('vnbroker.api.company.Company',
                   side_effect=lambda symbol, source: clients[source]):
            result = fetch_company_info('ACB')

        self.assertEqual(result, {'overview': {}, 'officers': [], 'shareholders': [], 'events': []})

    def _finance_clients(self):
        kbs = MagicMock()
        for method in ('ratio', 'income_statement', 'balance_sheet'):
            getattr(kbs, method).side_effect = TimeoutError('kbs timeout')
        vci = MagicMock()
        vci.ratio.return_value = pd.DataFrame([{'roe': 1.0}])
        vci.income_statement.return_value = pd.DataFrame()
        vci.balance_sheet.return_value = pd.DataFrame()
        return {'KBS': kbs, 'VCI': vci}

    @patch.dict(os.environ, V2_ON)
    def test_financials_falls_back_to_vci_when_kbs_fails(self):
        from market_data.vnbroker_adapter import fetch_company_financials

        clients = self._finance_clients()
        with patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={}), \
             patch('vnbroker.api.financial.Finance',
                   side_effect=lambda symbol, source: clients[source]) as finance_cls:
            result = fetch_company_financials('ACB')

        self.assertEqual(result['ratio'], [{'roe': 1.0}])
        self.assertEqual(
            [call.kwargs['source'] for call in finance_cls.call_args_list],
            ['KBS', 'VCI'],
        )

    @patch.dict(os.environ, V2_ON)
    def test_financials_explicit_dnse_never_reaches_dnse(self):
        from market_data.vnbroker_adapter import fetch_company_financials

        clients = self._finance_clients()
        with patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={}), \
             patch('vnbroker.api.financial.Finance',
                   side_effect=lambda symbol, source: clients[source]) as finance_cls:
            fetch_company_financials('ACB', source='DNSE')

        sources = [call.kwargs['source'] for call in finance_cls.call_args_list]
        self.assertNotIn('DNSE', sources)
        self.assertEqual(sources, ['KBS', 'VCI'])

    @patch.dict(os.environ, V2_ON)
    def test_financials_all_providers_fail_returns_empty_contract(self):
        from market_data.vnbroker_adapter import fetch_company_financials

        kbs = MagicMock()
        vci = MagicMock()
        for client in (kbs, vci):
            for method in ('ratio', 'income_statement', 'balance_sheet'):
                getattr(client, method).side_effect = TimeoutError('timeout')
        clients = {'KBS': kbs, 'VCI': vci}
        with patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={}), \
             patch('vnbroker.api.financial.Finance',
                   side_effect=lambda symbol, source: clients[source]):
            result = fetch_company_financials('ACB')

        self.assertEqual(result, {'ratio': [], 'income_statement': [], 'balance_sheet': []})


class ListingGateCredentialOrderTests(SimpleTestCase):
    """B8 F6: kiểm credential DNSE trước khi acquire probe/budget."""

    def test_listing_gate_checks_dnse_credential_before_budget(self):
        from market_data.vnbroker_adapter import _acquire_listing_gate

        with patch('market_data.vnbroker_adapter._resolve_dnse_listing_credentials', return_value=None), \
             patch('market_data.vnbroker_adapter.acquire_probe') as probe, \
             patch('market_data.vnbroker_adapter.acquire_provider_budget') as budget:
            with self.assertLogs('market_data.vnbroker_adapter', level='WARNING'):
                self.assertEqual(_acquire_listing_gate('DNSE'), (False, False))
        probe.assert_not_called()
        budget.assert_not_called()

    def test_listing_gate_proceeds_when_dnse_credential_available(self):
        from market_data.vnbroker_adapter import _acquire_listing_gate

        with patch('market_data.vnbroker_adapter._resolve_dnse_listing_credentials',
                   return_value=('K', 'S', 'system_broker')), \
             patch('market_data.vnbroker_adapter.acquire_probe', return_value=True), \
             patch('market_data.vnbroker_adapter.acquire_provider_budget', return_value=True):
            self.assertEqual(_acquire_listing_gate('DNSE'), (True, False))



