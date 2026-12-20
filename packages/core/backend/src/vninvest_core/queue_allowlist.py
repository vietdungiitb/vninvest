from __future__ import annotations

# S9 allowlist: tasks intentionally kept on default "celery" queue (no behavior change).
# Generated from queue_task_inventory scan (see docs/evidence/backpressure-obs-0122/allowlist-default-celery.json).
# Owner review required before closing slice; do NOT move these to other queues in this slice.

DEFAULT_QUEUE_ALLOWLIST: dict[str, str] = {
    # advertising (low-frequency / ops)
    'advertising.tasks.aggregate_ad_metrics': 'advertising: aggregate metrics (default celery, low-frequency)',
    'advertising.tasks.rebuild_ads_cache_index': 'advertising: rebuild cache index (default celery, low-frequency)',

    # advisory (default celery, on-demand/admin)
    'advisory.generate_advisory_task': 'advisory: on-demand generation (default celery)',
    'advisory.reset_daily_token_budgets': 'advisory: daily token budget reset (default celery)',

    # commercial ops
    'commercial.tasks.backfill_quota_entitlements': 'commercial: manual/backfill entitlement op (default celery)',

    # data_ingest manual/ops (default celery; no routing change in S9)
    'data_ingest.tasks.audit_price_integrity_nightly': 'data_ingest: nightly integrity audit (default celery)',
    'data_ingest.tasks.import_cafef_year_paced': 'data_ingest: manual cafef import (default celery)',
    'data_ingest.tasks.ingest_daily_prices': 'data_ingest: manual/ops ingest (default celery)',
    'data_ingest.tasks.rebase_cafef_all_symbols': 'data_ingest: manual cafef rebase (default celery)',
    'data_ingest.tasks.rebase_symbol_from_cafef': 'data_ingest: manual cafef rebase (default celery)',
    'data_ingest.tasks.reconcile_cafef_drift': 'data_ingest: manual reconcile (default celery)',
    'data_ingest.tasks.run_global_market_data_planner': 'data_ingest: planner op (default celery)',
    'data_ingest.tasks.send_email_verification_token': 'data_ingest: email notification (default celery)',
    'data_ingest.tasks.send_password_reset_email': 'data_ingest: email notification (default celery)',
    'data_ingest.tasks.sync_all_corporate_actions': 'data_ingest: manual sync (default celery)',
    'data_ingest.tasks.sync_corporate_actions': 'data_ingest: manual sync (default celery)',
    'data_ingest.tasks.sync_market_groups': 'data_ingest: manual sync (default celery)',
    'data_ingest.tasks.trigger_email_verification_flow': 'data_ingest: email flow trigger (default celery)',

    # identity/support notifications & maintenance
    'identity_access.email_tasks.send_invite_email': 'identity: email notification (default celery)',
    'identity_access.email_tasks.send_welcome_email': 'identity: email notification (default celery)',
    'identity_access.tasks.cleanup_old_login_attempts': 'identity: maintenance cleanup (default celery)',
    'identity_access.tasks.deprovision_tenant_async': 'identity: tenant lifecycle op (default celery)',
    'identity_access.tasks.generate_and_deliver_report': 'identity: report delivery (default celery)',
    'identity_access.tasks.process_scheduled_reports': 'identity: scheduled report processing (default celery)',
    'support.tasks.send_ticket_email': 'support: email notification (default celery)',

    # market_serving reconcile / ops
    'market_serving.reconcile_market_data_invariants': 'market_serving: reconcile op (default celery)',
    'market_serving.reconcile_market_data_invariants_daily': 'market_serving: daily reconcile op (default celery)',

    # ops/admin
    'ops_audit.tasks.daily_db_backup': 'ops: daily db backup (default celery)',
    'service_ops.health_check_all_services': 'service_ops: health check (default celery)',
    'service_ops.run_signal_session_facts_materialization': 'service_ops: manual/materialization trigger (default celery)',
    'service_ops.run_signal_unified_alert_materialization': 'service_ops: manual/materialization trigger (default celery)',
    'service_ops.run_signal_whale_materialization': 'service_ops: manual/materialization trigger (default celery)',
    'service_ops.run_signals_detection_workflow': 'service_ops: manual detection workflow (default celery)',
    'service_ops.tasks.import_cafef_ohlc_task': 'service_ops: manual import (default celery)',
    'service_ops.test_system_broker_connection_task': 'service_ops: manual connection test (default celery)',
    'service_ops.sample_queue_depths': 'service_ops: S9 queue depth sampler (default celery)',
    'service_ops.check_queue_alert_health': 'service_ops: S9 queue alert health (default celery)',

    # signal intelligence (default celery, keep current behavior)
    'signal_intelligence.materializers.materialize_market_anomaly_alerts': 'signal: materializer (default celery)',
    'signal_intelligence.materializers.materialize_stale_quote_alerts': 'signal: materializer (default celery)',
    'signal_intelligence.tasks.detect_and_store_global_whale_alerts': 'signal: detection task (default celery)',
    'signal_intelligence.tasks.detect_order_flow': 'signal: detection task (default celery)',
    'signal_intelligence.tasks_parity.shadow_run_daily_parity_report': 'signal: parity shadow (default celery)',
    'signal_intelligence.tasks_parity.shadow_run_parity_check_task': 'signal: parity shadow (default celery)',

    # user workspace / broker sync (default celery)
    'user_workspace.reconcile_all_dnse_transactions_task': 'user_workspace: broker sync/reconcile (default celery)',
    'user_workspace.reconcile_dnse_transactions_task': 'user_workspace: broker sync/reconcile (default celery)',
    'user_workspace.sync_all_broker_positions_task': 'user_workspace: broker sync (default celery)',
    'user_workspace.sync_all_dnse_balances_task': 'user_workspace: broker sync (default celery)',
    'user_workspace.sync_broker_account_task': 'user_workspace: broker sync (default celery)',
    'user_workspace.sync_dnse_accounts_task': 'user_workspace: broker sync (default celery)',
    'user_workspace.sync_dnse_balances_task': 'user_workspace: broker sync (default celery)',
    'user_workspace.test_broker_connection_task': 'user_workspace: manual connection test (default celery)',
}
