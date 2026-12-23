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

# DEC-01 (audit 2026-12-22 §3.2): 25 task chuyen khoi default `celery`.
DEC01_REROUTED_TASKS = {
    'data_ingest.tasks.import_cafef_year_paced': 'backfill_bulk',
    'data_ingest.tasks.rebase_cafef_all_symbols': 'backfill_bulk',
    'service_ops.tasks.import_cafef_ohlc_task': 'backfill_bulk',
    'data_ingest.tasks.ingest_daily_prices': 'enrichment_eod',
    'data_ingest.tasks.audit_price_integrity_nightly': 'enrichment_offhours',
    'data_ingest.tasks.rebase_symbol_from_cafef': 'enrichment_offhours',
    'data_ingest.tasks.reconcile_cafef_drift': 'enrichment_offhours',
    'data_ingest.tasks.sync_all_corporate_actions': 'enrichment_offhours',
    'data_ingest.tasks.sync_corporate_actions': 'enrichment_offhours',
    'market_serving.reconcile_market_data_invariants': 'enrichment_offhours',
    'market_serving.reconcile_market_data_invariants_daily': 'enrichment_offhours',
    'ops_audit.tasks.daily_db_backup': 'enrichment_offhours',
    'signal_intelligence.tasks_parity.shadow_run_daily_parity_report': 'enrichment_offhours',
    'signal_intelligence.tasks_parity.shadow_run_parity_check_task': 'enrichment_offhours',
    'user_workspace.sync_all_broker_positions_task': 'enrichment_offhours',
    'data_ingest.tasks.run_global_market_data_planner': 'manual_on_demand',
    'data_ingest.tasks.sync_market_groups': 'manual_on_demand',
    'service_ops.run_signal_session_facts_materialization': 'manual_on_demand',
    'service_ops.run_signal_unified_alert_materialization': 'manual_on_demand',
    'service_ops.run_signal_whale_materialization': 'manual_on_demand',
    'service_ops.run_signals_detection_workflow': 'manual_on_demand',
    'signal_intelligence.materializers.materialize_market_anomaly_alerts': 'analytics_heavy',
    'signal_intelligence.materializers.materialize_stale_quote_alerts': 'analytics_heavy',
    'signal_intelligence.tasks.detect_and_store_global_whale_alerts': 'analytics_heavy',
    'signal_intelligence.tasks.detect_order_flow': 'analytics_heavy',
}

# DEC-01 §3.1: 24 task APPROVED o lai default `celery`.
DEC01_KEPT_TASKS = {
    'advertising.tasks.aggregate_ad_metrics',
    'advertising.tasks.rebuild_ads_cache_index',
    'advisory.generate_advisory_task',
    'advisory.reset_daily_token_budgets',
    'commercial.tasks.backfill_quota_entitlements',
    'data_ingest.tasks.send_email_verification_token',
    'data_ingest.tasks.send_password_reset_email',
    'data_ingest.tasks.trigger_email_verification_flow',
    'identity_access.email_tasks.send_invite_email',
    'identity_access.email_tasks.send_welcome_email',
    'identity_access.tasks.cleanup_old_login_attempts',
    'identity_access.tasks.deprovision_tenant_async',
    'identity_access.tasks.generate_and_deliver_report',
    'identity_access.tasks.process_scheduled_reports',
    'service_ops.health_check_all_services',
    'service_ops.test_system_broker_connection_task',
    'support.tasks.send_ticket_email',
    'user_workspace.reconcile_all_dnse_transactions_task',
    'user_workspace.reconcile_dnse_transactions_task',
    'user_workspace.sync_all_dnse_balances_task',
    'user_workspace.sync_broker_account_task',
    'user_workspace.sync_dnse_accounts_task',
    'user_workspace.sync_dnse_balances_task',
    'user_workspace.test_broker_connection_task',
}

