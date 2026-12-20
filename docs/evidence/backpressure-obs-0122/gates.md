# BACKPRESSURE-OBS-0122 — Gates (worker iceman, 2026-12-21)

- Worktree: `D:\Mujoco Projects\wt\backpressure-obs-0122`
- Branch: `feat/backpressure-obs-0122`
- Baseline docs HEAD: `a1f12142b`
- Worker commits: `55c05fddd` (partial) + follow-up commit (this turn)
- Worker: `opencode-go/iceman-contributor-free`
- Coordinator: `opencode-go/muse-ember-1.1-free`

## VPS run (thật)

Môi trường: `ssh -o BatchMode=yes -i $HOME/.ssh/id_ed25519 root@14.225.255.47` (kết nối OK).
Image: `vninvest-core-api:cutover` (network `vninvest-staging_vninvest_network`, DB trực tiếp `vninvest-core-db:5432`, Redis test `core-redis:6379/14`).
Cách chạy: copy `/opt/vninvest/packages/core/backend/src` -> `/tmp/s9src/src` trên VPS rồi overlay file từ worktree; chạy `docker run --rm --entrypoint python ... manage.py test ... --keepdb --noinput`.

## RED (baseline code + overlay chỉ 3 file test mới)

Lệnh: docker run (image `:cutover`) mount 3 test files vào `/app/src` (code baseline giữ nguyên).
Kết quả: `Ran 6 tests in 0.038s` / `FAILED (errors=6)` / **EXIT:1**
Lỗi RED đúng kỳ vọng: ImportError/AttributeError vì baseline chưa có module/hàm mới (`match_task_route`, `queue_task_inventory`, `service_ops.queue_observability`, `dnse_ws_gap_catchup`, `resolve_queue`).

## GREEN (full src overlay = code mới)

Lần 1: `Ran 23 tests ... FAILED (failures=3, errors=2)` / **EXIT:1** (phát hiện lỗi test + 1 lỗ hổng allowlist thật)
- path test container sai (`packages/core/backend/src/...`) -> fix test.
- `test_lag_formula_span_15m` kỳ vọng sai (case dựng ra là no_drain) -> fix test.
- AST gate tự-reenqueue quá thô (bắt nhầm `chain(...).apply_async()`) -> fix test chỉ bắt `self.apply_async/self.delay/send_task` cùng task.
- thiếu allowlist cho 2 task mới `service_ops.sample_queue_depths`, `service_ops.check_queue_alert_health` -> fix code (`queue_allowlist.py`).
- beat registered-task test thiếu import module trong context test -> fix test (`__import__(mod)` best-effort).

Lần 2 (sau fix): `Ran 23 tests in 10.969s` / `OK` / **EXIT:0**

Modules: `vninvest_core.tests.test_queue_classification`, `service_ops.tests.test_queue_observability`, `market_data.tests.test_dnse_ws_gap_catchup_s9`.

## AC7 regression (GREEN, code mới mount)

Lệnh plan: `manage.py test service_ops.tests.test_queue_recovery_slice_d service_ops.tests.test_queue_recovery_slice_e service_ops.tests.test_queue_recovery_slice_f service_ops.tests.test_scheduler_catalog vninvest_core.tests.test_reconcile_beat_1730 vninvest_core.tests.test_price_migration_pause market_data.tests.test_rebase_s4 tests.test_commercial_tasks tests.test_scheduler_management_commands tests.test_signal_materializer_schedule tests.test_tenant_lifecycle_schedule vninvest_core.tests.test_queue_classification service_ops.tests.test_queue_observability --keepdb --noinput`
Kết quả: `Found 80 test(s)` / `Ran 80 tests in 84.453s` / `FAILED (errors=1)` / **EXIT:1**
Chi tiết: 79 test chạy + 1 loader import error `ModuleNotFoundError: No module named 'tests'` (bare module discovery khi chạy từ `/app/src`; các module `tests.*` của plan nằm ngoài src mount). Không phải assertion fail của case regression. Baseline count trước sửa: **CHƯA ĐO**.

## manage.py check

`docker run ... --entrypoint python ... manage.py check` (sqlite tạm, REDIS test) => `System check identified no issues (0 silenced).` / **EXIT:0**

## py_compile local

`python -m py_compile ...` (file sửa/tạo) => **EXIT:0**. Đã sửa 1 lỗi syntax thật: duplicate `return 0` sau `return None` trong `_get_redis_queue_depth` (`service_ops/tasks.py`).

## Teardown

- `DROP DATABASE IF EXISTS test_s9_test_20261221 WITH (FORCE);` OK
- `DROP DATABASE IF EXISTS s9_test_20261221 WITH (FORCE);` OK
- Redis `FLUSHDB` db 14: `REDIS_FLUSHED_DB14`
- Xoá `/tmp/s9src /tmp/s9tests /tmp/s9_*`: OK

