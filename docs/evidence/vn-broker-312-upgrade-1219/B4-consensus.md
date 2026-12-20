# B4 Consensus — VN-BROKER-312-UPGRADE-1219

- **Coordinator:** `opencode-go/muse-ember-1.1-free`
- **Planner:** `opencode-go/subq-savant-1.4-free#max`
- **Worker/coder:** `opencode/muse-ember-1.1-free#max`
- **B3 r2:** `opencode/subq-savant-1.4-free#max` AGREE+reservation (`B3-subq-oc-r2.md`, 12cb2cc0c) · `opencode-go/beam-contributor#max` AGREE+reservation (`B3-beam-r2.md`, 4d6761ca8) — **0 blocker + 0 major** trên plan @61ac37509.
- **Plan object:** `docs/PLAN_VN_BROKER_312_UPGRADE_1219.md` @61ac37509.

## Quyết định: PASS vào B6 (không waiver)

## Ràng buộc kèm theo cho worker

1. **Test watchdog theo biên pha (subq-oc O5):** các ca pre-open/lunch chỉ assert trong khoảng thuộc pha lặng, hoặc reset mốc tham chiếu tại biên pha như plan đã chốt — không để test vượt biên vào Continuous rồi đỏ oan. Bao gồm ca biên 11:30:00 / 14:30:00 thuộc Continuous (đã xác minh `session_phase.py:57-62`).
2. **Env cũ `DNSE_WS_WATCHDOG_SECONDS` (subq-oc R1):** loader phải map env cũ sang key mới (hoặc cảnh báo deprecation) và worker kiểm tra env thật trên staging trước khi kết luận — tránh ngưỡng đổi 240→600 im lặng nếu VPS còn set biến cũ. Fallback cfg cũ `watchdog_seconds` trong DB nằm ở loader (chốt ở đây: loader).
3. **Đổi tên timestamp thống nhất (subq-oc R2 + beam M3):** đổi `_last_frame_ts` → `_last_data_frame_ts` ở toàn bộ usage (7 chỗ), không giữ 2 attribute song song.
4. **AST-gate fold BinOp (beam M1):** self-test gieo vi phạm phải gồm mẫu chuỗi ghép hằng (`'_message' + '_handler'`) và gate bắt được.
5. **Baseline AC4 đo trước khi sửa:** các module mới bổ sung (data_ingest tasks/backfill, cafef, corporate_actions) chưa có baseline — worker đo baseline trên VPS trước khi đổi code trong cùng phiên B6, ghi số vào gates.md.

## Cổng tiếp theo

- B6 worker như trên: nâng pin + bỏ shim + test trên VPS với image build từ requirements mới (container báo vnbroker 3.12.0).
- B8: auditor1 `opencode/subq-savant-1.4-free#max` + auditor2 `opencode-go/beam-contributor#max` tự chạy lại; 0 blocker + 0 major mới merge. Live tick thứ Hai giữ nguyên như S3/S7.
