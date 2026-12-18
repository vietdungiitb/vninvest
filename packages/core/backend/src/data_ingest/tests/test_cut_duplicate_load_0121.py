import os
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from django.utils.timezone import now

from data_ingest.models import IngestJob, IngestRun
from market_data.models import GlobalSymbolRegistry
from data_ingest.tasks import fetch_and_upsert_price_board, warm_intraday_universe
from market_data.models import GlobalSymbolCoverage
from service_ops.models import ServiceRunLog
from service_ops.registry import ensure_service_registry, get_registered_service


class SessionGateHelpersTests(TestCase):
    def _ict(self, weekday, hour, minute=0):
        from datetime import datetime, timedelta, timezone as dt_tz
        base = datetime(2026, 9, 21, 3, 0, tzinfo=dt_tz.utc)  # Mon 10:00 ICT
        delta_days = (weekday - 0) % 7
        target = base + timedelta(days=delta_days)
        return target.replace(hour=hour - 7, minute=minute)

    def test_session_allows_flag_off(self):
        from market_serving.realtime_prefetch import _session_allows

        with patch.dict(os.environ, {'PRICE_BOARD_SESSION_ONLY': 'false'}, clear=False):
            self.assertTrue(_session_allows('PRICE_BOARD_SESSION_ONLY', now=self._ict(5, 10)))

    @override_settings(TESTING=True)
    def test_session_gate_new_flag_testing_default_off(self):
        from market_serving.realtime_prefetch import _session_gate_enabled

        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop('PRICE_BOARD_SESSION_ONLY', None)
            os.environ.pop('WARM_INTRADAY_SESSION_ONLY', None)
            os.environ.pop('TICKER_PREFETCH_SHARD_SESSION_ONLY', None)
            self.assertFalse(_session_gate_enabled('PRICE_BOARD_SESSION_ONLY'))
            self.assertFalse(_session_gate_enabled('WARM_INTRADAY_SESSION_ONLY'))
            self.assertFalse(_session_gate_enabled('TICKER_PREFETCH_SHARD_SESSION_ONLY'))

    def test_session_allows_flag_on_outside_window(self):
        from market_serving.realtime_prefetch import _session_allows

        with patch.dict(os.environ, {'PRICE_BOARD_SESSION_ONLY': 'true'}, clear=False):
            self.assertFalse(_session_allows('PRICE_BOARD_SESSION_ONLY', now=self._ict(5, 10)))

    def test_session_allows_flag_on_inside_window(self):
        from market_serving.realtime_prefetch import _session_allows

        with patch.dict(os.environ, {'PRICE_BOARD_SESSION_ONLY': 'true'}, clear=False):
            self.assertTrue(_session_allows('PRICE_BOARD_SESSION_ONLY', now=self._ict(0, 10)))


class PriceBoardSessionGateTests(TestCase):
    def setUp(self):
        ensure_service_registry()
        cache.clear()

    @patch('market_serving.vnbroker_materializer.materialize_symbol_snapshot_from_vnbroker')
    def test_price_board_skips_outside_session_when_gate_enabled(self, materialize_mock):
        from market_serving.realtime_prefetch import _session_window_open

        service_run_log = ServiceRunLog.objects.create(
            service=get_registered_service('vnbroker_price_board'),
            status='queued',
            input_summary={'trigger': 'test'},
            output_summary={},
        )
        with patch.dict(os.environ, {'PRICE_BOARD_SESSION_ONLY': 'true'}, clear=False):
            with patch('market_serving.realtime_prefetch._session_window_open', return_value=False):
                result = fetch_and_upsert_price_board.run(service_run_log_id=service_run_log.id)

        materialize_mock.assert_not_called()
        self.assertEqual(result['status'], 'skipped')
        self.assertEqual(result['reason'], 'outside_trading_session')
        service_run_log.refresh_from_db()
        self.assertEqual(service_run_log.status, 'skipped')
        self.assertEqual(service_run_log.output_summary['reason'], 'outside_trading_session')
        self.assertEqual(service_run_log.output_summary['gate_flag'], 'PRICE_BOARD_SESSION_ONLY')

    @patch('market_serving.vnbroker_materializer.materialize_symbol_snapshot_from_vnbroker')
    def test_price_board_runs_in_session_when_gate_enabled(self, materialize_mock):
        materialize_mock.return_value = {
            'upserted': 1,
            'inserted': 1,
            'updated': 0,
            'skipped_existing': 0,
            'failed': [],
            'failed_count': 0,
            'source': 'VCI',
        }
        GlobalSymbolRegistry.objects.create(symbol='ACB', is_active=True)
        service_run_log = ServiceRunLog.objects.create(
            service=get_registered_service('vnbroker_price_board'),
            status='queued',
            input_summary={'trigger': 'test'},
            output_summary={},
        )
        with patch.dict(os.environ, {'PRICE_BOARD_SESSION_ONLY': 'true'}, clear=False):
            with patch('market_serving.realtime_prefetch._session_window_open', return_value=True):
                result = fetch_and_upsert_price_board.run(service_run_log_id=service_run_log.id)

        materialize_mock.assert_called_once()
        self.assertEqual(result['status'], 'ok')
        service_run_log.refresh_from_db()
        self.assertEqual(service_run_log.status, 'success')


