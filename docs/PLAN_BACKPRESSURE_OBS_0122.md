# Kế hoạch Slice S9 — BACKPRESSURE-OBS-0122 (revision B3 vòng 1)

> **Slice ID:** `BACKPRESSURE-OBS-0122` · **Branch:** `feat/backpressure-obs-0122` · **Claim:** `BACKPRESSURE-OBS-0122` (CAS in-progress)
> **Repo:** `vninvest` (BE-only; SOC UI ngoài scope)
> **Worktree:** `D:\Mujoco Projects\wt\backpressure-obs-0122` · **HEAD claim:** `e91a648e4` · **Plan v0:** `88381799b` · **Baseline AC7:** `c9c704e96`
> **Ngày lập:** 2026-12-20 (Sunday, ngoài phiên)
> **Mục tiêu:** tách queue realtime_catchup / backfill_bulk / offhours có kiểm chứng đầy đủ, bỏ các override `queue=` cứng, backpressure phủ mọi đường enqueue, SOC observability (budget % đúng đơn vị, circuit, WS, queue depth/lag có trạng thái đo), alert 80% + silent-stall, rollback bằng flag.

---

## 1. Identity (bắt buộc)

```
planner: opencode-go/subq-savant-1.4-free#max
coder/worker: opencode/muse-ember-1.1-free (highest-variant: chốt tại dispatch)
auditor 1: opencode/subq-savant-1.4-free#max
auditor 2: opencode-go/beam-contributor#max
```

`iceman` là model dự trữ. Độc lập auditor theo **model+provider slot** (Owner 2026-12-16): planner `opencode-go/subq` khác auditor 1 `opencode/subq`; auditor 2 `opencode-go/beam` khác family; hai auditor khác nhau và khác coder. Coordinator re-check identity từ system-reported trước dispatch.

---

## 2. Lessons áp dụng (đúng file thật)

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

- `packages/core/backend/src/vninvest_core/queue_policy.py` — queue mới `realtime_catchup`, `backfill_bulk`, `webhooks_queue`; allowlist default-queue; bỏ glob chết; flag rollback.
- `packages/core/backend/src/vninvest_core/queue_allowlist.py` (MỚI) — allowlist tường minh `task -> lý do` cho task default `celery`.
- `packages/core/backend/src/vninvest_core/settings.py` — beat entries (`sample-queue-depths-60s`), `options.queue` tường minh cho 15 beat entry chưa route; env ngưỡng.
- `packages/core/backend/src/market_data/tasks.py` — task `dnse_ws_gap_catchup` (single-flight + dedupe), factory service dùng chung.
- `packages/core/backend/src/market_data/dnse_ws_stream.py` — bỏ nhánh catch-up inline (pump chỉ enqueue); factory `build_ws_service()`.
- `packages/core/backend/src/market_data/provider_budget.py` — helper public `snapshot_buckets()` đúng đơn vị/refill/day.
- `packages/core/backend/src/market_data/vnbroker_provider_health.py` — helper public `snapshot_circuits()`.
- `packages/core/backend/src/service_ops/queue_observability.py` (MỚI) — builder summary.
- `packages/core/backend/src/service_ops/views/queue_observability.py` (MỚI) + `service_ops/urls.py`.
- `packages/core/backend/src/service_ops/tasks.py` — sampler (mẫu có timestamp), alert helper; `_get_redis_queue_depth` trả `None` khi lỗi.
- `packages/core/backend/src/service_ops/backpressure.py` (MỚI) — helper enqueue + self-guard.
- `packages/core/backend/src/market_serving/realtime_prefetch.py` — bỏ `queue=` override (`:338,443,488,522`).
- `packages/core/backend/src/data_ingest/tasks.py` — bỏ `queue=` decorator/dispatch (`:2692-2699,2884,3390-3396,3214-3217,1307-1326`).
- Tests: `vninvest_core/tests/test_queue_classification.py` (MỚI), `service_ops/tests/test_queue_observability.py` (MỚI), `market_data/tests/test_dnse_ws_stream_runtime.py` (catch-up task).
- `docs/PLAN_BACKPRESSURE_OBS_0122.md` (file này) + evidence `docs/evidence/backpressure-obs-0122/`.

**Non-goals:**

