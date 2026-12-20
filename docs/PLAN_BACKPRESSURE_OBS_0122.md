# Kế hoạch Slice S9 — BACKPRESSURE-OBS-0122

> **Slice ID:** `BACKPRESSURE-OBS-0122` · **Branch:** `feat/backpressure-obs-0122` · **Claim:** `BACKPRESSURE-OBS-0122` (CAS in-progress)
> **Repo:** `vninvest` (BE-only; SOC UI ngoài scope)
> **Worktree:** `D:\Mujoco Projects\wt\backpressure-obs-0122` · **HEAD:** `e91a648e4` (claim) · **Baseline code/AC7:** `c9c704e96`
> **Ngày lập:** 2026-12-20 (Sunday, ngoài phiên)
> **Mục tiêu:** tách queue realtime_catchup / backfill_bulk / offhours có kiểm chứng, thêm backpressure có đếm cho bulk, SOC observability tổng hợp (budget %, circuit, WS, queue depth/lag) và alert 80% budget + silent-stall, rollback bằng flag.

---

## 1. Identity (bắt buộc)

```
planner: opencode-go/subq-savant-1.4-free#max
coder/worker: opencode/muse-ember-1.1-free (highest-variant: chốt tại dispatch)
auditor 1: opencode/subq-savant-1.4-free#max
auditor 2: opencode-go/beam-contributor#max
```

`iceman` là model dự trữ, không dispatch mặc định. Độc lập auditor theo **model+provider slot** (Owner directive 2026-12-16): planner `opencode-go/subq` và auditor 1 `opencode/subq` khác provider; auditor 2 `opencode-go/beam` khác family; hai auditor khác nhau và khác coder. Coordinator re-check identity từ system-reported trước dispatch B3/B8.

---

## 2. Lessons áp dụng (đúng file thật, đã verify trong repo này)

- **L-002** (`docs/LESSONS/multi-agent.md:19`): khai claim TRƯỚC khi sửa dòng đầu tiên.
- **L-M02-multi-agent** (`docs/LESSONS/multi-agent.md:94`): branch/claim strict short-name.
- **L-005** (`docs/LESSONS/multi-agent.md:55`): không tạo worktree mới khi hook chưa commit thay đổi.
- **L-B01** (`docs/LESSONS/backend.md:6`): BE test cần Postgres thật.
- **L-B02** (`docs/LESSONS/backend.md:20`): test của một slice nằm hai thư mục.
- **L-V01** (`docs/LESSONS/verification.md:10`): mọi script đo có control case biết trước đáp án.
- **L-V04** (`docs/LESSONS/verification.md:73`): khẳng định fail-closed kèm test dương tính.
- **L-G02** (`docs/LESSONS/build-gates.md:19`): nhất quán nhãn `CHƯA XÁC MINH`/`CHƯA CHẠY`.
- **L-M08** (`docs/LESSONS/multi-agent-2.md:48`): đọc runbook VPS §12 trước thí nghiệm; dọn tài nguyên tạm.

---

## 3. Scope / Non-goals / Claim

**SCOPE (theo claim CAS `BACKPRESSURE-OBS-0122`: `packages/core/backend/src/**` + docs):**

- `packages/core/backend/src/vninvest_core/queue_policy.py` — queue mới `realtime_catchup`, `backfill_bulk`, `webhooks_queue` (nếu chốt); bảng phân loại; flag rollback routing.
- `packages/core/backend/src/vninvest_core/settings.py` — beat entries `sample-queue-depths-60s`; env ngưỡng alert/backpressure/watchdog.
- `packages/core/backend/src/market_data/tasks.py` — task `dnse_ws_gap_catchup` (tách từ S3 inline, chỉ phần queue isolation).
- `packages/core/backend/src/market_data/dnse_ws_stream.py` — enqueue catch-up thay vì chạy inline (giữ nguyên logic `_run_gap_catchup`).
- `packages/core/backend/src/market_data/provider_budget.py` — helper public `snapshot_buckets()` (đọc hash state + config).
- `packages/core/backend/src/market_data/vnbroker_provider_health.py` — helper public `snapshot_circuits()` (Redis state + DB mirror).
- `packages/core/backend/src/service_ops/queue_observability.py` (MỚI) — builder summary (depth/lag/budget/circuit/ws).
- `packages/core/backend/src/service_ops/views/queue_observability.py` (MỚI) + `service_ops/urls.py` — endpoint SOC.
- `packages/core/backend/src/service_ops/tasks.py` — task sample depth + alert helper (tái dùng `UnifiedAlert` convention).
- `packages/core/backend/src/service_ops/tests/test_queue_observability.py` (MỚI).
- `packages/core/backend/src/vninvest_core/tests/test_queue_classification.py` (MỚI) — AC1/AC2/AC6 routing parity.
- `docs/PLAN_BACKPRESSURE_OBS_0122.md` (file này) + evidence `docs/evidence/backpressure-obs-0122/`.

