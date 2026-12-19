# Kế hoạch Slice S3 — DNSE-WS-REALTIME-0121 (revision B3 vong 3, cuoi)

> **Slice ID:** `DNSE-WS-REALTIME-0121` · **Branch:** `feat/dnse-ws-realtime-0121` · **Claim:** `DNSE-WS-REALTIME-0121` (CAS in-progress)
> **Repo:** `vninvest` (twin repo với `vninvestcharts-widget`, nhưng slice này chỉ BE)
> **HEAD baseline:** `6e50e489c` (claim) · **Plan commits:** v0 `21dda6eac` · rev1 `c6312e08c` · rev2 `b2a04af70` · rev3 này
> **Strategy source:** `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` rev2 §7.1, §8 dòng 7, §9.2 O3, §12
> **Ngày lập:** 2026-12-19 (thứ Bảy, ngoài phiên)

---

## 1. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode-go/subq-savant-1.4-free#max, opencode/hy4-flash-free#high
```

Auditor độc lập theo provider/slot (Owner directive 2026-12-16). Coordinator đã re-check identity từ system-reported (round 2-3). Seat deepseek mất quota giữa vòng; ghế thay thế là `opencode/hy4-flash-free#high`, verdict r3 của ghế này là `B3-hy4-r3.md`.

---

## 2. Lessons áp dụng (đúng file thật)

- **L-002** (`docs/LESSONS/multi-agent.md:19-40`): khai claim TRƯỚC khi sửa dòng đầu tiên.
- **L-M02-multi-agent** (`docs/LESSONS/multi-agent.md:94`): branch = `feat/dnse-ws-realtime-0121`; claim agent + branch khớp strict short-name.
- **L-V01** (`docs/LESSONS/verification.md:10-21`): mọi script đo bắt buộc control case biết trước đáp án.
- **L-V04** (`docs/LESSONS/verification.md:73-84`): khẳng định fail-closed phải kèm test dương tính.
- **L-G02** (`docs/LESSONS/build-gates.md:19-33`): nhất quán nhãn `CHƯA XÁC MINH`/`CHƯA CHẠY`.
- **L-M05** (`docs/LESSONS/multi-agent-2.md:6-19`): không bỏ bước test DB thật trên Docker/VPS.
- **L-M07** (`docs/LESSONS/multi-agent-2.md:34-46`): gate drift trên worktree ⇒ đo lại 3 lần + ghi nguyên nhân.
- **L-M08** (`docs/LESSONS/multi-agent-2.md:48-61`): đọc runbook VPS §12 trước mọi thí nghiệm; dọn sạch container/DB/worktree tạm.
- **L-005** (`docs/LESSONS/multi-agent.md:55-66`): không tạo worktree mới khi hook chưa commit thay đổi.
- **L-B01/L-B02** (`docs/LESSONS/backend.md:6-18,20-30`): BE test cần Postgres thật; test của một slice nằm hai thư mục.

---

## 3. Scope / Non-goals / Claim

**SCOPE (claim CAS phải liệt đúng trước B5; mọi file đều nằm trong `packages/core/backend/src/**` nên không cần denyExemptions mới):**

- `packages/core/backend/src/market_data/dnse_ws_stream.py` (MỚI) — service WS single-leader + reconnect supervisor + stream publish + gap catch-up.
- `packages/core/backend/src/market_data/tasks.py` (MỚI) — Celery task dài hạn `run_dnse_ws_stream_task` trên queue `realtime_stream`; task bridge `bridge_dnse_ws_ticks` trên queue `realtime_prefetch`; beat entries khai báo ở `vninvest_core/settings.py` với `options={'queue': ...}` tường minh.
- `packages/core/backend/src/market_data/vnbroker_adapter.py` — thêm tham số `priority` vào `fetch_intraday_tape_history` (default `backfill`) và dùng tham số đó tại **cả hai điểm acquire** (`:1599`, `:1678`); canonical tick schema `source`; bridge stream→DB.
- `packages/core/backend/src/market_data/models.py` + migrations — dùng `dedup_key` + `assign_dedup_keys` hiện hữu (không thêm unique constraint 4 cột).
- `packages/core/backend/src/market_data/tick_dedup.py` — điểm nối dedupe (đọc module thật).
- `packages/core/backend/src/vninvest_core/queue_policy.py` — thêm entries TASK_ROUTES cho 2 task mới; tuyên bố TASK_ROUTES là cơ chế chính thức (queue_policy audit-only, không mâu thuẫn).
- `packages/core/backend/src/vninvest_core/settings.py` — env table §5.10; `CELERY_BEAT_SCHEDULE` entries.
- `packages/core/backend/src/market_data/tests/test_dnse_ws_stream_*.py` (MỚI).
- `packages/core/backend/src/market_serving/tests/test_realtime_prefetch.py` — regression baseline (không sửa, chỉ chạy).
- `docs/PLAN_DNSE_WS_REALTIME_0121.md` (file này).
- Evidence `docs/evidence/dnse-ws-realtime-0121/`.

**Non-goals:**

