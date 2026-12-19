# Kế hoạch Slice S3 — DNSE-WS-REALTIME-0121

> **Slice ID:** `DNSE-WS-REALTIME-0121` · **Branch:** `feat/dnse-ws-realtime-0121` · **Claim:** `DNSE-WS-REALTIME-0121` (CAS in-progress)
> **Repo:** `vninvest` (twin repo với `vninvestcharts-widget`, nhưng slice này chỉ BE)
> **HEAD baseline:** `6e50e489c` (claim commit) · **Strategy source:** `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` rev2 §7.1, §8 dòng 7, §9.2 O3, §12
> **Ngày lập:** 2026-12-19 (thứ Bảy, ngoài phiên)
> **Mục tiêu:** đưa DNSE WebSocket realtime vào hệ thống qua Redis Streams, thay thế dần REST warm/prefetch cho tick/top_price, với singleton leader lock, quản trị trần conn/subscription, proactive reconnect <8h, gap catch-up qua REST trong budget/circuit/routing đã có, observability và kill-switch rollback.

---

## 1. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode-go/subq-savant-1.4-free#max, opencode/deepseek-v4.1-flash-free#max
```

Auditor độc lập theo provider/slot (Owner directive 2026-12-16); coordinator phải re-check identity thật từ system-reported trước khi chọn auditor. Planner ghi rõ: identity coordinator **chưa** re-check tại thời điểm lập plan này; auditor sẽ re-check ở B3.

---

## 2. Lessons áp dụng (L-xxx đúng file thật)

- **L-002** (`docs/LESSONS/multi-agent.md:19`): claim phải dẫn chứng bằng output CAS thật (`claim:sync` / `claim show`), không trích nhầm commit closeout slice cũ.
- **L-M02-multi-agent** (`docs/LESSONS/multi-agent.md:94`): branch = `feat/DNSE-WS-REALTIME-0121`; claim hiện có agent `DNSE-WS-REALTIME-0121` + branch đó ⇒ đạt điều kiện strict.
- **L-005** (`docs/LESSONS/verification.md`): test DB thật trên Docker/VPS cho path mới (management command + leader lock + stream).
- **L-B01 / L-B02** (`docs/LESSONS/build-gates.md`): gate drift phải đo lại 3 lần + ghi nguyên nhân trước bypass; nhất quán nhãn `CHƯA XÁC MINH`/`CHƯA CHẠY`.
- **L-V01** (`docs/LESSONS/verification.md:10-21`): mọi script đo phải có control case biết trước đáp án.
- **L-V04** (`docs/LESSONS/verification.md:73-84`): khẳng định fail-closed (kill-switch tắt ⇒ không WS; vượt trần ⇒ từ chối) phải kèm test dương tính.
- **L-G02** (`docs/LESSONS/build-gates.md:19-33`): nhất quán nhãn `CHƯA XÁC MINH`/`CHƯA CHẠY` xuyên suốt.
- **L-M05** (`docs/LESSONS/multi-agent-2.md:6-19`): không bỏ bước test DB thật trên Docker/VPS.
- **L-M07** (`docs/LESSONS/multi-agent-2.md:34-46`): gate drift trên worktree ⇒ đo lại đủ 3 lần + ghi nguyên nhân.
- **L-M08** (`docs/LESSONS/multi-agent-2.md:48-61`): đọc runbook VPS §12 trước mọi thí nghiệm; dọn sạch container/DB/worktree tạm.
- **L-V01 control + L-V04 dương tính** bắt buộc cho AC1/AC4/AC7.

---

## 3. Scope / Non-goals / Claim

**SCOPE (file chạm dự kiến, claim CAS phải liệt đúng trước B5):**

- `packages/core/backend/src/market_data/dnse_ws_stream.py` (MỚI) — service long-running + leader lock + reconnect + stream publish.
- `packages/core/backend/src/market_data/management/commands/run_dnse_ws_stream.py` (MỚI) — entrypoint management command.
- `packages/core/backend/src/market_data/tests/test_dnse_ws_stream_*.py` (MỚI).
- `packages/core/backend/src/vninvest_core/settings.py` — env `DNSE_WS_ENABLED`, `DNSE_WS_RECONNECT_BEFORE_HOURS`, `DNSE_WS_STREAM_MAXLEN`, `DNSE_WS_LEADER_LOCK_TTL`.
- `docker-compose.{dev,staging,prod}.yml` — `core-worker-realtime-stream` command/env (chỉ env mới; không đổi image).
- `docs/PLAN_DNSE_WS_REALTIME_0121.md` (file này).
- Evidence `docs/evidence/dnse-ws-realtime-0121/` (B6+).

**Non-goals (KHÔNG làm trong slice này):**

- Depth chart UI (S7) — S3 chỉ chuẩn bị dữ liệu `top_price` trong Redis `vninvest:depth:{symbol}` nếu nằm trong stream.
- Không đổi routing S4 (bảng `DOMAIN_PROVIDER_ROUTING`).
- Không mua quota / không thay đổi budget S1.
- Không tắt REST warm/prefetch (rollback target giữ nguyên).
- Không sửa `vnbroker` source (đã sửa ở S0/S5a scope repo vnbroker; S3 chỉ **tiêu thụ** lib đã cài 3.11.0). Nếu probe phát hiện bug mới ở `websocket.py`/`http_client.py`, mở ticket riêng, không vá trong S3.

**Claim CAS:** mở trước dòng code đầu tiên (`claim:new -- --slice DNSE-WS-REALTIME-0121 --agent ... --files "packages/core/backend/src/market_data/dnse_ws_stream.py,packages/core/backend/src/market_data/management/commands/run_dnse_ws_stream.py,packages/core/backend/src/market_data/tests/test_dnse_ws_stream*.py,packages/core/backend/src/vninvest_core/settings.py,docker-compose.*.yml" --worktree`). Shared-file deny list (`AGENTS.md`, `AUDIT_LEDGER.md`, `plans/**`, budget, `package.json`, `VNInvestCharts.tsx`) → chỉ coordinator chạm; worker không chạm.

---

## 4. Baseline & đo lường (B1)

- Baseline gates trước B6: `type-check`, `audit:fat-files`, `npm test` không áp dụng (repo Python). Dùng:
  - `cd packages/core/backend && python manage.py test market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_provider_metrics --noinput` (baseline RED/GREEN).
  - `redis-cli -n 3 --scan --pattern 'core:1:metrics:provider:*'` baseline count.
- Baseline commit sha khóa: `6e50e489c` (claim) + commit plan này. Mọi so sánh AC10 dùng sha này.
- `CHƯA ĐO`/`CHƯA CHẠY` phải ghi kèm lệnh tái hiện (L-G02). Không suy diễn PASS.

---

## 5. Quyết định thiết kế (chốt tại plan, auditor verify)

### 5.1 WS client: dùng `vnbroker` 3.11.0 (không tự viết)

- **Nguồn đã đọc:** container `vninvest-core-api` (VPS staging) `docker exec ... python -c 'import vnbroker; print(vnbroker.__version__)'` → `3.11.0`; file `/usr/local/lib/python3.13/site-packages/vnbroker/connector/dnse/websocket.py`.
- **Có websocket client:** `DNSEWebSocketClient` trong `connector/dnse/websocket.py`:
  - endpoint `wss://ws-openapi.dnse.com.vn/v1/stream`
  - auth in-band `{"action":"auth",...}` HMAC-SHA256, nonce unix µs, timestamp ±5 phút
  - `PONG_DEADLINE_SECONDS = 60.0` (server ping 3 phút, phải pong trong 60s)
  - `CLIENT_PING_INTERVAL_SECONDS = 25.0` proactive
  - `AUTH_TIMEOUT_SECONDS = 30.0`
  - `connection_expired` sau 8h → reconnect
  - `rate_limit` từ `auth_success` có `subscriptions_max` (property `rate_limit()`)
  - `subscribe(channels, symbols)` validate và raise nếu `len(wire) > subscriptions_max`
  - `_maybe_reconnect()` + `_reconnect()` backoff `2^(n-1)` capped 60s, replay subscriptions, max 5 attempts
  - `_dispatch_data` phân loại theo `T` field
- **Quyết định:** S3 **tiêu thụ** `DNSEWebSocketClient`, không tự viết client. Lý do: đã có auth/heartbeat/reconnect/subscription validation đúng protocol; tự viết lại = rủi ro nonce/timestamp/pong deadline (đã từng sai ở phiên bản cũ theo doc). Rủi ro còn lại: max 5 reconnect attempts của lib (nếu hết sẽ dừng) → S3 phải wrap bằng supervisor loop restart toàn bộ client khi `_reconnect` trả False / max attempts; không patch lib.
- **Rủi ro heartbeat deadline:** lib gửi pong trong `_handle_message` khi nhận `action=="ping"` (đồng bộ trong reader loop) → nếu handler data blocking sẽ trễ pong. S3 phải để `on_message` callback non-blocking (enqueue vào queue/Redis) và không await I/O nặng trong callback.
- **`qtty` vs `quantity`:** server gửi `bid[].qtty`/`offer[].qtty` (F4). S3 lưu raw field `qtty` nguyên + chuẩn hoá tối thiểu `quantity` alias? **Quyết định:** giữ nguyên trường DNSE thô (`qtty`) trong stream payload; thêm field `quantity` chỉ khi consumer S7 cần (defer sang S7). S3 không đổi tên để tránh mất thông tin. Ghi rõ trong schema §8.

### 5.2 Service độc lập + singleton leader lock

- **Pattern:** reuse container `core-worker-realtime-stream` (celery worker image) nhưng chạy management command `run_dnse_ws_stream` (long-running, không Celery task). Compose `command: ["run_dnse_ws_stream"]` thay cho `["worker"]`. Container vẫn cùng image/env.
- **Leader lock trên Redis:** key `dnse:ws:leader` (Redis db theo `REDIS_URL`, default db3 theo compose), value = `{hostname}:{pid}:{uuid}`, TTL `DNSE_WS_LEADER_LOCK_TTL` (default 30s), renew mỗi 10s. Dùng `SET key value NX EX ttl` (atomic). Instance thứ hai:
  - acquire fail → log `DNSE_WS_LEADER_NOT_ACQUIRED instance=... holder=...`, sleep 15s, retry; không connect WS.
  - Nếu holder mất heartbeat > TTL → lock expire → instance khác acquire.
- **Test AC1:** chạy 2 process cùng env trên VPS tạm (hoặc unit test với fake Redis) → chỉ 1 giữ WS; instance kia idle/log rõ. Evidence ghi PID + log.

### 5.3 Quản trị trần subscriptions

- **Trần đã biết:** docs `subscriptions_max` mâu thuẫn 100 (live) vs 200 (docs). Lib raise nếu `len(wire) > limit` từ `auth_success.rate_limit`. **Quyết định chốt:** `subscriptions_per_connection = min(limit_live, 200)` với `limit_live` lấy từ `ws.rate_limit()` sau auth; nếu không có thì fail-closed dùng 100 (bảo thủ). Universe ~1.9k mã × (tick + top_price) = ~3.8k streams. Với trần 100/connection ⇒ tối thiểu 38 connection, nhưng trần user 10 connection ⇒ **không thể subscribe toàn bộ universe trên 1 account**.
- **Phân mảnh theo tier ưu tiên:** chỉ subscribe tập **hot** (top N theo volume/whale) trong phiên; phần còn lại đi REST warm/prefetch (S6 đã cắt). N mặc định `DNSE_WS_HOT_SYMBOLS` (default 100 symbols × 2 channels = 200 streams ⇒ 2 connection). Nếu trần live=100 thì 1 connection cho 50 symbol×2. Config `DNSE_WS_MAX_SYMBOLS_PER_CONN = floor(subscriptions_per_connection / channels_per_symbol)` (default channels_per_symbol=2: tick + top_price). Vượt ⇒ mở connection mới; đạt 10 conn/user ⇒ từ chối thêm + log `DNSE_WS_CONN_LIMIT_REACHED`, không tràn.
- **Scope kênh:** S3 subscribe `tick` + `top_price` (board G1 mặc định, G4 lô lẻ nếu config). `tick_extra`, `ohlc`, `foreign`, `market_index` **defer** sang S9/S10 (ghi CHƯA XÁC MINH). Lý do: giảm rủi ro trần; tick+top_price là giá trị cốt lõi cho Whale/CVD/Depth.
- **Board:** default `G1` (HOSE). HNX/UPCOM top_price 10 mức; HOSE 3 mức. Board list config `DNSE_WS_BOARDS=G1` (mặc định), mở rộng qua env.

### 5.4 Heartbeat / reconnect

- Lib đã ping proactive 25s và pong trong 60s. S3 supervisor:
  - Theo dõi `last_message_at`; nếu > 180s không có bất kỳ frame (data/control) ⇒ coi chết ⇒ disconnect + reconnect.
  - Proactive reconnect trước 8h: đặt timer `DNSE_WS_RECONNECT_BEFORE_HOURS` default 7.5h; khi đạt ⇒ graceful disconnect → reconnect (lib `_reconnect` replay subs).
  - Reconnect backoff: dùng lib (1,2,4,...60s, max 5). Nếu hết 5 lần ⇒ supervisor sleep 60s rồi tạo client mới (reset attempts) và thử lại; log `DNSE_WS_RECONNECT_EXHAUSTED`.
  - Resubscribe: lib replay `_subscriptions` tự động. S3 lưu danh sách desired subs trong memory + Redis (key `dnse:ws:desired_subs`) để audit; sau reconnect verify count = desired.
- **Test AC5:** mốc rút ngắn qua config `DNSE_WS_RECONNECT_BEFORE_HOURS=0.001` (hoặc mock clock) → reconnect + resubscribe đủ mã; evidence log.

### 5.5 Fanout Redis Streams

- **Tên stream:** `vninvest:ticks:{symbol}` (tái dùng format `vnbroker_adapter.py:263-283`), `vninvest:depth:{symbol}` (top_price → Hash/String TTL 300s). Không dùng Pub/Sub cho tick.
- **Consumer:** XREAD trực tiếp (không consumer group bắt buộc) cho materializer/SessionFacts/whale; consumer group `dnse-ws-consumers` tạo nếu consumer cần ack (defer). Idempotency phía consumer: dedupe theo `(symbol, timestamp, price, volume)` hoặc stream ID; consumer phải xử lý duplicate.
- **Retention/trim:** `XADD ... MAXLEN ~` default 500 (tick) / 200 (depth history nếu cần); approximate trim để tiết kiệm. Config `DNSE_WS_STREAM_MAXLEN_TICKS=500`, `DNSE_WS_STREAM_MAXLEN_DEPTH=1`.
- **Payload shape (tick):** giữ nguyên trường DNSE thô + chuẩn hoá tối thiểu:
  ```
  {
    "symbol": "VNM",
    "ts": "<iso8601 utc>",
    "price": "12345",
    "volume": "100",
    "side": "buy|sell|...",
    "match_type": "...",
    "source": "dnse_ws",
    "raw": "<json string of original DNSE message>"
  }
  ```
  Không drop field nào của DNSE message; `raw` là JSON dump đã loại secret (message không chứa secret nên OK, nhưng kiểm scrub).
- **top_price/depth:** `HSET vninvest:depth:{symbol} bid1_price ... bid1_qtty ... ask1_...` + `EXPIRE 300`; lưu `updated_at`. Không TTL reset trên mỗi tick? Có, refresh TTL 300s.
- **Idempotency:** stream ID do Redis sinh; consumer dùng `XREAD` với `last_id` lưu per-consumer. Duplicate tick do reconnect/replay ⇒ consumer dedupe theo `(symbol, ts, price, volume)`.

### 5.6 Gap catch-up

- Khi mất kết nối > `DNSE_WS_GAP_THRESHOLD_SECONDS` (default 60s) hoặc reconnect thành công sau gap:
  - Với mỗi symbol đã subscribe, gọi REST tape qua `vnbroker_adapter.fetch_intraday_tape_history` / `_fetch_dnse_realtime_frame` trong budget S1 (priority `catchup` hoặc `realtime`? Dùng `priority='catchup'` nếu S1 có; nếu chưa có enum thì `realtime`) + circuit S2 (`intraday` domain) + routing S4 (`intraday_tape_history` chain DNSE only).
  - Không gọi provider vòng ngoài các cổng: bắt buộc đi qua `acquire_provider_budget` + circuit check + routing chain.
  - Giới hạn: tối đa `DNSE_WS_GAP_CATCHUP_MAX_SYMBOLS` mỗi chu kỳ, chia lô; nếu budget hết ⇒ ghi `DNSE_WS_GAP_CATCHUP_DEFERRED` và thử chu kỳ sau.
  - Idempotency: REST tape đã có presence check (`tasks.py:2705-2759`) ⇒ không duplicate.

### 5.7 Observability

- Metrics keys theo pattern `core:1:metrics` (Redis db3): dùng prefix `core:1:metrics:dnse_ws:*`:
  - `core:1:metrics:dnse_ws:connections` (gauge int)
  - `core:1:metrics:dnse_ws:subscriptions` (gauge int)
  - `core:1:metrics:dnse_ws:last_tick_age_seconds:{symbol}` (gauge, sample top symbols)
  - `core:1:metrics:dnse_ws:reconnects_total` (counter)
  - `core:1:metrics:dnse_ws:leader` (string holder)
  - `core:1:metrics:dnse_ws:gap_catchup_pending` (gauge)
- Heartbeat service: ghi `core:1:metrics:dnse_ws:heartbeat` timestamp (unix) mỗi 30s; SOC/monitoring đọc.
- Log: không secret (tuân thủ resolver S5a: không log api_key/api_secret/nonce/signature). Log scrub grep test AC8.

### 5.8 Kill-switch & rollback

- Env `DNSE_WS_ENABLED` (default `false` trong staging/prod cho đến khi B9 pass; default `true` chỉ khi test explicit).
- Tắt ⇒ service không connect WS, không acquire leader lock (hoặc acquire nhưng idle), REST warm/prefetch chạy như cũ (S6 flags giữ nguyên). Bật lại ⇒ nối lại, resubscribe desired subs.
- Rollback: set `DNSE_WS_ENABLED=false` + redeploy service; không revert code. AC7 đo được.

---

## 6. CHƯA XÁC MINH / cần đo (ngoài phiên, thứ Hai 2026-12-21)

Phần sau **KHÔNG** được coi là đã đo; plan tách rõ:

1. **subscriptions_max thực tế** (100 vs 200) — đo trong giờ qua `ws.rate_limit()` sau auth (AC2). Nếu live báo 100 ⇒ dùng 100; nếu 200 ⇒ cập nhật `DNSE_WS_MAX_SYMBOLS_PER_CONN` và evidence.
2. **Schema live tick/top_price** — field name `qtty` vs `quantity`, timestamp field, side values. Plan giữ raw + alias defer. AC3 payload mẫu scrub.
3. **Quota theo key/account** — header X-RateLimit-* trên WS (auth_success) và REST. S0 đã ghi `CHƯA XÁC MINH`.
4. **Reconnect ≤8h** — chỉ có thể đo soak test trong phiên/dài; AC5 dùng mốc rút ngắn (config) + unit test; soak 8h là `CHƯA CHẠY` kèm lịch đo.
5. **Tick thật vào stream** — ngoài phiên không có tick ⇒ AC3 ghi `CHƯA CHẠY` + lệnh; đo thứ Hai.
6. **Gap catch-up hiệu quả** — AC6 dùng mock WS server / fake transport; đo thật thứ Hai nếu có ngắt.
7. **channels_per_symbol thực tế** — mặc định 2 (tick+top_price); nếu top_price board G4 cần thêm board segment ⇒ có thể là 4 (G1+G4). Defer.

---

## 7. Kiến trúc & luồng dữ liệu

```
DNSE WS (wss://ws-openapi.dnse.com.vn/v1/stream)
   │ auth (system cred purpose=realtime via S5a)
   │ subscribe tick/top_price (hot symbols)
   ▼
DNSEWebSocketClient (vnbroker 3.11.0)
   │ on_message (non-blocking) → enqueue
   ▼
DNSE WS Service (single leader)
   ├── Redis Streams: XADD vninvest:ticks:{symbol} (MAXLEN ~500)
   ├── Redis Hash: HSET vninvest:depth:{symbol} (TTL 300s)
   ├── metrics keys core:1:metrics:dnse_ws:*
   └── gap detector → REST catch-up (budget S1 + circuit S2 + routing S4)
```

Consumers (materializer, SessionFacts, whale) đọc từ Redis Streams/Hash; không gọi REST cho realtime.

---

## 8. AC bắt buộc (mỗi AC có lệnh tái hiện)

- **AC1 Leader lock:** 2 instance cùng env → chỉ 1 giữ WS.
  Lệnh: trên VPS tạm chạy 2 process `python manage.py run_dnse_ws_stream` với cùng `REDIS_URL` và `DNSE_WS_ENABLED=true`; kiểm `redis-cli GET dnse:ws:leader` + log `DNSE_WS_LEADER_ACQUIRED`/`DNSE_WS_LEADER_NOT_ACQUIRED`. Unit test với fake Redis cũng được.
  Pass: đúng 1 acquire; instance thứ hai log idle, không connect.

- **AC2 Connect + subscribe:** tập mẫu (size theo trần) nhận ack/heartbeat đúng docs.
  Lệnh: `DNSE_WS_ENABLED=true DNSE_WS_HOT_SYMBOLS=VNM,VCB,HPG python manage.py run_dnse_ws_stream` chạy 60s; log `auth_success rate_limit={...}` + `Subscribed to ...`; `redis-cli GET core:1:metrics:dnse_ws:heartbeat`.
  Pass: auth_success có `subscriptions_max`; subscribed ack; heartbeat trong 180s. Ngoài phiên: tick thật `CHƯA CHẠY` (ghi rõ).

- **AC3 Tick/top_price vào stream đúng shape:**
  Lệnh (trong phiên): `redis-cli -n 3 XREVRANGE vninvest:ticks:VNM + - COUNT 1` + `HGETALL vninvest:depth:VNM`; payload mẫu scrub secret lưu `docs/evidence/dnse-ws-realtime-0121/samples/tick.sample.json`.
  Pass: fields theo §5.5; không secret. Ngoài phiên: `CHƯA CHẠY` + lệnh trên.

- **AC4 Trần subscriptions:** đếm subs ≤ trần; thêm mã vượt trần ⇒ connection mới hoặc từ chối có log, không tràn.
  Lệnh: unit test `test_subscription_cap_splits_connections` + `test_subscription_cap_rejects_over_user_limit`; log `DNSE_WS_CONN_LIMIT_REACHED`.
  Pass: 0 case tràn; tổng subs ≤ `min(limit_live,200)` × connections; connections ≤ 10.

- **AC5 Reconnect:** tự reconnect khi server đóng <8h + resubscribe đủ mã.
  Lệnh: config `DNSE_WS_RECONNECT_BEFORE_HOURS=0.001` (hoặc mock) + log `reconnect succeeded, replayed N`; unit test với fake transport.
  Pass: reconnect thành công; subs count sau = trước.

- **AC6 Gap catch-up:** mô phỏng ngắt giữa phiên ⇒ dữ liệu thiếu bù qua REST trong budget/circuit.
  Lệnh: test tích hợp với fake WS server (tắt sau 30s) + mock REST; assert `acquire_provider_budget` called với domain `intraday`/`intraday_tape_history`, circuit check gọi, routing chain DNSE.
  Pass: 0 gap không bù (trong mock); budget/circuit được gọi. Tầng mock: fake transport ở service layer, REST qua adapter mock.

- **AC7 Kill-switch:** tắt ⇒ không connect WS, REST chạy như cũ; bật lại ⇒ nối lại.
  Lệnh: `DNSE_WS_ENABLED=false` chạy service 60s → log `DNSE_WS_DISABLED`, `redis-cli GET dnse:ws:leader` rỗng/`null`; `DNSE_WS_ENABLED=true` → leader acquire + auth.
  Pass: không WS connection khi false; có khi true.

- **AC8 Không rò secret:** grep test.
  Lệnh: `git diff --cached -- ... | grep -Ei '(api[_-]?key|api[_-]?secret|secret|token|authorization|bearer|password|nonce|signature)'` phải rỗng (ngoại trừ tên env/allowlist docs); unit test scan log output.

- **AC9 Observability keys:** tồn tại + đúng shape sau chạy (Redis db3).
  Lệnh: `redis-cli -n 3 --scan --pattern 'core:1:metrics:dnse_ws:*'` + `GET`/`HGETALL`.
  Pass: connections, subscriptions, heartbeat, reconnects_total, leader tồn tại.

- **AC10 Regression:** realtime/prefetch/stream paths không đỏ mới so baseline `6e50e489c`.
  Lệnh: `python manage.py test market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_provider_metrics market_data.tests.test_realtime_prefetch --noinput`.
  Pass: không test mới đỏ (ngoài pre-existing đã ghi).

- **AC11 Post-deploy (B9):** service lên staging, leader duy nhất, streams nhận tick trong phiên kế tiếp hoặc `CHƯA CHẠY` + lịch đo.
  Lệnh: deploy staging theo runbook; `docker ps` + `redis-cli ...` + log.
  Pass hoặc `CHƯA CHẠY` có lịch (thứ Hai 2026-12-21 09:00 ICT).

---

## 9. Test matrix (B6)

- Unit: leader lock acquire/renew/expire (fake Redis).
- Unit: subscription cap split + reject over user limit.
- Unit: reconnect resubscribe count.
- Unit: kill-switch no-connect.
- Unit: secret scrub in log.
- Integration (VPS): AC1, AC2, AC3, AC9 với service thật; AC6 với fake transport.
- Regression: danh sách test §AC10.

---

## 10. Rủi ro & giảm thiểu

1. **Trần 10 conn/user vs universe 1.9k** → chỉ hot subset qua WS; phần còn lại REST warm (S6). Ghi rõ trong plan; không over-subscribe.
2. **Lib max 5 reconnect** → supervisor reset client; log rõ.
3. **Callback blocking làm trễ pong** → on_message non-blocking (enqueue), test latency.
4. **Secret leak qua `raw` payload** → message không chứa secret; scrub grep test.
5. **Redis Streams memory** → MAXLEN approximate + trim; monitor.
6. **Leader lock split-brain khi Redis down** → fail-closed: không acquire ⇒ service idle; không WS.
7. **Ngoài phiên không có tick** → AC3/AC11 ghi `CHƯA CHẠY` + lịch; không giả định schema.

---

## 11. Post-deploy B9 (tóm tắt)

- Deploy staging theo `deploy/CHARTS-TEST.md` runbook (đọc §12 trước).
- Xác minh từ ngoài: `health.json` commit = release sha.
- Dọn container/DB/worktree tạm (L-M08).
- Ghi evidence `docs/evidence/dnse-ws-realtime-0121/` (gates.md, samples, B3/B8 verdict).

---

## 12. Commit

```
docs(plan): DNSE-WS-REALTIME-0121 - S3 DNSE WS realtime qua Redis Streams
```

Chỉ file `docs/PLAN_DNSE_WS_REALTIME_0121.md` trong commit này. Không push. Normalize EOL nếu lệch (`.gitattributes`).

---

## 13. Ghi chú planner

- Plan này chưa code; auditor B3 verify citation `file:line` và quyết định thiết kế.
- Mọi số đo live WS (subscriptions_max, schema tick, quota) là `CHƯA XÁC MINH` cho đến probe thứ Hai 2026-12-21; plan đã tách phần đo được ngay vs defer.
- Identity coordinator chưa re-check từ system-reported; auditor phải re-check trước dispatch (L-M02).
