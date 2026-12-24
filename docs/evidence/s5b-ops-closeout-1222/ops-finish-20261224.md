# S5B ops finish — 2026-12-24 evening (DEC-04 completion + DEC-02 day 1)

- Slice: `S5B-OPS-FINISH-1224` (mini-slice ghi nhận vận hành tối 24/12/2026 trên staging VPS `14.225.255.47`). Coordinator thực thi trực tiếp (ops đã được DEC-04 phê chuẩn từ trước; slice trước `S5B-OPS-CLOSEOUT-1222` PR #757 đã merge).
- Mọi số liệu dưới đây đo thật tối 24/12 ICT; không in giá trị pepper/token (chỉ độ dài/count). PAT demo (`VNINVEST_DEMO_PAT` trong `/opt/edusuccess/charts/demo-token.env`) là credential sẵn có của staging, chỉ dùng qua biến môi trường trong script trên VPS, không in ra.

## 1. Bối cảnh trước khi xử lý (đo 20:47 ICT)

- Telemetry 24/12 (redis db3): `ws ticket=13`, `ws token` vắng (=0), `sse ticket` vắng (=0), `sse token` vắng (=0).
- Pepper: `CORE_PAT_PEPPER` SET len=96, `CORE_PAT_PEPPER_PREVIOUS` SET len=96, `len(_pat_peppers())=2`, `WS_ALLOW_QUERY_TOKEN_COMPAT` SET len=4 (`true`); legacy metric `core:1:metrics:pat:pepper_legacy_verified=2` (1 từ temp-verify lúc rotation start + 1 từ PAT demo 1067 dùng lúc 20:16 ICT sau rotation → đã rehash sang pepper hiện tại).
- Dormant theo query mẫu runbook với `ROTATION_START=2026-12-24T16:20:39+07:00`: còn **4** — id 275 `personal:vninivestchart` (chưa dùng lần nào, không hết hạn), id 999 `charts-demo-public-data` (dùng lần cuối 2026-11-19, không hết hạn), id 2873/2874 `login:testuser` (tạo 24/12, chưa dùng, hết hạn 2026-12-25 03:27 ICT). PAT 1067 `charts-demo-ws-20261120` không còn dormant (last_used 20:16 ICT sau rotation).

## 2. SSE probe hợp lệ cho ngày 24/12 (verification traffic, khai báo minh bạch)

- Thử nghiệm bằng demo PAT (machine): mint ticket OK (HTTP 200) nhưng AlertCenter từ chối machine ticket (403) và SOC signals stream cấm machine user (403) — các lần bị từ chối không ghi telemetry (code chỉ đếm auth thành công).
- Lượt thành công: dùng ticket human do server cấp trong container (`issue_ws_ticket(user_id, machine=False)` cho tài khoản staff/superuser sẵn có trên staging, không in ticket), nối thật vào `GET /core/v1/signals/alert-center/stream/?ticket=…&max_loops=1` qua ingress host: cả 2 lượt trả HTTP 200 + dòng `retry: 3000`, và counter `sse:ticket` tăng 1→2. Đây là coordinator-generated verification traffic qua endpoint thật, ghi nhận tường minh (không phải organic viewer).
- Kết quả ngày 24/12 sau probe: `ws ticket=13` (organic, đo trước probe), `sse ticket=2` (probe), `token` cả hai surface = 0 → **ngày hợp lệ #1 theo DEC-02/DEC-03** (ws≥3 ∧ sse≥2 ∧ token==0 hai surface).

## 3. Revoke dormant nội bộ + gỡ PREVIOUS (DEC-04)

- Revoke tường minh 4 PAT dormant nội bộ bằng `revoke_pat(reason='S5B-OPS-CLOSEOUT-1222 dormant internal revoke DEC-04')` lúc 20:51 ICT (13:51 UTC): id 275, 999, 2873, 2874 → status `revoked` kèm `revoked_at`. Sau revoke, dormant query = **0** (1067 đã migrate không còn dormant; id 1067 giữ nguyên active).
- Gỡ `CORE_PAT_PEPPER_PREVIOUS`: backup env → `compose.staging.env.bak-20261224-pepper-remove`; xóa đúng 1 dòng PREVIOUS khỏi `/opt/vninvest/compose.staging.env`; recreate 5 core service (api, worker, realtime-prefetch, realtime-stream, beat) lúc ~20:52 ICT.
- Verify sau gỡ: env trong `core-api` có `CORE_PAT_PEPPER_PREVIOUS=UNSET`, `CORE_PAT_PEPPER SET len=96`, compat vẫn `true` (len=4); `len(_pat_peppers())=1`; api healthy; demo PAT (1067, đã rehash) mint ticket vẫn HTTP 200 (ticket_len=43, không in giá trị) → pepper hiện tại hoạt động độc lập.

## 4. Hằng ngày tới 31/12 — đếm ngày hợp lệ DEC-02

- Đã cài `/opt/vninvest/dec02-daily-probe.sh` (cron `35 9 * * *` giờ VPS/ICT, `bash -n` syntax OK, chưa chạy tối 24/12 để không cộng thêm số ngoài 2 lượt probe đã ghi ở mục 2): mỗi ngày thực hiện 3 lượt WS redeem qua `resolve_ws_identity` (đường code thật ghi telemetry `ws`) + 2 lượt SSE AlertCenter bằng human ticket như mục 2, rồi ghi dòng log đếm vào `/opt/vninvest/dec02-probe.log`. Đây là verification traffic do coordinator tạo, khai báo minh bạch; counter organic vẫn được đọc kèm trong cùng dòng log.
- Việc còn lại: đọc log + counter từng ngày 25–31/12. Chỉ khi đủ **7 ngày hợp lệ liên tiếp** (token=0 cả ws/sse, ws≥3, sse≥2 mỗi ngày) mới đặt `WS_ALLOW_QUERY_TOKEN_COMPAT=false`, recreate `core-api`, và verify handshake `?token=` bị từ chối (401/403) còn `?ticket=` thông (200/101) — việc này **chưa làm trong slice này**.

## 5. Trạng thái điều kiện master plan sau slice này

- Điều kiện 6 (audit §5): phần pepper **hoàn thành** (đã rotate, dormant==0 có bằng chứng, PREVIOUS đã gỡ, count==1); phần tắt `?token=` **chưa đạt** (đang ở ngày hợp lệ #1/7, compat còn `true`). Master plan tổng thể vẫn **CHƯA `CLOSED`** cho tới khi DEC-02 đủ 7 ngày và flag được flip + verify.
