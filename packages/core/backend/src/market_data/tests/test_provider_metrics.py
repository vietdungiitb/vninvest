"""Unit tests for provider_metrics (DNSE-MEASURE-0120 S0)."""
import queue
import threading
import time
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase


class _FakeCache:
    def __init__(self):
        self.store = {}
        self.ttls = {}
        self.add_calls = []
        self.incr_calls = []

    def add(self, key, value, timeout=None):
        self.add_calls.append((key, value, timeout))
        if key in self.store:
            return False
        self.store[key] = value
        self.ttls[key] = timeout
        return True

    def incr(self, key, delta=1):
        self.incr_calls.append((key, delta))
        if key not in self.store:
            raise ValueError('missing')
        self.store[key] = int(self.store[key]) + int(delta)
        return self.store[key]


class _BlockingCache(_FakeCache):
    def __init__(self, event):
        super().__init__()
        self.event = event

    def add(self, key, value, timeout=None):
        self.event.wait(timeout=1)
        return super().add(key, value, timeout)


class ProviderMetricsTests(SimpleTestCase):
    def setUp(self):
        # reset module-level state (R5/n5)
        from market_data import provider_metrics as pm

        pm._last_warn = 0.0
        pm._queue = queue.Queue(maxsize=pm._QUEUE_MAX)
        pm._worker_started = False
        # drain any leftover is moot (fresh queue)

    def tearDown(self):
        from market_data import provider_metrics as pm

        pm.flush_pending(timeout=1)
        # isolate: reset module globals so next test doesn't inherit warn throttle/queue state
        pm._last_warn = 0.0
        pm._queue = queue.Queue(maxsize=pm._QUEUE_MAX)
        pm._worker_started = False

    def test_record_provider_call_increments_both_windows(self):
        from market_data import provider_metrics as pm

        fake = _FakeCache()
        with patch('market_data.provider_metrics.cache', fake):
            pm.record_provider_call('DNSE', 'intraday', 'success')
            self.assertTrue(pm.flush_pending(timeout=2))

        self.assertEqual(fake.store.get('metrics:provider:DNSE:intraday:success:1m'), 1)
        self.assertEqual(fake.store.get('metrics:provider:DNSE:intraday:success:1h'), 1)
        # add called once per window for first call
        add_keys = [(k, v, t) for (k, v, t) in fake.add_calls]
        self.assertIn(('metrics:provider:DNSE:intraday:success:1m', 0, 60), add_keys)
        self.assertIn(('metrics:provider:DNSE:intraday:success:1h', 0, 3600), add_keys)

    def test_record_provider_call_second_call_no_ttl_reset(self):
        from market_data import provider_metrics as pm

        fake = _FakeCache()
        with patch('market_data.provider_metrics.cache', fake):
            pm.record_provider_call('DNSE', 'intraday', 'success')
            pm.record_provider_call('DNSE', 'intraday', 'success')
            self.assertTrue(pm.flush_pending(timeout=2))

        self.assertEqual(fake.store.get('metrics:provider:DNSE:intraday:success:1m'), 2)
        self.assertEqual(fake.store.get('metrics:provider:DNSE:intraday:success:1h'), 2)
        # add called twice per window but second returns False (no reset)
        m1_adds = [c for c in fake.add_calls if c[0].endswith(':1m')]
        self.assertEqual(len(m1_adds), 2)
        # value stayed at 2, ttl tracked as original
        self.assertEqual(fake.ttls['metrics:provider:DNSE:intraday:success:1m'], 60)

    def test_record_provider_call_fail_open(self):
        from market_data import provider_metrics as pm

        broken = MagicMock()
        broken.add.side_effect = RuntimeError('redis down')
        broken.incr.side_effect = RuntimeError('redis down')
        with patch('market_data.provider_metrics.cache', broken):
            pm.record_provider_call('VCI', 'daily', 'error')
            ok = pm.flush_pending(timeout=2)
        # no exception raised; queue drained
        self.assertTrue(ok)

    def test_record_provider_call_warning_throttled(self):
        from market_data import provider_metrics as pm

        broken = MagicMock()
        broken.add.side_effect = RuntimeError('redis down')
        with patch('market_data.provider_metrics.cache', broken), \
             patch('market_data.provider_metrics.logger') as log_mock:
            pm.record_provider_call('VCI', 'daily', 'error')
            pm.record_provider_call('VCI', 'daily', 'error')
            pm.record_provider_call('VCI', 'daily', 'error')
            self.assertTrue(pm.flush_pending(timeout=2))
        # throttled: only 1 warning per 60s window (6 window-attempts but first warns, rest throttled)
        self.assertEqual(log_mock.warning.call_count, 1)
        args = log_mock.warning.call_args[0]
        joined = ' '.join(str(a) for a in args)
        self.assertIn('provider_metrics', joined.lower())
        self.assertNotIn('api_key', joined.lower())
        self.assertNotIn('secret', joined.lower())

    def test_record_provider_call_rate_limited_outcome(self):
        from market_data import provider_metrics as pm

        fake = _FakeCache()
        with patch('market_data.provider_metrics.cache', fake):
            pm.record_provider_call('VCI', 'daily', 'rate_limited')
            self.assertTrue(pm.flush_pending(timeout=2))
        self.assertEqual(fake.store.get('metrics:provider:VCI:daily:rate_limited:1m'), 1)

    def test_record_provider_call_empty_outcome(self):
        from market_data import provider_metrics as pm

        fake = _FakeCache()
        with patch('market_data.provider_metrics.cache', fake):
            pm.record_provider_call('DNSE', 'intraday', 'empty')
            self.assertTrue(pm.flush_pending(timeout=2))
        self.assertEqual(fake.store.get('metrics:provider:DNSE:intraday:empty:1h'), 1)

    def test_record_provider_call_enum_normalization(self):
        from market_data import provider_metrics as pm

        fake = _FakeCache()
        with patch('market_data.provider_metrics.cache', fake):
            pm.record_provider_call('dnse', 'intraday', 'success')
            pm.record_provider_call('UNKNOWN_VENDOR', 'bogus', 'weird')
            pm.record_provider_call('', 'intraday', 'success')
            self.assertTrue(pm.flush_pending(timeout=2))
        self.assertEqual(fake.store.get('metrics:provider:DNSE:intraday:success:1m'), 1)
        self.assertEqual(fake.store.get('metrics:provider:other:other:other:1m'), 1)
        # empty provider should not record
        empty_keys = [k for k in fake.store.keys() if k.startswith('metrics:provider::')]
        self.assertEqual(empty_keys, [])

    def test_record_provider_call_empty_provider_noop(self):
        from market_data import provider_metrics as pm

        fake = _FakeCache()
        with patch('market_data.provider_metrics.cache', fake):
            pm.record_provider_call('', 'daily', 'success')
            pm.record_provider_call(None, 'daily', 'success')
            self.assertTrue(pm.flush_pending(timeout=2))
        self.assertEqual(fake.store, {})

    def test_kill_switch_disabled_no_cache(self):
        from market_data import provider_metrics as pm

        fake = _FakeCache()
        with patch('market_data.provider_metrics.cache', fake), \
             patch.dict('os.environ', {'PROVIDER_METRICS_ENABLED': 'false'}):
            pm.record_provider_call('VCI', 'daily', 'success')
            self.assertTrue(pm.flush_pending(timeout=2))
        self.assertEqual(fake.store, {})
        self.assertEqual(fake.add_calls, [])

    def test_hot_path_non_blocking(self):
        from market_data import provider_metrics as pm

        block = threading.Event()
        fake = _BlockingCache(block)
        with patch('market_data.provider_metrics.cache', fake):
            started = time.monotonic()
            for _ in range(100):
                pm.record_provider_call('VCI', 'daily', 'success')
            elapsed = time.monotonic() - started
            block.set()
            self.assertTrue(pm.flush_pending(timeout=2))
        self.assertLess(elapsed, 0.2)

    def test_queue_full_drops_without_raise(self):
        from market_data import provider_metrics as pm

        fake = _FakeCache()
        pm._queue = queue.Queue(maxsize=1)
        # prevent worker start so queue stays full deterministically
        pm._worker_started = True
        pm._queue.put(('VCI', 'daily', 'success'))
        with patch('market_data.provider_metrics.cache', fake):
            # should not raise even when full; drops extra items
            pm.record_provider_call('VCI', 'daily', 'success')
            pm.record_provider_call('VCI', 'daily', 'success')
        self.assertEqual(pm._queue.qsize(), 1)
        self.assertEqual(fake.add_calls, [])
        # drain manually
        while not pm._queue.empty():
            try:
                pm._queue.get_nowait()
                pm._queue.task_done()
            except Exception:
                break


