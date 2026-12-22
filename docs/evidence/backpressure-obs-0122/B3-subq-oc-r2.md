# B3 r2 verdict - BACKPRESSURE-OBS-0122 (auditor 1: subq-oc)

- Ngay: 2026-12-20
- Doi tuong: `docs/PLAN_BACKPRESSURE_OBS_0122.md` @ `7551870b5` (revision B3 vong 1; plan v0 `88381799b`), worktree `D:\Mujoco Projects\wt\backpressure-obs-0122`
- Da doc: verdict r1 cua toi `B3-subq-oc.md` (`930d1b404`, NEED_REVISION O1-O7) va slot kia `B3-beam.md` (`d75a3b3c6`, AGREE + R1-R4). KHONG doc verdict r2 slot kia truoc khi chot.
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - worker/coder du kien: `opencode/muse-ember-1.1-free#max`
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max`.
- Claim: `origin/vnsc-claims:BACKPRESSURE-OBS-0122.json` in-progress (heartbeat 2026-12-20T14:50Z); khong mutate claim trong phien audit.

## Verdict r2

**NEED_REVISION O1 O2 O3** (O2 major; O1, O3 moderate). Revision dong duoc O3-O7 va phan lon O1/O2/O4; con 3 diem phai sua trong plan: inventory script ngoai claim + AC1 khong bat beat dangling (O1), self-guard re-enqueue khong giam ap luc + gap enqueue bo qua rollback flag (O2), lag van chia cho w thay vi span timestamp (O3).

## Bang dong / mo

| # | r1 | Noi dung | r2 | Bang chung |
|---|---|---|---|---|
| 1 | subq O1 | Bang phan loai thieu 55 task default; AC1 allowlist | **MO MOT PHAN** | Co che `queue_allowlist.py` + AC1 0 UNCLASSIFIED (§6.1:109-119, AC1:183): dung huong. Con: `scripts/queue_task_inventory.py` ngoai claim (O1); AC1 beat chi kiem queue, khong kiem task ton tai (O1); noi dung allowlist 55 ten van giao coder + Owner review (§13:246) - reservation. |
| 2 | subq O2 | Queue= override vo hieu TASK_ROUTES | **MO MOT PHAN** | Danh sach go override khop that: `realtime_prefetch.py:338,443,488,522` la dung 4 cho `queue=`; `data_ingest/tasks.py:2695,2884,3216,3393,1307-1326` dung. Con: gap `send_task(queue=...)` (§6.3:139) bo qua `QUEUE_ROUTING_SPLIT_ENABLED` (O2). |
| 3 | subq O3 | Gap catch-up mat tuan tu, thieu single-flight | **DONG** | §6.3:132-140: factory chung, dedupe enqueue, single-flight per symbol, release finally, test 2 enqueue => 1 chay. Reservation R2 (lock per symbol voi task nhieu symbol, TTL 300). |
| 4 | subq O4 | Guard thieu duong vao, depth che loi, defer mat viec | **MO MOT PHAN** | Da dong: call site §6.4:146, depth `None` + warning §6.4:144, API deferred ro rang §6.4:146. Mo: self-guard `self.apply_async(countdown=...)` (§6.4:147) khong giam depth va co the chiem prefetch slot (O2). |
| 5 | subq O5 | Budget sai don vi/stale/day | **DONG** | §6.5:154-160: `_bucket_config(provider,bucket,cfg)`, refill theo last/rate, percent nhat quan, doc `:day` khi co quota, `remaining_pct=min`. AC4:186 khoa don vi/refill. |
| 6 | subq O6 | Lag khong timestamp, CHUA_DO, ping | **DONG** | §6.6:165-172: sample `ts:depth`, chi upper-bound khi 10 mau lien tuc <=90s/cap, `lag_status/lag_reason`, active_queues + heartbeat cross-check, sampler heartbeat + alert task rieng. Reservation R3 (van chia w). |
| 7 | subq O7 | AC7 thieu suite thu muc thu hai | **DONG** | AC7:189 co 4 suite trong `packages/core/backend/tests/` + `service_ops.tests.test_queue_recovery_slice_d/e`; toi da kiem 8 file ton tai. |
| 8 | beam R1 | manual_on_demand khong chung minh guard bulk | **DONG** | §6.4:149 sua ro: guard chi cho `backfill_bulk`/`enrichment_*`, khong ap manual; so 5.6k chi la khong khiem. |
| 9 | beam R2 | Thieu thu tu B9 | **DONG** | §6.7:177: code+routing -> compose passthrough -> env/LLEN -> consumer -> SOC; tuy chon flag false trong luc deploy. |
| 10 | beam R3 | Ping rong bao gia | **DONG** | §6.6:170-171: active_queues + gioi han ping + heartbeat WS cross-check. |
| 11 | beam R4 | Orphan webhooks/screener | **DONG** | §6.1:120-121; B9 consumer. |

## Objections

### O1 (moderate) - Inventory script ngoai claim; AC1 beat khong bat task dangling

- `scripts/queue_task_inventory.py` (§6.1:110) khong nam trong SCOPE (§3:40-56) va khong nam trong claim CAS (`origin/vnsc-claims` chi co `packages/core/backend/src/**` + docs). Pre-commit worktree-check se chan file nay. Chuyen vao `src/vninvest_core/management/commands/queue_task_inventory.py` (trong claim) hoac coordinator mo rong claim.
- AC1 beat check (§6.1:117, AC1:183) chi doi "queue xac dinh qua TASK_ROUTES hoac options.queue", khong doi task name ton tai. That te co 3 beat entry tro task khong ton tai:
  - `vninvest_core/settings.py:575` `advisory.tasks.probe_deployments_health` vs task that `advisory.probe_deployments_health` (`advisory/tasks.py:297-298`).
  - `settings.py:582` `advisory.tasks.purge_ai_traces` vs `advisory.purge_ai_traces` (`advisory/tasks.py:262-263`).
  - `settings.py:589` `advisory.tasks.purge_ai_audit_logs` vs `advisory.purge_ai_audit_logs` (`advisory/tasks.py:275-276`).
  Ca 3 co `options.queue` nen AC1 hien tai PASS du beat dispatch se `NotRegistered`.
- `TASK_ROUTES` cung co 2 pattern chet cung ten: `queue_policy.py:40,42` `advisory.tasks.probe_deployments_health`, `advisory.tasks.purge_ai_traces`. AC1 "route khop >=1 task" se bat, nhung plan narrative (§6.1:118) chi neu enrich/manual.
- Dem "15 beat entry" (§5:88, §6.1:119) khong khop dem doc lap: 14 beat entry co task khong route va khong `queue=`; 13 trong do DA co `options.queue` (chi `daily-db-backup-2am` thieu). Nen sua so va chi gan entry thieu.
- `scripts`/AST: `103` task AST vs `105` text - chenh lech la 2 dong COMMENT chua chuoi `@shared_task`: `vninvest_core/asgi.py:20` va `user_workspace/tasks.py:386`; khong phai task that.

### O2 (major) - Self-guard re-enqueue khong giam ap luc, co the chiem prefetch slot; gap enqueue bo qua rollback flag

- §6.4:147: task bulk tu goi `self.apply_async(countdown=backoff, kwargs=...)`. Celery giu task ETA/countdown trong worker (timer + prefetch) toi khi due; message vua consume lai vua publish vao cung queue nen depth khong giam, trong khi prefetch slot bi chiem. Voi `core-worker` concurrency 2, vai task deferred co the lam worker ngung nhan message - nguoc muc tieu backpressure. Beat task da co beat dispatch lai o chu ky sau, nen self re-enqueue la khong can; neu can delayed retry thi dung ledger/queue delayed rieng.
- AC3 `test_bulk_task_self_guard_defers` (§7:185) chi kiem `apply_async` duoc goi, khong kiem depth khong tang / worker khong bi chan.
- §6.3:139 enqueue gap bang `celery_app.send_task(..., queue=...)`: neu queue hardcode `realtime_catchup` thi rollback `QUEUE_ROUTING_SPLIT_ENABLED=false` (map gap -> `realtime_stream`, §6.7:176) khong ap cho duong enqueue that. Bo `queue=` de router quyet dinh, hoac resolve qua cung flag.
- Lien quan R6: `service_ops/views/scheduler.py:584` `send_task(task_path, queue=queue)` (§6.2:129 ghi ngoai pham vi) van co the dispatch bulk/warm sang queue cu tu operator run-now.

### O3 (moderate) - Lag van chia cho w=10 thay vi span timestamp; upper-bound khong giu khi mau cach > 60s

- §6.6:165 luu `ts:depth` va §6.6:166 gioi han moi cap <=90s, nhung cong thuc r1 `drain_per_min = (depth_w - depth_now)/w` khong duoc noi la doi sang `(depth_w-depth_now)/((ts_w-ts_now)/60)`. Voi span 15 phut (hop le theo <=90s) ma chia 10 phut, drain bi thoi phong 1.5x => lag bi THAP hon thuc te, khong con upper-bound.
- De nghi: tinh drain theo elapsed thuc tu timestamp; test `test_lag_formula` dung mau lech nhip >60s de khoa.
- Gioi han da khai: ping/active_queues khong phat hien consumer ket khi worker song (§6.6:170) - chap nhan, nhung khong duoc goi la "silent-stall day du".

## Diem dung can giu

- SSOT `QUEUE_DOMAIN_MATRIX` -> routes/map; registry queue + orphan `screener`/`webhooks_queue`/`run_stream_consumer_batch` dung.
- `queue_allowlist.py` + `resolve_task_queue` + AC1 control case (L-V01) va 0 UNCLASSIFIED la co che dung huong.
- Budget snapshot §6.5 dung don vi/refill/day; key state file:line dung.
- Lag co timestamp + `lag_status` tuong minh + sampler heartbeat/alert doc lap.
- GETDEL-style single-flight/dedupe concepts; test 2 enqueue => 1.
- Default `true`, khong flip; rollback flag concept; B9 order §6.7.
- Non-goals khong doi semantics budget/circuit, khong UI moi, khong doi ten queue cu.
- Lessons citation dung file:line.

## Reservations (khong chan)

- **R1 - Allowlist 55 ten**: co che sinh tu dong, nhung noi dung do coder sinh + Owner review (§13:246). Can ghi Owner review la bat buoc trong AC, khong chi "CHUA XAC MINH".
- **R2 - Single-flight per symbol**: task nhan `symbols` list; plan khong noi acquire tung symbol hay all-or-nothing, lock TTL 300 co the het khi catch-up lau, dedupe key khong duoc xoa khi enqueue loi.
- **R3 - Self-guard list chua du**: chi 4 beat bulk; cac beat khac tren `enrichment_*` (reconcile-eod-full-tape-1520, materialize-symbol-snapshot-60s, ingest-price-board-60s) khong co self-guard.
- **R4 - Beat entry moi**: `check-queue-alert-health-5m` (§6.6:172) khong co trong SCOPE/settings bullet (§3:44 chi sample-queue-depths-60s); can them va route ro.
- **R5 - DB PeriodicTask**: xoa `run_stream_consumer_batch`/`enrich_history_bars` khoi map/settings khong tu dong xoa row DB; can lenh reconcile/don row.
- **R6 - Scheduler run-now** (§6.2:129, `scheduler.py:584`) bypass route/guard - da ghi nhan, can theo doi.
- **R7 - `_get_redis_queue_depth` doi int|None**: caller `service_ops/views/broker.py:91` hien `int(... or 0)` nen van am tham 0 khi loi; plan chi noi caller `:1147`.
- **R8 - Inventory static**: AC1 nen doi chieu them `app.tasks` (registered) de khong phan loai task chet/chua import.

## CHUA DO / CHUA CHAY

- Baseline AC7 count/exit tai `c9c704e96`: CHUA DO (can VPS/DB).
- Throughput/lag co so: CHUA DO - dung, khong suy dien.
- `inspect().active_queues()`/ping that: CHUA CHAY.
- Compose passthrough + consumer queue moi: B9 CHUA CHAY.
- Circuit transition history: chi state hien tai + opened_at.
- So LLEN staging 2026-12-20: planner bao (beam do lai); toi khong SSH lai trong phien B3.
- Khong chay test/VPS/network trong phien audit nay.

## Phuong phap & gioi han

- Da mo/doc: `queue_policy.py`, `settings.py` (beat + CACHES), `celery.py`, `entrypoint.sh`, `provider_budget.py`, `vnbroker_provider_health.py`, `dnse_ws_stream.py`, `market_data/tasks.py`, `realtime_prefetch.py`, `data_ingest/tasks.py`, `data_ingest/views.py`, `backfill_service.py`, `promotion_fast_path.py`, management command, `service_ops/tasks.py`, `middleware.py`, scheduler views, Dockerfile, tests queue.
- Da chay script AST doc lap (task/route/beat) va doi chieu text-vs-AST; khong sua worktree.
- Khong doc verdict r2 slot kia truoc khi chot; khong chay test; khong SSH VPS.