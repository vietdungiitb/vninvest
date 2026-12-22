# B3 verdict - S9-QUEUE-ALLOWLIST-REROUTE-1222 (Slice 3) - auditor slot `opencode/subq-savant-1.4-free#max`

> Slice: `S9-QUEUE-ALLOWLIST-REROUTE-1222` · Branch `feat/s9-queue-allowlist-reroute-1222` · Worktree `D:\Mujoco Projects\wt\s9-queue-allowlist-reroute-1222`
> Plan reviewed: `docs/PLAN_S9_QUEUE_ALLOWLIST_REROUTE_1222.md` @ `3c1418e89` · HEAD khi audit: `e2e741f21`.
> Identity (system-reported, mọi slot dùng variant cao nhất `#max`): coordinator `opencode-go/muse-ember-1.1-free` · planner `opencode-go/subq-savant-1.4-free#max` · worker/coder dự kiến `opencode/muse-ember-1.1-free#max` · auditor1 (tôi) `opencode/subq-savant-1.4-free#max` · auditor2 `opencode-go/beam-contributor#max`.
> Quy ước: độc lập; mọi số liệu dưới đây do tôi tự mở file và đo lại trong phiên này bằng script đọc source (AST/regex), không dùng số liệu của ghế auditor 2. Văn bản tiếng Việt chỉ đọc qua công cụ file, không qua console shell.

## Verdict

**NEED_REVISION** - O1 (blocking theo checklist B2: thiếu disposition seed) + O2-O8 (minor, sửa cùng vòng). Không có blocker kỹ thuật hay claim material nào sai về 25 task / allowlist 49->24 / 11 IN_BEAT / domain đích; 3 dòng EVIDENCE-START đo lại đều đúng.

---

## 1. Bảng đối chiếu 25 task (tự grep source, không tin bảng plan)

Cột "Đăng ký": `explicit` = `@shared_task(name=...)` tường minh; `auto` = không có name, Celery lấy `module.function`. Cột "Beat": entry `CELERY_BEAT_SCHEDULE` chứa đúng task string.

| # | Task name | Đăng ký (file:line) | Beat (beat key) |
|---|---|---|---|
| 1 | `data_ingest.tasks.import_cafef_year_paced` | auto `data_ingest/tasks.py:3829-3830` | - |
| 2 | `data_ingest.tasks.rebase_cafef_all_symbols` | auto `data_ingest/tasks.py:4081-4082` | Y `rebase-cafef-nightly-1900` |
| 3 | `service_ops.tasks.import_cafef_ohlc_task` | auto `service_ops/tasks.py:1433-1434` | - |
| 4 | `data_ingest.tasks.ingest_daily_prices` | auto `data_ingest/tasks.py:1634-1635` | Y `ingest-daily-prices-1705` |
| 5 | `data_ingest.tasks.audit_price_integrity_nightly` | auto `data_ingest/tasks.py:3852-3853` | Y `audit-price-integrity-2100` |
| 6 | `data_ingest.tasks.rebase_symbol_from_cafef` | auto `data_ingest/tasks.py:3866-3867` | - |
| 7 | `data_ingest.tasks.reconcile_cafef_drift` | auto `data_ingest/tasks.py:4031-4032` | Y `reconcile-cafef-drift-2000` |
| 8 | `data_ingest.tasks.sync_all_corporate_actions` | auto `data_ingest/tasks.py:4143-4144` | Y `sync-corporate-actions-nightly` |
| 9 | `data_ingest.tasks.sync_corporate_actions` | auto `data_ingest/tasks.py:4102-4103` | - |
| 10 | `market_serving.reconcile_market_data_invariants` | explicit `market_serving/reconciliation_tasks.py:106` | - |
| 11 | `market_serving.reconcile_market_data_invariants_daily` | explicit `market_serving/reconciliation_tasks.py:138` | Y `reconcile-market-data-invariants-1515` |
| 12 | `ops_audit.tasks.daily_db_backup` | explicit `ops_audit/tasks.py:25` | Y `daily-db-backup-2am` |
| 13 | `signal_intelligence.tasks_parity.shadow_run_daily_parity_report` | auto `signal_intelligence/tasks_parity.py:154-158` | - |
| 14 | `signal_intelligence.tasks_parity.shadow_run_parity_check_task` | auto `signal_intelligence/tasks_parity.py:24-31` | - |
| 15 | `user_workspace.sync_all_broker_positions_task` | explicit `user_workspace/tasks.py:461` | Y `broker-sync-positions-30m` |
| 16 | `data_ingest.tasks.run_global_market_data_planner` | explicit `data_ingest/tasks.py:2447` | - |
| 17 | `data_ingest.tasks.sync_market_groups` | auto `data_ingest/tasks.py:1418-1419` | - |
| 18 | `service_ops.run_signal_session_facts_materialization` | explicit `service_ops/tasks.py:701` | - |
| 19 | `service_ops.run_signal_unified_alert_materialization` | explicit `service_ops/tasks.py:687` | - |
| 20 | `service_ops.run_signal_whale_materialization` | explicit `service_ops/tasks.py:673` | - |
| 21 | `service_ops.run_signals_detection_workflow` | explicit `service_ops/tasks.py:715` | - |
| 22 | `signal_intelligence.materializers.materialize_market_anomaly_alerts` | auto `signal_intelligence/materializers.py:507-508` | Y `detect-market-anomaly-alerts-5m` |
| 23 | `signal_intelligence.materializers.materialize_stale_quote_alerts` | auto `signal_intelligence/materializers.py:387-388` | - |
| 24 | `signal_intelligence.tasks.detect_and_store_global_whale_alerts` | auto `signal_intelligence/tasks.py:79-80` | Y `detect-whale-alerts-5m` |
| 25 | `signal_intelligence.tasks.detect_order_flow` | auto `signal_intelligence/tasks.py:427-428` | Y `detect-order-flow-5m` |

