from __future__ import annotations

import os
from fnmatch import fnmatch

from kombu import Exchange, Queue

QUEUE_NAMES = (
    'celery',
    'realtime_prefetch',
    # Slice D (QueueRecovery): scheduler heartbeat 3s ra queue rieng de khong bao gio
    # chan materialize/ingest (77k backlog 2026-09-21). Worker rieng, nho.
    'realtime_scheduler',
    'realtime_stream',
    # S9: catch-up realtime tach khoi bulk/prefetch (co the co consumer rieng).
    'realtime_catchup',
    'enrichment_offhours',
    # Slice E (QueueRecovery, PA1): daily-backfill EOD 17:05 ra worker rieng de marathon
    # cuoi tuan (deep-history 8h / pre5y 12h) khong bao gio chan PENDING.
    'enrichment_eod',
    # S9: bulk backfill tach khoi manual_on_demand.
    'backfill_bulk',
    'analytics_heavy',
    'manual_on_demand',
    # W2: dedicated queue for screener scans — previously shared manual_on_demand
    # where backfill floods (LLEN=7672) starved screener jobs (Entry 81 residual).
    'screener',
    # S9: webhook delivery retry lane (consumer them o B9).
    'webhooks_queue',
)


QUEUE_DOMAIN_MATRIX = {
    'commercial_lifecycle': {
        'queue': 'celery',
        'task_routes': (
            'commercial.tasks.flush_quota_counters',
            'commercial.tasks.generate_monthly_invoices',
            'commercial.tasks.check_overdue_invoices',
            'commercial.tasks.send_quota_warning',
            'commercial.tasks.snapshot_quota_history',
            'commercial.tasks.check_usage_thresholds',
            'commercial.tasks.manage_subscriptions_lifecycle',
            'identity_access.tasks.flush_pat_audit_log',
            'identity_access.tasks.cross_ref_pat_audit_events',
            'identity_access.email_tasks.prune_email_verification_tokens',
            'ops_audit.tasks.aggregate_api_call_rollup',
            # R2.6: probe suc khoe deployment + auto-evict / khoi phuc.
            'advisory.probe_deployments_health',
            # R3.1 AC6: retention AITrace (>90 ngay).
            'advisory.purge_ai_traces',
            # R4.3 AC2: retention AIAuditLog (task rieng).
            'advisory.purge_ai_audit_logs',
        ),
        'periodic_tasks': (
            'flush-quota-counters',
            'generate-monthly-invoices',
            'check-overdue-invoices',
            'snapshot-quota-history',
            'check-usage-thresholds',
            'manage-subscriptions-lifecycle-hourly',
            # R2.6 - 5 phut: du nhanh de phat hien provider chet, du cham de
            # khong probe lang phi (AC2 can 3 lan lien tiep moi tat).
            'probe-ai-deployments-health',
            # R3.1 AC6: 24h — retention 90 ngay khong can chinh xac tung gio.
            'purge-ai-traces',
            'prune-email-verification-tokens-hourly',
            'flush-pat-audit-log',
            'cross-ref-pat-audit-events',
            'aggregate-api-call-rollup',
        ),
    },
    'tenant_lifecycle': {
        'queue': 'celery',
        'task_routes': (
            'tenant_lifecycle.tasks.auto_expire_trials',
            'tenant_lifecycle.tasks.auto_suspend_quota_overflow',
            'tenant_lifecycle.tasks.send_trial_expiry_warning',
            'tenant_lifecycle.tasks.auto_deprovision_stale',
            'tenant_lifecycle.tasks.send_trial_expiry_warning_email',
            'data_ingest.tasks.process_outbox_events',
        ),
        'periodic_tasks': (
            'auto-expire-trials',
            'auto-suspend-quota-overflow',
            'send-trial-expiry-warning',
            'auto-deprovision-stale',
            'process-outbox-events-30s',
        ),
    },
    # Slice D (QueueRecovery): tach heartbeat scheduler khoi materialize/ingest.
    'market_serving_scheduler': {
        'queue': 'realtime_scheduler',
        'task_routes': (
            'market_serving.realtime_prefetch.schedule_realtime_prefetch_shards',
        ),
        'periodic_tasks': (
            'schedule-realtime-prefetch-shards',
        ),
    },
    # B8 r2 N1: queue observability (sampler 60s + alert health 5m) o lane
    # realtime_scheduler nhe/rieng — khong roi queue default `celery`
    # (backlog lon, concurrency 2); beat kem expire_seconds tu huy khi tre.
    'queue_observability_scheduler': {
        'queue': 'realtime_scheduler',
        'task_routes': (
            'service_ops.sample_queue_depths',
            'service_ops.check_queue_alert_health',
        ),
        'periodic_tasks': (
            'sample-queue-depths-60s',
            'check-queue-alert-health-5m',
        ),
    },
    # Corrective live-measured v4: price-board + snapshot la batch PROVIDER-BOUND cham
    # (do live 150-340s/run) — de tren realtime_prefetch chung chiem slot cua shard nhanh
    # (8-17s). Chuyen sang manual_on_demand (worker ranh, LLEN=0 thuong truc).
    # Session-facts (vai giay) + warm chunk (bounded) + shard o lai fast lane.
    'market_serving_realtime': {
        'queue': 'realtime_prefetch',
        'task_routes': (
            'market_serving.materializers.materialize_session_facts',
            # S3 DNSE WS: bridge stream->DB (queue realtime_prefetch)
            'market_data.tasks.bridge_dnse_ws_ticks',
            # Realtime shard prefetch (had explicit queue= decorator before S9)
            'market_serving.realtime_prefetch.prefetch_realtime_ticker_shard',
        ),
        'periodic_tasks': (
            'materialize-session-facts-5m',
            'materialize-symbol-snapshot-30s',
            'materialize-bucket-facts-5m',
            'bridge-dnse-ws-ticks-5s',
        ),
    },
    # S9: catch-up realtime tach rieng (gap WS / recovery nhe), khong chia voi bulk.
    'realtime_catchup_lane': {
        'queue': 'realtime_catchup',
        'task_routes': (
            'market_data.tasks.dnse_ws_gap_catchup',
            # C2: native intraday tick hydration — S9: catch-up lane, không chia bulk/prefetch
            'data_ingest.tasks.warm_intraday_universe',
        ),
        # B8 r2 R2: periodic warm phai khop route that cua task (realtime_catchup),
        # truoc day o market_serving_realtime -> SCHEDULER_QUEUE_MAP realtime_prefetch.
        'periodic_tasks': (
            'warm-intraday-realtime-5m',
        ),
    },
    'market_serving_analytics': {
        'queue': 'analytics_heavy',
        'task_routes': (
            'market_serving.materializers.materialize_unified_alerts',
            'signal_intelligence.materializers.materialize_unified_alerts',
            'signal_intelligence.materializers.materialize_whale_feed_aggregate',
            'signal_intelligence.materializers.materialize_ai_signal_alerts',
        ),
        'periodic_tasks': (
            'materialize-unified-alerts-signal-2m',
            'detect_and_store_global_whale_alerts',
            'detect_order_flow',
            'materialize-ai-signal-alerts-5m',
        ),
    },
    'realtime_stream_ingest': {
        'queue': 'realtime_stream',
        'task_routes': (
            'market_data.tasks.run_dnse_ws_stream_task',
        ),
        'periodic_tasks': (
            # run_stream_consumer_batch: dangling (no task) — removed S9
            'ensure-dnse-ws-stream-60s',
        ),
    },
    # Slice E (QueueRecovery, PA1): daily-backfill EOD tach khoi marathon cuoi tuan.
    # Meta-audit fix (Entry 141B): worker nay RANH ~23h/ngay nen kiem slow-batch lane —
    # price-board + snapshot la batch provider-bound cham (do live 150-340s/run); de tren
    # manual_on_demand chung day depth > 20 -> backpressure guard skip tier recovery_backlog
    # vinh vien (test_soc_tasks 1 fail live). enrichment_eod khong tier nao map lam skip-guard.
    'offhours_eod': {
        'queue': 'enrichment_eod',
        'task_routes': (
            # Daily OHLCV backfill after market close — worker rieng, khong chia slot marathon
            'data_ingest.tasks.backfill_daily_prices',
            # Slow-batch lane: provider-bound cham, cach ly khoi fast lane len manual lane.
            'market_serving.materializers.materialize_symbol_snapshot',
            'data_ingest.tasks.fetch_and_upsert_price_board',
        ),
        'periodic_tasks': (
            'daily-backfill-prices-1700',
            'materialize-symbol-snapshot-60s',
            'ingest-price-board-60s',
        ),
    },
    'offhours_enrichment': {
        'queue': 'enrichment_offhours',
        'task_routes': (
            # S9: explicit (dead glob enrich_* removed)
            'market_serving.materializers.materialize_pre_open_snapshots',
            # Pre-5-year historical OHLCV backfill to market inception
            'data_ingest.tasks.backfill_pre5y_to_market_inception',
            # Offhours DNSE quarterly reconcile (explicit queue decorator kept historically)
            'data_ingest.tasks.enqueue_dnse_quarterly_backfill',
            'data_ingest.tasks.reconcile_eod_full_tape_daily',
        ),
        'periodic_tasks': (
            'materialize-pre-open-snapshots-20m',
            # Slice E: daily-backfill-prices-1700 da chuyen sang domain offhours_eod (tren) —
            # cam de lai o day (build_scheduler_queue_map: domain sau ghi de domain truoc).
            # Deep history bootstrap: Sun 03:00 ICT (5 years) — gap-fill for all active symbols
            'deep-history-bootstrap-weekly',
            # Pre-5-year historical backfill — complements deep-history 5-year job
            'pre5y-history-backfill-weekly',
            # DNSE intraday tape 90-ngay — Sun 01:00 ICT orchestrator
            'dnse-quarterly-backfill-intraday',
            # BE-02: EOD full-tape reconcile at 15:20 ICT weekdays
            'reconcile-eod-full-tape-1520',
        ),
    },
    # S9: backfill bulk lane (B9 them consumer; truoc B9 task nam cho, khong mat).
    'backfill_bulk_lane': {
        'queue': 'backfill_bulk',
        'task_routes': (
            'data_ingest.tasks.backfill_intraday_tick_system',
            'data_ingest.tasks.backfill_intraday_tick_user',
        ),
        'periodic_tasks': (),
    },
    # Webhook delivery lane (S9) — consumer them o B9.
    'webhooks': {
        'queue': 'webhooks_queue',
        'task_routes': (
            'identity_access.tasks.deliver_webhook',
            'identity_access.tasks.retry_failed_webhooks',
            'identity_access.tasks.cleanup_webhook_deliveries',
        ),
        'periodic_tasks': (),
    },
    'manual_operations': {
        'queue': 'manual_on_demand',
        'task_routes': (
            # S9: explicit (dead glob manual_* removed)
            'signal_intelligence.tasks.run_signal_detection_job',
            'service_ops.run_scrape_cycle',
            'service_ops.scrape_cell_task',
            'service_ops.run_market_data_queue_tier_scheduler',
            'service_ops.cleanup_market_data_parity_snapshots',
            'service_ops.monitor_market_data_parity_retention_health',
            'service_ops.reconcile_stale_running_service_run_logs',
            'service_ops.reconcile_beat_schedule_ssot',
            'data_ingest.tasks.run_vnbroker_price_board_benchmark',
            'data_ingest.tasks.synthesize_intraday_bars_from_ticks',
            # Meta-audit fix: batch cham da chuyen sang offhours_eod — cam de lai o day
            # (manual depth > 20 kich backpressure guard, skip tier recovery_backlog vinh vien).
        ),
        'periodic_tasks': (
            'manual_refresh_task',
            'market-data-queue-tier-scheduler-30s',
            'market-data-parity-snapshot-retention-cleanup-hourly',
            'market-data-parity-retention-health-monitor-2h',
            'reconcile-stale-running-service-run-logs-5m',
        ),
    },
    # W2: screener scans on their own queue (P3, allowed post-P2).
    # Beat 'screener-scheduled-run-5m' resolves via SCHEDULER_QUEUE_MAP -> 'screener'.
    'screener_scans': {
        'queue': 'screener',
        'task_routes': (
            'user_workspace.screener_tasks.run_screener_scan_task',
            'user_workspace.screener_tasks.screener_scheduled_run',
        ),
        'periodic_tasks': (
            'screener-scheduled-run-5m',
        ),
    },
}


