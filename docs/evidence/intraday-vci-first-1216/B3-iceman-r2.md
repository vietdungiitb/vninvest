# B3 Verdict vòng 2 — INTRADAY-VCI-FIRST-1216 (iceman, ghế 2)

- Độc lập theo provider/slot (Owner directive 16/12): auditor ghế 2 = `opencode/iceman-free`; coordinator `opencode-go/muse-ember-1.1-free`; planner `opencode-go/beam-contributor#max`; coder dự kiến `opencode-go/iceman-contributor-free` (khác slot); auditor ghế 1 `opencode-go/subq-savant-1.4-free#max`.
- Đối tượng: `docs/PLAN_INTRADAY_VCI_FIRST_1216.md` @ `b9c3a1ab1659a1ad4cce9488d8994508631256d9` (plan gốc `26f63f9fc` + revision B3 vòng 1). Đã đọc verdict vòng 1 của tôi (`B3-iceman.md`, `61a0dbd49`) và ghế 1 (`B3-subq-go.md`, `dfb9004da`).
- Bằng chứng tự đọc: plan `:1-349`; code `packages/core/backend/src/data_ingest/tasks.py:108-114,128-159,449-471,491-506,1218-1235`; `packages/core/backend/src/market_data/vnbroker_adapter.py:23-28,50-53,156-167,226-246,268-284,1065-1106`; `packages/core/backend/src/market_data/vnbroker_provider_health.py:178-207`; `packages/core/backend/src/market_data/models.py:276,346,361`; `packages/core/backend/src/market_data/global_symbol_planner.py:215-260`; tests `packages/core/backend/src/data_ingest/tests/test_queue_recovery_slice_c.py:151-172,174-185`; `packages/core/backend/src/market_data/tests/test_vnbroker_daily_history_guard.py:75-247`; `packages/core/backend/src/market_data/tests/test_vnbroker_adapter_circuit_fallback.py:21-103`; runbook `docs/STAGING_VPS_RUNBOOK.md:442-476`; baseline handoff `docs/handoffs/HANDOFF_2026-12-16_INGEST-VCI-GUARD-1216.md:38-41`; baseline gates VCI-GUARD `docs/evidence/ingest-vci-guard-1216/gates.md:61-65,85-93`.

## Verdict vòng 2: NEED_REVISION

Hướng kỹ thuật vẫn đúng và đa số objection được đóng; còn 2 blocker mới/do chưa đóng hết khiến B6 dễ implement sai hoặc phá test hiện có.

## Bảng đóng/mở từng objection của tôi (vòng 1)

| O# | Trạng thái | Bằng chứng |
|---|---|---|
| O1 baseline 5 failure pre-existing + runbook push-origin / image | **PARTIAL** | ĐÃ ĐÓNG: push origin trước worktree VPS (`plan:289-292`), DROP WITH (FORCE) + dọn (`plan:301`), nhắc runbook §12.3 (`plan:289`). CÒN MỞ: plan yêu cầu "tên test + commit sha" (`plan:74`) nhưng chỉ trỏ handoff line 40-41 (`docs/handoffs/HANDOFF_2026-12-16_INGEST-VCI-GUARD-1216.md:38-41`) — handoff chỉ có COUNT, không có 5 tên test/sha. 5 tên thật nằm ở `docs/evidence/ingest-vci-guard-1216/gates.md:61-65,85-93` (4 test `DataIngestBackfillTaskTests.test_backfill_daily_prices_consumes_plan_items_with_detailed_counts` / `...warm_intraday_universe_applies_intraday_page_size_from_plan_window` / `...warm_intraday_universe_consumes_plan_items_and_persists_rows` / `...warm_intraday_universe_defaults_to_global_symbol_registry_when_symbols_missing` + 1 `service_ops.tests.test_soc_tasks.ServiceOpsTasksTestCase.test_scrape_cell_task_claims_fetches_and_marks_done`), baseline sha đối chứng được B8 VCI-GUARD ghi `78020a969` (ngoài plan) — plan chưa chốt. Ảnh hưởng: AC5 vẫn có thể tranh cãi "fail nào là pre-existing". |
| O2 future.cancelled()/done() semantics | **CLOSED** | AC3 chuyển sang hiệu ứng quan sát được: `warmed_up_count==1`, `sources==['VCI']`, không `_timed_out`, `elapsed < budget` (`plan:61-63,310`); không assert cancelled/done. Phù hợp code thật `tasks.py:462-470` (shutdown cancel_futures chỉ cancel pending). |
| O3 ops trước/sau deploy + cite §7.5 + owner/cửa sổ | **MOSTLY CLOSED (minor)** | Đóng: thứ tự ops rõ 1→5 (`plan:265-283`), owner "coordinator/ops VPS" (`plan:263`), AC4 cite §7.5 (`plan:64`), DoD cite §7.5 (`plan:349`), ngoài giờ => CHƯA CHẠY (`plan:75,279`). Còn lệch nhỏ: §8.3 vẫn viết "Ops mitigation §7.5 (trước hoặc sau deploy; khuyến nghị trước...)" (`plan:324`) trong khi §7.5 đã xếp deploy là bước 4 sau ops+verify — cần 1 câu chốt để coder không làm ngược. |
| O4 shadow `source` + signature xuyên tasks/adapter | **PARTIAL / NEW BLOCKER** | Đóng phần shadow: dùng `candidate_source` / `resolved_source` (`plan:227,241-254`). CÒN BLOCKER hợp đồng chữ ký: plan nói `fetch_intraday_tape(symbol, page_size, bypass_cache)` GIỮ NGUYÊN (`plan:89,215`) nhưng lại thêm `source=` vào `_fetch_tape_with_timeout` và gọi `source=candidate_source` (`plan:231-234`). Hiện `_fetch_tape_with_timeout` gọi thẳng `fetch_intraday_tape(...)` (`tasks.py:456-461`), còn `fetch_intraday_tape` tự fetch/cache/publish (`vnbroker_adapter.py:1065-1106`) và `_fetch_intraday_frame` hiện không nhận `source` (`vnbroker_adapter.py:226-234`). Nếu giữ fetch_intraday_tape nguyên, source không đi qua được; nếu bypass fetch_intraday_tape để gọi frame trực tiếp sẽ mất publish/cache path. Plan phải chốt 1 trong 2: (A) thêm `source=None` vào `fetch_intraday_tape` + `_fetch_intraday_frame` và thread qua timeout wrapper; hoặc (B) wrapper gọi frame trực tiếp và plan nêu rõ hành vi publish/cache bị bỏ có chủ đích. |