- Depth chart UI (S7) — S3 chỉ chuẩn bị `vninvest:depth:{symbol}`.
- Không đổi routing S4, budget S1, circuit S2.
- Không tắt REST warm/prefetch (rollback target).
- Không sửa `vnbroker` source (S3 tiêu thụ 3.11.0 đã cài). Strategy rev2 §8/§7.1 giao S3 "sửa vnbroker heartbeat deadline + qtty": **deviation có chủ ý** — heartbeat deadline được watchdog supervisor thay thế (§5.4), `qtty` giữ nguyên raw để không mất dữ liệu; parse `quantity` fallback defer sang S7 (Q5). Lý do ghi rõ tại đây để không im lặng.
- Không sửa compose/entrypoint (deny-list, claim không có denyExemptions). Launch qua Celery task trên queue `realtime_stream` sẵn có. Env `DNSE_WS_*` inject qua `compose.staging.env` trên VPS + recreate 2 worker (coordinator handoff, không sửa file compose trong repo).

**Claim CAS:** claim hiện tại `files`: `packages/core/backend/src/**`, plan, evidence, claims, ledger, handoffs. Mọi file SCOPE đều nằm trong `src/**` nên không cần denyExemptions mới. Compose/entrypoint không chạm.

---

## 4. Baseline & đo lường (B1)

- Baseline gates: `cd packages/core/backend && python manage.py test market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_provider_metrics market_serving.tests.test_realtime_prefetch --noinput` (module đúng: `market_serving.tests.test_realtime_prefetch`, không phải `market_data.tests`).
- Baseline sha khóa: `6e50e489c` + commit plan v0 `21dda6eac` + rev1 `c6312e08c` + rev2 `b2a04af70`. AC10 so với sha này.
- `CHƯA ĐO`/`CHƯA CHẠY` phải ghi kèm lệnh tái hiện (L-G02).

---

## 5. Quyết định thiết kế (chốt tại plan, auditor verify)

### 5.1 WS client: tiêu thụ `vnbroker` 3.11.0 (không tự viết)

- **Nguồn đã đọc:** container `vninvest-core-api` VPS staging `docker exec ... python -c 'import vnbroker; print(vnbroker.__version__)'` → `3.11.0`; file `/usr/local/lib/python3.13/site-packages/vnbroker/connector/dnse/websocket.py` (sha256 deployed `2f2e58f2...`, ASCII-only khớp local).
- **Năng lực đã verify:** endpoint, auth in-band HMAC-SHA256, nonce µs, timestamp ±5 phút, proactive ping 25s, auth timeout 30s, `rate_limit.subscriptions_max`, replay subs, `_dispatch_data` theo `T`.
- **Hạn chế phải bọc ngoài (không patch lib):**
  - `PONG_DEADLINE_SECONDS=60.0` chỉ định nghĩa, không enforce (watchdog supervisor là enforcement duy nhất).
  - `connection_expired` chỉ log, không tự reconnect (supervisor proactive timer là cơ chế).
  - `connect()` tạo mới reader/heartbeat task mà không cancel task cũ nếu không gọi `disconnect()` → phải full client restart (outer loop), không gọi `_reconnect` private.
  - `subscribe()` cap theo **số tên kênh** (`len(wire)`), không phải kenh×symbol.
  - `_dispatch_data` await handler nếu coroutine → callback phải non-blocking (in-memory bounded queue; writer task riêng làm XADD/HSET; drop policy + metric khi queue đầy).
- **`qtty` vs `quantity`:** giữ raw `qtty` trong payload; parse `quantity` fallback defer sang S7 (Q5). Ghi deviation §3.
- **subscriptions_max sizing:** kết luận "không khả thi toàn universe" **chỉ được ghi sau AC2 probe đơn vị** (§6.1). Trước probe không kết luận. Công thức `DNSE_WS_MAX_SYMBOLS_PER_CONN = floor(limit_live / channels_per_symbol)` là giả định tạm, phải hiệu chỉnh theo kết quả probe (đơn vị là số kênh, không phải kenh×symbol). Số học điều kiện: universe ~1.9k, ≤10 conn/user; nếu limit=100 kênh & 2 kênh/symbol ⇒ tối đa 500 symbol; limit=200 ⇒ 1000 symbol; chỉ phủ universe nếu limit≥200 & 1 kênh/symbol.

### 5.2 Launch path (B3 O1/O2/N1/K1-K3/M1/K8): Celery task dài hạn trên queue `realtime_stream`

