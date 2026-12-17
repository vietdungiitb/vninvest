# PLAN: PROVIDER-BUDGET-0120 — S1 Budget chung + Priority Reserve (DNSE-primary)

> Slice ID: `PROVIDER-BUDGET-0120` · Branch: `feat/provider-budget-0120` · Claim: `PROVIDER-BUDGET-0120` (CAS in-progress, heartbeat đầu phiên).
> Tác giả plan: planner Tier-E `opencode-go/beam-contributor#max`. Chỉ planning, **KHÔNG sửa source**.
> Bối cảnh: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` rev2 §7.2; Binding Directive mục 5 dòng S1; predecessor `docs/PLAN_DNSE_MEASURE_0120.md`, `docs/PLAN_INGEST_VCI_GUARD_1216.md`.
> Mục tiêu: một ngân sách request dùng chung theo provider + sub-bucket DNSE, Lua atomic, priority reserve 35%, Redis-down local cap 20%, wire mọi entrypoint REST, kill-switch, SOC seed. **Không làm** circuit v2 (S2), WS (S3), routing (S4), đổi interval jobs.

## 0. Phạm vi & bằng chứng đã tự mở đọc

**Bằng chứng (HEAD đầu phiên `6f5892698`, worktree sạch):**

| # | Claim | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | `get_soc_vnbroker_config()` | `vnbroker_provider_health.py:63-86` | khớp — đọc ServiceConfig current, fallback default |
| 2 | default config 60 rpm / burst 10 | `vnbroker_provider_health.py:46-60`, `domain_configs/vnbroker.py:147-148` | khớp |
| 3 | per_provider_config schema | `domain_configs/vnbroker.py:74-122, 134, 207-210` | khớp — hiện CHƯA có sub_buckets / reserve |
| 4 | CACHES Redis db 1 + KEY_PREFIX core | `vninvest_core/settings.py:483, 504-511` | khớp |
| 5 | TESTING → LocMem | `vninvest_core/settings.py:523-535` | khớp |
| 6 | entrypoint fetch_daily_history | `vnbroker_adapter.py:896` | khớp |
| 7 | entrypoint _fetch_intraday_frame | `vnbroker_adapter.py:283` | khớp |
| 8 | entrypoint fetch_price_board_snapshots_batch | `vnbroker_adapter.py:724` | khớp |
| 9 | entrypoint fetch_realtime_price | `vnbroker_adapter.py:651` | khớp |
| 10 | entrypoint fetch_intraday_tape_history | `vnbroker_adapter.py:1348` | khớp |
| 11 | phân trang tape raw trades | `vnbroker_adapter.py:1311-1345` | khớp — loop tối đa 500 page, mỗi page 1 HTTP |
| 12 | provider_metrics domains | `provider_metrics.py:21-22` | khớp |
| 13 | Redis lib version | python redis 8.1.0 | khớp |
| 14 | ServiceConfig model | `service_ops/models.py:59-98` | khớp — is_current, save() mark old false |

**Non-goals (KHÔNG làm trong S1):** circuit v2 Redis (S2), WS subscriber (S3), routing dict (S4), thay đổi interval beat jobs (S6), credential resolver (S5a). Không sửa engine/widget.

## 1. Mục tiêu + AC (Given/When/Then)

- **AC1 (Lua atomic, đa tiến trình):** Given Redis thật DB riêng, capacity burst `B`, When `N` thread/process gọi `acquire(provider, ...)` đồng thời (N > B, ví dụ 50 vs 10), Then tổng số lần trả `True` ≤ `B + ceil(rate*elapsed)` (elapsed đo thật); control case 1 thread trả True đúng B lần đầu; key TTL > 0.
- **AC2 (Priority reserve):** Given bucket capacity 10, reserve 35% (= 3 token), When đã cấp 7 token (remaining 3 ≤ reserve) và priority `backfill`, Then `acquire(..., priority='backfill')` trả `False`; When priority `realtime` với remaining 3, Then trả `True` (dùng vùng reserve) cho đến khi remaining 0.
- **AC3 (Redis-down):** Given `_redis_client().eval` raise (mock), When gọi `acquire` 3 lần liên tiếp với capacity burst 10 (local cap 20% = 2), Then 2 lần đầu `True`, lần 3 `False`; và log chứa `BUDGET_REDIS_FALLBACK` (throttled, không spam).
- **AC4 (SOC config có hiệu lực):** Given `get_soc_vnbroker_config()` trả config với `per_provider_config['dnse'].sub_buckets['trades'].requests_per_minute=10, burst_limit=2` (sau invalidate cache), When gọi `acquire('dnse', domain='trades')` 3 lần, Then 2 lần `True`, lần 3 `False`. Seed command idempotent: chạy 2 lần → config payload ổn định (diff rỗng).
- **AC5 (Wire):** Given patch `market_data.provider_budget.acquire` (hoặc `market_data.vnbroker_adapter.acquire_provider_budget`), When gọi `fetch_daily_history('VNM', source='VCI')` và `_fetch_intraday_frame('VNM')`, Then `acquire` được gọi với `('vci', 'daily', 'normal')` (hoặc provider thực tế) và `('dnse'/'vci', 'intraday', 'realtime')` đúng; và `fetch_intraday_tape_history` 2 page → `acquire` được gọi **2 lần** (mỗi page = 1 token). Không acquire cho đường WebSocket (không có WS trong scope).
- **AC6 (Không treo warm loop):** Given bucket cạn và `timeout=0` (hoặc None), When gọi `acquire`, Then trả `False` trong < 0.1s (không sleep); với `timeout=0.05`, chờ ≤ 0.1s rồi trả `False`. Không raise.
- **AC7 (Regression):** Toàn bộ suite `market_data` + `data_ingest` + `service_ops` pass trên VPS Postgres; baseline pre-existing không regression.
- **AC8 (Log count theo provider):** `provider_metrics` có sẵn tiếp tục ghi; budget emit log `PROVIDER_BUDGET_EXCEEDED`/`BUDGET_REDIS_FALLBACK` không chứa secret (caplog assert không có api_key/api_secret). Throttled để tránh flood.

## 2. Kiến trúc & API contract

### 2.1 Module mới `market_data/provider_budget.py`

```python
def acquire(
    provider: str,
    domain: str | None = None,
    priority: str = 'normal',
    timeout: float | int | None = 0,
) -> bool: ...
```

- `provider`: 'VCI'/'KBS'/'DNSE'/'SSI' (case-insensitive).
- `domain`: canonical domain string (daily, intraday, intraday_tape_history, price_board, realtime_price, company, financials, meta, ohlc, trades). `None` → bucket cấp provider (cho DNSE là `dnse` tổng).
- `priority`: 'realtime'/'catchup'/'catch-up'/'high' ⇒ được dùng vùng reserve; các giá trị khác (normal/backfill/bulk/low) ⇒ bị từ chối khi remaining ≤ reserve.
- `timeout`: 0/None ⇒ non-blocking; >0 ⇒ chờ tối đa `min(timeout, MAX_ACQUIRE_WAIT_SECONDS=2.0)s` với sleep 50ms. Không bao giờ chờ vô hạn.
- Kill-switch: env `PROVIDER_BUDGET_ENABLED` (default true). Nếu false ⇒ `acquire` trả `True` ngay (no-op), không chạm Redis.
- Fail-open có trần: Redis lỗi ⇒ local in-process limiter trần 20% (capacity = burst*0.2 min 1; rate = rpm*0.2/60) + log `BUDGET_REDIS_FALLBACK` (throttled 60s/process). Nếu local từ chối ⇒ trả `False`.
- Không raise.

### 2.2 Bucket key

- Prefix mặc định `core:1` (khớp Django cache KEY_PREFIX/VERSION; override env `PROVIDER_BUDGET_KEY_PREFIX`, rỗng ⇒ không prefix).
- Key vật lý: `{prefix}:budget:{bucket}` (nếu prefix rỗng: `budget:{bucket}`).
- bucket:
  - non-DNSE provider ⇒ `{provider.lower()}` (vci/kbs/ssi) ⇒ key `...:budget:vci`.
  - DNSE + domain map sub-bucket ⇒ `dnse:{trades|ohlc|meta}` ⇒ key `...:budget:dnse:trades`.
  - DNSE + domain None/unmapped ⇒ `dnse` ⇒ key `...:budget:dnse`.

Mapping domain → sub-bucket (DNSE):

| domain | sub-bucket |
|---|---|
| trades, intraday, intraday_tape, intraday_tape_history, realtime_price | trades |
| daily, ohlc, history | ohlc |
| meta, company, financials, index, session, instruments, foreign | meta |

### 2.3 Lua script (atomic token bucket)

State trong Redis Hash `{key}` fields: `tokens` (float string), `last` (unix seconds float). Script:

```
-- KEYS[1]=key
-- ARGV[1]=capacity (int)
-- ARGV[2]=rate_per_sec (float)
-- ARGV[3]=now (float seconds)
-- ARGV[4]=requested (int, =1)
-- ARGV[5]=reserve (int tokens)
-- ARGV[6]=priority (string)
-- ARGV[7]=ttl (int seconds)
local tokens = tonumber(redis.call('HGET', KEYS[1], 'tokens'))
local last = tonumber(redis.call('HGET', KEYS[1], 'last'))
if tokens == nil then tokens = ARGV[1]; last = ARGV[3] end
local elapsed = ARGV[3] - last
if elapsed < 0 then elapsed = 0 end
tokens = math.min(tonumber(ARGV[1]), tokens + elapsed * tonumber(ARGV[2]))
local reserve = tonumber(ARGV[5])
local prio = ARGV[6]
local is_protected = (prio == 'realtime' or prio == 'catchup' or prio == 'catch-up' or prio == 'high')
local granted = 0
if is_protected then
  if tokens >= tonumber(ARGV[4]) then granted = 1 end