**Non-goals:**

- Không sửa logic nghiệp vụ task, không đổi budget/circuit semantics (`provider_budget.acquire`, `vnbroker_provider_health` decision logic giữ nguyên; chỉ thêm helper đọc).
- Không mua quota, không đổi routing provider S4.
- Không sửa compose ngoài passthrough tối thiểu do coordinator làm ở B9 (deny-list); plan nêu chính xác dòng/service cần thêm.
- Không làm UI dashboard mới (chỉ BE endpoint/data; SOC frontend ở slice khác).
- Không đổi tên queue cũ đang chạy (`enrichment_offhours`, `enrichment_eod` giữ).

**Claim CAS:** `origin/vnsc-claims:BACKPRESSURE-OBS-0122.json` in-progress; `files` gồm `packages/core/backend/src/**`, plan, evidence, claims, ledger, handoffs; `denyExemptions: []`.

---

## 4. Baseline & đo lường (B1)

- Baseline sha AC7: `c9c704e96` (docs closeout; code tương đương commit ngay trước); HEAD claim `e91a648e4`.
- Baseline test (VPS §12.3, DB tạm riêng, danh sách AC7) => **CHƯA ĐO**; coder đo trước khi sửa.
- Hàng queue đo trên staging 2026-12-20 (SSH read-only, Redis db3 `LLEN`): `celery=16703`, `realtime_prefetch=0`, `realtime_scheduler=0`, `realtime_stream=0`, `enrichment_offhours=55`, `enrichment_eod=712`, `analytics_heavy=1845`, `manual_on_demand=5365`, `screener=401`.
- Throughput/lag cơ sở: **CHƯA ĐO** (không có số task/phút tin cậy) => lag phải ghi `CHƯA ĐO` cho tới khi có sampler (mục 6.3).
- Consumers đo bằng `docker inspect` trên staging: `core-worker` (concurrency 2) consume `celery,enrichment_offhours,enrichment_eod,manual_on_demand,analytics_heavy`; `core-worker-realtime-prefetch` (4) consume `realtime_prefetch,realtime_scheduler`; `core-worker-realtime-stream` (4) consume `realtime_stream`.
---

## 5. Hiện trạng đã tự xác minh (file:line)