- Không sửa logic nghiệp vụ task; không đổi budget/circuit decision semantics (chỉ helper đọc + guard queue).
- Không mua quota, không đổi routing provider S4.
- Không sửa compose ngoài passthrough tối thiểu do coordinator ở B9.
- Không làm UI dashboard mới (chỉ BE endpoint).
- Không đổi tên queue cũ đang chạy.

**Claim CAS:** `origin/vnsc-claims:BACKPRESSURE-OBS-0122.json` in-progress; `files` gồm `packages/core/backend/src/**`, plan, evidence, claims, ledger, handoffs; `denyExemptions: []`.

---

## 4. Baseline & đo lường (B1)

- Baseline AC7 sha `c9c704e96` (docs closeout; code tương đương commit ngay trước); HEAD claim `e91a648e4`.
- Baseline test AC7 => **CHƯA ĐO**; coder đo trước khi sửa.
- Hàng queue đo 2026-12-20 (Redis db3, read-only; beam đo lại cùng ngày xác nhận): `celery≈17.4k`, `manual_on_demand≈5.6k`, `analytics_heavy≈1.9k`, `enrichment_eod≈750`, `screener≈416` (orphan), `enrichment_offhours≈58`, `realtime_* = 0`.
- Throughput/lag cơ sở: **CHƯA ĐO**.
- Worker consumers (docker inspect): core-worker (conc 2) `celery,enrichment_offhours,enrichment_eod,manual_on_demand,analytics_heavy`; realtime-prefetch (4) `realtime_prefetch,realtime_scheduler`; realtime-stream (4) `realtime_stream`.

---

## 5. Hiện trạng đã tự xác minh (file:line)

| Thành phần | File:line | Hiện trạng |
|---|---|---|
| Queue registry | `vninvest_core/queue_policy.py:5-21` | 9 queue; thiếu `webhooks_queue` |
| Default queue | `vninvest_core/celery.py:22` | `task_default_queue='celery'` |
| Task routes / beat map | `queue_policy.py:224-239` | Sinh từ `QUEUE_DOMAIN_MATRIX` `:24-214` |
| Beat schedule | `vninvest_core/settings.py:571+` | 53 entry literal (7 có thể bị pop khi `PRICE_MIGRATION_PAUSED` `:999-1010`) |
| Task inventory | AST độc lập (subq-oc) | 103 `@shared_task` (rg đếm text 105 - coder chốt bằng script); 55 task không route/không `queue=` ⇒ `celery`; 15 beat entry thuộc nhóm này |
| Glob chết | `queue_policy.py:157-179,180-201` | `enrich_*`, `manual_*` khớp 0 task thật |
| Orphan `screener` | prod/staging không consumer (dev có `docker-compose.dev.yml:462-475`) | 416 task kẹt |
| Orphan webhook | `identity_access/tasks.py:233` (`deliver_webhook`), `:305` retry, `:323` cleanup | `webhooks_queue` không registry/consumer |
| Dangling periodic | `queue_policy.py:133` `run_stream_consumer_batch` | Không task |
| Override `queue=` | `market_serving/realtime_prefetch.py:338,443,488,522`; `data_ingest/tasks.py:2692-2699,2884,3390-3396,3214-3217,1307-1326` | Vô hiệu hoá TASK_ROUTES cho các task này |
| Enqueue bulk khác | `data_ingest/views.py:549,614`; `service_ops/services/backfill_service.py:56`; `market_data/promotion_fast_path.py:101`; `signal_intelligence/management/commands/recover_whale_auction_canonical.py:120` | Chưa có guard |
| Budget state | `market_data/provider_budget.py:301-307`; config `_bucket_config(provider,bucket,cfg)` `:253` | Hash `core:1:budget:{bucket}` tokens/last + `:day`; tokens stale từ `last` |
| Circuit state | `market_data/vnbroker_provider_health.py:194-203`; mirror `market_data/models.py:592-650` | Hash state/failures/opened_at/... |
| WS metrics | `market_data/dnse_ws_stream.py:31-43` | `core:1:metrics:dnse_ws:*` |
| SOC surface | `service_ops/urls.py:191`; `service_ops/views/dataops_observability.py:76-80` | `GET /operator/soc/dataops/observability/` (SOCBaseView) |
| Alert hook | `service_ops/tasks.py:447-498` | `UnifiedAlert` SYSTEM + dedup `source_ref` + cooldown |
| Depth helper | `service_ops/tasks.py:841-857` | Trả 0 khi Redis lỗi (che loi) |
| Backpressure precedent | `service_ops/tasks.py:70,1147-1166` | `REALTIME_PREFETCH_MAX_QUEUE_DEPTH = 20`, chỉ tier scheduler |
---

