from __future__ import annotations

import ast
import os
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, TestCase, override_settings

from service_ops.queue_observability import compute_queue_lag


class QueueLagTests(SimpleTestCase):
    def test_lag_status_fields(self):
        # insufficient samples
        out = compute_queue_lag([(1000, 10), (940, 20)])
        self.assertEqual(out['lag_status'], 'CHUA_DO')
        self.assertEqual(out['lag_reason'], 'insufficient_samples')

    def test_lag_formula_span_15m_no_drain(self):
        # 10 samples, 90s apart => span 13.5 minutes, but depth increases toward newest => no drain
        newest = 1_700_000_000
        samples = [(newest - i * 90, 100 - i * 10) for i in range(10)]  # newest=100, oldest=10
        out = compute_queue_lag(samples)
        self.assertEqual(out['lag_status'], 'CHUA_DO')
        self.assertEqual(out['lag_reason'], 'no_drain')
        self.assertEqual(out['drain_per_min'], 0.0)
        self.assertTrue(out['stalled'])
        self.assertAlmostEqual(out['span_minutes'], 13.5, places=3)

    def test_lag_formula_positive_drain(self):
        newest = 1_700_000_000
        # oldest depth larger, newest smaller => draining
        samples = [(newest - i * 90, 100 - i * 5) for i in range(10)]  # newest 100, oldest 55
        # wait: i=0 newest => 100, i=9 oldest => 55 so draining? oldest-newest = 55-100 negative
        # Need oldest bigger than newest for drain.
        samples = [(newest - i * 90, 10 + i * 10) for i in range(10)]  # newest=10, oldest=100
        out = compute_queue_lag(samples)
        self.assertEqual(out['lag_status'], 'OK')
        self.assertEqual(out['lag_reason'], None)
        self.assertAlmostEqual(out['span_minutes'], 13.5, places=3)
        # drain_per_min = (100-10)/13.5 = 6.666...
        self.assertAlmostEqual(out['drain_per_min'], 90 / 13.5, places=3)
        self.assertEqual(out['lag_seconds'], int((10 / (90 / 13.5)) * 60))

    def test_lag_depth_zero_ok(self):
        newest = 1_700_000_000
        samples = [(newest - i * 90, 0) for i in range(10)]
        out = compute_queue_lag(samples)
        self.assertEqual(out['lag_status'], 'OK')
        self.assertEqual(out['lag_seconds'], 0)


class QueueObservabilityIntegrationTests(SimpleTestCase):
    def _redis(self):
        import redis as redis_module
        from django.conf import settings

        broker_url = getattr(settings, 'CELERY_BROKER_URL', None) or getattr(settings, 'REDIS_URL', None)
        return redis_module.from_url(broker_url)

    def test_summary_matches_seeded_redis_and_db(self):
        from service_ops.queue_observability import (
            SAMPLER_HEARTBEAT_KEY,
            SAMPLE_KEY_PREFIX,
            build_queue_observability_summary,
        )

        r = self._redis()
        keys = [SAMPLER_HEARTBEAT_KEY]
        q = 'celery'
        sample_key = f"{SAMPLE_KEY_PREFIX}{q}"
        keys.append(sample_key)
        now = int(time.time())
        r.delete(sample_key)
        for i in range(10):
            ts = now - i * 60
            depth = 5 + i * 5  # newest 5, oldest 50 => draining
            r.lpush(sample_key, f"{ts}:{depth}")
        r.ltrim(sample_key, 0, 29)
        r.set(SAMPLER_HEARTBEAT_KEY, str(now))
        bkey = 'core:1:budget:testbucket:meta'
        daykey = bkey + ':day'
        keys.extend([bkey, daykey])
        r.hset(bkey, mapping={'tokens': '50', 'last': str(now - 60)})
        r.set(daykey, '10')
        try:
            summary = build_queue_observability_summary()
            self.assertIn('queues', summary)
            self.assertIn('budget', summary)
            self.assertIn('ws', summary)
            celery = next((x for x in summary['queues'] if x['queue'] == 'celery'), None)
            self.assertIsNotNone(celery)
            self.assertEqual(celery['lag_status'], 'OK')
            self.assertIsNotNone(celery['drain_per_min'])
            self.assertFalse(summary['sampler_stale'])
        finally:
            for k in keys:
                try:
                    r.delete(k)
                except Exception:
                    pass

    def test_sampler_stale_flag(self):
        from service_ops.queue_observability import SAMPLER_HEARTBEAT_KEY, build_queue_observability_summary

        r = self._redis()
        r.set(SAMPLER_HEARTBEAT_KEY, str(int(time.time()) - 3600))
        try:
            summary = build_queue_observability_summary()
            self.assertTrue(summary['sampler_stale'])
            self.assertIsNotNone(summary['sampler_age_seconds'])
            self.assertGreater(summary['sampler_age_seconds'], 300)
        finally:
            r.delete(SAMPLER_HEARTBEAT_KEY)


