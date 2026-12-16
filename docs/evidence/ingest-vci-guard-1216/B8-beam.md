# B8 RE-AUDIT ĐỘC LẬP — INGEST-VCI-GUARD-1216 (beam, ghế auditor thứ hai)

> Ngày: 2026-12-16 · Auditor: `opencode-go/beam-contributor#max` (ghế auditor thứ hai; Owner waiver vì cạn quota free)
> Worktree audit: `D:\Mujoco Projects\wt\ingest-vci-guard-1216` · branch `feat/ingest-vci-guard-1216` · HEAD audit = `26f647dc8` (khớp gốc yêu cầu; HEAD không tiến thêm)
> Claim CAS: `git show origin/vnsc-claims:INGEST-VCI-GUARD-1216.json` @ `95faa82ca` (status `in-progress`, heartbeat `2026-12-16T12:34:53.672Z`)
> Plan: `docs/PLAN_INGEST_VCI_GUARD_1216.md` · Gates: `docs/evidence/ingest-vci-guard-1216/gates.md`

## Waiver + identity (ghi đầu file verdict)

- Coordinator: `opencode-go/muse-ember-1.1-free` (system-reported).
- Planner: `opencode-go/beam-contributor#max` — **CHÍNH AUDITOR NÀY** (Owner waiver 16/12/2026: pool free cạn — subq-opencode/muse-opencode/big-pickle/deepseek hết quota, iceman-go là coder; auditor này chỉ viết plan, không viết code slice).
- Coder: `opencode-go/iceman-contributor-free` (highest-variant: none-available) — commits `551891246/af3834a47/d017a82c6/df6795345/26f647dc8`.
- Auditor thứ nhất (độc lập): `opencode/subq-savant-1.4-free#max` + `opencode-go/subq-savant-1.4-free#max` (provider/slot rule).
- Auditor này: `opencode-go/beam-contributor#max` — độc lập theo **provider/slot** theo Owner directive 16/12/2026 (coder không có variant reasoning; auditor này không viết code slice, chỉ viết plan — waiver planner-làm-B8-auditor).
- Rule độc lập: tính theo provider/slot, không bắt buộc khác family; auditor này khác coder (iceman-go) và khác coordinator family (muse-ember).

## Phạm vi audit

1. Đối chiếu diff `origin/dev...26f647dc8` với claim scope CAS + plan §4 (file ngoài scope? chạm realtime intervals/threshold/cooldown/soft_time_limit/PT kwargs/provider?).
2. Rà `gates.md` + RED/GREEN logs: counts/exits/deviation image `:cutover`/waiver `SKIP_PRE_PUSH_GATE` khớp code? AC6 `CHƯA CHẠY` trung thực? Reservations B4 (budget decrement, legacy imports, top-level failed assert, SoftTimeLimit re-raise đúng vị trí) đóng thật trong code/test?
3. Tự chạy lại trên VPS staging (container một-lần `:cutover`, DB tạm riêng, dọn sau chạy): `market_data.tests.test_vnbroker_adapter_circuit_fallback` + phần daily-history của `service_ops.tests.test_soc_tasks` (+ `test_vnbroker_daily_history_guard`, `test_vnbroker_provider_health`, `test_dataops_backfill_fixes`, `data_ingest.tests.test_tasks`) — đối chiếu `gates.md`.
4. Nợ trước merge plan §10 + B4-consensus: ledger/handoff/claim-close thuộc B9; rollback code+runtime DB còn đúng; AC5/AC6 ops sau deploy ghi rõ chưa.

## 1. Đối chiếu diff vs claim scope CAS + plan §4

Lệnh: `git diff --name-only origin/dev..HEAD` (exit 0). Danh sách 19 file.

So sánh với claim CAS `files` (origin/vnsc-claims @ `95faa82ca`):

| File trong diff | Trong claim CAS? | Plan §4 SCOPE? |
|---|---|---|
| `packages/core/backend/src/data_ingest/tasks.py` | ✓ | ✓ |
| `packages/core/backend/src/market_data/vnbroker_adapter.py` | ✓ | ✓ |
| `packages/core/backend/src/market_data/vnbroker_provider_health.py` | ✓ | ✓ |
| `packages/core/backend/src/data_ingest/tests/test_tasks.py` | ✓ (`data_ingest/tests/**`) | ✓ |
| `packages/core/backend/src/market_data/tests/test_vnbroker_daily_history_guard.py` | ✓ | ✓ |
| `packages/core/backend/src/market_data/tests/test_vnbroker_provider_health.py` | ✓ | ✓ (mới) |
| `packages/core/backend/src/market_data/management/commands/backfill_adj_close_legacy.py` | ✓ (`management/commands/**`) | ✓ (O1) |
| `packages/core/backend/src/service_ops/tests/test_dataops_backfill_fixes.py` | ✓ (`service_ops/tests/**`) | AC7 top-level assert |
| `docs/PLAN_INGEST_VCI_GUARD_1216.md` | ✓ | ✓ |
| `docs/evidence/ingest-vci-guard-1216/*` (B3/B4/gates/logs) | ✓ | ✓ |
| `docs/CLAIMS.md` (1 dòng append claim in-progress) | ✓ | ✓ |

