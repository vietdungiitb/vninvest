# B4 Consensus — ROUTING-BY-STRENGTH-0121 (S4)

- **Coordinator:** `opencode-go/muse-ember-1.1-free`
- **Planner:** `opencode-go/beam-contributor#max`
- **Coder:** `opencode-go/subq-savant-1.4-free#max`
- **B3 r3:** `opencode-go/iceman-contributor-free` (none-available) AGREE+reservation (`B3-iceman-go-r3.md`, `98f74c741`) · `opencode/subq-savant-1.4-free#max` AGREE+reservation (`B3-subq-oc-r3.md`, `c0fe6fac1`) — **0 blocker + 0 major cả hai ghế**.
- **Plan object:** `docs/PLAN_ROUTING_BY_STRENGTH_0121.md` @ `948d0848a`.

## Quyết định: PASS vào B6 (không waiver)

## Ràng buộc kèm theo cho coder (từ reservation B3 r3)

1. **Routing domain của realtime_price (M1/R4):** entrypoint realtime_price dùng routing domain `price_board` (chain VCI→KBS); GIỮ NGUYÊN telemetry/circuit/budget key domain là `realtime_price` như hiện hữu — không tạo routing-domain thứ 9.
2. **Corporate contract (M2):** gắn circuit/metrics ở corporate_actions PHẢI giữ contract hiện tại normalize + raise — record xong vẫn raise, không nuốt lỗi.
3. **Chữ ký hàm (R5):** thêm tham số `domain` với default `None` cho `_normalize_supported_source` (và các hàm resolve tương tự) để legacy mode + test cũ (`test_vnbroker_console.py:82` gọi không domain) không vỡ; domain=None ⇒ hành vi legacy.
4. **Đo AC8 ở B7/B9 (R1/R2):** budget key là HASH — dùng `HGET {prefix}:budget:{bucket} tokens` (hoặc key `:day`), không dùng GET; metrics key có prefix thật `core:1:` (settings KEY_PREFIX=`core`, VERSION mặc định 1). Sửa lệnh đo trong evidence/gates theo đúng hai điểm này.
5. **Priority/reserve (R3):** ghi đúng trong code/evidence: intraday dùng priority `normal`, tape-history dùng `backfill` — cả hai không thuộc nhóm reserve được bảo vệ 35% ở S1 (chỉ realtime/catchup theo entrypoint đã wire ở S1); không tự ý đổi priority trong slice này.
6. **DNSE listing purpose (R7):** mở rộng resolver SSOT cho purpose `listing`; nếu resolver fallback common key thì DNSE system credential vẫn dùng được — ghi rõ hành vi thật trong evidence, ops bổ sung `'listing'` vào `allowed_purposes` ở bước deploy B9 và verify lại.

## Cổng tiếp theo

- B6 coder như trên: TDD fail-before trên VPS, matrix 2 chế độ (flag on cho test v2 explicit, TESTING default off), baseline `5b10f733d`.
- B8: 2 auditor độc lập (khác coordinator/planner/coder) tự chạy lại; 0 blocker + 0 major mới merge. AC8 chỉ kết luận sau deploy ở B9.
