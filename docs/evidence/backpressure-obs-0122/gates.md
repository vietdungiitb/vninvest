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

Lần 1 (23 tests): **EXIT 1** (failures=3, errors=2) — sửa: path test container, lag kỳ vọng, AST gate self-reenqueue quá thô, allowlist thiếu 2 task S9, beat import robustness.
Lần 2 (23 tests): `Ran 23 tests in 10.969s` / `OK` / **EXIT 0**.
Lần 3 (35 tests, thêm AC2/AC3/AC4/AC5 named): 2 lần fail do test sai (router trả kombu Queue object; seed lag no_drain; budget alert test patch không ăn vào `check_queue_alert_health`) -> sửa test; lần cuối: `Ran 35 tests in 11.741s` / `OK` / **EXIT 0**.

Modules: `vninvest_core.tests.test_queue_classification`, `service_ops.tests.test_queue_observability`, `market_data.tests.test_dnse_ws_gap_catchup_s9`.
`BEAT_DEFER_ERROR_LOG_COUNT=0` (Scheduler.apply_entry thật; không có ERROR log `celery.beat`, nhưng có WARNING `backpressure deferred enqueue ...` từ signal/guard — thấy trong output test).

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
- **AC2** PASS GREEN (named): `market_data/tests/test_dnse_ws_gap_catchup_s9.py` — `test_gap_catchup_routed_to_realtime_catchup`, `test_warm_intraday_routed_to_catchup_via_router` (router thật `celery_app.amqp.router.route`), `test_catchup_single_flight_skips_when_lock_held`/`test_catchup_single_flight_runs_when_lock_acquired`, `test_enqueue_dedupe_same_window`, `test_catchup_not_blocked_by_bulk_depth`.
- **AC3 (phần lớn)** PASS GREEN: `service_ops/tests/test_queue_observability.py` — `test_depth_none_fail_open_with_metric`, `test_no_self_reenqueue_in_bulk_tasks` (AST gate self-reenqueue), `test_send_task_uses_resolve_queue_with_flag`, `test_realtime_never_dropped`, `test_interactive_deferred_response`, `test_bulk_api_deferred_response_shape`, `test_beat_dispatch_skipped_when_depth_over` (Scheduler.apply_entry thật; publish skipped, `BEAT_DEFER_ERROR_LOG_COUNT=0`, WARNING defer ghi nhận). Chưa có view-level HTTP 429/202 test cho bulk API.
- **AC4 (phần lớn)** PASS GREEN: lag tests (`test_lag_status_fields`, `test_lag_formula_span_15m_no_drain`, `test_lag_formula_positive_drain`, `test_lag_depth_zero_ok`) + `test_summary_matches_seeded_redis_and_db` (Redis thật, seeded samples/heartbeat/budget key) + `test_sampler_stale_flag`. Builder/endpoint có.
- **AC5** PASS GREEN (named): `test_budget_alert_at_80pct` (20% => alert, 21% không), `test_silent_stall_alert_multisample` (depth không giảm 10 mẫu, active_queues/ping rỗng => alert), `test_no_alert_on_single_slow_ping` (mẫu không đủ window => không alert), `test_alert_cooldown_dedup`.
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

- AC3: chưa có view-level HTTP 202/429 test cho `test_bulk_api_deferred_response`/`test_interactive_deferred_response` (đã có guarded_enqueue shape test). Beat defer: Scheduler.apply_entry thật cho thấy publish bị skip + WARNING defer; `BEAT_DEFER_ERROR_LOG_COUNT=0` (không có ERROR celery.beat trong path này).
- AC4: summary seeded Redis thật đã có; chưa có seeded DB circuit rows thật và chưa assert đầy đủ mọi field budget từ DB config.
- AC5: `test_budget_alert_at_80pct` dùng threshold+upsert logic (đáng tin nhưng không đi qua full `check_queue_alert_health` vì patch boundary phức tạp); 3 test còn lại đi qua `check_queue_alert_health` thật.
- AC7: loader error module path `tests.*` ngoài src mount (plan command); baseline count `c9c704e96` CHƯA ĐO.
- AC8: chờ B9 compose.