- **Không sửa entrypoint/compose** (deny-list, claim không có denyExemptions, entrypoint chỉ nhận `api|worker|beat`).
- Container `core-worker-realtime-stream` đã chạy `command: ["worker"]`, `CELERY_QUEUES=realtime_stream`, concurrency staging 4 (dev concurrency 1; prod concurrency 4). `cpus=0.25`/`mem_limit=128m` (prod) là resource, không phải concurrency. Task `run_dnse_ws_stream_task` là long-running trong giờ phiên; non-leader (không acquire lock) thoát ngay. Beat enqueue `ensure-dnse-ws-stream-60s` mỗi 60s (idempotent qua lock).
- **Định tuyến queue (N1 — bắt buộc, không để mặc định `celery`):**
  - `TASK_ROUTES` trong `vninvest_core/queue_policy.py` chỉ sinh từ `QUEUE_DOMAIN_MATRIX`; hiện không có entry cho 2 task mới. Nếu không thêm, task rơi vào default queue `celery` (staging backlog ~169k, `LLEN celery=169476`, `LLEN realtime_stream=0` đo 2026-12-19) ⇒ không bao giờ chạy trong phiên.
  - Thêm vào `QUEUE_DOMAIN_MATRIX['realtime_stream_ingest']['task_routes']`:
    - `market_data.tasks.run_dnse_ws_stream_task`
  - Thêm `market_data.tasks.bridge_dnse_ws_ticks` vào `QUEUE_DOMAIN_MATRIX['market_serving_realtime']['task_routes']` (queue `realtime_prefetch`), **không** vào `realtime_stream_ingest`, để tránh starve bridge khi dev concurrency `realtime_stream=1`.
  - Beat entries khai báo ở `vninvest_core/settings.py` (không phải `market_data/tasks.py`) với `options={'queue': 'realtime_stream'}` cho WS task và `options={'queue': 'realtime_prefetch'}` cho bridge (5s trong phiên, 60s drain ngoài phiên). Kiểm `service_ops/beat_reconcile.py:87-93`: nếu không có options và không có `SCHEDULER_QUEUE_MAP` entry thì PeriodicTask.queue = `celery`. `service_ops/tasks.py:1339-1351` sẽ tự reconcile trong ≤5 phút ⇒ `check_scheduler_queue_drift.py:53-58` báo MISSING_ROW tạm thời (ghi rõ trong evidence).
  - `queue_policy.py` là file sửa thật (bỏ chữ "audit-only non-goal"). Cơ chế TASK_ROUTES là chính thức; queue_policy không mâu thuẫn vì nó chỉ là registry cho TASK_ROUTES.
- **Hệ quả concurrency:** dev compose concurrency=1 ⇒ task dài hạn chiếm worker; không có task khác trên queue `realtime_stream` hiện tại (staging `LLEN realtime_stream=0`), nên chấp nhận. Nếu cần task stream khác trong tương lai, phải tách process/container (coordinator-owned, ngoài scope code).
- **Prod resource:** default `CORE_WORKER_MEM_LIMIT=128m`/`cpus=0.25` cho **3 service worker** (`docker-compose.prod.yml:167,252,290`) — nêu rõ side effect khi coordinator nâng env cho realtime-stream; kiểm capacity VPS trước.
- **Task lifecycle (N12):** task WS chạy toàn phiên (~6,5h) trên worker thread; beat non-leader thoát ngay qua lock (không enqueue task mới thực sự chạy). Kết thúc task khi: session đóng, gap không recoverable, max retry theo phiên, hoặc mất lock. Release lock khi kết thúc (`finally`). Beat sẽ enqueue ~390 task/phiên nhưng chỉ leader chạy; evidence ghi rõ.
- **Self-terminate theo phiên:** task kiểm tra session gate S6 `_session_window_open`; ngoài phiên thoát ngay (không giữ connection 24/7).
- **Env injection (M1, không sửa compose):** `DNSE_WS_*` không có trong `environment:` của service (`docker-compose.prod.yml:266-283`, `docker-compose.staging.yml:82-91`). Coordinator phải thêm các biến vào `compose.staging.env` trên VPS và recreate đúng 2 service worker (`core-worker-realtime-stream`, `core-worker-realtime-prefetch`) trước B9. Settings đọc env với default an toàn: `DNSE_WS_ENABLED` default `false` ⇒ nếu thiếu env, task thoát ngay (fail-closed). Không đổi file compose trong repo. Liệt kê từng biến + default ở §5.10.
- **Healthcheck (O12/M4):** container worker không có healthcheck (`scripts/deploy-staging.sh:151-152`). S3 dùng metric heartbeat `core:1:metrics:dnse_ws:heartbeat` + log làm liveness signal; ngưỡng stale > 120s ⇒ cảnh báo. Container-level healthcheck defer sang S9 với follow-up named metric heartbeat (ghi ở §11).

### 5.3 Service + singleton leader lock (fencing)

