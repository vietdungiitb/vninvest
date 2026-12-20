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
        self.assertEqual(match_task_route('data_ingest.tasks.warm_intraday_universe'), 'realtime_prefetch')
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
            self.assertEqual(resolve_queue('data_ingest.tasks.warm_intraday_universe'), 'realtime_prefetch')

    def test_legacy_routes_when_split_disabled(self):
        import os
        from unittest.mock import patch

        from vninvest_core.queue_policy import resolve_queue

        with patch.dict(os.environ, {'QUEUE_ROUTING_SPLIT_ENABLED': 'false'}):
            self.assertEqual(resolve_queue('market_data.tasks.dnse_ws_gap_catchup'), 'realtime_stream')
            self.assertEqual(resolve_queue('data_ingest.tasks.backfill_intraday_tick_system'), 'manual_on_demand')
            self.assertEqual(resolve_queue('data_ingest.tasks.warm_intraday_universe'), 'realtime_prefetch')