class WarmIntradaySessionGateTests(TestCase):
    def setUp(self):
        ensure_service_registry()
        cache.clear()

    @patch('data_ingest.tasks._hydrate_intraday_symbols')
    def test_warm_skips_outside_session_when_gate_enabled(self, hydrate_mock):
        service_run_log = ServiceRunLog.objects.create(
            service=get_registered_service('vnbroker_intraday_tape'),
            status='queued',
            input_summary={'trigger': 'test'},
            output_summary={},
        )
        with patch.dict(os.environ, {'WARM_INTRADAY_SESSION_ONLY': 'true'}, clear=False):
            with patch('market_serving.realtime_prefetch._session_window_open', return_value=False):
                result = warm_intraday_universe.run(service_run_log_id=service_run_log.id)

        hydrate_mock.assert_not_called()
        self.assertEqual(result['status'], 'skipped')
        self.assertEqual(result['reason'], 'outside_trading_session')
        service_run_log.refresh_from_db()
        self.assertEqual(service_run_log.status, 'skipped')
        self.assertEqual(service_run_log.output_summary['gate_flag'], 'WARM_INTRADAY_SESSION_ONLY')


class MaterializerSessionGateTests(TestCase):
    def setUp(self):
        cache.clear()

    @patch('market_data.vnbroker_adapter.fetch_price_board_snapshots_batch')
    def test_materializer_skips_live_rest_outside_session_but_keeps_fallback(self, batch_mock):
        from market_data.models import DailyPrice
        from market_serving.models import SymbolSnapshot
        from market_serving.vnbroker_materializer import materialize_symbol_snapshot_from_vnbroker

        today = date.today()
        yesterday = today - timedelta(days=1)
        DailyPrice.objects.create(symbol='VNM', date=yesterday, open=Decimal('99'), high=Decimal('101'), low=Decimal('98'), close=Decimal('100'), volume=1000)
        DailyPrice.objects.create(symbol='VNM', date=today, open=Decimal('100'), high=Decimal('102'), low=Decimal('99'), close=Decimal('101'), volume=2000)

        with patch.dict(os.environ, {'PRICE_BOARD_SESSION_ONLY': 'true'}, clear=False):
            with patch('market_serving.realtime_prefetch._session_window_open', return_value=False):
                result = materialize_symbol_snapshot_from_vnbroker(symbols=['VNM'])

        batch_mock.assert_not_called()
        self.assertEqual(result['status'], 'skipped_live_rest')
        self.assertTrue(result['live_rest_skipped'])
        snap = SymbolSnapshot.objects.get(symbol='VNM', session_date=today)
        self.assertEqual(snap.price, Decimal('101'))

    @patch('market_data.vnbroker_adapter.fetch_price_board_snapshots_batch')
    def test_materializer_force_bypasses_live_rest_gate(self, batch_mock):
        from market_data.models import DailyPrice
        from market_serving.models import SymbolSnapshot
        from market_serving.vnbroker_materializer import materialize_symbol_snapshot_from_vnbroker

        today = date.today()
        yesterday = today - timedelta(days=1)
        DailyPrice.objects.create(symbol='VNM', date=yesterday, open=Decimal('99'), high=Decimal('101'), low=Decimal('98'), close=Decimal('100'), volume=1000)
        DailyPrice.objects.create(symbol='VNM', date=today, open=Decimal('100'), high=Decimal('102'), low=Decimal('99'), close=Decimal('101'), volume=2000)
        batch_mock.return_value = {
            'VNM': {'close': 105.0, 'volume': 5000, 'open': 104.0, 'high': 106.0, 'low': 103.0}
        }

        with patch.dict(os.environ, {'PRICE_BOARD_SESSION_ONLY': 'true'}, clear=False):
            with patch('market_serving.realtime_prefetch._session_window_open', return_value=False):
                result = materialize_symbol_snapshot_from_vnbroker(symbols=['VNM'], force_session_override=True)

        batch_mock.assert_called_once()
        self.assertEqual(result['status'], 'ok')
        snap = SymbolSnapshot.objects.get(symbol='VNM', session_date=today)
        self.assertEqual(snap.price, Decimal('105'))


