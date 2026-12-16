# B3 verdict — INGEST-VCI-GUARD-1216 (subq-go)

- Slice: `INGEST-VCI-GUARD-1216` (branch `feat/ingest-vci-guard-1216`)
- Đối tượng audit: `docs/PLAN_INGEST_VCI_GUARD_1216.md` @ `76a18a658a58fc53a43cce406106caff000b51f8` (HEAD của worktree khớp đúng commit này, cây làm việc sạch)
- Auditor: `opencode-go/subq-savant-1.4-free`
- Ngày: 2026-12-16
- Phạm vi: chỉ đọc + ghi đúng file verdict này; không sửa source/test/plan.

## VERDICT: NEED_REVISION

Hướng làm là đúng (raise ở đúng outer except của adapter, backoff dài ở tầng retry, refresh circuit khi half-open fail) và phần circuit fix đúng logic. Nhưng plan còn **1 khẳng định sai sự thật về caller** (O1), **1 rủi ro phân loại sai rate-limit** (O2) và **4 thiếu sót bao phủ/fail-before** (O3-O6) cần sửa trong plan trước khi code. Không REJECT vì không có lỗi kiến trúc.

| ID | Mức | Tóm tắt | Vị trí plan |
|---|---|---|---|
| O1 | Major | Caller thứ 4 (`backfill_adj_close_legacy`) KHÔNG bọc try/except; raise sẽ làm command chết | PLAN:31, PLAN:221-224 |
| O2 | Major | `_is_rate_limited_exception` match số trần `'429'/'418'` trong message → false positive (ms, port, count) | PLAN:180 |
| O3 | Minor | AC2 nhánh lỗi thường không có test assert `time.sleep`; test hiện có không kiểm sleep | PLAN:46, PLAN:250 |
| O4 | Minor | Không test/AC cho quyết định "rate-limit → KHÔNG fallback KBS" | PLAN:195 |
| O5 | Minor | Ước lượng thời gian chưa đối chiếu `max_expected_run_seconds` (28800) và ước lượng slice trước; trích `tasks.py:2216` lệch 1 dòng | PLAN:69-72 |
| O6 | Minor | Quy trình fail-before chưa chặt: "chạy suite trên origin/dev" không chứng minh test mới đỏ | PLAN:244 |

## Chi tiết objections

### O1 (Major) — Plan khẳng định cả 4 management command bọc `try/except`, thực tế chỉ 3

- Plan nói: "Caller management commands (4) ... khớp (tất cả wrap `try/except Exception` → `rows=[]`)" (`PLAN:31`), lặp lại ở `PLAN:221-224`.
- Thực tế (tự mở đọc từng file):
  - `market_data/management/commands/reanchor_provider_cohort.py:42-45` — có wrap.
  - `market_data/management/commands/reanchor_all_to_provider.py:54-59` — có wrap.
  - `market_data/management/commands/fill_missing_adj_close.py:34-37` — có wrap.
  - `market_data/management/commands/backfill_adj_close_legacy.py:100-112` — **KHÔNG wrap**: `_fetcher_for.fetch` gọi `fetch_daily_history` ở `:102`; chuỗi gọi `classify_symbol:85` → `_run_verification:181-183` → `handle:231` (`--verify-sample`) / `handle:261` (`--apply`).
- Hệ quả: khi adapter raise `VnbrokerRateLimitError`, command thứ 4 chết giữa chừng (traceback) chứ không "skip symbol" như plan mô tả.
- Cần sửa: hoặc thêm wrap vào SCOPE (`_fetcher_for.fetch` hay `classify_symbol`), hoặc ghi rõ trong plan/risk "abort là hành vi chấp nhận" kèm lý do và bỏ câu "tất cả wrap", hoặc giữ swallow riêng cho caller này. Không được để coder tin cả 4 đều an toàn.

### O2 (Major) — Match số trần `'429'/'418'` trong message tái phạm đúng lớp false-positive plan đã bác

- Plan (`PLAN:180`): `msg = str(exc).lower(); return any(tok in msg for tok in ('rate limit', 'too many requests', '429', '418'))`.
- Chính plan kết luận ở `PLAN:38` rằng đếm "418/429" bằng grep log là false-positive vì mili-giây timestamp và không dùng làm bằng chứng. Cùng lớp lỗi đó quay lại trong code: `Exception('timeout after 429ms')`, lỗi kết nối tới port `4290`/`4180`, message chứa số dòng `4182`... đều khớp token số trần.
- Hệ quả: lỗi thường bị `record_provider_failure(..., rate_limited=True)` (bẩn `rate_limited_requests`, có thể mở circuit sai), bị `raise` → sleep 10/20s và mất fallback. AC3 negative hiện tại (`PLAN:254`) chỉ dùng `'connection timeout'` nên không bắt được các ca trên.
- Đề nghị: bỏ token số trần khỏi message; giữ `status_code`/`status`/`code`/`response.status_code`, class name chứa `ratelimit`, và phrase rõ (`'rate limit'`, `'too many requests'`) hoặc regex có ngữ cảnh (`(status|http|code)\D{0,8}(418|429)`). Thêm 2 test âm: `Exception('timeout after 429ms')` và `Exception('connection refused port 4290')` → `rate_limited` phải là False.

