# HANDOFF 2026-12-19 — VN-BROKER-312-UPGRADE-1219

## (a) Trạng thái đạt được

- PR **#743 merged** vào `dev` = `7c64f1cf1`; deploy staging PASS; container báo `vnbroker.__version__ == 3.12.0`; ledger Entry 777.
- Toàn bộ shim private API của WS đã bỏ (AST-gate + self-test gieo vi phạm trong suite); watchdog theo pha phiên; env cũ được map ở loader (staging thật không còn set env cũ).
- Backfill tick 14–16/12: 2.900/2.919 cặp đã xong trước deploy (ok 2.348 · empty 381 · skipped 171 tại mốc đó), phần còn lại đã phát hành lại sau deploy và đang chạy nền trên VPS (log `/tmp/backfill1416.log`).

## (b) Việc dở + lệnh tái hiện

1. **Chốt backfill 14–16/12**: `ssh root@14.225.255.47 'grep DONE /tmp/backfill1416.log'` — nếu chưa DONE thì xem PROGRESS cuối + circuit DNSE (`core:1:circuit:dnse:intraday_history`). Sau khi xong, đếm lại: distinct symbol có tick `dnse_system` ngày 14/15/16 (kỳ vọng ~973 mã có DailyPrice, trừ mã không giao dịch).
2. **Enrichment bars/facts cho các mã vừa bù**: chuỗi whale→session facts→synthesize bars không queue được từ shell chạy trực tiếp (broker localhost). Cần lượt synthesize riêng qua worker/broker đúng cách cho các cặp (mã, ngày) đã bù — kiểm tra `IntradayBar` 1H ngày 14–16/12 cho vài mã mẫu trước khi quyết định chạy diện rộng.
3. **Live thứ Hai 21/12** (giữ nguyên như S3/S7): AC2/AC3/AC11 trên client 3.12.0 + bật `DEPTH_CHART_WS_ENABLED` sau khi AC9 đạt.

## (c) Blocker cần Owner

- Không blocker. Lưu ý vận hành: `pip show vnbroker` trong image trả "not found" dù import thấy 3.12.0 — dùng `vnbroker.__version__` để xác minh phiên bản.

## (d) Bài học mới

- Deploy (recreate container) cắt ngang tiến trình chạy nền trong container — backfill dài hạn nên chạy theo lô idempotent hoặc ngoài container để không mất nhịp.
- AST-gate cấm private API phải bắt cả dạng gián tiếp (getattr literal, nối chuỗi hằng) và có self-test gieo vi phạm, nếu không gate chỉ mang tính trang trí.
- Watchdog theo data-frame phải theo pha phiên, nếu không nghỉ trưa/pre-open sẽ bắn giả liên tục.

## (e) File/branch/worktree còn lại + claim

- Worktree `D:\Mujoco Projects\wt\vn-broker-312-upgrade-1219` → gỡ sau commit B9 này.
- CAS claim `VN-BROKER-312-UPGRADE-1219` → `claim:close` sau commit này; legacy CLAIMS row → `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED AST-gate trên 3.11.0 | 6 vi phạm | đúng kỳ vọng |
| Targeted S3 59 tests (image 3.12.0) | OK | gồm prodpath client thật |
| AC4 full 290 | 6F+1E = baseline mở rộng | 0 đỏ mới |
| AC5 guard (V2 ON) | 2/2 OK | `test_provider_routing` treo mạng KBS từ VPS — auditor chạy đủ 31/31 |
| manage.py check | OK | |
| Mutation AST/watchdog pha | đỏ đúng mục tiêu | cả 2 auditor B8 tự làm |
| Pre-push gate | SKIP có waiver | gate frontend/docs-sinh ngoài diff |
| Deploy + verify version | PASS | `vnbroker.__version__ == 3.12.0` |
| Backfill 14–16/12 | 2.900/2.919 lúc deploy | phần còn lại đang chạy nền |