## AC map (cập nhật)

- **AC1** PASS GREEN: `vninvest_core/tests/test_queue_classification.py` (control case, >=103 inventory, 0 UNCLASSIFIED, glob khớp >=1 task thật, no duplicate route, deliver_webhook route, run_stream_consumer_batch absent, advisory dangling fixed, beat entries registered+queue). Allowlist: `docs/evidence/backpressure-obs-0122/allowlist-default-celery.json` (51 task, 11 nhóm, `OWNER_APPROVAL_PENDING`).
- **AC2 (một phần)** PASS GREEN: `market_data/tests/test_dnse_ws_gap_catchup_s9.py` (route realtime_catchup, single-flight skip khi lock held, single-flight chạy 2 symbol, enqueue dedupe same window). Chưa có `test_warm_intraday_routed_to_catchup_via_router` (router thực), chưa có `test_catchup_not_blocked_by_bulk_depth` end-to-end.
- **AC3 (một phần)** PASS GREEN: `service_ops/tests/test_queue_observability.py` (`test_depth_none_fail_open_with_metric`, `test_no_self_reenqueue_in_bulk_tasks` AST gate self-reenqueue, `test_send_task_uses_resolve_queue_with_flag`). **CHƯA ĐÓNG**: `test_beat_dispatch_skipped_when_depth_over` qua `Scheduler.apply_entry` thật + đo log ERROR beat khi defer; `test_bulk_api_deferred_response`; `test_realtime_never_dropped`; `test_interactive_deferred_response`.
- **AC4 (một phần)** PASS GREEN: lag/status tests (CHUA_DO insufficient, no_drain span 13.5m, positive drain formula, depth zero OK) + budget unit/refill logic tests; có builder `build_queue_observability_summary()` + endpoint `GET /operator/soc/dataops/queue-observability/`. **CHƯA ĐÓNG**: seeded Redis/DB integration (`test_summary_matches_seeded_redis_and_db`, `test_sampler_stale_flag` qua endpoint, budget refill với Redis thật).
- **AC5** code có trong `service_ops/tasks.py` (`check_queue_alert_health`: sampler stale, silent-stall depth không giảm qua window + cross-check active_queues/ping, budget remaining_pct<=threshold) nhưng **CHƯA ĐÓNG** test named plan.
- **AC6** PASS GREEN: `test_split_routes_when_enabled`, `test_legacy_routes_when_split_disabled`.
- **AC7** chạy thật 80 tests / 79 pass / 1 loader import error (`tests` bare module) / EXIT:1; không assertion fail. Baseline CHƯA ĐO.
- **AC8** CHƯA CHẠY (B9 compose).

## 6 ràng buộc B4

1. Inventory + allowlist 51 task default theo nhóm, giữ hành vi default celery; `OWNER_APPROVAL_PENDING`; không tự chuyển queue. ĐÓNG.
2. Signal before_task_publish + Ignore đầu enqueue (`vninvest_core/celery.py`); run-now qua `resolve_queue()` (`service_ops/views/scheduler.py`); không self-reenqueue bulk. **Test Scheduler.apply_entry thật + đo log ERROR beat khi defer: CHƯA CHẠY.**
3. Inventory resolve repo path + `/app/src`; AC1 assert >=103. ĐÓNG (GREEN).
4. Lag span thực, đủ 10 mẫu liên tục <=90s và span >= `QUEUE_LAG_MIN_SPAN_MIN=5`; thiếu => `lag_status=CHUA_DO`. ĐÓNG ở logic/unit test; Redis integration thật chưa chạy.
5. Budget snapshot: `_bucket_config` từ `_load_config`, refill theo elapsed, đọc `:day`, trả remaining_pct. ĐÓNG ở code/unit logic; alert 80% chưa test named.
6. 3 beat dangling advisory.tasks.* -> advisory.* sửa + queue_policy route đúng. ĐÓNG (GREEN).

## CHƯA CHẠY / còn thiếu

- AC2: `test_warm_intraday_routed_to_catchup_via_router` (router thực), `test_catchup_not_blocked_by_bulk_depth` end-to-end.
- AC3: `Scheduler.apply_entry` thật + đo log ERROR beat khi defer; guarded_enqueue interactive defer/realtime never dropped; depth None fail-open metric Redis thật.
- AC4: seeded Redis/DB integration cho summary + sampler_stale.
- AC5: 4 test named plan.
- AC7: loader error module path `tests.*` ngoài src mount; baseline count chưa đo.
- AC8: chờ B9 compose.
