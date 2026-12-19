# HANDOFF 2026-12-19 — DNSE-WS-REALTIME-0121 (S3)

## (a) Trạng thái đạt được

- PR **#741 merged** vào `dev` = `f815fa1e2`; deploy staging exit 0; ledger Entry 775.
- WS service code hoàn chỉnh và đã bật config DB (`extra['dnse_ws'].enabled=true`, hot symbols VNM/VCB/HPG, tối đa 50 mã/conn) — ngoài phiên fail-closed nên cuối tuần an toàn.
- B8 vòng 3: deepseek AGREE + hy4 PASS bằng client vnbroker thật trong container (frame trade qua handler → writer/upsert/ack đúng; mutation gỡ handler ⇒ 0).
- Targeted 44/44 OK, regression 125 OK (skipped=39), manage.py check PASS — trên VPS.

## (b) Việc dở + lệnh tái hiện (THỨ HAI 21/12, trong phiên)

1. **AC3 tick thật**: sau 09:00 ICT thứ Hai, kiểm stream + DB: `docker exec vninvest-core-redis redis-cli -n 3 --scan --pattern "vninvest:ticks:*"` rồi `XRANGE` thử 1 mã hot; `docker exec -w /app/src vninvest-core-api python manage.py shell -c "from market_data.models import IntradayTick; print(IntradayTick.objects.filter(symbol='VNM', source='dnse_ws').count())"` (điều chỉnh tên field source theo code hiện tại nếu khác).
2. **AC2 đơn vị trần**: theo lệnh probe trong `docs/evidence/dnse-ws-realtime-0121/gates.md` mục B9 (subscribe tăng dần kênh/mã, đọc ack/limit) — chốt `subscriptions_max` thật + đơn vị (kênh vs cặp) rồi mới nới `max_symbols_per_conn`/hot_symbols trong DB config.
3. **AC11 quan sát**: leader duy nhất (`core:1:metrics:dnse_ws:*` keys), không reconnect storm, bộ nhớ Redis (guard 512MB trong config mặc định).
4. **AC12 soak**: để qua một phiên trọn, kiểm retention MAXLEN 500/key và không phình vượt ngân sách đã tính ở plan.

## (c) Blocker cần Owner

- Không blocker trước mắt. Cần lưu ý: `_message_handler` là API private của vnbroker 3.11.0 — bất kỳ lần nâng cấp package nào cũng phải kiểm tra lại điểm gắn handler này (đã ghi ledger Entry 775).

## (d) Bài học mới

- Test bằng fake transport che mất 3 lỗi production-path cùng lúc (constructor, tên kênh, handler không gắn) — với client ngoài, test phải chạm object thật (không cần mạng) từ đầu.
- `BLOCK 0` của redis-py nghĩa là chờ vô hạn: mọi lệnh blocking trong async pump đều phải có timeout hữu hạn.
- Ghi file qua PowerShell redirect `>` làm hỏng encoding UTF-16LE (`settings.py`) — luôn ghi file bằng công cụ write/edit và kiểm null byte sau khi chạm file cấu hình lớn.
- Phân vai theo chỉ đạo Owner 19/12: 1 subq làm coder, subq còn lại làm planner (từ S7), model khác xoay vòng auditor/việc phụ.

## (e) File/branch/worktree còn lại + claim

- Worktree `D:\Mujoco Projects\wt\dnse-ws-realtime-0121` → gỡ ở B9 này kèm file untracked dở dang `B3-deepseek-r2.md` (auditor cũ chết quota, chưa bao giờ là verdict hoàn chỉnh — xóa cùng worktree có chủ đích).
- CAS claim `DNSE-WS-REALTIME-0121` → `claim:close` sau commit này; legacy CLAIMS row → `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED (baseline + test mới) | exit 1 | ImportError + handler 0 ghi |
| Targeted 44 (gồm prodpath client thật) | exit 0 | coder + 2 auditor B8 tự chạy lại |
| Regression 125 | OK skipped=39 | RC 0 |
| Mutation handler/acquire/dedup | đỏ đúng mục tiêu | cả 3 lớp |
| manage.py check / makemigrations | exit 0 | |
| Pre-push gate | SKIP có waiver | gate frontend/docs-sinh ngoài diff |
| Deploy staging + verify sha | exit 0 | `f815fa1e2` |
| Ops bật config DB + resolver | PASS | enabled=true, hot 3 mã |
| AC2/AC3/AC9/AC11/AC12 live | CHƯA CHẠY | thứ Hai 21/12 trong phiên — lệnh ở gates.md |
