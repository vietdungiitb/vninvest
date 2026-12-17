# PLAN: CIRCUIT-V2-0120 — S2 Circuit Breaker v2 (Redis) (DNSE-primary) — Revision B3 vong 1

> Slice ID: `CIRCUIT-V2-0120` · Branch: `feat/circuit-v2-0120` · Claim: `CIRCUIT-V2-0120` (CAS in-progress, heartbeat đầu phiên).
> Tác giả plan: planner Tier-E `opencode-go/beam-contributor#max`. Chỉ planning, **KHÔNG sửa source**.
> Bối cảnh: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` rev2 §7.3; Binding Directive mục 5 dòng S2; predecessor `docs/PLAN_PROVIDER_BUDGET_0120.md` (S1); B3 objections `docs/evidence/circuit-v2-0120/B3-subq.md`, `B3-iceman.md`.
> Mục tiêu: state circuit trên Redis theo `(provider,domain)`, phân loại lỗi theo exception thật của vnbroker 3.11.0, HALF_OPEN single-probe atomic có token/TTL an toàn, ghi DB chỉ transition/flush, read-through từ DB khi key miss, wire intraday realtime + DNSE backfill (system+user), bất biến empty ở mọi call site, backoff, tương thích ngược, kill-switch legacy, console aggregate. **Không làm** WS (S3), routing (S4), budget (đã xong S1), beat task mới.

## 0. Phạm vi & bằng chứng đã tự mở đọc

**Bằng chứng (HEAD đầu phiên `6bdc7398c`, worktree sạch):**

| # | Claim | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | `record_provider_success/failure`, `is_circuit_open` | `packages/core/backend/src/market_data/vnbroker_provider_health.py:122-206` | khớp — DB-only, consecutive_failures, cooldown |
| 2 | warm per-(symbol,provider) circuit helpers | `vnbroker_provider_health.py:307-330` | khớp |
| 3 | `_fetch_intraday_frame` (empty không record failure) | `vnbroker_adapter.py:304-364` | khớp — empty 344-349 |
| 4 | adapter call sites record_provider_* | `vnbroker_adapter.py:190,633,661,664,694,806-894,983-1062` | khớp health; company/financials chỉ `record_provider_call` metrics (1579-1731) — S2 thêm health call |
| 5 | `backfill_intraday_tick_system` | `data_ingest/tasks.py:2666-2827` | khớp — gọi fetch_intraday_tape_history; chưa ghi health provider-level |
| 6 | `backfill_intraday_tick_user` | `data_ingest/tasks.py:2848-2900` | khớp — caller thứ 2 phải wire |
| 7 | fetch_intraday_tape_history | `vnbroker_adapter.py:1348-1565` | khớp — nuốt exception 1553-1565, budget 1363/1433 |
| 8 | VnbrokerProviderHealth model | `market_data/models.py:592-646` | khớp — provider unique, circuit_state, cooldown via opened_at |
| 9 | CACHES Redis db1, KEY_PREFIX core, VERSION | `vninvest_core/settings.py:483,504-511` | khớp — prefix thật `core:1` |
| 10 | TESTING → LocMem | `vninvest_core/settings.py:22-28,523-535` | khớp |
| 11 | prefix helper S1 | `market_data/provider_budget.py:149-164` | khớp — `_key_prefix()`, env `PROVIDER_BUDGET_KEY_PREFIX` |
| 12 | is_circuit_open side-effect | `vnbroker_provider_health.py:203-206` | khớp |
| 13 | get_soc_vnbroker_config | `vnbroker_provider_health.py:63-85` | khớp |
| 14 | vnbroker exceptions thật | `D:\Mujoco Projects\vnbroker\vnbroker\core\exceptions.py:292-392`, `vnbroker/common/data.py:433`, `vnbroker/connector/dnse/core/errors.py:23-65` | khớp — mapping bên dưới |

**SCOPE (file sẽ chạm trong B6):** `market_data/vnbroker_provider_health.py`, `market_data/vnbroker_adapter.py`, `data_ingest/tasks.py`, `market_data/models.py` (không đổi schema; chỉ reconcile), `market_data/tests/test_circuit_v2.py` (mới), `market_data/tests/test_vnbroker_provider_health.py` (cập nhật), `market_data/tests/test_vnbroker_adapter_circuit_fallback.py` (cập nhật).
**LIMIT:** tối đa 3 vòng B6/B8; lỗi hạ tầng (rate-limit/model unavailable) không tính.

**Non-goals (KHÔNG làm trong S2):** WS subscriber (S3), routing dict (S4), budget (đã xong S1), credential (S5a), beat task mới, company feature scope mở rộng (chỉ thêm health wiring tối thiểu), không sửa engine/widget.

## 1. Mục tiêu + AC (Given/When/Then)

- **AC1 (classify theo exception thật):** Given `vnbroker.RateLimitError`, `ProviderAuthError(http_status=401/403)`, `vnbroker.TimeoutError`, `EmptyProviderResult`, `DNSEAuthError(status_code=401/403)`, `DNSERateLimitError`, `ConnectionError`, When `classify_provider_error(exc)` được gọi, Then trả đúng `rate_limited|quota_exhausted|auth|timeout|empty|transport`; test dương/âm cho từng class thật (L-V04), không dựa message heuristic làm primary.
- **AC2 (state machine Redis):** Given Redis thật DB riêng, threshold=2, When 2 failure liên tiếp → state OPEN; sau cooldown → HALF_OPEN; chỉ 1 trong N thread (N≥10) acquire probe token; probe success → CLOSED failures=0; probe fail → OPEN với cooldown tăng.
- **AC3 (DB write chỉ transition/flush):** Given patch `VnbrokerProviderHealth.save` tại repository layer, When 50 record success trong CLOSED trong <60s → `save` 0 lần; transition CLOSED→OPEN → `save` đúng 1 lần; flush ≥60s → `save` đúng 1 lần; control dương tính: force flush → save=1.
- **AC4 (wiring intraday + backfill):** Given patch record/is_circuit_open, When `_fetch_intraday_frame('VNM')` (success/empty/exception) và `backfill_intraday_tick_system`/`backfill_intraday_tick_user` (circuit open → skip; adapter chạy → record), Then record đúng provider/domain; empty intraday không gọi failure; circuit open chặn adapter call.
- **AC5 (empty bất biến mọi call site):** Given state CLOSED failures=0, When outcome `empty` tại 5 site (`vnbroker_adapter.py:344-349`, `:661`, `:891`, `:1005`, `vnbroker_provider_health.py:369`), Then failures=0, state CLOSED, cooldown không đổi, không mở circuit; metric vẫn ghi `empty`.
- **AC6 (backoff):** Given mở circuit lần 1 cooldown base C, When mở lại liên tiếp (open_count=2,3) → cooldown = min(C*2^(n-1), MAX); When có success sau đó → open_count=0, cooldown base.
- **AC7 (Redis lỗi → fallback DB degraded):** Given Redis client raise, When record/is_circuit_open, Then không raise; state/DB cập nhật legacy DB-only; log `CIRCUIT_REDIS_FALLBACK` (throttled); domain collapse được ghi rõ.
- **AC8 (regression + test matrix):** Toàn bộ suite `market_data` + `data_ingest` + `service_ops` pass trên VPS Postgres; bảng test cũ bị ảnh hưởng và cách cập nhật được ghi trong §4; baseline pre-existing ghi sha + tên test.
- **AC9 (kill-switch legacy semantics):** Given `PROVIDER_CIRCUIT_V2_ENABLED=false` (hoặc alias `CIRCUIT_V2_REDIS_ENABLED=false`), When record/is_circuit_open, Then đi legacy DB path y hệt code cũ (không no-op tắt circuit); TESTING default legacy trừ khi env set tường minh true. Compat tests hiện có vẫn pass.
- **AC10 (migrate/read-through không burst KBS):** Given deploy với Redis sống nhưng key miss và DB row KBS đang OPEN/HALF_OPEN (cooldown chưa hết), When code chạy, Then đọc-through/seed Redis từ DB row (state+cooldown_until) và không burst KBS; test seed từ DB row.
- **AC11 (console aggregate shape):** Given Redis state per-domain, When `get_circuit_snapshot()`/`build_provider_health_payload()`, Then shape FE cũ giữ nguyên + aggregate rule (open nếu bất kỳ domain open; failures=max; kèm `domains` detail); read-only, không side effect DB.
- **AC12 (post-deploy):** Verify Redis key thật `core:1:circuit:*`, payload console đúng shape, KBS circuit open khi KBS chết, không burst sau deploy; ghi `CHƯA CHẠY` nếu chưa deploy.
- **AC13 (probe reap/TTL):** Given probe TTL 90s, When probe crash/TTL hết → key tự hết; worker khác acquire lại; DEL probe khi record outcome; state hash persistent (không expire).
- **AC14 (domain isolation/normalize):** Given fail ở domain A, When kiểm domain B, Then B không mở; provider key normalized lowercase trước khi tạo key; domain canonical + mapping budget/metrics rõ.

## 2. Kiến trúc & API contract

### 2.1 Key & prefix

- Dùng cùng helper/logic với S1: `_key_prefix()` (`market_data/provider_budget.py:149-164`), env `PROVIDER_BUDGET_KEY_PREFIX`; default derive từ `settings.CACHES['default']` KEY_PREFIX=`core`, VERSION=`1` ⇒ `core:1`.
- Không tạo `_cache_key_prefix()` mới; nếu cần hàm riêng, phải gọi `_key_prefix()` hoặc copy y hệt logic và test prefix thật.
- State key vật lý: `{prefix}:circuit:{provider_lower}:{domain}` (logical `circuit:{provider}:{domain}`).
- Probe key vật lý: `{prefix}:circuit:probe:{provider_lower}:{domain}`.
- Post-deploy verify: `redis-cli --scan --pattern 'core:1:circuit:*'`.

### 2.2 Domain canonical + mapping

| Circuit domain | Caller | Budget/metrics mapping |
|---|---|---|
| `realtime` | `_fetch_intraday_frame` | budget `intraday`, metrics `intraday` |
| `intraday_history` | backfill system/user | budget `intraday_tape_history`, metrics `intraday_tape_history` |
| `daily` | `fetch_daily_history` | budget `daily` |
| `price_board` | `fetch_price_board_snapshots_batch` | budget `price_board` |
| `realtime_price` | `fetch_realtime_price` | budget `realtime_price` |
| `company` | `fetch_company_info` | budget `company` |
| `financials` | `fetch_company_financials` | budget `financials` |

`domain=None/''` ⇒ `default`. Mapping được ghi trong code comment để tránh nhầm.

### 2.3 Phân loại lỗi (theo exception thật)

Import lazy, `isinstance` là primary; heuristic message chỉ fallback cuối.

| Exception thật | Điều kiện | Class |
|---|---|---|
| `vnbroker.common.data.EmptyProviderResult` | luôn | `empty` |
| `vnbroker.core.exceptions.RateLimitError` | luôn | `rate_limited` |
| `vnbroker.connector.dnse.core.errors.DNSERateLimitError` | luôn | `rate_limited` |
| `vnbroker.core.exceptions.ProviderAuthError` | `http_status == 401` | `auth` |
| `vnbroker.core.exceptions.ProviderAuthError` | `http_status == 403` và không có marker quota/OA-401 | `auth` |
| `vnbroker.core.exceptions.ProviderAuthError` | message chứa `quota`/`OA-401`/`daily limit` | `quota_exhausted` |
| `vnbroker.connector.dnse.core.errors.DNSEAuthError` | `status_code == 401` | `auth` |
| `vnbroker.connector.dnse.core.errors.DNSEAuthError` | `status_code == 403` + marker quota/OA-401 | `quota_exhausted` |
| `vnbroker.connector.dnse.core.errors.DNSEAuthError` | `status_code == 403` không marker | `auth` |
| `vnbroker.core.exceptions.TimeoutError` | luôn | `timeout` |
| `socket.timeout`, `requests.exceptions.Timeout`, `TimeoutError` builtin | luôn | `timeout` |
| `ConnectionError`, `requests.exceptions.ConnectionError`, DNS/SSL | luôn | `transport` |
| `DNSETransportError`, `DNSEServerError`, `DNSEBaseError` status≥500 | luôn | `transport` |
| `DNSEValidationError` | luôn | `transport` (hoặc `empty` nếu payload rỗng) |
| HTTP status 429 | nếu exception có status | `rate_limited` |
| HTTP status 403 + marker quota/OA-401 | nếu exception có status | `quota_exhausted` |
| HTTP status 403 không marker | nếu exception có status | `auth` |
| HTTP status 401 | nếu exception có status | `auth` |
| frame rỗng/None/empty DataFrame | caller truyền `empty=True` | `empty` |
| còn lại | fallback | `transport` |

Heuristic message chỉ dùng khi không có class/status.

### 2.4 State machine (Redis hash) — đầy đủ transition

Hash fields:
- `state`: `closed|open|half_open`
- `failures`: consecutive failures (int)
- `opened_at`: epoch float (0 nếu none)
- `cooldown_until`: epoch float
- `cooldown_seconds`: int
- `open_count`: int
- `last_error_class`: str
- `last_error`: str (≤500)
- `probe_token`: str (uuid probe owner, rỗng nếu none)
- `total_requests`, `failed_requests`, `rate_limited_requests`: int
- `last_success_at`, `last_check_at`, `last_db_flush_at`: epoch float

Transition (Lua idempotent, serialize):

| Current state | Outcome | Kết quả |
|---|---|---|
| closed | success | failures=0; open_count=0; cooldown=base; state closed; total++ |
| closed | failure (class != empty) | failures +=1; total++; failed++ (rate_limited++ nếu class rate_limited); nếu failures ≥ threshold ⇒ open (transition), opened_at=now, open_count +=1, cooldown=min(MAX, base*2^(open_count-1)), cooldown_until=now+cooldown, probe_token='' |
| closed | empty | total++; không đổi failures/state/cooldown; metric empty |
| open | success (non-probe) | total++; state remains open; không đóng mạch |
| open | failure | total++; failed++; state remains open; không tăng failures/open_count/cooldown |
| open | empty | total++; state remains open |
| open + cooldown hết | (is_circuit_open) | half_open (transition), probe_token='' |
| half_open | success với probe_token khớp | close (transition), failures=0, open_count=0, cooldown=base, probe_token='' |
| half_open | failure với probe_token khớp | open (transition), open_count +=1, cooldown escalate, cooldown_until=now+cooldown, probe_token='' |
| half_open | success/failure non-probe | chỉ counters; state remains half_open |
| half_open | empty | chỉ counters/metric; state remains half_open |

`empty` không bao giờ tăng failure hoặc mở circuit.

### 2.5 HALF_OPEN atomic single-probe

- `is_circuit_open(provider, domain=None, *, allow_probe=True, probe_token_out=None) -> bool`:
  - kill-switch off ⇒ legacy path (§2.9).
  - Redis unavailable ⇒ fallback DB.
  - state closed ⇒ False.
  - state open & now < cooldown_until ⇒ True.
  - state open & now ≥ cooldown_until:
    - nếu `allow_probe=False` ⇒ True.
    - `SET {probe_key} <uuid> NX EX 90`.
      - acquired ⇒ HSET state=half_open, probe_token=<uuid>, opened_at/cooldown giữ; trả False và trả token cho caller.
      - not acquired ⇒ True.
  - state half_open:
    - nếu probe_token còn và key còn ⇒ True (đang probe).
    - nếu probe key hết (crash/TTL) ⇒ thử acquire lại; acquired ⇒ False + token; else True.
- Record outcome phải truyền `probe_token` để chỉ probe owner được close/reopen. Non-owner outcome không đổi state.
- Probe key TTL 90s (> worst-case read timeout 30s × retries + buffer). DEL probe key trong Lua khi record outcome của probe owner (success/failure). Nếu probe crash, key tự hết sau 90s rồi worker khác acquire.

### 2.6 Ghi DB `VnbrokerProviderHealth`

- DB là durable mirror, không ghi mỗi request.
- Ghi khi:
  1. Transition (bất kỳ thay đổi state) ⇒ save ngay.
  2. Flush định kỳ ≥60s ⇒ save counters/latency/last_error/last_check_at, cập nhật `last_db_flush_at`.
- Flush driver: inline trong `record_provider_*` và `is_circuit_open` khi Redis state available (traffic-driven). **Không thêm beat task trong S2**; nếu Owner muốn flush độc lập traffic, mở slice riêng. Ghi rõ trong runbook.
- Counters Redis dùng `HINCRBY`; flush copy giá trị Redis hiện tại sang DB row.
- CAS: Lua cập nhật `last_db_flush_at` chỉ nếu elapsed ≥60s; concurrent flush chỉ 1 worker thắng, worker khác skip. Nếu DB save lỗi: fail-open (log, không raise), Redis vẫn source.
- Seed/read-through: khi Redis key miss, seed từ DB row hiện có (state, opened_at, cooldown_until, counters) trước khi xử lý outcome; nếu DB row OPEN/HALF_OPEN còn cooldown, Redis nhận state đó. Nếu không có DB row ⇒ closed.
- Counters: Redis seed từ DB counters để flush không làm lùi số liệu. Redis là source sau seed.
- Empty không trigger DB write (trừ flush đã đến hạn).
- Fallback Redis lỗi: legacy DB-only path; domain collapse về provider row (ghi rõ degraded mode).

### 2.7 Backoff cooldown

- base = `circuit_breaker_cooldown_seconds` từ SOC config (default 300).
- max = env `CIRCUIT_COOLDOWN_MAX_SECONDS` (default 3600) (hoặc SOC field nếu có).
- escalation: `cooldown = min(max, base * (2 ** min(open_count-1, 6)))` (open_count≥1).
- reset open_count=0, cooldown=base khi có success close.
- `open_count` source of truth ở Redis; DB không lưu open_count (legacy revert dùng cooldown base từ config, chấp nhận degraded).

### 2.8 Tương thích ngược

- Giữ signature cũ nhưng mở rộng:
  - `record_provider_success(provider, latency_ms=None, *, domain=None, error_class=None, probe_token=None)`
  - `record_provider_failure(provider, error='', rate_limited=False, *, domain=None, error_class=None, probe_token=None)`
  - `record_provider_outcome(provider, domain=None, outcome='success', *, error=None, rate_limited=False, error_class=None, latency_ms=None, probe_token=None, empty=False)`
  - `is_circuit_open(provider, domain=None, *, allow_probe=True)`
- Nếu caller cũ không truyền domain ⇒ `default`.
- `record_provider_outcome` là API chính cho wiring; success/failure là wrapper.
- Per-(symbol,provider) cache helpers `_circuit_key_provider`, `_circuit_open_provider`, `_circuit_record_provider` giữ nguyên.
- `get_circuit_snapshot()` / `build_provider_health_payload()` giữ shape FE; đọc Redis state nếu có, fallback DB.
- Khi Redis lỗi ⇒ fallback DB (legacy), không crash.

### 2.9 Kill-switch

- Primary env `PROVIDER_CIRCUIT_V2_ENABLED` default true; alias `CIRCUIT_V2_REDIS_ENABLED` (strategy) cũng được đọc; nếu either false ⇒ off.
- TESTING default legacy path trừ khi env set tường minh true (giống budget).
- Kiểm tra per-call (không cache).
- Off ⇒ **legacy DB path y hệt code cũ** (không no-op tắt circuit): record/is_circuit_open đi DB-only, để rollback flag thật sự về legacy.
- On ⇒ Redis v2 + DB mirror.

### 2.10 Atomicity

- Lua script cho record transition + flush timestamp (như S1); idempotent.
- `_get_redis_client()` reuse pattern S1 (lazy, timeout 2s, decode_responses=True, reset giữa test).
- `_reset_redis_client()` cho test.

### 2.11 Console aggregate

- `get_circuit_snapshot()`:
  - đọc Redis state per `(provider,domain)`; aggregate per provider:
    - state: `open` nếu bất kỳ domain open; else `half_open` nếu bất kỳ half_open; else `closed`.
    - failures: max across domains.
    - open_providers: provider nếu bất kỳ domain open.
    - thêm `domains: {domain: {state, failures, cooldown_until, last_error_class}}` dưới per_provider (additive, không phá shape cũ).
  - read-only, không side effect DB.
  - fallback DB: per-provider row only (domain collapse).
- `build_provider_health_payload()` giữ shape providers list; có thể thêm `domains` detail additive.

## 3. Wiring

### 3.1 Intraday realtime

- `_fetch_intraday_frame`:
  - warm cache `_circuit_open_provider` vẫn skip trước.
  - thêm provider-level `is_circuit_open(source, domain='realtime')` check.
  - success: `record_provider_success(source, latency_ms=elapsed, domain='realtime')`.
  - empty: `record_provider_outcome(source, domain='realtime', outcome='empty')` (no state change) + metric empty.
  - exception: classify + `record_provider_failure(source, str(exc), rate_limited=..., domain='realtime', error_class=...)`.
- Empty không poison (AC5).

### 3.2 DNSE backfill (system + user)

- `fetch_intraday_tape_history` là single owner health cho DNSE backfill:
  - success (ticks non-empty): record success domain `intraday_history`.
  - empty (no ticks): record empty (no state change).
  - exception: classify + record failure **trước khi swallow/return []**.
- `backfill_intraday_tick_system` và `backfill_intraday_tick_user`:
  - check `is_circuit_open('DNSE', domain='intraday_history')` trước adapter; nếu open ⇒ status `skipped_circuit`, không gọi adapter.
  - không gọi record lại (adapter đã record).
  - vẫn xử lý `DnseRateLimitError`/`ProviderBudgetExhausted` retry như hiện tại; adapter đã record class.
- Enforce circuit cho DNSE backfill (AC4).

### 3.3 Các path hiện có (thêm health wiring tối thiểu)

- Daily: success/failure/empty (empty tại `:1005`) → domain `daily`.
- Realtime price: empty tại `:661` → domain `realtime_price`.
- Price board: failure/empty tại `:852/:891` → domain `price_board`.
- Company: thêm record success/failure/empty → domain `company`.
- Financials: thêm record success/failure/empty → domain `financials`.
- Probe: empty tại `vnbroker_provider_health.py:369` → domain `default` hoặc `realtime` (probe symbol VNM); classify empty no failure.

### 3.4 Bất biến empty — site đầy đủ

| Site | File:line | Hành động |
|---|---|---|
| intraday empty | `vnbroker_adapter.py:344-349` | record outcome empty, không failure |
| realtime_price empty | `vnbroker_adapter.py:661` | outcome empty, không failure |
| price_board empty | `vnbroker_adapter.py:891` | outcome empty, không failure |
| daily empty | `vnbroker_adapter.py:1005` | outcome empty, không failure |
| probe empty | `vnbroker_provider_health.py:369` | outcome empty, không failure |

## 4. Test plan (fail-before)

File mới: `market_data/tests/test_circuit_v2.py`; cập nhật `test_vnbroker_provider_health.py`, `test_vnbroker_adapter_circuit_fallback.py`.

Mock layers:
- Redis: patch `_get_redis_client`; unit fake; atomic test Redis DB 15 guard.
- DB: patch save tại repository layer; Django TestCase.
- Config: patch `get_soc_vnbroker_config`.
- Wiring: patch record/is_circuit_open.

Tests fail-before (phải ĐỎ trước implement):
1. `test_classify_*` cho 6 class + variants `ProviderAuthError 401/403`, `DNSEAuthError 401/403`, `RateLimitError`, `TimeoutError`, `EmptyProviderResult`, `DNSE...`.
2. `test_state_opens_after_threshold`, `test_half_open_single_probe_concurrent`, `test_half_open_success_closes`, `test_half_open_failure_reopens_with_backoff`.
3. `test_empty_does_not_change_state` (5 site).
4. `test_backoff_increases_and_resets` + cap.
5. `test_db_write_only_transition_or_flush` (mock save count + control).
6. `test_redis_error_fallback_db_no_crash`.
7. `test_kill_switch_legacy_path`.
8. `test_backward_compat_old_signature`.
9. `test_migrate_seed_from_db_row` (KBS OPEN/HALF_OPEN → Redis).
10. `test_domain_isolation`.
11. `test_provider_normalize_lowercase`.
12. `test_console_aggregate_shape`.
13. `test_probe_reap_ttl`.
14. Wiring intraday empty/success/exception + backfill system/user skip/record.
15. Atomic Redis real (DB 15 guard).

**Test matrix cũ bị ảnh hưởng (AC8):**
- `market_data/tests/test_vnbroker_provider_health.py:8-47`: cập nhật để set `PROVIDER_CIRCUIT_V2_ENABLED=true` khi test Redis path, hoặc test legacy path; không để xanh giả.
- `market_data/tests/test_vnbroker_adapter_circuit_fallback.py:86-124`: cập nhật mock theo legacy/v2 path.
- `service_ops/tests/test_vnbroker_console.py:95-123`: cập nhật aggregate/domain detail.
- `_fetch_intraday_frame` SimpleTestCase (`market_data/tests/test_vnbroker_intraday_dnse_rt.py:35-164`): mock `is_circuit_open` để không chạm DB.
Fail-before chứng minh: chạy test trên code chưa implement ⇒ ImportError/AttributeError (đỏ). Sau implement ⇒ xanh.

## 5. Lệnh VPS (Postgres + Redis) / Runbook §12

- Đọc runbook VPS §12 (`docs/STAGING_VPS_RUNBOOK.md` hoặc `deploy/CHARTS-TEST.md` theo repo) trước chạy; dọn container/image/worktree tạm sau (L-M08).
- Atomic/transition test:
```text
redis-cli -n 15 FLUSHDB
REDIS_URL=redis://localhost:6379/15 PROVIDER_CIRCUIT_V2_ENABLED=true \
  python manage.py test market_data.tests.test_circuit_v2 -v 2