class RealtimePriceLookbackTests(TestCase):
    def test_single_call_non_empty(self):
        import pandas as pd
        from market_data import vnbroker_adapter

        frame = pd.DataFrame([{'time': '2026-12-18', 'close': 10, 'open': 9, 'high': 11, 'low': 8, 'volume': 100}])
        quote = MagicMock()
        quote.history.return_value = frame
        quote_class = MagicMock(return_value=quote)

        with patch.object(vnbroker_adapter, 'acquire_provider_budget', return_value=True) as budget_mock:
            with patch.object(vnbroker_adapter, 'record_provider_success') as ok_mock:
                result = vnbroker_adapter._fetch_realtime_price_with_quote_class('VNM', 'VCI', quote_class)

        self.assertIsNotNone(result)
        self.assertEqual(quote.history.call_count, 1)
        self.assertEqual(budget_mock.call_count, 1)
        ok_mock.assert_called_once()

    def test_no_retry_on_empty(self):
        import pandas as pd
        from market_data import vnbroker_adapter

        empty = pd.DataFrame([])
        quote = MagicMock()
        quote.history.return_value = empty
        quote_class = MagicMock(return_value=quote)

        with patch.object(vnbroker_adapter, 'acquire_provider_budget', return_value=True) as budget_mock:
            with patch.object(vnbroker_adapter, 'record_provider_failure') as fail_mock:
                result = vnbroker_adapter._fetch_realtime_price_with_quote_class('VNM', 'VCI', quote_class)

        self.assertIsNone(result)
        self.assertEqual(quote.history.call_count, 1)
        self.assertEqual(budget_mock.call_count, 1)
        fail_mock.assert_called_once()

    def test_no_retry_on_exception(self):
        from market_data import vnbroker_adapter

        quote = MagicMock()
        quote.history.side_effect = RuntimeError('boom')
        quote_class = MagicMock(return_value=quote)

        with patch.object(vnbroker_adapter, 'acquire_provider_budget', return_value=True) as budget_mock:
            with patch.object(vnbroker_adapter, 'record_provider_failure') as fail_mock:
                result = vnbroker_adapter._fetch_realtime_price_with_quote_class('VNM', 'VCI', quote_class)

        self.assertIsNone(result)
        self.assertEqual(quote.history.call_count, 1)
        self.assertEqual(budget_mock.call_count, 1)
        fail_mock.assert_called_once()


class PickLatestBarTests(TestCase):
    def test_descending_string_time_fallback(self):
        import pandas as pd
        from market_data.vnbroker_adapter import _pick_latest_bar

        frame = pd.DataFrame([
            {'time': '2026-12-18', 'close': 10},
            {'time': '2026-12-17', 'close': 9},
        ])
        # force unparseable? no, these are parseable. Need unparseable case.
        frame2 = pd.DataFrame([
            {'time': 'not-a-date-2', 'close': 10},
            {'time': 'not-a-date-1', 'close': 9},
        ])
        # strings: 'not-a-date-2' > 'not-a-date-1' => descending => iloc[0]
        row = _pick_latest_bar(frame2)
        self.assertEqual(row['close'], 10)

    def test_no_time_column_fallback_iloc0(self):
        import pandas as pd
        from market_data.vnbroker_adapter import _pick_latest_bar

        frame = pd.DataFrame([
            {'close': 10},
            {'close': 9},
        ])
        row = _pick_latest_bar(frame)
        self.assertEqual(row['close'], 10)