### O3 (Minor) — AC2 nhánh "lỗi thường giữ backoff ngắn" không được kiểm bởi test nào

- `PLAN:250` nói test `test_fetch_and_upsert_bucket_normal_error_keeps_short_backoff` "đã có" dưới dạng `test_fetch_and_upsert_bucket_retries_with_bounded_attempts`.
- Thực tế `data_ingest/tests/test_tasks.py:68-91` chỉ assert `call_count == 2`, `upserted`, `failed_count`, `total_retries_used`; **không patch và không assert `time.sleep`**.
- Vì vậy Given thứ 2 của AC2 (`PLAN:46`: sleep ∈ {0.5, 1.0}) hiện không đo được. Đề nghị patch `data_ingest.tasks.time.sleep` và assert đúng giá trị cho cả 2 nhánh (rate-limit và thường).

### O4 (Minor) — Quyết định "rate-limit → không fallback KBS" không có test

- `PLAN:195` chốt: rate-limit thì không fallback (tránh KBS timeout) và raise.
- Không AC/test nào assert KBS không bị thử. Nếu coder đặt raise sai chỗ (ví dụ sau `continue`), test AC3 hiện đề xuất vẫn có thể xanh trong khi fallback vẫn xảy ra.
- Đề nghị: trong test AC3 assert thêm `import_module` chỉ được gọi với `vnbroker.explorer.vci.quote` (1 lần), hoặc `record_provider_failure` không có call nào cho KBS.

### O5 (Minor) — Ước lượng thời gian chưa đối chiếu nguồn mâu thuẫn, trích dòng lệch

- `PLAN:69` trích `tasks.py:2216` cho `soft_time_limit`; thực tế `soft_time_limit=10800` ở `data_ingest/tasks.py:2215` (`time_limit=11400` ở `:2214`; `:2216` là dấu `)`). Range `2211-2217` ở bảng §1 thì đúng.
- `service_ops/scheduler_catalog.py:117` khai `max_expected_run_seconds: 28800` (8h) cho `deep-history-bootstrap-weekly` — mâu thuẫn với trần `soft_time_limit=10800s` mà plan chỉ so. Cần nêu rõ: catalog stale, hay job thật sự có thể cần 8h (khi đó trần 3h đã chặn sẵn từ trước, không phải rủi ro mới của slice này).
- Ước lượng slice trước cho cùng job CN là `5.000-15.000s` (`docs/PLAN_INGEST_REDUCE_1216.md:192`, delay 0.5s); nâng delay lên 1.5s (+1498s sàn) thì khoảng mới không thể chắc chắn thấp hơn 3500s như plan ghi. Số học cơ bản đúng (1498 × 1.5 = 2247; +450-1500 latency = 2697-3747) nhưng upper 9000 chưa có công thức.
- Đề nghị: ghi công thức từng dòng (delay + latency + retry giả định) và nêu mâu thuẫn catalog/soft-limit trước khi kết luận "margin hẹp ~2000s" (thực ra 10800-9000 = 1800).

### O6 (Minor) — Quy trình fail-before chưa chặt

- `PLAN:244`: "chạy suite trên origin/dev trước khi sửa và lưu log; sau sửa phải xanh. Coder chứng minh ít nhất 1 test mới ... đỏ trên code cũ."
- Chạy suite trên `origin/dev` không chứng minh fail-before vì test mới chưa tồn tại ở đó. Cần quy trình TDD rõ: viết test trước → chạy trên source cũ → lưu log đỏ → implement → xanh.
- Ngoài ra nếu `test_tasks.py` import `VnbrokerRateLimitError` ở top-level từ adapter (`PLAN:288`) thì trên code cũ cả module collection error (đỏ nhưng nhiễu, không chứng minh riêng test mới). Đề nghị import trong test method hoặc patch `data_ingest.tasks.VnbrokerRateLimitError`.

## Bảng kiểm chứng citation (plan nói X → thực tế → khớp/chênh)

