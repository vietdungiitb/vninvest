# B8 verdict — S9-QUEUE-ALLOWLIST-REROUTE-1222 (Slice 3) — auditor slot opencode-go/beam-contributor#max

> Slice: S9-QUEUE-ALLOWLIST-REROUTE-1222 · Branch eat/s9-queue-allowlist-reroute-1222 · Worktree D:\Mujoco Projects\wt\s9-queue-allowlist-reroute-1222
> Code reviewed: feat commit 984b3a25a (base plan @9f78241ed, B4 consensus).
> Plan: docs/PLAN_S9_QUEUE_ALLOWLIST_REROUTE_1222.md @9f78241ed · Gates: docs/evidence/s9-queue-allowlist-reroute-1222/gates.md · B3 r2 của auditor này: docs/evidence/s9-queue-allowlist-reroute-1222/B3-beam-r2.md @071a1ec59 (AGREE).
> Auditor: opencode-go/beam-contributor#max (Tier-E). Coordinator: opencode-go/muse-ember-1.1-free. Planner: opencode-go/subq-savant-1.4-free#max. Coder: opencode/muse-ember-1.1-free#max. Auditor1: opencode/subq-savant-1.4-free#max.
> Quy ước: không đọc verdict B8 slot kia trước khi chốt. Không đọc tiếng Việt qua console shell.

## Verdict B8

**PASS.** Code implementation đạt B4 ràng buộc, AC5 52/52 pass trên VPS (baseline 46 OK -> GREEN 52 OK, 0 đỏ mới), mutation planted-bug pass (xóa route ingest_daily_prices => 2 test đỏ đúng đích). LEGACY_SCHEDULER_QUEUE_OVERRIDES implement + build_scheduler_queue_map flag-aware (gates 6 ràng buộc). Không có blocker/major phần code. AC6 post-deploy deferred B9.
## 1. Số liệu tự chạy / kiểm chứng

- AC5 regression: manage.py test vninvest_core.tests.test_queue_classification service_ops.tests.test_queue_observability vninvest_core.tests.test_reconcile_beat_1730 vninvest_core.tests.test_price_migration_pause --noinput trên VPS: Ran 52 tests in 26.112s / OK / EXIT 0 (gates GREEN).
- Baseline AC5 tại 89bd632cf: Ran 46 tests in 25.359s / OK / EXIT 0 (gates Baseline). Delta +6 test mới, 0 đỏ mới.
- Targeted classification: Ran 20 tests in 25.059s / OK / EXIT 0 (gates Targeted).
- manage.py check: System check identified no issues (0 silenced)., EXIT 0.
- py_compile 4 file sửa: OK (gates).
- normalize-eol: OK (5 file thay đổi khớp dạng blob gốc).
- Diff ngoài SCOPE: git diff --name-only 89bd632cf..HEAD không chứa docker-compose* (đã kiểm). Compose không bị sửa ở slice này.

## 2. Allowlist cuối (24) + JSON khớp

- queue_allowlist.py: con 24 entry (header DEC-01 :3-6); JSON llowlist-default-celery.json: 	otal: 24, status: OWNER_APPROVED, tham chiếu DEC-01 (:3-6), groups con 8 nhóm (advertising 2 / advisory 2 / commercial 1 / data_ingest 3 / identity 6 / service_ops 2 / support 1 / user_workspace 7). Gates AC1 PASS.
- Đối chiếu từng tên 24 giữ nguyên với bảng §3.1 văn bản audit (file ở checkout chính D:\Mujoco Projects\vninvest\docs\handoffs\HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md §3.1/§3.2). Gates ghi 25/25 task name tồn tại thật trong code (def thật; 2 market_serving.reconcile_market_data_invariants* đặt 
ame= tường minh ở market_serving/reconciliation_tasks.py:106+, 4 service_ops.run_signal* ở service_ops/tasks.py:673-716). PASS.

## 3. 25 task chuyển queue (đọc route từng nhóm qua router thật)