# 11 beat entry IN_BEAT that (plan §5.1 triple): (beat_key, map_key, task, queue_dich, queue_cu|None neu khong doi)
DEC01_BEAT_ENTRIES = (
    ('rebase-cafef-nightly-1900', 'rebase-cafef-nightly-1900', 'data_ingest.tasks.rebase_cafef_all_symbols', 'backfill_bulk', 'enrichment_offhours'),
    ('ingest-daily-prices-1705', 'ingest-daily-prices-1705', 'data_ingest.tasks.ingest_daily_prices', 'enrichment_eod', 'enrichment_offhours'),
    ('audit-price-integrity-2100', 'audit-price-integrity-2100', 'data_ingest.tasks.audit_price_integrity_nightly', 'enrichment_offhours', None),
    ('reconcile-cafef-drift-2000', 'reconcile-cafef-drift-2000', 'data_ingest.tasks.reconcile_cafef_drift', 'enrichment_offhours', None),
    ('sync-corporate-actions-nightly', 'sync-corporate-actions-nightly', 'data_ingest.tasks.sync_all_corporate_actions', 'enrichment_offhours', None),
    ('reconcile-market-data-invariants-1515', 'reconcile-market-data-invariants-1515', 'market_serving.reconcile_market_data_invariants_daily', 'enrichment_offhours', None),
    ('daily-db-backup-2am', 'daily-db-backup-2am', 'ops_audit.tasks.daily_db_backup', 'enrichment_offhours', 'celery'),
    ('detect-market-anomaly-alerts-5m', 'detect-market-anomaly-alerts-5m', 'signal_intelligence.materializers.materialize_market_anomaly_alerts', 'analytics_heavy', 'manual_on_demand'),
    ('detect-whale-alerts-5m', 'detect_and_store_global_whale_alerts', 'signal_intelligence.tasks.detect_and_store_global_whale_alerts', 'analytics_heavy', None),
    ('detect-order-flow-5m', 'detect_order_flow', 'signal_intelligence.tasks.detect_order_flow', 'analytics_heavy', None),
    ('broker-sync-positions-30m', 'broker-sync-positions-30m', 'user_workspace.sync_all_broker_positions_task', 'enrichment_offhours', 'manual_on_demand'),
)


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

    def test_dec01_allowlist_exactly_24_kept(self):
        from vninvest_core.queue_allowlist import DEFAULT_QUEUE_ALLOWLIST

        self.assertEqual(len(DEC01_REROUTED_TASKS), 25)
        self.assertEqual(len(DEC01_KEPT_TASKS), 24)
        self.assertEqual(len(DEFAULT_QUEUE_ALLOWLIST), 24)
        self.assertEqual(set(DEFAULT_QUEUE_ALLOWLIST.keys()), DEC01_KEPT_TASKS)
        self.assertTrue(set(DEFAULT_QUEUE_ALLOWLIST.keys()).isdisjoint(DEC01_REROUTED_TASKS.keys()))
        for task in DEC01_KEPT_TASKS:
            self.assertEqual(resolve_task_queue(task), 'celery', task)

    def test_dec01_rerouted_tasks_resolve_via_real_router(self):
        import os
        from unittest.mock import patch

        from vninvest_core.celery import app as celery_app

        celery_app.loader.import_default_modules()

        def route_queue(task_name: str):
            routed = celery_app.amqp.router.route({}, task_name) or {}
            q = routed.get('queue')
            return getattr(q, 'name', q) if q is not None else None

        with patch.dict(os.environ, {'QUEUE_ROUTING_SPLIT_ENABLED': 'true'}):
            for task, queue in DEC01_REROUTED_TASKS.items():
                self.assertEqual(route_queue(task), queue, task)
                self.assertEqual(match_task_route(task), queue, task)
                self.assertEqual(resolve_task_queue(task), queue, task)
            # Control case (AC2, do that tren VPS RED): celery router tra Queue
            # task_default_queue='celery' cho task khong route (khong phai None);
            # refusal semantics nam o match/resolve = None + inventory UNCLASSIFIED.
            self.assertEqual(route_queue('x.y.not.a.task'), 'celery')
            self.assertIsNone(match_task_route('x.y.not.a.task'))
            self.assertIsNone(resolve_task_queue('x.y.not.a.task'))

    def test_dec01_beat_entries_queue_matches_route(self):
        import os
        from unittest.mock import patch

        from django.conf import settings

        from vninvest_core.queue_policy import build_scheduler_queue_map

        schedule = getattr(settings, 'CELERY_BEAT_SCHEDULE', {})
        with patch.dict(os.environ, {'QUEUE_ROUTING_SPLIT_ENABLED': 'true'}):
            scheduler_map = build_scheduler_queue_map()
            for beat_key, map_key, task, queue, _legacy in DEC01_BEAT_ENTRIES:
                self.assertIn(beat_key, schedule, beat_key)
                entry = schedule[beat_key]
                self.assertEqual(entry.get('task'), task, beat_key)
                self.assertEqual((entry.get('options') or {}).get('queue'), queue, beat_key)
                self.assertEqual(scheduler_map.get(map_key), queue, f'{beat_key} via map_key={map_key}')
                self.assertEqual(match_task_route(task), queue, task)

    def test_dec01_rollback_flag_restores_legacy_task_and_beat_queues(self):
        import os
        from unittest.mock import patch

        from vninvest_core.queue_policy import (
            LEGACY_ROUTE_OVERRIDES,
            LEGACY_SCHEDULER_QUEUE_OVERRIDES,
            build_scheduler_queue_map,
            build_task_routes,
            resolve_queue,
        )

        changed_beat = {mk: legacy for _bk, mk, _t, _q, legacy in DEC01_BEAT_ENTRIES if legacy is not None}
        self.assertEqual(LEGACY_SCHEDULER_QUEUE_OVERRIDES, changed_beat)
        self.assertEqual(len(changed_beat), 5)
        with patch.dict(os.environ, {'QUEUE_ROUTING_SPLIT_ENABLED': 'false'}):
            routes = build_task_routes()
            for task in DEC01_REROUTED_TASKS:
                self.assertEqual(LEGACY_ROUTE_OVERRIDES.get(task), 'celery', task)
                self.assertEqual(routes[task]['queue'], 'celery', task)
                self.assertEqual(resolve_queue(task), 'celery', task)
            scheduler_map = build_scheduler_queue_map()
            for beat_key, map_key, _task, queue, legacy in DEC01_BEAT_ENTRIES:
                expected = legacy if legacy is not None else queue
                self.assertEqual(scheduler_map.get(map_key), expected, f'rollback {beat_key} via {map_key}')

    def test_no_duplicate_periodic_names_across_domains(self):
        # B4#1/#3: periodic name xuat hien dung 1 domain (ke ca analytics_heavy_lane moi).
        seen: dict[str, str] = {}
        for domain_name, domain in QUEUE_DOMAIN_MATRIX.items():
            for periodic in domain.get('periodic_tasks') or ():
                self.assertNotIn(
                    str(periodic),
                    seen,
                    f'periodic name {periodic} trung giua {seen.get(str(periodic))} va {domain_name}',
                )
                seen[str(periodic)] = domain_name
        self.assertEqual(seen.get('detect_and_store_global_whale_alerts'), 'analytics_heavy_lane')
        self.assertEqual(seen.get('detect_order_flow'), 'analytics_heavy_lane')
        self.assertEqual(seen.get('detect-market-anomaly-alerts-5m'), 'analytics_heavy_lane')

    def test_dec01_analytics_heavy_lane_domain(self):
        lane = QUEUE_DOMAIN_MATRIX['analytics_heavy_lane']
        self.assertEqual(lane['queue'], 'analytics_heavy')
        analytics_tasks = {t for t, q in DEC01_REROUTED_TASKS.items() if q == 'analytics_heavy'}
        self.assertEqual(len(analytics_tasks), 4)
        self.assertTrue(analytics_tasks.issubset(set(lane['task_routes'])))
        serving = QUEUE_DOMAIN_MATRIX['market_serving_analytics']
        self.assertTrue(set(serving.get('periodic_tasks') or ()).isdisjoint(set(lane.get('periodic_tasks') or ())))
