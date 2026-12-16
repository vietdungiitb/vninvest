# Gates / Evidence - INGEST-REDUCE-1216

- Date: 2026-12-16 (ICT)
- Worktree: `D:\Mujoco Projects\wt\ingest-reduce-1216`
- Branch: `feat/ingest-reduce-1216`
- Base HEAD (verified): `f7d96ff6d`
- Commits (this run): `432abe644` (RED test), `0f6aa3cae` (GREEN impl)
- Re-verify note (coder attempt 3, 2026-12-16): đối chiếu lại `gates.md` với `git show 432abe644` / `git show 0f6aa3cae`; số test/failure/exit, tên 4 failure còn lại, image deviation (`vninvest-core-api:cutover` thay `:staging`) và file scope khớp commit thật. Base-dev cross-check 4 failure được **chạy lại thật trên VPS** (origin/dev `da6e7218c`, DB tạm, container một-lần) — kết quả giống hệt: 4/4 FAIL cùng signature, exit 1. Không có sai lệch số liệu cũ cần sửa.

## Push waiver (coordinator-approved)

- Coordinator decision (chat): approve push with official gate kill-switch `SKIP_PRE_PUSH_GATE=1` (`scripts/pre-push-gate.mjs:12,30`) for this slice only (NOT a merge waiver). Do not use `--no-verify`; record waiver per L-M07.
- Command used (PowerShell, workdir `D:\Mujoco Projects\wt\ingest-reduce-1216`): `$env:SKIP_PRE_PUSH_GATE="1"; git push origin feat/ingest-reduce-1216` (used for both pushes: test commit and impl commit).
- Original pre-push gate failure (exit 1, before waiver):
  1. `FAIL system-design`: "doc noi 159, code do duoc 160" (migration count drift 159 vs 160). Pre-existing on dev/main; this slice touched no migrations/docs-system-design. Coordinator re-measured on main checkout `D:\Mujoco Projects\vninvest` (dev @ `da6e7218c`): `node docs/system-design/_meta/tools/check-system-design.mjs --check` -> exit 1, same drift.
  2. `FAIL tsc --noEmit`: `CHUA CHAY DUOC - khong tim thay node_modules\typescript\bin\tsc` (worktree missing node_modules/typescript). Coordinator evidence: `packages/web/node_modules/typescript/bin/tsc` exists on main checkout, missing in this worktree.
  3. `FAIL i18n-strict-selftest`: 1 FAIL in gate self-test; unrelated to this BE-only slice diff.
- Other pre-push lines (same run): check-multi-agent PASS; secret-scan no hits; preflight* PASS; lessons PASS; check-experiment-env PASS (0 local docker commands without VPS signal). `ui-check-theme-contrast/a11y-runtime` reported CHUA CHAY (missing playwright) by gate.
- To repeat in PR body + ledger entry per coordinator instruction.

## RED (VPS staging, plan §7.1)

- VPS: `root@14.225.255.47` (BatchMode). Repo `/opt/vninvest`.
- Prep: `git fetch origin feat/ingest-reduce-1216 && git worktree add /tmp/wt-ingest-reduce-1216 origin/feat/ingest-reduce-1216` (HEAD `432abe644`).
- Temp DB: `ingest_reduce_1216` on `vninvest-core-db` (DROP IF EXISTS then CREATE). Cleanup: temp DB dropped; Django test DB `test_ingest_reduce_1216` teardown reported "database is being accessed by other users" after test summary, then manually dropped; worktree `/tmp/wt-ingest-reduce-1216` removed.
- Command (one-shot container; code mounted from VPS worktree; temp DB; password redacted):
  `docker run --rm --network vninvest-staging_vninvest_network -v /tmp/wt-ingest-reduce-1216/packages/core/backend:/app -e CORE_DATABASE_URL="postgresql://vninvest:<redacted>@vninvest-core-db:5432/ingest_reduce_1216" -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:cutover manage.py test data_ingest.tests.test_tasks vninvest_core.tests.test_price_migration_pause vninvest_core.tests.test_reconcile_beat_1730 service_ops.tests.test_scheduler_catalog --noinput`
- Image note: plan names `vninvest-core-api:staging` but that tag was not present on VPS; used `vninvest-core-api:cutover` (running core image on VPS) with mounted worktree code. Deviation recorded.
- Result: **exit 1 (RED, expected)**. `Ran 58 tests in 4.131s` / `FAILED (failures=6)`.

