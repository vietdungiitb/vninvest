# HANDOFF 2026-12-22 — DNSE-WS-LIVE-FIX-1221

## (a) Trạng thái đạt được

- PR **#747 merged** vào `dev` = `dd706d35e` (kèm compose passthrough queue S9); deploy staging PASS; ledger Entry 780.
- Live verify sau deploy (22/12 ~15:53 ICT): bridge không còn bị discard (0 dòng trong 2 phút), consumer group pending 200 → 0, lag → 0, entries-read 30.102 (đã xử lý backlog).
- DB 22/12 có **2.585 tick `source='dnse_ws'`** (VNM mới nhất 14:29 ICT, giá 53.80) — đường WS→stream→bridge→DB đã thông end-to-end.
- Backfill + synthesize bars 14–18/12 hoàn tất trước đó (tick ~128k/ngày 14–16, nến 1H đủ 5 ngày) — xem handoffs S3/S5b và Entry 777/778.

## (b) Việc dở + lệnh tái hiện

1. **AC2/AC12 của S3 (soak + đơn vị trần)**: vẫn CHƯA CHẠY đầy đủ — đo trong một phiên trọn: đếm row `source='dnse_ws'` theo giờ, `last_frame_age_seconds`, số lần reconnect (`dnse_ws task end reason=...` trong log realtime-stream), depth hash `vninvest:depth:VNM` còn sống trong phiên không.
2. **Depth S7 AC9**: kiểm hash xuất hiện trong phiên + view trả dữ liệu thật khi bật `DEPTH_CHART_WS_ENABLED` (lệnh ở handoff S7) — TTL 300s nên phải kiểm trong giờ giao dịch, không phải ngoài phiên.
3. **Consumer tích lũy**: group `dnse_ws_bridge` có nhiều consumer name do mỗi bridge task sinh tên riêng — theo dõi pending/lag là tín hiệu chính; dọn consumer chết là việc nhỏ tùy chọn.

## (c) Blocker cần Owner

- Không blocker. Còn lại của master plan: S10 (chỉ mở khi đủ điều kiện quota/parity — khuyến nghị giữ NO-GO cho tới khi có số đo ≥5 phiên ổn định), widget/mobile ticket-only (slice FE riêng ở repo widget), rotate pepper thật sau khi AC4 telemetry đủ 7 ngày (bắt đầu đếm từ 20/12).

## (d) Bài học mới

- `expire_seconds` trên beat entry là một cổng tử thầm lặng: backlog vượt ngưỡng là mất message vĩnh viễn mà log chỉ ghi chung chung "revoked".
- Test bằng fake transport che mất lỗi mapping frame thật (constructor/kênh/field) — live verification S3/S7 phải chạm client thật và frame thật trong phiên.
- Thêm field `source` phải ở MỌI điểm XADD vào cùng stream (kể cả đường publish phụ từ REST cache-miss), nếu không bridge sẽ gán nhãn mặc định sai hàng loạt.

## (e) File/branch/worktree còn lại + claim

- Worktree này + `wt/backpressure-obs-0122` → gỡ sau commit closeout; xóa branch local/remote đã merge của cả hai slice.
- CAS claim `DNSE-WS-LIVE-FIX-1221` → `claim:close` sau commit này; legacy CLAIMS row → `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED live_frames trên baseline | FAILED đúng kỳ vọng | mapping/expire |
| GREEN targeted + E2E Redis thật | OK (88 tests, E2E 1) | VPS :cutover |
| Mutation expire/mapping/source | đỏ đúng mục tiêu | cả 3 lớp |
| manage.py check | OK | |
| B8 live-fix-2 | PASS x2 (beam + iceman) | E2E Redis thật |
| Deploy staging | PASS | PR #747 |
| Bridge sau deploy | pending 0, lag 0, 0 discard | đo trực tiếp 15:53 ICT |
| DB tick dnse_ws 22/12 | 2.585 rows | VNM mới nhất 14:29 ICT |