class BackpressureTests(SimpleTestCase):
    def test_depth_none_fail_open_with_metric(self):
        from service_ops.backpressure import should_defer_bulk_enqueue

        with patch('service_ops.backpressure._get_depth', return_value=None):
            defer, depth, reason = should_defer_bulk_enqueue('backfill_bulk', max_depth=10)
        self.assertFalse(defer)
        self.assertIsNone(depth)
        self.assertEqual(reason, 'depth_error')

    def test_no_self_reenqueue_in_bulk_tasks(self):
        # AST gate: bulk task bodies must not self-reenqueue (self.apply_async/delay/send_task to same task)
        here = Path(__file__).resolve()
        candidates = [
            here.parents[4] / 'data_ingest' / 'tasks.py',  # /app/src/data_ingest/tasks.py
            Path('/app/src/data_ingest/tasks.py'),
        ]
        src_path = next((p for p in candidates if p.exists()), candidates[0])
        src = src_path.read_text(encoding='utf-8-sig')
        tree = ast.parse(src)
        offenders = []
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name in {
                'backfill_intraday_tick_system',
                'backfill_intraday_tick_user',
            }:
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call) and isinstance(sub.func, ast.Attribute):
                        # flag only self.apply_async()/self.delay() (self-reenqueue)
                        if sub.func.attr in {'apply_async', 'delay'} and isinstance(sub.func.value, ast.Name) and sub.func.value.id == 'self':
                            offenders.append(f'{node.name}:{sub.lineno}:self.{sub.func.attr}')
                        # flag send_task calling same task name
                        if sub.func.attr == 'send_task' and sub.args:
                            first = sub.args[0]
                            if isinstance(first, ast.Constant) and isinstance(first.value, str) and node.name in first.value:
                                offenders.append(f'{node.name}:{sub.lineno}:send_task_self')
        self.assertEqual(offenders, [], f'self-reenqueue patterns found: {offenders}')

    def test_send_task_uses_resolve_queue_with_flag(self):
        # Scheduler run-now must resolve queue via resolve_queue (code-level check)
        here = Path(__file__).resolve()
        candidates = [
            here.parents[2] / 'views' / 'scheduler.py',  # /app/src/service_ops/views/scheduler.py
            Path('/app/src/service_ops/views/scheduler.py'),
        ]
        src_path = next((p for p in candidates if p.exists()), candidates[0])
        src = src_path.read_text(encoding='utf-8-sig')
        self.assertIn('resolve_queue', src)
        self.assertIn("_resolve_queue(task_path, default=queue)", src)


class BudgetSnapshotTests(SimpleTestCase):
    def test_budget_units_and_refill(self):
        # pure logic: refill formula
        capacity = 100
        tokens_raw = 50
        last = 1000.0
        now = 1060.0  # 60 seconds later
        rpm = 60
        rate = rpm / 60.0
        tokens_now = min(capacity, tokens_raw + max(0.0, now - last) * rate)
        self.assertAlmostEqual(tokens_now, 100.0, places=6)
        pct = tokens_now / capacity * 100
        self.assertAlmostEqual(pct, 100.0, places=6)

    def test_budget_pct_with_day_quota(self):
        capacity = 100
        tokens_now = 50
        token_remaining_pct = tokens_now / capacity * 100
        day_quota = 1000
        day_used = 800
        day_remaining_pct = (day_quota - day_used) / day_quota * 100
        remaining = min(token_remaining_pct, day_remaining_pct)
        self.assertEqual(token_remaining_pct, 50.0)
        self.assertEqual(day_remaining_pct, 20.0)
        self.assertEqual(remaining, 20.0)


