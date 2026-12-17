# B8 RE-AUDIT (ghế 2) — DNSE-MEASURE-0120 (S0)

- Slot: `opencode/subq-savant-1.4-free#max` (rule provider/slot round-robin; highest reasoning variant khả dụng = `max`).
- Gốc audit: `b97eb4264` · worktree `D:\Mujoco Projects\wt\dnse-measure-0120` · branch `feat/dnse-measure-0120` (`origin/feat/dnse-measure-0120 = b97eb4264`).
- Coder: `opencode-go/iceman-contributor-free` (`0204bf7a1` test-only RED → `6e8d7137b` impl → `b97eb4264` evidence). Coordinator `opencode-go/muse-ember-1.1-free`; planner `opencode-go/subq-savant-1.4-free#max`.
- Đầu phiên: `npm run claim:heartbeat -- --slice DNSE-MEASURE-0120` exit 0; claim CAS `in-progress`.
- Độc lập: KHÔNG đọc verdict B8 của slot kia trước khi chốt. Trong lúc audit, slot kia commit `B8-muse.md` (`83d08f9b2`); tôi không mở file đó.
- Ngày: 2026-12-17 (~19:40-20:00 ICT). Chế độ: chỉ đọc + chạy lại test trên VPS + viết verdict; không sửa source/plan.

## Verdict: NEED_REVISION

0 blocker · 1 major · 6 minor.

## 1. Phạm vi, claim, branch (đối chiếu)

| Hạng mục | Kết quả |
|---|---|
| Diff `origin/dev...b97eb4264` | 15 file: 3 source + 2 test + plan + 6 evidence + CLAIMS.md |
| So với claim CAS | TẤT CẢ nằm trong `files` của claim (adapter/benchmark/provider_metrics/tests/PLAN/evidence/CLAIMS.md) |
| Ngoài scope? | KHÔNG. Không đụng `settings.py`, models, migrations, deny-list (AGENTS.md/AUDIT_LEDGER/plans/budget/package.json) |
| Commit ngoài branch? | KHÔNG: `origin/dev..b97eb4264` = 13 commit, tất cả trên `feat/dnse-measure-0120`; branch đã push đúng `b97eb4264` |
| Claim status | `in-progress` (đúng: B9 mới đóng) |
| EOL | 6 file chính: `i/lf w/lf`; numstat không có mass rewrite (L-T01 đạt) |

## 2. gates.md vs số tôi tự đo (2026-12-17)

| Gate | gates.md | Tôi đo | Kết luận |
|---|---|---|---|
| RED | 41 tests, 20 errors, exit 1 @ `0204bf7a1` | chạy 2 module test mới @ `0204bf7a1`: `Ran 21 tests ... FAILED (errors=20)` | KHỚP |
| GREEN | 41/41 OK @ `6e8d7137b`, exit 0 | chạy đủ 5 module @ `b97eb4264` trên VPS `:cutover`: `Ran 41 tests ... OK` (4.202s) | KHỚP |
| Image | `vninvest-core-api:cutover` | tồn tại (`6f2672b90cf5`) | KHỚP |
| DB tạm + teardown | CREATE/DROP `dnse_measure_0120` + `test_...`; worktree prune; `docker ps` rỗng | tự chạy 2 vòng (GREEN + RED) với DB tạm riêng; đã DROP cả hai tên; remove worktree + prune; `NO_CONTAINERS`, `NO_DB` | KHỚP |
| normalize-eol | 0 | 0 | KHỚP |
| check-experiment-env | 0 | 0 | KHỚP |
| check-multi-agent | 0 | 0 (kèm cảnh báo không chặn về các dòng CLAIMS.md cũ) | KHỚP |
| py_compile | 0 | 0 (Python 3.13 local) | KHỚP |
| manage.py check / makemigrations --check | 0 trên container | CHƯA CHẠY riêng (suite chạy được đã chứng minh settings load OK) | CHẤP NHẬN |
| Probe/AC4 | CHƯA CHẠY (ngoài giờ) | ĐÚNG: 17:40-20:00 ICT ngoài phiên 09:00-15:00; có lý do + lệnh + owner phiên sau; timestamp ghi `17:46:xx` | ĐẠT (trừ nit timestamp) |
| Secret scan | không có payload; match là policy text | tự scan diff evidence/plan: chỉ policy text, không có giá trị bí mật | KHỚP |