| Thành phần | File:line | Hiện trạng |
|---|---|---|
| Queue registry | `vninvest_core/queue_policy.py:5-21` | 9 queue khai báo; `webhooks_queue` KHÔNG có trong registry |
| Default queue | `vninvest_core/celery.py:22` | `task_default_queue='celery'` |
| Task routes / beat map | `queue_policy.py:224-239` | Sinh từ `QUEUE_DOMAIN_MATRIX` (`:24-214`) |
| Beat schedule | `vninvest_core/settings.py:571+` | ~59 entry; PeriodicTask DB reconcile `service_ops/beat_reconcile.py`, drift check `vninvest_core/management/commands/check_scheduler_queue_drift.py` |
| Workers (staging/prod) | `docker-compose.prod.yml:134-164,219-252,259-291` | core-worker (conc 2) `celery,enrichment_offhours,enrichment_eod,manual_on_demand,analytics_heavy`; realtime-prefetch (4) `realtime_prefetch,realtime_scheduler`; realtime-stream (4) `realtime_stream` |
| Hàng queue đo 2026-12-20 | Redis db3 `LLEN` | celery=16703, realtime_prefetch=0, realtime_scheduler=0, realtime_stream=0, enrichment_offhours=55, enrichment_eod=712, analytics_heavy=1845, manual_on_demand=5365, screener=401 |
| Orphan queue 1 | `screener` | Không worker prod/staging consume (dev có `core-worker-screener` `docker-compose.dev.yml:462-475`) ⇒ 401 task kẹt |
| Orphan queue 2 | `identity_access/tasks.py:233` `queue='webhooks_queue'` (task được dùng: `webhook_dispatcher.py:51-60`, `views_webhooks.py:302-303`) | Queue không khai báo/không consumer ⇒ webhook không bao giờ chạy |
| Dangling periodic | `queue_policy.py:133` `run_stream_consumer_batch` | Không có task cùng tên trong src |
| Budget state | `market_data/provider_budget.py:301-307` | Hash `core:1:budget:{bucket}` (`tokens`, `last`) + `:day`; capacity từ `_bucket_config` (`:265-298`, SOC config) |
| Circuit state | `market_data/vnbroker_provider_health.py:194-203` | Hash `core:1:circuit:{provider}:{domain}` (`state`,`failures`,`opened_at`,`cooldown_until`,`last_error_class`...), aggregate `:203`; DB mirror `VnbrokerProviderHealth` `market_data/models.py:592-650` |
| WS metrics | `market_data/dnse_ws_stream.py:31-43` | `core:1:metrics:dnse_ws:{connections,subscriptions,reconnects_total,leader,gap_catchup_pending,heartbeat,last_frame_age_seconds}` |
| SOC surface hiện hữu | `service_ops/urls.py:191`; `service_ops/views/dataops_observability.py:76-80` | `GET /operator/soc/dataops/observability/` → `build_market_data_observability_summary()` (`service_ops/dataops_market_data.py`) |
| Alert hook hiện hữu | `service_ops/tasks.py:447-498` | Tạo `UnifiedAlert` (SYSTEM) với dedup `source_ref` + cooldown `SOC_ALERT_COOLDOWN_HOURS` |
| Depth helper | `service_ops/tasks.py:841-853` | `_get_redis_queue_depth(queue)` - timeout ngắn, tái dùng được |
| Backpressure precedent | `service_ops/tasks.py:1147-1157` | Bỏ dispatch khi `queue_depth > REALTIME_PREFETCH_MAX_QUEUE_DEPTH` (chỉ 1 luồng tier scheduler) |

---

## 6. Quyết định thiết kế (chốt tại plan, auditor verify)

### 6.1 Phân loại queue (S9 #1)

Queue mới: `realtime_catchup`, `backfill_bulk`; bổ sung `webhooks_queue` vào registry. Giữ nguyên tên cũ còn sống (`enrichment_offhours`, `enrichment_eod`, ...).

| Nhóm task hiện hữu | Nguồn | Queue hiện tại | Queue S9 | Ghi chú |
|---|---|---|---|---|
| `market_data.tasks.run_dnse_ws_stream_task` + beat `ensure-dnse-ws-stream-60s` | `queue_policy.py:127-135` | realtime_stream | **realtime_stream** | Leader WS giữ riêng |
| `bridge_dnse_ws_ticks` + `bridge-dnse-ws-ticks-5s`, `materialize-session-facts-5m`, `materialize-symbol-snapshot-30s`, `materialize-bucket-facts-5m` | `:94-110` | realtime_prefetch | **realtime_prefetch** | Fast lane |
| `data_ingest.tasks.warm_intraday_universe` + beat `warm-intraday-realtime-5m` | `:94-110` | realtime_prefetch | **realtime_catchup** | REST warm = catch-up |
| Gap catch-up hiện inline trong `DNSEWSService._run_gap_catchup` | `dnse_ws_stream.py:1242+` | (không queue) | **realtime_catchup** qua task mới `market_data.tasks.dnse_ws_gap_catchup` | Tách enqueue, giữ nguyên logic |
| `schedule_realtime_prefetch_shards` + beat `schedule-realtime-prefetch-shards` | `:81-89` | realtime_scheduler | **realtime_scheduler** | Giữ |
| `backfill_intraday_tick_system`, `backfill_intraday_tick_user`, backfill hẹn giờ `data_ingest/tasks.py:2695,2884,3216,3393`; planner dispatch `global_symbol_planner.py:439`, `service_ops/views/scheduler.py:584`, `admin_ops/views.py:2234`, `dataops_planner.py:295`, `stock_mgmt_native_views.py:4215` | manual_on_demand | **backfill_bulk** | Bulk không được chặn realtime |
| `manual_*`, `run_signal_detection_job`, `run_scrape_cycle`, `scrape_cell_task`, `run_market_data_queue_tier_scheduler`, `cleanup_market_data_parity_snapshots`, `monitor_market_data_parity_retention_health`, `reconcile_stale_running_service_run_logs` | `:180-201` | manual_on_demand | **manual_on_demand** | Tương tác/ops |
| `backfill_daily_prices`, `materialize_symbol_snapshot`, `fetch_and_upsert_price_board` + beat EOD | `:142-156` | enrichment_eod | **enrichment_eod** | Offhours giữ |
| `enrich_*`, pre5y, deep history, DNSE quarterly backfill, reconcile EOD | `:157-179` | enrichment_offhours | **enrichment_offhours** | Offhours giữ |
| `deliver_webhook` | `identity_access/tasks.py:233` | webhooks_queue (không khai báo) | **webhooks_queue** (thêm registry) | Coordinator thêm vào `core-worker` |
| `materialize_unified_alerts`, whale/order-flow materializers | `:112-126` | analytics_heavy | **analytics_heavy** | Giữ |
| `screener_*` | `:204-213` | screener | **screener** | Coordinator thêm consumer (đang 401 kẹt) |
| `run_stream_consumer_batch` | `:133` | realtime_stream | **bỏ entry** | Task không tồn tại |