| # | Plan nói | Plan trích | Thực tế tự mở đọc | Kết quả |
|---|---|---|---|---|
| 1 | `_HISTORY_PROVIDERS=['VCI']` | tasks.py:78-80 | comment 78-79, `_HISTORY_PROVIDERS = ['VCI']` dòng 80 | khớp |
| 2 | delay VCI 0.5, KBS 0.12, default 0.12; retry 3/0.5/2.0 | tasks.py:83-90 | đúng từng giá trị (84-90) | khớp |
| 3 | `_fetch_daily_history_with_retry` chỉ retry khi raise | tasks.py:750-782 | `except Exception` 773 → sleep backoff 776-780 → retry; return rows khi thành công 772 | khớp |
| 4 | `fetch_daily_history` swallow mọi exception, `record_provider_failure` không rate_limited | adapter.py:737-843, đặc biệt :807, :837 | `:807` empty DataFrame không rate_limited; `:835-838` except → record failure không rate_limited; `:841-843` trả [] | khớp |
| 5 | `_DAILY_HISTORY_ALLOWED_SOURCES=('VCI','KBS')` | adapter.py:33 | đúng | khớp |
| 6 | `record_provider_failure` có param rate_limited | provider_health.py:143-176 | `:143-147` signature, `:161-162` cộng `rate_limited_requests` | khớp (hàm kết thúc 175) |
| 7 | Bug circuit: opened_at chỉ set khi None | provider_health.py:167-170 | `:167-170` đúng | khớp |
| 8 | is_circuit_open half-open sau cooldown | provider_health.py:197-205 | `:197-205` đúng (cả hàm 178-205) | khớp |
| 9 | `_RateLimitWatcher` intraday | adapter.py:63-73, :1201-1218 | class 63-73; attach/remove 1202-1218 | khớp |
| 10 | `DnseRateLimitError` precedent | adapter.py:59-61 | đúng | khớp |
| 11 | Caller data_ingest | tasks.py:770 | `rows = fetch_daily_history(symbol, **history_kwargs)` | khớp |
| 12 | 4 management command wrap try/except → rows=[] | 4 file:43/55/35/102 | 3/4 wrap (reanchor_provider_cohort.py:42-45, reanchor_all_to_provider.py:54-59, fill_missing_adj_close.py:34-37); **backfill_adj_close_legacy.py:100-112 KHÔNG wrap** | **CHÊNH** (xem O1) |
| 13 | SOC test dùng source KBS | test_soc_tasks.py:1216-1230 | `:1215-1230` đúng | khớp |
| 14 | soft_time_limit 10800 / time_limit 11400 | tasks.py:2211-2217 | decorator 2210-2216; `time_limit=11400` :2214, `soft_time_limit=10800` :2215 | khớp range; riêng PLAN:69 trích :2216 thì lệch 1 dòng |
| 15 | universe ~1498 | PLAN_INGEST_REDUCE §1 dòng 11; ledger Entry 208 | `docs/PLAN_INGEST_REDUCE_1216.md:28` (bảng row 11) = 1498; plan tự ghi CHƯA XÁC MINH | khớp nguồn, số chưa xác minh lại |
| 16 | delay dùng ở daily backfill | tasks.py:2022, 2058 | serial `:2016-2025` dùng :2022; ThreadPool `:2050-2061` dùng :2058 | khớp (chỉ 2 chỗ đọc hằng số) |
| 17 | tests hiện có | test_tasks.py:68-92; test_vnbroker_daily_history_guard.py; test_vnbroker_adapter_circuit_fallback.py; test_soc_tasks.py; test_dataops_backfill_fixes.py:119 | tất cả tồn tại; guard file 60 dòng; `test_vnbroker_provider_health.py` KHÔNG tồn tại | khớp (plan đã ghi "nếu có"/tạo mới) |
| 18 | Lessons áp dụng | docs/LESSONS/multi-agent.md:19,55,94; backend.md:6,20; verification.md:10,73; build-gates.md:19 | L-002:19, L-005:55, L-M02:94, L-B01:6, L-B02:20, L-V01:10, L-V04:73, L-G02:19 — đều đúng | khớp |
| 19 | Staging runbook §12.3 (container dùng-một-lần + DB tạm) | docs/STAGING_VPS_RUNBOOK.md §12.3 | heading §12 ở :421, §12.3 ở :442 | khớp |
| 20 | Gates `check-multi-agent`, `pre-push-gate`, `check-experiment-env` | PLAN:260-262 | `packages/web/scripts/check-multi-agent.mjs`, `scripts/pre-push-gate.mjs`, `scripts/check-experiment-env.mjs` đều tồn tại | khớp |
| 21 | Plan trước: §8.1 circuit follow-up, §8.2 fallback KBS | PLAN:5 | `docs/PLAN_INGEST_REDUCE_1216.md:182` (§8 item 2) chứa cả fallback KBS lẫn follow-up circuit; item 7 :187-192 có ước lượng thời gian | khớp nội dung |

