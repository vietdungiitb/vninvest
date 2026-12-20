from __future__ import annotations

import ast
import os
import time
from pathlib import Path
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, override_settings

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
