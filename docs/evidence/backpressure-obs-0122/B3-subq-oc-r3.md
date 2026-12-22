# B3 r3 verdict - BACKPRESSURE-OBS-0122 (auditor 1: subq-oc)

- Ngay: 2026-12-20
- Doi tuong: `docs/PLAN_BACKPRESSURE_OBS_0122.md` @ `81b4d6be0` (revision B3 vong 2; plan v0 `88381799b`, rev1 `7551870b5`), worktree `D:\Mujoco Projects\wt\backpressure-obs-0122`
- Da doc: verdict r2 cua toi `B3-subq-oc-r2.md` (`8859b3d8a`, NEED_REVISION O1-O3) va slot kia `B3-beam-r2.md` (`86f9acd46`, AGREE + R5-R7). KHONG doc verdict r3 slot kia truoc khi chot.
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - worker/coder du kien: `opencode/muse-ember-1.1-free#max` (iceman du tru)
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max`.
- Claim: `origin/vnsc-claims:BACKPRESSURE-OBS-0122.json` in-progress; khong mutate claim trong phien audit.

## Verdict r3

**AGREE + reservation** - 0 blocker, 0 major. O1-O3 cua r2 da dong dung; R1-R4 duoi day la chi tiet co che/test can dong trong B6, khong chan B5.

## Bang dong / mo

| # | r2 | Noi dung | r3 | Bang chung |
|---|---|---|---|---|
| 1 | subq O1 | Inventory ngoai claim; AC1 khong bat beat dangling | **DONG** | §6.1:110 inventory trong claim (`vninvest_core/queue_task_inventory.py` + management command); AC1:117 `task_name in celery_app.tasks`; §6.1:118 sua `settings.py:575,582,589` va `queue_policy.py:40,42`; §5:88-89 ghi 3 dangling + 14/13 beat; 103 AST vs 105 text = 2 comment. |
| 2 | subq O2 | Self-guard re-enqueue; gap queue bo qua rollback | **DONG MOT PHAN** | Self-guard bo: §6.4:149 + AST gate. `send_task` qua `resolve_queue` (§6.4:150) gom gap + scheduler run-now. Co che thay the: signal `before_task_publish` + `Ignore` (§6.4:148) - da kiem Celery 5.7.0 local: signal raise propagates khoi `amqp.send_task_message`, beat `apply_entry` bat `Exception` va log ERROR; xem R1. |
| 3 | subq O3 | Lag chia w thay vi span | **DONG** | §6.6:170 `elapsed_minutes=(ts_newest-ts_oldest)/60`, `drain=(depth_oldest-depth_newest)/elapsed`; §6.6:171 min span 5 phut + 10 mau lien tuc <=90s; AC4:194 `test_lag_formula_span_15m` (10 mau x 90s = 13,5 phut) nhat quan. |
| 4 | R5 (beam) | Owner duyet allowlist 55 task truoc B6 | **DONG** | §6.1:111 "Owner phai duyet ... diem dung bat buoc"; AC1:191 "Owner duyet allowlist truoc B6"; §13:254 "cong B5->B6". |

## Findings moi (reservations, khong chan)

### R1 - Signal `before_task_publish` ap toan cuc, khong phan biet beat; test truc tiep chua du

- Celery 5.7.0 local (project `celery>=5.3,<6.0`): `amqp.send_task_message` goi `send_before_publish(...)` KHONG try/except (`celery/app/amqp.py:604-609`) => raise `Ignore` that su chan publish. Nhung `Scheduler.apply_entry` bat `Exception` va log `error('Message Error...', exc_info=True)` (`celery/beat.py:285-291`) => beat skip duoc nhung sinh ERROR traceback moi lan, khong phai "defer sach".
- Signal khong biet caller la beat hay view/task. Khi depth vuot nguong, bat ky publish cua task bulk deu raise `Ignore`, ke ca `service_ops/views/scheduler.py:584` run-now (plan :150 buoc phai qua `resolve_queue`) => exception vao view thay vi response deferred; hoac task cha publish con bi loi. Can co marker beat-only (custom Scheduler subclass/ContextVar) hoac wrap rieng beat.
- Test plan `test_beat_dispatch_skipped_when_depth_over` (§6.4:154) goi signal truc tiep, khong chay qua `Scheduler.apply_entry`, nen khong bat duoc 2 van de tren. De nghi them test tich hop beat gia + run-now path truoc B6.
- VPS Celery version CHUA XAC MINH; toi kiem tren 5.7.0 local.

### R2 - Inventory root repo-relative co the sai trong container; AC1 can san so task toi thieu

- §6.1:110 quet `packages/core/backend/src/**/*.py` (repo-relative). Trong container/test harness cwd la `/app` hoac `/app/src` (plan:73, Dockerfile:74), khong co path `packages/core/backend/src` => inventory rong.
- AC1:115 assert "0 UNCLASSIFIED tren 103 task AST"; neu chi assert 0 UNCLASSIFIED thi inventory rong PASS tra gia. Can assert count chinh xac/floor (103) hoac control case rieng cho inventory root.
- De nghi: derive root tu `Path(vninvest_core.__file__).resolve().parents[1]` hoac `settings.BASE_DIR`, va ghi assert count trong AC1.

### R3 - Mau thuan trong plan ve scheduler run-now

- §6.2:130 ghi dispatch dong `service_ops/views/scheduler.py:584` "khong thuoc pham vi bang nay - ghi nhan", trong khi §6.4:150 ghi no PHAI qua `resolve_queue`. Can chon mot: dua vao scope (va test) hoac neu ro ngoai scope.

### R4 - Drift tai lieu/ten test nho

- §3:42-56 khong liet ke `queue_task_inventory.py` + management command (claim `src/**` co du, nhung SCOPE nen ghi).
- Header :1 van "revision B3 vong 1" trong khi :5 ghi Rev3; §12:243 van commit message r1.
- `test_no_duplicate_route_classification` khoa overlap match, KHONG truc tiep khoa `queue_policy.py:40,42` (day la pattern chet, duoc khoa boi "moi route khop >=1 task" §6.1:116 va sua o :118). Cach hieu cua dispatch la chua chinh xac, nhung coverage cua plan la du.

## Diem dung can giu

- SSOT matrix -> routes/map; inventory AST trong claim; allowlist co ly do + control case; Owner gate truoc B6.
- Beat dangling 3 advisory da dinh danh va sua ca settings lan queue_policy.
- Bo self-guard re-enqueue; guard o dau enqueue; `resolve_queue` ton trong flag rollback; AST gate.
- Lag theo span thuc + min span + lag_status/reason + silent-stall nhieu tin hieu + sampler self-monitor.
- Budget snapshot, circuit/ws snapshot, SOC surface + UnifiedAlert convention (cac O da dong tu truoc).
- GETDEL/gap catch-up single-flight, dedupe, factory chung (da dong r2).
- Default flag `true`, khong flip trong slice; B9 order; non-goals khong doi semantics.

## CHUA DO / CHUA CHAY

- Baseline AC7 count/exit tai `c9c704e96`: CHUA DO (VPS/DB).
- Celery version tren VPS va hanh vi beat that: CHUA XAC MINH (toi kiem 5.7.0 local).
- Inventory root trong container: CHUA CHAY.
- Compose passthrough + consumer queue moi: B9 CHUA CHAY.
- Throughput/lag co so, ping/active_queues that, circuit history: CHUA DO/CHAY nhu plan §13.
- Khong chay test/VPS/network trong phien audit nay.

## Phuong phap & gioi han

- Da mo/doc: plan @81b4d6be0; queue_policy.py; settings beat; celery.py; provider_budget.py; vnbroker_provider_health.py; dnse_ws_stream.py; market_data/tasks.py; realtime_prefetch.py; data_ingest/tasks.py; data_ingest/views.py; backfill_service.py; promotion_fast_path.py; management command; service_ops/tasks.py; middleware.py; scheduler views; Dockerfile; advisory/tasks.py; Celery 5.7.0 local (`beat.py`, `app/amqp.py`, `signals.py`).
- Da chay script AST doc lap cho task/route/beat va duplicate; doi chieu text-vs-AST.
- Khong doc verdict r3 slot kia truoc khi chot; khong chay test; khong SSH VPS.