## 6. Quyết định thiết kế (chốt tại plan, auditor verify)

### 6.1 Inventory 103 task + allowlist sinh tự động (S9 #1, subq O1)

- Queue mới trong registry: `realtime_catchup`, `backfill_bulk`, `webhooks_queue`.
- **Cơ chế sinh allowlist (không phải bảng tay tĩnh):**
  - `scripts/queue_task_inventory.py` (MỚI) AST quét `packages/core/backend/src/**/*.py`, lấy mọi decorator `@shared_task`/`@app.task` (tên = `name=` hoặc `module.func`), xuất JSON sorted `[{task, module, line, queue= nếu có}]`. Script là nguồn duy nhất của inventory; coder chạy và dán output vào evidence.
  - `vninvest_core/queue_allowlist.py` (MỚI): `DEFAULT_QUEUE_ALLOWLIST: dict[str, str]` (task -> lý do) cho các task CHỦ ĐÍCH ở default `celery`. Mọi task không có trong TASK_ROUTES và không trong allowlist = `UNCLASSIFIED`.
  - Hàm phân giải `resolve_task_queue(task_name) -> str | None`: fnmatch TASK_ROUTES (Celery MapRoute hỗ trợ glob) -> allowlist -> `None`.
- **AC1 là test tự động** `vninvest_core.tests.test_queue_classification`:
  - Control case (L-V01): 3 task giả (`x.y`, `data_ingest.tasks.enrich_x`, `manual_foo`) -> classifier trả đúng queue/UNCLASSIFIED.
  - Inventory thật: assert **0 UNCLASSIFIED** (103 task đều có queue hoặc allowlist lý do).
  - Mọi route/glob trong TASK_ROUTES khớp >= 1 task thật (bắt `enrich_*`, `manual_*` chết) trừ glob động có ghi lý do trong allowlist.
  - Mọi beat entry có queue xác định: task trong TASK_ROUTES HOẶC `options.queue` tường minh; 15 entry đang thiếu phải được gán.
- **Sửa glob chết:** khảo sát 2026-12-20: KHÔNG có task nào tên chứa `enrich` trong `src` (rg chỉ thấy trong `queue_policy.py`) => `enrich_*` và periodic `enrich_history_bars` đều dangling - xoá glob + entry, hoặc gán đúng task thật nếu inventory tìm thấy. `manual_*` cũng khớp 0 => xoá/thay danh sách tường minh. AC1 kiểm mọi thay đổi.
- **15 beat entry chưa route:** mỗi entry được gán `options: {'queue': ...}` tường minh (queue theo tính chất task; nếu chủ đích default thì `'celery'` + đưa task vào allowlist lý do).
- **Họ webhook:** `deliver_webhook` -> `webhooks_queue` (có registry); `retry_failed_webhooks` (`identity_access/tasks.py:305`), `cleanup_webhook_deliveries` (`:323`) -> `webhooks_queue` hoặc allowlist lý do.
- **Orphan đã biết:** `screener` cần consumer (B9); `webhooks_queue` cần consumer (B9); `run_stream_consumer_batch` bỏ entry.

### 6.2 Bỏ override `queue=` cứng - TASK_ROUTES là SSOT duy nhất (S9 #1, subq O2)

- **Chọn một cơ chế: TASK_ROUTES/SCHEDULER_QUEUE_MAP quyết định.** Bỏ mọi `queue=` cho task thuộc routing matrix:
  - `market_serving/realtime_prefetch.py:338,443,488,522`.
  - `data_ingest/tasks.py:2692-2699` (`backfill_intraday_tick_system` decorator), `:2884` (`backfill_intraday_tick_user`), `:3390-3396`, `:3214-3217` (dispatch), `:1307-1326` (continuation `warm_intraday_universe.apply_async(queue=same_queue)` -> bỏ `queue`, giữ `countdown`).
