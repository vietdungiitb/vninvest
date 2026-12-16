# B3 r2 verdict — INGEST-VCI-GUARD-1216 (subq)

- Slice: `INGEST-VCI-GUARD-1216` (branch `feat/ingest-vci-guard-1216`)
- Đối tượng audit: `docs/PLAN_INGEST_VCI_GUARD_1216.md` @ `5d0d5d7f45fe3aeb4ddd5c3914fe93bcd6c15eca`
  (plan gốc `76a18a658` + revision vòng 1 `5d0d5d7f4`; HEAD worktree khớp đúng commit này, cây sạch).
- Đã đọc lại verdict vòng 1: `docs/evidence/ingest-vci-guard-1216/B3-subq.md` (của tôi, `c33143934`) và
  `docs/evidence/ingest-vci-guard-1216/B3-subq-go.md` (auditor slot kia, `54eea18bf`).
- Auditor: `opencode/subq-savant-1.4-free#max` (B3, độc lập, chỉ đọc)
- Ngày: 2026-12-16
- Phạm vi: chỉ đọc + ghi đúng file verdict này; không sửa plan/source. Đã chạy
  `npm run claim:heartbeat -- --slice INGEST-VCI-GUARD-1216`. BE test/gates **CHƯA CHẠY** (brief B3 chỉ cho đọc).

## VERDICT: AGREE

Toàn bộ 8 objection vòng 1 của tôi đã được đóng hoặc đóng một phần; không còn blocker/major nào. Revision cũng đóng
các objection của auditor slot kia (no-fallback KBS có AC8, AC2 assert sleep, fail-before log RED). Các điểm còn lại
là 9 thiếu sót nhỏ về chi tiết thi hành/kiểm chứng (N1-N9) không đổi AC hay kiến trúc — giao coder/coordinator đóng
theo bảng Reservations. Không NEED_REVISION vì không có mục nào làm plan không thi hành được hoặc tạo xanh giả ở
tầng plan; không REJECT.

## Bảng đóng/mở từng O vòng 1 (của tôi)

| O r1 | Trạng thái r2 | Bằng chứng revision | Ghi chú |
|---|---|---|---|
| O1 image `:cutover` + teardown race | **ĐÓNG** | PLAN:20 (ssh xác nhận), PLAN:301, :306, :309 (`CORE_DB_CONN_MAX_AGE=0` + `DROP ... WITH (FORCE)`) | đúng như đề nghị |
| O2 AC5 thiếu baseline + thiếu module mới | **ĐÓNG MỘT PHẦN** | PLAN:83 (provider-health trong AC5), PLAN:86 (baseline 4 failure), PLAN:307 (module trong lệnh) | còn N7, N8 |
| O3 legacy command không wrap | **ĐÓNG** | PLAN:13, :119, :253-272 (§7.4 bọc fetch) | còn N2 |
| O4 worst-case + SoftLimit nuốt + cascade + ước lượng | **ĐÓNG MỘT PHẦN** | PLAN:101-105 (công thức, 44940s, budget 300s, 6800-16800s), PLAN:187-193 (budget), PLAN:274-291 (§7.5), AC7 PLAN:88-89 | còn N4, N5, N6, N9; xem ghi chú số học dưới |
| O5 pre-push-gate + L-M07/L-T01 | **ĐÓNG MỘT PHẦN** | PLAN:336 (bỏ exit 0, waiver `SKIP_PRE_PUSH_GATE=1`), PLAN:157, :169 (L-M07) | L-T01 trích sai → N1 |
| O6 AC6 falsifiable + health.json + DoD | **ĐÓNG** | AC6 PLAN:87 (CHƯA CHẠY nếu không có 418/429 + health.json), DoD PLAN:369-370 (AC6 + claim close) | còn N7 |
| O7 rollback state runtime | **ĐÓNG** | PLAN:142 (circuit row giữ nguyên/không reset, delay về 0.5, không đụng PT kwargs, không migration) | |
| O8 classifier match số trần | **ĐÓNG** | PLAN:205-224 (phrase/status/type), AC3 PLAN:75, test âm PLAN:324 | |

Ghi chú số học O4: PLAN:103 nêu công thức `2247 + 450-1500 + ≤300` ⇒ 2997-4047s nhưng ghi “3000-6300s”; upper 6300
không suy ra được từ công thức (dư ~2250s). Đây là ước lượng **thận trọng** (cao hơn) nên không tạo tự tin giả.