- **Compose passthrough (coordinator làm ở B9, deny-list):** thêm `realtime_catchup` vào `CELERY_QUEUES` của `core-worker-realtime-stream`; `backfill_bulk`, `screener`, `webhooks_queue` vào `CELERY_QUEUES_BACKFILL` của `core-worker`; thêm các env `QUEUE_ROUTING_SPLIT_ENABLED`, `QUEUE_STALL_*`, `BUDGET_ALERT_REMAINING_PCT`, `BULK_QUEUE_MAX_DEPTH` vào đúng service. Lý do đặt `realtime_catchup` ở worker realtime-stream: concurrency 4, task WS chỉ chiếm 1 slot, catch-up là REST chậm nên không chung slot với bridge 5s ở prefetch.
- **Catch-up task:** `dnse_ws_gap_catchup(symbols, gap_seconds, cfg_snapshot)` gọi lại đúng `DNSEWSService._run_gap_catchup` (không copy logic); `dnse_ws_stream` thay lệnh gọi inline bằng enqueue + metric `DNSE_WS_GAP_CATCHUP_ENQUEUED`; khi enqueue fail (backpressure) ghi `DNSE_WS_GAP_CATCHUP_DEFERRED` như hiện có.

### 6.2 Backpressure có đếm (S9 #2)

- Module `service_ops/backpressure.py` (MỚI) `guarded_enqueue(task, *, queue, kwargs=None, max_depth, realtime=False) -> str`:
  - Đọc depth bằng `_get_redis_queue_depth` (`service_ops/tasks.py:841`).
  - Bulk (`backfill_bulk`, `enrichment_*`): `depth >= max_depth` ⇒ **không enqueue**, trả `'deferred'`, metric `core:1:metrics:queue:deferred:{queue}` + log; caller hẹn beat sau (không mất việc, không đổi kết quả task).
  - Realtime (`realtime_catchup`, `realtime_stream`): **không bao giờ drop** - vẫn enqueue, nhưng nếu `depth >= max_depth` ghi metric `core:1:metrics:queue:realtime_over:{queue}` và catch-up nhẹ được hẹn lại (defer + đếm), không bỏ im lặng.
  - Fail-open khi Redis lỗi: enqueue như bình thường + log warning (không chặn việc thật).
- Áp tại các điểm enqueue bulk đã liệt kê §6.1 (planner/scheduler/admin/dataops). Coder ghi exact call sites đã sửa vào evidence.
- Ngưỡng `BULK_QUEUE_MAX_DEPTH` default 1000 (đo manual_on_demand hiện 5365 > ngưỡng ⇒ guard có tác dụng ngay khi bật; số này là khởi điểm, hiệu chỉnh sau đo).

### 6.3 Observability SOC (S9 #3)

