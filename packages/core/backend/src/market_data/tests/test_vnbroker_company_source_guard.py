"""VN-BROKER-312-UPGRADE-1219 AC5: stub DNSE raise (3.12.0) không vỡ company/financials.

Patch đúng call path thật của vninvest adapter: `vnbroker.api.company.Company` /
`vnbroker.api.financial.Finance` (facade được adapter import). ProviderRegistry không
nằm trên đường gọi này (adapter gọi facade trực tiếp). Routing V2 ON tường minh:
thiếu env thì `routing_v2_enabled()` mặc định legacy khi TESTING và assertion thành
tầm thường (xem provider_routing.py:51-58).
"""
import os
from unittest.mock import patch

import pandas as pd
from django.test import SimpleTestCase

V2_ON = {'PROVIDER_ROUTING_V2_ENABLED': 'true'}


class _RaisingCompanyStub:
    instantiated = False

    def __init__(self, symbol=None):
        type(self).instantiated = True

    def overview(self):
        raise NotImplementedError('DNSECompany stub')

    def officers(self):
        raise NotImplementedError('DNSECompany stub')

    def shareholders(self):
        raise NotImplementedError('DNSECompany stub')

    def events(self):
        raise NotImplementedError('DNSECompany stub')


class _RaisingFinanceStub:
    instantiated = False

    def __init__(self, symbol=None):
        type(self).instantiated = True

    def ratio(self, period='quarter'):
        raise NotImplementedError('DNSEFinance stub')

    def income_statement(self, period='quarter'):
        raise NotImplementedError('DNSEFinance stub')

    def balance_sheet(self, period='quarter'):
        raise NotImplementedError('DNSEFinance stub')


class _FakeKbsCompany:
    def __init__(self, symbol=None):
        self.symbol = symbol

    def overview(self):
        return pd.DataFrame([{'company_name': 'ACB'}])

    def officers(self):
        return pd.DataFrame()

    def shareholders(self):
        return pd.DataFrame()

    def events(self):
        return pd.DataFrame()


class _FakeKbsFinance:
    def __init__(self, symbol=None):
        self.symbol = symbol

    def ratio(self, period='quarter'):
        return pd.DataFrame([{'roe': 1.0}])

    def income_statement(self, period='quarter'):
        return pd.DataFrame()

    def balance_sheet(self, period='quarter'):
        return pd.DataFrame()


class CompanySourceGuardTests(SimpleTestCase):
    def setUp(self):
        _RaisingCompanyStub.instantiated = False
        _RaisingFinanceStub.instantiated = False

    def _facade_patch(self):
        # Patch đúng call path thật: adapter gọi vnbroker.api.company.Company /
        # vnbroker.api.financial.Finance (facade), KHÔNG đi qua ProviderRegistry.get().
        # (Plan AC5 nêu ProviderRegistry làm điểm patch tham chiếu; call path thật của
        # vninvest adapter là facade -> ta patch facade để assert DNSE stub không bị gọi.)
        class _CompanyFacade:
            def __init__(self, symbol=None, source=None):
                src = str(source or '').upper()
                if src == 'DNSE':
                    self._impl = _RaisingCompanyStub(symbol)
                else:
                    self._impl = _FakeKbsCompany(symbol)

            def overview(self):
                return self._impl.overview()

            def officers(self):
                return self._impl.officers()

            def shareholders(self):
                return self._impl.shareholders()

            def events(self):
                return self._impl.events()

        class _FinanceFacade:
            def __init__(self, symbol=None, source=None):
                src = str(source or '').upper()
                if src == 'DNSE':
                    self._impl = _RaisingFinanceStub(symbol)
                else:
                    self._impl = _FakeKbsFinance(symbol)

            def ratio(self, period='quarter'):
                return self._impl.ratio(period=period)

            def income_statement(self, period='quarter'):
                return self._impl.income_statement(period=period)

            def balance_sheet(self, period='quarter'):
                return self._impl.balance_sheet(period=period)

        return (
            patch('vnbroker.api.company.Company', _CompanyFacade),
            patch('vnbroker.api.financial.Finance', _FinanceFacade),
        )

    @patch.dict(os.environ, V2_ON)
    def test_chains_exclude_dnse_and_fetch_uses_kbs_mock(self):
        from market_data.provider_routing import routing_v2_enabled
        from market_data.vnbroker_adapter import (
            _company_domain_chain,
            fetch_company_financials,
            fetch_company_info,
        )

        # V2 phải thật sự ON trong test này (không phải legacy mặc định).
        self.assertTrue(routing_v2_enabled())
        company_chain = _company_domain_chain(None, 'company')
        financials_chain = _company_domain_chain(None, 'financials')
        self.assertNotIn('DNSE', [str(c).upper() for c in company_chain])
        self.assertNotIn('DNSE', [str(c).upper() for c in financials_chain])

        p_company, p_finance = self._facade_patch()
        with p_company, p_finance, \
                patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={}):
            info = fetch_company_info('ACB')
            financials = fetch_company_financials('ACB')

        self.assertEqual(info['overview'], {'company_name': 'ACB'})
        self.assertEqual(financials['ratio'], [{'roe': 1.0}])
        # Stub DNSE raise không bao giờ bị instantiate qua đường facade thật.
        self.assertFalse(_RaisingCompanyStub.instantiated)
        self.assertFalse(_RaisingFinanceStub.instantiated)

    @patch.dict(os.environ, V2_ON)
    def test_explicit_dnse_source_never_reaches_stub(self):
        from market_data.vnbroker_adapter import fetch_company_info

        p_company, p_finance = self._facade_patch()
        with p_company, p_finance, \
                patch('market_data.vnbroker_adapter.get_soc_vnbroker_config', return_value={}):
            info = fetch_company_info('ACB', source='DNSE')

        self.assertEqual(info['overview'], {'company_name': 'ACB'})
        self.assertFalse(_RaisingCompanyStub.instantiated)
