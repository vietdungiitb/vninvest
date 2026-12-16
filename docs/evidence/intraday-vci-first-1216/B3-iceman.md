# B3 Verdict — INTRADAY-VCI-FIRST-1216 (iceman, ghế 2)

- Độc lập theo provider/slot (Owner directive 16/12): auditor ghế 2 = `opencode/iceman-free`; coordinator `opencode-go/muse-ember-1.1-free`; planner `opencode-go/beam-contributor#max`; coder dự kiến `opencode-go/iceman-contributor-free` (khác slot); auditor ghế 1 `opencode-go/subq-savant-1.4-free#max`. Không đọc verdict ghế 1 trước khi chốt.
- Đối tượng audit: `docs/PLAN_INTRADAY_VCI_FIRST_1216.md` (last change `26f63f9fc`, nội dung khớp mục tiêu audit). HEAD worktree lúc audit: `dfb9004da` (chỉ thêm verdict ghế 1, plan không đổi).
- Bằng chứng đọc trực tiếp: `packages/core/backend/src/market_data/vnbroker_adapter.py:24-27,156-167,226-246,449? (tasks)`, `packages/core/backend/src/data_ingest/tasks.py:108-159,449-506,1218-1351`, `packages/core/backend/src/market_data/global_symbol_planner.py:215-260`, `packages/core/backend/src/market_data/vnbroker_provider_health.py:144-207`, tests `packages/core/backend/src/data_ingest/tests/test_tasks.py`, `packages/core/backend/src/market_data/tests/test_vnbroker_daily_history_guard.py:75-247`, `packages/core/backend/src/market_data/tests/test_vnbroker_adapter_circuit_fallback.py:21-103`, lessons `docs/LESSONS/INDEX.md:96-118,124-139`, `docs/LESSONS/verification.md:73-87`, `docs/LESSONS/build-gates.md:19-33`, `docs/LESSONS/multi-agent-2.md:35-46`, `docs/LESSONS/tooling-traps.md:44-66`, `docs/LESSONS/backend.md:7-19`, runbook `docs/STAGING_VPS_RUNBOOK.md:442-476`, handoff baseline `docs/handoffs/HANDOFF_2026-12-16_INGEST-VCI-GUARD-1216.md:41`.

## Verdict: NEED_REVISION

Lý do: hướng sửa đúng bài toán đã đo (VCI-first, skip circuit-open provider, circuit per-(symbol,provider), ops đổi data_source/xóa cache) nhưng plan còn 4 lỗ hổng vận hành/khả thi thi hành cần đóng trước B4/B6.

## Objections (kèm file:line)

### O1 — Gate vận hành/diễn giải AC5 chưa khóa baseline pre-existing + lệch runbook VPS
- Plan AC5/§8.1 yêu cầu "Test liên quan pass..." (`docs/PLAN_INTRADAY_VCI_FIRST_1216.md:41-47,206-227`) nhưng **không ghi baseline 5 failure pre-existing** đã được đối chứng trên slice liền trước (`docs/handoffs/HANDOFF_2026-12-16_INGEST-VCI-GUARD-1216.md:41` ghi "GREEN VPS | exit 1 | 82 / 5 fail — 5 pre-existing (đối chứng base dev fail y hệt)"). Không có bảng baseline+đối chứng, coder/auditor dễ gán FAIL/exit!=0 sai hướng.
- §8.1 nói "Quy trình §7.5 + runbook §12.3..." (`docs/PLAN_INTRADAY_VCI_FIRST_1216.md:208-210`) nhưng thiếu bước bắt buộc runbook: push nhánh lên origin trước khi tạo worktree VPS (`docs/STAGING_VPS_RUNBOOK.md:445-451`), và nêu image `:cutover` trong text user-scope trong khi runbook chuẩn dùng `vninvest-core-api:staging` + mount code (`docs/STAGING_VPS_RUNBOOK.md:457-476`). Plan cũng nói "DROP WITH (FORCE)" (tốt hơn) nhưng không ghi đây là điều chỉnh có chủ đích so với runbook (`docs/STAGING_VPS_RUNBOOK.md:466-471` chỉ `DROP DATABASE`).
- **Cần sửa:** thêm bảng baseline pre-existing (tên test + bằng chứng đối chứng base dev cùng lệnh), và ghi rõ lệnh VPS chạy thật (theo §12.3, gồm push origin), image tag dùng, và lý do nếu khác runbook.

