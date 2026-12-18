# HANDOFF 2026-12-18 — CIRCUIT-V2-0120 (S2)

## (a) Trạng thái đạt được

- PR **#738 merged** vào `dev` = `38300fbe4`; deploy staging exit 0; ledger Entry 771.
- Circuit v2 trên Redis: `core:1:circuit:{provider}:{domain}` + `__aggregate__`, classify 6 loại, `acquire_probe` owner duy nhất (gọi trước filter, cả 9 entrypoint), DB mirror chỉ transition/flush, seed atomic read-through, kill-switch OFF = legacy.
- B8 AGREE x2 (0 blocker/major); regression 235 test/8 fail giống hệt baseline `b53ebb913` (subq-oc tự chạy đối chiếu); targeted 44/44 OK; 4 mutation spot-check đỏ đúng.
- AC12 PASS: VPS @ `38300fbe4`; Redis db3 có `core:1:circuit:vci:daily`, `vci:__aggregate__`, `kbs:price_board` (half_open, failures 42957, cooldown 300s).

## (b) Việc dở + lệnh tái hiện

1. **Reservation R1 (B8 iceman)**: `fetch_daily_history`/`fetch_price_board_snapshots_batch`/`probe_provider` thiếu `finally release_probe` ở vài nhánh khi Redis lỗi lúc record — probe giữ tới TTL 180s (bounded). Follow-up: thêm try/finally per-iteration.
2. **`last_error` chưa redaction** (B8 subq reservation 3): cân nhắc cắt/ẩn credential trong exception text trước khi lưu Redis/DB.
3. **Kill-switch OFF lệch nhỏ** ở `fetch_realtime_price` empty (`vnbroker_adapter.py:733-738`): empty không record failure như legacy — parity chưa tuyệt đối khi tắt v2.
4. **Full 3-app suite** sạch 1 phiên: chưa chạy (đã chạy affected matrix 235 + đối chiếu HEAD).
5. Kiểm tra nhanh sau deploy: `docker exec vninvest-core-redis redis-cli -n 3 --scan --pattern "core:1:circuit:*"`.

## (c) Blocker cần Owner

- Không blocker. Cần quyết khi tới lượt: xử lý backlog queue cũ; gói DNSE trả phí (directive Q3 defer); KBS IP-block (VCI/DNSE đang thay thế).

## (d) Bài học mới

- Probe-token không thể đi qua API trả bool — tách `acquire_probe`/`probe_owned` ngay từ spec; mọi entrypoint ghi outcome phải qua acquire TRƯỚC filter, nếu không HALF_OPEN kẹt vĩnh viễn một cách âm thầm.
- Counter per-domain flush vào DB row per-provider bằng `GREATEST` trực tiếp sẽ nuốt increment — cần aggregate key HINCRBY + rebuild invariant.
- B3 hết vòng sửa plan: waiver có điều kiện (ràng buộc bắt buộc + B8 kiểm lại) tốt hơn loop sửa plan vô hạn.
- Lỗi hạ tầng subagent (Git refresh, lstat pwsh, hết quota) không tính vào vòng lỗi code — giữ worktree/claim, đổi slot trong pool đã probe.

## (e) File/branch/worktree còn lại + claim

- Worktree `D:\Mujoco Projects\wt\circuit-v2-0120` (branch `feat/circuit-v2-0120`) → gỡ sau commit B9 này; xóa remote branch sau merge.
- CAS claim `CIRCUIT-V2-0120` → `claim:close` sau commit này; legacy CLAIMS row → `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED VPS (test mới trên HEAD cũ) | exit 1 | ImportError, đúng kỳ vọng |
| Targeted v2 44 test | exit 0 | coder + 2 auditor B8 tự chạy lại |
| Regression matrix 235 (legacy) | 8 fail = baseline HEAD | subq-oc đối chiếu cùng labels trên `b53ebb913` |
| Mutation spot-checks (B8) | đỏ đúng mục tiêu | aggregate rebuild, probe owner, backfill gate, double-record |
| manage.py check / makemigrations --check | exit 0 | |
| Pre-push gate | SKIP có waiver | 4 FAIL ở gate frontend/docs-sinh ngoài diff |
| Deploy staging + verify | exit 0 | `38300fbe4` |
| AC12 Redis `core:1:circuit:*` | PASS | vci daily/aggregate + kbs half_open 42957 |
| Full 3-app suite | CHƯA CHẠY | affected matrix đã đối chiếu HEAD |