else
  if tokens - tonumber(ARGV[4]) > reserve then granted = 1 end
end
if granted == 1 then tokens = tokens - tonumber(ARGV[4]) end
redis.call('HSET', KEYS[1], 'tokens', tokens, 'last', ARGV[3])
redis.call('EXPIRE', KEYS[1], ARGV[7])
return granted
```

Quy tắc reserve: non-protected bị từ chối khi `tokens - requested <= reserve` (tức remaining sau cấp ≤ reserve). Protected được cấp khi `tokens >= requested`. TTL = max(120, 2*window) giây để key không mồ côi.

Rate refill = rpm/60.0. Capacity = burst_limit. Reserve = floor(capacity * reserve_percent / 100) (default 35).

### 2.4 Config cache

- `_load_config()` gọi `get_soc_vnbroker_config()` và cache kết quả trong module `_CONFIG_CACHE` với TTL 45s (trong khoảng 30–60s). Cung cấp `_invalidate_config_cache()` cho test/ops.
- Đọc:
  - top-level `requests_per_minute` (default 60), `burst_limit` (default 10), `priority_reserve_percent` (default 35).
  - `per_provider_config[provider]`: `requests_per_minute`, `burst_limit`, `priority_reserve_percent`, `sub_buckets`.
  - sub-bucket config: `per_provider_config[provider].sub_buckets[sub]` với `requests_per_minute`, `burst_limit`, `priority_reserve_percent`.

Hàm `_bucket_config(provider, bucket, cfg)`:
- Nếu provider dnse và bucket `dnse:{sub}`: lấy `per_provider_config['dnse'].sub_buckets[sub]`; nếu thiếu ⇒ fallback top-level dnse config.
- Nếu bucket cấp provider (dnse hoặc vci/kbs/ssi): lấy `per_provider_config[provider]`; nếu thiếu ⇒ top-level config.

### 2.5 Local fallback limiter

- `_LocalTokenBucket` in-process, thread-safe (`threading.Lock`), dict keyed by bucket.
- capacity = max(1, int(burst * 0.2)), rate = max(0.01, rpm * 0.2 / 60.0).
- `_local_allow(bucket, capacity, rate)` refill theo monotonic clock, trả bool.
- Warning `BUDGET_REDIS_FALLBACK` throttle 60s/process qua `_last_fallback_warn`.

## 3. Thay đổi schema SOC (để sub_buckets + reserve có hiệu lực)

`service_ops/domain_configs/vnbroker.py`:
- `VnbrokerProviderConfig` thêm:
  - `sub_buckets: dict[str, VnbrokerProviderConfig]` (hoặc `dict[str, dict]`); parse/from_dict/to_dict/validate.
  - `priority_reserve_percent: int | None`.
- `VnbrokerDomainConfig` thêm top-level `priority_reserve_percent: int = 35` (optional; default 35).
- Validate: sub-bucket rpm/burst >= 1 nếu có; reserve 0..100.
- Backward compatible: config cũ không có field ⇒ `{}` / None.

## 4. SOC seed (management command idempotent)

Tạo `market_data/management/commands/seed_provider_budget.py` (hoặc service_ops). Hành vi:
- Lấy `ServiceDefinition` key `vnbroker_quote` (get_registered_service).
- Lấy current `ServiceConfig` nếu có; nếu chưa có ⇒ tạo.
- Build payload từ current config (để không mất field khác) rồi override:
  - top-level: `requests_per_minute=500`, `burst_limit=80`, `priority_reserve_percent=35`.
  - `per_provider_config`:
    - `dnse`: `{requests_per_minute:500, burst_limit:80, priority_reserve_percent:35, sub_buckets:{trades:{requests_per_minute:120,burst_limit:20,priority_reserve_percent:35}, ohlc:{requests_per_minute:400,burst_limit:60}, meta:{requests_per_minute:12,burst_limit:5}}}`
    - `vci`: `{requests_per_minute:240, burst_limit:40}`
    - `kbs`: `{requests_per_minute:180, burst_limit:30}`
- Validate bằng `VnbrokerDomainConfig.from_dict(payload).validate()`; nếu lỗi ⇒ abort (exit code != 0), không lưu.
- Tạo `ServiceConfig(service=..., config_payload=payload, is_current=True, applied_by='seed_provider_budget', change_reason='PROVIDER-BUDGET-0120 seed (CHƯA ĐO, điều chỉnh sau S0)')`. Save ⇒ old current bị mark false.
- Idempotent: chạy lại ⇒ payload ổn định (so sánh JSON trước/sau; nếu giống, skip tạo row mới? Either create new row is okay but idempotent means final state same. Để tránh rác, nếu payload bằng current ⇒ print "no change" và exit 0 không tạo row).
- Ghi rõ đây là **số đề xuất CHƯA ĐO**, điều chỉnh sau S0.

Chạy lúc nào: sau merge/deploy staging, trước khi bật traffic; có thể chạy local/staging. Verify bằng `get_soc_vnbroker_config()`.

## 5. Wiring (vnbroker_adapter.py)

Lazy import để tránh circular:
```python
def _acquire_budget(provider, domain, priority, **kw):
    try:
        from market_data.provider_budget import acquire as _acq
    except Exception:
        return True
    return _acq(provider, domain=domain, priority=priority, **kw)