- **Lock:** Redis key `dnse:ws:leader`, value `{hostname}:{pid}:{uuid}:{fence}`, TTL 30s, renew 10s bằng Lua compare-value + PEXPIRE (atomic). Renew interval validation: `renew = max(1, TTL//3)` để tránh renew sau expiry khi TTL ≤ 10s. Renew trả 0 ⇒ leader tự đóng WS + dừng XADD + re-enter acquire loop. Mất lock ⇒ self-terminate trong ≤10s. Takeover time instance mới ≤ 45s (TTL 30 + retry 15) — ghi rõ.
- **Fencing (m9):** fence cấp bằng Redis `INCR dnse:ws:fence` (monotonic) khi acquire; lưu trong payload stream (`leader_fence`). Bridge so sánh fence trước khi XREAD/upsert, drop dữ liệu fence cũ. Consumer drop-old theo fence.
- **Split-brain deploy:** container_name cố định; recreate overlap có thể có 2 process ngắn. Fencing token trong payload stream để consumer loại dữ liệu leader cũ; metric `core:1:metrics:dnse_ws:leader`. Deploy sequence: beat ensure task mới chỉ chạy sau khi old leader lock expire; không scale replica.
- **Redis down:** fail-closed: không acquire ⇒ idle, không WS.
- **Lock vs session (N5/M3):** thứ tự: (1) check `DNSE_WS_ENABLED`; (2) check session gate `_session_window_open` nếu `DNSE_WS_SESSION_ONLY=true` ⇒ nếu false, không acquire lock, idle; (3) acquire lock; (4) connect WS. AC1/AC2/AC7 phải ghi rõ chạy trong phiên hoặc set env test.
- **Session gate fail-closed (M3):** không dùng trực tiếp semantics fail-open của `_in_trading_session` cũ (`realtime_prefetch.py:153-155`). Service tự wrap: exception ⇒ False ⇒ không kết nối. Chốt: không connect trước giờ mở; beat retry 60s ⇒ connect chậm nhất 60s sau mở phiên. Không "lazy trước mở phiên". Thêm unit test mock clock + exception path.

### 5.4 Heartbeat / reconnect (watchdog)

- Watchdog stamp **mọi frame** (data + control) bằng override `_handle_message` (subclass hoặc wrapper callback), ngưỡng **240s** (4 phút = 180s ping + 60s pong deadline). Metric key shape chốt ở §5.8.
- Proactive reconnect trước 8h: timer `DNSE_WS_RECONNECT_BEFORE_HOURS` default 7.5. Khi đạt ⇒ `disconnect()` + tạo client mới + `connect()` + subscribe desired subs (không gọi `_reconnect` private). Jitter ±10% cho reconnect backoff. Max retry theo phiên (không loop vô hạn ngoài phiên).
- Session gate: `DNSE_WS_SESSION_ONLY` default `true` ⇒ dùng `_session_window_open` (S6) để kết nối trong cửa sổ, graceful disconnect sau đóng; ngoài phiên không kết nối. Nếu false (24/7), phải ghi lý do + measured impact (CHƯA XÁC MINH).

### 5.5 Fanout Redis Streams

- **Tên stream:** `vninvest:ticks:{symbol}` (canonical schema giống writer hiện tại `_publish_intraday_stream` `vnbroker_adapter.py:263-283`): `{symbol, timestamp (ISO +07:00), time (HH:MM:SS), price, volume, side, match_type}`. WS producer ghi **đúng schema này**; thêm field `source` (`dnse_ws`/`rest`) và `leader_fence` (additive). Không dùng `ts`/`raw` để tránh incompatibility. `top_price` → `vninvest:depth:{symbol}` Hash + TTL 300s.
- **Consumer bridge (SCOPE):** Celery task batch `bridge_dnse_ws_ticks` trên queue `realtime_prefetch` (N2), chạy mỗi 5s trong phiên (drain ngoài phiên mỗi 60s). `XREAD` từ `vninvest:ticks:{symbol}` với `last_id` lưu tại Redis key `dnse:ws:bridge:last_id:{symbol}`; crash ⇒ replay từ last_id (không mất tick, có thể duplicate ⇒ dedupe). Discovery stream keys qua `SCAN vninvest:ticks:*` (không hardcode universe). Consumer group + ack sau ghi để replay xử lý pending an toàn.
- **Dedupe (B2):** bỏ presence-filter 4-tuple và `assign_dedup_keys` theo batch XREAD (nuốt tick thật cùng symbol/second/price/volume và sai khi replay). Thiết kế mới: dedup key xác định từ Redis stream entry ID (ổn định qua replay, khác nhau với tick khác dù cùng tuple). Công thức: `dedup_key = f"ws:{stream_entry_id}"` (hoặc `f"{symbol}:{stream_entry_id}"`) — mỗi entry ID duy nhất, replay cùng entry ⇒ không trùng; 2 tick cùng tuple khác entry ⇒ cả hai vào DB. Cross-source dedupe: presence full-tuple có đếm số lần xuất hiện (không drop nếu count vượt) hoặc key có `source`. Không thêm unique constraint 4 cột.
- **Retention/trim:** `XADD` **exact MAXLEN** (không approximate) default 500 ticks; depth TTL 300s refresh mỗi tick. Capacity guard §5.7.

### 5.6 Gap catch-up