- Sau khi bỏ, task nào từng sống nhờ `queue=` mà không có route sẽ bị AC1 bắt (`UNCLASSIFIED`) => phải thêm route tường minh (vd shard/hydrate -> `realtime_prefetch`).
- Không giữ override nào trong các file trên. Các dispatch động (`service_ops/views/scheduler.py:584` `send_task(..., queue=queue)`) không thuộc phạm vi bảng này - ghi nhận.
- Test parity dùng router thật, không chỉ đọc dict: `celery_app.amqp.router.route({}, 'market_data.tasks.warm_intraday_universe')['queue']` == queue mong đợi (cùng `apply_async` capture nếu cần).

### 6.3 Gap catch-up task: single-flight, dedupe, factory dùng chung (S9 #1, subq O3)

- **Một điểm khởi tạo:** `dnse_ws_stream.build_ws_service(cfg=None, redis=None) -> DNSEWSService` (factory) dùng bởi cả pump WS và task catch-up (ghi file:line sau khi code; hiện service dựng tại `market_data/tasks.py:25` và pump trong `dnse_ws_stream.py`).
- **Bỏ nhánh inline:** `run_forever` chỉ enqueue task (không gọi `_run_gap_catchup` trực tiếp nữa); metric `DNSE_WS_GAP_CATCHUP_ENQUEUED`.
- **Dedupe lúc enqueue:** key `dnse:ws:gap:enqueued:{symbol}:{trade_date}:{gap_window_start}` `SET NX EX 120`; `gap_window_start = floor(last_frame_ts / gap_threshold_seconds) * gap_threshold_seconds`. Trùng => không enqueue + metric `...:deduped`.
- **Single-flight lúc chạy:** đầu task `dnse:ws:gap:inflight:{symbol}` `SET NX EX 300`; không acquire => skip + metric `...:skipped_inflight` (tránh 2 task cùng symbol tiêu budget 2 lần và ghi đè `GAP_PENDING_KEY`).
- Task `market_data.tasks.dnse_ws_gap_catchup(symbols, gap_seconds, trade_date)`: `svc = build_ws_service()`; `svc._run_gap_catchup(disconnected_for=gap_seconds)` (không copy logic); release lock trong `finally`.
- Enqueue từ WS thread: `celery_app.send_task('market_data.tasks.dnse_ws_gap_catchup', kwargs=..., queue=...)`; lỗi => log + metric `...:enqueue_failed`, không làm chết pump.
- Test: 2 enqueue cùng symbol/gap => 1 task chạy; 2 symbol => 2; lock hết hạn => chạy lại; task exception vẫn release lock.

### 6.4 Backpressure phủ mọi đường enqueue (S9 #2, subq O4, beam R1)

- **Depth helper**: `_get_redis_queue_depth` (`service_ops/tasks.py:841-857`) đổi trả `int | None`; Redis lỗi => `None` + `logger.warning`, không bao giờ 0 giả. Caller cũ `:1147` xử lý `None` (fail-open + metric `core:1:metrics:queue:depth_error`).
- **Hai lớp, vai trò rõ:**
  - (a) `service_ops/backpressure.py::guarded_enqueue(task, *, queue, kwargs, max_depth)` cho enqueue tương tác: `data_ingest/views.py:549,614`; `service_ops/services/backfill_service.py:56`; `market_data/promotion_fast_path.py:101`; `signal_intelligence/management/commands/recover_whale_auction_canonical.py:120`; `data_ingest/tasks.py:3214`. Khi depth vượt ngưỡng: KHÔNG enqueue, trả `{'enqueued': False, 'deferred': True, 'queue', 'depth'}` và API/view trả phản hồi rõ (`202` + `deferred: true` hoặc `429`) + ghi `ServiceRunLog`/metric `core:1:metrics:queue:deferred:{queue}` - không im lặng trả `tasks_queued: 0`.
  - (b) Self-guard trong thân task bulk (phủ beat dispatch: `daily-backfill-prices-1700`, `deep-history-bootstrap-weekly`, `pre5y-history-backfill-weekly`, `dnse-quarterly-backfill-intraday`): đầu task đọc depth; vượt ngưỡng => `self.apply_async(countdown=backoff, kwargs=...)` + metric deferred + `return {'status': 'deferred'}`. Không mất việc.
