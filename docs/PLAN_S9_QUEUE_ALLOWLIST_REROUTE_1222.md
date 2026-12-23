# Kế hoạch Slice 3 - S9-QUEUE-ALLOWLIST-REROUTE-1222

> **Slice ID:** `S9-QUEUE-ALLOWLIST-REROUTE-1222` · **Branch:** `feat/s9-queue-allowlist-reroute-1222` (từ `origin/dev` `89bd632cf`) · **Claim:** `S9-QUEUE-ALLOWLIST-REROUTE-1222`
> **Repo:** `vninvest` · **Worktree:** `D:\Mujoco Projects\wt\s9-queue-allowlist-reroute-1222` · **HEAD claim:** `2b6096f40`
> **Nguồn đặc tả (O8 - file KHÔNG có trong worktree này):** `D:\Mujoco Projects\vninvest\docs\handoffs\HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md` (checkout chính) §3.1/§3.2 (:67-128), DEC-01 (:53), Slice 3 (:212-229). Đọc từ checkout chính; không copy vào repo để tránh trùng nguồn.
> **Ngày lập:** 2026-12-22
> **Mục tiêu:** thực thi DEC-01 - allowlist `celery` từ 49 còn đúng 24 task; chuyển 25 task nặng/bulk/I-O/materialization/backup sang 5 queue chuyên biệt đã có consumer từ S9 passthrough.

## EVIDENCE-START

1. **Baseline đo thật (2026-12-22, tự mở code):** `DEFAULT_QUEUE_ALLOWLIST` = **49 entry** (`vninvest_core/queue_allowlist.py`); evidence JSON `docs/evidence/backpressure-obs-0122/allowlist-default-celery.json` = `"status": "OWNER_APPROVAL_PENDING", "total": 49`; `origin/dev` = `89bd632cf`. Target domains đã tồn tại trong `queue_policy.py`: `backfill_bulk_lane` (:220), `offhours_eod` (:179), `offhours_enrichment` (:194), `manual_operations` (:238); queue `analytics_heavy` đã được `market_serving_analytics` dùng (:150). 25/25 task name của §3.2 tồn tại thật trong code (đã kiểm từng tên). Beat: **11/12** task IN_BEAT thật sự có entry trong `CELERY_BEAT_SCHEDULE` - `market_serving.reconcile_market_data_invariants` (non-daily) KHÔNG có trong beat, chỉ `market_serving.reconcile_market_data_invariants_daily` được schedule ở `reconcile-market-data-invariants-1515` (`settings.py:708-712`). Lệnh tái hiện: `rg -c "^    '" queue_allowlist.py`; `rg "'task': '...'" settings.py`; `rg "def <fn>" src/...`.
2. **Critical property ("điều không được hỏng"):** không task nào trong 25 task bị mất route (resolve đúng queue đích) và không task nào trong 24 task APPROVED bị chuyển nhầm khỏi `celery`. Nháp 6 câu evidence-verify: **State** = `task_name -> {route queue | allowlist reason | UNCLASSIFIED}` + beat `periodic_name -> queue`; **Transitions** = allowlist -> route khi DEC-01 áp; **Preconditions** = task name đã đăng ký trong code; **Postconditions** = 25 task resolve đúng queue đích qua router thật, allowlist == 24, beat IN_BEAT options.queue == queue đích; **Invariants** = không task nào vừa route vừa allowlist, 0 UNCLASSIFIED, không queue đích nào sai domain; **Liveness** = mọi dispatch resolve được queue (không rơi default ngoài allowlist). **Values thử** = task name đúng/sai 1 ký tự, flag ON/OFF, beat entry IN_BEAT, queue đích đúng/sai. **Refusal semantics** = task không route và không allowlist => test ĐỎ (không im lặng về `celery`). **Planted-bug dự kiến** = (i) xoá 1 task khỏi allowlist mà không thêm route => AC1 đỏ; (ii) đổi 1 task sang sai queue đích => AC2 đỏ.
3. **Verify-ledger:** `docs/evidence/s9-queue-allowlist-reroute-1222/gates.md` mục `DEC-01 reroute` (+ `verify-ledger.tsv` nếu dùng) - mỗi row: property, command, red evidence, status.

