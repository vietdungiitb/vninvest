# B8 re-audit verdict — INGEST-VCI-GUARD-1216 (subq-go)

- Slice: `INGEST-VCI-GUARD-1216` · Branch `feat/ingest-vci-guard-1216`
- Audit target: `26f647dc8f61058374a2afaae40e60aa96f956a5` — HEAD của worktree đúng commit này, cây sạch (không drift).
- Auditor B8: `opencode-go/subq-savant-1.4-free` — tôi không phải planner hay coder của slice (coder bị audit: `opencode-go/iceman-contributor-free`).
- Coder commits: test `551891246`/`af3834a47`, impl `d017a82c6`, fix test `df6795345`, evidence `26f647dc8`.
- Ngày: 2026-12-16. Đã chạy `npm run claim:heartbeat -- --slice INGEST-VCI-GUARD-1216` đầu phiên.
- Phạm vi: chỉ đọc + ghi đúng file verdict này; không sửa source/test/plan/gates. Mọi số liệu dưới đây do tôi tự chạy trên VPS staging (container một-lần, DB tạm riêng, đã dọn) — không lấy từ gates.md.

## VERDICT: AGREE + reservation

**0 blocker, 0 major.** Code đúng ở mọi điểm trọng tâm; tôi tự chạy lại suite VPS ra đúng `82 tests / failures=5 / exit 1` như gates.md, và tự chạy baseline tại merge-base chứng minh đúng 5 failures đó là pre-existing (không regression). Các reservation còn lại đều Minor, không chặn merge.

**Reservations (ai đóng, ở đâu):**
- **R1 (coder, B9/follow-up sau merge)**: F1/F2/F3 — nhánh thread re-raise `SoftTimeLimitExceeded` chưa có test riêng; retry helper vẫn retry `SoftTimeLimitExceeded` 2 lần trước khi raise; batch row không được đánh failed khi re-raise ở thread.
- **R2 (coordinator, khi cập nhật docs/handoff)**: F4 (plan DoD ghi "4 failure pre-existing", thực đo 5) và F5 (gates.md ghi `check-multi-agent` CHƯA CHẠY vì dùng sai path; path đúng exit 0).

## 1. Diff source đã đọc từng hunk (`git diff origin/dev...26f647dc8`)

File thay đổi thật: `data_ingest/tasks.py`, `data_ingest/tests/test_tasks.py`, `market_data/management/commands/backfill_adj_close_legacy.py`, `market_data/tests/test_vnbroker_daily_history_guard.py`, `market_data/tests/test_vnbroker_provider_health.py` (mới), `market_data/vnbroker_adapter.py`, `market_data/vnbroker_provider_health.py`, `service_ops/tests/test_dataops_backfill_fixes.py` + docs. Không có file source ngoài SCOPE.

- **`data_ingest/tasks.py`**
  - Delay: `'VCI': 1.5` tại `:88`; `'KBS': 0.12` `:89`; `_DEFAULT_INTER_SYMBOL_DELAY = 0.12` `:91`. Hằng số chỉ được đọc ở `:2046` (serial) và `:2083` (ThreadPool) → đúng AC1.
  - Hằng số backoff rate-limit `:95-97` (10/30/budget 300).
  - Budget: kw-only param `:764`; nhánh phân loại `:784-793`: `isinstance(exc, VnbrokerRateLimitError)` → `desired = min(10*2^(attempt-1), 30)` → `min(desired, remaining)` → `remaining -= desired` (`:789-792`). Truyền qua đường thật: param `_fetch_and_upsert_bucket` `:878` → retry `:911`; dict tạo 1 lần/bucket ở `:2041` (serial) và `:2086` (ThreadPool). Hiện chỉ có 1 bucket VCI (`_HISTORY_PROVIDERS=['VCI']`, `:84`) nên tổng sleep rate-limit của run ≤ 300s; worst-case không budget 1498×(10+20)=44940s bị chặn đúng.
  - `except SoftTimeLimitExceeded: raise` đặt TRƯỚC `except Exception` ở cả 2 chỗ: `:952-955` (bucket) và `:2141-2143` (thread runner). Top-level handler `:2276` bắt, đánh `BackfillExecutionRun`/`ServiceRunLog` failed rồi re-raise.