```
Hoặc expose `acquire_provider_budget` trong adapter namespace cho test patch. Plan: adapter import `from market_data.provider_budget import acquire as acquire_provider_budget` ở top-level trong try/except; test patch `market_data.vnbroker_adapter.acquire_provider_budget`.

Điểm gọi:

| Entrypoint | Vị trí | provider/domain/priority | Token count |
|---|---|---|---|
| fetch_daily_history | trước mỗi `current_source` HTTP (sau circuit check) | `{source}/daily/normal` | 1/request |
| _fetch_intraday_frame | trước mỗi source HTTP | `{source}/intraday/realtime` | 1/request |
| fetch_price_board_snapshots_batch | trước mỗi provider `fetch_multiple` | `{provider}/price_board/realtime` | 1/request (không theo symbol) |
| fetch_realtime_price | trước quote call | `{source}/realtime_price/realtime` | 1/request |
| fetch_intraday_tape_history | trong `_fetch_dnse_raw_trades` mỗi page trước `get_trades`; và trước fallback `q.intraday(...)` | `dnse/trades/backfill` | 1/page (mỗi HTTP = 1 token) |

Nếu `acquire` trả `False`:
- fetch_daily_history: `continue` source (coi như rate-limited, không gọi HTTP).
- _fetch_intraday_frame: `continue` source.
- fetch_price_board batch: `continue` provider.
- fetch_realtime_price: return `None`.
- tape history: dừng pagination (break) và trả records đã thu; log `PROVIDER_BUDGET_EXCEEDED`.

Không acquire cho WebSocket (không có WS trong scope S1).

## 6. Priority reserve & hành vi khi cạn

- Reserve 35% token cho `realtime`/`catchup` (và alias catch-up/high). Các priority khác (normal/backfill/bulk/low) bị từ chối khi remaining ≤ reserve.
- Hằng số `PRIORITY_RESERVE_PERCENT_DEFAULT = 35` (configurable env `PROVIDER_BUDGET_PRIORITY_RESERVE_PERCENT` và SOC config `priority_reserve_percent` / per-bucket).
- Khi cạn:
  - Mặc định non-blocking: trả `False`, caller skip/fallback/return empty. Không raise.
  - Nếu caller truyền `timeout>0`: chờ tối đa `min(timeout, 2.0)s` (poll 50ms) rồi trả `False` nếu vẫn cạn.
  - Không bao giờ block warm loop > 2s.

## 7. Test plan (fail-before)

File mới: `market_data/tests/test_provider_budget.py`. Mock layer:
- Redis: patch `market_data.provider_budget._redis_client`. Unit test dùng fake client raise/return; atomic test dùng Redis thật DB 15.
- Config: patch `market_data.provider_budget.get_soc_vnbroker_config` hoặc `_load_config`; gọi `_invalidate_config_cache()`.
- Wiring: patch `market_data.vnbroker_adapter.acquire_provider_budget`.

Tests fail-before (phải ĐỎ trên code cũ):
1. `test_acquire_lua_atomic_does_not_exceed_capacity` — real Redis DB 15, 50 threads, capacity 10, assert granted ≤ 10 (+ refill).
2. `test_priority_reserve_backfill_rejected_when_remaining_le_reserve`.
3. `test_priority_reserve_realtime_granted_in_reserved_zone`.
4. `test_redis_down_local_cap_20_percent`.
5. `test_redis_down_emits_budget_redis_fallback_warning` (caplog).
6. `test_config_change_reflects_rpm`.
7. `test_kill_switch_disabled_is_noop` (env false ⇒ True, không chạm Redis).
8. `test_acquire_timeout_does_not_hang_warm_loop` (elapsed < 0.1s/0.2s).
9. `test_wire_daily_history_calls_acquire` (patch acquire; assert called with ('vci'/'dnse','daily','normal')).
10. `test_wire_intraday_frame_calls_acquire`.
11. `test_tape_history_two_pages_two_acquires`.
12. `test_seed_command_idempotent` (management command).
13. `test_no_secret_in_budget_logs` (caplog không chứa secret).

Fail-before chứng minh: chạy test trên code chưa implement ⇒ ImportError/AttributeError (đỏ). Sau implement ⇒ xanh.

## 8. Lệnh VPS (Postgres + Redis)

- Chạy test atomic trên Redis DB riêng:
```
redis-cli -n 15 FLUSHDB
REDIS_URL=redis://localhost:6379/15 PROVIDER_BUDGET_ENABLED=true \
  python manage.py test market_data.tests.test_provider_budget -v 2