- Endpoint BE (surface sẵn có, không UI mới): `GET /operator/soc/dataops/queue-observability/` - `QueueObservabilityView(SOCBaseView)` + `service_ops/urls.py` cạnh `dataops/observability/` (`:191`), trả envelope `build_queue_observability_summary()` từ `service_ops/queue_observability.py` (MỚI).
- Shape:
```
{
  "queues":   [{"name","depth","lag_seconds","stalled","drain_per_min","samples"}],
  "budgets":  [{"bucket","tokens","capacity","used_pct","remaining_pct"}],
  "circuits": [{"provider","domain","state","failures","opened_at","cooldown_until","last_error_class"}],
  "ws":       {"connections","subscriptions","last_frame_age_seconds","heartbeat_age_seconds","leader"},
  "generated_at": "<iso>"
}
```
- Nguồn đọc (không đổi semantics):
  - `queues`: `LLEN` + sample list (dưới).
  - `budgets`: helper public mới `provider_budget.snapshot_buckets()` - scan `core:1:budget:*` (bỏ `:day`), `HGET tokens`, capacity từ `_bucket_config(bucket)` (`provider_budget.py:265-298`); `used_pct = 1 - min(tokens, capacity)/capacity`, `remaining_pct = 100 - used_pct`.
  - `circuits`: helper public mới `vnbroker_provider_health.snapshot_circuits()` - scan `core:1:circuit:{provider}:*` (bỏ `:probe:`), đọc hash `state,failures,opened_at,cooldown_until,last_error_class`; fallback DB mirror `VnbrokerProviderHealth` (`market_data/models.py:592-650`) khi Redis thiếu. Lịch sử transition đầy đủ **CHƯA XÁC MINH** (chỉ có state hiện tại + `opened_at`/`open_count`).
  - `ws`: `core:1:metrics:dnse_ws:*` (`dnse_ws_stream.py:31-43`); heartbeat_age = now - heartbeat.
- Sampler: task `service_ops.tasks.sample_queue_depths` mỗi 60s, beat entry `sample-queue-depths-60s` → queue `realtime_scheduler` (`options.queue`), `expire_seconds` 55:
  - mỗi queue: `LPUSH core:1:metrics:queue:samples:{queue} <depth>` + `LTRIM 0 29` + `EXPIRE 86400`; `SET core:1:metrics:queue:depth:{queue} <depth>`.
  - không đặt TTL ngắn cho samples (giữ 24h để debug); depth key TTL 24h.
- **Công thức lag (nêu rõ):** với w = 10 mẫu gần nhất (10 phút, 60s/mẫu):
  - `depth_now = samples[0]`, `depth_w = samples[w]`.
  - `drain_per_min = max(0, (depth_w - depth_now) / w)`.
  - `depth_now == 0` ⇒ `lag_seconds = 0`.
  - `drain_per_min > 0` ⇒ `lag_seconds = round(depth_now / (drain_per_min / 60))` (upper-bound: thời gian xả hết ở tốc độ rút ròng hiện tại, KHÔNG phải latency từng task).
  - `drain_per_min == 0` và `depth_now > 0` ⇒ `lag_seconds = null`, `stalled = depth_now >= QUEUE_STALL_MIN_DEPTH`.
  - Thiếu mẫu (< w+1) ⇒ `lag_seconds = null`, `samples` ghi số có, lý do `CHUA_DO`.

### 6.4 Alert (S9 #4)

- **Định nghĩa chốt "80% budget":** đã dùng ≥ 80% ⇔ `remaining_pct <= 20` (một định nghĩa duy nhất, dùng xuyên endpoint/alert/test).
- **Silent-stall:** `depth >= QUEUE_STALL_MIN_DEPTH` (default 1) VÀ depth không giảm qua `QUEUE_STALL_WINDOW_MIN` mẫu (default 10 phút) VÀ worker cho queue đó không sống (`celery_app.control.ping(timeout=1)` rỗng hoặc queue không nằm trong `CELERY_QUEUES` của worker nào). Mất worker heartbeat cũng là điều kiện.
- **Phát hiện/chạy ở đâu:** trong `sample_queue_depths` (beat 60s, §6.3) - sau khi ghi mẫu, kiểm ngưỡng và gọi `_emit_ops_alert`.
- **Kênh cảnh báo:** tái dùng convention hiện hữu `UnifiedAlert` (SYSTEM) với dedup `source_ref` + cooldown `SOC_ALERT_COOLDOWN_HOURS`, theo pattern `_upsert_service_health_alert` (`service_ops/tasks.py:447-498`). `source_ref`: `budget-80:{bucket}`, `queue-stall:{queue}`. Không phát minh kênh mới.
- Env: `BUDGET_ALERT_REMAINING_PCT` default 20; `QUEUE_STALL_WINDOW_MIN` default 10; `QUEUE_STALL_MIN_DEPTH` default 1.

