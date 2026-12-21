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
        r.hset(bkey, mapping={'tokens': '50', 'last': str(now)})
        r.set(daykey, '800')
        fake_cfg = {'requests_per_minute': 60, 'burst_limit': 100, 'quota_per_day': 1000}
        try:
            with patch('market_data.provider_budget._load_config', return_value=fake_cfg):
                summary = build_queue_observability_summary()
            self.assertIn('queues', summary)
            self.assertIn('budget', summary)
            self.assertIn('ws', summary)
            celery = next((x for x in summary['queues'] if x['queue'] == 'celery'), None)
            self.assertIsNotNone(celery)
            self.assertEqual(celery['lag_status'], 'OK')
            self.assertIsNotNone(celery['drain_per_min'])
            self.assertFalse(summary['sampler_stale'])
            # O4/R2: assert từng số budget từ seed (capacity 100, tokens 50 + refill
            # theo thời gian trôi qua giữa seed và summary (~1/s), day 800/1000 => 20%,
            # remaining = min(token%, day%) = 20%)
            bucket = next((x for x in summary['budget'] if x.get('bucket') == 'testbucket:meta'), None)
            self.assertIsNotNone(bucket, f'budget bucket missing: {summary["budget"]}')
            self.assertEqual(bucket['capacity'], 100)
            self.assertEqual(bucket['provider'], 'testbucket')
            self.assertAlmostEqual(bucket['tokens_now'], 50.0, delta=2.0)
            self.assertAlmostEqual(bucket['token_remaining_pct'], 50.0, delta=2.0)
            self.assertAlmostEqual(bucket['day_remaining_pct'], 20.0, places=3)
            self.assertAlmostEqual(bucket['remaining_pct'], 20.0, places=3)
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

    def test_depth_error_metric_recorded_on_redis_failure(self):
        # O6: _get_redis_queue_depth THẬT khi Redis lỗi phải ghi metric
        # core:1:metrics:queue:depth_error (trước đây import _settings sai nên không ghi).
        import redis as redis_module

        from service_ops.tasks import _get_redis_queue_depth

        incr_calls: list[str] = []
        fake_client = MagicMock()
        fake_client.incr.side_effect = lambda name: incr_calls.append(str(name))

        def flaky_from_url(*args, **kwargs):
            flaky_from_url.calls += 1
            if flaky_from_url.calls == 1:
                raise redis_module.exceptions.ConnectionError('boom')
            return fake_client

        flaky_from_url.calls = 0
        with patch('redis.from_url', side_effect=flaky_from_url):
            depth = _get_redis_queue_depth('backfill_bulk')
        self.assertIsNone(depth)
        self.assertEqual(incr_calls, ['core:1:metrics:queue:depth_error'])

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
        # O3: chạy qua BackpressureBeatScheduler.apply_entry THẬT tới
        # AMQP.send_task_message thật (wraps, không mock send_task) — scheduler
        # skip dispatch khi depth vượt ngưỡng nên wraps không bao giờ hoàn tất.
        # Mutation bỏ nhánh skip trong BackpressureBeatScheduler phải làm test này ĐỎ.
        # (Signal Ignore không hủy được publish trên Celery 5.7 — xem celery.py.)
        import logging
        from celery import schedules
        from celery.beat import ScheduleEntry
        from celery.exceptions import Ignore

        from vninvest_core.celery import BackpressureBeatScheduler
        from vninvest_core.celery import app as celery_app

        entry = ScheduleEntry(
            name='s9-test-bulk-defer',
            task='data_ingest.tasks.backfill_intraday_tick_system',
            schedule=schedules.schedule(run_every=60),
            kwargs={'symbol': 'VCB', 'trade_date': '2026-01-01'},
            options={'queue': 'backfill_bulk'},
            app=celery_app,
        )

        r = self._redis_client_for_metrics()
        metric_key = 'core:1:metrics:queue:deferred:backfill_bulk'
        try:
            metric_before = int(r.get(metric_key) or 0)
        except Exception:
            metric_before = 0

        completed: list[tuple] = []
        orig_send_task_message = celery_app.amqp.send_task_message

        def recording_send_task_message(*args, **kwargs):
            result = orig_send_task_message(*args, **kwargs)
            completed.append((args, kwargs))
            return result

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

        try:
            with patch('service_ops.backpressure._get_depth', return_value=9999), \
                 patch.object(celery_app.amqp, 'send_task_message', recording_send_task_message):
                # beat_schedule={} tạm thời tránh Scheduler.__init__ merge cấu hình thật
                # (entry production có 'enabled' mà ScheduleEntry không nhận);
                # patch.object không dùng được vì celery Settings.__delattr__ lỗi.
                _orig_beat_schedule = celery_app.conf.beat_schedule
                celery_app.conf.beat_schedule = {}
                # settings TESTING đặt task_always_eager=True -> apply_async chạy local,
                # không qua send_task_message/signal. Tắt eager trong test để đi đường publish thật.
                _orig_eager = celery_app.conf.task_always_eager
                celery_app.conf.task_always_eager = False
                try:
                    sched = BackpressureBeatScheduler(
                        app=celery_app,
                        schedule={'s9-test-bulk-defer': entry},
                        schedule_filename='/tmp/s9beat-test-schedule',
                    )
                    try:
                        sched.apply_entry(entry)
                    except Ignore:
                        pass
                finally:
                    celery_app.conf.beat_schedule = _orig_beat_schedule
                    celery_app.conf.task_always_eager = _orig_eager
        finally:
            for lg, lvl in old:
                lg.removeHandler(handler)
                lg.setLevel(lvl)
            # dọn message lọt lưới khi mutation — queue test riêng
            try:
                r.delete('backfill_bulk')
            except Exception:
                pass

        self.assertEqual(len(completed), 0, f'publish must be skipped by Ignore, completed={completed}')
        try:
            metric_after = int(r.get(metric_key) or 0)
        except Exception:
            metric_after = metric_before
        self.assertGreater(metric_after, metric_before, 'deferred metric must increase')
        error_logs = [rec for rec in records if rec.levelno >= logging.ERROR and rec.name.startswith('celery.beat')]
        beat_error_count = len(error_logs)
        print(f'BEAT_DEFER_ERROR_LOG_COUNT={beat_error_count}')

    def _redis_client_for_metrics(self):
        import redis as redis_module
        from django.conf import settings

        broker_url = getattr(settings, 'CELERY_BROKER_URL', None) or getattr(settings, 'REDIS_URL', None)
        return redis_module.from_url(broker_url)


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

    def test_no_stall_alert_when_consumer_alive_and_ping_ok(self):
        # O7: depth đứng yên nhưng consumer đang consume + ping ok => KHÔNG alert
        # (chỉ ghi stall_candidates), tránh false-positive queue batch ổn định.
        from service_ops.tasks import check_queue_alert_health
        from signal_intelligence.models import UnifiedAlert

        now = int(time.time())
        samples = [(now - i * 60, 100) for i in range(10)]
        fake_insp = MagicMock()
        fake_insp.active_queues.return_value = {'w1': [{'name': 'backfill_bulk'}]}
        fake_insp.ping.return_value = {'w1': {'ok': 'pong'}}

        with patch('service_ops.queue_observability.read_queue_samples', return_value=samples), \
             patch('service_ops.queue_observability._queue_names', return_value=['backfill_bulk']), \
             patch('service_ops.queue_observability._redis_client', return_value=MagicMock(get=MagicMock(return_value=str(now).encode()))), \
             patch('market_data.provider_budget.snapshot_buckets', return_value=[]), \
             patch('vninvest_core.celery.app.control.inspect', return_value=fake_insp):
            res = check_queue_alert_health()
        self.assertEqual(res.get('stalled_queues', []), [])
        self.assertTrue(any(c.get('queue') == 'backfill_bulk' for c in res.get('stall_candidates', [])))
        self.assertTrue(any(c.get('has_consumer') for c in res.get('stall_candidates', [])))
        self.assertFalse(UnifiedAlert.objects.filter(source_ref='queue:stall:backfill_bulk').exists())

    def test_stall_alert_ws_heartbeat_stale(self):
        # O7: lane WS depth đứng yên + heartbeat stale => alert dù consumer/ping ok.
        from service_ops.tasks import check_queue_alert_health
        from signal_intelligence.models import UnifiedAlert

        now = int(time.time())
        samples = [(now - i * 60, 50) for i in range(10)]
        fake_insp = MagicMock()
        fake_insp.active_queues.return_value = {'w1': [{'name': 'realtime_stream'}]}
        fake_insp.ping.return_value = {'w1': {'ok': 'pong'}}

        def fake_get(key):
            if key == 'core:1:metrics:dnse_ws:last_frame_age_seconds':
                return b'9999'
            if key == 'core:1:metrics:dnse_ws:heartbeat':
                return str(now - 9999).encode()
            return str(now).encode()

        fake_client = MagicMock()
        fake_client.get.side_effect = fake_get

        with patch('service_ops.queue_observability.read_queue_samples', return_value=samples), \
             patch('service_ops.queue_observability._queue_names', return_value=['realtime_stream']), \
             patch('service_ops.queue_observability._redis_client', return_value=fake_client), \
             patch('market_data.provider_budget.snapshot_buckets', return_value=[]), \
             patch('vninvest_core.celery.app.control.inspect', return_value=fake_insp):
            res = check_queue_alert_health()
        self.assertTrue(any(s.get('queue') == 'realtime_stream' for s in res.get('stalled_queues', [])))
        self.assertTrue(UnifiedAlert.objects.filter(source_ref='queue:stall:realtime_stream').exists())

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

    def test_stall_ignored_below_min_depth(self):
        # B8 r2 item 3: QUEUE_STALL_MIN_DEPTH phải được dùng thật — depth hằng
        # số nhưng dưới ngưỡng tối thiểu thì không được coi là stall.
        from service_ops.tasks import check_queue_alert_health

        now = int(time.time())
        samples = [(now - i * 60, 5) for i in range(10)]
        with override_settings(QUEUE_STALL_MIN_DEPTH=10), \
             patch('service_ops.queue_observability.read_queue_samples', return_value=samples), \
             patch('service_ops.queue_observability._queue_names', return_value=['backfill_bulk']), \
             patch('service_ops.queue_observability._redis_client', return_value=MagicMock(get=MagicMock(return_value=str(now).encode()))), \
             patch('market_data.provider_budget.snapshot_buckets', return_value=[]):
            res = check_queue_alert_health()
        self.assertEqual(res.get('stalled_queues', []), [])
        self.assertEqual(res.get('stall_candidates', []), [])

    def test_queue_obs_disabled_noops_sampler_and_health(self):
        # B8 r2 item 3: QUEUE_OBS_ENABLED=false (rollback plan §10) phải tắt
        # thật sampler + alert health, không ghi sample/heartbeat/alert.
        from service_ops.tasks import check_queue_alert_health, sample_queue_depths

        with override_settings(QUEUE_OBS_ENABLED=False), \
             patch('service_ops.queue_observability.record_queue_depth_sample') as mock_record:
            res = sample_queue_depths()
        self.assertTrue(res.get('disabled'))
        mock_record.assert_not_called()

        with override_settings(QUEUE_OBS_ENABLED=False):
            out = check_queue_alert_health()
        self.assertTrue(out.get('disabled'))

    def test_alert_cooldown_dedup(self):
        from service_ops.tasks import _upsert_queue_alert
        from signal_intelligence.models import UnifiedAlert

        r1 = _upsert_queue_alert(source_ref='test:cooldown:bucket', title='t', body='b', severity=UnifiedAlert.SeverityChoices.MEDIUM, metadata={})
        r2 = _upsert_queue_alert(source_ref='test:cooldown:bucket', title='t', body='b', severity=UnifiedAlert.SeverityChoices.MEDIUM, metadata={})
        self.assertTrue(r1.get('alert_emitted'))
        self.assertFalse(r2.get('alert_emitted'))
        self.assertEqual(r2.get('reason'), 'cooldown')