- Khi mất kết nối > `DNSE_WS_GAP_THRESHOLD_SECONDS` (default 60s) hoặc reconnect sau gap:
  - Nếu gap < 15 phút: dùng `_fetch_intraday_frame` (caller có gate budget/circuit/routing) với cap 1 page, **không** gọi `_fetch_dnse_realtime_frame` trực tiếp (K2).
  - Nếu gap ≥ 15 phút: gọi `fetch_intraday_tape_history(..., priority='catchup')` sau khi thêm tham số `priority` vào adapter (default `backfill` để giữ tương thích; claim file adapter). Tham số `priority` phải được dùng tại **cả hai điểm acquire** (`vnbroker_adapter.py:1599`, `:1678`) — không hardcode `'backfill'`.
  - Budget domain: `intraday_tape_history` (S1); priority `catchup` (protected, `provider_budget.py:34,86`).
  - Circuit domain: `intraday_history` (S2, `vnbroker_adapter.py:1663`).
  - Routing: `provider_routing.get_provider_chain('intraday_tape_history')` trả `list[str]` = `['DNSE']` (AC6 assert list, không tuple).
  - Fetch là full-day; lọc `timestamp >= gap_start` ở sink bridge; dedupe theo stream entry ID.
  - Presence check: không tuyên bố adapter có presence check. Nếu dùng `backfill_intraday_tick_system`, enqueue task đó (có presence check `tasks.py:2729-2762`).
  - Budget hết ⇒ `ProviderBudgetExhausted` được catch và map thành `DNSE_WS_GAP_CATCHUP_DEFERRED`, thử chu kỳ sau. Giới hạn `DNSE_WS_GAP_CATCHUP_MAX_SYMBOLS` mỗi chu kỳ.
  - **Guard token (N4):** catch-up full-day có thể hút cạn bucket `dnse:trades`. Giới hạn cửa sổ/pages mỗi cycle: ưu tiên `_fetch_intraday_frame` 1 page nếu gap < 15 phút; nếu gap lớn hơn, chia lô `DNSE_WS_GAP_CATCHUP_MAX_SYMBOLS` và cap page/token mỗi cycle; đo token còn lại sau catch-up mẫu (AC6). Priority `catchup` protected chỉ giữ reserve cho realtime, không ngăn hút về 0 — guard là bắt buộc.
  - AC6 test ở tầng acquire thật (mock/spy điểm acquire trong adapter), không mock ở hàm ngoài. Assert budget receive `priority='catchup'`, domain `intraday_tape_history`, circuit `intraday_history`, routing `['DNSE']`, cap page/token.

### 5.7 Redis capacity / retention

- db3 dùng chung Django cache + Celery broker/result (`settings.py:504-514`, compose REDIS_URL db3). Live staging: used_memory 340.48M, container 1 GiB, maxmemory=0, noeviction, 186 stream keys TTL -1, avg ~266 entries, ~98 B/entry, max XLEN 553.
- Hot subset (không toàn universe) ⇒ ~100 symbols × 500 entries × 100 B ≈ 5 MB + overhead. **Kết luận "không khả thi toàn universe" chỉ được ghi sau AC2 probe đơn vị** (§6.1); trước probe không kết luận. Guard: nếu `used_memory` vượt `DNSE_WS_REDIS_MEMORY_GUARD_MB` (default 512) ⇒ từ chối XADD symbol mới + log `DNSE_WS_REDIS_MEMORY_GUARD`, metric cảnh báo. MAXLEN exact 500 ticks. Stream key cardinality guard `DNSE_WS_MAX_STREAM_KEYS` (default 200).
- DB index riêng trong cùng instance không giải quyết bộ nhớ; không đề xuất instance mới trong S3 (ngoài scope). Nếu cần, coordinator mở ticket riêng.
- REST writer `vnbroker_adapter.py:281` vẫn `maxlen=500, approximate=True` (XLEN có thể vượt 500) — guard chỉ áp cho WS, không áp cho đường cũ. Ghi rõ.

### 5.8 Observability

- Metrics keys (Redis db3), **một mẫu duy nhất** khớp pattern `core:1:metrics` đã dùng ở S0/S2:
  - `core:1:metrics:dnse_ws:connections` (int gauge)
  - `core:1:metrics:dnse_ws:subscriptions` (int gauge)
  - `core:1:metrics:dnse_ws:reconnects_total` (int counter)
  - `core:1:metrics:dnse_ws:leader` (string holder)
  - `core:1:metrics:dnse_ws:gap_catchup_pending` (int gauge)
  - `core:1:metrics:dnse_ws:heartbeat` (int unix timestamp, mỗi 30s)
  - `core:1:metrics:dnse_ws:last_frame_age_seconds` (int global; nếu cần per-symbol dùng suffix `:{symbol}` nhưng AC9 chỉ kiểm global)
- Log: không secret (S5a resolver). Auth wiring: `resolve_dnse_credentials('realtime')` → `(api_key, api_secret, source_store)`; build `DNSEConfig` (hoặc tương đương) trong service; `None` ⇒ idle + log `DNSE_WS_NO_CREDENTIALS` (throttle 60s) + metric. Re-resolve mỗi reconnect (rotation per call, no cache). Secret scrub grep test theo giá trị mẫu (§AC8).

### 5.9 Kill-switch & rollback

- Env `DNSE_WS_ENABLED` (default `false` staging/prod cho đến B9 pass; default `true` chỉ test explicit). Tắt ⇒ không connect, không acquire lock, REST warm/prefetch chạy như cũ. Bật lại ⇒ nối lại + resubscribe desired subs. Rollback = set false + redeploy service, không revert code.

### 5.10 Env table (SCOPE settings.py)