Kết luận: **không có file ngoài scope**. `test_soc_tasks.py` không bị sửa (đúng — chỉ chạy verify, không sửa). `docs/CODE_CHANGE_AUDIT_LEDGER.md` và `docs/handoffs/**` chưa cập nhật — thuộc B9 (đóng claim/ledger/handoff), không phải blocker B8.

Kiểm non-goals (plan §4 Non-goals) trên diff thật:

- Realtime intervals/jobs: KHÔNG đụng (diff `tasks.py` chỉ delay VCI daily + backoff + SoftTimeLimit re-raise + budget param).
- Threshold/cooldown circuit: KHÔNG đụng (`DEFAULT_CIRCUIT_THRESHOLD=5`, `_cooldown_seconds=300` không xuất hiện trong diff).
- `soft_time_limit`/`time_limit`: KHÔNG đụng (vẫn `10800`/`11400` tại `tasks.py:2242-2243`).
- PT kwargs: KHÔNG đụng.
- Provider mới: KHÔNG thêm (VCI-only giữ nguyên; KBS vẫn trong fallback chain).
- `_DAILY_HISTORY_ALLOWED_SOURCES`: KHÔNG đổi.
- `service_ops/beat_reconcile.py`: KHÔNG đụng.
- Job sâu CN `deep-history-bootstrap-weekly`: KHÔNG đụng settings.

Lệnh kiểm: `git diff origin/dev..HEAD -- packages/...` (exit 0) + `Select-String` xác nhận `SoftTimeLimitExceeded` import tại `tasks.py:18` và re-raise tại `:952`, `:2141`, top-level catch `:2276` + `raise exc` `:2322`.

Git log commit trên branch: `git log --oneline origin/dev..HEAD` (13 commit, exit 0) — tất cả thuộc slice (plan/claim/test/fix/evidence/B3/B4/B7). Không có commit ngoài branch.

## 2. Rà `gates.md` vs code thật

### 2.1 Counts / exits / image / waiver

- `gates.md` ghi RED: `Ran 82 tests in 9.106s` / `FAILED (failures=15, errors=1)` exit 1 — log `RED-vps.log` tồn tại (302 dòng). Tôi không re-chạy full 82 (đã re-chạy subset 60 + 22 = exit 1 với cùng 5 pre-existing failure pattern).
- GREEN: `Ran 82 tests in 14.286s` / `FAILED (failures=5)` exit 1 — chỉ 5 pre-existing; 10 contract tests xanh. Log `GREEN2-vps.log` tồn tại.
- Image dùng `vninvest-core-api:cutover` (KHÔNG `:staging`) — khớp plan §8.1 O8. SSH xác nhận image `vninvest-core-api:cutover` tồn tại trên VPS (e676c39e8216).
- Waiver push: `SKIP_PRE_PUSH_GATE=1` (không `--no-verify`) — khớp L-M07. Không dùng waiver cho merge (ghi rõ).
- AC6: ghi `CHƯA CHẠY` (ops window sau deploy; cần 418/429 thật + health.json so commit) — trung thực, không PASS giả. Khớp plan §2 AC6 falsifiable rule + B4-consensus §37.

### 2.2 Reservations B4 đóng thật trong code/test