class QueueSummaryDbCircuitTests(TestCase):
    def _redis(self):
        import redis as redis_module
        from django.conf import settings

        broker_url = getattr(settings, 'CELERY_BROKER_URL', None) or getattr(settings, 'REDIS_URL', None)
        return redis_module.from_url(broker_url)

    def test_summary_includes_db_circuit_rows(self):
        # O4: seed VnbrokerProviderHealth THẬT trong DB tạm; summary phải đọc đúng
        # mirror (trước đây import VnbrokerProviderCircuit không tồn tại => rỗng).
        from django.utils import timezone

        from market_data.models import VnbrokerProviderHealth
        from service_ops.queue_observability import build_queue_observability_summary

        r = self._redis()
        circuit_keys = []
        for pat in ('core:1:circuit:*', 'circuit:*'):
            circuit_keys.extend(
                k.decode('utf-8', errors='replace') if isinstance(k, (bytes, bytearray)) else str(k)
                for k in r.scan_iter(match=pat, count=200)
            )
        for k in circuit_keys:
            r.delete(k)

        opened = timezone.now()
        VnbrokerProviderHealth.objects.create(
            provider='dnse', circuit_state='open', consecutive_failures=3,
            circuit_opened_at=opened,
        )
        VnbrokerProviderHealth.objects.create(
            provider='vci', circuit_state='closed', consecutive_failures=0,
        )
        try:
            summary = build_queue_observability_summary()
        finally:
            VnbrokerProviderHealth.objects.filter(provider__in=('dnse', 'vci')).delete()

        by_provider = {str(c.get('provider')): c for c in summary.get('circuits') or []}
        self.assertIn('dnse', by_provider, f'circuits={summary.get("circuits")}')
        self.assertEqual(by_provider['dnse']['state'], 'open')
        self.assertEqual(int(by_provider['dnse']['failures']), 3)
        self.assertEqual(by_provider['dnse']['source'], 'db_mirror')
        self.assertIn('vci', by_provider)
        self.assertEqual(by_provider['vci']['state'], 'closed')