### O2 — AC3 "thread cancelled" không khả thi như viết cho future đang chạy
- Code hiện tại timeout ở `future.result(timeout=...)` rồi `executor.shutdown(wait=False, cancel_futures=True)` và return (`packages/core/backend/src/data_ingest/tasks.py:462-470`). `cancel_futures=True` chỉ hủy future chưa bắt đầu; thread đang chạy không bị kill (plan risk 2 cũng thừa nhận `docs/PLAN_INTRADAY_VCI_FIRST_1216.md:244`).
- Nhưng AC3/§8.1 yêu cầu assert `future.cancelled() or future.done()` (`docs/PLAN_INTRADAY_VCI_FIRST_1216.md:37-39,217`) — với future đang chạy bị timeout thì thường `cancelled()==False` và `done()==False` cho tới khi thread tự xong; test sẽ flaky/không chứng minh đúng ý.
- **Cần sửa:** đổi AC3 thành assertion khả kiểm: `shutdown(wait=False, cancel_futures=True)` được gọi, `_fetch_tape_with_timeout` trả `_timed_out=True` trong budget, và symbol vẫn fallback VCI trong cùng attempt (đây là hiệu ứng người dùng cần). Không yêu cầu "cancelled()" cho future đang chạy; ghi rõ giới hạn thread còn chạy nền.

### O3 — Ops mitigation mâu thuẫn nhỏ nhưng gây rủi ro vận hành
- §7.5 tiêu đề "TRƯỚC deploy" (`docs/PLAN_INTRADAY_VCI_FIRST_1216.md:185`) nhưng §8.3 nói "có thể làm TRƯỚC hoặc SAU deploy; khuyến nghị trước deploy" (`docs/PLAN_INTRADAY_VCI_FIRST_1216.md:233`). AC4 cite `§7.6` nhưng không có §7.6 (`docs/PLAN_INTRADAY_VCI_FIRST_1216.md:39-41`; mục ops thực tế là §7.5).
- Lệnh ops đã cụ thể (đổi `VnbrokerRuntimeConfig.data_source`, xóa `warm:circuit:*`, query `max(timestamp)`) (`docs/PLAN_INTRADAY_VCI_FIRST_1216.md:187-205`) và có rollback (`docs/PLAN_INTRADAY_VCI_FIRST_1216.md:203-205,80-83`) — điểm tốt. Nhưng chưa nêu **ai thực hiện** (operator/coordinator), chưa nêu **cửa sổ bắt buộc trong giờ giao dịch** cho verify AC4/AC6; ngoài giờ thì phải ghi `CHƯA CHẠY` (plan có nhắc AC6 nhưng AC4 chưa chốt).
- **Cần sửa:** thống nhất "trước hay sau deploy" (khuyến nghị trước), sửa citation §7.6→§7.5, ghi owner-role thực hiện ops, và ghi rõ "verify AC4/AC6 chỉ PASS khi chạy trong/đủ điều kiện sinh tick; ngoài giờ = CHƯA CHẠY".

### O4 — Pseudo-code §7.3 có bẫy implement (shadow biến + chưa chốt chữ ký hàm)
- §7.3 loop dùng `source` làm biến candidate rồi lại gán `source = str(tape_result.get('source') or source).strip()` (`docs/PLAN_INTRADAY_VCI_FIRST_1216.md:147-176`), làm shadow tên candidate và có thể ghi sai circuit key / logic nhánh. Cần tên khác (`resolved_source`).
- §7.3 gọi `_fetch_tape_with_timeout(..., source=source)` (`docs/PLAN_INTRADAY_VCI_FIRST_1216.md:156`) nhưng chữ ký hiện tại không có `source` (`packages/core/backend/src/data_ingest/tasks.py:449-461`) và `fetch_intraday_tape` cũng không có `source` (`packages/core/backend/src/market_data/vnbroker_adapter.py:1065-1106`). Plan có mô tả hướng refactor ở §7.3 đoạn text (`docs/PLAN_INTRADAY_VCI_FIRST_1216.md:179`) nhưng pseudo-code không nhất quán.
- **Cần sửa:** chốt chữ ký mới rõ ràng (`_fetch_tape_with_timeout(..., source=None)`, `fetch_intraday_tape(..., source=None)`, `_fetch_intraday_frame(..., source=None)`), và sửa pseudo-code không shadow biến.

## Bảng kiểm chứng citation (đã tự mở đọc)

