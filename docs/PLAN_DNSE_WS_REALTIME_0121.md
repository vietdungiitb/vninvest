# Kế hoạch Slice S3 — DNSE-WS-REALTIME-0121 (revision B3 vong 1)

> **Slice ID:** `DNSE-WS-REALTIME-0121` · **Branch:** `feat/dnse-ws-realtime-0121` · **Claim:** `DNSE-WS-REALTIME-0121` (CAS in-progress)
> **Repo:** `vninvest` (twin repo với `vninvestcharts-widget`, nhưng slice này chỉ BE)
> **HEAD baseline:** `6e50e489c` (claim) · **Plan commit v0:** `21dda6eac` · **Revision này:** B3 round 1 (subq-go + deepseek NEED_REVISION)
> **Strategy source:** `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` rev2 §7.1, §8 dòng 7, §9.2 O3, §12
> **Ngày lập:** 2026-12-19 (thứ Bảy, ngoài phiên)

---

## 1. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode-go/subq-savant-1.4-free#max, opencode/deepseek-v4.1-flash-free#max
```

Auditor độc lập theo provider/slot (Owner directive 2026-12-16). Coordinator phải re-check identity thật từ system-reported trước khi chọn auditor (chưa làm tại thời điểm lập plan này; auditor re-check ở B3).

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

**SCOPE (claim CAS phải liệt đúng trước B5):**

- `packages/core/backend/src/market_data/dnse_ws_stream.py` (MỚI) — service WS single-leader + reconnect supervisor + stream publish + gap catch-up.
- `packages/core/backend/src/market_data/tasks.py` — Celery task dài hạn `run_dnse_ws_stream_task` trên queue `realtime_stream`; beat ensure stream mỗi 60s.
- `packages/core/backend/src/market_data/management/commands/ensure_dnse_ws_stream.py` (MỚI, tùy chọn) — command cho smoke test, không phải entrypoint mới.
- `packages/core/backend/src/market_data/vnbroker_adapter.py` — thêm tham số `priority` vào `fetch_intraday_tape_history` (default `backfill`), canonical tick schema `source`, bridge stream→DB.
- `packages/core/backend/src/market_data/models.py` / migrations — dedupe key cho `IntradayTick` (nếu chưa có `unique_together` symbol+timestamp+price+volume).
- `packages/core/backend/src/market_serving/tests/test_realtime_prefetch.py` — regression baseline (không sửa, chỉ chạy).
- `packages/core/backend/src/market_data/tests/test_dnse_ws_stream_*.py` (MỚI).
- `packages/core/backend/src/vninvest_core/settings.py` — env table §5.8.
- `packages/core/backend/src/vninvest_core/queue_policy.py` — ghi chú legacy `run_stream_consumer_batch` dangling (non-goal sửa behavior, chỉ audit).
- `docs/PLAN_DNSE_WS_REALTIME_0121.md` (file này).
- Evidence `docs/evidence/dnse-ws-realtime-0121/`.

**Non-goals:**

- Depth chart UI (S7) — S3 chỉ chuẩn bị `vninvest:depth:{symbol}`.
- Không đổi routing S4, budget S1, circuit S2.
- Không tắt REST warm/prefetch (rollback target).
- Không sửa `vnbroker` source (S3 tiêu thụ 3.11.0 đã cài). Strategy rev2 §8/§7.1 giao S3 "sửa vnbroker heartbeat deadline + qtty": **deviation có chủ ý** — heartbeat deadline được watchdog supervisor thay thế (§5.4), `qtty` giữ nguyên raw để không mất dữ liệu; parse `quantity` fallback defer sang S7 (Q5). Lý do ghi rõ tại đây để không im lặng.
- Không sửa compose/entrypoint (deny-list, claim không có denyExemptions). Launch qua Celery task trên queue `realtime_stream` sẵn có.

**Claim CAS:** claim hiện tại `files`: `packages/core/backend/src/**`, plan, evidence, claims, ledger, handoffs. Mọi file SCOPE đều nằm trong `src/**` nên không cần denyExemptions mới. Compose/entrypoint không chạm.

---

## 4. Baseline & đo lường (B1)

- Baseline gates: `cd packages/core/backend && python manage.py test market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_provider_metrics market_serving.tests.test_realtime_prefetch --noinput` (module đúng: `market_serving.tests.test_realtime_prefetch`, không phải `market_data.tests`).
- Baseline sha khóa: `6e50e489c` + commit plan v0 `21dda6eac`. AC10 so với sha này.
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

### 5.2 Launch path (B3 O1/O2): Celery task dài hạn trên queue `realtime_stream`

- **Không sửa entrypoint/compose** (deny-list, claim không có denyExemptions, entrypoint chỉ nhận `api|worker|beat`).
- Container `core-worker-realtime-stream` đã chạy `command: ["worker"]`, `CELERY_QUEUES=realtime_stream`, concurrency staging 4 (dev 1, prod 0.25 CPU/128m default). Task `run_dnse_ws_stream_task` là long-running trong giờ phiên; non-leader (không acquire lock) thoát ngay. Beat enqueue `ensure-dnse-ws-stream-60s` mỗi 60s (idempotent qua lock).
- **Hệ quả concurrency:** dev compose concurrency=1 ⇒ task dài hạn chiếm worker; không có task khác trên queue `realtime_stream` hiện tại (staging `LLEN realtime_stream=0`), nên chấp nhận. Nếu cần task stream khác trong tương lai, phải tách process/container (coordinator-owned, ngoài scope code). Prod default 128m/0.25 CPU có nguy cơ OOM/throttle cho Python+vnbroker ⇒ plan ghi yêu cầu env `CORE_WORKER_MEM_LIMIT`/`CORE_WORKER_CPUS` nâng (staging example 2g) — coordinator điều chỉnh env VPS, không sửa compose trong slice.
- **Self-terminate theo phiên:** task kiểm tra session gate S6 `_session_window_open`; ngoài phiên thoát ngay (không giữ connection 24/7). Trong phiên chạy WS tới khi session đóng hoặc gap; thoát trước beat tiếp theo? Task chạy toàn phiên (6.5h) trên worker thread, beat non-leader thoát ngay qua lock. Không gọi `_reconnect` private.

### 5.3 Service + singleton leader lock (fencing)

- **Lock:** Redis key `dnse:ws:leader`, value `{hostname}:{pid}:{uuid}:{fence}`, TTL 30s, renew 10s bằng Lua compare-value + PEXPIRE (atomic). Renew trả 0 ⇒ leader tự đóng WS + dừng XADD + re-enter acquire loop. Mất lock ⇒ self-terminate trong ≤10s. Takeover time instance mới ≤ 45s (TTL 30 + retry 15) — ghi rõ.
- **Split-brain deploy:** container_name cố định; recreate overlap có thể có 2 process ngắn. Fencing token trong payload stream (`leader_fence`) để consumer loại dữ liệu leader cũ; metric `core:1:metrics:dnse_ws:leader`. Deploy sequence: beat ensure task mới chỉ chạy sau khi old leader lock expire; không scale replica.
- **Redis down:** fail-closed: không acquire ⇒ idle, không WS.

### 5.4 Heartbeat / reconnect (watchdog)

- Watchdog stamp **mọi frame** (data + control) bằng override `_handle_message` (subclass hoặc wrapper callback), ngưỡng **240s** (4 phút, > server ping 180s + jitter). Metric `core:1:metrics:dnse_ws:last_frame_age_seconds:{symbol?}` hoặc global.
- Proactive reconnect trước 8h: timer `DNSE_WS_RECONNECT_BEFORE_HOURS` default 7.5. Khi đạt ⇒ `disconnect()` + tạo client mới + `connect()` + subscribe desired subs (không gọi `_reconnect` private). Jitter ±10% cho reconnect backoff. Max retry theo phiên (không loop vô hạn ngoài phiên).
- Session gate: `DNSE_WS_SESSION_ONLY` default `true` ⇒ dùng `_session_window_open` (S6) để kết nối lazy trước mở phiên, graceful disconnect sau đóng; ngoài phiên không kết nối. Nếu false (24/7), phải ghi lý do + measured impact (CHƯA XÁC MINH).

### 5.5 Fanout Redis Streams

- **Tên stream:** `vninvest:ticks:{symbol}` (canonical schema giống writer hiện tại `_publish_intraday_stream` `vnbroker_adapter.py:263-283`): `{symbol, timestamp (ISO +07:00), time (HH:MM:SS), price, volume, side, match_type}`. WS producer ghi **đúng schema này**; thêm field `source` (`dnse_ws`/`rest`) và `leader_fence` (additive). Không dùng `ts`/`raw` để tránh incompatibility. `top_price` → `vninvest:depth:{symbol}` Hash + TTL 300s.
- **Consumer bridge (SCOPE):** Celery task batch `bridge_dnse_ws_ticks` (queue `realtime_stream` hoặc `realtime_prefetch`) chạy mỗi N giây, `XREAD` từ `vninvest:ticks:{symbol}` last_id per consumer, upsert `IntradayTick` với dedupe `(symbol,timestamp,price,volume)` (unique constraint/migration). consumers hiện tại (RealtimeIntradayView, whale, SessionFacts) đọc DB như cũ. Nếu chỉ phát stream mà không bridge, ghi rõ "consumer sẽ do slice X" và AC3 chỉ chứng minh stream có entry.
- **Retention/trim:** `XADD` **exact MAXLEN** (không approximate) default 500 ticks; depth TTL 300s refresh mỗi tick. Capacity guard §5.7.

### 5.6 Gap catch-up

- Khi mất kết nối > `DNSE_WS_GAP_THRESHOLD_SECONDS` (default 60s) hoặc reconnect sau gap:
  - Với mỗi symbol subscribed, gọi `fetch_intraday_tape_history(..., priority='catchup')` sau khi thêm tham số `priority` vào adapter (default `backfill` để giữ tương thích; claim file adapter).
  - Budget domain: `intraday_tape_history` (S1); priority `catchup` (protected, `provider_budget.py:34,86`).
  - Circuit domain: `intraday_history` (S2, `vnbroker_adapter.py:1663`).
  - Routing: `provider_routing.get_provider_chain('intraday_tape_history')` (= `('DNSE',)`) phải được gọi/enforced; nếu adapter không gọi, wrapper phải gọi trước và fail-closed.
  - Fetch là full-day; lọc `timestamp >= gap_start` ở sink bridge; dedupe theo `(symbol,timestamp,price,volume)`.
  - Presence check: không tuyên bố adapter có presence check. Dedupe đặt ở sink bridge (task upsert). Nếu dùng `backfill_intraday_tick_system`, enqueue task đó (có presence check `tasks.py:2729-2762`).
  - Budget hết ⇒ `ProviderBudgetExhausted` được catch và map thành `DNSE_WS_GAP_CATCHUP_DEFERRED`, thử chu kỳ sau. Giới hạn `DNSE_WS_GAP_CATCHUP_MAX_SYMBOLS` mỗi chu kỳ.
- **`_fetch_dnse_realtime_frame` (adapter) giữ nguyên không gate** — là đường REST realtime song song; rollback tắt WS về đúng đường này. Không tự ý thêm gate ngoài phạm vi nếu không có AC riêng (B3 O3 phần còn lại).

### 5.7 Redis capacity / retention

- db3 dùng chung Django cache + Celery broker/result (`settings.py:504-514`, compose REDIS_URL db3). Live staging: used_memory 340.48M, container 1 GiB, maxmemory=0, noeviction, 186 stream keys TTL -1, avg ~266 entries, ~98 B/entry, max XLEN 553.
- Hot subset (không toàn universe) ⇒ ~100 symbols × 500 entries × 100 B ≈ 5 MB + overhead. Full universe không khả thi do conn limit. Guard: nếu `used_memory` vượt `DNSE_WS_REDIS_MEMORY_GUARD_MB` (default 512) ⇒ từ chối XADD symbol mới + log `DNSE_WS_REDIS_MEMORY_GUARD`, metric cảnh báo. MAXLEN exact 500 ticks. Stream key cardinality guard `DNSE_WS_MAX_STREAM_KEYS` (default 200).
- DB index riêng trong cùng instance không giải quyết bộ nhớ; không đề xuất instance mới trong S3 (ngoài scope). Nếu cần, coordinator mở ticket riêng.

### 5.8 Observability

- Metrics keys (Redis db3): `core:1:metrics:dnse_ws:connections`, `:subscriptions`, `:reconnects_total`, `:leader`, `:gap_catchup_pending`, `:heartbeat` (unix timestamp mỗi 30s), `:last_frame_age_seconds`.
- Log: không secret (S5a resolver). Auth wiring: `resolve_dnse_credentials('realtime')` → `(api_key, api_secret, source_store)`; build `DNSEConfig` (hoặc tương đương) trong service; `None` ⇒ idle + log `DNSE_WS_NO_CREDENTIALS` (không spam, throttle 60s) + metric. Re-resolve mỗi reconnect (rotation per call, no cache). Secret scrub grep test theo giá trị mẫu (§AC8).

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
| `DNSE_WS_MAX_SYMBOLS_PER_CONN` | computed | floor(limit_live / channels_per_symbol) |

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
   ├── bridge task: XREAD -> upsert IntradayTick (dedupe symbol,timestamp,price,volume)
   └── gap detector -> REST catch-up (budget S1 + circuit S2 + routing S4)
```

Consumers (RealtimeIntradayView, whale, SessionFacts) đọc DB như hiện tại; không gọi REST cho realtime.

---

## 8. AC bắt buộc (mỗi AC có lệnh tái hiện)

- **AC1 Leader lock:** 2 instance cùng env → chỉ 1 giữ WS; lost lock ⇒ self-stop ≤10s; takeover ≤45s.  
  Lệnh (VPS container): `docker compose run --rm --entrypoint python vninvest-core-api manage.py shell -c "..."` hoặc `docker exec` với env `REDIS_URL`, `DNSE_WS_ENABLED=true`; kiểm `redis-cli -n 3 GET dnse:ws:leader` + log `DNSE_WS_LEADER_ACQUIRED`/`DNSE_WS_LEADER_NOT_ACQUIRED`/`DNSE_WS_LEADER_LOST`. Unit test fake Redis.  
  Pass: đúng 1 acquire; instance thứ hai log idle; lost-lock case self-stop.

- **AC2 Connect + subscribe + đơn vị trần:** tập mẫu; log `auth_success rate_limit={...}`; probe đơn vị: subscribe 1 kenh × N symbol và 2 kenh × N symbol, ghi ack/error.  
  Lệnh: `DNSE_WS_ENABLED=true DNSE_WS_HOT_SYMBOLS=VNM,VCB,HPG python manage.py shell` smoke hoặc task run 60s; `redis-cli -n 3 GET core:1:metrics:dnse_ws:heartbeat`.  
  Pass: auth_success có `subscriptions_max`; subscribed ack; heartbeat trong 180s. Tick thật ngoài phiên `CHƯA CHẠY` (ghi rõ). subscriptions_max đơn vị ghi vào evidence trước khi chốt sizing.

- **AC3 Tick/top_price vào stream đúng shape:**  
  Lệnh (trong phiên): `redis-cli -n 3 XREVRANGE vninvest:ticks:VNM + - COUNT 1` + `redis-cli -n 3 HGETALL vninvest:depth:VNM`; payload mẫu scrub lưu `docs/evidence/dnse-ws-realtime-0121/samples/tick.sample.json`.  
  Pass: fields canonical + `source`; không secret. Ngoài phiên: `CHƯA CHẠY` + lệnh trên.

- **AC4 Trần subscriptions:** đếm subs ≤ trần; thêm mã vượt ⇒ split connection hoặc từ chối + log, không tràn.  
  Lệnh: unit tests `market_data/tests/test_dnse_ws_stream_cap.py::test_subscription_cap_splits_connections` và `::test_subscription_cap_rejects_over_user_limit`; `python manage.py test market_data.tests.test_dnse_ws_stream_cap --noinput`.  
  Pass: 0 case tràn; connections ≤ 10; tổng theo đơn vị đã đo AC2.

- **AC5 Reconnect:** tự reconnect khi server đóng <8h + resubscribe đủ mã.  
  Lệnh: config `DNSE_WS_RECONNECT_BEFORE_HOURS=0.001` hoặc fake transport; assert outer loop tạo client mới, subscribe count sau = trước, heartbeat task set không tăng. Log `DNSE_WS_RECONNECT_*`.  
  Pass: reconnect thành công; subs count sau = trước.

- **AC6 Gap catch-up:** mô phỏng ngắt giữa phiên ⇒ dữ liệu thiếu bù qua REST trong budget/circuit.  
  Lệnh: test tích hợp fake WS server (tắt sau 30s) + mock adapter; assert `fetch_intraday_tape_history` called với `priority='catchup'`, `acquire_provider_budget` domain `intraday_tape_history`, circuit domain `intraday_history`, routing chain `('DNSE',)`, sink bridge dedupe.  
  Pass: 0 gap không bù (mock); budget/circuit được gọi. Tầng mock: service layer fake transport; REST qua adapter mock.

- **AC7 Kill-switch:** tắt ⇒ không connect WS, REST chạy như cũ; bật lại ⇒ nối lại.  
  Lệnh: `DNSE_WS_ENABLED=false` chạy task 60s → log `DNSE_WS_DISABLED`, `redis-cli -n 3 GET dnse:ws:leader` rỗng; `DNSE_WS_ENABLED=true` → leader acquire + auth.  
  Pass: không WS connection khi false; có khi true.

- **AC8 Không rò secret:** grep theo giá trị mẫu, không theo tên identifier.  
  Lệnh: unit test caplog assert `api_key`/`api_secret` values không xuất hiện trong log; `git diff --cached -- ... | grep -F '<sample-secret-value>'` phải rỗng (allowlist reviewed lines). Positive control (L-V04): seed secret và assert bị từ chối.  
  Pass: 0 leak; positive control fail-closed.

- **AC9 Observability keys:** tồn tại + đúng shape (Redis db3).  
  Lệnh: `redis-cli -n 3 --scan --pattern 'core:1:metrics:dnse_ws:*'`; `GET core:1:metrics:dnse_ws:connections`, `GET ...:heartbeat`, `GET ...:leader`, `GET ...:last_frame_age_seconds`; `HGETALL vninvest:depth:VNM`.  
  Pass: connections (int), subscriptions (int), heartbeat (numeric unix), reconnects_total (int), leader (holder), last_frame_age_seconds (int).

- **AC10 Regression:** realtime/prefetch/stream paths không đỏ mới so baseline `6e50e489c`.  
  Lệnh: `python manage.py test market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_provider_metrics market_serving.tests.test_realtime_prefetch --noinput` (Postgres env `CORE_DATABASE_URL` trên VPS staging).  
  Pass: không test mới đỏ (ngoài pre-existing đã ghi).

- **AC11 Post-deploy (B9):** service lên staging, leader duy nhất, streams nhận tick trong phiên kế tiếp hoặc `CHƯA CHẠY` + lịch đo.  
  Lệnh: deploy theo `docs/STAGING_VPS_RUNBOOK.md` §12; `docker compose ps core-worker-realtime-stream`; `docker logs --tail 50 vninvest-core-worker-realtime-stream`; `redis-cli -n 3 GET core:1:metrics:dnse_ws:heartbeat`; cleanup container tạm (L-M08). Owner: coordinator.  
  Pass hoặc `CHƯA CHẠY` có lịch (thứ Hai 2026-12-21 09:00 ICT) + evidence path.

---

## 9. Test matrix (B6)

- Unit: leader lock acquire/renew/lost (fake Redis, fencing).
- Unit: subscription cap split + reject over user limit (theo đơn vị AC2).
- Unit: reconnect creates new client, no heartbeat task leak, subs count preserved.
- Unit: watchdog 240s stamps all frames.
- Unit: kill-switch no-connect.
- Unit: secret scrub positive/negative.
- Integration (VPS): AC1, AC2, AC3, AC9, AC11; AC6 fake transport.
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
8. **Prod resource default 128m/0.25 CPU** → coordinator nâng env; ghi trong handoff.

---

## 11. Post-deploy B9 (tóm tắt)

- Deploy staging theo `docs/STAGING_VPS_RUNBOOK.md` §12 (không dùng `deploy/CHARTS-TEST.md` — không tồn tại trong repo này).
- Xác minh: `docker compose ps`, logs, Redis heartbeat/metrics, `/core/v1/health` (không có commit field — xác minh bằng git log trên VPS + code-presence như S4).
- Dọn container/DB/worktree tạm (L-M08).
- Evidence `docs/evidence/dnse-ws-realtime-0121/` (gates.md, samples, B3/B8 verdict).

---

## 12. Commit

```
docs(plan): DNSE-WS-REALTIME-0121 revision B3 vong 1 - launch qua celery task, schema/bridge, fencing, capacity
```

Chỉ file plan trong commit này. Không push. Normalize EOL nếu lệch.

---

## 13. Ghi chú planner / deviation rev2

- Deviation có chủ ý so với strategy rev2 §8/Q4/Q5: không sửa `vnbroker` (heartbeat deadline thay bằng watchdog; `qtty` giữ raw, parse `quantity` defer S7). Lý do ghi ở §3/§5.1.
- Identity coordinator chưa re-check từ system-reported; auditor re-check trước dispatch.
- Plan này chưa code; auditor B3 re-verify citation `file:line` và quyết định thiết kế.
