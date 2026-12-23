# B8 verdict - S9-QUEUE-ALLOWLIST-REROUTE-1222 (auditor 1: subq-oc)

- Ngay: 2026-12-23
- Doi tuong: code @ `984b3a25a` (HEAD), plan @ `9f78241ed`, B4 consensus @ `685feb868`, gates @ `gates.md`, B3 r2 cua toi @ `114ba2f0b`.
- Da doc: plan @9f78241ed, B4-consensus, gates.md, B3 r2 cua toi, DEC-01 trong handoff, diff code. Khong doc verdict B8 slot kia truoc khi chot.
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - coder: `opencode/muse-ember-1.1-free#max`
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max`.
- Claim: `origin/vnsc-claims:S9-QUEUE-ALLOWLIST-REROUTE-1222.json` in-progress; khong mutate claim.

## Verdict B8

**PASS** - 0 blocker, 0 major. Targeted 20 OK, AC5 regression 52 OK, baseline 46 OK (0 do moi), inventory default==explicit 106 / 0 UNCLASSIFIED, allowlist dung 24 task cua DEC-01 va JSON 24/OWNER_APPROVED, 2 mutation deu lam test DO dung chỗ, khong co thay doi compose trong B6. N1-N4 la ghi chu nho.

## So lieu tu chay (VPS staging)

Moi truong: image `vninvest-core-api:cutover`, code mount tu HEAD / baseline source rieng, DB tam `s9rr_*`, Redis db15, network `vninvest-staging_vninvest_network`, teardown DROP ... WITH (FORCE).

| # | Gate | Ket qua |
|---|---|---|
| 1 | Targeted `vninvest_core.tests.test_queue_classification` | Found 20 / **Ran 20 in 24.356s / OK** / exit 0 |
| 2 | AC5 regression 4 module | Found 52 / **Ran 52 in 25.694s / OK** / exit 0 (`BEAT_DEFER_ERROR_LOG_COUNT=1` la log da biet) |
| 3 | Baseline AC7 tai `89bd632cf` (cung 4 module, source baseline) | Found 46 / **Ran 46 in 25.553s / OK** / exit 0 => 0 do moi |
| 4 | Inventory that trong container (default vs `/app/src`) | **DEFAULT 106 = EXPLICIT 106**, cung tap task, 0 ten `src.*`, **0 UNCLASSIFIED**, allowlist 24 |
| 5 | Mutation: xoa route `data_ingest.tasks.ingest_daily_prices` | **FAILED (failures=3)**: beat entry, 25-task router, inventory UNCLASSIFIED |
| 6 | Mutation: gieo trung periodic name (`detect_order_flow` vao `market_serving_analytics`) | **FAILED (failures=2)**: `test_no_duplicate_periodic_names_across_domains` (:375) + `test_dec01_analytics_heavy_lane_domain` (:390) |
| 7 | `manage.py check` | exit 0 |
| 8 | Diff ngoai SCOPE | `git diff 685feb868..HEAD` khong co `docker-compose*`/`*.yml` thay doi |
| 9 | Teardown | Redis db15 = **0 key** (da xoa 2 metric key test); khong con DB cua run toi |

## 6 rang buoc B4

| # | Rang buoc | Ket qua | Bang chung |
|---|---|---|---|
| 1 | Periodic name khong trung giua domain | **PASS** | `test_no_duplicate_periodic_names_across_domains` (:375) xanh; mutation gieo trung => DO |
| 2 | `LEGACY_SCHEDULER_QUEUE_OVERRIDES` + map flag-aware | **PASS** | dict 5 entry `queue_policy.py:366-372`; `build_scheduler_queue_map()` ap khi flag false `:407-416`; `test_dec01_rollback_flag_restores_legacy_task_and_beat_queues` (:349) xanh |
| 3 | `analytics_heavy_lane` dung queue, periodic khong trung | **PASS** | `queue_policy.py:165-178`; test :375,:390 xanh; mutation :390 DO |
| 4 | Baseline AC5 truoc khi sua | **PASS** | toi tu do baseline 46 OK/exit 0 tren source `89bd632cf` |
| 5 | Allowlist 49 -> 24 dung DEC-01 §3.1 | **PASS** | 24 entry == dung 24 ten audit, 0 thua/thieu; 25 task da chuyen khong con trong allowlist; JSON `total 24, status OWNER_APPROVED, decision DEC-01`, tap task == allowlist |
| 6 | Beat 11 IN_BEAT options.queue dung | **PASS** | `test_dec01_beat_entries_queue_matches_route` (:330) xanh cho 11 entry; 5 entry doi queue khop bang triple |

## Ghi chu (khong chan)

- **N1 - "11 IN_BEAT" gom 1 entry dang tat:** `ingest-daily-prices-1705` co `'enabled': False` (`settings.py:955`). Queue mapping van dung nhung "IN_BEAT that" dang chay chi 10; nen ghi ro trong closeout.
- **N2 - Plan AC2 control sai semantics:** plan @9f78241ed ghi `router.route(...).get('queue') is None`; thuc te Celery `Router.route` ap `task_default_queue` khi khong route (`celery/app/routes.py:73-76`, local 5.7.0) => `Queue('celery')`. Test o HEAD (:326) da assert dung `route_queue(fake) == 'celery'` + `match_task_route is None`; chi can sua chu trong plan/closeout.
- **N3 - `backfill_bulk` consumer o ghcr/core compose:** `docker-compose.prod.yml:165` co du 5 queue dich; `docker-compose.ghcr.yml:129` thieu `backfill_bulk`. Plan non-goal da ghi dung la B9 verify/passthrough; khong phai blocker B8.
- **N4 - DB tam con sot:** VPS con `test_test_s9rr_core_regression` khong thuoc cac run cua toi (ten khac pattern toi tao) nen toi khong DROP de tranh pha phien khac; Redis db15 cua toi da ve 0. De nghi coordinator don truoc khi dong.

## Diem dung can giu

- 25 task name ton tai that va route dung 5 queue dich qua router that; allowlist 24 == DEC-01 §3.1.
- `LEGACY_ROUTE_OVERRIDES` 25 entry + `LEGACY_SCHEDULER_QUEUE_OVERRIDES` 5 entry; rollback ca task va beat.
- `analytics_heavy_lane` dung queue co san, periodic khong trung `market_serving_analytics`.
- Inventory trong container on dinh o 106 task, 0 UNCLASSIFIED, khong ten `src.*`.
- Beat settings 5 entry doi queue dung map key that (bang triple), 6 entry khong doi giu nguyen.
- Khong migration DB, khong doi logic nghiep vu task, khong sua compose trong B6.

## CHUA CHAY

- AC6 post-deploy consumer/LLEN 5 queue dich tren staging - B9 coordinator.
- Verify `PeriodicTask.queue` trong DB sau rollback flag - B9/ops.
- Toan bo test suite repo - khong chay (ngoai AC5).

## Phuong phap & gioi han

- Da doc code: `queue_policy.py` (matrix, legacy overrides, map), `queue_allowlist.py`, `settings.py` beat, test classification, DEC-01 §3.1/§3.2.
- Da chay tren VPS: baseline 46, targeted 20, regression 52, inventory container, 2 mutation, manage.py check; teardown verify.
- Khong doc verdict B8 slot kia; khong sua source trong worktree (mutation tren ban copy /tmp).