```
- Regression:
```text
python manage.py test market_data data_ingest service_ops -v 2
```
- DB tạm nếu cần: `CREATE DATABASE vninvest_circuit_test;` / teardown `DROP DATABASE vninvest_circuit_test WITH (FORCE);` (L-M08).
- Baseline pre-existing: ghi origin/dev sha + tên test fail (mẫu `docs/evidence/credential-ssot-0121/gates.md:23-33`).
- Waiver push nếu gate drift: `SKIP_PRE_PUSH_GATE=1` + ghi lý do (L-M07).
- Image cutover pattern theo S1 gates: `vninvest-core-api:cutover` (nếu build).

## 6. Rollback

- Primary flag `PROVIDER_CIRCUIT_V2_ENABLED=false` (alias `CIRCUIT_V2_REDIS_ENABLED=false`) ⇒ legacy DB path.
- DB mirror có thể stale (≤60s) sau v2; revert module đọc DB legacy. Nếu cần reconcile, chạy bước seed Redis→DB (xóa/refresh keys) theo runbook.
- Nếu Redis state corrupt: xóa key `core:1:circuit:*` và probe; read-through seed lại từ DB.
- Warm per-(symbol,provider) cache không đổi.

## 7. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode/subq-savant-1.4-free#max, opencode/iceman-free#max
```

