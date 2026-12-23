# HANDOFF 2026-12-23 — DNSE-WS-LIVE-FIX-1221 (vòng 3)

## (a) Trạng thái đạt được

- PR **#751 merged** vào `dev` = `11a86503b`; deploy staging PASS; ledger Entry 783.
- Bridge chuyển sang queue `realtime_stream` (hết đói slot): sau deploy pending 200→0, lag→0, 0 dòng discard trong 2 phút đo.
- Subscribe `trade_extra` thay `trade`: side/match_type đúng từ frame thật (probe 120s: t=19/te=19, BUY 14/SELL 5, tradingSessionId "40").
- DB 23/12 có 6.737 tick `dnse_ws` (gồm backlog entry cũ — phần lớn UNKNOWN do side rỗng thời điểm đó; entry sau deploy có BUY/SELL + NormalMatch đúng).
- Depth hash VNM sống trong phiên (updated_at 14:17:48) — sẵn sàng cho AC9 của S7 khi bật flag.

## (b) Việc dở + lệnh tái hiện

1. **AC2/AC12 (S3)**: probe tăng dần trần subscriptions trên kết nối riêng trong phiên + soak một phiên trọn; theo dõi `frames_trade`, reconnect count qua log `dnse_ws task end reason=` của worker realtime-stream.
2. **S7 AC9**: bật `DEPTH_CHART_WS_ENABLED=true` trong `compose.staging.env` + recreate core-api, đối chiếu `HGETALL vninvest:depth:VNM` với response view trong phiên (lệnh ở handoff S7).
3. **Slice 4A mobile** đang chạy B6/B8 ở worktree riêng; **Slice 4B widget** và **Slice 5 closeout** (ledger dedup số Entry, commit báo cáo tổng, rotate pepper + tắt `?token=` khi đủ 7 ngày telemetry) theo văn bản audit.

## (c) Blocker cần Owner

- Không blocker. Lưu ý: độ phủ `trade_extra` mới đo trên VNM 120s phiên liên tục — theo dõi `frames_trade` vs số tick DB qua một phiên trọn trước khi mở rộng hot_symbols lên VN30.

## (d) Bài học mới

- Queue đặt sai nhầm (bridge đặt cùng queue với shard HTTP chậm) là lỗi đói tài nguyên thầm lặng: task vẫn "succeeded" nhưng không bao giờ đuổi kịp tới.
- Đổi kênh subscribe là thay đổi ngữ nghĩa dữ liệu: phải đo đếm frame hai kênh trên kết nối thật trước khi khóa quyết định.
- Nhãn nguồn (provenance) rỗng ở tầng stream làm hỏng cả dedup lẫn thống kê nguồn — kiểm tra field bắt buộc ngay tại điểm ghi stream.

## (e) File/branch/worktree còn lại + claim

- Worktree này → gỡ sau commit closeout; xóa branch local/remote đã merge.
- CAS claim `DNSE-WS-LIVE-FIX-1221` → `claim:close` sau commit này; CLAIMS row đã ghi done ở vòng trước (giữ nguyên, không thêm dòng trùng).

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED baseline (test mới) | FAILED đúng kỳ vọng | |
| GREEN targeted live-fix-3 | OK | VPS :cutover |
| B8 (beam PASS + subq-oc AGREE sau probe) | 0 blocker/major | mutation queue/side đều đỏ |
| Deploy + bridge verify | pending 0, lag 0, 0 discard | đo trực tiếp sau deploy |
| DB dnse_ws 23/12 | 6.737 rows | VNM mới nhất 14:17 ICT |
| AC2 trần/soak | CHƯA CHẠY | phiên kế tiếp |