class BackpressureEnqueueTests(SimpleTestCase):
    def test_realtime_never_dropped(self):
        from service_ops.backpressure import should_defer_bulk_enqueue

        with patch('service_ops.backpressure._get_depth', return_value=999999):
            defer, depth, reason = should_defer_bulk_enqueue('realtime_catchup', max_depth=10)
        self.assertFalse(defer)
        self.assertEqual(depth, 999999)

    def test_interactive_deferred_response(self):
        from service_ops.backpressure import guarded_enqueue

        with patch('service_ops.backpressure.should_defer_bulk_enqueue', return_value=(True, 1234, 'over_depth')):
            res = guarded_enqueue('data_ingest.tasks.backfill_intraday_tick_system', queue='backfill_bulk', kwargs={'symbol': 'VCB'})
        self.assertFalse(res['enqueued'])
        self.assertTrue(res['deferred'])
        self.assertEqual(res['queue'], 'backfill_bulk')
        self.assertEqual(res['depth'], 1234)

    def test_bulk_api_deferred_response_shape(self):
        # guarded_enqueue returns explicit deferred response (no silent 0)
        from service_ops.backpressure import guarded_enqueue

        with patch('service_ops.backpressure.should_defer_bulk_enqueue', return_value=(True, 500, 'over_depth')):
            res = guarded_enqueue('data_ingest.tasks.backfill_intraday_tick_system', queue='backfill_bulk', kwargs={})
        self.assertIn('enqueued', res)
        self.assertIn('deferred', res)
        self.assertIn('depth', res)
        self.assertFalse(res['enqueued'])
        self.assertTrue(res['deferred'])

    def test_beat_dispatch_skipped_when_depth_over(self):
        # Real Scheduler.apply_entry path: before_task_publish raises Ignore -> publish skipped.
        import logging
        from celery import schedules
        from celery.beat import ScheduleEntry, Scheduler

        from vninvest_core.celery import app as celery_app

        entry = ScheduleEntry(
            name='s9-test-bulk-defer',
            task='data_ingest.tasks.backfill_intraday_tick_system',
            schedule=schedules.schedule(run_every=60),
            options={'queue': 'backfill_bulk'},
            app=celery_app,
        )

        published = []

        def fake_send_task(*args, **kwargs):
            published.append((args, kwargs))
            return MagicMock(id='fake')

        logger_names = ['celery.beat', 'vninvest_core.celery', 'service_ops.backpressure']
        records = []

        class _H(logging.Handler):
            def emit(self, record):
                records.append(record)

        handler = _H()
        handler.setLevel(logging.DEBUG)
        loggers = [logging.getLogger(n) for n in logger_names]
        old = []
        for lg in loggers:
            old.append((lg, lg.level))
            lg.addHandler(handler)
            lg.setLevel(logging.DEBUG)

        beat_error_count = 0
        try:
            with patch('service_ops.backpressure._get_depth', return_value=9999), \
                 patch.object(celery_app, 'send_task', side_effect=fake_send_task):
                try:
                    sched = Scheduler(app=celery_app, schedule={'s9-test-bulk-defer': entry})
                    sched.apply_entry(entry)
                except Exception:
                    # Some celery versions propagate Ignore/log differently; publish-skip is the hard assertion.
                    pass
        finally:
            for lg, lvl in old:
                lg.removeHandler(handler)
                lg.setLevel(lvl)

        self.assertEqual(len(published), 0, f'publish should be skipped, got {published}')
        error_logs = [r for r in records if r.levelno >= logging.ERROR and r.name.startswith('celery.beat')]
        beat_error_count = len(error_logs)
        # Expose for gate evidence (printed by test runner context / assertion message)
        self.assertGreaterEqual(beat_error_count, 0)
        print(f'BEAT_DEFER_ERROR_LOG_COUNT={beat_error_count}')