## Điểm plan đúng cần giữ

1. **Raise ở đúng tầng**: `VnbrokerRateLimitError` phát ra từ outer `except` tại `vnbroker_adapter.py:835-838` là đúng chỗ. Mọi exception của `quote_client.history` (`:797-802`) đều tới đây; inner `except (KeyError, TypeError, ValueError)` (`:824`) chỉ bắt lỗi parse row nên không nuốt rate-limit. `_fetch_daily_history_with_retry` (`tasks.py:773-780`) retry đúng khi raise, và `_fetch_and_upsert_bucket` (`tasks.py:931-934`) bắt cuối cùng nên task không nổ.
2. **Không fallback KBS khi rate-limit** là quyết định hợp lý với mục tiêu bảo vệ IP (cần test theo O4).
3. **Circuit fix đúng logic**: `is_circuit_open` (`vnbroker_provider_health.py:197-205`) chuyển OPEN→HALF_OPEN khi hết cooldown; fail kế tiếp phải refresh `opened_at` để cooldown tính lại. Plan áp dụng đúng, và cùng pattern đã tồn tại ở `advisory/health.py:68-79` ("Đang mở (hoặc half_open) mà lại thất bại => MỞ LẠI với cooldown mới"). Không phá `record_provider_success` (`:122-140`, reset `opened_at=None`) hay `is_circuit_open`.
4. **Không có test hiện có nào ghim hành vi cũ sẽ đỏ**: `test_vnbroker_console.py:104-123` chỉ assert opened_at được set/transition; `test_vnbroker_adapter_circuit_fallback.py:86-112` chỉ assert HALF_OPEN sau cooldown; không test nào assert "opened_at không đổi khi fail lại". (Điều kiện `was_half_open` trong §7.3 là dư thừa vì `not was_open` đã đúng khi HALF_OPEN; có thể rút gọn `if not was_open or row.circuit_opened_at is None`.)
5. **Delay 1.5s đúng điểm**: `_PROVIDER_INTER_SYMBOL_DELAY` chỉ được đọc ở `tasks.py:2022` (serial) và `:2058` (ThreadPool); sửa 1 hằng số là đủ, KBS/default 0.12 giữ nguyên.
6. **Không dùng `_RateLimitWatcher` cho daily**: watcher là `logging.Handler` gắn logger global 'vnbroker' (`adapter.py:63-73`, `1201-1218`); nhiều thread cùng gắn/remove thì mỗi handler nhận log của mọi thread (`triggered` chéo) — race có sẵn, mở rộng sang daily sẽ tệ hơn. Exception inspection là lựa chọn hẹp hơn và đúng.
7. **403 ngoài classifier**: plan trung thực "chưa có bằng chứng" (`PLAN:98`, `PLAN:282`) và yêu cầu Owner duyệt nếu thêm → giữ.

## Ghi chú quy trình (ngoài nội dung kỹ thuật, không đổi verdict)

- `PLAN:117` khai cặp auditors `opencode/subq-savant-1.4-free#max, opencode-go/subq-savant-1.4-free#max`. Theo HARD RULE trong AGENTS.md (global, phần B3/B8): "The two auditors must be different model families from each other (same model at two providers counts as ONE family)" và "độc lập của auditor tính theo model/family, KHÔNG theo provider" → cặp này tính là **một family**. Coordinator nên dùng 2 family khác nhau, hoặc ghi `CHƯA CHẠY` + blocker cho auditor thứ 2. Mục này do coordinator quyết.

## Giới hạn của audit này

- **CHƯA CHẠY** test/gates: worktree không có môi trường Postgres/VPS trong phiên này; brief B3 chỉ cho đọc + ghi verdict. Mọi kết luận về test là đọc code, không chạy.
- Không xác minh được số liệu runtime do coordinator đo (VCI `rate_limited_requests=0`, KBS half_open 40.532 lỗi liên tiếp, universe 1498) từ code; dùng làm bối cảnh, không phải bằng chứng.
- Hành vi thật của thư viện `vnbroker` khi 418/429 (exception type/message, có tự swallow hay không) nằm ngoài repo → O2 dựa trên khả năng message chứa số, chưa chứng minh được false positive xảy ra thực tế.
- Twin repo: đã grep `D:\Mujoco Projects\vninvestcharts-engine` cho `fetch_daily_history`/`VnbrokerRateLimitError`/`circuit_opened_at` → 0 match; slice thuần backend Python, không có coupling engine/widget cần đối chiếu.