# S9 rollback: when disabled, keep legacy queue placement for split-sensitive tasks.
LEGACY_ROUTE_OVERRIDES: dict[str, str] = {
    'data_ingest.tasks.warm_intraday_universe': 'realtime_prefetch',
    'market_data.tasks.dnse_ws_gap_catchup': 'realtime_stream',
    'data_ingest.tasks.backfill_intraday_tick_system': 'manual_on_demand',
    'data_ingest.tasks.backfill_intraday_tick_user': 'manual_on_demand',
}


def queue_routing_split_enabled() -> bool:
    val = os.environ.get('QUEUE_ROUTING_SPLIT_ENABLED')
    if val is None:
        # fallback to Django settings if available
        try:
            from django.conf import settings as _settings

            return bool(getattr(_settings, 'QUEUE_ROUTING_SPLIT_ENABLED', True))
        except Exception:
            return True
    return str(val).strip().lower() in {'1', 'true', 'yes', 'on'}


def build_celery_task_queues() -> tuple[Queue, ...]:
    return tuple(
        Queue(queue_name, Exchange(queue_name), routing_key=queue_name)
        for queue_name in QUEUE_NAMES
    )


def build_task_routes() -> dict[str, dict[str, str]]:
    task_routes: dict[str, dict[str, str]] = {}
    for domain in QUEUE_DOMAIN_MATRIX.values():
        queue_name = str(domain['queue'])
        for route_key in domain['task_routes']:
            task_routes[str(route_key)] = {'queue': queue_name}
    if not queue_routing_split_enabled():
        for task_name, queue_name in LEGACY_ROUTE_OVERRIDES.items():
            task_routes[str(task_name)] = {'queue': queue_name}
    return task_routes


