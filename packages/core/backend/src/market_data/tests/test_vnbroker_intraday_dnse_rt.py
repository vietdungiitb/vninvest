"""Contract tests: DNSE realtime intraday (INTRADAY-DNSE-RT-1217).

RED-on-old-code (D5): locked-signature order desc, credential seam, skip-no-credential.
Guard (NOT fail-before): empty-frame no-circuit, watcher-triggered rate-limit, kill-switch, max-pages cap.
"""
import logging
from unittest.mock import MagicMock, patch

import pandas as pd
from django.test import SimpleTestCase, override_settings

from market_data.vnbroker_adapter import _fetch_intraday_frame


def _frame_desc():
    # newest -> oldest (what DNSE desc returns)
    return pd.DataFrame([
        {'time': '2026-12-17T09:30:02+07:00', 'price': 102.0, 'volume': 20, 'side': 'buy', 'match_type': 'NormalMatch'},
        {'time': '2026-12-17T09:30:01+07:00', 'price': 101.0, 'volume': 10, 'side': 'sell', 'match_type': 'NormalMatch'},
    ])


def _frame_asc():
    # oldest -> newest (trap: default asc)
    return pd.DataFrame([
        {'time': '2026-12-17T09:30:01+07:00', 'price': 101.0, 'volume': 10, 'side': 'sell', 'match_type': 'NormalMatch'},
        {'time': '2026-12-17T09:30:02+07:00', 'price': 102.0, 'volume': 20, 'side': 'buy', 'match_type': 'NormalMatch'},
    ])


def _empty_frame():
    return pd.DataFrame()