## Findings mới (do revision vòng 1 tạo ra)

### N1 [BLOCKER] Semantics `skipped_circuit` / đếm fail phá test hiện có mà plan cam kết giữ nguyên
- Plan mới bỏ check per-symbol đầu vòng (`tasks.py:496-498` hiện có) và thay bằng check per-candidate (`plan:227-230`) cộng `skipped_circuit += 1` mỗi candidate. Test hiện có `packages/core/backend/src/data_ingest/tests/test_queue_recovery_slice_c.py:151-172` kỳ vọng sau 3 pass fail liên tiếp thì `r.get('skipped_circuit') == 1` và `failed_count == 0` (symbol bị skip 1 lần/pass). Với plan mới, cùng kịch bản sẽ tăng theo số candidate (>=1 khác kỳ vọng cũ) hoặc đếm sai.
- Plan đồng thời nói "giữ nguyên (WarmCircuitBreakerTest) — không phá callsite positional" (`plan:93,312`) và đưa module vào AC5 (`plan:69`) — mâu thuẫn trực tiếp.
- Ngoài ra `timed_out_symbols.append(symbol)` + `failed_symbols.append(symbol)` ở nhánh timeout (`plan:236-237`) và lại `failed_symbols.append(symbol)` ở cuối (`plan:256`) có thể đếm trùng symbol khi fallback hết candidate.
- **Sửa cần:** giữ semantics đếm per-symbol cho `skipped_circuit` (hoặc cập nhật test + nêu rõ đổi semantics trong plan/AC), và dedupe `failed_symbols/timed_out_symbols` theo symbol.

### N2 [MAJOR] Plan chưa khóa đủ baseline 5 tên test + sha đối chứng (yêu cầu do chính plan đặt ra)
- Plan: "Coder phân biệt đỏ mới bằng tên test + commit sha" (`plan:74`) nhưng không liệt kê tên/sha. Handoff chỉ có count (`docs/handoffs/HANDOFF_2026-12-16_INGEST-VCI-GUARD-1216.md:41`). Tên thật có trong `docs/evidence/ingest-vci-guard-1216/gates.md:61-65,85-93`.
- **Sửa cần:** chép 5 tên test + sha baseline đối chứng (ví dụ merge-base/origin/dev dùng lúc GREEN VCI-GUARD) vào plan/AC5 hoặc trỏ thẳng `docs/evidence/ingest-vci-guard-1216/gates.md`.

### N3 [MINOR] Mâu thuẫn nhỏ còn sót về thứ tự ops/deploy
- §7.5 bước 1-5 đã chốt ops trước deploy (`plan:265-281`) nhưng §8.3 còn "trước hoặc sau deploy" (`plan:324`). Nên bỏ câu "hoặc sau deploy" hoặc ghi rõ chỉ khi đã verify ops xong.

### N4 [MINOR] Image `:cutover` lệch runbook chuẩn mà không nêu lý do
- Plan chọn `vninvest-core-api:cutover` (`plan:289,298`) trong khi runbook §12.3 mặc định `vninvest-core-api:staging` và có lưu ý mount `/app` đủ cho code (không đổi deps) (`docs/STAGING_VPS_RUNBOOK.md:457-476`). Không blocking nếu cố ý, nhưng nên ghi 1 dòng lý do.

## Điểm đã đóng tốt (giữ nguyên)

- AC3 đã đo đúng hiệu ứng cần (fallback VCI, nguồn, budget, không `_timed_out`) thay vì assert thread-cancel bất khả thi (`plan:61-63`).
- Circuit split theo provider bằng hàm mới, giữ nguyên hàm cũ positional cho test hiện có (`plan:56-60,161-211`; tương thích `test_queue_recovery_slice_c.py:151-185`).
- Ops có lệnh cụ thể, selector đúng row active (`vnbroker_adapter.py:273-284`), bảng SQL đúng `market_data_intraday_tick` (`models.py:361`), rollback rõ (`plan:265-283`).
- FR-03 budget được tính lại (`plan:78-82`) và non-goals/backlog EOD giữ rõ (`plan:96-105,336`).

## Kết luận

**NEED_REVISION** (0 blocker cho hướng giải pháp, nhưng còn 2 blocker thực thi: N1 semantics/skipped_circuit + O4 chữ ký source threading; và 1 major chứng cứ baseline N2). Đóng N1, O4, N2 là đủ để lên **AGREE** vòng 2 (N3/N4 minor có thể ghi reservation cho B6).
