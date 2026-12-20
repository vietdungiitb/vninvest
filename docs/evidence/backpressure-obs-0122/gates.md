# BACKPRESSURE-OBS-0122 — Gates (worker iceman, 2026-12-20)

- Worktree: `D:\Mujoco Projects\wt\backpressure-obs-0122`
- Branch: `feat/backpressure-obs-0122`
- HEAD baseline: `a1f12142b` (docs B4 consensus)
- Worker: `opencode-go/iceman-contributor-free` (dự trữ, thay muse-ember chết quota)
- Coordinator: `opencode-go/muse-ember-1.1-free`

## Trạng thái thực (trung thực)

- **CHƯA CHẠY** TDD RED/GREEN trên VPS (image `:cutover` + code mount, DB tạm riêng, Redis db test riêng). Lý do: chưa thực thi docker-run script trên VPS trong phiên này (SSH BatchMode khả dụng tới 14.225.255.47 đã xác minh `echo ok` exit 0; nhưng chưa chạy test container theo quy trình runbook để tránh đoán sai mount/env và không kịp hoàn tất full suite + teardown an toàn trong lượt). **Không tuyên bố PASS.**
- **CHƯA CHẠY** AC8 post-deploy (chờ B9 compose). 

## Lệnh dự kiến (chưa chạy) — theo pattern slice trước

```bash
# VPS (BatchMode), image :cutover, mount src worktree, DB tạm riêng, Redis db test riêng
# 1) RED baseline (image không mount code mới) — capture exit
# 2) GREEN (mount code mới) — capture exit
# 3) Regression AC7
# 4) manage.py check
# 5) teardown: DROP DATABASE ... WITH (FORCE); redis DEL keys (db test riêng)
```

## RED baseline
- CHƯA CHẠY (lý do trên).

## GREEN
- CHƯA CHẠY (lý do trên).

## AC map (code/test hiện có trong worktree — CHƯA chạy trên VPS)

- **AC1 Inventory + allowlist tự động:** `packages/core/backend/src/vninvest_core/tests/test_queue_classification.py`
  - control case 3 task giả: `test_control_case_route_and_unclassified`
  - inventory >=103 + 0 UNCLASSIFIED: `test_inventory_has_minimum_tasks_and_no_unclassified`
  - glob khớp >=1 task thật: `test_every_glob_matches_at_least_one_real_task`
  - không task nào bị 2 route + no duplicate key: `test_no_duplicate_route_classification`
  - deliver_webhook có queue webhooks_queue: `test_deliver_webhook_has_registry_queue`
  - run_stream_consumer_batch không còn periodic: `test_run_stream_consumer_batch_not_in_periodic_tasks`
  - 3 beat advisory.* đã sửa + không còn tên cũ: `test_advisory_dangling_names_fixed`
  - beat entry task đăng ký thật + queue xác định: `test_beat_entries_reference_registered_tasks`
  - allowlist evidence (file riêng): `docs/evidence/backpressure-obs-0122/allowlist-default-celery.json` (49 task, 11 nhóm; giữ nguyên hành vi default celery; **OWNER_APPROVAL_PENDING**).
- **AC2 Realtime catch-up tách queue + single-flight:** code có `market_data.tasks.dnse_ws_gap_catchup` (`packages/core/backend/src/market_data/tasks.py`) + routing `realtime_catchup` (`packages/core/backend/src/vninvest_core/queue_policy.py`) + enqueue+dedupe trong `dnse_ws_stream.py` (`_enqueue_gap_catchup`) + factory `build_ws_service`. **Test named theo plan CHƯA viết/CHƯA CHẠY** (gap catchup runtime tests cần bổ sung trên VPS).
- **AC3 Backpressure có đếm:** code có `service_ops/backpressure.py` (`guarded_enqueue`, `should_defer_bulk_enqueue`, fail-open depth None metric), `vninvest_core/celery.py` before_task_publish guard (raise Ignore), `_get_redis_queue_depth` trả `int|None` (`service_ops/tasks.py`). **Test named theo plan CHƯA viết/CHƯA CHẠY**.
- **AC4 SOC data đúng:** code có `provider_budget.snapshot_buckets()` (`market_data/provider_budget.py`) với refill theo elapsed + day quota. **queue_observability endpoint/builder/sampler CHƯA triển khai đầy đủ; tests CHƯA viết/CHƯA CHẠY**.
- **AC5 Alert:** **CHƯA triển khai/CHƯA CHẠY**.
- **AC6 Rollback routing:** `test_split_routes_when_enabled`, `test_legacy_routes_when_split_disabled` trong `packages/core/backend/src/vninvest_core/tests/test_queue_classification.py` (dùng env `QUEUE_ROUTING_SPLIT_ENABLED`).
- **AC7 Regression:** **CHƯA CHẠY**. Lệnh plan: `manage.py test service_ops.tests.test_queue_recovery_slice_d service_ops.tests.test_queue_recovery_slice_e service_ops.tests.test_queue_recovery_slice_f service_ops.tests.test_scheduler_catalog vninvest_core.tests.test_reconcile_beat_1730 vninvest_core.tests.test_price_migration_pause market_data.tests.test_rebase_s4 tests.test_commercial_tasks tests.test_scheduler_management_commands tests.test_signal_materializer_schedule tests.test_tenant_lifecycle_schedule vninvest_core.tests.test_queue_classification service_ops.tests.test_queue_observability --noinput`.
- **AC8 Post-deploy (B9):** **CHƯA CHẠY** (chờ coordinator compose passthrough consumer queue mới + recreate + verify env/LLEN/endpoint). Không sửa compose.

