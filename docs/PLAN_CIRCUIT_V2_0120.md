# PLAN: CIRCUIT-V2-0120 — S2 Circuit Breaker v2 (Redis) (DNSE-primary) — Revision B3 vong 3 (cuoi)

> Slice ID: `CIRCUIT-V2-0120` · Branch: `feat/circuit-v2-0120` · Claim: `CIRCUIT-V2-0120` (CAS in-progress, heartbeat đầu phiên).
> Tác giả plan: planner Tier-E `opencode-go/beam-contributor#max`. Chỉ planning, **KHÔNG sửa source**.
> Bối cảnh: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` rev2 §7.3; Binding Directive mục 5 dòng S2; predecessor `docs/PLAN_PROVIDER_BUDGET_0120.md` (S1); B3 objections `B3-subq*.md`, `B3-iceman*.md`.
> Mục tiêu: state circuit trên Redis theo `(provider,domain)`, classify theo exception thật, HALF_OPEN single-probe tách API + token handoff tại mọi call site, DB mirror monotonic với aggregate counter, read-through seed atomic, wire intraday realtime + DNSE backfill (system+user) + mọi path record, bất biến empty 5 site, backoff, tương thích ngược, kill-switch legacy, console aggregate. **Không làm** WS (S3), routing (S4), budget (đã xong S1), beat task mới, đổi schema DB.

## 0. Phạm vi & bằng chứng đã tự mở đọc

**Bằng chứng (HEAD đầu phiên `6bdc7398c`, worktree sạch):**

| # | Claim | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | `record_provider_success/failure`, `is_circuit_open` | `packages/core/backend/src/market_data/vnbroker_provider_health.py:122-207` | khớp |
| 2 | warm per-(symbol,provider) helpers | `vnbroker_provider_health.py:307-330` | khớp |
| 3 | `_fetch_intraday_frame` (empty no failure) | `vnbroker_adapter.py:304-364` | khớp — empty 344-349 |
| 4 | adapter call sites health | `vnbroker_adapter.py:190,633,661,664,694,806-894,983-1062` | health; company/financials chỉ metrics 1573-1739 (S2 thêm health) |
| 5 | `backfill_intraday_tick_system` | `data_ingest/tasks.py:2666-2827` | khớp |
| 6 | `backfill_intraday_tick_user` | `data_ingest/tasks.py:2838-2890` | khớp (def tại 2838) |
| 7 | `fetch_intraday_tape_history` | `vnbroker_adapter.py:1389-1565` | khớp — nuốt exception 1553-1565 |
| 8 | VnbrokerProviderHealth model | `market_data/models.py:592-646` | khớp — provider unique, no schema change |
| 9 | CACHES Redis db1, KEY_PREFIX core, VERSION | `vninvest_core/settings.py:483,504-511` | khớp — prefix `core:1` |
| 10 | TESTING → LocMem | `vninvest_core/settings.py:22-28,523-535` | khớp |
| 11 | prefix helper S1 | `market_data/provider_budget.py:149-164` | khớp — `_key_prefix()` |
| 12 | is_circuit_open side-effect | `vnbroker_provider_health.py:203-206` | khớp |
| 13 | get_soc_vnbroker_config | `vnbroker_provider_health.py:63-85` | khớp |
| 14 | vnbroker exceptions thật | `D:\Mujoco Projects\vnbroker\vnbroker\core\exceptions.py:292-392`, `vnbroker/common/data.py:433`, `vnbroker/connector/dnse/core/errors.py:23-65` | khớp |
| 15 | probe_provider | `vnbroker_provider_health.py:333-382` | khớp — empty ghi failure tại 369 |

**SCOPE (file sẽ chạm trong B6):** `market_data/vnbroker_provider_health.py`, `market_data/vnbroker_adapter.py`, `data_ingest/tasks.py`.
**LIMIT:** tối đa 3 vòng B6/B8; lỗi hạ tầng không tính.

**Non-goals:** WS (S3), routing (S4), budget (đã xong S1), credential (S5a), beat task mới, đổi schema DB, company feature scope mở rộng (chỉ health wiring tối thiểu), không sửa engine/widget, không sửa `service_ops/tests/**` (ngoài claim; nếu cần amend claim).

## 1. Mục tiêu + AC

- **AC1 (classify theo exception thật):** Given `RateLimitError`, `ProviderAuthError(http_status=401/403)`, `TimeoutError`, `EmptyProviderResult`, `DNSEAuthError(status_code=401/403)`, `DNSERateLimitError`, `ConnectionError`, When `classify_provider_error(exc)` được gọi, Then trả đúng `rate_limited|quota_exhausted|auth|timeout|empty|transport`; precedence isinstance theo thứ tự bảng §2.3; marker đọc `http_status/status_code/error_code/payload/message`; test dương/âm từng class.
- **AC2 (state machine + single probe):** Given Redis thật DB riêng, threshold=2, When 2 failure liên tiếp → OPEN; sau cooldown → HALF_OPEN; chỉ 1 trong N thread acquire probe; probe success → CLOSED; probe fail → OPEN với cooldown tăng.
- **AC3 (DB write transition/flush):** Given patch save repository layer, When 50 success CLOSED <60s → save 0; transition → save 1; flush ≥60s → save 1; control dương tính force flush → save 1.
- **AC4 (wiring intraday + backfill):** Given patch record/is_circuit_open/acquire_probe, When `_fetch_intraday_frame('VNM')` (success/empty/exception) và 2 task backfill (circuit open → skip; adapter chạy → record), Then record đúng provider/domain; empty intraday không failure; circuit open chặn adapter.
- **AC5 (empty bất biến 5 site):** Given CLOSED failures=0, When outcome `empty` tại `vnbroker_adapter.py:344-349`, `:661`, `:891`, `:1005`, `vnbroker_provider_health.py:369`, Then failures=0, state CLOSED, cooldown không đổi, không mở circuit; metric empty.
- **AC6 (backoff):** Given mở circuit lần 1 cooldown base C, When mở lại liên tiếp → cooldown = min(C*2^(n-1), MAX); success close → open_count=0, cooldown base.
- **AC7 (Redis lỗi → fallback DB degraded):** Given Redis client raise, When record/is_circuit_open/acquire_probe, Then không raise; legacy DB path; log `CIRCUIT_REDIS_FALLBACK`; domain collapse ghi rõ.
- **AC8 (regression tách env):** (a) suite cũ chạy mặc định TESTING=legacy pass như baseline; (b) `PROVIDER_CIRCUIT_V2_ENABLED=true python manage.py test market_data.tests.test_circuit_v2 -v 2` pass trên VPS Postgres. Không bật v2 toàn cục cho suite cũ.
- **AC9 (kill-switch legacy):** Given `PROVIDER_CIRCUIT_V2_ENABLED=false` (hoặc alias `CIRCUIT_V2_REDIS_ENABLED=false`), When record/is_circuit_open/acquire_probe, Then legacy DB path y hệt code cũ; TESTING default legacy trừ env true tường minh.
- **AC10 (read-through seed không burst KBS):** Given deploy Redis sống nhưng key miss và DB row KBS OPEN/HALF_OPEN cooldown chưa hết, When `is_circuit_open('KBS', domain)` được gọi, Then seed atomic từ DB row và trả True (chặn burst); test read-path KBS. Seed counters chỉ vào domain `default`; state seeded per domain đang đọc.
- **AC11 (console aggregate shape):** Given Redis state per-domain, When snapshot/payload, Then shape FE cũ giữ nguyên + aggregate rule (state worst, failures max, counters sum aggregate, latency max, timestamps latest, last_error từ domain latest, `domains` detail); read-only no side effect DB.
- **AC12 (post-deploy):** Verify Redis key thật `core:1:circuit:*`, payload đúng shape, KBS circuit open khi KBS chết, không burst sau deploy; `CHƯA CHẠY` nếu chưa deploy.
- **AC13 (probe handoff):** Given HALF_OPEN, When `acquire_probe` trả True cho đúng 1 caller; caller record với `probe_owned=True` → state transition; non-owner record không đổi state; probe key DEL sau outcome (success/failure/empty); crash TTL 180s reap; test integration half_open → closed.
- **AC14 (domain isolation/normalize):** Given fail ở domain A, When kiểm domain B, Then B không mở; provider key lowercase; domain canonical + mapping rõ.

## 2. Kiến trúc & API contract

### 2.1 Key & prefix

- Dùng `_key_prefix()` (`market_data/provider_budget.py:149-164`), env `PROVIDER_BUDGET_KEY_PREFIX`; default từ `settings.CACHES['default']` KEY_PREFIX=`core`, VERSION=`1` ⇒ `core:1`.
- State key vật lý: `{prefix}:circuit:{provider_lower}:{domain}`.
- Probe key vật lý: `{prefix}:circuit:probe:{provider_lower}:{domain}`.
- Aggregate key vật lý: `{prefix}:circuit:{provider_lower}:__aggregate__`.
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
| `default` | probe/legacy | n/a |

### 2.3 Phân loại lỗi (precedence theo thứ tự)

Import lazy; isinstance primary; heuristic message fallback cuối. Marker đọc `http_status`/`status_code`, `error_code`, `payload`, `message` theo thứ tự.

1. `empty=True` hoặc frame rỗng/None/EmptyProviderResult ⇒ `empty`.
2. `RateLimitError`, `DNSERateLimitError`, status 429 ⇒ `rate_limited`.
3. `ProviderAuthError`/`DNSEAuthError`:
   - marker quota/OA-401/daily limit ⇒ `quota_exhausted`.
   - status 403 + marker ⇒ `quota_exhausted`.
   - status 403 không marker ⇒ `auth`.
   - status 401 ⇒ `auth`.
4. `TimeoutError` (vnbroker), builtin TimeoutError, socket/read/connect timeout ⇒ `timeout`.
5. `ConnectionError`, DNS/SSL, `DNSETransportError`/`DNSEServerError` status≥500, status 5xx ⇒ `transport`.
6. còn lại ⇒ `transport`.

### 2.4 State machine (Redis hash) — đầy đủ transition

Hash fields: `state`, `failures`, `opened_at`, `cooldown_until`, `cooldown_seconds`, `last_error_class`, `last_error`, `probe_token` (Redis stores token), `total_requests`, `failed_requests`, `rate_limited_requests`, `last_success_at`, `last_check_at`, `last_db_flush_at`. (open_count chỉ Redis, không DB.)

Transition (Lua serialize, idempotent):

| Current | Outcome | Kết quả |
|---|---|---|
| closed | success | failures=0; cooldown=base; state closed |
| closed | failure (class != empty) | failures +=1; failed++ (rate_limited++ nếu class rate_limited); total++; nếu failures ≥ threshold ⇒ open: opened_at=now, cooldown=min(MAX, base*2^(open_count-1)) với open_count tăng trước, cooldown_until=now+cooldown, probe cleared |
| closed | empty | total++; không đổi failures/state/cooldown |
| open | success (non-owner) | total++; state remains open; không đóng mạch |
| open | failure | total++; failed++; state remains open; không tăng failures/open_count/cooldown |
| open | empty | total++; state remains open |
| half_open | success + probe_owned | close: failures=0, cooldown=base, probe cleared |
| half_open | failure + probe_owned | open: open_count +=1, cooldown escalate, cooldown_until=now+cooldown, probe cleared |
| half_open | empty + probe_owned | close: failures=0, cooldown=base, probe cleared (empty không tăng failure) |
| half_open | success/failure/empty non-owner | chỉ counters/metric; state remains half_open |

`empty` không bao giờ tăng failure hoặc mở circuit.

### 2.5 HALF_OPEN API tách (probe handoff)

- `is_circuit_open(provider, domain=None) -> bool`: read-only filter. Không cấp probe. Seed read-through nếu key miss. Trả:
  - closed ⇒ False.
  - open ⇒ True (chặn).
  - half_open ⇒ True (non-probe caller bỏ qua).
  - key miss seed từ DB row; nếu seeded open/half_open ⇒ True.
- `acquire_probe(provider, domain=None) -> bool`: cấp probe:
  - closed ⇒ True (caller có thể gọi; probe_owned context false).
  - open & now < cooldown ⇒ False.
  - open & now ≥ cooldown ⇒ `SET probe_key <token> NX EX 180`; acquired ⇒ state half_open, lưu token, trả True; else False.
  - half_open & probe key còn ⇒ False; probe key hết ⇒ thử acquire lại.
- Ownership tracking: dùng `contextvars` (chọn thay vì thread-local vì propagate sang thread pool và async context). `acquire_probe` set contextvar `probe_token` khi acquired; `record_*` với `probe_owned=True` chỉ transition nếu contextvar token khớp Redis probe key; mismatch ⇒ treat non-owner (no state change).
- `probe_owned` chỉ có ý nghĩa ở HALF_OPEN; ở CLOSED record xử lý bình thường không phụ thuộc probe_owned.
- `record_*` của probe owner tự DEL probe key trong Lua. Nếu caller exception, finally gọi `record_provider_outcome(..., probe_owned=True, outcome='error')` hoặc `release_probe(provider, domain)` để DEL.
- Probe TTL 180s = worst case 3 attempt × (connect 10s + read 30s) = 90s + retries/delay + 60s buffer; renew không cần vì TTL đủ. Ghi rõ semantics max_retries.

### 2.6 DB mirror (monotonic, no schema change)

- DB là durable mirror, không ghi mỗi request. DB schema fields thật: `provider,label,status,circuit_state,latency_ms,total_requests,failed_requests,rate_limited_requests,consecutive_failures,last_success_at,last_check_at,circuit_opened_at,last_error,updated_at`. Không có `open_count`/`cooldown_seconds`/`cooldown_until`.
- Ghi khi:
  1. Transition (state change) ⇒ save state/circuit_opened_at (state aggregate worst-of domains) ngay; không save open_count/cooldown.
  2. Flush ≥60s ⇒ save counters/latency/last_error/last_check_at, cập nhật `last_db_flush_at`.
- Counters monotonic aggregate:
  - Redis aggregate key `__aggregate__` được `HINCRBY` mỗi record (atomic).
  - Seed aggregate từ DB row khi aggregate key miss (cùng Lua read-through).
  - Flush DB dùng `GREATEST(existing_db_counter, aggregate_counter)` per counter (SQL update hoặc read-modify-write có CAS); per-domain counters chỉ chẩn đoán, không flush trực tiếp.
  - Test: domain A +5, domain B +7, flush tuần tự → DB = max(high_water, aggregate) không mất increment.
- Flush driver: inline traffic-driven (không beat task). CAS trên `last_db_flush_at` trong Lua; concurrent flush chỉ 1 thắng.
- DB save fail-open: log, không raise.
- Seed/read-through (atomic Lua `if not EXISTS key then HSET ... end`) khi key miss:
  - Seed state/opened_at từ DB provider row cho domain đang đọc.
  - cooldown seed = base từ SOC config (DB không lưu cooldown).
  - open_count seed = 0.
  - Counters seed chỉ vào aggregate key (không vào domain key) để không nhân bản.
- Mixed-mode runbook: không chạy legacy writer và v2 writer đồng thời lâu; stale ≤60s chấp nhận.
- `circuit_breaker_window_seconds`: giữ consecutive-only; field SOC vẫn tồn tại (compat/display), không consumer trong S2; rationale: giữ semantics hiện tại và tránh partial-window false reset.

### 2.7 Backoff

- base = `circuit_breaker_cooldown_seconds` SOC config (default 300).
- max = env `CIRCUIT_COOLDOWN_MAX_SECONDS` (default 3600).
- escalation: `cooldown = min(max, base * (2 ** min(open_count-1, 6)))`.
- reset open_count=0, cooldown=base khi probe owner success close.
- `open_count` source of truth Redis only.

### 2.8 Tương thích ngược

- Giữ signature cũ + mở rộng:
  - `record_provider_success(provider, latency_ms=None, *, domain=None, error_class=None, probe_owned=False)`
  - `record_provider_failure(provider, error='', rate_limited=False, *, domain=None, error_class=None, probe_owned=False)`
  - `record_provider_outcome(provider, domain=None, outcome='success', *, error=None, rate_limited=False, error_class=None, latency_ms=None, probe_owned=False, empty=False)`
  - outcome cho phép: `success`, `failure`, `empty`, `error` (error = failure với error_class).
  - `is_circuit_open(provider, domain=None) -> bool`
  - `acquire_probe(provider, domain=None) -> bool`
- `domain=None/''` ⇒ `default`.
- `record_provider_outcome` là API chính cho wiring.
- Per-(symbol,provider) cache helpers giữ nguyên.
- `get_circuit_snapshot()` / `build_provider_health_payload()` giữ shape FE + aggregate detail.
- Redis lỗi ⇒ fallback DB legacy, không crash.

### 2.9 Kill-switch

- Primary env `PROVIDER_CIRCUIT_V2_ENABLED` default true; alias `CIRCUIT_V2_REDIS_ENABLED` (strategy) cũng được đọc; nếu either false ⇒ off.
- TESTING default legacy trừ khi env set tường minh true (giống budget).
- Kiểm tra per-call.
- Off ⇒ legacy DB path y hệt code cũ (không no-op tắt circuit), rollback thật.
- On ⇒ Redis v2 + DB mirror.

### 2.10 Atomicity

- Lua script cho record transition + flush timestamp + seed read-through; idempotent.
- `_get_redis_client()` reuse pattern S1; `_reset_redis_client()` cho test.

### 2.11 Console aggregate

- `get_circuit_snapshot()`:
  - đọc Redis state per domain; aggregate per provider:
    - state: open nếu bất kỳ domain open; else half_open nếu bất kỳ half_open; else closed.
    - failures: max across domains.
    - open_providers: provider nếu bất kỳ domain open.
    - thêm `domains: {domain: {state, failures, cooldown_until, last_error_class}}` (additive).
  - read-only, no side effect DB.
  - fallback DB: per-provider row only (domain collapse).
- `build_provider_health_payload()`:
  - state/failures theo aggregate.
  - total_requests/failed_requests/rate_limited_requests: sum aggregate counters (không nhân bản per-domain).
  - success_rate/error_rate từ sums.
  - latency_ms: max across domains.
  - last_success_at/last_check_at: latest (max).
  - last_error: từ domain có last_check_at latest và non-empty.
  - `domains` detail additive.

## 3. Wiring

### 3.1 Intraday realtime

- `_fetch_intraday_frame`:
  - warm cache `_circuit_open_provider` vẫn skip trước.
  - filter candidate bằng `is_circuit_open(source_code, domain='realtime')` (line 190).
  - trước gọi provider, `probe_acquired = acquire_probe(source, domain='realtime')`; nếu state half-open và not acquired ⇒ skip candidate.
  - success: `record_provider_success(source, latency_ms=elapsed, domain='realtime', probe_owned=probe_acquired)`.
  - empty: `record_provider_outcome(source, domain='realtime', outcome='empty', probe_owned=probe_acquired)` (no state change) + metric empty.
  - exception: classify + `record_provider_failure(source, str(exc), rate_limited=..., domain='realtime', error_class=..., probe_owned=probe_acquired)`.

### 3.2 DNSE backfill (system + user)

- `fetch_intraday_tape_history` single owner health:
  - success (ticks non-empty): record success domain `intraday_history`.
  - empty: record empty (no state change).
  - exception: classify + record failure trước swallow/return [].
- 2 task:
  - check `is_circuit_open('DNSE', domain='intraday_history')` trước adapter; nếu open ⇒ status `skipped_circuit`, không gọi adapter.
  - không record lại (adapter đã record).
  - vẫn retry `DnseRateLimitError`/`ProviderBudgetExhausted` như hiện tại.

### 3.3 Các path hiện có (thêm health wiring tối thiểu)

- Daily: `is_circuit_open(current_source, domain='daily')` (line 983) + record success/failure/empty (empty tại `:1005`) → domain `daily`.
- Realtime price: `is_circuit_open(normalized_source, domain='realtime_price')` (line 694) + record success/failure (empty tại `:661`) → domain `realtime_price`.
- Price board: `is_circuit_open(provider, domain='price_board')` (line 811) + record success/failure/empty (empty tại `:891`) → domain `price_board`.
- Company: thêm `is_circuit_open(source, domain='company')` + record success/failure/empty → domain `company`. Outcome aggregate: nếu mọi sub-call success ⇒ success; nếu một phần fail ⇒ failure (worst); nếu all empty ⇒ empty.
- Financials: thêm `is_circuit_open(source, domain='financials')` + record success/failure/empty → domain `financials`. Outcome aggregate tương tự.
- Probe: `probe_provider` dùng domain `default`; empty tại `vnbroker_provider_health.py:369` ⇒ record outcome empty (no failure); acquire_probe/release_probe như mọi owner path.

### 3.4 Bất biến empty — site đầy đủ

| Site | File:line | Hành động |
|---|---|---|
| intraday empty | `vnbroker_adapter.py:344-349` | record outcome empty, không failure |
| realtime_price empty | `vnbroker_adapter.py:661` | outcome empty, không failure |
| price_board empty | `vnbroker_adapter.py:891` | outcome empty, không failure |
| daily empty | `vnbroker_adapter.py:1005` | outcome empty, không failure |
| probe empty | `vnbroker_provider_health.py:369` | outcome empty, không failure |

### 3.5 Bảng check domain ↔ record domain

| Entrypoint | Check | Record domain |
|---|---|---|
| `_build_intraday_source_candidates` | `is_circuit_open(source_code, domain='realtime')` | `realtime` |
| `_fetch_intraday_frame` | `is_circuit_open(source, domain='realtime')` | `realtime` |
| `fetch_realtime_price` | `is_circuit_open(normalized_source, domain='realtime_price')` | `realtime_price` |
| `fetch_price_board_snapshots_batch` | `is_circuit_open(provider, domain='price_board')` | `price_board` |
| `fetch_daily_history` | `is_circuit_open(current_source, domain='daily')` | `daily` |
| `fetch_company_info` | `is_circuit_open(source, domain='company')` | `company` |
| `fetch_company_financials` | `is_circuit_open(source, domain='financials')` | `financials` |
| backfill system/user | `is_circuit_open('DNSE', domain='intraday_history')` | `intraday_history` |
| probe_provider | `is_circuit_open(provider, domain='default')` | `default` |

## 4. Test plan (fail-before)

File mới: `market_data/tests/test_circuit_v2.py`; cập nhật `test_vnbroker_provider_health.py`, `test_vnbroker_adapter_circuit_fallback.py`, `test_vnbroker_daily_history_guard.py`.

Mock layers:
- Redis: patch `_get_redis_client`; unit fake; atomic test Redis DB 15 guard.
- DB: patch save repository layer; Django TestCase.
- Config: patch `get_soc_vnbroker_config`.
- Wiring: patch record/is_circuit_open/acquire_probe.

Tests fail-before (phải ĐỎ trước implement):
1. `test_classify_*` cho 6 class + variants.
2. `test_state_opens_after_threshold`, `test_half_open_single_probe_concurrent`, `test_half_open_success_closes`, `test_half_open_failure_reopens_with_backoff`.
3. `test_empty_does_not_change_state` (5 site).
4. `test_backoff_increases_and_resets` + cap.
5. `test_db_write_only_transition_or_flush` (mock save count + control).
6. `test_redis_error_fallback_db_no_crash`.
7. `test_kill_switch_legacy_path`.
8. `test_backward_compat_old_signature`.
9. `test_migrate_seed_from_db_row` (KBS OPEN/HALF_OPEN → Redis) + read-path `is_circuit_open`.
10. `test_domain_isolation`.
11. `test_provider_normalize_lowercase`.
12. `test_console_aggregate_shape`.
13. `test_probe_handoff` (token handoff + transition + non-owner + DEL + TTL reap + integration half_open → closed).
14. `test_seed_atomic_concurrency`.
15. `test_counter_monotonic_flush` (domain A +5, domain B +7, flush tuần tự → DB = max(high_water, aggregate); restart không resurrect/lose).
16. Wiring intraday empty/success/exception + backfill system/user skip/record + probe_provider empty no failure.
17. `test_contextvars_probe_threaded` (2 thread đồng thời acquire).

**Test matrix cũ bị ảnh hưởng (AC8):**
- `market_data/tests/test_vnbroker_provider_health.py:1-45`: giữ legacy path; không bật v2 toàn cục.
- `market_data/tests/test_vnbroker_adapter_circuit_fallback.py:21-84` (`assert_called_with('VCI')` tại :65) và `:86-112`: cập nhật mock vì thêm domain/error_class.
- `market_data/tests/test_vnbroker_daily_history_guard.py:111,138,164` (`assert_any_call(..., rate_limited=True)`): cập nhật compat signature.
- `market_data/tests/test_vnbroker_intraday_dnse_rt.py:35-164` SimpleTestCase: mock `is_circuit_open`/`acquire_probe`.
- `service_ops/tests/test_vnbroker_console.py:84-134`: aggregate/domain detail; không sửa file (ngoài claim) trừ khi amend claim.
- Mọi test v2 phải tự set `PROVIDER_CIRCUIT_V2_ENABLED=true` qua decorator/env; regression command AC8 đã set env cho test_circuit_v2 only.

Fail-before chứng minh: chạy test trên code chưa implement ⇒ ImportError/AttributeError (đỏ). Sau implement ⇒ xanh.

## 5. Lệnh VPS (Postgres + Redis) / Runbook §12

- Đọc runbook VPS §12 trước chạy; dọn container/image/worktree tạm sau (L-M08).
- Atomic/transition test:
```text
redis-cli -n 15 FLUSHDB
REDIS_URL=redis://localhost:6379/15 PROVIDER_CIRCUIT_V2_ENABLED=true \
  python manage.py test market_data.tests.test_circuit_v2 -v 2
```
- Regression (2 lượt):
```text
python manage.py test market_data data_ingest service_ops -v 2
PROVIDER_CIRCUIT_V2_ENABLED=true python manage.py test market_data.tests.test_circuit_v2 -v 2
```
- DB tạm nếu cần: `CREATE DATABASE vninvest_circuit_test;` / teardown `DROP DATABASE vninvest_circuit_test WITH (FORCE);` (L-M08).
- Baseline pre-existing: ghi origin/dev sha + tên test fail (mẫu `docs/evidence/credential-ssot-0121/gates.md:23-33`).
- Waiver push nếu gate drift: `SKIP_PRE_PUSH_GATE=1` + ghi lý do (L-M07).
- Image cutover pattern theo S1 gates: `vninvest-core-api:cutover`.

## 6. Rollback

- Primary flag `PROVIDER_CIRCUIT_V2_ENABLED=false` (alias `CIRCUIT_V2_REDIS_ENABLED=false`) ⇒ legacy DB path.
- DB mirror có thể stale (≤60s) sau v2; revert module đọc DB legacy. Nếu cần reconcile, xóa/refresh Redis keys theo runbook.
- Nếu Redis state corrupt: xóa key `core:1:circuit:*` và probe; read-through seed lại từ DB.
- Warm per-(symbol,provider) cache không đổi.
- Mixed-mode: không chạy legacy writer và v2 writer đồng thời lâu; stale ≤60s chấp nhận.

## 7. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode/subq-savant-1.4-free#max, opencode/iceman-free (highest-variant: none-available)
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
- Counter monotonic across domains/restart (CHƯA CHẠY).
- Probe contextvars concurrency (CHƯA CHẠY).

## 9. GBrain writeback

GBrain writeback: none (planning slice, no durable fact mới ngoài plan).

## 10. Phản biện B3 (ánh xạ objection → mục plan)

| Objection | Mục plan đã đóng |
|---|---|
| R2-O1 probe token API | §2.5, §3.1-§3.5, AC13 |
| R2-O2 seed/read-through read path | §2.6, AC10 |
| R2-O3 test env | §4, AC8 |
| R2-O4 test matrix cũ | §4 |
| R2-O5 probe TTL | §2.5 |
| R2-O6 identity variant | §7 |
| R2-O7 SCOPE models.py | §0 SCOPE |
| R2-O8 window_seconds | §2.6 |
| R2-O9 DB mirror race/mixed-mode | §2.6, §6 |
| R2-O10 console counters/probe domain/metric | §2.11, §3.3 |
| R2-O11 classify precedence/marker | §2.3 |
| N1 counter monotonic | §2.6 (aggregate key), AC3/AC10/AC11 |
| N2 probe handoff all call sites | §2.5, §3.1-§3.5, AC13 |
| N3 seed atomic | §2.6, AC10 |
| R3 N1 AC8 env tách | §4, AC8 |
| R3 N2 domain consistency | §3.5, AC14 |
| R3 N3 service_ops ngoài claim | §0 SCOPE |
| R3 N4 open_count/cooldown schema | §2.6, §2.7 |
| R3 N5 outcome='error' contract | §2.8 |
| R3 N6 citations | §0 table |
| R3 N7 company/financials aggregate outcome | §3.3 |