- **`market_data/vnbroker_adapter.py`**
  - `class VnbrokerRateLimitError(VnbrokerAdapterError)` `:62-63`; `_RATE_LIMIT_PHRASES` `:65-69`; helper `:72-95`.
  - Không match số trần: chỉ check `status_code`/`status`/`code` và `response.status_code`, class name, phrase có tiền tố; digit-guard `:84-94` loại occurrence khi ký tự ngay sau phrase là chữ số → `'code 4290'`/`'error 4290'` không match (đã có test âm).
  - Except block `:870-878`: rate-limit → `record_provider_failure(..., rate_limited=True)` `:873` + `raise VnbrokerRateLimitError` `:875` (không tới KBS); lỗi thường → record `:876` + `continue` `:878` (fallback như cũ).
- **`market_data/vnbroker_provider_health.py`** `:168-172`: refresh `circuit_opened_at=now` khi state trước đó là CLOSED hoặc HALF_OPEN (hoặc opened_at None); KHÔNG refresh khi đang OPEN trong cooldown → đúng ngữ nghĩa half-open, không phá `record_provider_success` (`:122-140`) hay `is_circuit_open` (`:190-205`).
- **`market_data/management/commands/backfill_adj_close_legacy.py`**: thêm `import logging` `:8`, `import time` `:10`, import `VnbrokerRateLimitError` `:22`, `logger` `:24`; bọc fetch `:104-121` — catch Exception, log, `sleep(5.0)` nếu rate-limit, `return None` (classify_symbol coi là tripped) → đóng đúng objection O1 vòng 1.
- **`_is_rate_limited_exception` rà bằng mắt**: false-negative còn lại khi thư viện bọc 429 thành exception generic không chứa status/phrase (đã ghi risk §9.2 plan: nếu `rate_limited=0` dù log có 'rate limit' thì follow-up); false-positive hiếm với chuỗi dạng `'code 429.0'` (digit-guard chỉ chặn chữ số ngay sau). Không có đường lọt Major.

## 2. Tự chạy lại bằng chứng trên VPS staging (14.225.255.47)

Phương pháp: worktree riêng `/tmp/wt-b8-vci-go` @ `26f647dc8`; DB tạm `b8_vci_guard_go`; image `vninvest-core-api:cutover` (VPS chỉ có tag này — đã kiểm `docker images`); network `vninvest-staging_vninvest_network`; dọn bằng `DROP DATABASE ... WITH (FORCE)` + `git worktree remove` + `prune` sau chạy.

Lệnh (password lấy từ `compose.staging.env` ngay trên VPS, không in ra):
```
docker run --rm --network vninvest-staging_vninvest_network -v /tmp/wt-b8-vci-go/packages/core/backend:/app \
  -e CORE_DATABASE_URL="postgresql://vninvest:***@vninvest-core-db:5432/b8_vci_guard_go" -e DJANGO_DEBUG=1 \
  --entrypoint python vninvest-core-api:cutover manage.py test \
  data_ingest.tests.test_tasks market_data.tests.test_vnbroker_daily_history_guard \
  market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_vnbroker_provider_health \
  service_ops.tests.test_soc_tasks service_ops.tests.test_dataops_backfill_fixes --noinput
```