| Env | Default | Ý nghĩa |
|---|---|---|
| `DNSE_WS_ENABLED` | `false` (prod/staging), `true` (test explicit) | kill-switch |
| `DNSE_WS_SESSION_ONLY` | `true` | session gate S6 |
| `DNSE_WS_HOT_SYMBOLS` | `VNM,VCB,HPG` (mẫu) | danh sách hot |
| `DNSE_WS_BOARDS` | `G1` | board list |
| `DNSE_WS_RECONNECT_BEFORE_HOURS` | `7.5` | proactive reconnect |
| `DNSE_WS_GAP_THRESHOLD_SECONDS` | `60` | ngưỡng gap |
| `DNSE_WS_GAP_CATCHUP_MAX_SYMBOLS` | `20` | max symbols/cycle |
| `DNSE_WS_STREAM_MAXLEN_TICKS` | `500` | exact MAXLEN |
| `DNSE_WS_LEADER_LOCK_TTL` | `30` | lock TTL (s) |
| `DNSE_WS_REDIS_MEMORY_GUARD_MB` | `512` | guard |
| `DNSE_WS_MAX_STREAM_KEYS` | `200` | cardinality guard |

**Computed config (không phải env):** `DNSE_WS_MAX_SYMBOLS_PER_CONN = floor(limit_live / channels_per_symbol)` (tạm, hiệu chỉnh theo probe).

---

## 6. CHƯA XÁC MINH / cần đo (ngoài phiên)

1. **subscriptions_max thực tế + đơn vị** (100 vs 200, kenh vs kenh×symbol) — đo trong giờ qua AC2 probe. Trước probe không kết luận "không phủ universe".
2. **Schema live tick/top_price** — `qtty` vs `quantity`, timestamp, side. Giữ raw + alias defer.
3. **Quota theo key/account** — header X-RateLimit-* (S0).
4. **Reconnect ≤8h** — soak test thứ Hai; AC5 dùng mốc rút ngắn + unit test.
5. **Tick thật vào stream** — ngoài phiên không có tick ⇒ AC3 `CHƯA CHẠY` + lệnh.
6. **Gap catch-up hiệu quả** — AC6 mock; đo thật thứ Hai nếu có ngắt.
7. **channels_per_symbol thực tế** — mặc định 2; có thể 4 nếu G1+G4.
8. **Tick rate đỉnh** — để chốt MAXLEN (O11).

---

## 7. Kiến trúc & luồng dữ liệu

```
DNSE WS (wss://ws-openapi.dnse.com.vn/v1/stream)
   │ auth (system cred purpose=realtime via S5a)
   │ subscribe tick/top_price (hot symbols)
   ▼
DNSEWebSocketClient (vnbroker 3.11.0)  [outer supervisor, no _reconnect private]
   │ on_message -> in-memory bounded queue (non-blocking)
   ▼
DNSE WS Service (single leader, Celery task on queue realtime_stream)
   ├── Redis Streams: XADD vninvest:ticks:{symbol} (MAXLEN 500 exact, source/leader_fence additive)
   ├── Redis Hash: HSET vninvest:depth:{symbol} (TTL 300s)
   ├── metrics keys core:1:metrics:dnse_ws:*
   ├── bridge task (queue realtime_prefetch, every 5s): XREAD + consumer group/ack -> upsert IntradayTick (dedupe by stream entry ID)
   └── gap detector -> REST catch-up (budget S1 + circuit S2 + routing S4)
```

Consumers (RealtimeIntradayView, whale, SessionFacts) đọc DB như hiện tại; không gọi REST cho realtime.

---

## 8. AC bắt buộc (mỗi AC có lệnh tái hiện)

- **AC1 Leader lock:** 2 instance cùng env → chỉ 1 giữ WS; lost lock ⇒ self-stop ≤10s; takeover ≤45s.  \n  Lệnh (VPS container, trong phiên hoặc `DNSE_WS_SESSION_ONLY=false`; env phải nằm trong worker container, không phải one-off):  \n  `docker exec vninvest-core-worker-realtime-stream python /app/src/manage.py shell -c \"from market_data.tasks import run_dnse_ws_stream_task; run_dnse_ws_stream_task()\"` (đồng bộ, env worker) + kiểm `docker exec vninvest-core-redis redis-cli -n 3 GET dnse:ws:leader` + log `DNSE_WS_LEADER_ACQUIRED`/`DNSE_WS_LEADER_NOT_ACQUIRED`/`DNSE_WS_LEADER_LOST`. Unit test fake Redis.  \n  Pass: đúng 1 acquire; instance thứ hai log idle; lost-lock case self-stop.

- **AC2 Connect + subscribe + đơn vị trần:** tập mẫu; log `auth_success rate_limit={...}`; probe đơn vị: subscribe 1 kenh × N symbol và 2 kenh × N symbol, ghi ack/error.  \n  Lệnh: `docker exec vninvest-core-worker-realtime-stream env DNSE_WS_ENABLED=true DNSE_WS_SESSION_ONLY=false DNSE_WS_HOT_SYMBOLS=VNM,VCB,HPG python /app/src/manage.py shell -c \"...\"` (hoặc task run 60s) + `docker exec vninvest-core-redis redis-cli -n 3 GET core:1:metrics:dnse_ws:heartbeat`.  \n  Pass: auth_success có `subscriptions_max`; subscribed ack; heartbeat trong 180s. Tick thật ngoài phiên `CHƯA CHẠY` (ghi rõ). subscriptions_max đơn vị ghi vào evidence trước khi chốt sizing.