def build_scheduler_queue_map() -> dict[str, str]:
    scheduler_queue_map: dict[str, str] = {}
    for domain in QUEUE_DOMAIN_MATRIX.values():
        queue_name = str(domain['queue'])
        for periodic_task_name in domain['periodic_tasks']:
            scheduler_queue_map[str(periodic_task_name)] = queue_name
    return scheduler_queue_map


def match_task_route(task_name: str) -> str | None:
    """Return routed queue for task_name (exact or glob) or None."""
    name = str(task_name or '')
    routes = build_task_routes()
    if name in routes:
        return str(routes[name]['queue'])
    for pattern, value in routes.items():
        if fnmatch(name, str(pattern)):
            return str(value['queue'])
    return None


def resolve_queue(task_name: str, default: str | None = None) -> str:
    """Resolve effective queue honoring split flag and legacy overrides.

    Used by dispatch sites that pass queue= explicitly (must not bypass rollback).
    """
    name = str(task_name or '')
    if not queue_routing_split_enabled():
        legacy = LEGACY_ROUTE_OVERRIDES.get(name)
        if legacy:
            return legacy
    routed = match_task_route(name)
    if routed:
        return routed
    if default:
        return str(default)
    return 'celery'


def resolve_task_queue(task_name: str) -> str | None:
    """Classify task queue for inventory/AC1.

    TASK_ROUTES (exact/glob, split-aware) -> allowlist -> None.
    """
    routed = match_task_route(task_name)
    if routed:
        return routed
    try:
        from vninvest_core.queue_allowlist import DEFAULT_QUEUE_ALLOWLIST
    except Exception:
        DEFAULT_QUEUE_ALLOWLIST = {}
    if str(task_name or '') in DEFAULT_QUEUE_ALLOWLIST:
        return 'celery'
    return None


CELERY_TASK_QUEUES = build_celery_task_queues()
TASK_ROUTES = build_task_routes()
SCHEDULER_QUEUE_MAP = build_scheduler_queue_map()
