from __future__ import annotations

# S9 allowlist: tasks intentionally kept on default "celery" queue.
# DEC-01 (audit 2026-12-22 §3, Slice S9-QUEUE-ALLOWLIST-REROUTE-1222): 25 task
# nang/bulk/IO da chuyen sang queue chuyen biet trong queue_policy.py; con dung
# 24 task nhe/transactional o day (OWNER_APPROVED, evidence JSON cung cap).

DEFAULT_QUEUE_ALLOWLIST: dict[str, str] = {
    # advertising (low-frequency / ops)
    'advertising.tasks.aggregate_ad_metrics': 'advertising: aggregate metrics (default celery, low-frequency)',
    'advertising.tasks.rebuild_ads_cache_index': 'advertising: rebuild cache index (default celery, low-frequency)',

    # advisory (default celery, on-demand/admin)
    'advisory.generate_advisory_task': 'advisory: on-demand generation (default celery)',
    'advisory.reset_daily_token_budgets': 'advisory: daily token budget reset (default celery)',

    # commercial ops
    'commercial.tasks.backfill_quota_entitlements': 'commercial: manual/backfill entitlement op (default celery)',

    # data_ingest email flow (default celery; cac task bulk/ingest da chuyen queue theo DEC-01)
    'data_ingest.tasks.send_email_verification_token': 'data_ingest: email notification (default celery)',
    'data_ingest.tasks.send_password_reset_email': 'data_ingest: email notification (default celery)',
    'data_ingest.tasks.trigger_email_verification_flow': 'data_ingest: email flow trigger (default celery)',

    # identity/support notifications & maintenance
    'identity_access.email_tasks.send_invite_email': 'identity: email notification (default celery)',
    'identity_access.email_tasks.send_welcome_email': 'identity: email notification (default celery)',
    'identity_access.tasks.cleanup_old_login_attempts': 'identity: maintenance cleanup (default celery)',
    'identity_access.tasks.deprovision_tenant_async': 'identity: tenant lifecycle op (default celery)',
    'identity_access.tasks.generate_and_deliver_report': 'identity: report delivery (default celery)',
    'identity_access.tasks.process_scheduled_reports': 'identity: scheduled report processing (default celery)',
    'support.tasks.send_ticket_email': 'support: email notification (default celery)',

    # ops/admin (reconcile invariants + daily backup + materialization triggers
    # da chuyen queue theo DEC-01)
    'service_ops.health_check_all_services': 'service_ops: health check (default celery)',
    'service_ops.test_system_broker_connection_task': 'service_ops: manual connection test (default celery)',
    # B8 r2 N1: sample_queue_depths/check_queue_alert_health da co route
    # realtime_scheduler (queue_policy) — khong con thuoc nhom default celery.

    # user workspace / broker sync (default celery; sync_all_broker_positions
    # da chuyen enrichment_offhours theo DEC-01)
    'user_workspace.reconcile_all_dnse_transactions_task': 'user_workspace: broker sync/reconcile (default celery)',
    'user_workspace.reconcile_dnse_transactions_task': 'user_workspace: broker sync/reconcile (default celery)',
    'user_workspace.sync_all_dnse_balances_task': 'user_workspace: broker sync (default celery)',
    'user_workspace.sync_broker_account_task': 'user_workspace: broker sync (default celery)',
    'user_workspace.sync_dnse_accounts_task': 'user_workspace: broker sync (default celery)',
    'user_workspace.sync_dnse_balances_task': 'user_workspace: broker sync (default celery)',
    'user_workspace.test_broker_connection_task': 'user_workspace: manual connection test (default celery)',
}