| Mục | gates.md ghi | Tôi đo lại | Khớp |
|---|---|---|---|
| GREEN suite (6 module) | `Ran 82 tests in 14.286s` / `FAILED (failures=5)` / exit 1 | `Found 82 test(s)` / `Ran 82 tests in 13.658s` / `FAILED (failures=5)` / **EXIT=1** | khớp |
| Danh sách 5 failures | 5 tên liệt kê ở gates.md §Failures còn lại | đúng 5 tên đó (4 `DataIngestBackfillTaskTests` + 1 `test_scrape_cell_task_claims_fetches_and_marks_done`) | khớp |
| Contract tests slice | 10/10 RED → xanh | 0 failure trong `DailyHistoryRateLimitGuardTests`, `VnbrokerDailyHistoryRateLimitTests`, `VnbrokerProviderHealthCircuitRefreshTests`, test AC7 top-level | khớp |
| Baseline pre-existing | gates.md: 5 · plan DoD: "4 failure pre-existing" | merge-base `78020a969` (= origin/dev hiện tại): `Ran 68 tests` / `FAILED (failures=5, errors=1)`; 5 tên y hệt GREEN; 1 error chỉ vì module `test_vnbroker_provider_health` chưa tồn tại ở baseline | 5 khớp gates.md; plan DoD "4" lệch (F4) |
| RED-vps.log | 82 tests / failures=15 / errors=1 / exit 1 | Đọc log (không chạy lại được vì code đã GREEN): đúng 82/15/1; nội dung = 10 contract + 5 pre-existing + 1 test-setup error | khớp nội dung |
| `check-multi-agent` | CHƯA CHẠY (gates.md:97 dùng path `scripts/check-multi-agent.mjs` không tồn tại) | chạy đúng path `packages/web/scripts/check-multi-agent.mjs` → **EXIT=0** | gates.md thiếu (F5) |
| `check-experiment-env` | exit 0 | `node scripts/check-experiment-env.mjs` → **EXIT=0** | khớp |
| `makemigrations --check --dry-run` | không ghi trong gates.md | trong container cutover + DB tạm → **EXIT=0** | bổ sung |
| `normalize-eol` | exit 0, 0 file lệch | CHƯA CHẠY lại (lệnh ghi file; B8 không sửa source) | chưa đối chiếu |
| AC6 ops | CHƯA CHẠY | CHƯA CHẠY — chưa deploy, chưa có 418/429 thật + health.json | khớp |

## 3. RED-vps.log có phải assertion thật?

Có, không phải collection error: log `551891246` chạy đủ `Found 82 test(s)` và có traceback assertion từng test. Trong 15 failures: 6 AssertionError thật (delay `0.5 != 1.5`, `SoftTimeLimitExceeded not raised`, 418/429/phrase `call not found`, `circuit_opened_at` không refresh) + 4 `self.fail` sau `ImportError: cannot import name 'VnbrokerRateLimitError'` (đỏ theo contract, không phải lỗi thu thập module) + 5 pre-existing. 1 error duy nhất là test-setup `ServiceRunLog() got unexpected keyword arguments: 'job_key'` của chính coder — đã sửa ở `af3834a47`/`df6795345`, đúng như gates.md:59-60 khai.

## 4. `test_dataops_backfill_fixes.py` sửa 36 dòng

- Nội dung: đổi import sang `BackfillExecutionRun, ServiceRunLog` + thêm test `test_soft_time_limit_marks_run_and_log_failed` (`:148-180`): patch `_backfill_daily_prices_impl` raise `SoftTimeLimitExceeded`, assert task raise, rồi assert `BackfillExecutionRun.status == 'failed'`, `finished_at` set, `error_summary` chứa 'soft time limit', `ServiceRunLog.status == 'failed'`.
- Không che regression: test không sửa test cũ, không nới assertion; nó assert trạng thái DB thật ở top-level handler (đúng AC7 và B4-consensus:28). Không vacuous: nếu handler không đánh failed thì assert đỏ; `assertRaises` không đạt nếu exception bị nuốt.
- Trong scope: plan SCOPE không liệt kê file này, nhưng claim `INGEST-VCI-GUARD-1216` giữ `service_ops/tests/**` (claim JSON trên `origin/vnsc-claims`) và B4 consensus giao coder đóng AC7 top-level ở B6 → hợp lệ theo quy trình.

## 5. Findings