## Findings mới do revision (N1-N9, đều Minor)

| ID | Mức | Tóm tắt | File:line |
|---|---|---|---|
| N1 | Minor | Mục L-T01 trích sai dòng và sai nội dung: PLAN:170 ghi `tooling-traps.md:6` với mô tả “citation (file, dòng, nội dung)”; thực tế `:6` là L-F04, L-T01 nằm ở `tooling-traps.md:44` (line-ending), còn nội dung “citation đúng dòng sai file” là L-T02 ở `:66` | PLAN:170 |
| N2 | Minor | Snippet §7.4 dùng `logger.warning` và `time.sleep(5.0)` nhưng `backfill_adj_close_legacy.py:1-20` không import `logging`/`time`, không có `logger`; PLAN:272 chỉ dặn import `VnbrokerRateLimitError` | PLAN:253-272 |
| N3 | Minor | Budget được “truyền ở :2022/:2058” nhưng đường thật là `_fetch_and_upsert_bucket` → `_fetch_daily_history_with_retry` tại `tasks.py:885`; signature `_fetch_and_upsert_bucket` (`:852-859`) không có trong SCOPE, trong khi test lại inject budget qua chính hàm này | PLAN:116, :187, :317 |
| N4 | Minor | AC7 đòi top-level handler đặt `BackfillExecutionRun.status='failed'` + `ServiceRunLog failed` nhưng test plan chỉ assert propagate; test sẵn có chỉ assert re-raise + clear inflight, không tạo run/log để assert status | PLAN:89, :319; `service_ops/tests/test_dataops_backfill_fixes.py:148-160` |
| N5 | Minor | SCOPE trích `tasks.py:2113-2116`; `:2113-2114` là `except Exception: pass` của block update batch, except cần sửa là `:2115-2116` (§7.5 ghi đúng `:2115`). Còn chỗ nuốt `Exception` khác trên đường chạy: progress callback `:938-948`, heartbeat `:2002-2014` | PLAN:115; `tasks.py:2113-2116` |
| N6 | Minor | Circuit cascade + queue wait vẫn chưa có trong plan: rate-limit mở circuit VCI (threshold 5) → retry skip VCI, thử KBS; khi cả 2 mở, `fetch_daily_history` trả `[]` → symbol tính “empty” (không failed) → run có thể “success” 0 dòng. §8.4 không có metric inserted rows/circuit state/queue wait | PLAN:344-349; `vnbroker_provider_health.py:38`; `vnbroker_adapter.py:33, :841-843`; `tasks.py:894-897`; `queue_policy.py:137-146` |
| N7 | Minor | DoD mâu thuẫn: PLAN:363 “AC1-AC8 pass” trong khi AC6 (PLAN:87) có thể CHƯA CHẠY; PLAN:364 “suite liệt kê pass” trong khi AC5 (PLAN:86) chấp nhận failure pre-existing | PLAN:363-364 |
| N8 | Minor | Baseline AC5 chưa bắt buộc lưu log thật per-module ở base SHA: PLAN:86 chỉ nhắc “tên test + commit sha”; PLAN:311 yêu cầu chạy origin/dev nhưng không nói lưu log vào evidence | PLAN:86, :311 |
| N9 | Minor | Budget chỉ assert ở ca exhausted (`{'remaining': 0.0}` → sleep 0.0); không assert decrement (sau 10+20 còn 270) hay tổng sleep ≤ 300 | PLAN:316-317 |

## Các mục brief yêu cầu đã kiểm

| Mục | Kết quả |
|---|---|
| §8.1 image `:cutover` + `DROP ... WITH (FORCE)` | **OK** — PLAN:301, :306, :309 |
| AC5 đủ module provider-health + baseline 4 failure pre-existing | **OK** — PLAN:83, :86, :307 |
| except riêng re-raise `SoftTimeLimitExceeded` đúng vị trí | **MỘT PHẦN** — `:931` đúng; `:2115` đúng nhưng SCOPE ghi `:2113-2116` lẫn except khác → N5 |
| AC bắt run soft-limit phải failed | **CÓ văn bản** (AC7 PLAN:89) nhưng **thiếu test** cho nửa “status failed” → N4 |
| Budget backoff 300s được assert trong test | **MỘT PHẦN** — có ca exhausted + “budget param truyền vào”, chưa assert decrement/tổng ≤ 300 → N9 |
| Rollback nêu circuit row/delay/không đụng PT kwargs | **OK** — PLAN:142 |
| AC6 ghi CHƯA CHẠY khi không có 418/429 thật + health.json | **OK** — PLAN:87 |
| DoD có AC6 + claim close | **OK** — PLAN:369-370, nhưng xem N7 |

