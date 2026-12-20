# B3 verdict - BACKPRESSURE-OBS-0122 (auditor 1: subq-oc)

- Ngay: 2026-12-20
- Doi tuong: `docs/PLAN_BACKPRESSURE_OBS_0122.md` @ `88381799b` (worktree `D:\Mujoco Projects\wt\backpressure-obs-0122`)
- Nguon doi chieu: vninvest worktree (queue_policy, settings beat, celery app, entrypoint, compose, tasks/views/call sites, provider_budget, vnbroker_provider_health, dnse_ws_stream, tests lien quan).
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - worker/coder du kien: `opencode/muse-ember-1.1-free#max`
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max`.
- Claim: `origin/vnsc-claims:BACKPRESSURE-OBS-0122.json` in-progress; khong mutate claim trong phien audit (chi doc + verdict).

## Verdict

**NEED_REVISION O1 O2 O3 O4 O5 O6 O7**

Huong kien truc dung (SSOT matrix, registry + orphan, SOC observability tai su dung surface, rollback flag), nhung plan chua khoa duoc: bang phan loai day du, cac diem `queue=` override, tinh nguyen tu cua catch-up tach queue, pham vi backpressure, cong thuc budget, do tin cay cua lag/stall, va regression hai thu muc.

## Bang kiem phan loai queue doc lap

Phuong phap: AST toan bo `packages/core/backend/src` de liet ke `@shared_task`/`@app.task` (ten task = `name=` hoac `module.func`), parse `QUEUE_DOMAIN_MATRIX`, `QUEUE_NAMES`, `CELERY_BEAT_SCHEDULE`; so khop route bang fnmatch (Celery MapRoute ho tro glob).

| Hang muc | Plan ghi | Toi dem duoc | Ket luan |
|---|---|---|---|
| Queue trong registry | 9 (`queue_policy.py:5-21`) | 9, khong co `webhooks_queue` | DUNG |
| Task-decorated (static) | khong liet ke | 103 | Plan thieu inventory |
| Task khong route/khong `queue=` => default `celery` | khong liet ke | **55** | THIEU - AC1 allowlist chua co |
| Beat entry trong `CELERY_BEAT_SCHEDULE` literal | "~59" | 53 (7 co the bi pop khi `PRICE_MIGRATION_PAUSED`, `settings.py:999-1010`) | Xap xi |
| Beat entry co task khong route va khong `queue=` | khong liet ke | **15** (vd `audit-price-integrity-2100`, `detect-order-flow-5m`, `daily-db-backup-2am`, `service-ops-health-check-60s`) | THIEU |
| Route glob khop 0 task | khong ghi | `enrich_*`, `manual_*` | Route chet |
| `deliver_webhook` queue ngoai registry | co | `webhooks_queue` (`identity_access/tasks.py:235`) | DUNG |
| `screener` khong consumer prod/staging | co | chi `docker-compose.dev.yml:462-475` co worker | DUNG |
| `run_stream_consumer_batch` dangling | co | khong task, khong beat entry | DUNG |

## Objections

### O1 (major) - Bang phan loai thieu 55 task roi default `celery`; AC1 allowlist chua duoc dinh nghia

- Inventory doc lap: 55 task-decorated khong thuoc `TASK_ROUTES` va khong khai `queue=` => roi `task_default_queue='celery'` (`vninvest_core/celery.py:22`). Vi du co beat entry: `data_ingest.tasks.audit_price_integrity_nightly`, `signal_intelligence.tasks.detect_order_flow`, `signal_intelligence.tasks.detect_and_store_global_whale_alerts`, `ops_audit.tasks.daily_db_backup`, `service_ops.health_check_all_services`, `data_ingest.tasks.ingest_daily_prices`, `user_workspace.sync_all_broker_positions_task`, `advisory.reset_daily_token_budgets`, `market_serving.reconcile_market_data_invariants_daily`.
- §6.1 (plan:105-121) khong co cac task nay. AC1 (plan:184) doi allowlist "default celery co chu dich (ghi ro tung ten)" nhung plan khong cung cap - coder se tu quyet dinh 55 ten nay, khong qua Owner.
- `enrich_*` (`queue_policy.py:157-179`) va `manual_*` (`:180-201`) khop 0 task that (task ten `data_ingest.tasks.enrich_*`, khong bat dau `enrich_`), tuc route cu khong con tac dung.
- Ho webhook bi tach: `deliver_webhook` -> `webhooks_queue` nhung `identity_access.tasks.retry_failed_webhooks` (`identity_access/tasks.py:305`) va `cleanup_webhook_deliveries` (`:323`) van default celery, khong trong bang.
- De nghi: dua inventory day du (hoac allowlist co chu ky Owner) vao plan; sua/xoa glob chet; phan loai ca ho webhook.

### O2 (major) - Chia queue bi vo hieu boi `queue=` tai diem goi/decorator; khong chi phu thuoc TASK_ROUTES

- `warm_intraday_universe`: scheduler enqueue tai `market_serving/realtime_prefetch.py:486-489` truyen `queue=REALTIME_PREFETCH_QUEUE` => doi TASK_ROUTES KHONG dua duong nay sang `realtime_catchup`. Continuation fallback van `'realtime_prefetch'` (`data_ingest/tasks.py:1307-1310`). Beat entry dung `SCHEDULER_QUEUE_MAP.get(...)` (`settings.py:819-824`); admin `.delay()` (`admin_ops/views.py:2349-2352`).
- Backfill: decorator pin `queue='manual_on_demand'` tai `data_ingest/tasks.py:2692-2699` (`backfill_intraday_tick_system`), `:2884` (`backfill_intraday_tick_user`), `:3390-3396`; dispatch explicit `queue='manual_on_demand'` tai `:3214-3217`. Doi route sang `backfill_bulk` khong tac dung cho cac duong nay.
- De nghi: grep/ghi moi `queue=` va decorator queue cua task bi move; bo explicit queue de route la SSOT hoac sua tung diem; test parity phai qua `apply_async` that, khong chi doc `TASK_ROUTES`.

### O3 (major) - Gap catch-up tach task mat tinh tuan tu cua inline; thieu single-flight va thieu cach dung service

- `_run_gap_catchup` la instance method dung `self.cfg`, `self._symbols`, `self._resolve_credentials()`, `self.redis`, `self.now_fn` (`market_data/dnse_ws_stream.py:1234-1317`). Plan khong noi task `dnse_ws_gap_catchup(symbols, gap_seconds, cfg_snapshot)` tao `DNSEWSService`/Redis client the nao.
- Inline hien tai chay trong pump cua leader => tuan tu. Enqueue sang worker concurrency 4 cho phep nhieu task gap chay dong thoi khi gap lap lai: cung symbol, tieu provider budget 2 lan, ghi de `GAP_PENDING_KEY` (`:1311,:1316`). Plan khong co lock/dedupe/in-flight key.
- Enqueue tu WS thread can Celery producer; plan khong noi.
- De nghi: single-flight (Redis lock/dedupe key TTL theo gap) acquire trong task; ghi ro construction; test 2 enqueue => 1 chay.

### O4 (major) - Backpressure guard khong phu het duong vao, va "defer" lam mat viec tu API/manual; depth helper che loi Redis

- Call site bulk khong nam trong danh sach §6.1: `data_ingest/views.py:549,614` (loop enqueue), `service_ops/services/backfill_service.py:56`, `market_data/promotion_fast_path.py:101`, `signal_intelligence/management/commands/recover_whale_auction_canonical.py:120`, `data_ingest/tasks.py:3214` (da pin queue).
- Beat dispatch khong di qua `guarded_enqueue`: `daily-backfill-prices-1700`, `deep-history-bootstrap-weekly`, `pre5y-history-backfill-weekly`, `dnse-quarterly-backfill-intraday` gui thang tu beat -> guard vo hieu voi chinh cac bulk lon nhat.
- "Defer = khong enqueue + hen beat sau": chi dung voi beat. API `data_ingest/views.py:554-562` tra 202 voi `tasks_queued` co the 0 va khong co record retry; manual/planner/admin mat viec.
- `_get_redis_queue_depth` (`service_ops/tasks.py:841-857`) tra 0 khi Redis loi => guard khong phan biet "rong" voi "loi" va khong log warning nhu §6.2:130.
- §6.2:132 ha 1000 dua vao `manual_on_demand=5365`, nhung sau split bulk task di `backfill_bulk` (moi, rong); backlog 5365 van o queue cu.
- De nghi: liet ke day du call site + beat, co deferred ledger/retry cho manual, sua helper tra loi ro, va dat guard o task-entry neu muon phu beat.

### O5 (major) - Cong thuc budget sai don vi, doc token stale, va khong do "budget ngay"

- Plan:149 `used_pct = 1 - min(tokens, capacity)/capacity`, `remaining_pct = 100 - used_pct`: `used_pct` la fraction 0..1, `remaining_pct` la percent. Voi tokens=50% capacity => remaining=99.5, nen alert `remaining_pct <= 20` khong bao gio bat o 80% used.
- `tokens` trong `core:1:budget:{bucket}` la token bucket con lai, chi cap nhat khi acquire (`provider_budget.py:55-105`); gia tri luu la stale tu `last`. Snapshot khong refill theo `last`/rate => co the bao 100% used trong khi bucket da refill (false alert).
- Budget NGAY nam o key `:day` (GET/INCR trong Lua `:81-99`), nhung plan cu the "bỏ :day" => khong do ngay.
- `min(tokens, capacity)` che truong hop capacity giam (tokens > cap => used=0).
- `_bucket_config` can `(provider, bucket, cfg)` (`:253`), khong phai `(bucket)`; `capacity` (rpm/burst/quota) chua dinh nghia.
- De nghi: chot capacity va nguon; neu la quota ngay dung `day_count/quota_per_day`; neu la ap luc token bucket thi refill truoc khi tinh; dung cung mot don vi percent; clamp.

### O6 (moderate) - Lag khong con la upper-bound khi thieu mau; CHUA_DO chua co field; ping khong bat duoc worker song ma consumer ket

- Samples chi luu depth trong list (`LPUSH`/`LTRIM 0 29`, plan:153), khong timestamp. Neu 1 mau tre/mat (`expire_seconds 55`), `samples[10]` dai hon 10 phut => `drain_per_min` qua cao => lag bi THAP hon thuc te, pha vo tuyen bo "upper-bound".
- `CHUA_DO` khong co field trong shape (plan:140-145); phan biet voi lag=0 chi bang `lag_seconds=null` ngam dinh. Can `measured`/`reason`.
- Silent-stall: `celery.control.ping(timeout=1)` chung minh worker process tra loi, khong chung minh queue do co consumer hoac dang drain; `inspect().active_queues()` can thiet nhung plan khong noi lay tu dau (core-beat co the khong co `CELERY_QUEUES`). Worker song nhung consumer ket (dung ca silent stall) van ping duoc => khong alert.
- Sampler chay tren `realtime_scheduler`; neu worker do chet thi khong co mau/alert - self-monitoring gap.
- De nghi: luu (depth, ts) hoac sorted set; them field CHUA_DO; dung active_queues + last-progress; watchdog doc lap.

### O7 (moderate) - AC7 regression thieu test queue o thu muc thu hai va mot so suite src truc tiep

- AC7 (plan:192) khong co `packages/core/backend/tests/`. Cac test assert queue map: `tests/test_commercial_tasks.py:32,67-72`, `tests/test_scheduler_management_commands.py:10,54-56`, `tests/test_signal_materializer_schedule.py:5,14,24-26`, `tests/test_tenant_lifecycle_schedule.py:17,25-34`.
- Thieu ca `service_ops.tests.test_queue_recovery_slice_d` va `test_queue_recovery_slice_e` (src) - dang assert `SCHEDULER_QUEUE_MAP`/`TASK_ROUTES`.
- De nghi: them vao AC7 + baseline count; L-B02 da trich o plan:30.

## Diem dung can giu

- SSOT `QUEUE_DOMAIN_MATRIX` -> `TASK_ROUTES`/`SCHEDULER_QUEUE_MAP` (`queue_policy.py:224-244`).
- Orphan findings dung: `screener` khong consumer prod/staging; `webhooks_queue` khong registry; `run_stream_consumer_batch` dangling.
- Key state budget/circuit/ws dung file:line (`provider_budget.py:301-307`, `vnbroker_provider_health.py:194-203`, `dnse_ws_stream.py:31-43`).
- Tai su dung SOC surface `service_ops/urls.py:191` + convention `UnifiedAlert`/cooldown.
- Backpressure precedent `service_ops/tasks.py:1142-1166`.
- Flag rollback concept + legacy overrides; default `true`, khong flip trong slice.
- Non-goals dung (khong doi budget/circuit semantics, khong UI moi, khong doi ten queue cu).
- Lessons citation dung file:line.

## CHUA XAC MINH / CHUA DO

- Throughput/lag co so: plan `CHUA DO` - dung, khong suy dien.
- Worker heartbeat/ping that: `CHUA CHAY` (plan §13.2).
- Compose passthrough B9 va `QUEUE_ROUTING_SPLIT_ENABLED` tren staging: `CHUA CHAY`.
- Circuit transition history: chi state hien tai + opened_at (plan §13.3).
- Access log/Sentry: ngoai pham vi slice nay.
- Inventory task cua toi la static AST: co the gom module chua duoc import/register; con so 55 la upper bound, nhung it nhat 15 task co beat entry la chac chan registered.
- Cac so LLEN staging 2026-12-20 do planner bao; toi khong SSH lai trong phien B3 nay.

## Phuong phap & gioi han

- Da mo/doc: `queue_policy.py`, `celery.py`, settings beat + CACHES, `entrypoint.sh`, compose prod/dev, `dnse_ws_stream.py` (service, gap catchup), `provider_budget.py`, `vnbroker_provider_health.py`, `service_ops/tasks.py`, `realtime_prefetch.py`, `data_ingest/tasks.py`, `data_ingest/views.py`, `backfill_service.py`, `promotion_fast_path.py`, management command, tests queue lien quan.
- Da chay 1 script AST doc lap de doi chieu task/route/beat (khong sua worktree).
- Khong doc verdict slot kia truoc khi chot; khong chay test; khong SSH VPS; khong mo mang.