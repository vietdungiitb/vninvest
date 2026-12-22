# B3 r3 verdict — BACKPRESSURE-OBS-0122 (S9) — auditor slot `opencode-go/beam-contributor#max`

> Slice: `BACKPRESSURE-OBS-0122` · Branch `feat/backpressure-obs-0122` · Worktree `D:\Mujoco Projects\wt\backpressure-obs-0122`
> Plan reviewed: `docs/PLAN_BACKPRESSURE_OBS_0122.md` @ `81b4d6be0` (revision B3 vòng 2).
> Verdict r2 của auditor này: `docs/evidence/backpressure-obs-0122/B3-beam-r2.md` @ `86f9acd46`.
> Verdict r2 slot auditor1: `docs/evidence/backpressure-obs-0122/B3-subq-oc-r2.md` @ `8859b3d8a` (đã đọc trước khi chốt r3).
> Auditor: `opencode-go/beam-contributor#max` (Tier-E). Coordinator: `opencode-go/muse-ember-1.1-free`. Planner: `opencode-go/subq-savant-1.4-free#max`. Coder dự kiến: `opencode/muse-ember-1.1-free#max`. Auditor1: `opencode/subq-savant-1.4-free#max`.
> Quy ước: không đọc verdict r3 slot kia trước khi chốt. Không đọc tiếng Việt qua console shell.

## Verdict r3

**PASS.** Plan revision B3 vòng 2 đóng R5–R7 của auditor này và O1–O3 của auditor1. Không có blocker/major mới về thiết kế; các điểm còn lại là nuance vận hành và số đo, không chặn plan vào B5.

---

## 1. Bảng đóng reservations auditor này (R5–R7)

| # | Reservation r2 | Trạng thái r3 | Bằng chứng plan @81b4d6be0 |
|---|---|---|---|
| R5 | Allowlist 55 task default cần Owner review trước B6 | **CLOSED** | §6.1 line 111 ghi rõ "Owner phải duyệt danh sách trước B6 (điểm dừng bắt buộc) - coder không tự chốt"; AC1 line 183 ghi "Owner duyệt allowlist trước B6 (ghi trong evidence); chưa duyệt thì chưa code phần route task default"; §13 #3. |
| R6 | Guard self-guard trong task bulk chưa rõ cơ chế `apply_async(countdown=...)` | **CLOSED** | §6.4 line 148-149 bỏ self-guard re-enqueue; dùng signal `before_task_publish` raise `Ignore` + metric deferred; AC3 `test_no_self_reenqueue_in_bulk_tasks` (AST gate) line 193; `test_beat_dispatch_skipped_when_depth_over`. |
| R7 | Silent-stall dùng depth-không-giảm làm tín hiệu chính, active_queues/ping chỉ loại trừ worker chết hẳn, limitation last-processed ghi rõ | **CLOSED** | §6.6 line 174-179: tín hiệu theo thứ tự depth không giảm (chính) → active_queues (consumer không rõ) → ping chỉ loại trừ worker chết hẳn; limitation last-processed ghi rõ; cross-check heartbeat. |

---

## 2. Bảng đóng objections auditor1 r2 (O1–O3)

| # | Objection r2 (subq-oc) | Trạng thái r3 | Bằng chứng plan @81b4d6be0 |
|---|---|---|---|
| O1 | Inventory script ngoài claim + AC1 beat không bắt task dangling | **CLOSED** | §6.1 line 110: script AST logic trong claim (`packages/core/backend/src/vninvest_core/queue_task_inventory.py`) + management command mỏng; beat dangling `advisory.tasks.*` → `advisory.*` sửa trong slice (`:88`, `:118`); AC1 line 183 bat task đã đăng ký + queue xác định. |
| O2 | Self-guard re-enqueue không giảm áp lực + gap enqueue bỏ qua rollback flag | **CLOSED** | §6.4 line 148-150: bỏ self-guard re-enqueue, dùng `before_task_publish` raise `Ignore`; gap enqueue qua `resolve_queue(task_name, default=...)` tôn trọng flag `QUEUE_ROUTING_SPLIT_ENABLED`. |
| O3 | Lag vẫn chia cho w=10 thay vì span timestamp | **CLOSED** | §6.6 line 170-171: lag theo elapsed thực từ timestamp; điều kiện upper-bound đủ 10 mẫu liên tục (<=90s) VÀ elapsed_minutes >= QUEUE_LAG_MIN_SPAN_MIN (default 5 phút); AC4 `test_lag_formula_span_15m`. |

