from __future__ import annotations

import ast
import fnmatch
from pathlib import Path

from django.test import SimpleTestCase

from vninvest_core.queue_policy import (
    QUEUE_DOMAIN_MATRIX,
    TASK_ROUTES,
    match_task_route,
    queue_routing_split_enabled,
    resolve_task_queue,
)
from vninvest_core.queue_task_inventory import scan_task_inventory


SRC_ROOT = Path(__file__).resolve().parents[2]  # .../src


def _iter_task_names_from_ast() -> list[str]:
    items = scan_task_inventory([SRC_ROOT])
    return [str(x['task']) for x in items]


class QueueClassificationTests(SimpleTestCase):
    def test_control_case_route_and_unclassified(self):
        # L-V01 control: known routing behavior
        self.assertEqual(match_task_route('data_ingest.tasks.warm_intraday_universe'), 'realtime_catchup')
        self.assertEqual(match_task_route('data_ingest.tasks.backfill_intraday_tick_system'), 'backfill_bulk')
        self.assertIsNone(resolve_task_queue('definitely.not.a.real.task'))

    def test_inventory_has_minimum_tasks_and_no_unclassified(self):
        items = scan_task_inventory([SRC_ROOT])
        self.assertGreaterEqual(len(items), 103, f'expected >=103 tasks, got {len(items)}')
        unclassified = [it['task'] for it in items if resolve_task_queue(it['task']) is None]
        self.assertEqual(unclassified, [], f'UNCLASSIFIED tasks: {unclassified}')

    def test_every_glob_matches_at_least_one_real_task(self):
        task_names = _iter_task_names_from_ast()
        globs = [k for k in TASK_ROUTES.keys() if any(ch in k for ch in '*?[')]
        for pattern in globs:
            matched = [name for name in task_names if fnmatch.fnmatch(name, pattern)]
            self.assertTrue(matched, f'glob route matches no real task: {pattern}')

    def test_no_duplicate_route_classification(self):
        task_names = _iter_task_names_from_ast()
        # no task matched by 2+ route patterns/keys (exact+glob combos)
        for name in task_names:
            matches = [pat for pat in TASK_ROUTES.keys() if fnmatch.fnmatch(name, pat) or name == pat]
            self.assertLessEqual(len(matches), 1, f'task matched multiple routes: {name} -> {matches}')
        # no duplicate keys in TASK_ROUTES dict literal is guaranteed by dict, but guard anyway
        self.assertEqual(len(TASK_ROUTES.keys()), len(set(TASK_ROUTES.keys())))

    def test_deliver_webhook_has_registry_queue(self):
        q = match_task_route('identity_access.tasks.deliver_webhook')
        self.assertEqual(q, 'webhooks_queue')

    def test_run_stream_consumer_batch_not_in_periodic_tasks(self):
        periodic = []
        for domain in QUEUE_DOMAIN_MATRIX.values():
            periodic.extend(list(domain.get('periodic_tasks') or ()))
        self.assertNotIn('run_stream_consumer_batch', periodic)

    def test_advisory_dangling_names_fixed(self):
        # task routes must use real registered names (no .tasks. prefix for these 3)
        self.assertEqual(match_task_route('advisory.probe_deployments_health'), 'celery')
        self.assertEqual(match_task_route('advisory.purge_ai_traces'), 'celery')
        self.assertEqual(match_task_route('advisory.purge_ai_audit_logs'), 'celery')
        self.assertIsNone(match_task_route('advisory.tasks.probe_deployments_health'))
        self.assertIsNone(match_task_route('advisory.tasks.purge_ai_traces'))
        self.assertIsNone(match_task_route('advisory.tasks.purge_ai_audit_logs'))

    def test_beat_entries_reference_registered_tasks_and_have_queue(self):
        # import settings lazily (django test settings configured)
        from django.conf import settings
        from vninvest_core.celery import app as celery_app

        celery_app.loader.import_default_modules()
        schedule = getattr(settings, 'CELERY_BEAT_SCHEDULE', {})
        for name, entry in schedule.items():
            task = str(entry.get('task') or '')
            self.assertTrue(task, f'beat entry missing task: {name}')
            if task not in celery_app.tasks:
                # best-effort: import module to register task
                mod = task.rsplit('.', 1)[0]
                try:
                    __import__(mod)
                except Exception:
                    pass
            self.assertIn(task, celery_app.tasks, f'beat entry references unregistered task: {name} -> {task}')
            options = entry.get('options') or {}
            has_queue = bool(options.get('queue')) or (match_task_route(task) is not None)
            self.assertTrue(has_queue, f'beat entry has no resolvable queue: {name} -> {task}')

    def test_split_routes_when_enabled(self):
        import os
        from unittest.mock import patch

        from vninvest_core.queue_policy import resolve_queue

        with patch.dict(os.environ, {'QUEUE_ROUTING_SPLIT_ENABLED': 'true'}):
            self.assertEqual(resolve_queue('market_data.tasks.dnse_ws_gap_catchup'), 'realtime_catchup')
            self.assertEqual(resolve_queue('data_ingest.tasks.backfill_intraday_tick_system'), 'backfill_bulk')
            self.assertEqual(resolve_queue('data_ingest.tasks.warm_intraday_universe'), 'realtime_catchup')

    def test_no_arg_scan_matches_explicit_src_root(self):
        # O5: default scan (repo + container /app/src) phải cho cùng tập task
        # như truyền SRC_ROOT tường minh; không nhân đôi tên `src.*`.
        import os
        from unittest.mock import patch

        with patch.dict(os.environ, {'QUEUE_ROUTING_SPLIT_ENABLED': 'true'}):
            explicit = scan_task_inventory([SRC_ROOT])
            default = scan_task_inventory()
        self.assertGreaterEqual(len(explicit), 103, f'explicit scan too small: {len(explicit)}')
        self.assertGreaterEqual(len(default), 103, f'default scan too small: {len(default)}')
        self.assertEqual(
            {str(x['task']) for x in default},
            {str(x['task']) for x in explicit},
        )
        self.assertEqual(len(default), len(explicit), 'default scan must not duplicate roots')
        self.assertFalse([x for x in default if str(x['task']).startswith('src.')])

    def test_no_queue_override_contradicts_routes(self):
        # O1: decorator queue= (qua inventory) và dispatch queue= hằng số trong
        # data_ingest/tasks.py không được mâu thuẫn TASK_ROUTES (split enabled);
        # warm continuation không được pin queue= biến số.
        import os
        from unittest.mock import patch

        with patch.dict(os.environ, {'QUEUE_ROUTING_SPLIT_ENABLED': 'true'}):
            contradictions = []
            for item in scan_task_inventory([SRC_ROOT]):
                pin = item.get('queue')
                if not pin:
                    continue
                routed = match_task_route(str(item['task']))
                if routed is not None and str(pin) != routed:
                    contradictions.append(f"{item['task']}: pin={pin} routed={routed} line={item['line']}")
            self.assertEqual(contradictions, [])

            tasks_path = SRC_ROOT / 'data_ingest' / 'tasks.py'
            tree = ast.parse(tasks_path.read_text(encoding='utf-8-sig'))
            func_to_task: dict[str, str] = {}
            for node in ast.walk(tree):
                if not isinstance(node, ast.FunctionDef):
                    continue
                for dec in node.decorator_list:
                    if isinstance(dec, ast.Call):
                        for kw in dec.keywords:
                            if kw.arg == 'name' and isinstance(kw.value, ast.Constant):
                                func_to_task[node.name] = str(kw.value.value)
            offenders = []
            for node in ast.walk(tree):
                if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'apply_async'):
                    continue
                if not isinstance(node.func.value, ast.Name):
                    continue
                task_name = func_to_task.get(node.func.value.id)
                queue_kw = next((kw for kw in node.keywords if kw.arg == 'queue'), None)
                if queue_kw is None or task_name is None:
                    continue
                if node.func.value.id == 'warm_intraday_universe':
                    offenders.append(f'warm_intraday_universe:{node.lineno}:queue override present')
                elif isinstance(queue_kw.value, ast.Constant) and isinstance(queue_kw.value.value, str):
                    routed = match_task_route(task_name)
                    if routed is not None and queue_kw.value.value != routed:
                        offenders.append(f'{task_name}:{node.lineno}: pin={queue_kw.value.value} routed={routed}')
                else:
                    offenders.append(f'{task_name}:{node.lineno}: non-constant queue pin')
            self.assertEqual(offenders, [])

    def test_sampler_and_health_beat_on_realtime_scheduler_with_expiry(self):
        # B8 r2 N1: sampler/health không được rơi queue default `celery`
        # (backlog ~17k, core-worker concurrency 2) — phải ở realtime_scheduler
        # + expire_seconds để task trễ tự hủy thay vì tích backlog.
        # Sampler 60s -> expire 55s (plan §6.3); health 300s -> expire 240s.
        import os
        from unittest.mock import patch

        from django.conf import settings

        schedule = getattr(settings, 'CELERY_BEAT_SCHEDULE', {})
        sampler = schedule['sample-queue-depths-60s']
        health = schedule['check-queue-alert-health-5m']
        self.assertEqual((sampler.get('options') or {}).get('queue'), 'realtime_scheduler')
        self.assertEqual(sampler.get('expire_seconds'), 55)
        self.assertEqual((health.get('options') or {}).get('queue'), 'realtime_scheduler')
        self.assertEqual(health.get('expire_seconds'), 240)
        # TASK_ROUTES phải nhất quán với beat options (không lệch queue_policy)
        with patch.dict(os.environ, {'QUEUE_ROUTING_SPLIT_ENABLED': 'true'}):
            self.assertEqual(match_task_route(sampler['task']), 'realtime_scheduler')
            self.assertEqual(match_task_route(health['task']), 'realtime_scheduler')

    def test_warm_beat_queue_matches_task_route(self):
        # B8 r2 reservation R2: beat warm trước đây map realtime_prefetch trong
        # khi task route realtime_catchup — beat options phải khớp route thật.
        import os
        from unittest.mock import patch

        from django.conf import settings

        entry = getattr(settings, 'CELERY_BEAT_SCHEDULE', {})['warm-intraday-realtime-5m']
        with patch.dict(os.environ, {'QUEUE_ROUTING_SPLIT_ENABLED': 'true'}):
            routed = match_task_route('data_ingest.tasks.warm_intraday_universe')
        self.assertEqual(routed, 'realtime_catchup')
        self.assertEqual((entry.get('options') or {}).get('queue'), routed)

    def test_legacy_routes_when_split_disabled(self):
        import os
        from unittest.mock import patch

        from vninvest_core.queue_policy import resolve_queue

        with patch.dict(os.environ, {'QUEUE_ROUTING_SPLIT_ENABLED': 'false'}):
            self.assertEqual(resolve_queue('market_data.tasks.dnse_ws_gap_catchup'), 'realtime_stream')
            self.assertEqual(resolve_queue('data_ingest.tasks.backfill_intraday_tick_system'), 'manual_on_demand')
            self.assertEqual(resolve_queue('data_ingest.tasks.warm_intraday_universe'), 'realtime_prefetch')