- Fail-open có đếm: depth `None` => vẫn enqueue/chạy + metric lỗi.
- `BULK_QUEUE_MAX_DEPTH` default 1000 (env). **Chỉ áp cho lưng enqueue MỚI vào `backfill_bulk`/`enrichment_*`** - KHÔNG áp `manual_on_demand` hiện tại. Sửa câu cũ: backlog `manual_on_demand≈5.6k` hiện chủ yếu là task ops/manual không phải bulk (beam R1); "guard có tác dụng ngay" chỉ đúng SAU split và phải đo lại `backfill_bulk` depth.
- Realtime (`realtime_catchup`, `realtime_stream`): không bao giờ drop; nếu vượt ngưỡng vẫn enqueue + metric `...:realtime_over:{queue}`.

### 6.5 Budget snapshot đúng đơn vị (S9 #3, subq O5)

- `provider_budget.snapshot_buckets()`:
  - `cfg = _load_config()`; scan `core:1:budget:*` bỏ `:day`; `provider = bucket.split(':')[0]`; `bcfg = _bucket_config(provider, bucket, cfg)` (`:253,:351-352`).
  - `capacity = burst`; `rate = rpm/60`; `now = time.time()`; `tokens_now = min(capacity, tokens + max(0, now-last)*rate)` (refill trước khi tính, không đọc tokens thô stale).
  - `token_remaining_pct = clamp(tokens_now/capacity*100, 0, 100)`.
  - Nếu `quota_per_day > 0`: `day = GET core:1:budget:{bucket}:day`; `day_remaining_pct = clamp((quota-day)/quota*100, 0, 100)`; ngược lại `day_remaining_pct = None`.
  - `remaining_pct = min(token_remaining_pct, day_remaining_pct)` nếu có quota, ngược lại `token_remaining_pct`. Trả cả 3 để hiển thị.
- **Alert 80%** = `remaining_pct <= BUDGET_ALERT_REMAINING_PCT` (default 20) - áp cho **mọi** bucket trả bởi snapshot (liệt kê động: `dnse:trades`, `dnse:ohlc`, `dnse:meta`, `vci:*`, `kbs:*`... nếu tồn tại); display-only: không có (tất cả đều alert), ghi rõ.
- Dedup alert theo bucket + cooldown.

### 6.6 Lag có timestamp + trạng thái đo tường minh + silent-stall (S9 #3/#4, subq O6)

- Sample có timestamp: `LPUSH core:1:metrics:queue:samples:{queue} "{ts}:{depth}"` + `LTRIM 0 29`; parse cặp.
- `lag` chỉ là upper-bound khi **10 mẫu liên tục** (khoảng cách mỗi cặp <= 90s). Payload SOC tường minh:
  `lag_seconds`, `lag_status` ∈ `OK|CHUA_DO`, `lag_reason` ∈ `insufficient_samples|gap_in_samples|no_drain`, `drain_per_min`, `stalled`.
- Silent-stall:
  - `depth >= QUEUE_STALL_MIN_DEPTH` và depth không giảm qua `QUEUE_STALL_WINDOW_MIN` mẫu liên tục (đủ mẫu, không xét 1 lần đo) VÀ không có worker consume queue đó.
  - Worker/consumer: `celery_app.control.ping(timeout=1)` + `inspect().active_queues()`; **giới hạn**: ping chứng minh worker process sống, KHÔNG chứng minh consumer đang xử lý (consumer kẹt vẫn ping được) - nếu không có tín hiệu last-processed thì ghi limitation; dùng depth-không-giảm làm tín hiệu chính.
  - Cross-check heartbeat: với queue WS, kiểm thêm `core:1:metrics:dnse_ws:heartbeat`/`last_frame_age_seconds` trước khi alert (beam R3) để giảm false positive khi broker chậm.
- Sampler self-monitor: `core:1:metrics:queue:sampler_heartbeat`; endpoint trả `sampler_age_seconds`, `sampler_stale = age > 300`; task `check_queue_alert_health` trên `celery` queue (5 phút) cảnh báo khi sampler stale (không để chết cùng worker realtime_scheduler).

### 6.7 Rollback + thứ tự deploy (S9 #5, beam R2)