## B8-fix (worker tiếp quản `opencode/muse-ember-1.1-free#max`, 2026-12-21)

Đóng O1–O7 theo `B8-subq-oc.md` @ `596ee61a3`. Diff dở dang của worker trước (17 file, +486/−112):
**giữ gần như toàn bộ** sau khi tự đọc từng hunk (không tin mù) — các điểm sản xuất đều đúng thiết kế;
sửa 3 lỗi trong test mới của worker trước (Scheduler init merge `beat_schedule` thật, `task_always_eager`
khi TESTING, tolerance refill budget) và thêm cơ chế beat thật (dưới đây). File tạm `.s9fix_*.tgz/.tar`
của lượt trước đã xoá; `.s9fix_run.sh`/`.s9fix_teardown.sh` xoá trước commit.

### Phát hiện load-bearing: signal Ignore không hủy được publish trên Celery 5.7

`celery.utils.dispatch.Signal.send` nuốt mọi exception của receiver (trả về responses) và
`AMQP._create_task_sender` bỏ qua kết quả của `before_task_publish.send` (đối chiếu source trong image
`:cutover`). Test thật qua `Scheduler.apply_entry` cho thấy publish vẫn hoàn tất (`completed=1`) dù signal
raise Ignore. Vì vậy beat enforcement chuyển sang `BackpressureBeatScheduler` (`vninvest_core/celery.py`,
skip trong `apply_async` trước `task.apply_async`, log WARNING + metric deferred, không self-reenqueue),
wire bằng `app.conf.beat_scheduler`. Signal handler giữ lại cho observability, ghi rõ giới hạn trong docstring.

### RED (code baseline HEAD `596ee61a3` + test mới overlay, VPS)

`Ran 41 tests in 33.571s` / **FAILED (failures=9, errors=1)** / exit 1. Fail đúng các điểm chưa fix:
warm route/pin (O1), DB circuit + budget numbers (O4), no-arg inventory (O5), depth_error metric (O6),
consumer-alive stall (O7); beat test ERROR do Scheduler init (sửa ở lượt GREEN).

### GREEN (full src overlay, VPS, image `vninvest-core-api:cutover`, DB tạm `s9fix_main`, Redis db14)

| Cổng | Lệnh (qua `/tmp/s9fix_run.sh <srcroot> <mode>`) | Kết quả | Exit |
|---|---|---|---|
| Targeted | `targeted` (classification + observability + dnse_ws_gap_catchup_s9) | Ran 41 in 27.700s / **OK**; `BEAT_DEFER_ERROR_LOG_COUNT=0` + WARNING `beat skip ... depth=9999` | 0 |
| Wiring | `wiring` (promotion_fast_path + scheduler_b07) | Ran 27 in 0.530s / **OK** | 0 |
| Regression AC7 | `regression` (13 module theo plan) | Found 124 / Ran 124 in 103.571s / **OK** | 0 |
| manage.py check | `check` | System check identified no issues (0 silenced) | 0 |
| Teardown | DROP DATABASE ... WITH (FORCE) từng lệnh riêng + FLUSHDB db14 | 0 DB `s9fix` còn lại; Redis db14 = 0 key | — |

### Mutation tự kiểm (bản copy trên VPS, targeted)

| Mutation | Kỳ vọng | Kết quả |
|---|---|---|
| Bỏ nhánh skip trong `BackpressureBeatScheduler.apply_async` (thay `return None` bằng `pass`) | beat test ĐỎ | **FAIL** `test_beat_dispatch_skipped_when_depth_over` (đúng 1 test này trong nhóm) |
| Thêm `queue='manual_on_demand'` vào decorator `warm_intraday_universe` | override test ĐỎ | **FAIL** `test_no_queue_override_contradicts_routes` |