class DnseRealtimeIntradayTests(SimpleTestCase):
    def _patch_common(self):
        patches = [
            patch('market_data.vnbroker_adapter._build_intraday_source_candidates', return_value=['DNSE']),
            patch('market_data.vnbroker_adapter.get_active_config', return_value=MagicMock(data_source='DNSE')),
            patch('market_data.vnbroker_adapter._circuit_open_provider', return_value=False),
            patch('market_data.vnbroker_adapter._circuit_record_provider'),
            patch('market_data.vnbroker_adapter.timezone'),
            patch('market_data.vnbroker_adapter.acquire_probe', return_value=True),
            patch('market_data.vnbroker_adapter.is_probe_owner', return_value=False),
            patch('market_data.vnbroker_adapter.record_provider_success'),
            patch('market_data.vnbroker_adapter.record_provider_outcome'),
            patch('market_data.vnbroker_adapter.record_provider_failure'),
        ]
        started = [p.start() for p in patches]
        self.addCleanup(lambda: [p.stop() for p in patches])
        (candidates, cfg, circuit_open, circuit_record, tz,
         acquire_probe, is_probe_owner, record_success, record_outcome, record_failure) = started
        tz.localdate.return_value.isoformat.return_value = '2026-12-17'
        return {
            'candidates': candidates,
            'cfg': cfg,
            'circuit_open': circuit_open,
            'circuit_record': circuit_record,
            'tz': tz,
            'acquire_probe': acquire_probe,
            'is_probe_owner': is_probe_owner,
            'record_success': record_success,
            'record_outcome': record_outcome,
            'record_failure': record_failure,
        }

    def test_dnse_realtime_locked_signature_order_desc(self):
        """FAIL-BEFORE (D5): code cũ không gọi DNSEQuote/order desc."""
        mocks = self._patch_common()
        quote_obj = MagicMock()

        def intraday_side_effect(**kwargs):
            if kwargs.get('order') == 'desc':
                return _frame_desc()
            return _frame_asc()

        quote_obj.intraday.side_effect = intraday_side_effect
        with patch('market_data.vnbroker_adapter._dnse_quote', return_value=quote_obj, create=True) as dnse_ctor, \
             patch('identity_access.models.get_system_broker_secrets', return_value={'client_id': 'K-SENTINEL-1217', 'client_secret': 'S-SENTINEL-1217'}), \
             patch('identity_access.models.get_system_provider_credentials', return_value=None):
            frame, source = _fetch_intraday_frame('VNM', page_size=50)

        dnse_ctor.assert_called_once_with('VNM', api_key='K-SENTINEL-1217', api_secret='S-SENTINEL-1217')
        quote_obj.intraday.assert_called_once_with(
            symbol='VNM',
            date='2026-12-17',
            page_size=50,
            get_all=False,
            order='desc',
        )
        self.assertEqual(source, 'DNSE')
        self.assertFalse(frame.empty)
        # sorted ascending by time after desc fetch
        self.assertEqual(frame['time'].tolist(), [
            '2026-12-17T09:30:01+07:00',
            '2026-12-17T09:30:02+07:00',
        ])
        mocks['circuit_record'].assert_called_once_with('VNM', 'DNSE', True)

    def test_dnse_realtime_uses_system_credentials(self):
        """FAIL-BEFORE (D5): credential được resolve và truyền đúng seam."""
        mocks = self._patch_common()
        quote_obj = MagicMock()
        quote_obj.intraday.return_value = _frame_asc()
        with patch('market_data.vnbroker_adapter._dnse_quote', return_value=quote_obj, create=True) as dnse_ctor, \
             patch('identity_access.models.get_system_broker_secrets', return_value={'client_id': 'K-SENTINEL-1217', 'client_secret': 'S-SENTINEL-1217'}) as get_secrets, \
             patch('identity_access.models.get_system_provider_credentials', return_value=None):
            frame, source = _fetch_intraday_frame('VNM', page_size=30)

        get_secrets.assert_called_once_with('dnse', 'realtime')
        dnse_ctor.assert_called_once_with('VNM', api_key='K-SENTINEL-1217', api_secret='S-SENTINEL-1217')
        self.assertEqual(source, 'DNSE')
        self.assertFalse(frame.empty)

    def test_dnse_realtime_no_credentials_skip_no_crash(self):
        """FAIL-BEFORE (D5): thiếu credential -> skip, không crash, không record circuit."""
        mocks = self._patch_common()
        with patch('market_data.vnbroker_adapter._dnse_quote', create=True) as dnse_ctor, \
             patch('identity_access.models.get_system_broker_secrets', return_value=None), \
             patch('identity_access.models.get_system_provider_credentials', return_value=None):
            with self.assertLogs('market_data.vnbroker_adapter', level='WARNING') as cm:
                frame, source = _fetch_intraday_frame('VNM', page_size=50)

        dnse_ctor.assert_not_called()
        self.assertTrue(frame.empty)
        self.assertIsNone(source)
        # no circuit record at all (skip is not provider failure)
        mocks['circuit_record'].assert_not_called()
        self.assertTrue(any('DNSE realtime skipped: no system credentials' in msg for msg in cm.output))

    def test_dnse_realtime_no_secret_in_logs(self):
        """Guard (L-V04 pairing): secret không lộ log khi thành công."""
        self._patch_common()
        quote_obj = MagicMock()
        quote_obj.intraday.return_value = _frame_asc()
        with patch('market_data.vnbroker_adapter._dnse_quote', return_value=quote_obj, create=True), \
             patch('identity_access.models.get_system_broker_secrets', return_value={'client_id': 'K-SENTINEL-1217', 'client_secret': 'S-SENTINEL-1217'}), \
             patch('identity_access.models.get_system_provider_credentials', return_value=None):
            with self.assertLogs('market_data.vnbroker_adapter', level='DEBUG') as cm:
                # ensure at least one log emitted at WARNING/INFO by our code path; use assertNoLogs not available, so capture broadly
                logging.getLogger('market_data.vnbroker_adapter').warning('probe')
                _fetch_intraday_frame('VNM', page_size=50)

        joined = '\n'.join(cm.output)
        self.assertNotIn('K-SENTINEL-1217', joined)
        self.assertNotIn('S-SENTINEL-1217', joined)

    def test_dnse_realtime_rate_limit_falls_back_no_retry(self):
        """Guard (D2/D5): watcher-triggered/rate-limit -> record fail once, no retry, no success."""
        mocks = self._patch_common()
        quote_obj = MagicMock()

        def intraday_rate_limited(**kwargs):
            logging.getLogger('vnbroker').warning('rate limit exceeded upstream')
            return _frame_asc()  # truncated/non-empty frame returned despite rate-limit log

        quote_obj.intraday.side_effect = intraday_rate_limited
        with patch('market_data.vnbroker_adapter._dnse_quote', return_value=quote_obj, create=True), \
             patch('identity_access.models.get_system_broker_secrets', return_value={'client_id': 'K-SENTINEL-1217', 'client_secret': 'S-SENTINEL-1217'}), \
             patch('identity_access.models.get_system_provider_credentials', return_value=None):
            frame, source = _fetch_intraday_frame('VNM', page_size=50)

        self.assertEqual(quote_obj.intraday.call_count, 1)
        mocks['circuit_record'].assert_called_once_with('VNM', 'DNSE', False)
        self.assertTrue(frame.empty)
        self.assertIsNone(source)

    def test_dnse_realtime_empty_frame_no_circuit_record(self):
        """Guard (D5): empty frame không record circuit (N8). Không phải fail-before."""
        mocks = self._patch_common()
        quote_obj = MagicMock()
        quote_obj.intraday.return_value = _empty_frame()
        with patch('market_data.vnbroker_adapter._dnse_quote', return_value=quote_obj, create=True), \
             patch('identity_access.models.get_system_broker_secrets', return_value={'client_id': 'K-SENTINEL-1217', 'client_secret': 'S-SENTINEL-1217'}), \
             patch('identity_access.models.get_system_provider_credentials', return_value=None):
            frame, source = _fetch_intraday_frame('VNM', page_size=50)

        # Empty frame records no circuit outcome (N8/AC5).
        mocks['circuit_record'].assert_not_called()
        self.assertTrue(frame.empty)
        self.assertIsNone(source)

    def test_dnse_realtime_kill_switch_disabled_skips_dnse(self):
        """Guard: kill-switch false -> không gọi DNSE, không record circuit."""
        mocks = self._patch_common()
        with patch('market_data.vnbroker_adapter._dnse_quote', create=True) as dnse_ctor, \
             patch('identity_access.models.get_system_broker_secrets', return_value={'client_id': 'K-SENTINEL-1217', 'client_secret': 'S-SENTINEL-1217'}), \
             patch('identity_access.models.get_system_provider_credentials', return_value=None), \
             patch.dict('os.environ', {'INTRADAY_DNSE_RT_ENABLED': 'false'}):
            frame, source = _fetch_intraday_frame('VNM', page_size=50)

        dnse_ctor.assert_not_called()
        mocks['circuit_record'].assert_not_called()
        self.assertIsNone(source)

    def test_dnse_realtime_max_pages_cap_blocks_call(self):
        """Guard (D6): MAX_PAGES cap ngăn call khi cap < 1 (1 request/page)."""
        mocks = self._patch_common()
        with patch('market_data.vnbroker_adapter._dnse_quote', create=True) as dnse_ctor, \
             patch('identity_access.models.get_system_broker_secrets', return_value={'client_id': 'K-SENTINEL-1217', 'client_secret': 'S-SENTINEL-1217'}), \
             patch('identity_access.models.get_system_provider_credentials', return_value=None), \
             patch.dict('os.environ', {'INTRADAY_DNSE_RT_MAX_PAGES': '0'}):
            with self.assertLogs('market_data.vnbroker_adapter', level='WARNING') as cm:
                frame, source = _fetch_intraday_frame('VNM', page_size=50)

        dnse_ctor.assert_not_called()
        mocks['circuit_record'].assert_not_called()
        self.assertIsNone(source)
        self.assertTrue(any('MAX_PAGES' in msg or 'max pages' in msg.lower() for msg in cm.output))

    def test_dnse_realtime_exception_message_no_secret_leak(self):
        """B8 N1 (AC3 ca 2): exception có sentinel secret -> caplog không chứa sentinel."""
        self._patch_common()
        quote_obj = MagicMock()
        quote_obj.intraday.side_effect = RuntimeError('upstream auth error K-SENTINEL-1217')
        with patch('market_data.vnbroker_adapter._dnse_quote', return_value=quote_obj, create=True), \
             patch('identity_access.models.get_system_broker_secrets', return_value={'client_id': 'K-SENTINEL-1217', 'client_secret': 'S-SENTINEL-1217'}), \
             patch('identity_access.models.get_system_provider_credentials', return_value=None):
            with self.assertLogs('market_data.vnbroker_adapter', level='INFO') as cm:
                frame, source = _fetch_intraday_frame('VNM', page_size=50)

        self.assertTrue(frame.empty)
        self.assertIsNone(source)
        joined = '\n'.join(cm.output)
        self.assertNotIn('K-SENTINEL-1217', joined)
        self.assertNotIn('S-SENTINEL-1217', joined)

    def test_dnse_realtime_max_pages_invalid_no_circuit(self):
        """B8 N2/M1: MAX_PAGES không phải số -> skip/default, không record circuit, không gọi DNSE."""
        mocks = self._patch_common()
        with patch('market_data.vnbroker_adapter._dnse_quote', create=True) as dnse_ctor, \
             patch('identity_access.models.get_system_broker_secrets', return_value={'client_id': 'K-SENTINEL-1217', 'client_secret': 'S-SENTINEL-1217'}), \
             patch('identity_access.models.get_system_provider_credentials', return_value=None), \
             patch.dict('os.environ', {'INTRADAY_DNSE_RT_MAX_PAGES': 'abc'}):
            with self.assertLogs('market_data.vnbroker_adapter', level='WARNING') as cm:
                frame, source = _fetch_intraday_frame('VNM', page_size=50)

        dnse_ctor.assert_not_called()
        # Empty frame records no circuit outcome (N8/AC5).
        mocks['circuit_record'].assert_not_called()
        self.assertTrue(frame.empty)
        self.assertIsNone(source)
        self.assertTrue(any('MAX_PAGES' in msg or 'max pages' in msg.lower() for msg in cm.output))

    def test_dnse_realtime_direct_rate_limit_error_no_retry(self):
        """B8 N3 (AC4): q.intraday raise RateLimitError trực tiếp -> record fail once, no retry, no secret."""
        mocks = self._patch_common()
        quote_obj = MagicMock()

        class RateLimitError(Exception):
            pass

        quote_obj.intraday.side_effect = RateLimitError('rate limit exceeded K-SENTINEL-1217')
        with patch('market_data.vnbroker_adapter._dnse_quote', return_value=quote_obj, create=True), \
             patch('identity_access.models.get_system_broker_secrets', return_value={'client_id': 'K-SENTINEL-1217', 'client_secret': 'S-SENTINEL-1217'}), \
             patch('identity_access.models.get_system_provider_credentials', return_value=None):
            with self.assertLogs('market_data.vnbroker_adapter', level='INFO') as cm:
                frame, source = _fetch_intraday_frame('VNM', page_size=50)

        self.assertEqual(quote_obj.intraday.call_count, 1)
        mocks['circuit_record'].assert_called_once_with('VNM', 'DNSE', False)
        self.assertTrue(frame.empty)
        self.assertIsNone(source)
        joined = '\n'.join(cm.output)
        self.assertNotIn('K-SENTINEL-1217', joined)
        self.assertNotIn('S-SENTINEL-1217', joined)

    def test_dnse_realtime_legacy_fallback_credentials(self):
        """B8 M3: backfill secrets missing -> fallback get_system_provider_credentials (legacy path)."""
        self._patch_common()
        quote_obj = MagicMock()
        quote_obj.intraday.return_value = _frame_asc()
        with patch('market_data.vnbroker_adapter._dnse_quote', return_value=quote_obj, create=True) as dnse_ctor, \
             patch('identity_access.models.get_system_broker_secrets', return_value=None) as get_secrets, \
             patch('identity_access.models.get_system_provider_credentials', return_value=('K-LEGACY', 'S-LEGACY')) as get_legacy:
            frame, source = _fetch_intraday_frame('VNM', page_size=30)

        get_secrets.assert_called_once_with('dnse', 'realtime')
        get_legacy.assert_called_once_with()
        dnse_ctor.assert_called_once_with('VNM', api_key='K-LEGACY', api_secret='S-LEGACY')
        self.assertEqual(source, 'DNSE')
        self.assertFalse(frame.empty)


