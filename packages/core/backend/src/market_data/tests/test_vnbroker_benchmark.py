import threading
import time
from unittest.mock import patch

from django.test import TestCase

from market_data.vnbroker_benchmark import (
    get_latest_price_board_benchmark_report,
    run_price_board_provider_benchmark,
)


class VnbrokerBenchmarkTests(TestCase):
    @patch('market_data.vnbroker_benchmark._fetch_intraday_frame', return_value=(None, None))
    @patch('market_data.vnbroker_benchmark.fetch_price_board_snapshot')
    def test_run_price_board_provider_benchmark_builds_cached_report(self, fetch_snapshot_mock, _fetch_intraday_mock):
        fetch_snapshot_mock.return_value = [{'symbol': 'FPT'}]

        report = run_price_board_provider_benchmark(
            {
                'symbol': 'FPT',
                'providers': ['KBS'],
                'concurrency_levels': [2],
                'runs': 1,
                'duration_seconds': 10,
                'timeout_seconds': 8,
            }
        )

        cached = get_latest_price_board_benchmark_report()
        self.assertEqual(report['status'], 'completed')
        self.assertEqual(report['symbol'], 'FPT')
        self.assertEqual(len(report['results']), 1)
        self.assertEqual(report['recommendation']['primary_provider'], 'KBS')
        self.assertEqual(cached['symbol'], 'FPT')
        self.assertEqual(fetch_snapshot_mock.call_count, 2)
        self.assertIn('dnse_intraday_leg', report)

    @patch('market_data.vnbroker_benchmark.fetch_price_board_snapshot')
    def test_control_case_known_latency_per_request(self, fetch_snapshot_mock):
        # Deterministic per-request latencies: 5 concurrent workers, 1 run.
        # Each worker sleeps a known amount; run elapsed ~max = 0.5.
        # Old code: 1 run-latency sample ~0.5 => p50 ~0.5 (WRONG for per-request).
        # New code: 5 per-request samples ~[0.1..0.5] => p50 ~0.3.
        delays = [0.1, 0.2, 0.3, 0.4, 0.5]
        lock = threading.Lock()
        idx = {'i': 0}

        def side_effect(*args, **kwargs):
            with lock:
                i = idx['i']
                idx['i'] += 1
            time.sleep(delays[i % len(delays)])
            return [{'symbol': 'VNM', 'price': 1, 'volume': 1, 'source': 'KBS'}]

        fetch_snapshot_mock.side_effect = side_effect

        from market_data.vnbroker_benchmark import _benchmark_single_provider_concurrency

        result = _benchmark_single_provider_concurrency(
            provider='KBS', symbol='VNM', timeout_seconds=5, concurrency=5, runs=1,
        )

        self.assertEqual(result['request_latency_samples'], 5)
        self.assertEqual(result['total_requests'], 5)
        self.assertAlmostEqual(result['p50_latency_seconds'], 0.3, delta=0.1)
        self.assertAlmostEqual(result['p95_latency_seconds'], 0.5, delta=0.1)

    @patch('market_data.vnbroker_benchmark.fetch_price_board_snapshot')
    def test_timeout_records_latency_sample(self, fetch_snapshot_mock):
        # Two workers block until released; timeout is 1s so both timeout.
        # New code must record exactly 2 timeout samples == timeout budget.
        release = threading.Event()

        def side_effect(*args, **kwargs):
            release.wait(timeout=5)
            return [{'symbol': 'VNM'}]

        fetch_snapshot_mock.side_effect = side_effect

        from market_data.vnbroker_benchmark import _benchmark_single_provider_concurrency

        result = _benchmark_single_provider_concurrency(
            provider='KBS', symbol='VNM', timeout_seconds=1, concurrency=2, runs=1,
        )
        try:
            self.assertEqual(result['timeout_errors'], 2)
            self.assertEqual(result['request_latency_samples'], 2)
            self.assertEqual(result['total_requests'], 2)
            # timeout samples are recorded as timeout budget (1.0s)
            self.assertAlmostEqual(result['p50_latency_seconds'], 1.0, delta=0.15)
        finally:
            release.set()

    @patch('market_data.vnbroker_benchmark.fetch_price_board_snapshot')
    def test_mixed_completion_no_double_count(self, fetch_snapshot_mock):
        # 1 worker returns fast, 1 worker blocks past as_completed timeout.
        # Must NOT double-count the fast worker when timeout handler drains.
        release = threading.Event()
        lock = threading.Lock()
        calls = {'n': 0}

        def side_effect(*args, **kwargs):
            with lock:
                calls['n'] += 1
                n = calls['n']
            if n == 1:
                return [{'symbol': 'VNM', 'price': 1, 'volume': 1, 'source': 'KBS'}]
            release.wait(timeout=10)
            return [{'symbol': 'VNM', 'price': 1, 'volume': 1, 'source': 'KBS'}]

        fetch_snapshot_mock.side_effect = side_effect

        from market_data.vnbroker_benchmark import _benchmark_single_provider_concurrency

        result = _benchmark_single_provider_concurrency(
            provider='KBS', symbol='VNM', timeout_seconds=1, concurrency=2, runs=1,
        )
        try:
            self.assertEqual(result['total_requests'], 2)
            self.assertEqual(result['request_latency_samples'], 2)
            self.assertEqual(result['success_requests'], 1)
            self.assertEqual(result['timeout_errors'], 1)
        finally:
            release.set()

    def test_dnse_leg_label_from_actual_source(self):
        # DNSE leg must use actual source returned by _fetch_intraday_frame.
        from market_data.vnbroker_benchmark import _run_dnse_intraday_leg

        # case 1: actual DNSE
        with patch('market_data.vnbroker_benchmark._fetch_intraday_frame', return_value=(object(), 'DNSE')):
            row = _run_dnse_intraday_leg('VNM')
        self.assertEqual(row['provider_requested'], 'DNSE')
        self.assertEqual(row['provider_effective'], 'DNSE')
        self.assertTrue(row['label_valid'])

        # case 2: fallback to VCI (DNSE skipped)
        import pandas as pd
        with patch('market_data.vnbroker_benchmark._fetch_intraday_frame', return_value=(pd.DataFrame({'a':[1]}), 'VCI')):
            row = _run_dnse_intraday_leg('VNM')
        self.assertEqual(row['provider_effective'], 'VCI')
        self.assertFalse(row['label_valid'])

        # case 3: no source
        with patch('market_data.vnbroker_benchmark._fetch_intraday_frame', return_value=(pd.DataFrame(), None)):
            row = _run_dnse_intraday_leg('VNM')
        self.assertEqual(row['status'], 'CHUA_CHAY')
        self.assertEqual(row['skipped_reason'], 'no_source_available')
        self.assertFalse(row['label_valid'])

    @patch('market_data.vnbroker_benchmark.fetch_price_board_snapshot')
    def test_price_board_dnse_request_is_labeled_invalid(self, fetch_snapshot_mock):
        # Price-board benchmark must not label DNSE as effective when override happens.
        from market_data.vnbroker_benchmark import _benchmark_single_provider_concurrency, build_runtime_recommendation

        fetch_snapshot_mock.return_value = [{'symbol': 'VNM', 'price': 1, 'volume': 1, 'source': 'VCI'}]

        result = _benchmark_single_provider_concurrency(
            provider='DNSE', symbol='VNM', timeout_seconds=5, concurrency=1, runs=1,
        )
        self.assertEqual(result['provider_requested'], 'DNSE')
        self.assertEqual(result['provider_effective'], 'VCI')
        self.assertFalse(result['label_valid'])

        # recommendation must not pick DNSE from invalid rows
        rec = build_runtime_recommendation([result])
        self.assertNotEqual(rec.get('primary_provider'), 'DNSE')
        runtime_patch = rec.get('runtime_patch') or {}
        self.assertNotIn('DNSE', runtime_patch.get('fallback_sources', []))
        self.assertNotEqual(runtime_patch.get('price_board_source'), 'DNSE')

    def test_price_board_dnse_never_calls_dnse_quote_class(self):
        # AC3(e) integration: real adapter path must override DNSE -> VCI/KBS and never load DNSE quote class.
        from market_data.vnbroker_adapter import fetch_price_board_snapshots_batch

        class _Quote:
            @staticmethod
            def fetch_multiple(**kwargs):
                import pandas as pd
                df = pd.DataFrame([{'time': '2026-12-17', 'open': 1, 'high': 1, 'low': 1, 'close': 1, 'volume': 1}])
                df.attrs['symbol'] = 'VNM'
                return [df]

        def _load(source):
            if str(source).upper() == 'DNSE':
                raise AssertionError('DNSE quote class must not be called')
            return _Quote

        with patch('market_data.vnbroker_adapter._load_quote_class', side_effect=_load), \
             patch('market_data.vnbroker_adapter.is_circuit_open', return_value=False), \
             patch('market_data.vnbroker_adapter._provider_available', return_value=True), \
             patch('market_data.vnbroker_adapter.record_provider_success'), \
             patch('market_data.vnbroker_adapter.record_provider_failure'), \
             patch('market_data.provider_metrics.record_provider_call'):
            out = fetch_price_board_snapshots_batch(['VNM'], source='DNSE')

        self.assertIn('VNM', out)
        self.assertEqual(out['VNM']['source'], 'VCI')