## 1. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/subq-savant-1.4-free#max
worker/coder: opencode/muse-ember-1.1-free#max
auditor 1: opencode/subq-savant-1.4-free#max
auditor 2: opencode-go/beam-contributor#max
```

`iceman` là model dự trữ. Độc lập auditor theo model+provider slot (Owner 2026-12-16): auditor 1 `opencode/subq` khác planner `opencode-go/subq`; auditor 2 `opencode-go/beam` khác family; hai auditor khác nhau và khác worker `opencode/muse-ember`. Coordinator re-check identity từ system-reported trước dispatch.

## 2. Lessons áp dụng (đúng file thật)

- **L-002** (`docs/LESSONS/multi-agent.md:19`): khai claim TRƯỚC khi sửa dòng đầu tiên.
- **L-M02-multi-agent** (`docs/LESSONS/multi-agent.md:94`): branch/claim strict short-name.
- **L-005** (`docs/LESSONS/multi-agent.md:55`): không tạo worktree mới khi hook chưa commit thay đổi.
- **L-B01** (`docs/LESSONS/backend.md:6`): BE test cần Postgres thật.
- **L-B02** (`docs/LESSONS/backend.md:20`): test của một slice nằm hai thư mục.
- **L-V01** (`docs/LESSONS/verification.md:10`): mọi script đo có control case biết trước đáp án.
- **L-V04** (`docs/LESSONS/verification.md:73`): khẳng định fail-closed kèm test dương tính.
- **L-G02** (`docs/LESSONS/build-gates.md:19`): nhất quán nhãn `CHƯA XÁC MINH`/`CHƯA CHẠY`.
- **L-M08** (`docs/LESSONS/multi-agent-2.md:48`): đọc runbook VPS §12 trước thí nghiệm; dọn DB/container tạm.

## 3. Scope / Non-goals / Claim

**SCOPE (theo claim CAS `S9-QUEUE-ALLOWLIST-REROUTE-1222`):**

- `packages/core/backend/src/vninvest_core/queue_policy.py` - thêm 25 task vào domain đích, domain mới `analytics_heavy_lane` (queue `analytics_heavy`), periodic_tasks cho task IN_BEAT, legacy overrides cho rollback.
- `packages/core/backend/src/vninvest_core/queue_allowlist.py` - xoá đúng 25 task, còn 24.
- `packages/core/backend/src/vninvest_core/settings.py` - beat `options.queue` cho 11 entry IN_BEAT (không hardcode `celery`).
- `packages/core/backend/src/vninvest_core/tests/test_queue_classification.py` - khóa assert.
- `docs/evidence/backpressure-obs-0122/allowlist-default-celery.json` - status `OWNER_APPROVED`, total 24, tham chiếu DEC-01.
- `docs/PLAN_S9_QUEUE_ALLOWLIST_REROUTE_1222.md` (file này) + evidence `docs/evidence/s9-queue-allowlist-reroute-1222/`.

**Non-goals:**

- Không đổi logic nghiệp vụ task; không đổi payload/signature.
- Không sửa `docker-compose*.yml`. Consumer theo file compose (đo thật): `docker-compose.prod.yml:165` có đủ 5 queue đích; **`docker-compose.ghcr.yml:129` và `packages/core/docker-compose.core.yml:67` THIẾU `backfill_bulk`**. Vì vậy KHÔNG được suy consumer từ compose: B9 verify `CELERY_QUEUES` thật trong container + `LLEN` sau deploy (AC6); nếu thiếu `backfill_bulk`, coordinator thêm passthrough trước khi 3 task chạy.
- Không thêm task mới vào allowlist; không tự tạo task observability ngoài 2 task S9 hiện có (`sample_queue_depths`, `check_queue_alert_health` - đã có route `realtime_scheduler`).
- Không flip `QUEUE_ROUTING_SPLIT_ENABLED` mặc định; chỉ dùng làm rollback.

**Claim CAS:** `origin/vnsc-claims:S9-QUEUE-ALLOWLIST-REROUTE-1222.json` in-progress; `denyExemptions: []`.
---

## 4. Bảng 25 task chuyển queue (DEC-01, lấy từ audit §3.2) + đối chiếu code

> Tự kiểm 2026-12-22: **25/25 task name tồn tại thật** trong code (`def` thật; 2 `market_serving.reconcile_market_data_invariants*` đặt `name=` tường minh ở `market_serving/reconciliation_tasks.py:106+`, 4 `service_ops.run_signal*` ở `service_ops/tasks.py:673-716`). Beat: `IN_BEAT` = task string có trong `CELERY_BEAT_SCHEDULE` (`settings.py`).

| # | Task name | Beat | Queue đích | Domain đích |
|---|---|---|---|---|
| 1 | `data_ingest.tasks.import_cafef_year_paced` | — | `backfill_bulk` | `backfill_bulk_lane` |
| 2 | `data_ingest.tasks.rebase_cafef_all_symbols` | IN_BEAT | `backfill_bulk` | `backfill_bulk_lane` |
| 3 | `service_ops.tasks.import_cafef_ohlc_task` | — | `backfill_bulk` | `backfill_bulk_lane` |
| 4 | `data_ingest.tasks.ingest_daily_prices` | IN_BEAT | `enrichment_eod` | `offhours_eod` |
| 5 | `data_ingest.tasks.audit_price_integrity_nightly` | IN_BEAT | `enrichment_offhours` | `offhours_enrichment` |
| 6 | `data_ingest.tasks.rebase_symbol_from_cafef` | — | `enrichment_offhours` | `offhours_enrichment` |
| 7 | `data_ingest.tasks.reconcile_cafef_drift` | IN_BEAT | `enrichment_offhours` | `offhours_enrichment` |
| 8 | `data_ingest.tasks.sync_all_corporate_actions` | IN_BEAT | `enrichment_offhours` | `offhours_enrichment` |
| 9 | `data_ingest.tasks.sync_corporate_actions` | — | `enrichment_offhours` | `offhours_enrichment` |
| 10 | `market_serving.reconcile_market_data_invariants` | **audit: IN_BEAT / code: KHÔNG** | `enrichment_offhours` | `offhours_enrichment` |
| 11 | `market_serving.reconcile_market_data_invariants_daily` | IN_BEAT | `enrichment_offhours` | `offhours_enrichment` |
| 12 | `ops_audit.tasks.daily_db_backup` | IN_BEAT | `enrichment_offhours` | `offhours_enrichment` |
| 13 | `signal_intelligence.tasks_parity.shadow_run_daily_parity_report` | — | `enrichment_offhours` | `offhours_enrichment` |
| 14 | `signal_intelligence.tasks_parity.shadow_run_parity_check_task` | — | `enrichment_offhours` | `offhours_enrichment` |
| 15 | `user_workspace.sync_all_broker_positions_task` | IN_BEAT | `enrichment_offhours` | `offhours_enrichment` |
| 16 | `data_ingest.tasks.run_global_market_data_planner` | — | `manual_on_demand` | `manual_operations` |
| 17 | `data_ingest.tasks.sync_market_groups` | — | `manual_on_demand` | `manual_operations` |
| 18 | `service_ops.run_signal_session_facts_materialization` | — | `manual_on_demand` | `manual_operations` |
| 19 | `service_ops.run_signal_unified_alert_materialization` | — | `manual_on_demand` | `manual_operations` |
| 20 | `service_ops.run_signal_whale_materialization` | — | `manual_on_demand` | `manual_operations` |
| 21 | `service_ops.run_signals_detection_workflow` | — | `manual_on_demand` | `manual_operations` |
| 22 | `signal_intelligence.materializers.materialize_market_anomaly_alerts` | IN_BEAT | `analytics_heavy` | `analytics_heavy_lane` |
| 23 | `signal_intelligence.materializers.materialize_stale_quote_alerts` | — | `analytics_heavy` | `analytics_heavy_lane` |
| 24 | `signal_intelligence.tasks.detect_and_store_global_whale_alerts` | IN_BEAT | `analytics_heavy` | `analytics_heavy_lane` |
| 25 | `signal_intelligence.tasks.detect_order_flow` | IN_BEAT | `analytics_heavy` | `analytics_heavy_lane` |

**Kiểm đếm (đo):** backfill_bulk 3 + enrichment_eod 1 + enrichment_offhours 11 + manual_on_demand 6 + analytics_heavy 4 = **25**; allowlist hiện 49 => còn **24**. IN_BEAT thật trong 25 = **11** (không phải 12: #10 không có beat entry trong code). `detect_and_store_global_whale_alerts` và `detect_order_flow` đã có periodic entry ở `market_serving_analytics` (`queue_policy.py:159-160`) - khi thêm vào `analytics_heavy_lane` phải bảo đảm mỗi periodic name xuất hiện đúng 1 domain (test no-duplicate).

## 5. Thay đổi code

### 5.1 `vninvest_core/queue_policy.py`

- `offhours_eod.task_routes` += `data_ingest.tasks.ingest_daily_prices`; `periodic_tasks` += beat entry tương ứng (`ingest-daily-prices-1705`).
- `offhours_enrichment.task_routes` += 11 task (#5-#15); `periodic_tasks` += 6 beat entry tương ứng (#5,#7,#8,#11,#12,#15; #10 không có beat).
- `backfill_bulk_lane.task_routes` += 3 task (#1-#3); `periodic_tasks` += `rebase-cafef-nightly-1900` (#2).
- `manual_operations.task_routes` += 6 task (#16-#21).
- **Domain mới `analytics_heavy_lane`** (`'queue': 'analytics_heavy'`) += 4 task (#22-#25); `periodic_tasks` += beat entry cho #22,#24,#25; **di chuyển** periodic `detect_and_store_global_whale_alerts`/`detect_order_flow` từ `market_serving_analytics` sang `analytics_heavy_lane` (cùng queue, tránh trùng name). Ghi nhận: `market_serving_analytics` đã dùng queue `analytics_heavy` (`:150`) - hai domain cùng queue là hợp lệ nhưng test no-duplicate periodic khóa.
- `LEGACY_ROUTE_OVERRIDES` += 25 entry `task -> queue cu` (snapshot TRƯỚC thay đổi: mặc định `celery`; worker chạy script snapshot và commit vào evidence trước khi sửa).
- **Mới `LEGACY_SCHEDULER_QUEUE_OVERRIDES: dict[str, str]`** cho các beat entry bị đổi queue; `build_scheduler_queue_map()` khi `QUEUE_ROUTING_SPLIT_ENABLED=false` áp dict này để rollback cả beat (cơ chế flag hiện tại chỉ áp TASK_ROUTES, xem `queue_policy.py:307-325`).
- **Quy ước khóa (O3 - chốt theo code thật):** `SCHEDULER_QUEUE_MAP` key = đúng chuỗi `settings.py` truyền vào `.get(...)`; `build_scheduler_queue_map()` dùng nguyên chuỗi trong `periodic_tasks` làm key. Đo thật: đa số entry dùng **beat key** (`rebase-cafef-nightly-1900` :884, `ingest-daily-prices-1705` :954, `detect-market-anomaly-alerts-5m` :963, `broker-sync-positions-30m` :1025), nhưng `detect-whale-alerts-5m` (:972) và `detect-order-flow-5m` (:980) dùng **task name**, còn `daily-db-backup-2am` (:752) dùng literal `'celery'` (không qua map). `LEGACY_SCHEDULER_QUEUE_OVERRIDES` PHẢI dùng đúng khóa của entry đó. Không chuẩn hoá key hiện hữu trong slice (tránh đổi hành vi); follow-up chuẩn hoá về beat key.
- **Bảng triple 5 entry đổi queue** (beat key ↔ map key ↔ legacy key ↔ queue cũ → đích):

  | Beat key | Map key hiện tại | Legacy key | Queue cũ hiệu dụng | Queue đích |
  |---|---|---|---|---|
  | `rebase-cafef-nightly-1900` | `rebase-cafef-nightly-1900` | cùng | `enrichment_offhours` | `backfill_bulk` |
  | `ingest-daily-prices-1705` | `ingest-daily-prices-1705` | cùng | `enrichment_offhours` | `enrichment_eod` |
  | `daily-db-backup-2am` | literal `celery` (thêm map) | `daily-db-backup-2am` | `celery` | `enrichment_offhours` |
  | `broker-sync-positions-30m` | `broker-sync-positions-30m` | cùng | `manual_on_demand` | `enrichment_offhours` |
  | `detect-market-anomaly-alerts-5m` | `detect-market-anomaly-alerts-5m` | cùng | `manual_on_demand` | `analytics_heavy` |

  6 entry không đổi queue (audit-price-integrity-2100, reconcile-cafef-drift-2000, sync-corporate-actions-nightly, reconcile-market-data-invariants-1515, detect-whale-alerts-5m, detect-order-flow-5m) KHÔNG đưa vào legacy overrides.

### 5.2 `vninvest_core/settings.py`

- Mọi entry của 11 task IN_BEAT: `'options': {'queue': SCHEDULER_QUEUE_MAP.get('<map-key-theo-bang-triple-5.1>', '<queue_đích>')}` - không hardcode `'celery'`.

### 5.3 `vninvest_core/queue_allowlist.py`

- Xoá đúng 25 dòng §4; còn **24** entry. Cập nhật comment đầu file (DEC-01, tham chiếu audit §3.1).

### 5.4 `docs/evidence/backpressure-obs-0122/allowlist-default-celery.json`

- `"status": "OWNER_APPROVED"`, `"total": 24`, thêm `"decision": "DEC-01 (audit 2026-12-22)"`, xoá 25 task khỏi `groups`, cập nhật `note`.

### 5.5 `vninvest_core/tests/test_queue_classification.py`

- Giữ `0 UNCLASSIFIED` (test inventory S9).
- `assert len(DEFAULT_QUEUE_ALLOWLIST) == 24`.
- Giữ `test_no_duplicate_route_classification` (đã có từ S9): không route/periodic name trùng trong `QUEUE_DOMAIN_MATRIX`.
- Với từng 25 task: `celery_app.amqp.router.route({}, task_name)['queue'] == queue đích`.
- Với từng 11 beat IN_BEAT: `SCHEDULER_QUEUE_MAP[beat_key] == queue đích` và `settings.CELERY_BEAT_SCHEDULE[beat_key]['options']['queue'] == queue đích`.
- Rollback: `QUEUE_ROUTING_SPLIT_ENABLED=false` => 25 task resolve queue snapshot cũ; beat map trả snapshot cũ.
- Control case (L-V01): task giả `x.y` không route/không allowlist => `UNCLASSIFIED`; task trong allowlist => `celery`.

## 6. Rollback

`QUEUE_ROUTING_SPLIT_ENABLED=false` (đã có, `queue_policy.py:287-297,307-316`; settings `:572`): `build_task_routes()` áp `LEGACY_ROUTE_OVERRIDES`; `build_scheduler_queue_map()` (sửa trong slice) áp `LEGACY_SCHEDULER_QUEUE_OVERRIDES`. Không cần revert code; allowlist đã xoá 25 task nhưng route legacy vẫn đưa về queue cũ.
Thứ tự rollback (O5): (1) đặt `QUEUE_ROUTING_SPLIT_ENABLED=false` + recreate worker/beat; (2) reconcile DB `PeriodicTask.queue` bằng `python /app/src/manage.py repair_beat_schedule` hoặc chờ `reconcile-beat-schedule-5m` (~300s, `settings.py:810-815`) vì `beat_reconcile.py:209-223` ghi `options.queue` từ settings xuống DB; (3) verify queue beat entry trong DB: `docker exec vninvest-core-api python /app/src/manage.py shell -c "from django_celery_beat.models import PeriodicTask; [print(p.name, p.queue) for p in PeriodicTask.objects.filter(name__in=['rebase-cafef-nightly-1900','ingest-daily-prices-1705','daily-db-backup-2am','broker-sync-positions-30m','detect-market-anomaly-alerts-5m'])]"`. Beat dùng `DatabaseScheduler` (`entrypoint.sh:76`) nên rollback KHÔNG tức thời cho tới bước (2).
---

## 7. AC bắt buộc

- **AC1 Allowlist đúng 24 + 0 UNCLASSIFIED:**
  `manage.py test vninvest_core.tests.test_queue_classification --noinput` trên VPS (DB tạm, image `:cutover`).
  Pass: `len(DEFAULT_QUEUE_ALLOWLIST)==24`; inventory test `0 UNCLASSIFIED`; evidence JSON `total=24, status=OWNER_APPROVED`.
- **AC2 Từng nhóm 25 task resolve đúng queue đích qua router thật:**
  Trong cùng test: `celery_app.amqp.router.route({}, '<task>')['queue']` == queue đích cho cả 25 (5 nhóm: 3/1/11/6/4).
  Pass: 25/25 đúng; control case: `celery_app.amqp.router.route({}, 'x.y.not.a.task').get('queue') is None` (router KHÔNG áp default; producer mới áp `task_default_queue='celery'`) VÀ test inventory với task giả gieo vào nguồn AST trả `UNCLASSIFIED` (ĐỎ) - không assert `== 'celery'`.
- **AC3 Beat IN_BEAT options.queue khớp route:**
  Với **11** task IN_BEAT thật: `settings.CELERY_BEAT_SCHEDULE[beat_key]['options']['queue'] == SCHEDULER_QUEUE_MAP[beat_key] == queue đích`.
  Ghi chú lệch audit: #10 `market_serving.reconcile_market_data_invariants` audit đánh IN_BEAT nhưng code không có beat entry (chỉ `_daily` ở `settings.py:708-712`); AC3 không yêu cầu entry cho #10.
- **AC4 Rollback flag:**
  Với `QUEUE_ROUTING_SPLIT_ENABLED=false` (env): 25 task resolve về queue snapshot cũ (`celery` hoặc queue trước S9 của task đó), beat map trả snapshot cũ; `true` => queue đích. Test parity tên queue cũ.
  Pass: khớp snapshot trong evidence (worker đo trước khi sửa).
- **AC5 Regression:**
  `manage.py test vninvest_core.tests.test_queue_classification service_ops.tests.test_queue_observability vninvest_core.tests.test_reconcile_beat_1730 vninvest_core.tests.test_price_migration_pause --noinput` (+ suite scheduler nếu repo có trong danh sách S9).
  Baseline sha `89bd632cf`; baseline count **CHƯA ĐO** - worker đo trước khi sửa.
- **AC6 Post-deploy (B9 - CHƯA CHẠY):**
  `docker exec vninvest-core-worker sh -c 'env | grep CELERY_QUEUES'` phải chứa đủ 5 queue đích; sau 1 chu kỳ beat `docker exec vninvest-core-redis redis-cli -n 3 LLEN <queue>` cho 5 queue; `GET core:1:metrics:queue:depth:celery` chỉ còn task nhẹ/transactional.
  Hiện trạng: `CHƯA CHẠY` (deploy do coordinator).

## 8. Test matrix (B6)

- Unit: classification/allowlist 24, router 25 task, beat map, rollback parity, control case.
- Integration (VPS): test DB thật + Redis db test cho metric queue depth (nếu AC6 chạy được trong phiên).
- Regression: AC5 list.
- Live/B9: AC6 `CHƯA CHẠY`.

## 9. Evidence plan (evidence-verify)

- **Invariants:** (1) 25 task không task nào mất route; (2) 24 task APPROVED không bị chuyển nhầm khỏi `celery`; (3) mỗi periodic name xuất hiện đúng 1 domain; (4) rollback flag tái lập đúng snapshot.
- **Planted-bug dự kiến (check phải ĐỎ):** (i) xoá 1 task khỏi allowlist mà không thêm route => AC1 đỏ; (ii) đổi queue đích sai 1 task => AC2 đỏ; (iii) bỏ 1 periodic name khỏi domain => AC3 đỏ.
- **Verify-ledger:** `docs/evidence/s9-queue-allowlist-reroute-1222/gates.md` - row `holds` chỉ sau RED evidence.
- **Refusal semantics:** task không route/không allowlist => UNCLASSIFIED (test đỏ), không im lặng về `celery`.
- **Bảng disposition ask/AC (seed cho B9 - O1; chốt ở B9):**

  | Ask/AC | Disposition dự kiến | Bằng chứng sẽ nộp ở B9 (lệnh + số + acceptance) |
  |---|---|---|
  | AC1 allowlist 24, 0 UNCLASSIFIED | fixed-in-slice | `manage.py test vninvest_core.tests.test_queue_classification`; `len(DEFAULT_QUEUE_ALLOWLIST)=24`; JSON `total=24, status=OWNER_APPROVED` |
  | AC2 25 task resolve queue đích | fixed-in-slice (unit) | router test 25/25; control case `x.y.not.a.task` => `queue is None` + inventory gieo mẫu => UNCLASSIFIED |
  | AC3 11 beat IN_BEAT options.queue | fixed-in-slice | `SCHEDULER_QUEUE_MAP[beat_key]` và `settings.CELERY_BEAT_SCHEDULE[beat_key].options.queue` == queue đích cho 11 entry |
  | AC4 rollback flag | fixed-in-slice (unit) | flag false => 25 task + 5 beat entry về snapshot cũ; flag true => queue đích |
  | AC5 regression | measured-with-evidence (B6) | exit code từng module; baseline count đo trước sửa tại `89bd632cf` |
  | AC6 consumer/post-deploy | deferred-B9 | `docker exec <worker> env | grep CELERY_QUEUES` đủ 5 queue; `LLEN` 5 queue sau 1 chu kỳ beat; `celery` chỉ còn task nhẹ |
  | Owner xác nhận 11 vs 12 IN_BEAT | deferred-Owner | B3-subq-oc §2; Owner chốt cách đếm (code: 11) |
  | `backfill_bulk` consumer ở ghcr/core compose | deferred-B9 | `docker-compose.ghcr.yml:129`, `packages/core/docker-compose.core.yml:67`; nếu thiếu: coordinator passthrough trước khi chuyển 3 task |

## 10. Rủi ro & giảm thiểu

1. **Chuyển nhầm task transactional** (email/billing) -> giữ đúng 24 allowlist, test khóa count + danh sách theo DEC-01 §3.1.
2. **Worker chưa consume queue đích** -> S9 passthrough đã có; AC6 verify; task nằm chờ không mất.
3. **Beat entry vẫn hardcode `celery`** -> AC3.
4. **Rollback không phủ beat** -> `LEGACY_SCHEDULER_QUEUE_OVERRIDES` + AC4.
5. **Periodic trùng domain** -> test no-duplicate.
6. **Baseline test count chưa đo** -> worker đo trước khi sửa, ghi evidence.

## 11. Deploy & rollback

- B9: merge PR -> deploy staging; verify AC6; nếu bất thường `QUEUE_ROUTING_SPLIT_ENABLED=false` + recreate (rollback không revert code).
- Không migration DB; chỉ đổi routing/config/evidence.

## 12. LIMIT

Tối đa **3 vòng** audit/fix mỗi bước. Lỗi hạ tầng không tính. Quá 3 vòng => blocker + partial state.

## 13. Commit

```
docs(plan): S9-QUEUE-ALLOWLIST-REROUTE-1222 - Slice3 theo DEC-01, 25 task chuyen queue, allowlist con 24
```

Chỉ file `docs/PLAN_S9_QUEUE_ALLOWLIST_REROUTE_1222.md`. Không push.

## 14. CHƯA XÁC MINH

1. Baseline test count/exit của AC5 tại `89bd632cf` - CHƯA ĐO.
2. Số IN_BEAT thật: đo được 11 (không phải 12 như audit; #10 không có beat entry) - cần auditor/owner xác nhận cách đếm.
3. Consumer thật cho 5 queue đích + LLEN sau 1 chu kỳ beat - AC6 `CHƯA CHẠY`.
4. Snapshot queue cũ trước thay đổi: chưa chạy script snapshot - worker làm ở B6 và commit evidence.
5. `analytics_heavy_lane` vs `market_serving_analytics` (cùng queue analytics_heavy): chọn tạo domain mới theo audit, chưa chốt với Owner có nên gộp.
6. 2 task observability S9 (`sample_queue_depths`, `check_queue_alert_health`) đã có route `realtime_scheduler` - ngoài 49 allowlist, không đụng.