Lệnh GREEN tôi dùng (giống gates.md, DB riêng `b8_dnse_measure_0120`, đã dọn):
`docker run --rm --network vninvest-staging_vninvest_network -v /tmp/wt-b8-dnse/packages/core/backend:/app -e CORE_DATABASE_URL=postgresql://vninvest:<PW>@vninvest-core-db:5432/b8_dnse_measure_0120 -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:cutover manage.py test market_data.tests.test_provider_metrics market_data.tests.test_vnbroker_benchmark market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_daily_history_guard --noinput`

## 3. Reservation B4 → code (tự đọc)

| # | Kỳ vọng | Code thực tế | Kết luận |
|---|---|---|---|
| R1 | provider_effective thật từ payload + test recommendation | `_run_worker_once` lấy `payload[0]['source']`; `_provider_effective_from_payload` dùng payload source, chỉ fallback công thức khi payload không có source; `test_price_board_dnse_request_is_labeled_invalid` assert recommendation loại DNSE | ĐÓNG (phần integration test của AC3(e) → MAJOR-1) |
| R3 | timeout drain | nhánh `FuturesTimeoutError`: duyệt futures, `done()` → merge + sample thật; chưa done → sample `timeout_seconds` + `timeout_errors` | ĐÓNG |
| R4 | tách DNSE leg | `_run_dnse_intraday_leg` riêng, fields `provider_requested/effective/label_valid/status/skipped_reason/rows`; không trộn `results`/recommendation price-board | ĐÓNG (ghi chú MINOR-3) |
| R5 | company/financials outcome + reset state | record 1 lần/entrypoint (success sau subcall, error ở except); setUp test reset `_last_warn/_queue/_worker_started` | ĐÓNG MỘT PHẦN (MINOR-4) |
| n1 | as_completed invariant | drain done trước khi append timeout; test timeout deterministic (worker block 5s > as_completed 3s) | ĐÓNG |
| n3 | loại label_valid=False khỏi recommendation | `build_runtime_recommendation` filter `label_valid` (:280); test assert primary != DNSE, fallback không DNSE | ĐÓNG |
| n5 | test isolation | reset 3 state trong setUp; consumer thread cũ không bị kill | ĐÓNG MỘT PHẦN (MINOR-4) |

## 4. Findings

### MAJOR-1 — AC3(e) integration test không được implement; test hiện tại là false-green

- Plan AC3(e) (`docs/PLAN_DNSE_MEASURE_0120.md:84`) yêu cầu: patch `_load_quote_class` ghi provider được gọi thật; When `fetch_price_board_snapshots_batch([...], source='DNSE')`; Then KHÔNG hề gọi DNSE.
- Thực tế: `vnbroker_benchmark.py:17` import `_load_quote_class` nhưng KHÔNG dùng ở bất kỳ đâu trong module (grep toàn `market_data` chỉ thấy dòng import này).
- `test_vnbroker_benchmark.py:118-126` patch `market_data.vnbroker_benchmark._load_quote_class` với `side_effect=AssertionError('DNSE quote class must not be called')`, nhưng test không gọi `fetch_price_board_snapshots_batch` và symbol bị patch không bao giờ được gọi → assertion không thể chạy, test xanh vô điều kiện.
- Không có test nào khác gọi `fetch_price_board_snapshots_batch(..., source='DNSE')` (grep `tests/`).
- Đề nghị (nhỏ): thêm integration test thật (patch `market_data.vnbroker_adapter._load_quote_class` + `is_circuit_open`/config, gọi batch với `source='DNSE'`, assert quote class DNSE không được gọi), hoặc xoá patch rỗng và ghi AC3(e)-integration `CHƯA CHẠY` + lý do vào gates.md. Không giữ test gây hiểu nhầm.