### 6.5 Rollback routing (S9 #5)

- Env `QUEUE_ROUTING_SPLIT_ENABLED` default `true`, đọc trong `queue_policy.build_task_routes()`/`build_scheduler_queue_map()`.
- Khi `false`, áp `LEGACY_ROUTE_OVERRIDES` (task đã chuyển → queue cũ): `warm_intraday_universe` → `realtime_prefetch`; `dnse_ws_gap_catchup` → `realtime_stream`; các backfill đã chuyển → `manual_on_demand`.
- Verify: `docker exec vninvest-core-api sh -c 'QUEUE_ROUTING_SPLIT_ENABLED=false python /app/src/manage.py shell -c "from vninvest_core.queue_policy import TASK_ROUTES; print(TASK_ROUTES[\"market_data.tasks.dnse_ws_gap_catchup\"])"'` => `{'queue': 'realtime_stream'}`.
- Rollback này không cần revert code; compose passthrough queue mới giữ nguyên (không hại).

---

## 7. AC bắt buộc

- **AC1 Bảng phân loại queue đủ:** test `vninvest_core.tests.test_queue_classification`:
  - mọi queue trong `QUEUE_DOMAIN_MATRIX` thuộc `QUEUE_NAMES`; mọi task name trong `TASK_ROUTES` và periodic trong `SCHEDULER_QUEUE_MAP` khớp bảng §6.1.
  - mọi Celery task đã đăng ký (import app) thuộc `TASK_ROUTES` HOẶC allowlist "default celery có chủ đích" (ghi rõ từng tên) - không sót task rơi `celery` ngoài ý muốn.
  - `run_stream_consumer_batch` không còn; `deliver_webhook` có queue trong registry.
  Pass: 0 task ngoài bảng/allowlist.
- **AC2 Realtime catch-up riêng, không kẹt bulk:** test `test_gap_catchup_routed_to_realtime_catchup` (TASK_ROUTES) + `test_catchup_not_blocked_by_bulk_depth` (FakeRedis LLEN backfill_bulk/manual lớn, `guarded_enqueue` cho catch-up vẫn route đúng queue và không bị defer-drop).
- **AC3 Backpressure bulk có đếm:** test `test_bulk_deferred_when_depth_over`, `test_realtime_never_dropped`, `test_redis_error_fail_open`: depth vượt ngưỡng ⇒ bulk trả `deferred` + metric `core:1:metrics:queue:deferred:{queue}`; realtime vẫn enqueue + metric; Redis lỗi ⇒ enqueue + warning.
- **AC4 SOC data đúng:** test `test_summary_matches_seeded_redis_and_db` (seed budget hash tokens/capacity, circuit hash, dnse_ws metric keys, queue list; assert đúng từng số), `test_lag_formula` (mẫu depth giảm đều ⇒ lag đúng công thức; depth đứng yên ⇒ null + stalled; thiếu mẫu ⇒ CHUA_DO).
- **AC5 Alert:** `test_budget_alert_at_80pct` (seed remaining=20 ⇒ alert; 21 ⇒ không), `test_silent_stall_alert` (samples đứng yên + ping rỗng, cửa sổ rút ngắn ⇒ alert; depth giảm ⇒ không), `test_alert_cooldown_dedup`.
- **AC6 Rollback routing:** `test_legacy_routes_when_split_disabled` (env false ⇒ map đúng queue cũ cho các task đã chuyển), `test_split_routes_when_enabled`.
- **AC7 Regression:** `manage.py test service_ops.tests.test_queue_recovery_slice_f service_ops.tests.test_scheduler_catalog vninvest_core.tests.test_reconcile_beat_1730 vninvest_core.tests.test_price_migration_pause market_data.tests.test_rebase_s4 vninvest_core.tests.test_queue_classification service_ops.tests.test_queue_observability --noinput`; baseline sha `c9c704e96`, baseline count **CHƯA ĐO** (coder đo trước khi sửa; danh sách module chốt lại ở B1 nếu có module không tồn tại).
- **AC8 Post-deploy (B9):** coordinator thêm passthrough compose (§6.1) + recreate; verify `docker exec <worker> env` có queue mới; `LLEN realtime_catchup`/`backfill_bulk`; gọi endpoint SOC có số thật (`/operator/soc/dataops/queue-observability/`); đo lại `manual_on_demand`/`celery` trước-sau. Hoặc `CHƯA CHẠY` + lệnh trên.

