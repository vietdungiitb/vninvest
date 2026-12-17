# B4 Consensus — CIRCUIT-V2-0120 (S2)

- **Coordinator:** `opencode-go/muse-ember-1.1-free`
- **Planner:** `opencode-go/beam-contributor#max`
- **Auditors B3 final:** `opencode/subq-savant-1.4-free#max` (`B3-subq-final.md`, `9a405aa21`: NEED_REVISION, 1 blocker + minors M1-M6) · `opencode/iceman-free` highest-variant: none-available (`B3-iceman-final.md`, `919f5d25c`: NEED_REVISION, 0 blocker + 3 major F1-F3 + 1 minor)
- **Plan object:** `docs/PLAN_CIRCUIT_V2_0120.md` @ `9089cc178` (revision 3/3 — hết vòng sửa plan)
- **Object đã đóng ở B3 final:** AC8 env tách legacy/v2 (subq N1 ĐÓNG), domain check↔record (subq N2 ĐÓNG), schema DB không lưu open_count/cooldown (iceman ĐÓNG), seed atomic read-through (đóng từ r3).

## Quyết định: WAIVER có điều kiện → vào B6

Lý do: cả hai auditor đều xác nhận hướng thiết kế đúng; phần còn mở là wiring/gap cụ thể ở tầng implementation, đóng được bằng ràng buộc bắt buộc cho coder + test fail-before, không cần thêm vòng sửa plan. Waiver này CHỈ có hiệu lực khi toàn bộ ràng buộc dưới đây được coder thực hiện và B8 xác nhận bằng lệnh chạy thật; thiếu một ràng buộc = B8 NEED_REVISION.

## Ràng buộc bắt buộc cho coder (B6) — thay thế các đoạn plan mâu thuẫn

1. **Probe ownership mọi entrypoint** (subq blocker): cả 9 entrypoint (intraday, daily, price_board, realtime_price, company, financials, backfill system/user, probe_provider + `fetch_intraday_tape_history`) đều qua đường `acquire_probe` trước khi record outcome. Luồng vào mỗi entrypoint: `acquire_probe()` là transition owner DUY NHẤT cho open+cooldown-hết → half_open và cấp probe; KHÔNG được check `is_circuit_open` rồi mới acquire (filter sẽ chặn trước khi tới acquire). Coder chọn hình dạng API nội bộ (helper gate) nhưng phải thỏa: HALF_OPEN ⇒ đúng 1 caller toàn hệ thống là owner và đóng/mở lại được; caller khác skip mà không đổi state.
2. **Aggregate rebuild invariant** (iceman F1): khi aggregate key (`__aggregate__`) miss nhưng domain keys còn, seed/rebuild aggregate từ domain counters theo đúng định nghĩa counter (ghi rõ công thức trong code comment + test).
3. **Exactly-once record** (iceman F2): mỗi outcome ghi đúng 1 lần HINCRBY aggregate — một call site record duy nhất trên mỗi entrypoint (adapter là owner, tasks không record trùng). Test đếm HINCRBY/increment đúng 1 cho một outcome.
4. **HALF_OPEN ở task/backfill** (iceman F3): backfill system/user và `fetch_intraday_tape_history` khi HALF_OPEN mà không phải owner ⇒ skip domain đó (không gọi provider), ghi log/metrics tương ứng; `probe_provider()` là owner path và empty ở probe ⇒ đóng mạch, không tính failure.
5. **Minors subq M1-M6** xử lý trong code/evidence khi chạm tới: seed AC10 khớp §2.6, mốc seed cooldown từ SOC config, residual R2-O9, max_retries, console test trong claim, claim note TTL probe 180s (plan thắng claim note cũ EX 30).
6. **Contextvars** (iceman minor): ghi rõ ngữ cảnh propagation qua threadpool/async trong code + test 2 thread acquire đồng thời chỉ 1 owner.

## Cổng tiếp theo

- B6 coder `opencode-go/iceman-contributor-free` (highest-variant: none-available): TDD fail-before → pass-after trên VPS staging theo plan §4/§5 (image `:cutover`, DB tạm, teardown), targeted + regression theo AC8 đã tách env.
- B8: 2 auditor độc lập (pool hiện hành) chạy lại toàn bộ số liệu, đặc biệt 6 ràng buộc trên; 0 blocker + 0 major mới được merge.