```
- Chạy regression:
```
python manage.py test market_data data_ingest service_ops -v 2
```
- DB tạm (nếu cần): `CREATE DATABASE vninvest_budget_test;` / teardown `DROP DATABASE vninvest_budget_test WITH (FORCE);` (L-M08 dọn sạch).
- Waiver push (nếu pre-push gate drift): `SKIP_PRE_PUSH_GATE=1` + ghi lý do trong commit body (L-M07).

## 9. Rollback

- Kill-switch: env `PROVIDER_BUDGET_ENABLED=false` ⇒ acquire no-op, không chạm Redis. Revert wire nếu cần.
- Seed: tạo config mới không override? Rollback bằng cách apply config cũ hoặc set rpm về default qua SOC. Không xóa code.

## 10. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode-go/subq-savant-1.4-free#max, opencode/subq-savant-1.4-free#max
```

Lessons áp dụng: [L-002 (multi-agent.md:19), L-M02 (multi-agent.md:94), L-005 (multi-agent.md:55), L-B01 (backend.md:6), L-B02 (backend.md:20), L-V01 (verification.md:10), L-V04 (verification.md:73), L-G02 (build-gates.md:19), L-M08 (multi-agent-2.md:48)].

## 11. CHƯA XÁC MINH / cần đo