Kết luận: **25/25 tên tồn tại đúng** như plan tuyên bố; **11/25 IN_BEAT** (đo bằng membership chính xác trên 55 beat entry của `settings.py`).

---

## 2. Beat: 11, không phải 12 - và chỉ 5 entry thật sự đổi queue

- `market_serving.reconcile_market_data_invariants` (#10) **không có** beat entry; `settings.py` chỉ schedule `_daily` ở `reconcile-market-data-invariants-1515` (`settings.py:708-712`). Handoff ghi 12 IN_BEAT và tổng 14 (`HANDOFF...:65,128`) là đếm nhầm #10. Plan đo 11 là đúng; đề nghị Owner xác nhận cách đếm (plan §14.2).
- Queue hiệu dụng CŨ của 11 entry (đo từ biểu thức `options.queue` trong `settings.py` + `SCHEDULER_QUEUE_MAP` hiện tại):

| Beat key | Queue cũ hiệu dụng | Queue đích | Đổi? |
|---|---|---|---|
| `rebase-cafef-nightly-1900` | `enrichment_offhours` (fallback) | `backfill_bulk` | **ĐỔI** |
| `ingest-daily-prices-1705` | `enrichment_offhours` (fallback) | `enrichment_eod` | **ĐỔI** |
| `daily-db-backup-2am` | `celery` (literal `settings.py:752`) | `enrichment_offhours` | **ĐỔI** |
| `broker-sync-positions-30m` | `manual_on_demand` (fallback) | `enrichment_offhours` | **ĐỔI** |
| `detect-market-anomaly-alerts-5m` | `manual_on_demand` (fallback) | `analytics_heavy` | **ĐỔI** |
| `audit-price-integrity-2100` | `enrichment_offhours` (fallback) | `enrichment_offhours` | không |
| `reconcile-cafef-drift-2000` | `enrichment_offhours` (fallback) | `enrichment_offhours` | không |
| `sync-corporate-actions-nightly` | `enrichment_offhours` (fallback) | `enrichment_offhours` | không |
| `reconcile-market-data-invariants-1515` | `enrichment_offhours` (fallback) | `enrichment_offhours` | không |
| `detect-whale-alerts-5m` | `analytics_heavy` (map) | `analytics_heavy` | không |
| `detect-order-flow-5m` | `analytics_heavy` (map) | `analytics_heavy` | không |

=> `LEGACY_SCHEDULER_QUEUE_OVERRIDES` chỉ cần đúng **5 khoá đổi queue** ở trên; 6 entry còn lại old == new, AC4 không được coi là "đổi".

---

## 3. Allowlist 49 -> 24 (đo lại toàn bộ)

- `DEFAULT_QUEUE_ALLOWLIST`: **49 key, unique 49** (`queue_allowlist.py:7-76`); đếm dòng `^    '` = **49** (khớp lệnh tái hiện trong EVIDENCE-START).
- `allowlist-default-celery.json`: **49 task**, tập task **bằng đúng** tập allowlist, `total: 49`, `status: OWNER_APPROVAL_PENDING` - khớp EVIDENCE-START.
- Bảng plan: **25 dòng, unique 25**, tất cả nằm trong allowlist; `allowlist - 25 = 24`.
- So với nguồn đặc tả: **24 còn lại == handoff §3.1** (so sánh tập: 0 khác biệt) và **25 chuyển == handoff §3.2** (0 khác biệt; token `queue_policy.py` trong ghi chú bảng là đường dẫn, không phải task).
- Lưu ý (không phải lỗi slice): 2 task "nhẹ IN_BEAT" ở lại celery nhưng beat hiện dispatch sang `manual_on_demand`: `advisory.reset_daily_token_budgets` (`settings.py:1009-1013`) và `service_ops.health_check_all_services` (`settings.py:817-826`). Test "24 task ở celery" nếu kiểm đường beat sẽ đỏ ngay từ baseline; AC1 chỉ nên khóa allowlist + `resolve_task_queue`.

---

## 4. Domain/queue đích

- Đo `QUEUE_DOMAIN_MATRIX`: `backfill_bulk_lane` -> `backfill_bulk` (`:220`), `offhours_eod` -> `enrichment_eod` (`:179`), `offhours_enrichment` -> `enrichment_offhours` (`:194`), `manual_operations` -> `manual_on_demand` (`:238`), `market_serving_analytics` -> `analytics_heavy` (`:149-150`). `analytics_heavy_lane` **chưa tồn tại** -> tạo mới đúng như plan và handoff §3.2 ("tạo mới nếu chưa có").
- 5 queue đích đều đã có trong `QUEUE_NAMES` (`queue_policy.py:8-30`); domain mới dùng queue đã có nên không tăng consumer, không cần queue mới.
- Hiện có 44 periodic name (0 trùng) và 57 route (0 trùng) - di chuyển 2 periodic name `detect_and_store_global_whale_alerts`/`detect_order_flow` khỏi `market_serving_analytics` không tạo trùng.

---

## 5. Rollback

- `build_scheduler_queue_map()` hiện **không** đọc flag (`queue_policy.py:319-325`) - đúng như plan nói (`:103`); `LEGACY_SCHEDULER_QUEUE_OVERRIDES` là bắt buộc để rollback beat.
- `beat_reconcile.py:209-223` ghi `options.queue` từ settings xuống `PeriodicTask.queue`, và `entrypoint.sh:76` dùng `DatabaseScheduler` => beat lấy queue từ DB, không từ settings. Vì vậy rollback = flag false + recreate + reconcile. `reconcile-beat-schedule-5m` tự chạy 300s (`settings.py:810-815`) nên DB tự chữa trong ~5 phút.
- Passthrough `QUEUE_ROUTING_SPLIT_ENABLED` đã có ở `docker-compose.prod.yml:98,154,240,281,321` => rollback env khả thi ngay, không phụ thuộc slice khác.

---

## 6. AC1-AC6 & consumer

- **AC1**: đo được (test + evidence JSON).
- **AC2**: đo được cho 25 task; control case viết chưa khả thi: `router.route({}, 'x.y')` trả options rỗng (không có `'queue'`), default `celery` do producer áp sau => phải assert `.get('queue') is None` (hoặc `resolve_task_queue(...) is None`), không phải `['queue'] == 'celery'`.
- **AC3**: đo được cho 11 entry; điều kiện `SCHEDULER_QUEUE_MAP[beat_key]` đòi hỏi §5.1 phải thêm đúng key mà `settings.py` dùng (xem O3).
- **AC4**: đo được nếu snapshot khóa đúng 5 entry đổi + 6 entry không đổi (xem §2).
- **AC5**: 4 module test đều tồn tại (`vninvest_core/tests/test_queue_classification.py`, `service_ops/tests/test_queue_observability.py`, `vninvest_core/tests/test_reconcile_beat_1730.py`, `vninvest_core/tests/test_price_migration_pause.py`); baseline count `CHƯA ĐO` đã khai (§14.1) - worker phải đo trước khi sửa.
- **AC6**: `CHƯA CHẠY` đã khai. Consumer: `docker-compose.prod.yml:165` mặc định có đủ 5 queue đích, nhưng `docker-compose.ghcr.yml:129` và `packages/core/docker-compose.core.yml:67` **thiếu `backfill_bulk`** => câu "5 queue đích đã có consumer" (`plan:52`) chỉ đúng với prod compose; B9 bắt buộc đọc env live (AC6) và nếu thiếu phải thêm passthrough/env trước khi chuyển 3 task sang `backfill_bulk`.

---

## 7. Findings

- **O1 (blocking, checklist B2)** - Evidence plan §9 (`plan:159-164`) thiếu **bảng disposition ask/AC dạng seed cho B9** bắt buộc của workflow Bước 2 (invariants, refusal semantics, planted-bug đã có). §14 CHƯA XÁC MINH không thay thế được disposition. Cần thêm bảng: ask/AC -> disposition dự kiến (fixed/deferred/rejected/CHƯA CHẠY) -> nguồn bằng chứng -> trạng thái, chốt ở B9.
- **O2 (moderate)** - `plan:52` + `plan:169` khẳng định 5 queue đích đã có consumer. Đo compose: đúng với `docker-compose.prod.yml:165`, sai với `docker-compose.ghcr.yml:129` và `packages/core/docker-compose.core.yml:67` (không có `backfill_bulk`). Cần ghi rõ điều kiện (prod compose/env live) và bước B9 remediation khi AC6 đỏ.
- **O3 (moderate)** - Quy ước key `SCHEDULER_QUEUE_MAP` không xác định giữa beat-key và periodic-name: §5.1 (`plan:101`) vừa "di chuyển `detect_and_store_global_whale_alerts`/`detect_order_flow`" vừa "periodic_tasks += beat entry (#22,#24,#25)", trong khi §5.2 (`plan:107`) nói lookup `<beat-key>`; `settings.py` hiện lookup bằng periodic-name cho #24/#25 và `materialize-whale-feed-5m` (`settings.py:972,980,989`). Nếu `LEGACY_SCHEDULER_QUEUE_OVERRIDES` không dùng đúng cùng khoá thì AC4 (`plan:143`) không chứng minh được rollback beat. Cần khai chính xác từng bộ ba beat-key <-> map-key <-> legacy-override-key.
- **O4 (minor)** - AC2 control case (`plan:138`) không khả thi như viết (router trả options rỗng; `celery` là producer default). Sửa thành assertion tương đương đo được.
- **O5 (minor)** - Rollback runbook (`plan:177`) thiếu bước reconcile lại DB `PeriodicTask.queue` sau recreate (`beat_reconcile.py:209-223`; DatabaseScheduler `entrypoint.sh:76`). Reconcile 5m tự chữa (`settings.py:810-815`) nhưng cần ghi để không tưởng rollback tức thời.
- **O6 (minor)** - `plan:101` hứa "test no-duplicate periodic khóa" nhưng §5.5 (`plan:117-124`) và §7 AC không có test này. Thêm test hoặc bỏ câu hứa.
- **O7 (minor, process)** - §1 Identity (`plan:17-24`) lệch dispatch thật (worker hy4 -> thực tế muse-ember; auditor2 deepseek -> thực tế beam) và thiếu dòng `coordinator:` mà HARD RULE yêu cầu task_plan khai trước vòng audit.
- **O8 (minor)** - `plan:5` trỏ `docs/handoffs/HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md` không tồn tại trong worktree/branch này (chỉ có ở checkout chính `D:\Mujoco Projects\vninvest`). Nội dung đã được tôi đọc từ checkout chính để đối chiếu, nhưng từ repo không truy được nguồn đặc tả.

---

## 8. Điểm đúng cần giữ

1. EVIDENCE-START 3 dòng đúng và đo lại khớp: 49 allowlist, 49 evidence JSON, `origin/dev` `89bd632cf`, 25/25 task, 11 IN_BEAT (#10 không có beat).
2. Danh sách 25 task khớp 100% handoff §3.2; 24 còn lại khớp 100% §3.1.
3. #10 không IN_BEAT: audit đếm nhầm 12; giữ 11 (đề nghị Owner xác nhận §14.2).
4. Nhận diện đúng lỗ hổng rollback: `build_scheduler_queue_map` chưa đọc flag -> thêm `LEGACY_SCHEDULER_QUEUE_OVERRIDES` là hợp lý.
5. Không đổi logic nghiệp vụ; không migration; không tạo queue mới; `analytics_heavy_lane` dùng queue đã có.
6. Evidence JSON cập nhật đúng hướng: `total: 24`, `OWNER_APPROVED` theo DEC-01 (quyết định của Owner).
7. `BULK_GUARD_QUEUES = {backfill_bulk, enrichment_offhours, enrichment_eod}` (`service_ops/backpressure.py:11`) khớp lý do DEC-01 cho 15/25 task; 6 manual + 4 analytics ngoài guard là có chủ đích.

---

## 9. Kết luận cho coordinator

**NEED_REVISION** vì O1 (thiếu disposition seed theo checklist B2). Không có blocker kỹ thuật/major về nội dung: mọi con số material của plan đã được tôi đo lại đúng; sửa O1 + O2-O8 trong 1 vòng là đủ điều kiện PASS. Không chạy test trong B3 (audit plan); gates/test thuộc B6/B8.

---
*Auditor: `opencode/subq-savant-1.4-free#max` · B3 độc lập · kết luận chỉ từ file:line tự mở, không dùng số liệu của ghế auditor 2.*