## Điểm plan đúng cần giữ

1. **Top-level xử lý soft limit là thật** (đã đọc lại): `tasks.py:2248-2294` đặt `BackfillExecutionRun.status='failed'`,
   finalize `ServiceRunLog` failed, clear inflight rồi re-raise. `SoftTimeLimitExceeded` đã import ở `tasks.py:18`.
   Vì vậy chỉ cần chặn 2 điểm nuốt là chuỗi đi tới handler đúng.
2. **Budget backoff**: worst-case 44940s được nêu đúng (PLAN:105) và cơ chế budget `{'remaining': 300.0}` per bucket
   (PLAN:187-193) chặn tổng sleep.
3. **Ước lượng CN**: 6800-16800s = 5000-15000 + 1498 delay + 300 budget, khớp 3 nguồn (PLAN:96-104) và trung thực
   khi kết luận “có nguy cơ vượt 10800s”.
4. **AC8 hai chiều**: rate-limit không fallback KBS vs lỗi thường vẫn fallback (PLAN:90-92, test PLAN:326-327).
5. **Lessons checklist 10 mục, 9/10 trích đúng file:line** (L-T01 sai → N1).
6. **Non-goals giữ nguyên** (PLAN:126-135) và rollback đã gồm state runtime (PLAN:139-142).

## Reservations — ai đóng ở đâu

| ID | Reservation | Ai đóng | Ở bước nào |
|---|---|---|---|
| R1 | Sửa mục L-T01 thành đúng `docs/LESSONS/tooling-traps.md:44` (line-ending) hoặc đổi sang L-T02 `:66` nếu muốn ý citation | coder/planner | trước khi code (B6 brief) |
| R2 | Thêm `import logging`, `logger = logging.getLogger(__name__)`, `import time` vào legacy command | coder | B6 (cùng diff §7.4) |
| R3 | Khai báo budget param của `_fetch_and_upsert_bucket` (truyền xuống `:885`) trong SCOPE | coder | B6 |
| R4 | Thêm/đóng test assert `BackfillExecutionRun`/`ServiceRunLog` = failed khi soft limit, hoặc ghi CHƯA CHẠY cho nửa AC7 đó | coder | B7 gates |
| R5 | Thu hẹp SCOPE về `tasks.py:2115` (hoặc thêm re-raise ở `:2113` và các chỗ nuốt khác nếu muốn bảo đảm tuyệt đối) | coder | B6 |
| R6 | §8.4 thêm metric sau deploy: VCI circuit state, inserted rows vs baseline, queue wait từ `BackfillExecutionRun.started_at` | coordinator | cửa sổ ops AC6 |
| R7 | Sửa DoD: “0 failure MỚI so baseline” thay “suite pass”; tách AC6 khỏi “AC1-AC8 pass” | coordinator | trước merge |
| R8 | Lưu baseline log per-module trên `origin/dev` @ base SHA vào `docs/evidence/ingest-vci-guard-1216/` | coder | B6 fail-before |
| R9 | Assert budget decrement (10+20 → remaining 270) và/hoặc tổng sleep ≤ 300 | coder | B6 |
| R10 | Ghi nguồn “Owner directive 2026-12-16” (PLAN:153) — ví dụ ledger Entry 764 — để không mâu thuẫn HARD RULE family trong AGENTS.md | coordinator | trước merge |

## Ghi chú quy trình (ngoài kỹ thuật, không đổi verdict)

- PLAN:153 khai “Auditor độc lập theo provider/slot (Owner directive 2026-12-16)” nhưng không dẫn nguồn kiểm được.
  HARD RULE hiện hành trong AGENTS.md (global) vẫn ghi 2 auditor phải khác family. Đề nghị R10.

## Giới hạn của audit này

- **CHƯA CHẠY**: không chạy BE test/gates trong phiên B3 r2 (brief chỉ cho đọc). Mọi kết luận test là đọc code.
- **CHƯA XÁC MINH**: universe 1498 (plan tự ghi); hành vi thật của `vnbroker` khi 418/429 ngoài repo.
- Không đo lại VPS trong vòng này; số liệu bối cảnh dùng lại vòng 1 (image chỉ `:cutover`, queue 6107/15211, KBS open 40559).