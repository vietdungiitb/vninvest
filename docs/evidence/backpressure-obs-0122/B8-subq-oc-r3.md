# B8 r3 verdict - BACKPRESSURE-OBS-0122 (auditor 1: subq-oc)

- Ngay: 2026-12-22
- Doi tuong: code @ `fb1b3d4a0` (HEAD worktree), fix N1 @ `a94022b9a`; pham vi hep diff `596ee61a3..a94022b9a`.
  Chi danh gia phan N1/R2/R3 cua r2; khong mo lai O1-O7.
- Da doc: `B8-subq-oc-r2.md` (muc N1, R2, R3, R1, R4, R5), diff `596ee61a3..a94022b9a`,
  source `settings.py`, `queue_policy.py`, `queue_allowlist.py`, `service_ops/tasks.py`,
  `vninvest_core/celery.py`, `beat_reconcile.py`.
  **Khong doc `B8-beam-r3.md` truoc khi chot verdict** (theo brief).
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - coder: `opencode-go/iceman-contributor-free` (none-available)
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max` (coder none-available).
- Heartbeat: thu `coord_heartbeat(slice=BACKPRESSURE-OBS-0122)` -> `NOT_FOUND` (khong thay claim
  active; `coord_list_active(remote)` = 0 claim). Claim JSON tren `origin/vnsc-claims` van
  `in-progress` (heartbeat cu `2026-12-22T02:04:53Z`). Khong mutate claim.

## Verdict r3

**PASS** cho pham vi hep diff `596ee61a3..a94022b9a`: N1 dong; R2 dong; R3 dong phan settings+logic;
khong hoi quy route ngoai pham vi. 0 blocker, 0 major trong pham vi.

## So lieu tu chay (VPS staging, doc lap)

Moi truong: image `vninvest-core-api:cutover`, src mount tu HEAD `fb1b3d4a0`,
DB tam `b8r3_subqoc_verify` (+ Django test DB `test_b8r3_subqoc_verify`), Redis db14,
network `vninvest-staging_vninvest_network`; teardown `DROP ... WITH (FORCE)` + `FLUSHDB`.

| # | Gate | Ket qua | Exit |
|---|---|---|---|
| 1 | Beat config that trong container (8 assert) | 8/8 `OK`, `beat_total=55` | 0 |
| 2 | Targeted `test_queue_classification` + `test_queue_observability` | Found 39 / **Ran 39 in 27.828s / OK** | 0 |
| 3 | `test_queue_recovery_slice_d` (file test bi sua boi fix) | Found 5 / **Ran 5 in 0.747s / OK** | 0 |
| 4 | Mutation: sampler `options.queue` -> `celery` (ban copy) | **FAIL** `test_sampler_and_health_beat_on_realtime_scheduler_with_expiry` (`AssertionError: 'celery' != 'realtime_scheduler'`) | 1 |
| 5 | Teardown | Khong con DB `b8r3*`; Redis db14 = **0 key**; `mut_src` da xoa | - |

Beat config doc that trong container:

```text
beat_total=55
sample-queue-depths-60s: task=service_ops.sample_queue_depths queue='realtime_scheduler' expire=55 sched_map='realtime_scheduler'
check-queue-alert-health-5m: task=service_ops.check_queue_alert_health queue='realtime_scheduler' expire=240 sched_map='realtime_scheduler'
warm-intraday-realtime-5m: task=data_ingest.tasks.warm_intraday_universe queue='realtime_catchup' expire=600 sched_map='realtime_catchup'
match_task_route(sample_queue_depths)=realtime_scheduler
match_task_route(check_queue_alert_health)=realtime_scheduler
match_task_route(warm_intraday_universe)=realtime_catchup
OK warm beat queue == task route
```

`BEAT_DEFER_ERROR_LOG_COUNT=1` trong targeted (R5 da biet: celery.beat ERROR khi
BackpressureBeatScheduler raise Ignore - khong phai loi im lang).

## Doi chieu con so 35

Toi do **39** o HEAD. Dem `def test_` tren revision truoc fix `7ceb66389`:
classification 12 + observability 23 = **35**; HEAD: 14 + 25 = 39. Chenh 4 = 2 test moi o
classification (`test_sampler_and_health_beat_on_realtime_scheduler_with_expiry`,
`test_warm_beat_queue_matches_task_route`) + 2 test moi o observability
(`test_stall_ignored_below_min_depth`, `test_queue_obs_disabled_noops_sampler_and_health`).
Khong doc verdict cua slot kia de doi chieu.

## N1 / R2 / R3 - bang chung tung muc

- **N1 (major) DONG**: `settings.py:757-768` - sampler queue `realtime_scheduler` + `expire_seconds: 55`;
  health `realtime_scheduler` + `expire_seconds: 240`. Beat doc that trong container khop ca 4 gia tri.
  `match_task_route()` 2 task = `realtime_scheduler` (`queue_policy.py:104-114`). Mutation doi queue
  ve `celery` lam test do dung 1 test, khong lan.
- **R2 DONG**: `queue_policy.py:143-148` warm periodic o `realtime_catchup_lane`; `settings.py:852`
  warm beat options default `realtime_catchup`. Beat warm queue == route == `realtime_catchup`.
- **R3 DONG (settings+logic)**: `settings.py:579-580` `QUEUE_STALL_MIN_DEPTH` (default 10),
  `QUEUE_OBS_ENABLED` (default true); `service_ops/tasks.py:1488-1492, 1517-1521` early-return
  disabled cho sampler/health; `:1563-1576` `stall_min_depth` nam trong dieu kien stall.
  2 test tuong ung chay OK trong 39.
- **Allowlist sync**: `DEFAULT_QUEUE_ALLOWLIST` = **49** entry; evidence JSON `total=49`,
  11 nhom, `status=OWNER_APPROVAL_PENDING` (R1 van mo).
- **Expire co hieu luc that qua duong production** (da truy): `entrypoint.sh:76` beat chay
  `DatabaseScheduler` -> `beat_reconcile.py:225-237` dong bo `expire_seconds` vao
  `PeriodicTask.expire_seconds` -> django-celery-beat 2.9 `schedulers.py:85-86` map
  `expires_` -> `options['expires']` (Celery 5.7 `as_task_v2` nhan `expires`). Rieng
  `Scheduler` kieu Persistent (doc thang settings) thi `expire_seconds` khong phai option
  cua Celery; staging/production di qua `DatabaseScheduler` nen OK.

## Khong hoi quy route cu

So `TASK_ROUTES` truoc/sau fix (`596ee61a3` vs `a94022b9a`): 55 -> 57; **them dung 2**
route `service_ops.sample_queue_depths` / `service_ops.check_queue_alert_health`;
**0 route bi xoa**; chi 1 route doi: `data_ingest.tasks.warm_intraday_universe`
`realtime_prefetch` -> `realtime_catchup` (dung pham vi R2).
`SCHEDULER_QUEUE_MAP` 42 -> 44; them dung 2 periodic sampler/health; 0 xoa; chi warm doi
`realtime_prefetch` -> `realtime_catchup`. Khong nhom task nao khac doi route.

## Reservations giu nguyen (ngoai pham vi hep - khong chan verdict nay)

- **R1**: Owner approval allowlist - CHUA XAC MINH (`OWNER_APPROVAL_PENDING`).
- **R4**: AC8 compose/consumer B9 - CHUA CHAY.
- **R5**: `BEAT_DEFER_ERROR_LOG_COUNT=1` - he qua da biet cua cach bo publish bang Ignore.

## CHUA DO / CHUA CHAY

- Owner approval allowlist: CHUA XAC MINH.
- AC8 post-deploy (B9 compose): CHUA CHAY.
- Throughput/lag live, ping/active_queues that, circuit history: CHUA DO (nhu plan §13).

## Phuong phap & gioi han

- Chi doc + chay kiem chung; **khong sua source** trong worktree. Mutation chay tren ban copy
  `/tmp/b8r3_subqoc/mut_src` (da xoa sau khi chay).
- Targeted + slice_d chay tren DB tam rieng va Redis db14; khong dong staging/production.
- Khong doc `B8-beam-r3.md` truoc khi chot verdict (theo brief).