import pandas as pd


class ProviderMetricsWiringTests(SimpleTestCase):
    def setUp(self):
        from market_data import provider_metrics as pm
        from market_data import vnbroker_adapter as va

        pm._last_warn = 0.0
        pm._queue = queue.Queue(maxsize=pm._QUEUE_MAX)
        pm._worker_started = False
        # S2: adapter gates through acquire_probe; SimpleTestCase forbids DB (legacy acquire reads it).
        self._probe_patch = patch.object(va, 'acquire_probe', return_value=True)
        self._probe_patch.start()

    def tearDown(self):
        from market_data import provider_metrics as pm

        self._probe_patch.stop()
        pm.flush_pending(timeout=1)
        # isolate: reset module globals so next test doesn't inherit warn throttle/queue state
        pm._last_warn = 0.0
        pm._queue = queue.Queue(maxsize=pm._QUEUE_MAX)
        pm._worker_started = False

    @patch('market_data.provider_metrics.record_provider_call')
    def test_wiring_daily_success(self, record_mock):
        from market_data import vnbroker_adapter as va

        df = pd.DataFrame([{
            'time': '2026-12-17', 'open': 1.0, 'high': 2.0, 'low': 0.5,
            'close': 1.5, 'volume': 100,
        }])
        quote = MagicMock()
        quote.history.return_value = df
        with patch.object(va, '_resolve_daily_history_source', return_value='VCI'), \
             patch.object(va, '_load_quote_class', return_value=MagicMock(return_value=quote)), \
             patch.object(va, 'is_circuit_open', return_value=False), \
             patch.object(va, 'get_soc_vnbroker_config', return_value={}), \
             patch.object(va, 'record_provider_success'), \
             patch.object(va, 'record_provider_failure'):
            rows = va.fetch_daily_history('FPT', days=1, source='VCI')
        self.assertTrue(rows)
        record_mock.assert_any_call('VCI', 'daily', 'success')

    @patch('market_data.provider_metrics.record_provider_call')
    def test_wiring_daily_rate_limited_still_raises(self, record_mock):
        from market_data import vnbroker_adapter as va

        quote = MagicMock()
        quote.history.side_effect = Exception('HTTP 429 too many requests')
        with patch.object(va, '_resolve_daily_history_source', return_value='VCI'), \
             patch.object(va, '_load_quote_class', return_value=MagicMock(return_value=quote)), \
             patch.object(va, 'is_circuit_open', return_value=False), \
             patch.object(va, 'get_soc_vnbroker_config', return_value={}), \
             patch.object(va, 'record_provider_success'), \
             patch.object(va, 'record_provider_failure'):
            with self.assertRaises(va.VnbrokerRateLimitError):
                va.fetch_daily_history('FPT', days=1, source='VCI')
        record_mock.assert_any_call('VCI', 'daily', 'rate_limited')

    @patch('market_data.provider_metrics.record_provider_call')
    def test_wiring_intraday_frame_success(self, record_mock):
        from market_data import vnbroker_adapter as va

        frame = pd.DataFrame([{'time': '2026-12-17 09:00:00', 'price': 10, 'volume': 1}])
        with patch.object(va, '_build_intraday_source_candidates', return_value=['DNSE']), \
             patch.object(va, '_circuit_open_provider', return_value=False), \
             patch.object(va, '_circuit_record_provider'), \
             patch.object(va, 'record_provider_success'), \
             patch.object(va, 'record_provider_failure'), \
             patch.object(va, 'get_active_config', return_value=MagicMock(data_source='DNSE')), \
             patch.object(va, '_resolve_dnse_realtime_credentials', return_value=('k', 's')), \
             patch.object(va, '_fetch_dnse_realtime_frame', return_value=frame), \
             patch.dict('os.environ', {'INTRADAY_DNSE_RT_ENABLED': 'true'}):
            out, source = va._fetch_intraday_frame('FPT', page_size=10)
        self.assertEqual(source, 'DNSE')
        self.assertFalse(out.empty)
        record_mock.assert_any_call('DNSE', 'intraday', 'success')

    @patch('market_data.provider_metrics.record_provider_call')
    def test_wiring_intraday_frame_empty(self, record_mock):
        from market_data import vnbroker_adapter as va

        empty = pd.DataFrame()
        with patch.object(va, '_build_intraday_source_candidates', return_value=['DNSE']), \
             patch.object(va, '_circuit_open_provider', return_value=False), \
             patch.object(va, '_circuit_record_provider'), \
             patch.object(va, 'get_active_config', return_value=MagicMock(data_source='DNSE')), \
             patch.object(va, '_resolve_dnse_realtime_credentials', return_value=('k', 's')), \
             patch.object(va, '_fetch_dnse_realtime_frame', return_value=empty), \
             patch.dict('os.environ', {'INTRADAY_DNSE_RT_ENABLED': 'true'}):
            out, source = va._fetch_intraday_frame('FPT', page_size=10)
        self.assertIsNone(source)
        record_mock.assert_any_call('DNSE', 'intraday', 'empty')

    @patch('market_data.provider_metrics.record_provider_call')
    def test_wiring_intraday_tape_no_double_count(self, record_mock):
        from market_data import vnbroker_adapter as va

        frame = pd.DataFrame([{'time': '2026-12-17 09:00:00', 'price': 10, 'volume': 1, 'match_type': 'm', 'side': 'b'}])
        with patch.object(va, '_fetch_intraday_frame', return_value=(frame, 'DNSE')) as fetch_mock, \
             patch.object(va, '_normalize_intraday_trade_rows', return_value=[{'price': 10}]), \
             patch.object(va, '_publish_intraday_stream'), \
             patch.object(va.cache, 'get', return_value=None), \
             patch.object(va.cache, 'set'):
            va.fetch_intraday_tape('FPT', page_size=10, bypass_cache=True)
        # leaf _fetch_intraday_frame is called once; tape should NOT record separately
        fetch_mock.assert_called_once()
        # only intraday domain recorded by leaf, not a second tape-specific record
        tape_calls = [c for c in record_mock.call_args_list if c.args[1] == 'intraday_tape_history']
        self.assertEqual(tape_calls, [])