---

## 8. Test matrix (B6)

- Unit: routing/classification, rollback parity, backpressure, lag formula, alert thresholds, SOC summary (seeded).
- Integration (VPS): endpoint SOC đọc Redis/DB thật trong DB tạm + Redis db test (hoặc seed key thật trên db3 staging có kiểm soát, xoá sau đo).
- Regression: AC7 list.
- Live: AC8 `CHƯA CHẠY`.

---

## 9. Rủi ro & giảm thiểu

1. **Đổi routing làm task chạy sai queue/chậm** → bảng phân loại đầy đủ + AC1 allowlist + flag rollback + AC6 parity; compose passthrough trước khi bật.
2. **Queue mới không consumer** → AC8 verify `env` + `LLEN`; nếu chưa có worker thì task nằm chờ (không mất) và alert silent-stall sẽ bắt.
3. **Lag ước lượng sai** (chỉ là upper-bound theo net drain, không phải latency) → ghi rõ công thức + `CHUA_DO` khi thiếu mẫu; không dùng lag để kết luận SLA.
4. **Alert nhiễu** (cooldown, ngưỡng sai) → dedup `source_ref` + cooldown hiện hữu; ngưỡng env hoá; test biên 20/21.
5. **Backpressure chặn nhầm việc thật** → bulk defer (không drop), realtime không bao giờ drop; fail-open khi Redis lỗi.
6. **SOC endpoint nặng khi scan nhiều key** → giới hạn scan (queue cố định, budget/circuit key count nhỏ), timeout Redis ngắn như `_get_redis_queue_depth`.
7. **Sampler chiếm slot realtime_scheduler** → task rất nhẹ (vài LLEN); nếu đo thấy ảnh hưởng, chuyển sang `celery` queue ở revision sau.

---

## 10. Deploy & rollback

- Deploy: merge `dev` → `bash scripts/deploy-staging.sh` (runbook §12). Coordinator thêm passthrough compose + env trước, recreate worker/api liên quan.
- Rollback: `QUEUE_ROUTING_SPLIT_ENABLED=false` + recreate (task về queue cũ); tắt sampler bằng cách bỏ beat entry hoặc set `QUEUE_OBS_ENABLED=false`; không revert code bắt buộc.
- Không migration DB mới.

---

## 11. LIMIT

Tối đa **3 vòng** audit/fix mỗi bước. Lỗi hạ tầng không tính. Quá 3 vòng ⇒ blocker + partial state.

---

## 12. Commit

```
docs(plan): BACKPRESSURE-OBS-0122 - S9 tach queue realtime/backfill/offhours + SOC observability
```

Chỉ file `docs/PLAN_BACKPRESSURE_OBS_0122.md`. Không push.

---

## 13. CHƯA XÁC MINH

1. Throughput/task-per-minute từng queue: **CHƯA ĐO** ⇒ lag chỉ có sau sampler và là upper-bound (§6.3).
2. Worker heartbeat mechanism đầy đủ khi container chết (ping Celery có thể rỗng giả nếu broker chậm) - test sẽ dùng ping mock; live CHƯA CHẠY.
3. Lịch sử circuit transition: DB mirror chỉ có state hiện tại + `opened_at`; không có audit history (nếu cần thêm bảng, ngoài scope).
4. `REALTIME_PREFETCH_MAX_QUEUE_DEPTH` hiện tại = 20 (`service_ops/tasks.py:70`) - baseline guard chỉ áp tier scheduler; S9 tổng quát hoá.
5. Baseline test count AC7 của sha `c9c704e96` - CHƯA ĐO.
6. Compose passthrough thật cho `realtime_catchup`/`backfill_bulk`/`screener`/`webhooks_queue` - coordinator làm ở B9, CHƯA CHẠY.
7. Hành vi `celery.control.ping` từ process Django tới các worker thật - CHƯA CHẠY.
8. `webhooks_queue`/`screener` orphan: số task kẹt đo được lúc plan (401 screener); lịch sử đầy đủ CHƯA XÁC MINH.