- Số rpm/burst là đề xuất CHƯA ĐO (điều chỉnh sau S0).
- Redis topology multi-process trên VPS (atomic test chưa chạy).
- Priority classification cho `_fetch_intraday_frame` (realtime) vs backfill caller chưa đo.
- Whether `core:1:` prefix khớp mọi deployment (env override).
- AC7 regression baseline chưa chạy.

## 12. GBrain writeback

GBrain writeback: none (planning slice, no durable fact mới ngoài plan).

## 13. Phản biện B3 (vòng 1) — ánh xạ objection → vị trí plan (rev)

Bác bỏ: **không bác bỏ objection nào** — tất cả được chấp nhận và đóng trong rev này (ghi rõ vị trí). Minor m1-m13 đóng phần lớn; phần nào để B6/B7 ghi `CHƯA CHẠY`/`CHƯA ĐO` theo L-G02.

| Objection | Loại | Đóng ở |
|---|---|---|
| O1 token phải đếm theo HTTP thật | Major | §5 (bảng đếm token per entrypoint) + §7 (test assert HTTP not called) |
| O2 tape partial không được im lặng | Major | §5 (raise `ProviderBudgetExhausted`, caller không enrichment/purge) |
| O3 TESTING/isolation | Major | §2.1 (no-op khi TESTING), §8 (Redis db 15 + guard), §7 |
| O4 default-off trước seed | Major | §4 (deploy order: flag false → seed → verify → enable) |
| O5 quota/24h + 403 | Major | §2.6 (quota ngày + 403 handling) + AC9 |
| O6 Redis client timeout/pool/singleton + local cap caveat | Major | §2.1, §2.5 (singleton, socket timeout) + caveat aggregate |
| O7 priority caller-controlled | Major | §6 (bảng caller→priority) |
| O8 wiring test 5 entrypoint + acquire=False | Major | §7 (test list mở rộng) |
| O9 seed --dry-run/--force | Minor→Major | §4 (CLI flags) |
| O10 scope company/financials | Minor→Major | §5 (thêm 3 entrypoint) |
| R1-R11, m1-m13 | Minor/Reservation | §7, §8, §11 (ghi CHƯA XÁC MINH/CHƯA CHẠY) |

