# B3 verdict — BACKPRESSURE-OBS-0122 (S9) — auditor slot `opencode-go/beam-contributor#max`

> Slice: `BACKPRESSURE-OBS-0122` · Branch `feat/backpressure-obs-0122` · Worktree `D:\Mujoco Projects\wt\backpressure-obs-0122`
> Plan reviewed: `docs/PLAN_BACKPRESSURE_OBS_0122.md` @ `88381799b`.
> Auditor: `opencode-go/beam-contributor#max` (Tier-E). Coordinator: `opencode-go/muse-ember-1.1-free`. Planner: `opencode-go/subq-savant-1.4-free#max`. Coder dự kiến: `opencode/muse-ember-1.1-free#max`. Auditor1: `opencode/subq-savant-1.4-free#max`.
> Quy ước: không đọc verdict slot kia trước khi chốt. Không đọc tiếng Việt qua console shell.

## Verdict

**AGREE (with reservations R1–R4).** Plan đúng hướng, inventory queue/SOC/budget/circuit khớp code thật, rollback flag rõ. Các điểm còn lại là đánh giá số đo và nuance vận hành, không chặn plan vào B5.

---

## 1. Bảng đối chiếu số đo hiện trạng tự đo lại (Redis db3, 2026-12-20)

| Queue | Plan (2026-12-20) | Đo lại (SSH read-only) | Ghi chú |
|---|---|---|---|
| celery | 16703 | 17456 | tăng nhẹ, vẫn backlog lớn |
| realtime_prefetch | 0 | 0 | |
| realtime_scheduler | 0 | 0 | |
| realtime_stream | 0 | 0 | |
| enrichment_offhours | 55 | 58 | |
| enrichment_eod | 712 | 749 | |
| analytics_heavy | 1845 | 1937 | |
| manual_on_demand | 5365 | 5628 | > ngưỡng 1000 |
| screener | 401 | 416 | orphan (không consumer prod) |
| realtime_catchup | n/a | 0 | chưa có task/consumer |
| backfill_bulk | n/a | 0 | chưa có task/consumer |
| webhooks_queue | n/a | 0 | chưa khai báo/consumer |

Worker consumer hiện hữu (docker inspect):
- core-worker: celery,enrichment_offhours,enrichment_eod,manual_on_demand,analytics_heavy
- core-worker-realtime-prefetch: realtime_prefetch,realtime_scheduler
- core-worker-realtime-stream: realtime_stream
=> đúng plan (realtime_catchup/backfill_bulk/screener/webhooks_queue chưa consumer).

---

## 2. Đánh giá độc lập các điểm trọng tâm

### 2.1 Hiện trạng & claim "manual_on_demand 5365 ⇒ guard 1000 có tác dụng ngay" (Rủi ro #1)

- Số đo Redis db3 xác nhận backlog lớn ở celery/manual_on_demand/analytics_heavy.
- manual_on_demand chứa nhiều loại task không phải bulk (manual_*, signal detection, scrape, scheduler tier, cleanup, reconcile...). Backpressure guard chỉ áp cho backfill_bulk/enrichment_*, không áp manual_on_demand. Vì vậy depth 5628 của manual_on_demand không chứng minh backlog bulk; guard "có tác dụng ngay" chỉ đúng sau khi routing split chuyển backfill sang backfill_bulk. Plan ghi "số này là khởi điểm, hiệu chỉnh sau đo" — nên chỉnh lại câu "guard có tác dụng ngay" thành "sau khi split, backfill_bulk depth có thể lập tức vượt ngưỡng; cần đo lại sau split".
- screener orphan 416 task kẹt xác nhận plan; coordinator thêm consumer ở B9 (đang CHƯA CHẠY).

### 2.2 Tách queue & cửa sổ deploy (Rủi ro #2)

- Plan + deploy: task chưa có consumer sẽ nằm chờ trong Redis (không mất), compose passthrough do coordinator ở B9, rollback bằng QUEUE_ROUTING_SPLIT_ENABLED=false (LEGACY_ROUTE_OVERRIDES) không revert code.
- Rủi ro rolling: beat cũ có thể enqueue queue cũ trong khi worker mới chưa lên; plan ghi task nằm chờ, alert silent-stall sẽ bắt.
- Tuy nhiên plan chưa ghi rõ thứ tự B9: compose passthrough (queue mới + env) -> recreate worker/api -> verify LLEN/env -> chỉ sau đó bật split routing. Nên bổ sung thứ tự rõ trong runbook/evidence (reservation R2).

### 2.3 SOC data surface & circuit transitions (Rủi ro #3)

- Surface hiện hữu: GET /operator/soc/dataops/observability/ -> DataOpsObservabilityView kế thừa SOCBaseView (permission IsAuthenticated + IsAdminUser, throttle SOC operator read). Plan endpoint mới /operator/soc/dataops/queue-observability/ cạnh đó, cùng base view ⇒ auth/permission nhất quán.
- provider_budget.snapshot_buckets() và vnbroker_provider_health.snapshot_circuits() là helper đọc mới; plan ghi rõ "không đổi semantics, chỉ thêm helper đọc".
- Plan ghi rõ "Lịch sử transition đầy đủ CHƯA XÁC MINH (chỉ có state hiện tại + opened_at/open_count)". Không tuyên bố quá mức.