- Flag `QUEUE_ROUTING_SPLIT_ENABLED` default `true`, đọc trong `build_task_routes()`/`build_scheduler_queue_map()`; `false` => `LEGACY_ROUTE_OVERRIDES` (warm -> realtime_prefetch, gap catch-up -> realtime_stream, backfill -> manual_on_demand).
- **Thứ tự B9 bắt buộc:** (1) deploy code + routing (flag true nhưng queue mới chưa có consumer thì task nằm chờ, không mất); (2) coordinator passthrough compose + env, recreate worker/api; (3) verify `env`/`LLEN` queue mới; (4) xác nhận consumer sống; (5) theo dõi SOC + silent-stall. Nếu cần an toàn tuyệt đối: flag false trong lúc deploy code, bật true sau bước (4).
- Rollback: `QUEUE_ROUTING_SPLIT_ENABLED=false` + recreate; verify route cũ bằng `amqp.router.route`.
---

## 7. AC bắt buộc

- **AC1 Inventory + allowlist tự động:** `vninvest_core.tests.test_queue_classification` (control case 3 task giả; 0 UNCLASSIFIED trên inventory thật; mọi glob khớp >=1 task thật; mọi beat entry có queue xác định qua TASK_ROUTES hoặc `options.queue`; `deliver_webhook` có queue trong registry; `run_stream_consumer_batch` không còn). Pass: 0 UNCLASSIFIED, 0 glob chết.
- **AC2 Realtime catch-up tách queue + single-flight:** `test_gap_catchup_routed_to_realtime_catchup`, `test_warm_intraday_routed_to_catchup_via_router` (`celery_app.amqp.router.route`), `test_catchup_single_flight` (2 enqueue cùng symbol/gap => 1 task chạy), `test_catchup_dedupe_key`, `test_catchup_not_blocked_by_bulk_depth` (depth backfill_bulk lớn => catch-up vẫn route).
- **AC3 Backpressure có đếm:** `test_bulk_api_deferred_response` (view trả `deferred: true`/429 + không im lặng), `test_bulk_task_self_guard_defers` (task tự defer countdown + metric), `test_realtime_never_dropped`, `test_depth_none_fail_open_with_metric` (Redis lỗi => `None` => vẫn enqueue + metric lỗi).
- **AC4 SOC data đúng:** `test_summary_matches_seeded_redis_and_db` (seed budget hash tokens/last + capacity config + day key, circuit hash, dnse_ws keys, queue samples có timestamp; assert từng số), `test_budget_units_and_refill` (tokens=50% cap, last=now-60 => refill đúng, remaining_pct=~50 chứ không 99.5), `test_lag_status_fields` (đủ 10 mẫu liên tục => OK; thiếu/gián đoạn => `CHUA_DO` + reason; no drain => stalled + `CHUA_DO`), `test_sampler_stale_flag`.
- **AC5 Alert:** `test_budget_alert_at_80pct` (remaining=20 => alert; 21 => không), `test_silent_stall_alert_multisample` (đủ mẫu liên tục, không giảm, ping rỗng/active_queues thiếu => alert; giảm => không), `test_no_alert_on_single_slow_ping` (ping chậm 1 lần không alert - cần >= N mẫu), `test_alert_cooldown_dedup`.
- **AC6 Rollback routing:** `test_legacy_routes_when_split_disabled` (flag false => router trả queue cũ cho warm/gap/backfill), `test_split_routes_when_enabled`.
- **AC7 Regression:** `manage.py test service_ops.tests.test_queue_recovery_slice_d service_ops.tests.test_queue_recovery_slice_e service_ops.tests.test_queue_recovery_slice_f service_ops.tests.test_scheduler_catalog vninvest_core.tests.test_reconcile_beat_1730 vninvest_core.tests.test_price_migration_pause market_data.tests.test_rebase_s4 tests.test_commercial_tasks tests.test_scheduler_management_commands tests.test_signal_materializer_schedule tests.test_tenant_lifecycle_schedule vninvest_core.tests.test_queue_classification service_ops.tests.test_queue_observability --noinput`; baseline sha `c9c704e96`, baseline count **CHƯA ĐO** (coder đo trước khi sửa; 6 module trong `src` + 5 trong `tests/` đã kiểm tồn tại).
- **AC8 Post-deploy (B9):** theo thứ tự §6.7: deploy code+routing -> coordinator passthrough compose (`realtime_catchup` vào realtime-stream, `backfill_bulk`/`screener`/`webhooks_queue` vào core-worker, env ngưỡng) + recreate -> verify `docker exec <worker> env | grep -E 'CELERY_QUEUES|QUEUE_'` -> `LLEN realtime_catchup/backfill_bulk` -> `GET /operator/soc/dataops/queue-observability/` có số thật -> đo lại `manual_on_demand`/`celery` trước-sau (cửa sổ >= 24h). Hoặc `CHƯA CHẠY` + lệnh trên.