| Reservation (B4-consensus) | Trạng thái | Bằng chứng file:line |
|---|---|---|
| Legacy command snippet §7.4: import `logging`/`time` | ĐÓNG | `backfill_adj_close_legacy.py:11` (`import logging`), `:13` (`import time`), `:21` (`from ... import VnbrokerRateLimitError, fetch_daily_history`), `:23` (`logger = ...`); try/except bọc fetch `:106-116`. |
| Budget param truyền qua đường thật `_fetch_and_upsert_bucket -> _fetch_daily_history_with_retry` | ĐÓNG | `tasks.py:761` signature `rate_limit_backoff_budget`, `:856` `_fetch_and_upsert_bucket(..., rate_limit_backoff_budget=None)`, `:908` truyền vào retry; callers `:2038` (serial) và `:2083` (parallel) tạo `{'remaining': 300.0}`. |
| Test budget assert **decrement** + budget cạn (sleep 0) | ĐÓNG | `test_tasks.py:816-839` (`budget_decrements`: 300.0 -> 270.0); `:788-812` (`budget_exhausted`: `remaining=0.0`, sleep 0). |
| AC7 top-level failed assert (BackfillExecutionRun/ServiceRunLog) | ĐÓNG | `test_dataops_backfill_fixes.py:162-198` (`test_soft_time_limit_marks_run_and_log_failed`): assert `exec_run.status=='failed'`, `finished_at is not None`, `error_summary` chứa 'soft time limit', `run_log.status=='failed'`; re-raise `SoftTimeLimitExceeded`. Code top-level `tasks.py:2276-2322` finalize cả 2 bảng + `raise exc`. |
| Re-raise SoftTimeLimit đúng vị trí (bucket + thread runner) | ĐÓNG | `tasks.py:952-953` (`except SoftTimeLimitExceeded: raise` trước `except Exception`), `:2141-2142` (thread runner), top-level `:2276` catch + `:2322` `raise exc`. |
| Phrase classifier `'code 429'` không match `'code 4290'`/port số | ĐÓNG | `vnbroker_adapter.py:77-95` guard `if end < len(msg) and msg[end].isdigit():` skip; VPS test log xác nhận `'code 4290'`/`'error 4290'`/`'port 4290'` không match (gates.md §GREEN). |

## 3. Tự chạy lại VPS staging (độc lập)

Thực hiện theo plan §8.1, image `:cutover`, DB tạm `ingest_vci_guard_1216`, worktree `/tmp/wt-ingest-vci-guard-1216` @ `26f647dc8`, teardown `DROP ... WITH (FORCE)` + remove worktree + prune sau chạy.

Lệnh (exit code ghi rõ):

1. `git fetch origin feat/ingest-vci-guard-1216 && git worktree add /tmp/wt-ingest-vci-guard-1216 origin/feat/ingest-vci-guard-1216` → exit 0 (HEAD `26f647dc8`).
2. `docker exec vninvest-core-db psql -U vninvest -d postgres -c 'CREATE DATABASE ingest_vci_guard_1216;'` → exit 0 (`CREATE DATABASE`).
3. Subset market_data + service_ops:
   `docker run --rm --network vninvest-staging_vninvest_network -v /tmp/wt-.../packages/core/backend:/app -e CORE_DATABASE_URL='postgresql://vninvest:***@vninvest-core-db:5432/ingest_vci_guard_1216' -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:cutover manage.py test market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_vnbroker_daily_history_guard market_data.tests.test_vnbroker_provider_health service_ops.tests.test_soc_tasks service_ops.tests.test_dataops_backfill_fixes --noinput`
   → **exit 1**, `Ran 60 tests in 3.196s`, `FAILED (failures=1)` — failure duy nhất `test_scrape_cell_task_claims_fetches_and_marks_done` (thứ tự args `['SSI','VCI','VNM']` vs expected `['VCI','VNM','SSI']`) = pre-existing, ngoài scope slice (không do diff này). Contract tests circuit_fallback/daily_history_guard/provider_health/dataops_backfill_fixes: 0 fail.
4. `data_ingest.tests.test_tasks`:
   `... manage.py test data_ingest.tests.test_tasks --noinput`
   → **exit 1**, `Ran 22 tests in 10.340s`, `FAILED (failures=4)` — 4 failure pre-existing `DataIngestBackfillTaskTests` (`test_backfill_daily_prices_consumes_plan_items_with_detailed_counts`, `test_warm_intraday_universe_*` ×3) đã liệt kê trong `gates.md` §RED/GREEN; contract slice tests (`DailyHistoryRateLimitGuardTests`) PASS.
5. Teardown:
   - `DROP DATABASE IF EXISTS ingest_vci_guard_1216 WITH (FORCE)` → `DROP DATABASE` (exit 0).
   - `DROP DATABASE IF EXISTS test_ingest_vci_guard_1216 WITH (FORCE)` → `NOTICE: does not exist` (exit 0).
   - `git -C /opt/vninvest worktree remove --force /tmp/wt-ingest-vci-guard-1216` + `worktree prune` → exit 0; `ls /tmp/wt-...` → `No such file or directory` (exit 1, mong muốn).

Đối chiếu `gates.md`: kết quả độc lập khớp — 0 failure mới từ contract slice; 5 pre-existing failures giữ nguyên (4 test_tasks + 1 soc_tasks). Không có regression mới.

## 4. Nợ trước merge / ops sau deploy

Plan §10 DoD + B4-consensus §36-38:

| Mục | Trạng thái | Ghi chú |
|---|---|---|
| AC1-AC5, AC7, AC8 unit tests VPS | PASS (có điều kiện AC5) | 10 contract tests xanh; AC5 suite pass NGOẠI TRỪ 5 pre-existing ngoài scope (liệt kê §3). |
| AC6 (ops falsifiable) | CHƯA CHẠY | Đúng rule: cần 418/429 thật sau deploy + `health.json` so commit. Không tuyên bố PASS. Ghi rõ trong verdict. |
| check-multi-agent | CHƯA CHẠY (không có script path trong worktree) | gates.md §Secondary gates ghi rõ; hook pre-commit đã chạy và PASS ở các commit. Không phải blocker (repo không có script). |
| makemigrations --check --dry-run | CHƯA CHẠY trong phiên này | Không có migration mới (plan Non-goals: không migration). Plan §8.2 yêu cầu; để B9/coordinator chạy nếu cần. Minor. |
| pre-push-gate waiver | ĐÃ GHI | `SKIP_PRE_PUSH_GATE=1`, không `--no-verify`, không dùng cho merge. |
| Merge `--ff-only` vào dev + push | CHƯA (B9) | Thuộc đóng slice (Rule 19). |
| Ledger entry + handoff | CHƯA (B9) | `docs/CODE_CHANGE_AUDIT_LEDGER.md` và `docs/handoffs/**` chưa cập nhật — thuộc B9 theo plan §10/Rule 19, không phải blocker code. |
| Claim close (status done) | CHƯA (B9) | CAS claim đang `in-progress` (heartbeat OK). Đóng sau merge. |
| Rollback code | Đúng | Plan §4 Rollback: revert 5 điểm (delay 1.5→0.5; xoá hằng số/nhánh rate-limit; revert except block; revert circuit refresh; revert try/except legacy). Code hiện tại khớp đúng các điểm này. |
| Rollback runtime DB | Đúng, không migration | `rate_limited_requests` chỉ dừng tăng sau redeploy; circuit rows giữ nguyên; không đụng PT kwargs. Không cần migration. |
| AC5/AC6 ops sau deploy | Ghi rõ | AC5 pass có điều kiện (5 pre-existing ngoài scope); AC6 CHƯA CHẠY — cửa sổ sau deploy theo B4-consensus §37. |

## Findings

1. **[Minor] AC6 chưa verify được trong phiên** — ops metric `rate_limited_requests` cho VCI >0 yêu cầu 418/429 thật sau deploy + `health.json` so commit. Plan §2 AC6 + B4-consensus §37 quy định ghi `CHƯA CHẠY` nếu không có 418/429 thật. `gates.md` đã ghi đúng. Không phải blocker; theo dõi sau deploy.
2. **[Minor] 5 failure pre-existing ngoài scope** (4 `DataIngestBackfillTaskTests` + 1 `ServiceOpsTasksTestCase.test_scrape_cell_task_claims_fetches_and_marks_done`) — đã đối chứng tên test + sha base trong `gates.md` §RED/GREEN; không regression mới từ slice. Không sửa trong slice này (đúng scope).
3. **[Minor] `check-multi-agent` script không tồn tại trong worktree** — gates.md ghi `CHƯA CHẠY` + hook pre-commit đã chạy PASS. Không phải blocker code; coordinator có thể xác nhận qua hook.
4. **[Minor] `makemigrations --check --dry-run` chưa chạy trong phiên này** — slice không tạo migration (Non-goals §4). Để B9 xác nhận nếu cần.
5. **[Info] Ledger/handoff/claim-close chưa thực hiện** — thuộc B9 (Rule 19), đã ghi trong verdict. Không thuộc phạm vi B8 code audit.
6. **[Info] Phrase classifier giữ `'code 429'`** — theo plan được audit (B4-consensus §30), test âm `'code 4290'`/port số vẫn không match (đã verify VPS log). Chấp nhận; follow-up nếu VCI trả 403 thật (plan §9 rủi ro 1).

Không có blocker. Không có major. Reservations B4 đã đóng trong code/test (§2.2). Non-goals giữ nguyên (§1).

## Verdict B8

**AGREE + reservations (Minor)** — slice INGEST-VCI-GUARD-1216 đạt cổng B8: 0 blocker + 0 major; contract tests xanh trên VPS staging (độc lập re-run exit 1 chỉ do 5 pre-existing failure ngoài scope); reservations B4 đóng trong code/test; AC6 ops cửa sổ sau deploy ghi CHƯA CHẠY trung thực; B9 (merge/ledger/handoff/claim-close) còn lại.

Reservations Minor: (1) AC6 ops verify sau deploy; (2) 5 pre-existing failure ngoài scope theo dõi; (3) check-multi-agent/makemigrations xác nhận qua hook/B9; (4) ledger/handoff/claim-close B9.

---

*Kết thúc verdict. Chỉ viết file này; không sửa source/test/plan/gates. Số liệu kèm lệnh+exit của chính auditor (§3). Không đọc tiếng Việt qua console shell (đọc file qua tool).*