### MINOR-1 — Waiver pre-push chưa đủ bằng chứng L-M07/L-G02

- 3 commit (`0204bf7a1`, `6e8d7137b`, `b97eb4264`) có `SKIP_PRE_PUSH_GATE` + lý do trong body (đạt phần "lý do trong commit body").
- Thiếu: 3 lần đo + 3 đối chứng (EOL khớp file gốc; worktree không sửa gì thêm; dev sạch ở main tree) như plan §8.1 bước 2 yêu cầu; gates.md KHÔNG liệt kê gate pre-push bị bỏ qua như `CHƯA CHẠY`.
- Tôi tự kiểm được 1 phần: worktree này không có `node_modules`; EOL các file đổi đều LF.

### MINOR-2 — Văn bản/code bị hỏng mã hoá trong evidence

- `provider_metrics.py:5-6` ("KHÔNG dùng phạt"), `:76` ("worker khA'ng bao gi??? ch???t"), `:92`, `:110` — mojibake, nên khôi phục tiếng Việt đúng.
- `PROBE_REPORT.md:5` timestamp placeholder `17:46:xx`; `:21` "uth_success"; code fence hỏng (`:33` "`ash", `:47` "`").

### MINOR-3 — R4 bookkeeping: leg chưa wired, import thừa

- `_run_dnse_intraday_leg` chỉ được test gọi, không được dùng trong report/benchmark nào (dead code ở production).
- Reservation R4 ghi "chốt tên hàm + fields, ghi vào gates" — gates.md không nhắc tới.
- `_load_quote_class` import thừa (F401) trong `vnbroker_benchmark.py`.

### MINOR-4 — R5/n5 isolation chưa trọn

- Định nghĩa success của company/financials (record 1 lần sau toàn bộ subcall, subcall tự nuốt lỗi) không được ghi vào gates.
- setUp reset `_worker_started=False` nhưng consumer thread cũ vẫn sống và đọc queue global mới → mỗi test sinh thêm consumer daemon (thread leak); `test_queue_full_drops_without_raise` không assert gì nên có thể không thực sự rơi vào trạng thái queue đầy.

### MINOR-5 — Thiếu bảng AC và baseline chi tiết trong gates.md; control case dùng sleep thật

- DoD yêu cầu "AC pass/fail"; gates.md không có bảng từng AC.
- AC5 yêu cầu bảng baseline theo từng test name + RED commit sha + exit code; gates.md nhóm theo class.
- Control case dùng `time.sleep` thật [0.1..0.5] với tolerance ±0.1 (n2; plan ghi ±0.05) → flaky risk trên VPS tải cao.

### MINOR-6 — Plan §5 chưa cập nhật auditors

- `docs/PLAN_DNSE_MEASURE_0120.md:155` vẫn `auditors: CHỜ COORDINATOR CHỐT` dù B4 đã chốt (n7/R6). Claim/evidence B4 có ghi, nhưng plan chưa sửa.

## 5. Nợ trước merge / B9 (đúng kỳ vọng)

- AC6 verify Redis thật sau deploy: CHƯA CHẠY (chưa deploy) — B9.
- Ledger entry, handoff Rule 19, claim close: chưa làm (claim `in-progress`) — B9.
- Rollback kill-switch: `_enabled()` đọc env mỗi call, có test kill-switch → tắt không cần rebuild. ĐẠT.
- Live probe AC4: CHƯA CHẠY trong giờ; owner chạy lại 2026-12-18 09:00-15:00 ICT (đủ 4 điều kiện §7.4, trừ timestamp thật).

## 6. Kết luận

- Code/runtime: đạt (GREEN 41/41 tái lập độc lập; wiring 7 entrypoint đúng; benchmark per-request + timeout sample đúng; reservation R1/R3/R4/n1/n3 đóng).
- Chặn merge: MAJOR-1 (AC3(e) integration test false-green) cần 1 commit sửa test nhỏ; các MINOR là chất lượng/tài liệu, đóng trước hoặc ghi nợ B9.
- Verdict: **NEED_REVISION** (0 blocker, 1 major, 6 minor).