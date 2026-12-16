# B3 vòng 2 verdict — INGEST-VCI-GUARD-1216 (subq-go)

- Slice: `INGEST-VCI-GUARD-1216` (branch `feat/ingest-vci-guard-1216`)
- Đối tượng: `docs/PLAN_INGEST_VCI_GUARD_1216.md` @ `5d0d5d7f45fe3aeb4ddd5c3914fe93bcd6c15eca` (HEAD worktree khớp đúng commit này, cây sạch)
- Vòng 1 của tôi: `docs/evidence/ingest-vci-guard-1216/B3-subq-go.md` @ `54eea18bf`
- Auditor còn lại: `docs/evidence/ingest-vci-guard-1216/B3-subq.md` @ `c33143934`
- Auditor: `opencode-go/subq-savant-1.4-free`
- Ngày: 2026-12-16
- Phạm vi: chỉ đọc + ghi đúng file verdict này; không sửa plan/source/test.

## VERDICT: AGREE

6/6 objection vòng 1 của tôi đã được xử lý: 4 đóng hoàn toàn (legacy command, classifier, sleep assert lỗi thường, no-fallback KBS), 2 đóng một phần (ước lượng thời gian, fail-before) với residual nhỏ. Không còn Major/Blocker của tôi → đồng ý cho coder implement; các reservation dưới đây là Minor, đóng ở B6/B7/B8.

**Reservations (ai đóng, ở đâu):**
- **RES1 (coder, B6)**: `backfill_adj_close_legacy.py` phải thêm `import logging`, `import time`, `logger = logging.getLogger(__name__)` trước khi chép code §7.4 (file hiện không có — N1), + 1 unit test cho wrap.
- **RES2 (coder, B6)**: chốt hành vi khi budget còn 0 (đang là `sleep(0)` rồi retry ngay — N5) và mở rộng test budget (tiêu dần 10/20, tổng ≤300) thay vì chỉ `remaining=0.0 → sleep 0.0`.
- **RES3 (planner/coordinator, trước merge docs)**: sửa N2 (§3:103 upper đêm), N4 (L-T01 cite), N6 (DoD AC1-AC8 vs AC6 CHƯA CHẠY), và ghi chú ánh xạ §0.
- **RES4 (coder, B7/B8)**: làm rõ quy trình fail-before RED thật (N3) và bổ sung test cho phần AC7 top-level status hoặc ghi `CHƯA CHẠY` có lý do.

## Bảng đóng/mở 6 objection vòng 1 của tôi

| Vòng 1 (của tôi) | Nội dung | Revision xử lý | Kết quả | Residual |
|---|---|---|---|---|
| O1 | `backfill_adj_close_legacy` không wrap try/except | §4:119, §7.4:253-272, §1:52 | **ĐÓNG** | N1 (thiếu import) |
| O2 | classifier match số trần `'429'/'418'` | §7.2:205-224, AC3:72-76, §8.1:324 | **ĐÓNG** | Nit N7 |
| O3 | AC2 nhánh lỗi thường không assert sleep | AC2:70, §8.1:318 (revision O10) | **ĐÓNG** | — |
| O4 | Không test "rate-limit → không fallback KBS" | AC8:90-92, §8.1:326-327 (revision O5) | **ĐÓNG** | — |
| O5 | Ước lượng 3 nguồn số + citation `:2215` | §3:96-105 (revision O6) | **ĐÓNG MỘT PHẦN** | N2 |
| O6 | Fail-before RED thật | §8.1:311 (revision O11) | **ĐÓNG MỘT PHẦN** | N3 |

## Kiểm chứng chi tiết từng objection

### O1 → ĐÓNG (revision giữ số O1)
- Plan sửa: bảng §1:52 giờ ghi "legacy không có (O1)"; SCOPE §4:119; code §7.4:253-272.
- Cách xử lý: bọc trong `_fetcher_for.fetch`, log warning, `sleep 5s` nếu `VnbrokerRateLimitError`, `return None`; `classify_symbol:85-88` biến None thành `tripped`, `halts():62-69` quyết định halt.
- Khớp code thật: đúng cấu trúc — `fetch` là nơi gọi duy nhất `fetch_daily_history` (`backfill_adj_close_legacy.py:102`), và không có `except` nào trên đường `classify_symbol:85` → `_run_verification:181-183` → `handle:231/261`.
- Residual **N1**: file chỉ import `random`, `timedelta`, `Decimal`, django, market_data (`backfill_adj_close_legacy.py:6-20`) — **không có** `logging`/`logger`/`time`; code §7.4:262 dùng `logger.warning` và §7.4:264 dùng `time.sleep`, còn §7.4:272 chỉ dặn import `VnbrokerRateLimitError`.

