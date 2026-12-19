# B4 Consensus — DNSE-WS-REALTIME-0121 (S3)

- **Coordinator:** `opencode-go/muse-ember-1.1-free`
- **Planner:** `opencode-go/beam-contributor#max`
- **Coder:** `opencode-go/iceman-contributor-free` (highest-variant: none-available)
- **B3 final:** `opencode/subq-savant-1.4-free#max` NEED_REVISION P1/P2 (`B3-subq-go-final.md`, `30de133b0`) · `opencode/hy4-flash-free#high` NEED_REVISION N1/N4 (`B3-hy4-final.md`, `c76eb3348`). Cả hai đồng thuận: P1≡N1 (dedup_key thiếu symbol), P2≡N4 (env qua compose.staging.env không tới container).
- **Đã đóng ở B3 final:** priority xuyên 2 acquire + AC6 spy tầng thật (B1), consumer group/ack-sau-ghi (B2 phần cơ chế), catch-up qua `_fetch_intraday_frame` có gate (K2), lệnh AC docker exec (K1/M2), session gate fail-closed (M3), Redis guard AC12 (M4).
- **Plan object:** `docs/PLAN_DNSE_WS_REALTIME_0121.md` @ `ed2b1f1d1` (hết 3 vòng sửa plan).

## Quyết định: WAIVER có điều kiện → vào B6

## Ràng buộc bắt buộc cho coder (thay thế đoạn plan tương ứng)

1. **Dedup key (P1/N1):** `dedup_key = f"ws:{symbol}:{stream_entry_id}"` (bắt buộc có symbol — entry ID chỉ duy nhất trong từng stream). Test: 2 symbol cùng entry ID cùng ms ⇒ cả hai vào DB; cùng symbol replay cùng entry ⇒ không trùng; 2 tick cùng tuple khác entry ⇒ cả hai.
2. **Cấu hình WS qua DB, không qua env-file (P2/N4):** đọc cấu hình WS (enabled, trần subscriptions, mốc reconnect, ngưỡng bộ nhớ...) từ DB runtime config hiện hữu (`VnbrokerRuntimeConfig` hoặc SOC domain config `service_ops` — chọn một, ghi rõ điểm đọc) với default an toàn=tắt khi chưa cấu hình; env chỉ là override thứ cấp nếu có. KHÔNG sửa file compose/entrypoint. Ops bật/tắt bằng sửa DB row ở B9 — ghi lệnh vào evidence.
3. **Consumer group hoàn chỉnh (N2):** XGROUP CREATE (MKSTREAM, id khởi tạo rõ) + XREADGROUP + XACK sau ghi DB thành công + XAUTOCLAIM xử lý pending của consumer chết; bỏ cơ chế XREAD+last_id song song trong cùng một consumer.
4. **Dedupe xuyên nguồn (N3):** tick từ REST catch-up không có stream entry ID — dedup key cho nguồn REST dùng hàm hiện hữu của repo (`dedup_key`/`assign_dedup_keys` ở tick_dedup) với prefix khác (`rest:`); ghi rõ rủi ro trùng xuyên nguồn cùng tick thật và test đo độ trùng trong kịch bản WS+REST cùng cung cấp 1 tick mẫu (kết quả ghi vào evidence, không giả định).
5. **Session gate tự đánh giá (minor subq):** WS gate tự tính cửa sổ phiên (không gọi `_in_trading_session()` vốn fail-open khi lỗi — `realtime_prefetch.py:153-155`); không xác định được cửa sổ ⇒ không kết nối (fail-closed).
6. **AC2/AC7 (N5/minor):** viết lệnh cụ thể chạy được (probe đơn vị trần + lệnh kiểm kill-switch) trong evidence; phần live tick thật vẫn dời phiên thứ Hai như plan §6.

## Cổng tiếp theo

- B6 coder như trên: code + test fake transport chạy ngay trên VPS (cuối tuần); phần live DNSE (AC2 đơn vị trần, AC3 tick thật, AC11) chờ phiên thứ Hai 21/12 — coder ghi lệnh tái hiện, B8/B9 đo thật.
- B8: 2 auditor độc lập (khác coordinator/planner/coder) tự chạy lại targeted + mutation ở tầng acquire/dedupe thật; 0 blocker + 0 major trên phần code mới được merge.
