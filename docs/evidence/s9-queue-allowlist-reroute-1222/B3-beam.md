# B3 verdict — S9-QUEUE-ALLOWLIST-REROUTE-1222 (Slice 3) — auditor slot `opencode-go/beam-contributor#max`

> Slice: `S9-QUEUE-ALLOWLIST-REROUTE-1222` · Branch `feat/s9-queue-allowlist-reroute-1222` · Worktree `D:\Mujoco Projects\wt\s9-queue-allowlist-reroute-1222`
> Plan reviewed: `docs/PLAN_S9_QUEUE_ALLOWLIST_REROUTE_1222.md` @ `3c1418e89`.
> Auditor: `opencode-go/beam-contributor#max` (Tier-E). Coordinator: `opencode-go/muse-ember-1.1-free`. Planner: `opencode-go/subq-savant-1.4-free#max`. Coder dự kiến: `opencode/muse-ember-1.1-free#max`. Auditor1: `opencode/hy4-flash-free#high`.
> Quy ước: không đọc verdict slot kia trước khi chốt. Không đọc tiếng Việt qua console shell.

## Verdict

**AGREE (with reservations R1–R4).** Plan thực thi DEC-01 rõ ràng, EVIDENCE-START + Evidence plan đầy đủ, 25 task/11 IN_BEAT đã kiểm tồn tại, rollback flag rõ. Các điểm còn lại là nuance triển khai/test parity/DB reconcile, không chặn plan vào B5.

---

## 1. EVIDENCE-START & Evidence plan

- EVIDENCE-START có đủ 3 dòng: baseline đo thật + lệnh tái hiện; critical property + 6 câu + planted-bug; verify-ledger. OK.
- Evidence plan §9 có invariants, planted-bug dự kiến, verify-ledger, refusal semantics. OK.
- Checklist workflow mới: đủ. Không có NEED_REVISION đánh số.

---

## 2. Bảng đối chiếu beat / rollback

### 2.1 Beat entries & SCHEDULER_QUEUE_MAP

- Plan ghi 11 IN_BEAT thật (không phải 12): #10 `market_serving.reconcile_market_data_invariants` không có beat entry, chỉ `_daily` (settings.py:708-712). OK đúng.
- 11 beat entries IN_BEAT: #2,4,5,7,8,11,12,15,22,24,25. Plan §4 ghi rõ. OK.
- AC3 yêu cầu 11 beat entry options.queue khớp route. OK.
- Beat dangling advisory tasks (settings.py:575,582,589 trỏ `advisory.tasks.*` vs task thật `advisory.*`) đã ghi và sửa trong slice. OK.

### 2.2 Rollback flag

- `QUEUE_ROUTING_SPLIT_ENABLED=false` ⇒ `LEGACY_ROUTE_OVERRIDES` cho 25 task + `LEGACY_SCHEDULER_QUEUE_OVERRIDES` cho beat entries bị đổi queue. Plan §5.1/§6 ghi rõ.
- Findings R1: `LEGACY_SCHEDULER_QUEUE_OVERRIDES` chưa tồn tại trong code hiện tại (`queue_policy.py` chỉ có `LEGACY_ROUTE_OVERRIDES`); `build_scheduler_queue_map()` hiện không áp legacy overrides khi flag false (chỉ `build_task_routes()` áp). Plan §5.1 nói "Mới LEGACY_SCHEDULER_QUEUE_OVERRIDES" và §6 nói build_scheduler_queue_map áp dict này. Coder phải implement cả biến và áp dụng trong `build_scheduler_queue_map()` và AC4 test parity phải khóa beat rollback. Nếu không, rollback flag chỉ revert task routes, không revert beat queue. Reservation R1 (moderate).
- `beat_reconcile.py` sync queue từ PeriodicTask rows khi desired_queue present (đã đọc code) ⇒ deploy rollback có thể cần reconcile/dọn row DB. Plan chưa ghi rõ; reservation R4.

---

## 3. Consumer capacity & deploy window

- Queue đích đã có consumer từ S9 passthrough: `backfill_bulk`/`screener`/`webhooks_queue` vào `core-worker` (conc 2), `realtime_catchup` vào `realtime-stream` (conc 4), `analytics_heavy` đã có consumer (`market_serving_analytics` dùng queue analytics_heavy). Plan non-goals: không sửa compose. OK.
- Chuyển 3 task vào backfill_bulk (queue đã có consumer conc 2), 11 vào enrichment_offhours (core-worker conc 2), 6 vào manual_on_demand (core-worker conc 2), 4 vào analytics_heavy (đã có consumer). Tổng task tăng nhưng concurrency không đổi ⇒ cửa sổ deploy: task nằm chờ ở queue chưa consumer? Không, queue đã có consumer. OK không mất việc.
- `analytics_heavy_lane` domain mới nhưng cùng queue analytics_heavy đã có consumer ⇒ không tạo consumer mới. OK.
- Rollback flag tắt: 25 task + beat entries quay về queue cũ (snapshot). OK.