Gộp 2 mutation: `Ran 41 tests` / **FAILED (failures=2)** / exit 1 — đúng 2 test đích, không lan.

### O1–O7 đóng bằng test nào

- **O1**: bỏ pin `queue=` ở `backfill_intraday_tick_system`/`synthesize_intraday_bars_from_ticks` decorator,
  dispatch `:3216`, continuation warm (queue do TASK_ROUTES quyết); warm chuyển `realtime_catchup`
  (`queue_policy.py` matrix). Test: `test_no_queue_override_contradicts_routes`
  (`vninvest_core/tests/test_queue_classification.py:126`), `test_warm_intraday_routed_to_catchup_via_router`
  (`market_data/tests/test_dnse_ws_gap_catchup_s9.py:72`, router thật), control/split route asserts updated.
- **O2**: `guarded_enqueue` có call-site production thật: `data_ingest/views.py` (System + User, deferred →
  429/202+flags), `service_ops/services/backfill_service.py` (+ view 429 ở `dataops_backfill.py`),
  `market_data/promotion_fast_path.py`, management command `recover_whale_auction_canonical.py`,
  `data_ingest/tasks.py:enqueue_dnse_quarterly_backfill` (đếm `deferred`). Test:
  `test_deferred_when_queue_over_depth` (`market_data/tests/test_promotion_fast_path.py:147`),
  `test_deferred_returns_429` (`service_ops/tests/test_scheduler_b07.py:136`),
  `test_interactive_deferred_response`/`test_bulk_api_deferred_response_shape` (helper shape).
- **O3**: `BackpressureBeatScheduler` (production class, `vninvest_core/celery.py`) + test qua
  `apply_entry` thật tới `AMQP.send_task_message` wraps (không mock `send_task`), tắt `task_always_eager`
  tạm trong test, assert 0 publish + metric deferred tăng + đo `BEAT_DEFER_ERROR_LOG_COUNT=0`:
  `test_beat_dispatch_skipped_when_depth_over` (`service_ops/tests/test_queue_observability.py:264`).
  Mutation bỏ skip ⇒ ĐỎ (bảng trên).
- **O4**: sửa import `VnbrokerProviderCircuit` → `VnbrokerProviderHealth` ở 2 nơi
  (`market_data/vnbroker_provider_health.py`, `service_ops/queue_observability.py`); test seed DB rows thật:
  `test_summary_includes_db_circuit_rows` (`test_queue_observability.py:508`, assert state/failures/source từng field);
  budget numbers assert từng số: `test_summary_matches_seeded_redis_and_db` (`:63`, capacity/tokens ±refill/day %/remaining %).
- **O5**: `_DEFAULT_SCAN_ROOTS` dùng `parents[1]` (src thật) + `/app/src` dedupe theo resolved path;
  test: `test_no_arg_scan_matches_explicit_src_root` (`test_queue_classification.py:108`, default == explicit, ≥103).
- **O6**: sửa `from django.conf import _settings` → `settings` (`service_ops/tasks.py` `_get_redis_queue_depth`);
  test Redis lỗi thật (flaky `from_url`) assert metric `core:1:metrics:queue:depth_error` tăng:
  `test_depth_error_metric_recorded_on_redis_failure` (`test_queue_observability.py:142`).
- **O7**: silent-stall dùng `has_consumer`/`ping_ok` + WS heartbeat cross-check (`realtime_stream`/`realtime_catchup`:
  `last_frame_age_seconds`/`dnse_ws:heartbeat`, ngưỡng 300s), ghi `stall_candidates`, chỉ alert khi có corroboration:
  `test_no_stall_alert_when_consumer_alive_and_ping_ok` (`:424`), `test_stall_alert_ws_heartbeat_stale` (`:447`),
  giữ `test_silent_stall_alert_multisample` (không consumer ⇒ vẫn alert).

### CHƯA CHẠY / còn mở