### O2 → ĐÓNG (revision giữ số O2)
- Helper mới §7.2:205-224: không còn token số trần; check `status_code`/`status`/`code` (:213-215), `response.status_code` (:216-218), class name (:219-221), phrase list có tiền tố ngữ cảnh (:207-211).
- Test âm bắt buộc: AC3:75 và §8.1:324 gồm đúng `'timeout after 429ms'`, `'connection refused port 4290'`, `'count 418 rows'` → `rate_limited=False`.
- Nit **N7**: phrase `'code 429'`/`'error 429'` vẫn khớp chuỗi `'code 4290'`/`'error 4290'` (không thực tế như port/ms nhưng vẫn là substring); và helper cũ `market_data/vnbroker_benchmark.py:80-82` vẫn match `'429'` trần (pre-existing, ngoài đường daily — nếu muốn thống nhất thì follow-up).

### O3 → ĐÓNG (revision gọi là O10)
- AC2:70 bắt buộc "patch sleep + assert, không chỉ call_count"; §8.1:318 có test riêng `test_fetch_and_upsert_bucket_normal_error_keeps_short_backoff` assert sleep ∈ {0.5,1.0}. Không còn dựa vào `test_fetch_and_upsert_bucket_retries_with_bounded_attempts` (test cũ không assert sleep).

### O4 → ĐÓNG (revision gọi là O5)
- AC8:90-92 cụ thể: `import_module` cho KBS không được gọi; `record_provider_failure` chỉ cho VCI. Test §8.1:326 `import_module call count == 1`, :327 `== 2` cho lỗi thường.
- Khớp code: `_load_quote_class:355-370` gọi `import_module` đúng 1 lần/source; raise ở `835-838` dừng vòng `for current_source` nên KBS không tới.

### O5 → ĐÓNG MỘT PHẦN (revision gọi là O6)
- Đã đóng: trích đúng `tasks.py:2215` (§1:54, §3:97); đối chiếu đủ 3 nguồn 10800/28800/5000-15000 (§3:96-99); 28800 đúng nghĩa "possibly stuck", không phải time limit (dùng ở `scheduler_catalog.py:290`, `:463-469`; và inflight TTL `service_ops/views/scheduler.py:600-605`); CN đổi thành 6800-16800 = 5000..15000 + 1498 + 300 (đúng số học) và kết luận escalate khi ≥9000s hoặc SoftTimeLimitExceeded rõ ràng (§3:104, §8.4:348).
- Residual **N2**: §3:103 job đêm ghi "3000-6300" nhưng theo đúng công thức 2247 + (450..1500) + 300 = **2997..4047**; upper 6300 không suy ra được từ các thành phần đã nêu. Không đổi quyết định (vẫn < 10800) nhưng là số học chưa nhất quán.

### O6 → ĐÓNG MỘT PHẦN (revision gọi là O11)
- §8.1:311 bắt buộc viết test trước, lưu log RED thật (tên test + failure) trước implement, sau sửa phải xanh → đúng hướng.
- Residual **N3**: cụm "chạy trên origin/dev" vẫn mơ hồ vì test mới không tồn tại ở `origin/dev`; và với import top-level `VnbrokerRateLimitError` (§9:359), RED log sẽ là collection error của cả module chứ không phải "tên test + failure". Cần quy định rõ: viết test trong worktree, chạy TRƯỚC khi implement (hoặc checkout source origin/dev nhưng giữ test), và import trong test method để log đỏ đúng 1 test.

## Findings mới do revision (không có ở vòng 1)

