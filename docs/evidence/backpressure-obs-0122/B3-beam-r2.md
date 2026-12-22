# B3 r2 verdict — BACKPRESSURE-OBS-0122 (S9) — auditor slot `opencode-go/beam-contributor#max`

> Slice: `BACKPRESSURE-OBS-0122` · Branch `feat/backpressure-obs-0122` · Worktree `D:\Mujoco Projects\wt\backpressure-obs-0122`
> Plan reviewed: `docs/PLAN_BACKPRESSURE_OBS_0122.md` @ `7551870b5` (revision B3 vòng 1).
> Verdict r1 của auditor này: `docs/evidence/backpressure-obs-0122/B3-beam.md` @ `d75a3b3c6`.
> Verdict r1 slot auditor1: `docs/evidence/backpressure-obs-0122/B3-subq-oc.md` @ `930d1b404` (đã đọc trước khi chốt r2).
> Auditor: `opencode-go/beam-contributor#max` (Tier-E). Coordinator: `opencode-go/muse-ember-1.1-free`. Planner: `opencode-go/subq-savant-1.4-free#max`. Coder dự kiến: `opencode/muse-ember-1.1-free#max`. Auditor1: `opencode/subq-savant-1.4-free#max`.
> Quy ước: không đọc verdict r2 slot kia trước khi chốt. Không đọc tiếng Việt qua console shell.

## Verdict r2

**AGREE (with reservations R5–R7).** Plan revision B3 vòng 1 đóng R1–R4 của auditor này và O1–O7 của auditor1. Không có blocker/major mới về thiết kế; các điểm còn lại là nuance vận hành và số đo, không chặn plan vào B5.

---

## 1. Bảng đóng reservations auditor này (R1–R4)

