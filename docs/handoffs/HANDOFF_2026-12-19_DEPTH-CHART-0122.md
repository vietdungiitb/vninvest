# HANDOFF 2026-12-19 — DEPTH-CHART-0122 (S7)

## (a) Trạng thái đạt được

- PR **#742 merged** vào `dev` = `1d57e8fb6`; deploy staging PASS (sha + `_QTY_KEYS` + health ok); ledger Entry 776.
- Depth view đọc Redis hash của S3, level `{price, volume, size}`, fail-closed 4 loại unavailable, flag mặc định tắt (deploy an toàn, hành vi cũ nguyên vẹn tới khi bật).
- B8 PASS x2 (hy4 + beam) với mutation bỏ size/nới stale đều đỏ; targeted 68/68 gồm integration Redis thật không skipped.

## (b) Việc dở + lệnh tái hiện (THỨ HAI 21/12 trong phiên)

1. **AC9 live**: bật `DEPTH_CHART_WS_ENABLED` qua DB/env theo đúng cơ chế của slice (đọc lại plan §5.2 + gates.md §8) sau khi S3 đã có tick top_price thật; gọi depth endpoint cho mã hot và đối chiếu từng cấp với `XRANGE`/`HGETALL vninvest:depth:VNM` trên Redis db3. Lệnh Redis: `docker exec vninvest-core-redis redis-cli -n 3 --raw HGETALL "vninvest:depth:VNM"`.
2. **Triage khi mismatch** (plan D10): hash rỗng/ticks rỗng → gap S3 writer; hash có dữ liệu nhưng view unavailable → gap parser S7 (sửa `_map_level`: thêm key qty lạ như `q` đã có tiền lệ); `updated_at` hỏng → writer; nhịp quá chậm → cân nhắc nới stale có cấu hình, ghi rõ quyết định.
3. **S3 live phần còn lại** (AC2 đơn vị trần, AC3 tick vào DB, AC11/AC12 soak) đo cùng cửa sổ thứ Hai theo handoff S3.
4. **Limitation FE enterprise** (unavailable-200 → bảng rỗng không badge do `chartEnterpriseBinding.js`): follow-up slice FE riêng ở repo widget.

## (c) Blocker cần Owner

- Không blocker. Sau S7: S5b (credential hardening) → S9 (backpressure/observability) → S10 tùy chọn; song song có slice vnbroker hardening (sửa tại nguồn + phát hành 3.12.0) đã được Owner cấp toàn quyền ngày 19/12.

## (d) Bài học mới

- Consumer thật có thể nằm trong tarball đóng gói pin ở repo (`vendor/*.tgz` d.ts), không chỉ source web — kiểm tra cả hai đường trước khi chốt response shape.
- Dữ liệu flatten bằng `str(v)` (Python repr) vào Redis Hash buộc phía đọc phải decode nhiều lớp fail-closed (json → literal_eval → raw) và không bao giờ `eval`.
- Quota free của subagent nháy/khôi phục theo phút: probe 1 dòng trước khi kết luận thay ghế auditor.

## (e) File/branch/worktree còn lại + claim

- Worktree `D:\Mujoco Projects\wt\depth-chart-0122` → gỡ ở B9 này kèm file untracked dở dang `B3-deepseek-r2.md` (auditor cũ chết quota, không phải verdict).
- CAS claim `DEPTH-CHART-0122` → `claim:close` sau commit này; legacy CLAIMS row → `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED 2 stage trên VPS | exit 1 | ImportError + assert-level |
| Targeted 68 (gồm integration Redis) | exit 0 | không skipped |
| Baseline e4b23a932 (4 module legacy) | 34/34 OK | 0 đỏ mới |
| Mutation size/stale/qty | đỏ đúng mục tiêu | cả 3 lớp |
| manage.py check / makemigrations | exit 0 | |
| Pre-push gate | SKIP có waiver | gate frontend/docs-sinh ngoài diff |
| Deploy staging + verify | exit 0 | `1d57e8fb6` |
| AC9 live top_price | CHƯA CHẠY | thứ Hai 21/12 — lệnh ở gates.md |