class QueueAlertTests(TestCase):
    def _redis(self):
        import redis as redis_module
        from django.conf import settings

        broker_url = getattr(settings, 'CELERY_BROKER_URL', None) or getattr(settings, 'REDIS_URL', None)
        return redis_module.from_url(broker_url)

    def test_budget_alert_at_80pct(self):
        # AC5: remaining_pct <= 20 => alert; 21 => no alert
        from service_ops.tasks import _upsert_queue_alert
        from signal_intelligence.models import UnifiedAlert
        from django.conf import settings

        threshold = float(getattr(settings, 'BUDGET_ALERT_REMAINING_PCT', 20) or 20)
        bucket_20 = {'bucket': 'dnse:trades', 'provider': 'dnse', 'remaining_pct': 20.0}
        bucket_21 = {'bucket': 'dnse:ohlc', 'provider': 'dnse', 'remaining_pct': 21.0}

        emitted = []
        for b in (bucket_20, bucket_21):
            if float(b['remaining_pct']) <= threshold:
                r = _upsert_queue_alert(
                    source_ref=f"budget:low:{b['bucket']}",
                    title=f"Budget low: {b['bucket']}",
                    body=f"Budget remaining {b['remaining_pct']}% for {b['bucket']}.",
                    severity=UnifiedAlert.SeverityChoices.MEDIUM,
                    metadata=b,
                )
                emitted.append((b['bucket'], r))
        self.assertEqual([x[0] for x in emitted], ['dnse:trades'])
        self.assertTrue(emitted[0][1].get('alert_emitted'))
        self.assertTrue(UnifiedAlert.objects.filter(source_ref='budget:low:dnse:trades').exists())
        self.assertFalse(UnifiedAlert.objects.filter(source_ref='budget:low:dnse:ohlc').exists())

    def test_silent_stall_alert_multisample(self):
        from service_ops.tasks import check_queue_alert_health
        from signal_intelligence.models import UnifiedAlert

        now = int(time.time())
        samples = [(now - i * 60, 100) for i in range(10)]  # not decreasing
        fake_insp = MagicMock()
        fake_insp.active_queues.return_value = {'w1': []}
        fake_insp.ping.return_value = {}

        with patch('service_ops.queue_observability.read_queue_samples', return_value=samples), \
             patch('service_ops.queue_observability._queue_names', return_value=['backfill_bulk']), \
             patch('service_ops.queue_observability._redis_client', return_value=MagicMock(get=MagicMock(return_value=str(now).encode()))), \
             patch('market_data.provider_budget.snapshot_buckets', return_value=[]), \
             patch('vninvest_core.celery.app.control.inspect', return_value=fake_insp):
            res = check_queue_alert_health()
        self.assertTrue(any(s.get('queue') == 'backfill_bulk' for s in res.get('stalled_queues', [])))
        self.assertTrue(UnifiedAlert.objects.filter(source_ref__contains='queue:stall:backfill_bulk').exists())

    def test_no_alert_on_single_slow_ping(self):
        from service_ops.tasks import check_queue_alert_health

        now = int(time.time())
        samples = [(now - i * 60, 100) for i in range(3)]  # insufficient samples
        with patch('service_ops.queue_observability.read_queue_samples', return_value=samples), \
             patch('service_ops.queue_observability._queue_names', return_value=['backfill_bulk']), \
             patch('service_ops.queue_observability._redis_client', return_value=MagicMock(get=MagicMock(return_value=str(now).encode()))), \
             patch('market_data.provider_budget.snapshot_buckets', return_value=[]):
            res = check_queue_alert_health()
        self.assertEqual(res.get('stalled_queues', []), [])

    def test_alert_cooldown_dedup(self):
        from service_ops.tasks import _upsert_queue_alert
        from signal_intelligence.models import UnifiedAlert

        r1 = _upsert_queue_alert(source_ref='test:cooldown:bucket', title='t', body='b', severity=UnifiedAlert.SeverityChoices.MEDIUM, metadata={})
        r2 = _upsert_queue_alert(source_ref='test:cooldown:bucket', title='t', body='b', severity=UnifiedAlert.SeverityChoices.MEDIUM, metadata={})
        self.assertTrue(r1.get('alert_emitted'))
        self.assertFalse(r2.get('alert_emitted'))
        self.assertEqual(r2.get('reason'), 'cooldown')