- **AC3 Tick/top_price vào stream đúng shape:**  \n  Lệnh (trong phiên): `docker exec vninvest-core-redis redis-cli -n 3 XREVRANGE vninvest:ticks:VNM + - COUNT 1` + `docker exec vninvest-core-redis redis-cli -n 3 HGETALL vninvest:depth:VNM`; payload mẫu scrub lưu `docs/evidence/dnse-ws-realtime-0121/samples/tick.sample.json`.  \n  Pass: fields canonical + `source`; không secret. Ngoài phiên: `CHƯA CHẠY` + lệnh trên.

- **AC4 Trần subscriptions:** đếm subs ≤ trần; thêm mã vượt ⇒ split connection hoặc từ chối + log, không tràn.  \n  Lệnh: unit tests `market_data/tests/test_dnse_ws_stream_cap.py::test_subscription_cap_splits_connections` và `::test_subscription_cap_rejects_over_user_limit`; `docker exec vninvest-core-worker-realtime-stream python /app/src/manage.py test market_data.tests.test_dnse_ws_stream_cap --noinput`.  \n  Pass: 0 case tràn; connections ≤ 10; tổng theo đơn vị đã đo AC2.

- **AC5 Reconnect:** tự reconnect khi server đóng <8h + resubscribe đủ mã.  \n  Lệnh: config `DNSE_WS_RECONNECT_BEFORE_HOURS=0.001` hoặc fake transport; assert outer loop tạo client mới, subscribe count sau = trước, heartbeat task set không tăng. Log `DNSE_WS_RECONNECT_*`.  \n  Pass: reconnect thành công; subs count sau = trước.

- **AC6 Gap catch-up:** mô phỏng ngắt giữa phiên ⇒ dữ liệu thiếu bù qua REST trong budget/circuit.  \n  Lệnh: test tích hợp fake WS server (tắt sau 30s) + mock adapter; assert `fetch_intraday_tape_history` called với `priority='catchup'`, **điểm acquire thật** trong adapter nhận `priority='catchup'` (spy `:1599`, `:1678`), `acquire_provider_budget` domain `intraday_tape_history`, circuit domain `intraday_history`, routing chain `['DNSE']` (list), sink bridge dedupe theo stream entry ID, cap page/token, token còn lại sau catch-up mẫu.  \n  Pass: 0 gap không bù (mock); budget/circuit được gọi. Tầng mock: service layer fake transport; REST qua adapter mock.

- **AC7 Kill-switch:** tắt ⇒ không connect WS, REST chạy như cũ; bật lại ⇒ nối lại.  \n  Lệnh (trong phiên hoặc `DNSE_WS_SESSION_ONLY=false`): `DNSE_WS_ENABLED=false` chạy task 60s → log `DNSE_WS_DISABLED`, `docker exec vninvest-core-redis redis-cli -n 3 GET dnse:ws:leader` rỗng; `DNSE_WS_ENABLED=true` → leader acquire + auth.  \n  Pass: không WS connection khi false; có khi true.

- **AC8 Không rò secret:** grep theo giá trị mẫu, không theo tên identifier.  \n  Lệnh: unit test caplog assert `api_key`/`api_secret` values không xuất hiện trong log; `git diff --cached -- ... | grep -F '<sample-secret-value>'` phải rỗng (allowlist reviewed lines). Positive control (L-V04): seed secret và assert bị từ chối.  \n  Pass: 0 leak; positive control fail-closed.

- **AC9 Observability keys:** tồn tại + đúng shape (Redis db3).  \n  Lệnh: `docker exec vninvest-core-redis redis-cli -n 3 --scan --pattern 'core:1:metrics:dnse_ws:*'`; `GET core:1:metrics:dnse_ws:connections`, `GET ...:heartbeat`, `GET ...:leader`, `GET ...:last_frame_age_seconds`; `HGETALL vninvest:depth:VNM`.  \n  Pass: connections (int), subscriptions (int), heartbeat (numeric unix), reconnects_total (int), leader (holder), last_frame_age_seconds (int).

- **AC10 Regression:** realtime/prefetch/stream paths không đỏ mới so baseline `6e50e489c`.  \n  Lệnh: `docker exec vninvest-core-worker-realtime-stream python /app/src/manage.py test market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_provider_metrics market_serving.tests.test_realtime_prefetch market_data.tests.test_provider_budget market_data.tests.test_circuit_v2 market_data.tests.test_auction_isolation --noinput` (Postgres env `CORE_DATABASE_URL` trên VPS staging).  \n  Pass: không test mới đỏ (ngoài pre-existing đã ghi).

- **AC11 Post-deploy (B9):** service lên staging, leader duy nhất, streams nhận tick trong phiên kế tiếp hoặc `CHƯA CHẠY` + lịch đo.  \n  Lệnh: deploy theo `docs/STAGING_VPS_RUNBOOK.md` §12; `docker compose ps core-worker-realtime-stream`; `docker logs --tail 50 vninvest-core-worker-realtime-stream`; `docker exec vninvest-core-redis redis-cli -n 3 GET core:1:metrics:dnse_ws:heartbeat`; cleanup container tạm (L-M08). Owner: coordinator.  \n  Pass hoặc `CHƯA CHẠY` có lịch (thứ Hai 2026-12-21 09:00 ICT) + evidence path.