### 2.4 Alert silent-stall & worker ping (Rủi ro #4)

- Plan dùng celery_app.control.ping(timeout=1) rỗng + depth không giảm qua cửa sổ. Celery control ping được xử lý bởi worker main process, không bị chiếm bởi prefork slots bận; nên WS leader task 6,5h trên realtime_stream không làm ping rỗng giả.
- Nhưng nếu broker chậm/hiccup, ping có thể rỗng giả ⇒ silent-stall alert giả. Plan ghi CHƯA XÁC MINH live; nên bổ sung điều kiện xác nhận worker process alive qua heartbeat/metric dnse_ws:heartbeat hoặc last_frame_age_seconds trước khi alert (reservation R3).

### 2.5 Regression & AC8 (Rủi ro #5)

- Test files tồn tại: service_ops/tests/test_queue_recovery_slice_f.py, vninvest_core/tests/test_reconcile_beat_1730.py, vninvest_core/tests/test_price_migration_pause.py, market_data/tests/test_rebase_s4.py.
- Test mới test_queue_classification.py, test_queue_observability.py chưa tồn tại (MỚI) — đúng plan.
- Baseline sha c9c704e96 và baseline count CHƯA ĐO (plan ghi).
- AC8 post-deploy cần cửa sổ >= 24h sau B9 để đo manual_on_demand/celery trước-sau và silent-stall; plan ghi CHƯA CHẠY.

### 2.6 Lessons checklist (Rủi ro #6)

- L-002 multi-agent.md:19, L-M02 :94, L-005 :55, L-B01 backend.md:6, L-B02 :20, L-V01 verification.md:10, L-V04 :73, L-G02 build-gates.md:19, L-M08 multi-agent-2.md:48 — đã verify đúng nội dung (như các slice trước).
- Rollback flag QUEUE_ROUTING_SPLIT_ENABLED default true, đọc trong build_task_routes()/build_scheduler_queue_map(), env false ⇒ LEGACY_ROUTE_OVERRIDES; verify bằng manage.py shell. Test parity AC6 test_legacy_routes_when_split_disabled, test_split_routes_when_enabled.

---

## 3. Findings (reservations)

- R1 (moderate) — Số đo manual_on_demand không chứng minh guard bulk. Plan §6.2 ghi "đo manual_on_demand hiện 5365 > ngưỡng ⇒ guard có tác dụng ngay" nhưng guard áp cho backfill_bulk/enrichment_*, không phải manual_on_demand. Cần sửa thành "sau split, backfill_bulk depth có thể lập tức vượt ngưỡng; cần đo lại sau split; số hiện tại chỉ là khởi điểm". Không chặn plan.
- R2 (moderate) — Thứ tự B9 chưa rõ. Plan §6.1 ghi passthrough tối thiểu ở B9 và AC8 verify, nhưng chưa nêu rõ thứ tự: compose passthrough (queue mới + env) -> recreate worker/api -> verify LLEN/env -> chỉ sau đó bật split routing. Nên bổ sung runbook/evidence trước B9.
- R3 (moderate) — Silent-stall có thể báo giả khi broker chậm. Plan §6.4 dùng celery.control.ping(timeout=1) rỗng. Nên bổ sung điều kiện cross-check heartbeat/last_frame_age_seconds (dnse_ws metric) hoặc ping retry trước khi alert. §13 #2 đã ghi CHƯA XÁC MINH; nên đưa vào ràng buộc B6.
- R4 (minor) — webhooks_queue/screener orphan. Plan đã ghi (§5, §13 #8); coordinator thêm consumer ở B9; nếu chưa thêm, task nằm chờ (không mất) và silent-stall sẽ bắt. ghi nhận.

---

## 4. Điểm đúng cần giữ

1. Inventory 5/5 queue hiện hữu khớp code (queue_policy.py, celery.py, compose).
2. SOC surface hiện hữu + auth/permission nhất quán; endpoint mới kế bên, không UI mới.
3. Budget/circuit helper chỉ đọc, không đổi semantics; circuit history không tuyên bố quá mức.
4. Backpressure bulk defer (không drop), realtime không bao giờ drop, fail-open khi Redis lỗi.
5. Lag công thức upper-bound, CHUA_DO khi thiếu mẫu; không dùng lag để kết luận SLA.
6. Alert tái dùng UnifiedAlert convention + dedup/cooldown hiện hữu.
7. Rollback flag không revert code; compose passthrough giữ nguyên không hại.
8. Không migration DB mới.

---

## 5. Kết luận cho coordinator

Plan BACKPRESSURE-OBS-0122 đủ điều kiện vào B5. Reservations R1–R4 là đánh giá số đo/nuance vận hành và thứ tự deploy, có thể đóng trong coder step/evidence/runbook mà không chặn plan. Không có NEED_REVISION kỹ thuật; không có citation sai material; không có blocker/major.

---
*Auditor: opencode-go/beam-contributor#max · B3 independent · không đọc verdict slot kia trước khi chốt.*
