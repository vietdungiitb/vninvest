# B8 r2 verdict - BACKPRESSURE-OBS-0122 (auditor 1: subq-oc)

- Ngay: 2026-12-21
- Doi tuong: code @ `7ceb66389` (HEAD), plan @ `81b4d6be0`, B4 consensus @ `80770333b`, gates @ `gates.md` (muc B8-fix), B8 r1 cua toi @ `596ee61a3`.
- Da doc: B8 r1 cua toi, plan §6, gates.md (ca muc B8-fix), diff `55c05fddd..7ceb66389`. Khong doc verdict r2 slot kia truoc khi chot.
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - coder: `opencode-go/iceman-contributor-free` (none-available; worker chinh muse-ember-oc loi tuyen quota)
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max`.
- Claim: `origin/vnsc-claims:BACKPRESSURE-OBS-0122.json` in-progress; khong mutate claim.

## Verdict r2

**NEED_REVISION N1** (major). O1-O7 cua r1 da dong that bang test tu chay; con 1 loi moi: sampler dat tren queue `celery` (backlog ~17k) thay vi `realtime_scheduler` nhu plan, khong co `expire_seconds` => observability co the bi tre hang gio va tu sinh backlog. Khong co blocker khac.

## So lieu tu chay (VPS staging)

Moi truong: image `vninvest-core-api:cutover`, code mount tu HEAD `7ceb66389`, DB tam rieng `b8s9r2_*`, Redis db 14 rieng, network `vninvest-staging_vninvest_network`, teardown DROP ... WITH (FORCE) + DEL key.

| # | Gate | Ket qua |
|---|---|---|
| 1 | Targeted 68 | Found 68 / **Ran 68 tests in 28.078s / OK** / exit 0; `BEAT_DEFER_ERROR_LOG_COUNT=1` (dung ky vong) |
| 2 | AC7 regression | Found 118 / **Ran 118 tests in 102.809s / OK** / exit 0 |
| 3 | Baseline AC7 (`c9c704e96` image :cutover, 11 module ton tai) | Found 83 / **Ran 83 tests in 75.594s / OK** / exit 0 => 0 do moi |
| 4 | manage.py check | exit 0 |
| 5 | Mutation: bo nhanh skip trong `BackpressureBeatScheduler.apply_async` | **FAILED (failures=1)** `AssertionError: 1 != 0 : publish must be skipped by Ignore, completed=[...]` |
| 6 | Teardown | Redis db14 = **0 key**; **0 DB b8s9r2** con lai |

Coder ghi AC7 `80 tests / 1 loader error tests.*`; do la do thieu mount `packages/core/backend/tests` vao `/app/src/tests`. Khi mount dung: 118 OK; baseline 83 OK; khong con loader error.

## O1-O7 cua r1

| # | Noi dung | r2 | Bang chung |
|---|---|---|---|
| O1 | Queue override / warm route | **DONG (kem R2)** | `data_ingest/tasks.py` khong con pin o cac task da chuyen (`2695/3216/3393/1310-1324`); warm `TASK_ROUTES` -> `realtime_catchup` (`queue_policy.py:124-130`) va `test_warm_intraday_routed_to_catchup_via_router` assert catchup; `test_no_queue_override_contradicts_routes` khoa. Con: beat `SCHEDULER_QUEUE_MAP['warm-intraday-realtime-5m']` van `realtime_prefetch` (`queue_policy.py:119`, `settings.py:841-844`). |
| O2 | guarded_enqueue call-site | **DONG** | 6 call site that: `data_ingest/views.py:552,631`; `data_ingest/tasks.py:3213`; `backfill_service.py:56`; `promotion_fast_path.py:101`; `recover_whale_auction_canonical.py:123`; view tra 429/202 + flags (`data_ingest/views.py:570-579,635-648`; `dataops_backfill.py`); test `test_deferred_returns_429` + promotion tests OK trong 68. |
| O3 | Beat-defer test/giet mutation | **DONG** | Test dung `BackpressureBeatScheduler.apply_entry` that, wraps `send_task_message`, tat eager; mutation bo skip => **FAILED** (tu chay). `BEAT_DEFER_ERROR_LOG_COUNT=1` (celery.beat ERROR do scheduler raise Ignore) - dung da bao, khong phai loi im lang. |
| O4 | Circuit DB mirror | **DONG** | import dung `VnbrokerProviderHealth` (`vnbroker_provider_health.py:1916-1931`, `queue_observability.py:261-276`); `test_summary_includes_db_circuit_rows` seed DB that, assert state/failures/source - PASS trong 68. |
| O5 | Inventory no-arg | **DONG** | `_DEFAULT_SCAN_ROOTS` dung `parents[1]`, dedupe resolved (`queue_task_inventory.py:8-32`); `test_no_arg_scan_matches_explicit_src_root` (>=103, khong `src.`) PASS trong 68. |
| O6 | depth_error metric | **DONG** | `service_ops/tasks.py:862` dung `from django.conf import settings`; `test_depth_error_metric_recorded_on_redis_failure` PASS trong 68. |
| O7 | Silent-stall cross-check | **DONG** | `service_ops/tasks.py:1548-1618` dung `has_consumer/ping_ok/ws_stale` + `stall_candidates`; `test_no_stall_alert_when_consumer_alive_and_ping_ok`, `test_stall_alert_ws_heartbeat_stale`, `test_silent_stall_alert_multisample`, `test_no_alert_on_single_slow_ping` PASS trong 68. |

## Finding moi

### N1 (major) - Sampler nam tren queue `celery` backlog ~17k va khong co `expire_seconds`

- Plan §6.3 (ban final) chot sampler `sample-queue-depths-60s` -> queue `realtime_scheduler` (`options.queue`), `expire_seconds: 55`, vi day la queue rieng/nhe. Code lai dat `'options': {'queue': 'celery'}` va khong co `expire_seconds` (`vninvest_core/settings.py:751-755`); `check_queue_alert_health-5m` cung tren `celery` (`:756-760`).
- `celery` la default queue dang backlog ~17k tren staging (gates/B1) va chi duoc consume boi `core-worker` concurrency 2. Beat day sampler vao cuoi queue moi 60s => task co the tre hang gio, dung luc can nhat (backlog lon); khong co expiry thi cac sampler tre tich luy them vao backlog.
- Hau qua: `sampler_stale` va silent-stall alert cung phu thuoc task tren cung queue nen co the khong chay; observability co the im lang dung khi co su co.
- De nghi: doi sampler sang `realtime_scheduler` + `expire_seconds: 55` nhu plan (hoac queue rieng khac); can nhac ca health task. Test nen assert beat options queue/expiry cua 2 entry nay.

## Reservations

- **R1 - Owner approval allowlist:** `allowlist-default-celery.json:3` van `OWNER_APPROVAL_PENDING`; 51 task = 49 cu + 2 task S9 moi (`sample_queue_depths`, `check_queue_alert_health`). B4/plan doi Owner duyet truoc B6; can ghi approval that vao evidence.
- **R2 - Warm beat map lech TASK_ROUTES:** task route `realtime_catchup` nhung periodic map van `realtime_prefetch`; beat trigger van o fast lane. Can quyet dinh: doi periodic sang catchup hoac ghi ly do giu prefetch.
- **R3 - Hai env rollback thieu:** `QUEUE_STALL_MIN_DEPTH` va `QUEUE_OBS_ENABLED` (plan §6.6/§10) khong xuat hien trong code; hien dung hardcode/khong co. Khong chan nhung lech plan.
- **R4 - AC8 compose/consumer B9:** CHUA CHAY, ngoai pham vi B8.
- **R5 - `BEAT_DEFER_ERROR_LOG_COUNT=1`:** ERROR log tu `celery.beat` khi scheduler raise Ignore la he qua da biet cua cach bo publish; chap nhan duoc nhung se gay nhieu log moi lan defer.

## Diem dung can giu

- Beat enforcement bang `BackpressureBeatScheduler` (signal Ignore bi Signal.send nuot - da kiem source Celery 5.7), mutation giet test.
- Guarded enqueue o 6 call site + response 429/202, khong self-reenqueue.
- Inventory trong claim, default root dung, assert >=103, allowlist co ly do.
- GETDEL/gap catch-up single-flight + dedupe (tu B3/B6).
- Circuit DB mirror dung model; depth metric; lag span; stall corroboration.
- Lag span thuc + CHUA_DO tuong minh; budget snapshot; SOC endpoint.

## CHUA DO / CHUA CHAY

- AC8 compose/consumer B9 - CHUA CHAY (khong tinh blocker theo brief).
- Owner approval allowlist - CHUA XAC MINH.
- Throughput/lag live, ping/active_queues that, circuit history: CHUA DO/CHAY nhu plan §13.
- Khong chay toan bo test suite repo (targeted + AC7 + baseline subset).

## Phuong phap & gioi han

- Doc: plan §6, B4, gates, diff code (queue_policy, settings beat, celery scheduler, backpressure, data_ingest views/tasks, backfill_service, promotion, management command, queue_task_inventory, allowlist, provider_budget, vnbroker_provider_health, queue_observability, tasks, tests).
- Tu chay tren VPS staging: targeted 68, AC7 118, baseline 83, manage.py check, mutation beat-skip, teardown verify.
- Khong doc verdict r2 slot kia; khong sua source trong worktree (mutation chay tren ban copy /tmp tren VPS).