---

## 8. Test matrix (B6)

- Unit: classifier/allowlist, router parity, rollback flag, guard helper + self-guard, budget snapshot, lag status, alert thresholds, SOC summary seeded.
- Integration (VPS): endpoint SOC với Redis/DB thật trong DB tạm (seed key có kiểm soát, xoá sau đo).
- Regression: AC7 list (hai thư mục).
- Live: AC8 `CHƯA CHẠY`.

---

## 9. Rủi ro & giảm thiểu

1. **Đổi routing làm task sai queue** -> inventory tự động AC1 + router parity + flag rollback.
2. **Queue mới không consumer** -> thứ tự B9 §6.7; task nằm chờ không mất; silent-stall bắt.
3. **Guard chặn nhầm** -> chỉ áp `backfill_bulk`/`enrichment_*` cho lưng MỚI; bulk defer không drop; realtime không drop; fail-open khi Redis lỗi có đếm.
4. **Lag ước lượng sai** (không phải latency) -> timestamp + `lag_status` tường minh; chỉ upper-bound khi đủ mẫu liên tục; không dùng kết luận SLA.
5. **Alert nhiễu/giả** -> nhiều mẫu liên tục, cross-check heartbeat, cooldown/dedup; ngưỡng env.
6. **Sampler chết im lặng** -> sampler heartbeat + `sampler_stale` + alert task trên queue khác.
7. **Budget đọc stale** -> refill trước khi tính, đúng đơn vị percent, có quota ngày.
8. **Catch-up chồng chéo** -> single-flight + dedupe key + test.
9. **Webhook/screener orphan** -> B9 consumer; nếu chưa có, task nằm chờ + alert.
10. **`queue=` override bị bỏ làm task rơi default** -> AC1 bắt ngay; thêm route tường minh.

---

## 10. Deploy & rollback

- Deploy theo §6.7. Compose passthrough do coordinator (deny-list) tại B9: queue mới vào đúng worker, env ngưỡng vào đúng service.
- Rollback: `QUEUE_ROUTING_SPLIT_ENABLED=false` + recreate (route về queue cũ); tắt sampler bằng beat entry/`QUEUE_OBS_ENABLED=false`; không cần revert code.
- Không migration DB mới.

---

## 11. LIMIT

Tối đa **3 vòng** audit/fix mỗi bước. Lỗi hạ tầng không tính. Quá 3 vòng => blocker + partial state.

---

## 12. Commit

```
docs(plan): BACKPRESSURE-OBS-0122 revision B3 vong 1 - allowlist 103 task, bo queue= override, guard moi duong enqueue, budget dung don vi
```

Chỉ file `docs/PLAN_BACKPRESSURE_OBS_0122.md`. Không push.

---

## 13. CHƯA XÁC MINH

1. Throughput/task-per-minute từng queue: **CHƯA ĐO** -> lag chỉ có sau sampler và là upper-bound.
2. Số task chính xác (AST 103 vs rg text 105) - coder chốt bằng script inventory.
3. Danh sách 55 task default + lý do allowlist: coder sinh từ inventory, Owner review; đây là quyết định cần duyệt.
4. `inspect().active_queues()` / `ping` từ process Django tới worker thật: CHƯA CHẠY.
5. Lịch sử circuit transition đầy đủ: mirror chỉ state hiện tại + `opened_at`.
6. Baseline test count AC7 tại `c9c704e96`: CHƯA ĐO.
7. Compose passthrough + consumer `realtime_catchup`/`backfill_bulk`/`screener`/`webhooks_queue`: coordinator B9, CHƯA CHẠY.
8. Thành phần thật của backlog `manual_on_demand` (bao nhiêu % bulk) - chưa đo chi tiết; guard không dựa vào số đó.
9. `webhooks_queue`/`screener` orphan history đầy đủ.