### 13.1 Token counting per HTTP (O1, O3 subq)

Bảng đếm token (mỗi outbound HTTP attempt = 1 token; SDK paginate nội bộ = N token theo số page thực tế):

| Entrypoint | HTTP thật | Token count | Priority mặc định |
|---|---|---|---|
| fetch_daily_history | 1 HTTP/symbol (VCI/KBS history) | 1/symbol | normal |
| _fetch_intraday_frame | 1 HTTP/symbol/source | 1/symbol/source | normal (caller override) |
| fetch_price_board_snapshots_batch | `fetch_multiple` = 1 HTTP/symbol (max_concurrency 8) | 1/symbol (không phải 1 batch) | normal |
| fetch_realtime_price | lookback loop (0,3,7,30) → tối đa 4 HTTP | 1/token mỗi lần thử (cap lookback configurable) | realtime |
| fetch_intraday_tape_history | 1 HTTP/page (get_trades) + fallback q.intraday | 1/page | backfill |
| fetch_company_info | 4 method → 4 HTTP | 1/method | normal |
| fetch_company_financials | 5 method → 5 HTTP | 1/method | normal |
| get_company_financials_response | wrapper → reuse fetch_company_financials | 0 (không acquire thêm) | normal |

Ghi chú: nếu SDK không lộ số HTTP (VCI intraday, `fetch_multiple`), đếm theo symbol/attempt là xấp xỉ; evidence ghi `CHƯA ĐO` và so sánh với `provider_metrics`.

### 13.2 Tape partial (O2)

Khi budget cạn giữa pagination, `fetch_intraday_tape_history` phải **raise** `ProviderBudgetExhausted` (retryable, tương tự `DnseRateLimitError`) thay vì trả partial. Caller `backfill_intraday_tick_system`:
- không purge/upsert/enrichment trên partial;
- không đánh dấu full;
- Celery retry theo backoff 5/10/20 phút (đã có).
Test: positive (partial → exception) + negative (full → list, không exception) (L-V04).

### 13.3 TESTING / isolation (O3)

- `acquire` no-op (trả True) khi env `PROVIDER_BUDGET_ENABLED=false` **hoặc** Django setting `TESTING=True`/`DJANGO_TEST` truthy. Kiểm tra per-call, không cache lác import.
- Atomic/integration test dùng Redis DB 15 với guard: nếu `REDIS_URL` không kết thúc `/15` → skip + ghi `CHƯA CHẠY` (L-G02), không chạm db 1.
- Local fallback bucket state reset giữa test (fixture autouse clear `_LOCAL_BUCKETS`).

### 13.4 Deploy order (O4)

1. Deploy với `PROVIDER_BUDGET_ENABLED=false`.
2. Chạy `seed_provider_budget --dry-run` → review diff.
3. Chạy `seed_provider_budget --force` (ghi log change_reason).
4. Verify `get_soc_vnbroker_config()` + `_invalidate_config_cache()`.
5. Set `PROVIDER_BUDGET_ENABLED=true` và restart.
6. Verify Redis key thật `core:1:budget:*` + sub-bucket `dnse:trades` (ghi `CHƯA CHẠY` cho đến khi chạy staging).