| # | Reservation r1 | Trạng thái r2 | Bằng chứng plan @7551870b5 |
|---|---|---|---|
| R1 | Số đo manual_on_demand không chứng minh guard bulk | **CLOSED** | §6.4 line 149 ghi rõ guard chỉ áp cho lưng enqueue MỚI vào backfill_bulk/enrichment_*, không áp manual_on_demand; backlog manual_on_demand chủ yếu ops/manual không phải bulk (§13 #8). |
| R2 | Thứ tự B9 chưa rõ | **CLOSED** | §6.7 line 177 nêu rõ 5 bước: deploy code+routing → coordinator passthrough compose + env → recreate → verify env/LLEN → xác nhận consumer → theo dõi; có thể flag false trong lúc deploy nếu cần an toàn tuyệt đối. |
| R3 | Silent-stall có thể báo giả khi broker chậm | **CLOSED (một phần)** | §6.6 line 171 thêm cross-check heartbeat `core:1:metrics:dnse_ws:heartbeat`/`last_frame_age_seconds` trước khi alert; line 170 ghi rõ ping chỉ chứng minh worker process sống, không chứng minh consumer đang xử lý (giới hạn). |
| R4 | Orphan screener/webhooks_queue consumer ở B9 | **CLOSED** | §5/#86-87, §6.1 line 103/106, §6.7/AC8 line 190 ghi rõ coordinator thêm consumer ở B9; task nằm chờ không mất và silent-stall sẽ bắt. |

---

## 2. Bảng đóng objections auditor1 (O1–O7)

| # | Objection r1 (subq-oc) | Trạng thái r2 | Bằng chứng plan @7551870b5 |
|---|---|---|---|
| O1 | Bảng phân loại thiếu 55 task default celery; allowlist chưa định nghĩa | **CLOSED** | §6.1 line 106-121: inventory tự động qua AST script `scripts/queue_task_inventory.py`, allowlist `queue_allowlist.py`, `resolve_task_queue`, AC1 control case + 0 UNCLASSIFIED; allowlist cần Owner review (§13 #3). |
| O2 | Chia queue bị vô hiệu bởi override `queue=` cứng | **CLOSED** | §6.2 line 123-131: bỏ mọi `queue=` override tại file:line đã liệt kê; TASK_ROUTES là SSOT; test parity qua `celery_app.amqp.router.route`. |
| O3 | Gap catch-up tách task mất tính tuần tự; thiếu single-flight/dedupe/factory | **CLOSED** | §6.3 line 132-141: factory `build_ws_service()`, bỏ inline, dedupe key `dnse:ws:gap:enqueued:...`, single-flight `dnse:ws:gap:inflight:...`, test 2 enqueue => 1 chay. |
| O4 | Backpressure guard không phủ mọi đường enqueue; depth helper che lỗi Redis | **CLOSED** | §6.4 line 142-151: depth helper trả `int|None` + warning + metric lỗi; hai lớp guard (interactive `guarded_enqueue` tại 5 call site + self-guard trong task bulk); fail-open có đếm. |
| O5 | Công thức budget sai đơn vị, doc token stale, không đo budget ngày | **CLOSED** | §6.5 line 152-161: refill trước khi tính (`min(capacity, tokens + max(0,now-last)*rate)`), `token_remaining_pct`/`day_remaining_pct`/`remaining_pct` đều percent; quota_per_day từ `:day` key; alert 80% = remaining_pct <= 20. |
| O6 | Lag không còn upper-bound khi thiếu mẫu; CHUA_DO không có field; ping không bắt worker sống mà consumer kẹt | **CLOSED** | §6.6 line 163-173: sample có timestamp `{ts}:{depth}`; lag chỉ upper-bound khi 10 mẫu liên tục (<=90s); `lag_status`/`lag_reason`/`stalled`; ping limitation ghi rõ + cross-check heartbeat; sampler heartbeat + task check_queue_alert_health trên queue khác. |
| O7 | AC7 regression thiếu test hai thư mục | **CLOSED** | AC7 line 189: bao gồm 6 module src + 5 module tests/ (`test_commercial_tasks`, `test_scheduler_management_commands`, `test_signal_materializer_schedule`, `test_tenant_lifecycle_schedule` và `test_queue_recovery_slice_d/e`). |

---

## 3. Bảng đóng reservations auditor này (R1–R4)

| # | Reservation r1 | Trạng thái r2 | Bằng chứng plan @7551870b5 |
|---|---|---|---|
| R1 | Số đo manual_on_demand không chứng minh guard bulk | **CLOSED** | §6.4 line 149 ghi rõ guard chỉ áp cho lưng enqueue MỚI vào backfill_bulk/enrichment_*, không áp manual_on_demand; backlog manual_on_demand chủ yếu ops/manual không phải bulk (§13 #8). |
| R2 | Thứ tự B9 chưa rõ | **CLOSED** | §6.7 line 177 nêu rõ 5 bước: deploy code+routing → coordinator passthrough compose + env → recreate → verify env/LLEN → xác nhận consumer → theo dõi; có thể flag false trong lúc deploy nếu cần an toàn tuyệt đối. |
| R3 | Silent-stall có thể báo giả khi broker chậm | **CLOSED (một phần)** | §6.6 line 171 thêm cross-check heartbeat `core:1:metrics:dnse_ws:heartbeat`/`last_frame_age_seconds` trước khi alert; line 170 ghi rõ ping chỉ chứng minh worker process sống, không chứng minh consumer đang xử lý (giới hạn). |
| R4 | Orphan screener/webhooks_queue consumer ở B9 | **CLOSED** | §5/#86-87, §6.1 line 103/106, §6.7/AC8 line 190 ghi rõ coordinator thêm consumer ở B9; task nằm chờ không mất và silent-stall sẽ bắt. |

---

## 4. Bảng số đo queue tự đo lại (Redis db3, 2026-12-20, SSH read-only)

| Queue | Plan rev1 | Đo lại | Ghi chú |
|---|---|---|---|
| celery | ≈17.4k | 17954 | tăng nhẹ |
| realtime_prefetch | 0 | 0 | |
| realtime_scheduler | 0 | 0 | |
| realtime_stream | 0 | 0 | |
| enrichment_offhours | 55 | 55 | |
| enrichment_eod | 712 | 771 | |
| analytics_heavy | 1845 | 1995 | |
| manual_on_demand | 5365 | 5800 | > 1000, nhưng không phải bulk |
| screener | 401 | 425 | orphan |
| realtime_catchup | n/a | 0 | |
| backfill_bulk | n/a | 0 | |
| webhooks_queue | n/a | 0 | |

Worker consumer hiện hữu (docker inspect): core-worker `celery,enrichment_offhours,enrichment_eod,manual_on_demand,analytics_heavy`; realtime-prefetch `realtime_prefetch,realtime_scheduler`; realtime-stream `realtime_stream`. Khớp plan.

---

## 5. Kiểm không hồi quy các mục đã đóng

- Inventory 5/5 queue hiện hữu khớp code (`queue_policy.py`, `celery.py`, compose).
- SOC surface hiện hữu + auth/permission nhất quán; endpoint mới kế bên, không UI mới.
- Budget/circuit helper chỉ đọc, không đổi semantics; circuit history không tuyên bố quá mức.
- Backpressure bulk defer (không drop), realtime không bao giờ drop, fail-open khi Redis lỗi.
- Lag công thức upper-bound, CHUA_DO khi thiếu mẫu; không dùng lag để kết luận SLA.
- Alert tái dùng UnifiedAlert convention + dedup/cooldown hiện hữu.
- Rollback flag không revert code; compose passthrough giữ nguyên không hại.
- Không migration DB mới.

---

## 6. Findings mới (R5–R7) — reservations, không chặn plan

- **R5 (moderate) — Allowlist 55 task default cần Owner review trước khi code.** Plan §6.1 sinh allowlist tự động và §13 #3 ghi "coder chốt bằng script inventory, Owner review". 55 task default `celery` là quyết định cần duyệt; nếu Owner không review trước B6, coder có thể tự phân loại sai. Nên ghi rõ Owner review là cổng B5→B6 (không chỉ B8). Không chặn plan.
- **R6 (moderate) — Guard self-guard trong task bulk chưa rõ cơ chế `apply_async(countdown=...)`.** Plan §6.4 (b) nói đầu task đọc depth, vượt ngưỡng ⇒ `self.apply_async(countdown=backoff, kwargs=...)` + return. Cần đảm bảo task không chạy lại ngay trong cùng worker (countdown delay) và không mất kwargs; test `test_bulk_task_self_guard_defers` phải assert `apply_async` được gọi với countdown > 0 và task trả `{'status':'deferred'}`. Không chặn plan, nhưng cần test khoá.
- **R7 (minor) — `inspect().active_queues()` từ process Django tới worker thật.** Plan §6.6 ghi ping limitation và cross-check heartbeat, nhưng `inspect().active_queues()` có thể trả rỗng nếu broker chậm. Nên ghi rõ fallback: nếu ping rỗng ⇒ worker chết; nếu ping OK nhưng active_queues rỗng ⇒ coi là "consumer không rõ" và dùng depth-không-giảm làm tín hiệu chính. §13 #4 đã ghi CHƯA CHẠY. Không chặn plan.

---

## 7. Điểm đúng cần giữ

1. Inventory tự động qua AST + allowlist có lý do + AC1 control case.
2. Bỏ mọi override `queue=` cứng; TASK_ROUTES là SSOT duy nhất; test parity qua router thật.
3. Gap catch-up single-flight + dedupe + factory dùng chung; không copy logic.
4. Backpressure hai lớp (interactive guard + self-guard trong task) + fail-open có đếm.
5. Depth helper trả `int | None` + warning + metric lỗi (không che lỗi Redis).
6. Budget snapshot refill trước khi tính, đúng đơn vị percent, có quota ngày.
7. Lag có timestamp + `lag_status`/`lag_reason` + `CHUA_DO` tường minh; chỉ upper-bound khi đủ mẫu liên tục.
8. Silent-stall cross-check heartbeat; ping limitation ghi rõ; sampler heartbeat + task check trên queue khác.
9. Rollback + thứ tự deploy B9 rõ.
10. Không migration DB mới; không đổi budget/circuit semantics.

---

## 8. Kết luận cho coordinator

Plan `BACKPRESSURE-OBS-0122` @ `7551870b5` **đủ điều kiện vào B5**. Reservations R5–R7 là nuance vận hành và số đo, có thể đóng trong coder step/evidence/runbook mà không chặn plan. Không có NEED_REVISION kỹ thuật; không có citation sai material; không có blocker/major.

---
*Auditor: `opencode-go/beam-contributor#max` · B3 r2 independent · không đọc verdict r2 slot kia trước khi chốt.*
