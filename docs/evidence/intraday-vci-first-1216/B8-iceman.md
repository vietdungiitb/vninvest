# B8 Re-audit — INTRADAY-VCI-FIRST-1216 (ghế 2, iceman)

- Độc lập theo provider/slot (Owner rule 16/12): auditor ghế 2 = `opencode/iceman-free` (slot này); coder = `opencode-go/iceman-contributor-free` (slot khác); auditor ghế 1 = `opencode-go/subq-*` (khác). Không đọc verdict B8 ghế 1 trước khi chốt.
- Gốc audit: `ab27bbeab314e0c7bdc998466038cf859301231f` (HEAD `feat/intraday-vci-first-1216`).
- Phạm vi: toàn vẹn evidence, tuân thủ scope/claim, bàn giao/ops. Không sửa code/plan.
- Bằng chứng tự đọc/lệnh (workdir `D:\Mujoco Projects\wt\intraday-vci-first-1216`):

| Lệnh | Exit | Kết quả |
|---|---:|---|
| `npm run claim:heartbeat -- --slice INTRADAY-VCI-FIRST-1216` | 0 | `[coord] heartbeat INTRADAY-VCI-FIRST-1216` |
| `git rev-parse HEAD` | 0 | `ab27bbeab314e0c7bdc998466038cf859301231f` |
| `git show --name-only --pretty="" ab27bbeab` | 0 | 3 file evidence (`gates.md`, `green_vps.txt`, `red_vps.txt`) |
| `git diff --name-only origin/dev...ab27bbeab` | 0 | 20 file (đúng SCOPE/claim, liệt kê bên dưới) |
| `git show origin/vnsc-claims:INTRADAY-VCI-FIRST-1216.json` | 0 | `status=in-progress`, agent `intraday-vci-first-1216`, branch `feat/intraday-vci-first-1216`, files gồm 5 source/test + plan/evidence/CLAIMS/CODE_CHANGE_AUDIT_LEDGER/handoffs |
| `Select-String scripts/pre-push-gate.mjs -Pattern SKIP_PRE_PUSH_GATE` | 0 | có kill-switch thật `if (process.env.SKIP_PRE_PUSH_GATE === "1")` (skip toàn bộ gate) |
| `ssh -o BatchMode=yes -o ConnectTimeout=10 root@14.225.255.47 "echo SSH_OK; docker ps ... vninvest-core-api"` | 0 | `SSH_OK` + `vninvest-core-api` đang chạy |
| Đối chiếu logs | n/a | `red_vps.txt` kết thúc `Ran 96 tests in 13.883s / FAILED (failures=9, errors=8)` (exit 1). `green_vps.txt` kết thúc `Ran 96 tests in 14.144s / FAILED (failures=7, errors=1)` (exit 1). Khớp `gates.md`. |

## 1) Đối chiếu scope / claim / diff

- `origin/dev...ab27bbeab` gồm: `docs/CLAIMS.md`, `docs/PLAN_INTRADAY_VCI_FIRST_1216.md`, 11 file evidence `docs/evidence/intraday-vci-first-1216/**` (B3 r1-r4 x2 ghế + B4 + gates/red/green), 5 file code/test (`data_ingest/tasks.py`, `data_ingest/tests/test_tasks.py`, `market_data/tests/test_vnbroker_daily_history_guard.py`, `market_data/vnbroker_adapter.py`, `market_data/vnbroker_provider_health.py`). **Không có file ngoài scope/claim.** Không đụng `docs/CODE_CHANGE_AUDIT_LEDGER.md`, `docs/handoffs/**` (trong claim nhưng chưa cần ở B7/B8 — thuộc B9).
- Realtime intervals/threshold/cooldown/soft_time_limit/PT kwargs/provider list: **không đổi**. Diff chỉ thêm warm-circuit helpers/constants mới (`WARM_CIRCUIT_FAIL_THRESHOLD`, `WARM_CIRCUIT_SKIP_TIMEOUT_SECONDS`) trong `market_data/vnbroker_provider_health.py` (tách biệt với circuit-breaker sẵn có `DEFAULT_CIRCUIT_*`); thêm import/re-export provider-circuit ở `tasks.py`; thêm skip `is_circuit_open(source)` + `_circuit_open_provider/_circuit_record_provider` trong intraday candidate/frame path của adapter; không đổi `_INTRADAY_FALLBACK_SOURCES` / daily history source list / time_limit/soft_time_limit.
- Commit ngoài branch: không. 5 commit đều trên `feat/intraday-vci-first-1216` (`67e69032a` test RED, `61bba0d4c` impl, `ab27bbeab` evidence B7); các commit B3/B4 trước đó cũng cùng branch.

## 2) Evidence gates / RED-GREEN / waiver / AC4-AC6