class DnseRealtimeResolverWiringTests(SimpleTestCase):
    def test_realtime_wrapper_calls_resolver_with_realtime_purpose(self):
        """AC4: realtime wrapper gọi resolver đúng purpose và trả đúng tuple."""
        with patch('identity_access.broker_credentials.resolve_dnse_credentials', return_value=('K-RT-0121', 'S-RT-0121', 'system_broker')) as mock_resolve:
            from market_data.vnbroker_adapter import _resolve_dnse_realtime_credentials
            result = _resolve_dnse_realtime_credentials()
        self.assertEqual(('K-RT-0121', 'S-RT-0121'), result)
        mock_resolve.assert_called_once_with('realtime')

    def test_realtime_wrapper_none_when_resolver_none(self):
        """AC4: resolver None -> wrapper trả (None, None)."""
        with patch('identity_access.broker_credentials.resolve_dnse_credentials', return_value=None) as mock_resolve:
            from market_data.vnbroker_adapter import _resolve_dnse_realtime_credentials
            result = _resolve_dnse_realtime_credentials()
        self.assertEqual((None, None), result)
        mock_resolve.assert_called_once_with('realtime')


class DnseBackfillResolverWiringTests(SimpleTestCase):
    def test_backfill_uses_resolver_and_passes_credentials(self):
        """AC4: backfill gọi resolver('backfill') và truyền key/secret vào fetch."""
        import data_ingest.tasks as tasks_module

        fetch_mock = MagicMock(return_value=[])
        with patch('identity_access.broker_credentials.resolve_dnse_credentials', return_value=('K-BF-0121', 'S-BF-0121', 'system_broker')) as mock_resolve, \
             patch('market_data.vnbroker_adapter.fetch_intraday_tape_history', fetch_mock), \
             patch('market_data.models.IntradayTick.objects') as mock_qs:
            mock_qs.filter.return_value.exists.return_value = False
            result = tasks_module.backfill_intraday_tick_system.run(symbol='VNM', trade_date='2026-12-17')

        mock_resolve.assert_called_once_with('backfill')
        self.assertEqual(result.get('status'), 'empty')
        self.assertTrue(fetch_mock.called)
        _, kwargs = fetch_mock.call_args
        self.assertEqual(kwargs.get('api_key'), 'K-BF-0121')
        self.assertEqual(kwargs.get('api_secret'), 'S-BF-0121')
        self.assertEqual(kwargs.get('source'), 'dnse_system')

    def test_backfill_abort_when_resolver_none(self):
        """AC4: resolver None -> abort đúng shape, không gọi fetch."""
        import data_ingest.tasks as tasks_module

        fetch_mock = MagicMock(return_value=[])
        with patch('identity_access.broker_credentials.resolve_dnse_credentials', return_value=None) as mock_resolve, \
             patch('market_data.vnbroker_adapter.fetch_intraday_tape_history', fetch_mock):
            result = tasks_module.backfill_intraday_tick_system.run(symbol='VNM', trade_date='2026-12-17')

        mock_resolve.assert_called_once_with('backfill')
        self.assertEqual(result, {'status': 'aborted', 'reason': 'no_system_credentials', 'symbol': 'VNM', 'date': '2026-12-17'})
        fetch_mock.assert_not_called()