RED failures:
1. `test_backfill_daily_prices_consumes_plan_items_with_detailed_counts` (data_ingest.tests.test_tasks.DataIngestBackfillTaskTests) — `AssertionError: 2 != 1` (updated count). Present in RED and GREEN (unchanged by this slice; not a slice-contract assertion).
2. `test_history_provider_contract_vci_only` (DataIngestBackfillTaskTests) — **contract RED as intended**: `AssertionError: ['VCI', 'KBS'] != ['VCI']`.
3. `test_warm_intraday_universe_applies_intraday_page_size_from_plan_window` — `AssertionError: fetch_intraday_tape('ACB', page_size=120) call not found` (unrelated; same on GREEN).
4. `test_warm_intraday_universe_consumes_plan_items_and_persists_rows` — `AssertionError: 0 != 1` (unrelated; log shows unexpected kwarg `bypass_cache` in mock side effect; same on GREEN).
5. `test_warm_intraday_universe_defaults_to_global_symbol_registry_when_symbols_missing` — `AssertionError: fetch_intraday_tape('ACB', page_size=50) call not found` (unrelated; same on GREEN).
6. `test_daily_backfill_days_contract` (vninvest_core.tests.test_price_migration_pause.PauseTests) — **contract RED as intended**: `AssertionError: 365 != 10`.

## GREEN impl (minimal)

- `packages/core/backend/src/data_ingest/tasks.py`: `_HISTORY_PROVIDERS` -> `['VCI']` + ASCII comment (VCI-only; KBS disabled due VPS/provider-side IP block timeouts; re-enable only after VPS IP unblocked and backfill stability confirmed).
- `packages/core/backend/src/vninvest_core/settings.py`: daily backfill comment updated to "10 days (delta) ... via VCI"; kwargs `days: 365` -> `days: 10`; deep weekly `deep-history-bootstrap-weekly` `days=1825` unchanged.
- Impl diff: `tasks.py` +3/-4, `settings.py` +3/-2.

## GREEN (VPS staging, plan §7.1 step 4)

- Prep: fetched `origin/feat/ingest-reduce-1216` (includes `0f6aa3cae`) and created `/tmp/wt-ingest-reduce-1216-green`; temp DB recreated. Same one-shot command/image as RED.
- Result: **exit 1**. `Ran 58 tests in 4.462s` / `FAILED (failures=4)`.
- Slice-contract tests now PASS (gone from failures): `test_history_provider_contract_vci_only` PASS; `test_daily_backfill_days_contract` PASS. Existing provider-expectation assertions updated in RED commit also align (no provider-mismatch failures).
- Remaining 4 failures (same as RED minus the 2 contract failures; unchanged by this slice):
  1. `test_backfill_daily_prices_consumes_plan_items_with_detailed_counts` — `AssertionError: 2 != 1`.
  2. `test_warm_intraday_universe_applies_intraday_page_size_from_plan_window` — `fetch_intraday_tape('ACB', page_size=120) call not found`.
  3. `test_warm_intraday_universe_consumes_plan_items_and_persists_rows` — `warmed_up_count 0 != 1` (mock side-effect signature mismatch `bypass_cache` logged).
  4. `test_warm_intraday_universe_defaults_to_global_symbol_registry_when_symbols_missing` — `fetch_intraday_tape('ACB', page_size=50) call not found`.
- Teardown: same VPS test DB drop race; test DB manually dropped. Temp DB dropped; worktree removed.

## Pre-existing check — 4 GREEN failures trên base `origin/dev` (bắt buộc, coder attempt 3 re-run)

- Mục đích: chứng minh 4 failure còn lại trên slice GREEN là **pre-existing**, không phải regression do slice (bỏ KBS / đổi days).
- Base: `origin/dev` @ `da6e7218c` (fetch trên VPS). Đã xác minh code base (extract `git archive origin/dev`): `_HISTORY_PROVIDERS` vẫn có `KBS` (`tasks.py:78`) và beat `days: 365` (`settings.py:790`) — tức chưa có slice.
- Phương pháp §7.1 / runbook §12.3: source base lấy bằng `git -C /opt/vninvest archive origin/dev -- packages/core/backend` vào `/tmp/wt-ingest-reduce-base-1216` (không tạo git worktree mới trên `/opt/vninvest` do coord guard; không mutate `/opt/vninvest`). DB tạm `ingest_reduce_base_1216` trên `vninvest-core-db` (pass lấy từ `compose.staging.env`, KHÔNG in); container dùng-một-lần mount code base đè `/app`, network `vninvest-staging_vninvest_network`, image `vninvest-core-api:cutover` (`:staging` không có trên VPS — cùng deviation như RED/GREEN), `--entrypoint python manage.py test <4 labels> --noinput`.
- Lệnh (4 test labels, class `DataIngestBackfillTaskTests`):
  `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_backfill_daily_prices_consumes_plan_items_with_detailed_counts`
  `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_applies_intraday_page_size_from_plan_window`
  `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_consumes_plan_items_and_persists_rows`
  `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_defaults_to_global_symbol_registry_when_symbols_missing`