- `gates.md` khớp logs: RED 96 tests, 9F+8E (exit 1), 9 test mới RED đúng kỳ vọng (ImportError/AttributeError/Assertion candidate-order). GREEN 96 tests, 7F+1E (exit 1), delta = -9 (đúng 9 test mới pass), 0 regression mới.
- 8 pre-existing (7F+1E) được nêu tên + có trong log: `test_explicit_hot_only_false_restores_full_registry` (ERROR), `test_backfill_daily_prices_consumes_plan_items_with_detailed_counts` (FAIL), `test_warm_intraday_universe_applies_intraday_page_size_from_plan_window` (FAIL), `test_warm_intraday_universe_consumes_plan_items_and_persists_rows` (FAIL), `test_warm_intraday_universe_defaults_to_global_symbol_registry_when_symbols_missing` (FAIL), `test_no_timeout_when_disabled` (FAIL), `test_slow_symbol_skipped_without_blocking_chunk` (FAIL), `test_scrape_cell_task_claims_fetches_and_marks_done` (FAIL). Đều ngoài scope slice.
- Waiver `SKIP_PRE_PUSH_GATE=1`: có thật trong `scripts/pre-push-gate.mjs` (kill-switch). Ghi trong gates.md. Chấp nhận được vì có evidence.
- AC4/AC6: gates.md ghi `CHƯA CHẠY` (ops/deploy/trading window). Trung thực, đúng plan §7.5/§10.
- Makemigrations check trên VPS cutover image: gates ghi exit 0 (`No changes detected`).

## 3) Tự chạy lại tối thiểu trên VPS

- **CHƯA CHẠY (lý do cụ thể):** SSH tới `root@14.225.255.47` OK (`SSH_OK`, thấy `vninvest-core-api` chạy, image `vninvest-core-api:cutover`). Nhưng container đang chạy không có bind mount mã nguồn (`docker inspect .Mounts` = `[]`) và compose prod không lộ env-file thực (`.env*` chỉ có `*.example`; `CORE_DATABASE_URL` dùng secret interpolation). Tôi không thể tạo one-shot container an toàn với env/DB secrets đúng mà không chạm cấu hình staging/prod, và `docker exec` vào container đang chạy rồi overlay/copy code sẽ đột biến container staging (vi phạm an toàn vận hành). Vì vậy không chạy lại được theo đúng yêu cầu "container một-lần :cutover, DB tạm, dọn" mà vẫn an toàn.
- Đối chiếu độc lập thay thế đã làm: đọc RED/GREEN logs + gates.md + code + test source; counts/exit/9-test delta khớp.

## 4) N7/N8 (waiver B4) — đã đóng trong code + test

- **N7 (no circular import):** PASS. `market_data/vnbroker_provider_health.py` định nghĩa `_circuit_key_provider/_circuit_open_provider/_circuit_record_provider` (chỉ dùng Django cache/env; không import adapter). `data_ingest/tasks.py` re-export từ `market_data.vnbroker_provider_health` (`# N7 ... no adapter import`) — không tạo vòng với `vnbroker_adapter`. `vnbroker_adapter.py` import từ `market_data.vnbroker_provider_health` (module sẵn có). Test consumer `test_consumer_runtime_skips_open_provider_circuit` xanh trên GREEN.
- **N8 (empty frame không record provider failure):** PASS. `_fetch_intraday_frame` (`vnbroker_adapter.py`) chỉ record failure trong nhánh `except`; nhánh frame rỗng `return frame, source`/`continue` có comment N8 và **không** gọi `_circuit_record_provider`. Test `test_intraday_frame_empty_does_not_record_provider_failure` assert `m_rec.assert_not_called()`; `test_intraday_frame_exception_records_provider_failure` assert gọi 1 lần với `('VNM','VCI',False)` — cả hai xanh trên GREEN.

## 5) Bàn giao / ops / B9 nợ

- Plan §10 còn mở (đúng, chưa merge/đóng): ledger entry + handoff (Rule 19), claim close sau merge, ops AC4/AC6 verify tick mới / warm `warmed_up_count>0` (CHƯA CHẠY, ngoài giờ/cần trading window). B4-consensus cũng ghi ledger/claim-close thuộc B9.
- Rollback plan §9/§4: code có thể revert các điểm đã nêu; runtime mitigation giữ `data_source=VCI` là đường chính (plan §9.5). Không thấy thay đổi ngoài scope làm rollback khó hơn.
- Baseline pre-existing 7F+1E có tên trong gates.md và có exit trong RED/GREEN logs; khác baseline 5-fail/82-test cũ do module set 96 test (gates đã ghi rõ).

## Findings

- **Blocker:** 0
- **Major:** 0
- **Minor 1 (evidence/ops):** không tự rerun VPS được vì env/mount secrets không tái tạo an toàn (đã nêu lý do). Rủi ro thấp vì GREEN log khớp code/tests và delta rõ.
- **Minor 2 (B9 còn lại):** ledger/handoff/claim-close/AC4-AC6 ops verify chưa làm — đúng plan (B9). Không được đóng claim trước khi merge/verify theo Rule 19.

## Verdict B8

**PASS (0 blocker, 0 major).**

Điều kiện vận hành trước/sau merge (không phải blocker code): B9 phải hoàn tất ledger+handoff+claim close sau merge; AC4/AC6 ops verify phải chạy trong cửa sổ giao dịch và ghi `CHƯA CHẠY`/kết quả thật (không suy diễn PASS).
