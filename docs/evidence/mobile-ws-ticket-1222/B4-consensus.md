# B4 Consensus — MOBILE-WS-TICKET-1222 (Slice 4A)

- **Coordinator:** `opencode-go/muse-ember-1.1-free`
- **Planner:** `opencode-go/subq-savant-1.4-free#max`
- **Worker/coder:** `opencode/muse-ember-1.1-free#max` (dự trữ iceman thay thế khi quota/tuyến chết)
- **B3 r2:** `opencode/subq-savant-1.4-free#max` AGREE+reservation R1-R5 (`B3-subq-oc-r2.md`, 5c877f60f) · `opencode-go/beam-contributor#max` AGREE+reservation N1-N3 (`B3-beam-r2.md`, ca5ad821c) — **0 blocker + 0 major** trên plan @72fb77000.
- **Plan object:** `docs/PLAN_MOBILE_WS_TICKET_1222.md` @72fb77000.

## Quyết định: PASS vào B6 (không waiver)

## Ràng buộc kèm theo cho worker

1. **Generation guard chống race (subq R1):** mỗi lần initSocket/reconnect tăng generation token; kết quả fetch ticket/socket của generation cũ khi về tới phải bị bỏ qua (không mở socket thứ hai, không leak socket). Test: fetch ticket chậm + unmount/đóng socket xảy ra giữa chừng ⇒ không có `new WebSocket` nào từ generation cũ.
2. **Planted-bug ticket cũ (subq R3):** test đếm số lần gọi `fetchWsTicket` qua các lần reconnect — mỗi attempt phải fetch ticket MỚI (không tái dùng ticket của attempt trước); mutation dùng lại ticket cũ phải làm test ĐỎ (auditor sẽ tự làm ở B8).
3. **Lệnh test chạy thật:** dùng đúng lệnh trong plan (`npx vitest run --config packages/mobile/vitest.config.ts` từ repo root sau `npm install` tại root; `check:mobile` chạy qua `--prefix packages/mobile` hoặc cd đúng thư mục — script chỉ có trong package.json của mobile). Thêm `vitest.config.ts` trong `packages/mobile` với `root: __dirname` + include `src/**/*.test.ts` như plan §6.5.
4. **Type-check:** giữ nguyên trạng thái `CHƯA XÁC MINH` (typescript chưa cài trong môi trường) — ghi đúng exit code/lệnh đã thử vào gates, không tuyên bố pass khi chưa chạy được.
5. **Timeout fetch 15s:** giữ kèm comment precedent `VNInvestClient.fetchWsTicket` trong code như plan §6.1 đã chốt.
6. **BE contract không đổi:** không sửa endpoint BE trong slice này; regression BE (ws_ticket tests) chỉ chạy nếu tiện trong cùng môi trường VPS — ghi rõ đã chạy/chưa chạy trong gates (beam R4).

## Cổng tiếp theo

- B6 worker như trên: TDD fail-before bằng vitest (fake timers cho backoff, fake ctor cho socket), type-check ghi trung thực trạng thái.
- B8: auditor1 `opencode/subq-savant-1.4-free#max` + auditor2 `opencode-go/beam-contributor#max` tự chạy lại suite + mutation ticket-cũ/race; 0 blocker + 0 major mới merge. AC6 build thiết bị thật là B9 theo plan.
