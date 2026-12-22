# HANDOFF 2026-12-22 — DNSE-WS-PROVENANCE-FIX-1222 (Slice 1 P0)

## (a) Trạng thái đạt được

- PR **#748 merged** vào `dev` = `15ab612f0` (gồm compose passthrough `4c429e5a2`); deploy staging PASS; ledger Entry 781.
- Nhãn nguồn đã đúng: đường REST publish mang `rest_<native>` và dedup theo nội dung; WS writer giữ `dnse_ws` + dedup theo entry ID. Consumer bridge đặt tên ổn định theo host.
- Env mới đã tới container thật: `DEPTH_CHART_WS_ENABLED=false`, `DEPTH_CHART_STALE_SECONDS=60`, `QUEUE_ROUTING_SPLIT_ENABLED=true` (core-api + core-worker đã kiểm).
- Dữ liệu 22/12 đã dọn: xóa 287 row trùng do nhãn giả (giữ min id, audit trước/sau khớp mẫu 2.585/215/287), xóa 25.131 consumer chết trên 149 stream group.

## (b) Việc dở + lệnh tái hiện

1. **Verify live bằng tick WS thật (phiên kế tiếp, trong giờ khớp lệnh)**: sau 09:15 ICT, kiểm `delta(frames_trade) > 0` theo metric `core:1:metrics:dnse_ws:frames_trade` (trước/sau cách ≥10 phút) + đếm `IntradayTick(source='dnse_ws', timestamp__date=...)` tăng + `duplicate_groups == 0` bằng script AC6 ở chế độ audit. Nếu `frames_trade` vẫn 0 → đọc log throttle `frames_skipped` (in keys+msg_type) và leo thang theo ngưỡng §6(1) của văn bản audit.
2. **Slice 2 (soak + AC9 depth + AC10 + đối soát backfill)**: làm theo `HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md`_slice 2 — gồm mở rộng hot_symbols lên VN30 sau khi AC2 chốt trần thật, bật `DEPTH_CHART_WS_ENABLED=true` trên staging sau AC9 đạt trong phiên.
3. **Allowlist 49 task S9**: chờ Owner phê chuẩn (danh sách trong evidence S9) trước khi đóng master plan chính thức.

## (c) Blocker cần Owner

- Không blocker kỹ thuật. Cần Owner: (i) phê chuẩn allowlist 49 task; (ii) chốt ngưỡng `WS_AUTH_DAILY_MIN_SUCCESS` sau số đo đầu (xem handoff S5b).

## (d) Bài học mới

- Nhãn nguồn (provenance) là một phần của contract dedup: gán sai nhãn không chỉ sai số liệu mà còn đổi nhánh dedup và tạo trùng lặp âm thầm mỗi chu kỳ cache.
- Consumer name sinh theo pid tích lũy rò rỉ trong Redis group (25 nghìn consumer chết đo được) — đặt tên ổn định và dọn định kỳ là việc vận hành bắt buộc, không phải tùy chọn.

## (e) File/branch/worktree còn lại + claim

- Worktree này + `wt/backpressure-obs-0122` → gỡ sau commit closeout; xóa branch local/remote đã merge.
- CAS claim `DNSE-WS-PROVENANCE-FIX-1222` → `claim:close` sau commit này; legacy CLAIMS row → `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED baseline (assertion nhãn giả) | FAILED đúng kỳ vọng | |
| GREEN targeted 9/9 (Redis thật, 0 skipped) | exit 0 | |
| Regression 125 | OK | 0 assertion fail |
| Mutation trả lại nhãn dnse_ws | ĐỎ 3 test | cả hai auditor tự làm |
| B8 | subq PASS + nemotron AGREE | 0 blocker/major |
| Deploy + verify env | PASS | printenv không lộ secret |
| AC6 `--apply` 22/12 | xóa 287 row trùng | audit trước/sau khớp mẫu |
| Dọn consumer chết | 25.131 consumer / 149 group | idle>3600000 & pending=0 & tên cũ có pid |
| Live frames_trade>0 | CHƯA CHẠY | phiên kế tiếp (đã đóng cửa hôm nay) |
