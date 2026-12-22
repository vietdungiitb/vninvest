# B8 verdict - BACKPRESSURE-OBS-0122 (auditor 1: subq-oc)

- Ngay: 2026-12-21
- Doi tuong: code @ `d0c778470` (HEAD), plan @ `81b4d6be0`, B4 consensus @ `80770333b`, gates @ `gates.md`, B3 final cua toi @ `cca5b35e6`.
- Da doc: plan, `B4-consensus.md`, `gates.md`, `pepper-rotation-runbook.md`, B3 final, diff that `git diff origin/dev`. Khong doc verdict B8 slot kia truoc khi chot.
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - coder: `opencode-go/iceman-contributor-free` (none-available; worker chinh muse-ember-oc chet quota)
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max`.
- Claim: `origin/vnsc-claims:BACKPRESSURE-OBS-0122.json` in-progress; khong mutate claim (chi doc + kiem chung + verdict).

## Verdict B8

**NEED_REVISION O1 O2 O3 O4 O5 O6 O7** (O1-O3 major; O4-O7 moderate). B4 #4 (lag) va #6 (beat dangling) PASS; #1/#2/#3/#5 chi PARTIAL. Test xanh 35/112/83 nhung 3 muc cot loi chua duoc khoa: queue split khong co hieu luc, interactive guard khong duoc wire, beat-defer test khong giet duoc mutation.

## So lieu tu chay (VPS staging)

Moi truong: image `vninvest-core-api:cutover`, code mount tu HEAD `d0c778470`, DB tam rieng `b8s9_*`, Redis db 14 rieng, network `vninvest-staging_vninvest_network`, teardown DROP ... WITH (FORCE) + DEL key. Khong in pepper/token.

| # | Gate | Lenh | Ket qua |
|---|---|---|---|
| 1 | Targeted hardening | `bash /tmp/b8s9_run.sh targeted` | Found 35 / **Ran 35 tests in 13.648s / OK** / exit 0 (khop gates.md) |
| 2 | Regression AC8 | `bash /tmp/b8s9_run.sh regression` | Found 112 / **Ran 112 tests in 88.524s / OK** / exit 0 |
| 3 | Baseline doi chieu | image :cutover, khong mount src, tests mount, 11 module AC7 ton tai tren baseline | Found 83 / **Ran 83 tests in 75.253s / OK** / exit 0 |
| 4 | manage.py check | `manage.py check` | exit 0 |
| 5 | Teardown | redis db14 DBSIZE; `pg_database` grep b8s9 | **Redis db14 = 0 key; 0 DB b8s9 con lai** |

AC7: green 112 vs baseline 83 => +29 test moi (2 module S9). Coder ghi 80 test / 1 loader error `No module named 'tests'`; do la do thieu mount `packages/core/backend/tests` vao `/app/src/tests`. Khi mount dung, ca 4 module `tests.*` chay va PASS; khong con loader error, khong co do moi.

## Mutation

| # | Mutation | File | Ky vong | Ket qua |
|---|---|---|---|---|
| 1 | Them `queue='manual_on_demand'` vao `warm_intraday_universe` | `data_ingest/tasks.py:1169` | AC1 DO | **SURVIVED** - AC1 `Ran 10 / OK` (mut_c.log) |
| 2 | Bo `raise Ignore()` trong signal guard | `vninvest_core/celery.py:61` | beat test DO | **SURVIVED** - 1 test `OK`, `BEAT_DEFER_ERROR_LOG_COUNT=0` (mut_b.log) |
| 3 | (do tinh, khong hop le) them `queue=` vao `backfill_intraday_tick_system` | `data_ingest/tasks.py:2695` | - | Loi `SyntaxError: keyword argument repeated: queue` => override VAN con trong HEAD |

Hai mutation bat buoc deu SURVIVED: test hien tai khong khoa duoc O2 (bo override) va khong khoa duoc B4 #2 (signal guard).

## 6 rang buoc B4

| # | Rang buoc | Ket qua | Bang chung |
|---|---|---|---|
| 1 | Allowlist 51 task, giu default celery, Owner gate | **PARTIAL** | `queue_allowlist.py` 51 entry; JSON `total: 51`, `status: OWNER_APPROVAL_PENDING` (`allowlist-default-celery.json:3`). Chua co evidence Owner da duyet (plan AC1:191 doi truoc B6) - `CHUA XAC MINH`. |
| 2 | Signal `before_task_publish` + Ignore; run-now `resolve_queue`; khong self-reenqueue | **PARTIAL** | `celery.py:26-72`; `scheduler.py:584-586` dung `resolve_queue`; `dnse_ws_stream.py:1271-1276` dung `resolve_queue`. NHUNG mutation 2 survived => test beat khong giet duoc. |
| 3 | Inventory repo path + `/app/src`, AC1 >=103 | **PARTIAL** | AC1 voi `SRC_ROOT` explicit: 106 task / 0 UNCLASSIFIED. NHUNG default `scan_task_inventory()` sai root => 212 item, 65 ten trung, 40 UNCLASSIFIED dang `src.*` (O5). |
| 4 | Lag span thuc, 10 mau <=90s, span >=5 phut, CHUA_DO ro | **PASS** | `queue_observability.py:115-203` (elapsed tu ts, min span, lag_status/reason); `test_lag_formula_span_15m_no_drain`, `_positive_drain`, `_status_fields` OK |
| 5 | Budget snapshot refill/day/percent | **PASS (code)** | `provider_budget.py:426-497`: `_bucket_config(provider,bucket,cfg)`, refill `last/rate`, `:day`, percent; test `test_budget_units_and_refill` chi test cong thuc thuan, khong assert summary tu seed (R2) |
| 6 | 3 beat dangling advisory -> advisory.* | **PASS** | `settings.py:575,582,589`; `queue_policy.py:40,42`; `test_advisory_dangling_names_fixed`, `test_beat_entries_reference_registered_tasks_and_have_queue` OK |

## Objections

### O1 (major) - Queue split cho backfill/warm khong co hieu luc; test xanh tren route dict chu khong tren queue thuc

- `data_ingest/tasks.py` van pin `queue='manual_on_demand'` tai `:2695` (`backfill_intraday_tick_system` decorator), `:3216` (dispatch), `:3393`; va continuation `:1310,:1324`. Plan §6.2:128 doi bo `:2692-2699,3390-3396,3214-3217,1307-1326`; chi `:2884` (`backfill_intraday_tick_user`) duoc bo. `git diff` file nay chi 1 dong.
- Celery `Task.apply_async` merge `self._get_exec_options()` vao options roi goi `app.send_task(..., **options)` (local Celery 5.7.0 `celery/app/task.py:726-727,756-761`) => decorator `queue=` thang `TASK_ROUTES`. `TASK_ROUTES` backfill_bulk chi la danh nghia.
- Warm: matrix van de `warm_intraday_universe` o `realtime_prefetch` (`queue_policy.py:110`); test ten `test_warm_intraday_routed_to_catchup_via_router` lai assert `realtime_prefetch` (`market_data/tests/test_dnse_ws_gap_catchup_s9.py:72-80`), va `test_split_routes_when_enabled` cung assert `realtime_prefetch` (`test_queue_classification.py:106`). AC2:192 cua plan yeu cau catchup => mau thuan ten/hanh vi.
- Mutation 1 (them queue= vao warm) khong lam AC1 do => khong co gate nao khoa "khong con override".

### O2 (major) - `guarded_enqueue` khong duoc wire vao bat ky call site production nao; API deferred response khong ton tai

- Grep toan src: `guarded_enqueue` chi xuat hien trong `service_ops/backpressure.py:72` va tests (`test_queue_observability.py:210,220`); 0 call site production.
- Vi vay `data_ingest/views.py:549,614`, `service_ops/services/backfill_service.py:56`, `market_data/promotion_fast_path.py:101`, `recover_whale_auction_canonical.py:120`, `data_ingest/tasks.py:3214` van goi thang `apply_async`; khi queue sau nguong, signal guard se raise `Ignore` vao view (exception/500) chu khong tra `202 deferred`/`429` nhu B4/plan §6.4:146-147.
- Test `test_interactive_deferred_response` / `test_bulk_api_deferred_response_shape` chi goi helper truc tiep, khong qua view HTTP. gates.md:74 tu khai "chua co view-level HTTP 202/429".

### O3 (major) - Beat-defer test khong giet duoc mutation bo `Ignore`

- Mutation bo `raise Ignore()` trong `vninvest_core/celery.py:61` => `service_ops.tests.test_queue_observability.BackpressureEnqueueTests.test_beat_dispatch_skipped_when_depth_over` van `OK` (B_EXIT:0).
- Nguyen nhan: test patch `celery_app.send_task` (`test_queue_observability.py:268-269`), nen `amqp.send_task_message` (noi phat signal - local Celery 5.7.0 `celery/app/amqp.py:604-609`) khong bao gio chay; `published == []` dung bat ke guard. Test cung nuot exception khi Scheduler loi (`:270-275`).
- Test hien tai khong chung minh duoc beat dispatch bi skip; can de `send_task` chay toi producer gia (patch `amqp.send_task_message` hoac producer publish) va assert 0 message + metric deferred.

### O4 (moderate) - DB mirror circuit import sai model => fallback luon rong, khong co test DB rows

- `vnbroker_provider_health.py:1918` va `queue_observability.py:263` import `VnbrokerProviderCircuit` - model nay KHONG ton tai; model that la `VnbrokerProviderHealth` (`market_data/models.py:592`, field `circuit_state`, `consecutive_failures`, `circuit_opened_at`). ImportError bi `except Exception` nuot (`vnbroker_provider_health.py:1930-1931`).
- `test_summary_matches_seeded_redis_and_db` chi seed Redis + heartbeat, khong seed circuit row/DB; assert chi `'budget' in summary`, khong assert tung so nhu AC4:194 doi.

### O5 (moderate) - Inventory default path sai root, AC1 che bang cach truyen SRC_ROOT

- `queue_task_inventory.py:8-11`: `_DEFAULT_SCAN_ROOTS = (Path(__file__).resolve().parents[2], Path('/app/src'))`. `parents[2]` la `.../packages/core/backend` (local) hoac `/app` (container), KHONG phai `.../src` nhu comment. Fallback them `src` => quet 2 lan.
- Do local: `scan_task_inventory()` = 212 item, 65 ten task trung, 40 UNCLASSIFIED dang `src.*`; management command `queue_task_inventory.py:12` goi `inventory_as_json()` khong root => output sai.
- AC1 `test_inventory_has_minimum_tasks_and_no_unclassified` goi `scan_task_inventory([SRC_ROOT])` (`test_queue_classification.py:19,35`) nen khong bat loi nay; count hien tai 106 (103 cu + 3 task S9 moi), van >=103.

### O6 (moderate) - Metric `queue:depth_error` khong duoc ghi do import sai `_settings`

- `service_ops/tasks.py:862` `from django.conf import _settings` - Django chi co `django.conf.settings`, khong co `_settings`; ImportError bi `except Exception: pass` (`:867-868`) => `core:1:metrics:queue:depth_error` khong bao gio duoc incr khi Redis loi.
- `test_depth_none_fail_open_with_metric` (`test_queue_observability.py:120-127`) patch `_get_depth` chu khong assert metric, nen khong bat.

### O7 (moderate) - Silent-stall alert bo qua cross-check da tinh (consumer/ping/heartbeat)

- `service_ops/tasks.py:1556-1582`: `has_consumer`/`ping_ok` duoc tinh nhung KHONG dung trong dieu kien alert; alert phat ngay khi depth khong giam, ke ca worker dang song va consumer dang consume (queue bai ket o depth on dinh). Khong co cross-check `dnse_ws heartbeat`/`last_frame_age_seconds` nhu plan §6.6:174-178.
- Test `test_silent_stall_alert_multisample` chi seed active_queues rong; khong co case consumer song => khong alert.

## Reservations (khong chan)

- **R1 - Owner approval**: allowlist JSON van `OWNER_APPROVAL_PENDING`; B4/AC1 doi Owner duyet truoc B6. Can ghi approval that vao evidence hoac coi la gate chua dat.
- **R2 - AC4 seed assert**: test summary nen assert tung field budget (tokens, capacity, remaining_pct) tu seed, khong chi `'budget' in summary`.
- **R3 - Dem allowlist**: do doc lap = **51** task (49 co truoc + 2 task S9 moi `sample_queue_depths`, `check_queue_alert_health`); JSON `total: 51` khop. Cau "49 hay 51" giai thich: 51 la hien tai.
- **R4 - Silent-stall limitation**: consumer ket khi worker song chua phat hien duoc; ghi limitation nhu plan.
- **R5 - Teardown**: toi da don `test_test_b8s9_*` cua minh; Redis db14 ve 0. `/tmp/s9_manage.py` con tren VPS tu coder - khong thuoc quyen toi.

## Diem dung can giu

- Lag theo span thuc + min span + `lag_status/reason` (B4 #4 PASS).
- 3 beat advisory da sua + test registered task (B4 #6 PASS).
- Budget snapshot code dung don vi/refill/day.
- GETDEL/gap catch-up single-flight + dedupe + fallback (tu r2).
- Allowlist co ly do + control case; `resolve_queue` duoc dung o cac `send_task` explicit (dnse, scheduler, backpressure).
- Default flag `true`, khong flip; B9 order; non-goals.

## CHUA DO / CHUA CHAY

- AC8 compose/consumer B9 - CHUA CHAY (khong tinh blocker theo brief).
- Owner approval allowlist - `CHUA XAC MINH`.
- Throughput/lag co so, ping/active_queues that, circuit history - CHUA DO/CHAY (§13 plan).
- Baseline test cho 3 module `tests.test_ws_ticket*` tren image baseline: khong ton tai neu khong mount; baseline subset 83 da gom 4 module `tests.*` mount tu worktree.

## Phuong phap & gioi han

- Da doc: plan, B4, gates, runbook, B3 final, diff code (queue_policy, settings, celery, backpressure, ws_ticket, dnse_ws_stream, tasks, provider_budget, vnbroker_provider_health, queue_observability, views, tests).
- Da tu chay tren VPS staging: targeted 35, AC8 112, baseline 83, manage.py check, 2 mutation, inventory/allowlist count; teardown verify.
- Khong doc verdict B8 slot kia; khong sua source trong worktree (mutation chay tren ban copy /tmp tren VPS).