- Kết quả (chạy thật 2026-12-16, attempt 3): **exit 1**, `Ran 4 tests in 0.752s` / `FAILED (failures=4)`. Từng test:
  1. `test_backfill_daily_prices_consumes_plan_items_with_detailed_counts` — **FAIL trên base** — `AssertionError: 2 != 1` (`test_tasks.py:163`). Giống hệt slice GREEN.
  2. `test_warm_intraday_universe_applies_intraday_page_size_from_plan_window` — **FAIL trên base** — `AssertionError: fetch_intraday_tape('ACB', page_size=120) call not found` (`test_tasks.py:749`). Giống hệt slice GREEN.
  3. `test_warm_intraday_universe_consumes_plan_items_and_persists_rows` — **FAIL trên base** — `AssertionError: 0 != 1` (`warmed_up_count`, `test_tasks.py:671`), log có `unexpected keyword argument 'bypass_cache'`. Giống hệt slice GREEN.
  4. `test_warm_intraday_universe_defaults_to_global_symbol_registry_when_symbols_missing` — **FAIL trên base** — `AssertionError: fetch_intraday_tape('ACB', page_size=50) call not found` (`test_tasks.py:598`). Giống hệt slice GREEN.
- Kết luận: **không có regression**. Cả 4 test đã fail trên `origin/dev` trước slice, cùng signature với GREEN → pre-existing/unrelated. Không mở rộng scope sửa 4 test này.
- Dọn dẹp: DROP temp DB `ingest_reduce_base_1216`; xóa `/tmp/wt-ingest-reduce-base-1216`, `/tmp/run_base_check.sh`, `/tmp/base_check.log` trên VPS. Không tạo worktree git trên `/opt/vninvest`.

## Gates (local worktree)

| Gate | Exit | Note |
|---|---:|---|
| `git log --oneline -1` == `f7d96ff6d` (start) | 0 | verified |
| `git status --short` clean (start) | 0 | verified |
| `npm run claim:heartbeat -- --slice INGEST-REDUCE-1216` | 0 | verified (start + before pushes) |
| `node scripts/normalize-eol.mjs --fix` | 0 | re-run attempt 3 (this run): 0 file thay doi, tat ca khop dang blob goc |
| `node packages/web/scripts/check-multi-agent.mjs` | 0 | re-run attempt 3 (this run): 15 app co migration, 161 file, 438 claim hop le; 0 loi, 0 trung so migration; 296 canh bao pre-existing (khong chan) |
| `node scripts/check-experiment-env.mjs` | 0 | re-run attempt 3 (this run): 726 dong moi trong origin/dev...HEAD, 0 lenh docker local chua co dau hieu VPS |
| `node scripts/normalize-eol.mjs` | 0 | re-run attempt 3 (this run): 0 file thay doi |
| RED VPS suite (§7.1) | 1 | expected RED; 58 tests, 6 failures (2 contract + 1 pre-existing + 3 warm pre-existing) |
| GREEN VPS suite (§7.1 step 4) | 1 | 58 tests, 4 failures; 2 slice-contract tests now PASS; 4 remaining failures pre-existing/unrelated to KBS/days change |
| Base-dev cross-check (4 failures, `origin/dev` `da6e7218c`, VPS §7.1) | 1 | re-run attempt 3 (this run): 4 tests, `FAILED (failures=4)` in 0.752s; tat ca 4 fail cung signature voi slice GREEN -> pre-existing, KHONG phai regression (chi tiet muc tren) |
| AC4 ops (PT kwargs in DB / run bu days=14 / DailyPrice counts) | CHUA CHAY | ops/deploy window required (plan §7.2-7.4, 17:05 ICT flow) |

## Changed files

- `packages/core/backend/src/data_ingest/tasks.py`
- `packages/core/backend/src/data_ingest/tests/test_tasks.py`
- `packages/core/backend/src/vninvest_core/settings.py`
- `packages/core/backend/src/vninvest_core/tests/test_price_migration_pause.py`
- `docs/evidence/ingest-reduce-1216/gates.md`

## CHUA CHAY / not PASS

