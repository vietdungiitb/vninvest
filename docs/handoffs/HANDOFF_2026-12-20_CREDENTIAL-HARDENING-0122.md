# HANDOFF 2026-12-20 — CREDENTIAL-HARDENING-0122 (S5b)

## (a) Trạng thái đạt được

- PR **#744 merged** vào `dev` = `a1d867f96`; compose passthrough `a4ad396b7`; deploy staging PASS; ledger Entry 778.
- Telemetry `auth_method` (chỉ thành công) ở đủ 5 điểm WS/SSE với khóa ngày TTL 14 ngày đã lên staging; flag compat mặc định `true` tường minh trong container.
- Ticket consume nguyên tử GETDEL (đã chứng minh Redis thật cross-process), dual-pepper PAT ở cả 2 đường verify với rehash-on-use fail-open.
- Dọn sạch 4 DB test sót của coder trên VPS (0 DB `test_test_credhard%` còn lại).

## (b) Việc dở + lệnh tái hiện

1. **AC4 rolling 7 ngày**: bắt đầu đếm từ ngày telemetry lên staging (20/12). Đọc tổng bằng lệnh trong runbook `docs/evidence/credential-hardening-0122/pepper-rotation-runbook.md` (khóa `core:1:metrics:provider:*:auth_method:{token|ticket}:{YYYYMMDD}` — đối chiếu tên thật trong `ws_auth_metrics.py` trước khi đọc) mỗi ngày; chỉ khi 7 ngày hợp lệ liên tiếp đều `token=0` (ngưỡng tối thiểu/ngày/surface do Owner chốt qua `WS_AUTH_DAILY_MIN_SUCCESS`) mới đề xuất tắt flag.
2. **Widget/mobile ticket-only**: workstream riêng ở repo `vninvestcharts-widget` (`alertStreamClient.ts`, `packages/mobile/src/services/realtime.ts:19`) — chưa có slice; không tắt flag khi hai consumer này chưa migrate.
3. **Rotate pepper thật**: theo runbook AC9 (thêm `CORE_PAT_PEPPER_PREVIOUS` vào env file qua compose passthrough đã có ở B9 → deploy → đếm dormant đúng mẫu §6.4 → gỡ PREVIOUS). Chưa diễn tập.
4. **Live S3/S7 thứ Hai 21/12** giữ nguyên như handoff các slice trước.

## (c) Blocker cần Owner

- Không blocker. Cần Owner chốt: (i) giá trị ngưỡng `WS_AUTH_DAILY_MIN_SUCCESS`; (ii) thời điểm mở slice widget/mobile ticket-only; (iii) thời điểm rotate pepper thật sau khi dormant=0.

## (d) Bài học mới

- Env thêm mới không tự tới container: phải có mapping `environment:` trong compose tường minh + verify bằng `printenv | wc -c` (không in giá trị secret) sau deploy — cùng một bẫy đã gặp ở S3.
- GETDEL trả raw bytes của Django serializer: quên `_serializer.loads` sẽ làm hỏng ticket auth hàng loạt dù logic trông đúng.
- Dormant gate phải tính cả PAT không đặt hạn và trạng thái `rotating`, nếu không count=0 giả và gỡ pepper cũ sẽ vô hiệu PAT còn sống.

## (e) File/branch/worktree còn lại + claim

- Worktree `D:\Mujoco Projects\wt\credential-hardening-0122` → gỡ sau commit B9 này.
- CAS claim `CREDENTIAL-HARDENING-0122` → `claim:close` sau commit này; legacy CLAIMS row → `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED baseline (25 tests mới) | FAILED đúng kỳ vọng | ImportError + 15F/4E |
| GREEN hardening 25 + AC8 153 | exit 0 | VPS :cutover |
| GETDEL Redis thật cross-process | 1 thắng / control non-atomic 2 thắng | auditor tự chạy |
| Mutation rehash/watchdog | đỏ đúng mục tiêu | |
| manage.py check / normalize-eol | OK | |
| Pre-push gate | SKIP có waiver | gate frontend/docs-sinh ngoài diff |
| Deploy + verify env container | PASS | previous rỗng, flag=true, health ok |
| AC4 số đo 7 ngày | CHƯA CHẠY | telemetry mới lên staging 20/12 |
| AC9 rotate pepper thật | CHƯA CHẠY | theo runbook khi dormant=0 |
