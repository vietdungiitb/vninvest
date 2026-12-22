# HANDOFF 2026-12-22 — BACKPRESSURE-OBS-0122 (S9)

## (a) Trạng thái đạt được

- PR **#745 merged** vào `dev` = `2dbcee8f6`; ledger Entry 779.
- Tách queue hoàn chỉnh ở tầng code: `realtime_catchup` (warm + WS gap), `backfill_bulk` (backfill hệ thống), guard đầu enqueue ở mọi đường bulk, SOC observability (budget %, circuit, WS, depth/lag với `lag_status` tường minh), alert 80% + silent-stall.
- B8 cuối PASS x2 sau 3 vòng (các lỗi cốt lõi queue split vô hiệu/guard chưa wire/beat test rỗng đều đã fix và mutation-kill được).

## (b) Việc dở + lệnh tái hiện

1. **Compose passthrough + deploy (làm cùng đợt DNSE-WS-LIVE-FIX-1221)**: thêm `realtime_catchup` vào `CELERY_QUEUES` của core-worker-realtime-prefetch; thêm `backfill_bulk,screener,webhooks_queue` vào `CELERY_QUEUES_BACKFILL` của core-worker trong `docker-compose.prod.yml`. Deploy xong kiểm: `docker exec vninvest-core-worker-realtime-prefetch printenv CELERY_QUEUES` (chỉ in tên biến/giá trị queue — không secret) + LLEN các queue mới trên Redis db3 sau một nhịp beat.
2. **Owner phê chuẩn allowlist 49 task default-celery**: danh sách sinh tự động ở `docs/evidence/backpressure-obs-0122/allowlist-default-celery.json` (11 nhóm lý do, `OWNER_APPROVAL_PENDING`). Nhóm này giữ nguyên hành vi cũ; phê chuẩn là xác nhận phân loại, không đổi hành vi.
3. **Sampler/alert chạy thật**: sau deploy, xem khóa metric queue depth + trạng thái sampler trên SOC endpoint; lag chỉ kết luận sau đủ 10 mẫu liên tục (sampler 60s ⇒ ~10 phút sau deploy).

## (c) Blocker cần Owner

- Cần phê chuẩn allowlist 49 task (mục b2). Không có blocker kỹ thuật khác.

## (d) Bài học mới

- `TASK_ROUTES` không có tác dụng nếu còn `queue=` override cứng ở decorator/dispatch — phải grep toàn bộ call-site khi tuyên bố "đã tách queue".
- Guard đặt trong thân task bằng tự re-enqueue làm backpressure tệ hơn (chiếm slot worker); chặn phải ở đầu enqueue (signal publish cho beat, helper cho API).
- Test beat phải đi qua `Scheduler.apply_entry` thật; mock `send_task` làm signal không bao giờ chạy và test xanh giả.

## (e) File/branch/worktree còn lại + claim

- Worktree này (`wt/backpressure-obs-0122`) → gỡ sau commit closeout trên `dev`; xóa branch local + remote đã merge.
- CAS claim `BACKPRESSURE-OBS-0122` → `claim:close` sau commit closeout; legacy CLAIMS row → `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| Targeted các vòng B6/B8 | GREEN (35→68 tests) | VPS :cutover + code mount |
| AC7 regression đối chiếu baseline | 118/118, baseline 83/83 | 0 đỏ mới (auditor tự đo) |
| Mutation queue override / beat Ignore | đỏ đúng mục tiêu | cả 3 vòng B8 |
| manage.py check | OK | |
| Pre-push gate | SKIP có waiver | gate frontend/docs-sinh ngoài diff |
| PR #745 merge | `2dbcee8f6` | không squash |
| AC8 compose/consumer | CHƯA CHẠY | làm cùng đợt deploy DNSE-WS-LIVE-FIX-1221 |