### 13.5 Quota ngày + 403 (O5)

- Thêm config `quota_per_day` per bucket (default None = không enforce).
- Key `{prefix}:budget:{bucket}:day` TTL 86400s; acquire kiểm tra cả rate bucket và day quota; nếu day quota cạn → trả False.
- 403/OA-401 handling thuộc S2 circuit, nhưng budget expose helper `report_quota_exhausted(provider, bucket)` để caller đánh dấu cooldown (không retry). Ghi rõ S2 sẽ wire.

### 13.6 Redis client (O6)

- Singleton client module-level với `socket_connect_timeout=2`, `socket_timeout=2`, retry on timeout.
- Local cap là **per-worker** (20% burst/rpm); tổng fallback = N×20%. Ghi rõ caveat: khi N>5 có thể vượt tràn provider; chấp nhận hoặc giảm % theo số worker ước tính. Ghi `CHƯA ĐO` maxmemory-policy.

### 13.7 Priority caller-controlled (O7)

Bảng caller → priority (default `normal` nếu không khai báo):

| Caller | Priority |
|---|---|
| user-facing realtime price/board | realtime |
| catch-up materializer | catchup |
| warm/prefetch nền | normal |
| backfill intraday tick | backfill |
| bulk historical | bulk |

Priority là tham số caller; entrypoint không tự nâng cấp. Reserve chỉ bảo vệ realtime/catchup.

### 13.8 Seed flags (O9)

CLI: `seed_provider_budget [--dry-run] [--force]`.
- Mặc định `--dry-run`: in diff, không ghi.
- `--force`: ghi đè config operator (tạo current mới).
- Nếu payload == current: skip, exit 0.
- Deep-merge field (không nuốt timeout/max_retries operator).

### 13.9 Scope company/financials (O10)

Thêm `fetch_company_info`, `fetch_company_financials`, `get_company_financials_response` vào wiring với domain company/financials, priority normal. Nếu không wire, xóa domain khỏi mapping S1 (ghi non-goal). Chọn wire để giữ "mọi entrypoint REST".

### 13.10 Test plan mở rộng (O8, R1-R11)

Tests fail-before phải ĐỎ trước implement:
1. Atomic real Redis (db 15 guard) — granted ≤ B + ceil(rate*elapsed); control 1 thread.
2. Priority reserve backfill/realtime.
3. Redis-down local cap 20%.
4. Redis-down warning caplog.
5. Config change reflects rpm (invalidate cache).
6. Kill-switch no-op (env + TESTING).
7. Timeout không treo.
8. Wire daily (patch acquire; assert called + HTTP mocked not called khi acquire False).
9. Wire intraday.
10. Wire price_board.
11. Wire realtime_price.
12. Wire tape 2 pages → 2 acquire; partial → exception.
13. Wire company_info (4 method → 4 acquire).
14. Seed idempotent + --dry-run/--force.
15. No secret in logs.
16. Quota/day counter (AC9).
17. Priority caller table (mock).

### 13.11 AC9 (quota ngày) + AC10 (latency hot path)

- AC9: Given quota_per_day=5, When acquire 6 lần trong ngày, Then 5 True, 6 False; reset sau TTL 86400.
- AC10: p95 acquire < 5ms với 50 thread trên Redis VPS; nếu chưa đo → ghi `CHƯA ĐO` (L-G02).

### 13.12 DoD / đóng phi (m13)

- Merge `--ff-only`, không squash; ledger entry; claim done; handoff đủ 6 mục; worktree sạch; `HEAD == origin/dev`.
- Post-deploy verify Redis key `core:1:budget:*` + sub-bucket + priority; ghi `CHƯA CHẠY` cho đến khi chạy staging (L-G02).
- Rollback: flag false + seed config còn lại là vô hại; seed rollback = tạo current mới từ payload cũ + verify.

### 13.13 Lessons bổ sung

Lessons áp dụng thêm: [L-M05 (multi-agent-2.md:6), L-M07 (multi-agent-2.md:34), L-T01 (tooling-traps.md:44)].

### 13.14 CHƯA XÁC MINH mới

- maxmemory-policy Redis staging (m5).
- Version redis thật trên VPS (m11) — requirements pin 6.x.
- Số HTTP thật trong SDK (VCI intraday, fetch_multiple) (m3).
- Priority classification warm loop thực tế (m2).
- AC10 latency hot path (m4).