| ID | Mức | Mô tả | File:line tự đọc |
|---|---|---|---|
| N1 | Minor | Code §7.4 dùng `logger`/`time` nhưng command không import (chỉ dặn import `VnbrokerRateLimitError`) | `backfill_adj_close_legacy.py:6-20` vs `PLAN:262, :264, :272` |
| N2 | Minor | Ước lượng đêm upper 6300 không khớp công thức thành phần (max 4047) | `PLAN:103` |
| N3 | Minor | Fail-before "trên origin/dev" mơ hồ; top-level import làm RED là collection error | `PLAN:311`, `PLAN:359` |
| N4 | Minor | L-T01 trích `tooling-traps.md:6` nhưng bài học nằm ở `:44` (:6 thuộc L-F04) | `PLAN:170`; `docs/LESSONS/tooling-traps.md:5, :44` |
| N5 | Minor | Budget test chỉ kiểm `remaining=0.0 → sleep 0.0`; chưa kiểm tiêu budget/tổng ≤300; khi budget hết, `sleep(0)` rồi retry ngay (mất tác dụng backoff trong 2 retry còn lại) | `PLAN:187-193`, `PLAN:317` |
| N6 | Minor | DoD "AC1-AC8 pass" mâu thuẫn AC6 mặc định CHƯA CHẠY; AC7 phần assert `BackfillExecutionRun/ServiceRunLog status=failed` ở top-level chưa có test tương ứng (test §8.1:319 chỉ kiểm re-raise ở bucket) | `PLAN:363`, `PLAN:369`, `PLAN:89`, `PLAN:319` |
| N7 | Nit | Phrase `'code 429'`/`'error 429'` khớp `'code 4290'`/`'error 4290'`; helper benchmark vẫn match `'429'` trần | `PLAN:207-211`; `vnbroker_benchmark.py:80-82` |

## Ghi chú về bảng §0 của revision (truy vết số hiệu)

§0 đánh số lại theo danh sách tổng hợp, **không khớp số objection gốc** của từng verdict: §0:15 gọi "O3 (subq) worst-case" nhưng verdict subq đánh số đó là O4 (`B3-subq.md:27`); §0:17 gọi "O5 (subq-go) no-fallback" nhưng verdict của tôi đánh số O4 (`B3-subq-go.md:18`); §0:19 "O7 (subq) AC5" ↔ subq O2 (`B3-subq.md:25`); §0:20 "O8 (subq) VPS" ↔ subq O1 (`:24`); §0:21 "O9 (subq) pre-push" ↔ subq O5 (`:28`). Nội dung đều đã được xử lý trong plan; chỉ truy vết số hiệu lệch → nên ghi chú ánh xạ thật nếu cần tra cứu.

## Ghi chú quy trình (đóng ghi chú vòng 1)

- Vòng 1 tôi ghi cặp auditor cùng family. Revision §5:153 dẫn "Owner directive 2026-12-16" (độc lập theo provider/slot, không cần khác family). Directive này có thật trong ledger: `docs/CODE_CHANGE_AUDIT_LEDGER.md:3` (Entry 764) ghi "rule mới của Owner 16/12 (độc lập theo provider/slot, không cần khác family)" ⇒ ghi chú vòng 1 đã được giải trình.
- Tuy nhiên AGENTS.md (global) vẫn còn câu HARD RULE cũ ("same model at two providers counts as ONE family") → Owner/coordinator nên cập nhật văn bản quy tắc để hết mâu thuẫn (ngoài phạm vi plan này).

## Điểm plan đúng cần giữ (sau revision)

1. Raise ở outer `except` `vnbroker_adapter.py:835-838`; inner `:824` chỉ bắt lỗi parse row.
2. Circuit fix `vnbroker_provider_health.py:167-170` đúng pattern `advisory/health.py:68-79`; không phá `record_provider_success:122-140` và `is_circuit_open:190-205`.
3. Delay 1.5 chỉ đọc ở `tasks.py:2022/2058`; KBS/default giữ 0.12.
4. Không mở rộng `_RateLimitWatcher` sang daily.
5. 403 ngoài classifier khi chưa có bằng chứng.

## Giới hạn

- **CHƯA CHẠY** test/gates trong phiên này: brief B3 chỉ cho đọc + ghi verdict; worktree không có Postgres/VPS. Mọi kết luận về test là đọc code, không phải kết quả chạy.
- Không tự đo lại VPS trong phiên này; các số runtime (image `:cutover`, KBS 40559 failures, queue backlog) là của auditor còn lại (`B3-subq.md:162-173`), tôi không xác minh lại.
- Hành vi thật của thư viện `vnbroker` khi 418/429 (exception type/message) nằm ngoài repo → classifier chỉ đúng trong giả định message/attribute surface.
- Twin repo engine: slice thuần backend Python; vòng 1 đã grep `vninvestcharts-engine` 0 match, revision không đổi phần engine.