- **AC12 Guard/retention (M4):** ngưỡng `used_memory` cấu hình được; vượt ngưỡng ⇒ từ chối XADD + metric/log; exact MAXLEN 500; depth TTL 300s; soak không làm `celery` backlog tăng.  \n  Lệnh: `docker exec vninvest-core-redis redis-cli -n 3 INFO memory` (used_memory_human, maxmemory, maxmemory_policy); `docker exec vninvest-core-redis redis-cli -n 3 --scan --pattern 'vninvest:ticks:*' | wc -l`; `docker exec vninvest-core-redis redis-cli -n 3 XLEN vninvest:ticks:VNM`; `docker exec vninvest-core-redis redis-cli -n 3 TTL vninvest:depth:VNM`; test với threshold rút ngắn.  \n  Pass: XLEN ≤ 500; TTL depth > 0; số stream key ≤ 200; guard log/metric khi vượt; `LLEN celery` không tăng bất thường sau soak.

---

## 9. Test matrix (B6)

- Unit: leader lock acquire/renew/lost (fake Redis, fencing, renew interval validation).
- Unit: subscription cap split + reject over user limit (theo đơn vị AC2).
- Unit: reconnect creates new client, no heartbeat task leak, subs count preserved.
- Unit: watchdog 240s stamps all frames (mock clock + exception path fail-closed).
- Unit: kill-switch no-connect.
- Unit: secret scrub positive/negative.
- Unit: guard memory threshold (fake threshold).
- Unit: dedupe by stream entry ID (2 tick cùng tuple khác entry ⇒ cả hai; replay cùng entry ⇒ không trùng).
- Integration (VPS): AC1, AC2, AC3, AC9, AC11, AC12; AC6 fake transport.
- Regression: danh sách §AC10.

---

## 10. Rủi ro & giảm thiểu

1. **Trần 10 conn/user vs universe 1.9k** → hot subset qua WS; phần còn lại REST warm (S6). Sizing chỉ chốt sau AC2 probe đơn vị.
2. **Lib max 5 reconnect** → outer supervisor full client restart; log rõ.
3. **Callback blocking làm trễ pong** → in-memory bounded queue; writer task riêng; drop + metric khi đầy.
4. **Secret leak qua payload/log** → scrub grep theo giá trị; auth wiring §5.8.
5. **Redis Streams memory** → MAXLEN exact + guard + cardinality guard; §5.7.
6. **Leader lock split-brain** → fencing + self-stop ≤10s; deploy sequence.
7. **Ngoài phiên không có tick** → AC3/AC11 `CHƯA CHẠY` + lịch; không giả định schema.
8. **Prod resource default 128m/0.25 CPU** → coordinator nâng env; ghi side effect §5.2.
9. **Catch-up full-day hút bucket** → guard token §5.6 N4.
10. **Env injection** → coordinator handoff trước B9; fail-closed default.

---

## 11. Post-deploy B9 (tóm tắt)

- Deploy staging theo `docs/STAGING_VPS_RUNBOOK.md` §12 (không dùng `deploy/CHARTS-TEST.md` — không tồn tại trong repo này).
- Xác minh: `docker compose ps`, logs, Redis heartbeat/metrics, `/core/v1/health` (không có commit field — xác minh bằng git log trên VPS + code-presence như S4).
- Dọn container/DB/worktree tạm (L-M08).
- Evidence `docs/evidence/dnse-ws-realtime-0121/` (gates.md, samples, B3/B8 verdict).

---

## 12. Commit

```
docs(plan): DNSE-WS-REALTIME-0121 revision B3 vong 3 (cuoi) - priority xuyen diem acquire, dedupe theo stream entry, env qua VPS staging env, lenh AC chay duoc
```

Chỉ file plan trong commit này. Không push. Normalize EOL nếu lệch.

---

## 13. Ghi chú planner / deviation rev2 / residual

- Deviation có chủ ý so với strategy rev2 §8/Q4/Q5: không sửa `vnbroker` (heartbeat deadline thay bằng watchdog; `qtty` giữ raw, parse `quantity` defer S7). Lý do ghi ở §3/§5.1.
- Identity coordinator đã re-check từ system-reported (round 2-3); auditor seat deepseek thay bằng hy4.
- Plan này chưa code; auditor B3 re-verify citation `file:line` và quyết định thiết kế.
- Residual deepseek O7/O9/O12: O7 (session gate) đóng ở §5.3 fail-closed + test; O9 (AC contract) đóng ở §8; O12 (resource/health/queue) đóng ở §5.2 + §11 (container healthcheck defer S9 với follow-up named metric heartbeat).
- Residual hy4 m5-m10: m5 (regression list) đóng §AC10; m6 (tasks.py MỚI) đóng §3; m7 (probe trần) đóng §5.1/§6; m8 (renew validation) đóng §5.3; m9 (fence origin) đóng §5.3; m10 (env vs computed) đóng §5.10.