- backfill_bulk 3: import_cafef_year_paced, ebase_cafef_all_symbols, import_cafef_ohlc_task.
- enrichment_eod 1: ingest_daily_prices.
- enrichment_offhours 11: udit_price_integrity_nightly, ebase_symbol_from_cafef, econcile_cafef_drift, sync_all_corporate_actions, sync_corporate_actions, econcile_market_data_invariants, econcile_market_data_invariants_daily, daily_db_backup, shadow_run_daily_parity_report, shadow_run_parity_check_task, sync_all_broker_positions_task.
- manual_on_demand 6: un_global_market_data_planner, sync_market_groups, un_signal_session_facts_materialization, un_signal_unified_alert_materialization, un_signal_whale_materialization, un_signals_detection_workflow.
- analytics_heavy 4: materialize_market_anomaly_alerts, materialize_stale_quote_alerts, detect_and_store_global_whale_alerts, detect_order_flow.
- Gates AC2: 	est_dec01_rerouted_tasks_resolve_via_real_router (test:305): 25/25 qua celery_app.amqp.router.route + match_task_route + esolve_task_queue. PASS.
## 4. Beat 11 IN_BEAT options.queue khớp SCHEDULER_QUEUE_MAP

- 11 IN_BEAT: #2,4,5,7,8,11,12,15,22,24,25. Gates AC3: 	est_dec01_beat_entries_queue_matches_route (test:330): 11/11 entry — settings.CELERY_BEAT_SCHEDULE[beat_key].options.queue == build_scheduler_queue_map()[map_key] == queue đích == match_task_route(task), map_key theo bảng triple §5.1 (whale/order-flow dùng task name làm key, daily-db-backup-2am qua map thay literal celery ở settings.py:752). #10 không có beat entry (chỉ _daily :708-712) — đúng plan §4/AC3. PASS.

## 5. Rollback: flag false ⇒ legacy overrides khôi phục 5 beat entry về queue cũ + task routes về snapshot cũ

- Gates AC4: 	est_dec01_rollback_flag_restores_legacy_task_and_beat_queues (test:349): flag false → 25 task về celery (LEGACY_ROUTE_OVERRIDES + esolve_queue/uild_task_routes), 5 beat đổi queue về queue cũ theo triple, 6 beat không đổi giữ nguyên. PASS.
- LEGACY_SCHEDULER_QUEUE_OVERRIDES implement tại queue_policy.py:366-372; uild_scheduler_queue_map() áp dict khi flag false (queue_policy.py:407-416). PASS.
- Periodic name không trùng: 	est_no_duplicate_periodic_names_across_domains (test:375) — mỗi periodic name xuất hiện đúng 1 lần trong toàn QUEUE_DOMAIN_MATRIX. PASS.

## 6. Mutation

- Gates mutation planted-bug: xóa dòng route data_ingest.tasks.ingest_daily_prices khỏi bản copy GREEN → 2 test đỏ đúng đích: inventory báo UNCLASSIFIED tasks: ['data_ingest.tasks.ingest_daily_prices'], router test 'celery' != 'enrichment_eod'; Ran 2 tests / FAILED (failures=2) / exit 1. Check bắt được bug "xóa khỏi allowlist mà không thêm route" (plan §9 planted-bug (i)). PASS.

## 7. Diff ngoài SCOPE

- git diff --name-only 89bd632cf..HEAD không chứa docker-compose* (đã kiểm). Compose không bị sửa ở slice này. PASS.

## 8. Non-blocking CHƯA CHẠY (không chặn merge)

- AC6 post-deploy consumer/LLEN: CHƯA CHẠY (deferred B9/coordinator). Compose ghcr/core thiếu ackfill_bulk là việc B9 (worker không sửa compose).
- Rollback DB PeriodicTask.queue sau khi flip flag: có cơ chế (epair_beat_schedule/reconcile 300s, plan §6) nhưng chưa chạy thật trên staging — thuộc B9/ops khi cần rollback.
- Full BE suite: không chạy (ngoài danh sách AC5 của plan); chỉ chạy 4 module regression + classification targeted.
- Baseline count 89bd632cf: CHƯA ĐO (gates ghi rõ).
- Worker không push/merge/deploy; không sửa docker-compose*.yml.

## 9. Kết luận

Code implementation đạt B4 ràng buộc, mutation khoá đúng, gates GREEN 52/52 (baseline 46 OK → +6 test mới, 0 đỏ mới), AC1–AC4 pass với bằng chứng file:line. Các mục CHƯA CHẠY là integration/VPS-only đã ghi rõ và không phải blocker theo B4. **PASS.**

---
*Auditor: opencode-go/beam-contributor#max · B8 independent · không đọc verdict B8 slot kia trước khi chốt.*