Lessons áp dụng: [L-002 (multi-agent.md:19), L-M02 (multi-agent.md:94), L-005 (multi-agent.md:55), L-B01 (backend.md:6), L-B02 (backend.md:20), L-V01 (verification.md:10), L-V04 (verification.md:73), L-G02 (build-gates.md:19), L-M08 (multi-agent-2.md:48), L-M07 (multi-agent-2.md:34), L-T01 (tooling-traps.md:44)].

## 8. CHƯA XÁC MINH / cần đo

- Atomic transition đa tiến trình thực tế (chưa chạy).
- Flush 60s tuning (có thể điều chỉnh).
- Backoff max/cooldown base từ SOC thực tế.
- Regression baseline pre-existing (chưa chạy).
- Post-deploy Redis key shape `core:1:circuit:*` (CHƯA CHẠY).
- Console payload shape sau deploy (CHƯA CHẠY).
- Read-through seed từ DB row OPEN/HALF_OPEN (CHƯA CHẠY).

## 9. GBrain writeback

GBrain writeback: none (planning slice, no durable fact mới ngoài plan).

## 10. Phản biện B3 (ánh xạ objection → mục plan)

| Objection | Mục plan đã đóng |
|---|---|
| O1 subq classify exception thật | §2.3 |
| O1 subq/ O4 iceman kill-switch legacy | §2.9, AC9 |
| O3 probe TTL/DEL/state TTL/flush owner | §2.5, §2.6, AC13 |
| O4 subq backfill nuốt exception/caller/enforce | §3.2, AC4 |
| iceman O1 migrate/seed/read-through | §2.6, AC10 |
| iceman O5 + subq O5-O10 transition/counters/console/domain/empty sites | §2.4, §2.11, §3.4, AC5/AC11 |
| iceman O2 prefix helper | §2.1 |
| iceman O6 + subq O11-O13 runbook/citations/scope/identity/rollback | §5, §0 SCOPE/LIMIT, §6, §7, §0 citations |
| subq O11 citations lệch | §0 table đã sửa |
| subq O12 AC thiếu | AC1-AC14 |
| subq O13 scope/identity/rollback/window | §0, §6, §7, §2.7 note |