| ID | Mức | Mô tả | File:line |
|---|---|---|---|
| F1 | Minor | Nhánh thread runner re-raise `SoftTimeLimitExceeded` không có test riêng: AC7 test bucket (`test_tasks.py:855-859`) và top-level handler (`test_dataops_backfill_fixes.py:148-180`, impl bị mock). Dòng `:2141` chỉ được kiểm bằng đọc code. | `tasks.py:2141-2143` |
| F2 | Minor | `_fetch_daily_history_with_retry` vẫn bắt `SoftTimeLimitExceeded` như `Exception` thường và retry (sleep 0.5/1.0) 2 lần trước khi raise ở attempt 3 → chậm ~1.5s và 2 request thừa sau soft limit. AC7 vẫn đạt (không nuốt), nhưng nên `except SoftTimeLimitExceeded: raise` ngay trong helper. | `tasks.py:781-801` |
| F3 | Minor | Khi re-raise ở thread branch, `BackfillExecutionBatch` không được đánh `failed` (khác `except Exception` cũ) → batch row có thể kẹt 'running'. Lưu ý: nhánh serial đã không cập nhật batch từ trước (pre-existing), nên ảnh hưởng nhỏ. | `tasks.py:2141-2154` |
| F4 | Minor (docs) | Plan DoD ghi "4 failure pre-existing"; thực đo 5 (gates.md liệt kê 5; baseline của tôi 5 failures). Không ảnh hưởng code. | `docs/PLAN_INGEST_VCI_GUARD_1216.md:365` |
| F5 | Minor (docs) | gates.md ghi `check-multi-agent` CHƯA CHẠY vì dùng sai path; path đúng exit 0 (tôi đã chạy). | `docs/evidence/ingest-vci-guard-1216/gates.md:97` |

Ghi chú không phải finding (đã kiểm, đúng hoặc đã được consensus chấp nhận):
- Budget cạn → `sleep(0)` rồi retry ngay (`tasks.py:789-793`) là hành vi đã được B4-consensus chấp nhận và có test assert rõ (`test_tasks.py` budget exhausted + decrement 300→270).
- `was_half_open` ở `vnbroker_provider_health.py:169` là dư thừa (`not was_open` đã đúng khi HALF_OPEN) nhưng không sai.
- Helper classifier có thể miss khi lib bọc 429 thành exception generic (risk §9.2 plan đã ghi) hoặc false positive rất hẹp với `'code 429.0'`; không có đường lọt Major.

## 6. Trạng thái AC (tôi tự đánh giá)

| AC | Kết quả B8 | Bằng chứng |
|---|---|---|
| AC1 | PASS | code `tasks.py:88-91`; test `test_provider_inter_symbol_delay_vci_is_1_5` xanh |
| AC2 | PASS | test long/short backoff + budget decrement/exhausted xanh |
| AC3 | PASS | test 429/418/phrase + negative `code 4290`/`error 4290`/`429ms`/port/rows xanh |
| AC4 | PASS | test provider_health refresh xanh; circuit fix đọc đúng |
| AC5 | PASS có điều kiện | 82 tests, chỉ 5 failures pre-existing (baseline chứng minh); 2 contract test slice trước không regression |
| AC6 | CHƯA CHẠY | ops sau deploy; chưa có 418/429 thật + health.json |
| AC7 | PASS | bucket re-raise + top-level failed run/log test xanh (reservation F1-F3) |
| AC8 | PASS | no-fallback KBS (import count 1) + fallback lỗi thường (count 2) xanh |

## 7. Giới hạn

- AC6 (ops) và `normalize-eol` **CHƯA CHẠY** (chưa deploy; lệnh ghi file ngoài phạm vi B8). Không đo circuit-cascade/queue-wait runtime vì chưa deploy.
- Không đo lại VPS provider-health/queue backlog trong phiên này; chỉ đọc state cần cho test (image tag, network).
- Hành vi thật của thư viện `vnbroker` khi 418/429 vẫn ngoài repo → classifier chỉ đúng trong giả định message/attribute surface.
- Twin repo engine không liên quan (slice thuần backend Python).
- VPS đã dọn sau chạy: DROP `b8_vci_guard_go` + `b8_vci_base_go` WITH (FORCE); remove `/tmp/wt-b8-vci-go` + `/tmp/wt-b8-vci-base`; `git worktree prune` (không đụng worktree của auditor khác).
