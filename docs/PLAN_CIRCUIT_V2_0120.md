# PLAN: CIRCUIT-V2-0120 — S2 Circuit Breaker v2 (Redis) (DNSE-primary)

> Slice ID: `CIRCUIT-V2-0120` · Branch: `feat/circuit-v2-0120` · Claim: `CIRCUIT-V2-0120` (CAS in-progress, heartbeat đầu phiên).
> Tác giả plan: planner Tier-E `opencode-go/beam-contributor#max`. Chỉ planning, **KHÔNG sửa source**.
> Bối cảnh: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` rev2 §7.3; Binding Directive mục 5 dòng S2; predecessor `docs/PLAN_PROVIDER_BUDGET_0120.md` (S1).
> Mục tiêu: state circuit trên Redis theo `(provider,domain)`, phân loại lỗi chuẩn, HALF_OPEN single-probe atomic, ghi DB chỉ khi transition/flush, wire intraday realtime + DNSE backfill, bất biến empty, backoff, tương thích ngược, kill-switch. **Không làm** WS (S3), routing (S4), budget (đã xong S1).

## 0. Phạm vi & bằng chứng đã tự mở đọc

**Bằng chứng (HEAD đầu phiên `6bdc7398c`, worktree sạch):**

| # | Claim | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | `record_provider_success/failure`, `is_circuit_open` | `packages/core/backend/src/market_data/vnbroker_provider_health.py:122-208` | khớp — DB-only, consecutive_failures, cooldown |
| 2 | warm per-(symbol,provider) circuit helpers | `vnbroker_provider_health.py:291-331` | khớp — `_circuit_key_provider`, `_circuit_open_provider`, `_circuit_record_provider` |
| 3 | `_fetch_intraday_frame` (empty không record failure) | `vnbroker_adapter.py:304-360` | khớp — N8 đã đúng; gọi `_circuit_record_provider` success/fail |
| 4 | adapter call sites record_provider_* | `vnbroker_adapter.py:190,633,661,664,694,806-894,983-1062,1579-1731` | khớp — daily, realtime_price, price_board, company, financials |
| 5 | `backfill_intraday_tick_system` | `data_ingest/tasks.py:2666-2805` | khớp — gọi fetch_intraday_tape_history; chưa ghi health provider-level |
| 6 | fetch_intraday_tape_history acquire budget | `vnbroker_adapter.py:1389,1433` | khớp — 1 token/page, priority backfill |
| 7 | VnbrokerProviderHealth model | `market_data/models.py:592-646` | khớp — provider unique, circuit_state, cooldown via opened_at |
| 8 | CACHES Redis db1, KEY_PREFIX core | `vninvest_core/settings.py:483,504-511` | khớp |
| 9 | TESTING → LocMem | `vninvest_core/settings.py:22-28,523-535` | khớp |
| 10 | provider_budget prefix/version helper | `market_data/provider_budget.py:150-175` | khớp — `_cache_key_prefix()` trả `core:1` |
| 11 | is_circuit_open side-effect OPEN→HALF_OPEN | `vnbroker_provider_health.py:203-207` | khớp — test hiện có `test_circuit_opened_at_refreshes_on_half_open_failure` |
| 12 | get_soc_vnbroker_config | `vnbroker_provider_health.py:63-86` | khớp — threshold/cooldown/window |

**Non-goals (KHÔNG làm trong S2):** WS subscriber (S3), routing dict (S4), budget (đã xong S1), credential (S5a), company/financials scope mới, không sửa engine/widget.

## 1. Mục tiêu + AC (Given/When/Then)

- **AC1 (classify 6 loại):** Given exception/status (429, 403/OA-401, 401, timeout, connection error, empty frame), When `classify_provider_error(...)` được gọi, Then trả đúng một trong `rate_limited|quota_exhausted|auth|timeout|transport|empty`; test dương/âm cho từng loại.
- **AC2 (state machine Redis):** Given Redis thật DB riêng, threshold=2, When 2 failure liên tiếp → state OPEN; sau cooldown → HALF_OPEN; chỉ 1 trong N thread (N≥10) acquire được probe (`SET ... NX EX 30`); probe success → CLOSED failures=0; probe fail → OPEN với cooldown tăng.
- **AC3 (DB write chỉ transition/flush):** Given patch `VnbrokerProviderHealth.save` (mock), When 50 record success trong CLOSED (không transition) trong < 60s, Then `save` gọi 0 lần (hoặc chỉ flush nếu đã ≥60s); When transition CLOSED→OPEN, Then `save` gọi đúng 1 lần; flush định kỳ ≥60s gọi save.
- **AC4 (wiring intraday + backfill):** Given patch `market_data.vnbroker_provider_health.record_provider_outcome` (hoặc `record_provider_success/failure`), When gọi `_fetch_intraday_frame('VNM')` và `backfill_intraday_tick_system(symbol='VNM', trade_date=...)`, Then record được gọi với provider/domain đúng (`DNSE`/`realtime` cho intraday; `DNSE`/`intraday_history` cho backfill) và empty frame intraday không gọi failure.
- **AC5 (empty bất biến):** Given state CLOSED failures=0, When record outcome với class `empty`, Then failures vẫn 0, state vẫn CLOSED, cooldown không đổi, không mở circuit; metric `provider_metrics` vẫn ghi `empty`.
- **AC6 (backoff):** Given mở circuit lần 1 cooldown base C, When mở lại liên tiếp (open_count=2,3), Then cooldown = min(C*2^(n-1), MAX); When có success sau đó, Then open_count=0 và cooldown về base.
- **AC7 (Redis lỗi → fallback DB):** Given Redis client raise (mock), When gọi `record_provider_*` / `is_circuit_open`, Then không raise; state/DB được cập nhật theo legacy DB-only; log chứa `CIRCUIT_REDIS_FALLBACK` (throttled).
- **AC8 (regression):** Toàn bộ suite `market_data` + `data_ingest` + `service_ops` pass trên VPS Postgres; baseline pre-existing không regression (ghi sha + tên test).
- **AC9 (kill-switch):** Given `PROVIDER_CIRCUIT_V2_ENABLED=false` (hoặc TESTING không override), When gọi record/is_circuit_open, Then no-op: không chạm Redis/DB, `is_circuit_open` trả False.
- **AC10 (post-deploy):** Verify Redis key thật `core:1:circuit:*` + payload console `GET /operator/soc/vnbroker/provider-health/` vẫn đúng shape; hành vi khi KBS chết (circuit open) → `CHƯA CHẠY` nếu chưa deploy.

## 2. Kiến trúc & API contract

### 2.1 Key & prefix

- Prefix/version giống S1: `{prefix}` = `_cache_key_prefix()` (default `core:1`), override env `PROVIDER_BUDGET_KEY_PREFIX`/`CIRCUIT_REDIS_KEY_PREFIX` (rỗng ⇒ không prefix).
- State key vật lý: `{prefix}:circuit:{provider}:{domain}` (logical `circuit:{provider}:{domain}`).
- Probe key vật lý: `{prefix}:circuit:probe:{provider}:{domain}`.
- Post-deploy verify: `redis-cli --scan --pattern 'core:1:circuit:*'`.

### 2.2 Domain canonical

| Caller | domain |
|---|---|
| `_fetch_intraday_frame` (realtime tape) | `realtime` |
| `fetch_intraday_tape_history` / backfill | `intraday_history` |
| `fetch_daily_history` | `daily` |
| `fetch_price_board_snapshots_batch` | `price_board` |
| `fetch_realtime_price` | `realtime_price` |
| `fetch_company_info` | `company` |
| `fetch_company_financials` | `financials` |

Backward-compat: domain `None`/rỗng ⇒ `default`.

### 2.3 Phân loại lỗi

```python
def classify_provider_error(exc=None, *, status_code=None, message='', empty=False) -> str: ...
```

Thứ tự:
1. `empty=True` hoặc frame rỗng/None ⇒ `empty`.
2. status 429 / `DnseRateLimitError` / message chứa `rate limit`/`429` ⇒ `rate_limited`.
3. status 403 hoặc message chứa `quota`/`OA-401`/`daily limit` ⇒ `quota_exhausted`.
4. status 401 hoặc message chứa `unauthorized`/`auth` ⇒ `auth`.
5. `TimeoutError`/`ReadTimeout`/`ConnectTimeout`/socket timeout/`timed out` ⇒ `timeout`.
6. còn lại (ConnectionError, 5xx, DNS, SSL) ⇒ `transport`.

### 2.4 State machine (Redis hash)

Hash fields:
- `state`: `closed|open|half_open`
- `failures`: consecutive failures (int)
- `opened_at`: epoch float (0 nếu none)
- `cooldown_until`: epoch float
- `cooldown_seconds`: int (current cooldown)
- `open_count`: int (số lần mở liên tiếp, cho backoff)
- `last_error_class`: str
- `last_error`: str (≤500)
- `total_requests`, `failed_requests`, `rate_limited_requests`: int
- `last_success_at`, `last_check_at`, `last_db_flush_at`: epoch float

Transition:
- CLOSED + success: failures=0, open_count=0, cooldown=base, state closed; (không transition nếu đã closed? vẫn reset)
- CLOSED + failure (class != empty): failures +=1; nếu failures ≥ threshold ⇒ OPEN (transition), opened_at=now, cooldown_until=now+cooldown (base*2^(open_count)), open_count +=1.
- empty: không đổi failures/state/cooldown; chỉ metric.
- OPEN + now < cooldown_until: ở nguyên OPEN.
- OPEN + now ≥ cooldown_until: HALF_OPEN (transition) cho probe worker duy nhất.
- HALF_OPEN + probe success: CLOSED (transition), failures=0, open_count=0, cooldown=base.
- HALF_OPEN + probe fail: OPEN (transition), open_count +=1, cooldown tăng, cooldown_until=now+cooldown.

### 2.5 HALF_OPEN atomic single-probe

- `is_circuit_open(provider, domain=None, *, allow_probe=True) -> bool`:
  - kill-switch off ⇒ False.
  - Redis unavailable ⇒ fallback DB (legacy).
  - state closed ⇒ False.
  - state open & now < cooldown_until ⇒ True.
  - state open & now ≥ cooldown_until:
    - nếu `allow_probe=False` ⇒ True.
    - thử `SET {probe_key} 1 NX EX 30` (atomic).
      - acquired ⇒ HSET state=half_open, opened_at/cooldown giữ; trả False (cho phép gọi).
      - not acquired ⇒ True (bỏ qua).
  - state half_open:
    - nếu probe key còn ⇒ True (đang có probe).
    - nếu probe key hết (probe crash) ⇒ thử acquire lại; acquired ⇒ False else True.
- Chỉ đúng 1 worker được `SET NX` ⇒ chỉ 1 probe. Worker khác trả True (skip).

### 2.6 Ghi DB `VnbrokerProviderHealth`

- DB là durable mirror, không ghi mỗi request.
- Ghi khi:
  1. Transition (bất kỳ thay đổi state) ⇒ save ngay.
  2. Flush định kỳ ≥60s ⇒ save counters/latency/last_error/last_check_at, cập nhật `last_db_flush_at`.
- Counters trong Redis dùng `HINCRBY` (multi-process an toàn); flush copy giá trị hiện tại sang DB row.
- Empty không trigger DB write (trừ flush nếu đến hạn? flush chỉ theo last_db_flush_at; empty path vẫn có thể cập nhật last_check_at trong Redis nhưng không save DB cho đến flush; AC3 assert empty không save trong test ngắn).
- Fallback Redis lỗi: dùng legacy immediate DB writes (giữ tương thích).

### 2.7 Backoff cooldown

- base = `circuit_breaker_cooldown_seconds` từ SOC config (default 300).
- max = env `CIRCUIT_COOLDOWN_MAX_SECONDS` (default 3600) (hoặc SOC field nếu có).
- escalation: `cooldown = min(max, base * (2 ** min(open_count-1, 6)))` (open_count≥1).
- reset open_count=0, cooldown=base khi có success (closed).
- Lưu `cooldown_seconds` trong Redis để reproducible; DB `circuit_opened_at` + config base vẫn dùng cho fallback.

### 2.8 Tương thích ngược

- Giữ signature cũ nhưng mở rộng:
  - `record_provider_success(provider, latency_ms=None, *, domain=None, error_class=None)`
  - `record_provider_failure(provider, error='', rate_limited=False, *, domain=None, error_class=None)`
  - `is_circuit_open(provider, domain=None, *, allow_probe=True)`
- Nếu caller cũ không truyền domain ⇒ `default`.
- Per-(symbol,provider) cache helpers `_circuit_key_provider`, `_circuit_open_provider`, `_circuit_record_provider` giữ nguyên (dùng Django cache, không Redis circuit) để không phá warm circuit.
- `get_circuit_snapshot()` / `build_provider_health_payload()` giữ shape FE; đọc Redis state nếu có, fallback DB.
- Khi Redis lỗi ⇒ fallback DB (legacy), không crash.

### 2.9 Kill-switch

- Env `PROVIDER_CIRCUIT_V2_ENABLED` default true.
- TESTING default false trừ khi env set tường minh `PROVIDER_CIRCUIT_V2_ENABLED=true` (giống budget).
- Kiểm tra per-call (không cache).
- Off ⇒ no-op: record không chạm Redis/DB; `is_circuit_open` False; `classify` vẫn chạy (pure).

### 2.10 Atomicity

- Dùng Lua script cho record transition (như S1) hoặc Redis transaction `WATCH/MULTI`; khuyến nghị Lua để đảm bảo atomic dưới đa tiến trình.
- `_get_redis_client()` reuse pattern S1 (lazy, timeout 2s, decode_responses=True, reset giữa test).
- `_reset_redis_client()` cho test.

## 3. Wiring

### 3.1 Intraday realtime

- `_fetch_intraday_frame` đã gọi `_circuit_record_provider` (warm cache) — giữ.
- Thêm provider-level health:
  - success path: `record_provider_success(source, latency_ms=elapsed, domain='realtime')` (hoặc domain phù hợp source) — hiện tại chưa gọi. Thêm.
  - empty path: **không** gọi failure (giữ N8). Có thể gọi `record_provider_outcome(source, domain='realtime', outcome='empty')` no-op state (chỉ metric).
  - exception path: `record_provider_failure(source, str(exc), rate_limited=..., domain='realtime', error_class=classify(...))`.
- `_circuit_open_provider` warm cache vẫn skip trước; provider-level `is_circuit_open(source, domain='realtime')` cũng check (kết hợp).
- Empty không poison (AC5).

### 3.2 DNSE backfill

- `backfill_intraday_tick_system`:
  - success: `record_provider_success('DNSE', latency_ms=..., domain='intraday_history')`.
  - empty ticks: record outcome empty (no failure).
  - `DnseRateLimitError`: `record_provider_failure('DNSE', ..., domain='intraday_history', error_class='rate_limited')`.
  - `ProviderBudgetExhausted`: error_class `rate_limited` (hoặc quota? budget exhausted → rate_limited) — ghi rõ.
  - other exception: classify.
- `fetch_intraday_tape_history` có thể gọi health ở adapter layer; để tránh double-count, chọn một nơi (backfill task) ghi outcome tổng, adapter chỉ record budget. Plan: adapter `fetch_intraday_tape_history` không ghi provider health; task ghi. Wiring test patch record → assert task gọi.

### 3.3 Các path hiện có

- Daily, realtime_price, price_board, company, financials đã gọi `record_provider_*` (không domain). Cập nhật các call site truyền domain phù hợp (minimal edits) để state per-domain có ý nghĩa. Không đổi behavior.

## 4. Test plan (fail-before)

File mới: `market_data/tests/test_circuit_v2.py` (và cập nhật `test_vnbroker_provider_health.py`).

Mock layers:
- Redis: patch `market_data.vnbroker_provider_health._get_redis_client`; unit dùng fake client; atomic test dùng Redis thật DB 15 guard.
- DB: patch `VnbrokerProviderHealth.save` hoặc dùng Django TestCase.
- Config: patch `get_soc_vnbroker_config`.
- Wiring: patch `market_data.vnbroker_provider_health.record_provider_success/failure`.

Tests fail-before (phải ĐỎ trước implement):
1. `test_classify_rate_limited_429` (+ quota/auth/timeout/transport/empty) — 6 test.
2. `test_state_opens_after_threshold` (threshold=2, 2 failure → OPEN).
3. `test_half_open_single_probe_concurrent` (N=10 threads, đúng 1 acquired; others skip).
4. `test_half_open_success_closes` / `test_half_open_failure_reopens_with_backoff`.
5. `test_empty_does_not_change_state` (failures 0, state closed, save not called).
6. `test_backoff_increases_and_resets`.
7. `test_db_write_only_transition_or_flush` (mock save count: 50 success <60s → 0; transition → 1; flush ≥60s → save).
8. `test_redis_error_fallback_db_no_crash` (client raise; record/is_circuit_open không raise; log `CIRCUIT_REDIS_FALLBACK`).
9. `test_kill_switch_noop` (env false; no Redis/DB touch; is_circuit_open False).
10. `test_backward_compat_old_signature` (gọi không domain ⇒ default, không crash).
11. Wiring intraday: patch record → assert called provider/domain; empty path no failure.
12. Wiring backfill: patch record → assert called provider/domain on success/empty/rate-limit.
13. Atomic Redis real (DB 15 guard): state transitions concurrent không corrupt.
14. `get_circuit_snapshot` / payload shape không đổi (regression).

Fail-before chứng minh: chạy test trên code chưa implement ⇒ ImportError/AttributeError (đỏ). Sau implement ⇒ xanh.

## 5. Lệnh VPS (Postgres + Redis)

- Atomic/transition test trên Redis DB riêng:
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

## 6. Rollback

- Kill-switch: env `PROVIDER_CIRCUIT_V2_ENABLED=false` ⇒ no-op, circuit legacy (DB-only) thực chất tắt; nếu cần legacy behavior, revert module.
- Giữ per-(symbol,provider) warm cache không đổi.
- Nếu Redis state corrupt: xóa key `core:1:circuit:*` (và probe) để reset về closed; DB row có thể reconcile.

## 7. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode-go/subq-savant-1.4-free#max, opencode/subq-savant-1.4-free#max
```

Lessons áp dụng: [L-002 (multi-agent.md:19), L-M02 (multi-agent.md:94), L-005 (multi-agent.md:55), L-B01 (backend.md:6), L-B02 (backend.md:20), L-V01 (verification.md:10), L-V04 (verification.md:73), L-G02 (build-gates.md:19), L-M08 (multi-agent-2.md:48)].

## 8. CHƯA XÁC MINH / cần đo

- Atomic transition dưới đa tiến trình thực tế (chưa chạy).
- Flush 60s tuning (có thể điều chỉnh).
- Backoff max/cooldown base từ SOC thực tế.
- Regression baseline pre-existing (chưa chạy).
- Post-deploy Redis key shape `core:1:circuit:*` (CHƯA CHẠY).
- Console payload shape sau deploy (CHƯA CHẠY).

## 9. GBrain writeback

GBrain writeback: none (planning slice, no durable fact mới ngoài plan).

## 10. Phản biện B3 (tham chiếu ngắn)

Chi tiết objection và ánh xạ nằm trong evidence (sẽ tạo khi B3):
- `docs/evidence/circuit-v2-0120/B3-*.md`.
Spec duy nhất trong thân plan là các mục §1-§9; §10 không chứa spec thứ hai.
