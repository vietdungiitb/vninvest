# HANDOFF 2026-12-24 — DNSE-LIVE-SOAK-1224 (Slice 2)

## (a) Trạng thái đạt được

- Slice đóng theo văn bản audit 22/12 §Slice 2 (DEC-06/DEC-08). Evidence: `docs/evidence/dnse-live-soak-1224/gates.md` (bản cuối tại `ce797bd89` + các commit câu chữ reservation). Ledger Entry 785.
- AC9 PASS (depth realtime trong phiên + fail-closed ngoài phiên; cờ `DEPTH_CHART_WS_ENABLED=true` giữ trên staging). AC2 chốt trần 100, `hot_symbols` = VN30 30 mã trong DB. AC12 PASS trọn phiên (146439 tick `dnse_ws`, dedup=0, 1 kết nối). AC10 PASS (p95 0,447ms). CONTRA-5 đóng (số SSOT + whale/facts bù đủ 5 ngày; 163 cặp thiếu có lý do ở gates §7.3).

## (b) Việc dang dở + lệnh tái hiện

1. AC9 qua HTTP có PAT thật: `GET /core/v1/realtime/depth-chart/VNM/` với PAT `market:read` — `CHƯA CHẠY` (waiver §8; chỉ đối chiếu `get_depth_snapshot`).
2. Gỡ backlog `analytics_heavy` (~2800 task beat hết hạn từ 23/12): chuỗi enqueue DEC-08 còn lại sẽ tự chạy (idempotent). Việc riêng, không thuộc slice này.
3. Slice 5 của lộ trình audit: rotate pepper khi dormant=0, tắt `?token=` khi đủ 7 ngày telemetry token=0 (DEC-02/DEC-03, sớm nhất ~27/12), sửa trùng số Entry 776/780/782, commit văn bản audit + báo cáo tổng kết. Xem `docs/handoffs/HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md` (untracked ở checkout chính, commit ở Slice 5).

## (c) Blocker cần Owner

- Không blocker cho slice này. Xác nhận lại phê chuẩn DEC-01 khi nghiệm thu cuối (đã ghi `OWNER_APPROVED` qua văn bản audit).

## (d) Bài học mới

- `subscriptions_max` của DNSE là 100 theo số kênh ở vnbroker client; VN30×2 kênh=60 nên mở rộng không cần probe kết nối thứ hai.
- Recorder trên VPS sống qua server restart của máy dev; script final-check hẹn giờ phải có đường capture thủ công thay thế (đã áp dụng 15:03).
- Queue `analytics_heavy` tồn đọng task hết hạn làm chuỗi enqueue không kịp trong ngày — chạy bù trực tiếp idempotent là đường hợp lệ khi đã ghi lý do.

## (e) File/branch/worktree còn lại + claim

- Branch `feat/dnse-live-soak-1224` → merge PR vào `dev`, xóa branch, gỡ worktree sau merge. Claim `DNSE-LIVE-SOAK-1224` đóng sau khi ledger lên `dev`.

## (f) Cổng đã chạy

| Cổng | Kết quả |
|---|---|
| B8 interim (subq + deepseek) | AGREE x2 |
| B8 cuối (subq, muse-oc, hy4, deepseek) | AGREE x4, 0 blocker |
| Đo live trong phiên (AC9/AC2/AC12/AC10) | PASS bằng số đo thật (gates.md) |
| AC9 HTTP có PAT | CHƯA CHẠY (waiver §8) |