| Citation plan | Kết quả |
|---|---|
| `vnbroker_adapter.py:156-167` candidates KBS-first rồi fallback | ĐÚNG (`packages/core/backend/src/market_data/vnbroker_adapter.py:156-167`) |
| `vnbroker_adapter.py:226-246` swallow exception, không record provider failure | ĐÚNG (`packages/core/backend/src/market_data/vnbroker_adapter.py:226-246`) |
| `tasks.py:449-471` per-symbol timeout 8s, thread leak, shutdown cancel_futures | ĐÚNG (`packages/core/backend/src/data_ingest/tasks.py:449-471`) |
| `tasks.py:114` `_DEFAULT_WARM_PER_SYMBOL_TIMEOUT_SECONDS=8` | ĐÚNG (`packages/core/backend/src/data_ingest/tasks.py:114`) |
| `tasks.py:128-159` circuit per symbol skip 24h | ĐÚNG (`packages/core/backend/src/data_ingest/tasks.py:128-159`) |
| `tasks.py:491-506` hydrate skip circuit + record fail on timeout | ĐÚNG (`packages/core/backend/src/data_ingest/tasks.py:491-506`) |
| `tasks.py:108-112` FR-03 bound 600s | ĐÚNG (`packages/core/backend/src/data_ingest/tasks.py:108-112`) |
| `global_symbol_planner.py:215-260` intraday path gọi warm_intraday_universe | ĐÚNG (`packages/core/backend/src/market_data/global_symbol_planner.py:215-260`) |
| `vnbroker_provider_health.py:178-205` is_circuit_open / OPEN->HALF_OPEN | ĐÚNG (`packages/core/backend/src/market_data/vnbroker_provider_health.py:178-207`) |
| Test path `test_vnbroker_daily_history_guard.py` có patch `is_circuit_open` | ĐÚNG (`packages/core/backend/src/market_data/tests/test_vnbroker_daily_history_guard.py:75-247`) |
| Contract test `test_vnbroker_adapter_circuit_fallback.py` tồn tại | ĐÚNG (`packages/core/backend/src/market_data/tests/test_vnbroker_adapter_circuit_fallback.py:21-103`) |
| Runbook §12.3 có DB tạm + teardown + dọn worktree | ĐÚNG nhưng plan lệch chi tiết image/push step (`docs/STAGING_VPS_RUNBOOK.md:442-476`) |

## Điểm plan đúng cần giữ

- Chẩn đúng root cause kép: candidate order ưu tiên KBS + warm circuit per-symbol gây deadlock (`packages/core/backend/src/market_data/vnbroker_adapter.py:156-167`, `packages/core/backend/src/data_ingest/tasks.py:128-159,491-506`).
- Hướng sửa đúng: skip provider khi `is_circuit_open` (đã có sẵn helper `vnbroker_provider_health.is_circuit_open`), tách circuit theo (symbol,provider), và fallback VCI trong cùng attempt.
- Có ops mitigation thực tế (đổi data_source VCI + xóa `warm:circuit:*`) — phù hợp với risk 5 của chính plan rằng KBS có thể chưa có health row nên code skip chưa đủ.
- Giữ non-goals đúng (không động interval/threshold/cooldown/queue EOD) (`docs/PLAN_INTRADAY_VCI_FIRST_1216.md:67-76,245`).
- Có rollback code + runtime (`docs/PLAN_INTRADAY_VCI_FIRST_1216.md:79-84,203-205`).

## Trả lời 5 câu hỏi trọng tâm

1. **Lesson:** không thấy vi phạm L-V04/L-G02/L-M07/L-T01/L-B01 trong bản plan; plan có nhắc L-V04/L-G02/L-B01 (`docs/PLAN_INTRADAY_VCI_FIRST_1216.md:96-109`). Cần siết thêm L-G02 ở AC4/AC6 bằng quy tắc "ngoài giờ/không có tick = CHƯA CHẠY" rõ hơn.
2. **Ops mitigation:** lệnh có đủ 3 phần (đổi config, xóa cache, verify tick) + rollback (`docs/PLAN_INTRADAY_VCI_FIRST_1216.md:187-205`) nhưng **mâu thuẫn trước/sau deploy** (§7.5 vs §8.3) và **thiếu owner/khung giờ verify**. AC6 đã ghi ngoài giờ = CHƯA CHẠY; AC4 nên ghi tương tự.
3. **Test VPS/runbook:** §12.3 đủ ý DB tạm + teardown + dọn worktree (`docs/STAGING_VPS_RUNBOOK.md:442-476`) nhưng plan phải nêu rõ push origin + image tag thực dùng; baseline 5 fail pre-existing phải được kế thừa có tên/bằng chứng (`docs/handoffs/HANDOFF_2026-12-16_INGEST-VCI-GUARD-1216.md:41`), hiện plan chưa ghi.
4. **Worst-case VCI chậm/fail:** budget vẫn nằm trong FR-03 nếu chỉ VCI timeout đơn lẻ (8s/symbol * 30 = 240s < 600s, `tasks.py:108-114,449-471`) và loop per-candidate không sleep thêm; nhưng nếu phải thử nhiều provider tuần tự sẽ cộng dồn — plan nên ghi bound worst-case rõ. `cancel_futures=True` **không dọn thread đang chạy** (chỉ cancel pending), nên leak cũ không hết ngay; cần sửa AC3 cho đúng semantics.
5. **EOD DNSE kẹt queue:** plan đã xếp non-goal/follow-up rõ (`docs/PLAN_INTRADAY_VCI_FIRST_1216.md:74,245`).

## Điều kiện để chuyển PASS/AGREE

- Đóng O1-O4 bằng chỉnh sửa plan (không cần đổi hướng kỹ thuật). Sau đó có thể AGREE nếu planner/coder xác nhận owner đóng O1-O3 tại B4/B6 và auditor xác nhận O2/O4 ở B8 bằng test evidence.