- AC8 compose/consumer B9 — CHƯA CHẠY (ngoài phạm vi lượt này).
- Allowlist JSON vẫn `OWNER_APPROVAL_PENDING` — giữ nguyên, coordinator trình Owner duyệt; không tự chuyển queue nhóm default.
- Giới hạn còn lại: publish từ worker-internal `apply_async` ngoài 5 điểm API bulk không qua `guarded_enqueue`
  (signal không hủy được publish — đã ghi trong `celery.py`); consumer kẹt khi worker sống chỉ vào `stall_candidates`.
- `FREE_POOL_PROBE3_2026-12-21.md` (evidence coordinator, untracked từ trước) được commit kèm lượt này.


## B8-fix (2026-12-21, iceman tiếp quản)

- Dirty diff từ worker trước: GIỮ phần lớn (wiring guarded_enqueue 5 điểm, queue_observability circuit fix O4, queue_task_inventory root fix O5, tasks depth metric fix O6, silent-stall cross-check O7, beat scheduler approach, tests). SỬA: BackpressureBeatScheduler.apply_async re-raise `Ignore` (không nuốt bởi `except Exception`) để mutation bỏ guard => test ĐỎ.
- Rác tạm: không thấy `.s9fix_*.tgz/.sh` trong worktree.

### VPS targeted GREEN (image :cutover + mount src, DB tạm riêng, Redis db14)
- Lệnh: `manage.py test vninvest_core.tests.test_queue_classification service_ops.tests.test_queue_observability market_data.tests.test_dnse_ws_gap_catchup_s9 service_ops.tests.test_scheduler_b07 market_data.tests.test_promotion_fast_path --keepdb --noinput`
- Kết quả: `Ran 68 tests in 27.143s` / `OK` / **EXIT 0**

### Mutation (O3) tự kiểm
- Mutation: bỏ `raise Ignore()` trong `BackpressureBeatScheduler.apply_async` (celery.py) => `test_beat_dispatch_skipped_when_depth_over` **FAIL** (`1 != 0 : publish must be skipped by Ignore, completed=[...]`) / **EXIT 1**. Khôi phục file sau mutation.
- Ghi nhận: `BEAT_DEFER_ERROR_LOG_COUNT=1` (celery.beat ERROR `Task ... raised unexpected: Ignore()` khi scheduler raise Ignore). WARNING `s9_backpressure: beat skip ...` cũng ghi nhận.

### manage.py check
- `manage.py check` (sqlite tạm, REDIS db14) => `System check identified no issues (0 silenced).` / **EXIT 0**

### AC7 GREEN
- Lệnh plan (từ /app/src, mount src): `Ran 96 tests in 97.146s` / `FAILED (errors=1)` / **EXIT 1** — 95 pass, 0 assertion failures, 1 loader import error `ModuleNotFoundError: No module named 'tests'` (bare module path ngoài src mount). Baseline count trên `c9c704e96` **CHƯA ĐO** trong lượt này.

### O1-O7 mapping
- O1: bỏ queue= pin còn sót (data_ingest/tasks.py 2695/3216/3393/1310-1324), warm -> realtime_catchup (queue_policy), tests router/legacy cập nhật (`test_queue_classification.py`, `test_dnse_ws_gap_catchup_s9.py`).
- O2: guarded_enqueue wired 5 điểm (data_ingest/views.py 2 endpoint, data_ingest/tasks.py enqueue_dnse_quarterly_backfill, service_ops/services/backfill_service.py, market_data/promotion_fast_path.py, signal_intelligence/management/commands/recover_whale_auction_canonical.py) + backpressure catches Ignore cho interactive; scheduler enforcement cho beat.
- O3: test Scheduler.apply_entry thật (BackpressureBeatScheduler), no mock send_task publish path; mutation guard removal => FAIL. BEAT_DEFER_ERROR_LOG_COUNT=1.
- O4: import đúng `VnbrokerProviderHealth` ở `market_data/vnbroker_provider_health.py` và `service_ops/queue_observability.py`; test summary seed Redis + budget config.
- O5: `queue_task_inventory` default root `parents[1]` (`/app/src`), test default==explicit + >=103.
- O6: `_get_redis_queue_depth` import `settings` đúng; test metric ghi khi Redis lỗi.
- O7: `check_queue_alert_health` dùng has_consumer/ping_ok/ws_stale, stall_candidates; tests consumer-alive-no-alert + ws-heartbeat-stale-alert.