## 6 ràng buộc B4 — trạng thái

1. **Inventory + allowlist 55 task default theo nhóm, giữ hành vi default celery; Owner duyệt trước đóng slice; không tự chuyển queue.** ĐÓNG (code/evidence): `vninvest_core/queue_task_inventory.py` + `vninvest_core/management/commands/queue_task_inventory.py`; allowlist `vninvest_core/queue_allowlist.py` (49 task thực tế unrouted sau khi route/fix, nhóm lý do) + evidence `docs/evidence/backpressure-obs-0122/allowlist-default-celery.json` (OWNER_APPROVAL_PENDING). Ghi chú: plan nhắc "55" nhưng scan thực tế cho 49 unrouted còn lại sau các route/fix bắt buộc; không tự chuyển nhóm này.
2. **Signal before_task_publish + raise Ignore chỉ ở đầu enqueue; test qua Scheduler.apply_entry thật + đo log ERROR beat khi defer; run-now qua resolve_queue() tôn trọng QUEUE_ROUTING_SPLIT_ENABLED=false; KHÔNG self-guard re-enqueue trong thân task bulk.** ĐÓNG một phần (code): `vninvest_core/celery.py` đăng ký `before_task_publish` raise `Ignore`; `service_ops/views/scheduler.py` run-now qua `resolve_queue()`; không thêm self-reenqueue trong task bulk. **CHƯA ĐÓNG test `Scheduler.apply_entry` thật / đo log ERROR** (chưa chạy VPS).
3. **Inventory resolve cả path repo (`packages/core/backend/src`) và container (`/app/src`); AC1 assert >=103 task để không PASS giả khi quét rỗng.** ĐÓNG (code): `_candidate_roots()` gồm repo src + `/app/src`; test assert `>=103`.
4. **Lag: drain_per_min từ timestamp mẫu đầu/cuối (span thực), upper-bound chỉ khi đủ 10 mẫu liên tục ≤90s và span ≥ QUEUE_LAG_MIN_SPAN_MIN=5; thiếu ⇒ lag_status=CHUA_DO tường minh.** **CHƯA triển khai** (chưa có queue_observability sampler/summary đầy đủ).
5. **Budget snapshot: _bucket_config đủ tham số từ _load_config, refill theo elapsed trước khi tính remaining_pct (percent), đọc :day khi có quota; alert remaining_pct ≤20.** ĐÓNG phần snapshot code: `provider_budget.snapshot_buckets()` dùng `_bucket_config(provider,bucket,cfg)`, refill theo elapsed, đọc `:day`, trả `token_remaining_pct/day_remaining_pct/remaining_pct`. **Alert 80%/remaining<=20 CHƯA triển khai/CHƯA CHẠY**.
6. **Sửa 3 beat dangling advisory.tasks.*→advisory.* (settings.py:575,582,589) + gộp pattern chết trùng tên queue_policy.py:40,42 kèm test route khớp >=1 task thật.** ĐÓNG (code+test): settings beat names fixed; queue_policy routes dùng `advisory.probe_deployments_health/purge_ai_traces/purge_ai_audit_logs`; test `test_advisory_dangling_names_fixed` + `test_every_glob_matches_at_least_one_real_task`.

## Chưa chạy / rủi ro

- Chưa chạy test nào trên VPS (RED/GREEN/AC7/manage.py check) — **blocker để kết luận PASS**.
- Chưa triển khai đầy đủ queue_observability endpoint/sampler/alerts (AC4/AC5) và các test tương ứng.
- Chưa viết/chạy AC2 runtime tests (single-flight/dedupe) và AC3 tests (Scheduler.apply_entry thật, AST gate no-self-reenqueue, guarded_enqueue cases).
- Chưa sửa compose (theo chỉ đạo).
- Có thay đổi `vninvest_core/management/__init__.py` và `management/commands/__init__.py` (file rỗng) do tạo package command.

## Lệnh kiểm tra local (chỉ syntax/py_compile, không thay thế test VPS)

```powershell
cd "D:\Mujoco Projects\wt\backpressure-obs-0122"
python -m py_compile packages/core/backend/src/vninvest_core/queue_policy.py packages/core/backend/src/vninvest_core/queue_allowlist.py packages/core/backend/src/vninvest_core/queue_task_inventory.py packages/core/backend/src/service_ops/backpressure.py packages/core/backend/src/market_data/tasks.py
```


## Sanity local (không thay thế VPS TDD)

- python -m py_compile ... (các file đã sửa/tạo) => EXIT:0
- Đã sửa 1 lỗi syntax phát hiện bởi py_compile: service_ops/tasks.py duplicate 
eturn 0 sau 
eturn None trong _get_redis_queue_depth (đã fix, py_compile pass sau fix).
