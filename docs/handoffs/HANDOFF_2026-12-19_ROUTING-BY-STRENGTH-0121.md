# HANDOFF 2026-12-19 — ROUTING-BY-STRENGTH-0121 (S4)

## (a) Trạng thái đạt được

- PR **#740 merged** vào `dev` = `4267a3d7c`; deploy staging exit 0; ledger Entry 773 + addendum 774.
- Bảng `DOMAIN_PROVIDER_ROUTING` SSOT 8 domain, sanitizer fail-closed (DNSE cấm daily/company/financials), ma trận fallthrough/stop, kill-switch `PROVIDER_ROUTING_V2_ENABLED` (prod on / TESTING off).
- B8 vòng 2: iceman-go PASS + subq-oc AGREE (F1 fallback company/financials đóng độc lập ở cả hai ghế, mutation đỏ đúng).
- Ops: DNSE system credential đã thêm purpose `listing`; resolver trả credential OK.
- Bằng chứng sống sau deploy: metrics key `VCI:corporate_actions:success:1h` tồn tại.

## (b) Việc dở + lệnh tái hiện

1. **AC8 đầy đủ CHƯA CHẠY**: đo theo bảng §4.3 plan (budget key HGET tokens, circuit keys, metrics từng provider×domain gồm `realtime_price`/`intraday_tape_history`/`corporate_actions`/`listing`) trong cửa sổ phiên giao dịch. Lệnh Redis db3: `redis-cli -n 3 --scan --pattern "core:1:metrics:provider:*:1h"` rồi GET từng key; budget: `HGET core:1:budget:dnse:trades tokens`.
2. **AC11 p95 company/financials** với KBS-first (KBS đang IP-block từ VPS): đo latency endpoint sau deploy; kỳ vọng các call đầu chậm (timeout) tới khi circuit KBS:company mở rồi rơi VCI nhanh.
3. **Reservation B8**: F2 chain không narrow theo config; F3 tape-history entrypoint chưa qua bảng (vẫn DNSE-only đúng thiết kế nhưng chưa đi qua lookup); F5 AC6 mới kiểm key string chưa phải isolation hành vi đầy đủ; F7 hygiene số dòng tài liệu.
4. **Theo dõi metrics `empty`** của KBS/DNSE vài phiên: nếu DNSE (đầu chain intraday) hoặc KBS trả rỗng liên tục, fallback đã có sẵn trong chain — chỉ cần xác nhận qua metrics, không sửa code vội.

## (c) Blocker cần Owner

- Không blocker. S3 (DNSE WS realtime) là slice lớn tiếp theo — cần cửa sổ triển khai riêng (service độc lập, leader lock, Redis Streams) như đặc tả rev2 §8 dòng S3.

## (d) Bài học mới

- Sanitize source ≠ fallback chain: entrypoint chỉ lọc ra 1 source hợp lệ vẫn vi phạm AC chain nếu không lặp qua các provider còn lại — B8 ghế 2 bắt được điểm iceman PASS bỏ sót.
- Thêm tham số domain vào hàm resolve dùng chung phải để default None, nếu không vỡ mọi test legacy gọi không domain.
- Đổi account/quota giữa phiên audit: auditor chết quota → thay slot giữ nguyên HEAD/worktree, không tính vào vòng lỗi.
- `flint` unavailable lặp lại cả hai account: cửa sổ hiệu dụng nhỏ hơn 262k công bố — loại khỏi pool, không tốn quota re-probe.

## (e) File/branch/worktree còn lại + claim

- Worktree `D:\Mujoco Projects\wt\routing-by-strength-0121` → gỡ sau commit B9 này; xóa remote branch.
- CAS claim `ROUTING-BY-STRENGTH-0121` → `claim:close` sau commit này; legacy CLAIMS row → `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED→GREEN targeted routing (2 chế độ) | exit 0 | 37→45 test gồm resolver credentials |
| Regression matrix 304 ×2 chế độ | 12F = baseline | cùng tên ở `5b10f733d` |
| Mutation (DNSE cấm, bypass, cắt chain) | đỏ đúng mục tiêu | cả 3 mutation spot-check |
| manage.py check / makemigrations | exit 0 | |
| Pre-push gate | SKIP có waiver | gate frontend/docs-sinh ngoài diff |
| Deploy staging + verify sha | exit 0 | `4267a3d7c` |
| Ops purpose `listing` + resolver | PASS | allowed_purposes += listing |
| AC8 đầy đủ theo §4.3 | CHƯA CHẠY | một phần: corporate_actions metrics key sống |
| AC11 p95 company | CHƯA CHẠY | đo trong phiên giao dịch |