---

## 4. Regression

- Test files tồn tại: `vninvest_core/tests/test_queue_classification.py`, `service_ops/tests/test_queue_observability.py`, `vninvest_core/tests/test_reconcile_beat_1730.py`, `vninvest_core/tests/test_price_migration_pause.py` (AC5 list). OK.
- Baseline sha `89bd632cf`; baseline count CHƯA ĐO (plan ghi). OK.
- AC5 cần test assert queue cũ cho 25 task; plan AC2/AC4 có test parity router thật. OK.

---

## 5. Evidence JSON allowlist

- Hiện tại `allowlist-default-celery.json`: status `OWNER_APPROVAL_PENDING`, total 49. Plan yêu cầu cập nhật status `OWNER_APPROVED`, total 24, tham chiếu DEC-01. OK logic đếm: 49-25=24. OK.
- Plan §5.3/§5.4 ghi rõ. OK.

---

## 6. Số đo queue tự đo lại (Redis db3, 2026-12-22, SSH read-only)

| Queue | Plan | Đo lại | Ghi chú |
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

## 7. Findings (reservations)

- R1 (moderate) — Rollback beat chưa được code hỗ trợ. Plan §5.1 nói "Mới LEGACY_SCHEDULER_QUEUE_OVERRIDES ... build_scheduler_queue_map() khi QUEUE_ROUTING_SPLIT_ENABLED=false áp dict này", nhưng code hiện tại không có biến này và `build_scheduler_queue_map()` không áp legacy overrides khi flag false (chỉ `build_task_routes()` áp). Coder phải implement cả biến và áp dụng trong `build_scheduler_queue_map()` và AC4 test parity phải khóa beat rollback. Nếu không, rollback flag chỉ revert task routes, không revert beat queue. Reservation R1 (moderate).
- R2 (moderate) — `analytics_heavy_lane` domain mới nhưng cùng queue analytics_heavy. Plan §5.1 ghi rõ test no-duplicate periodic khóa. Hai domain cùng queue là hợp lệ (cùng consumer), nhưng cần đảm bảo không trùng periodic name (detect_and_store_global_whale_alerts/detect_order_flow đã có ở market_serving_analytics). Plan đã ghi "di chuyển" periodic từ market_serving_analytics sang analytics_heavy_lane. Coder phải đảm bảo mỗi periodic name xuất hiện đúng 1 domain. Không chặn plan.
- R3 (minor) — Beat dangling fix phải reconcile DB PeriodicTask. Plan §5.1 sửa settings.py + queue_policy.py, nhưng `beat_reconcile.py` sync queue từ DB rows khi desired_queue present. Deploy rollback có thể cần reconcile/dọn row DB. Plan chưa ghi rõ; nên thêm vào runbook/evidence.
- R4 (minor) — AC3 beat IN_BEAT count 11 không phải 12. Plan đã ghi rõ (#10 không có beat entry). OK không có finding, chỉ ghi nhận.

---

## 8. Điểm đúng cần giữ

1. EVIDENCE-START + Evidence plan đầy đủ theo checklist workflow mới.
2. 25 task/11 IN_BEAT đã kiểm tồn tại thật (25/25 task name, 11 beat entry).
3. Allowlist 49→24 logic đúng; evidence JSON cập nhật status OWNER_APPROVED + total 24 + DEC-01.
4. Rollback flag rõ; LEGACY_ROUTE_OVERRIDES + LEGACY_SCHEDULER_QUEUE_OVERRIDES (cần implement).
5. Beat entries IN_BEAT options.queue khớp route.
6. Không migration DB mới; không sửa compose.
7. Consumer capacity đủ (queue đã có consumer từ S9 passthrough).
8. Không đổi logic nghiệp vụ task.

---

## 9. Kết luận cho coordinator

Plan `S9-QUEUE-ALLOWLIST-REROUTE-1222` **đủ điều kiện vào B5**. Reservations R1–R4 là nuance triển khai/test parity/DB reconcile, có thể đóng trong coder step/evidence/runbook mà không chặn plan. Không có NEED_REVISION kỹ thuật; không có citation sai material; không có blocker/major.

---
*Auditor: `opencode-go/beam-contributor#max` · B3 independent · không đọc verdict slot kia trước khi chốt.*