---

## 3. Bảng số đo queue tự đo lại (Redis db3, 2026-12-20, SSH read-only)

| Queue | Plan rev2 | Đo lại | Ghi chú |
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

## 4. Kiểm không hồi quy các mục đã đóng

- Inventory 5/5 queue hiện hữu khớp code (`queue_policy.py`, `celery.py`, compose).
- SOC surface hiện hữu + auth/permission nhất quán; endpoint mới kế bên, không UI mới.
- Budget/circuit helper chỉ đọc, không đổi semantics; circuit history không tuyên bố quá mức.
- Backpressure bulk defer (không drop), realtime không bao giờ drop, fail-open khi Redis lỗi.
- Lag công thức upper-bound theo span thực, CHUA_DO khi thiếu mẫu; không dùng lag để kết luận SLA.
- Alert tái dùng UnifiedAlert convention + dedup/cooldown hiện hữu.
- Rollback flag không revert code; compose passthrough giữ nguyên không hại.
- Không migration DB mới.

---

## 5. Non-blocking notes (không chặn B5)

- **N1 (minor) — Tiêu đề/commit message plan còn ghi "revision B3 vòng 1"** (`:1`, `:243`) trong khi nội dung là rev2. Chỉ drift tài liệu, không ảnh hưởng code.
- **N2 (minor) — Owner review allowlist là cổng B5→B6** (`:111`, `:183`, `:254`). Cần Owner thực sự duyệt trước khi code route task default; coder không tự chốt.
- **N3 (minor) — Beat dangling fix phải reconcile DB PeriodicTask** (`:88`, `:118`). Xoá entry trong settings/queue_policy không tự xoá row DB; cần lệnh reconcile/dọn row trong B6/B9. Plan §13 không ghi rõ; nên thêm vào runbook/evidence.

---

## 6. Điểm đúng cần giữ

1. Inventory tự động qua AST + allowlist có lý do + AC1 control case + Owner review gate.
2. Bỏ mọi override `queue=` cứng; TASK_ROUTES là SSOT duy nhất; test parity qua router thật.
3. Gap catch-up single-flight + dedupe + factory dùng chung; không copy logic.
4. Backpressure tại đầu enqueue (interactive guard + before_task_publish signal) + fail-open có đếm; không self re-enqueue.
5. Depth helper trả `int | None` + warning + metric lỗi (không che lỗi Redis).
6. Budget snapshot refill trước khi tính, đúng đơn vị percent, có quota ngày.
7. Lag theo span thực + `lag_status`/`lag_reason` + `CHUA_DO` tường minh; chỉ upper-bound khi đủ mẫu liên tục.
8. Silent-stall cross-check heartbeat; ping limitation ghi rõ; sampler heartbeat + task check trên queue khác.
9. Rollback + thứ tự deploy B9 rõ.
10. Không migration DB mới; không đổi budget/circuit semantics.

---

## 7. Kết luận cho coordinator

Plan `BACKPRESSURE-OBS-0122` @ `81b4d6be0` **đủ điều kiện vào B5**. Reservations R5–R7 và objections O1–O3 đã đóng. Các non-blocking notes N1–N3 là drift tài liệu/Owner review/DB reconcile, có thể đóng trong coder step/evidence/runbook mà không chặn plan. Không có NEED_REVISION kỹ thuật; không có citation sai material; không có blocker/major.

---
*Auditor: `opencode-go/beam-contributor#max` · B3 r3 independent · không đọc verdict r3 slot kia trước khi chốt.*
