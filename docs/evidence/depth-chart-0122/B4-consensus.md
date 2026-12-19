# B4 Consensus — DEPTH-CHART-0122 (S7)

- **Coordinator:** `opencode-go/muse-ember-1.1-free`
- **Planner:** `opencode/subq-savant-1.4-free#max`
- **Coder:** `opencode-go/subq-savant-1.4-free#max`
- **B3 r2:** `opencode/hy4-flash-free#high` AGREE+reservation (`B3-hy4-r2.md`, e5b89e134) · `opencode-go/beam-contributor#max` AGREE+reservation (`B3-beam-r2.md`, 1d53070c4) — **0 blocker + 0 major** trên plan @999ce507e. (Deepseek r1 NEED_REVISION đã được revision 1 đóng; deepseek/mimo r2 chết quota, beam thay ghế.)
- **Plan object:** `docs/PLAN_DEPTH_CHART_0122.md` @ `999ce507e`.

## Quyết định: PASS vào B6

## Ràng buộc kèm theo cho coder (từ minor B3 r2)

1. **Chuỗi qty (beam minor):** `_QTY_KEYS` bổ sung `volume` và `matchQtty` vào cuối chuỗi fallback sau `q` (qtty → quantity → q → volume → matchQtty), vẫn validate số học như cũ; ghi trong evidence nếu dữ liệu thật cho thấy key thừa.
2. **Lệnh baseline AC8 (beam N-new-1):** lệnh đối chiếu baseline không được collect module chưa tồn tại tại baseline `e4b23a932` — chỉ chạy các label tồn tại ở cả hai revision khi so sánh số fail, hoặc ghi rõ module bị loại khỏi phép so và lý do.
3. **Tên test trùng (hy4 N1):** hai ca AC4 dùng chung tên `test_partial_side_served` phải tách tên riêng cho từng ca.
4. **Timestamp tương lai gần (beam minor):** có test ca `updated_at` tương lai trong ngưỡng dung sai đã chốt của plan (kẹp/clamp theo plan) — bổ sung nếu chưa có.
5. **Cấm tuyên bố production correctness** trước AC9 live thứ Hai (R-A của hy4) trong mọi ghi chép của slice.

## Cổng tiếp theo

- B6 coder như trên: TDD fail-before trên VPS (kèm integration Redis gated đúng lệnh §9.2), regression theo baseline đã sửa (mục 2).
- B8: 2 auditor độc lập (khác coordinator/planner/coder) tự chạy lại; AC9 live chỉ kết luận sau phiên thứ Hai.