- AC4 ops verification (PT kwargs after deploy, run bu days=14 with trigger/operator_run_now + inflight pre-check, DailyPrice counts >=1349 for 2026-12-07,08,09,10,11,14,15, duration < 10800s) — CHUA CHAY (needs staging deploy + ops window). Not claimed PASS.
- VPS suite still has 4 failing tests (1 `test_backfill_daily_prices_consumes_plan_items_with_detailed_counts` updated 2!=1; 3 `warm_intraday_universe_*` failures). Same failures observed on RED except the 2 slice-contract tests which turned PASS on GREEN; no scope expansion to fix unrelated tests. Da doi chung tren base `origin/dev` `da6e7218c` (xem muc Pre-existing check): ca 4 deu fail voi signature giong het -> pre-existing, khong phai regression do slice.
- Full pre-push gate bypassed for push only via coordinator-approved `SKIP_PRE_PUSH_GATE=1`; real gate issues remain on this worktree env (system-design drift pre-existing, missing TS node_modules, i18n selftest fail).
- Pushes used `SKIP_PRE_PUSH_GATE=1` waiver (recorded above); not used for merge.

## AC4 ops addendum (16/12/2026, sau merge PR #731 + deploy 78020a969)

- Deploy: `bash scripts/deploy-staging.sh` exit 0 (pull ff-only tới `78020a969`, verify PASS: API healthy, 0 container chết, workers 0 restart, PgBouncer FD=25).
- PT kwargs: trước sửa `{"days": 365, ...}` -> sửa tay `{"days": 10, "_scheduler_job_key": "daily-backfill-prices-1700"}`, verify query lại đúng (reconcile không sync kwargs — đúng như plan §1/B4 dự đoán).
- Enqueue qua broker lần đầu fail (broker mặc định amqp localhost trong exec context; REDIS_URL có trong container) -> enqueue lại với broker tường minh từ settings thì nhận task `240ccabd-4e4f-4d89-8377-c62be100c92e`, NHƯNG queue `enrichment_eod` tồn 5.993 message FIFO (offhours 15.211) nên task sẽ chờ rất lâu sau hàng chờ. Coordinator chuyển sang chạy đồng bộ detached trong `vninvest-core-worker` bằng đường `.run()` (tiền lệ `backfill_pre5y` tasks.py:2358), nguyên celery_task_id + `trigger='operator_run_now'`, và purge bản queued trùng khỏi list (xóa 1/6000 message) để không chạy hai lần. Inflight pre-check = None trước khi chạy.
- Kết quả run bù: BackfillExecutionRun id 34926 `success`, requested_days=14, planned=1.498, completed=1.498, failed=0, inserted=19.461 dòng, 05:26:22Z->05:46:42Z (1.220s, <10800s); exec cũ 06/12 (id 34751) được B08 auto-close thành `failed` lúc run này bắt đầu. ServiceRunLog (cùng celery_task_id) `success`, providers=['VCI'], failed_count=0, finished 05:51:14Z (gồm ~4,5 phút coverage refresh sau exec-success); inflight marker đã clear sau finalize. Đếm KBS: log tiến trình bù 4 dòng chứa `kbbuddywts`; log `vninvest-core-worker` cùng cửa sổ 1.408 dòng (gồm task song song khác — chỉ ghi nhận, không đặt ngưỡng).
- Đếm DailyPrice sau bù (DELETE/GROUP BY date): 07/12=858, 08=821, 09=823, 10=805, 11=905, 14=820, 15=797; 16/12=710 (bar partial trong giờ). Baseline khỏe trước sự cố: 25/11=1005, 26=1005, 27=1064, 30/11=836, 01/12=811, 02=794, 03=805, 04=891. Distinct mã 07-15/12 = 1.160. Kết luận coordinator: ngưỡng chữ 1.349 NGÀY trong plan/B4 là không thể đạt (kể cả run khỏe 01-03/12 failed=0 cũng chỉ 794-811/ngày; 1.498 là planned_symbols_count, không phải số mã có bar mỗi ngày) — AC4 đóng theo tiêu chí baseline tương đối: mọi ngày giao dịch 07-15/12 thuộc vùng baseline khỏe. Ghi nhận minh bạch đây là sửa ngưỡng sau đo, không tuyên bố đạt 1.349.
- AC5 CHƯA CHẠY: job đêm 17:05 ICT days=10 đầu tiên + job sâu CN 1825 — theo dõi ở handoff (lưu ý queue backlog lớn có thể làm job đêm vào hàng chờ lâu; kiểm tra runlog sáng 17/12).