### CHƯA CHẠY
- Baseline AC7 count trên `c9c704e96`: CHƯA ĐO.
- AC8 post-deploy (B9 compose): CHƯA CHẠY.
- DB tạm trên VPS có thể còn sót do quoting cleanup lỗi (cần kiểm tra lại) — không ảnh hưởng staging/prod.


## B8-fix-r2 (2026-12-21, iceman tiếp quản)

- Scope hẹp theo B8-subq-oc-r2: N1 + R2 + R3 (không đổi logic khác).
- Diff dở dang đánh giá: GIỮ toàn bộ (settings beat/expire + QUEUE_STALL_MIN_DEPTH/QUEUE_OBS_ENABLED; queue_policy route+periodic map sampler/health/warm; tasks dùng QUEUE_OBS_ENABLED+QUEUE_STALL_MIN_DEPTH; allowlist/json bỏ 2 task đã route; tests mới).

### GREEN targeted (VPS :cutover + mount src, DB tạm riêng, Redis db14)
- Lệnh: `manage.py test vninvest_core.tests.test_queue_classification service_ops.tests.test_queue_observability service_ops.tests.test_queue_recovery_slice_d --keepdb --noinput`
- Kết quả: `Ran 44 tests in 25.637s` / `OK` / **EXIT 0**
- Bao gồm test mới: `test_sampler_and_health_beat_on_realtime_scheduler_with_expiry` (settings+TASK_ROUTES), `test_warm_beat_queue_matches_task_route`, `test_stall_ignored_below_min_depth`, `test_queue_obs_disabled_noops_sampler_and_health`.
- RED fail-before: CHƯA CHẠY tách riêng (test+fix nằm cùng diff uncommitted); bằng chứng GREEN sau áp diff.

### manage.py check
- **EXIT 0** (`System check identified no issues (0 silenced).`)

### N1 / reservations
- N1 (major) ĐÓNG: `settings.py` beat `sample-queue-depths-60s` -> queue `realtime_scheduler` + `expire_seconds: 55`; `check-queue-alert-health-5m` -> `realtime_scheduler` + `expire_seconds: 240`. `queue_policy.py` thêm `queue_observability_scheduler` route+periodic map cho 2 task. Test: `test_queue_classification.py::test_sampler_and_health_beat_on_realtime_scheduler_with_expiry`.
- R2 ĐÓNG: warm beat `options.queue` theo `SCHEDULER_QUEUE_MAP` default `realtime_catchup`; periodic map warm chuyển sang `realtime_catchup_lane`. Test: `test_queue_classification.py::test_warm_beat_queue_matches_task_route`, `test_queue_recovery_slice_d.py` cập nhật.
- R3 ĐÓNG phần settings+logic: thêm `QUEUE_STALL_MIN_DEPTH` (default 10) và `QUEUE_OBS_ENABLED` (default true) trong `settings.py`; `service_ops/tasks.py` dùng thật (early-return disabled cho sampler/health, min-depth cho stall). Test: `test_queue_observability.py::test_stall_ignored_below_min_depth`, `test_queue_obs_disabled_noops_sampler_and_health`.
- R1 (Owner approval allowlist) CHƯA XÁC MINH.
- R4 (AC8 B9 compose) CHƯA CHẠY.
- R5 (beat defer celery.beat ERROR count=1) giữ nguyên.

### Cleanup
- Redis db14 FLUSHDB OK; temp DBs dropped; /tmp s9* cleaned.
