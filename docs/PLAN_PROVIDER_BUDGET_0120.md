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
| 3 | per_provider_config schema | `domain_configs/vnbroker.py:74-122, 134, 207-210` | khớp — hiện CHƯA có sub_buckets / reserve / quota_per_day |
| 4 | CACHES Redis db 1 + KEY_PREFIX core | `vninvest_core/settings.py:483, 504-511` | khớp |
| 5 | TESTING → LocMem (settings.TESTING) | `vninvest_core/settings.py:22-28, 523-535` | khớp |
| 6 | entrypoint fetch_daily_history | `vnbroker_adapter.py:896` | khớp |
| 7 | entrypoint _fetch_intraday_frame | `vnbroker_adapter.py:283` | khớp |
| 8 | entrypoint fetch_price_board_snapshots_batch | `vnbroker_adapter.py:724` | khớp |
| 9 | entrypoint fetch_realtime_price | `vnbroker_adapter.py:651` | khớp |
| 10 | entrypoint fetch_intraday_tape_history | `vnbroker_adapter.py:1348` | khớp |
| 11 | phân trang tape raw trades | `vnbroker_adapter.py:1311-1345` | khớp — loop tối đa 500 page, mỗi page 1 HTTP |
| 12 | fetch_company_info / financials | `vnbroker_adapter.py:1516, 1603, 1772` | khớp (3 method financials: :1615, :1628, :1641) |
| 13 | provider_metrics domains | `provider_metrics.py:21-22` | khớp |
| 14 | Redis lib version | `packages/core/backend/requirements.txt:9` pin `redis>=6.1.0,<7.0` | CHƯA KIỂM trên VPS |
| 15 | ServiceConfig model | `service_ops/models.py:59-98` | khớp — is_current, save() mark old false |
| 16 | settings.TESTING flag | `vninvest_core/settings.py:22-28` | khớp |

**Non-goals (KHÔNG làm trong S1):** circuit v2 Redis (S2), WS subscriber (S3), routing dict (S4), thay đổi interval beat jobs (S6), credential resolver (S5a). Không sửa engine/widget.

## 1. Mục tiêu + AC (Given/When/Then)

- **AC1 (Lua atomic, đa tiến trình):** Given Redis thật DB riêng, capacity burst `B`, When `N` thread/process gọi `acquire(provider, ...)` đồng thời (N > B, ví dụ 50 vs 10), Then tổng số lần trả `True` ≤ `B + ceil(rate*elapsed)` (elapsed đo thật); control case 1 thread trả True đúng B lần đầu; key TTL > 0.
- **AC2 (Priority reserve):** Given bucket capacity 10, reserve 35% (= 3 token), When đã cấp 7 token (remaining 3 ≤ reserve) và priority `backfill`, Then `acquire(..., priority='backfill')` trả `False`; When priority `realtime` với remaining 3, Then trả `True` (dùng vùng reserve) cho đến khi remaining 0.
- **AC3 (Redis-down):** Given Redis client raise (mock), When gọi `acquire` 3 lần liên tiếp với capacity burst 10 (local cap 20% = 2), Then 2 lần đầu `True`, lần 3 `False`; và log chứa `BUDGET_REDIS_FALLBACK` (throttled, không spam).
- **AC4 (SOC config có hiệu lực):** Given `get_soc_vnbroker_config()` trả config với `per_provider_config['dnse'].sub_buckets['trades'].requests_per_minute=10, burst_limit=2` (sau invalidate cache), When gọi `acquire('dnse', domain='trades')` 3 lần, Then 2 lần `True`, lần 3 `False`. Seed command idempotent: chạy 2 lần → config payload ổn định (diff rỗng).
- **AC5 (Wire):** Given patch `market_data.provider_budget.acquire` (hoặc `market_data.vnbroker_adapter.acquire_provider_budget`), When gọi `fetch_daily_history('VNM', source='VCI')`, `_fetch_intraday_frame('VNM')`, `fetch_price_board_snapshots_batch(['VNM'])`, `fetch_realtime_price('VNM')`, `fetch_company_info('VNM')`, `fetch_company_financials('VNM')`, Then `acquire` được gọi đúng provider/domain/priority; và `fetch_intraday_tape_history` 2 page → `acquire` được gọi **2 lần**. Khi acquire=False, HTTP không được gọi và tape raise `ProviderBudgetExhausted`.
- **AC6 (Không treo warm loop):** Given bucket cạn và `timeout=0` (hoặc None), When gọi `acquire`, Then trả `False` trong < 0.1s (không sleep); với `timeout=0.05`, chờ ≤ 0.1s rồi trả `False`. Không raise. Latency hot path ghi `CHƯA ĐO` nếu chưa đo (L-G02).
- **AC7 (Regression):** Toàn bộ suite `market_data` + `data_ingest` + `service_ops` pass trên VPS Postgres; baseline pre-existing không regression (ghi sha + tên test).
- **AC8 (Log count theo provider):** `provider_metrics` có sẵn tiếp tục ghi; budget emit log `PROVIDER_BUDGET_EXCEEDED`/`BUDGET_REDIS_FALLBACK` không chứa secret (caplog assert không có api_key/api_secret). Throttled để tránh flood.
- **AC9 (Quota ngày):** Given `quota_per_day=5`, When acquire 6 lần trong ngày, Then 5 True, 6 False; TTL key day không reset mỗi call; counter chỉ tăng khi GRANT (không tăng khi bị rate chặn).
- **AC10 (Latency hot path):** p95 acquire < 5ms với 50 thread trên Redis VPS; nếu chưa đo → ghi `CHƯA ĐO` (L-G02).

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
- Testing override: no-op khi `settings.TESTING=True` **trừ khi** `PROVIDER_BUDGET_ENABLED=true` được set tường minh (env/override) cho test budget; hoặc test dùng Redis riêng (db15/fake). Kiểm tra per-call, không cache lác import.
- Fail-open có trần: Redis lỗi ⇒ local in-process limiter trần 20% (capacity = burst*0.2 min 1; rate = rpm*0.2/60) + log `BUDGET_REDIS_FALLBACK` (throttled 60s/process). Nếu local từ chối ⇒ trả `False`.
- Không raise (trừ tape history raise `ProviderBudgetExhausted` ở caller, không trong acquire).

### 2.2 Bucket key

- Prefix mặc định `core:1` (khớp Django cache KEY_PREFIX/VERSION; override env `PROVIDER_BUDGET_KEY_PREFIX`, rỗng ⇒ không prefix).
- Key vật lý: `{prefix}:budget:{bucket}` (nếu prefix rỗng: `budget:{bucket}`).
- bucket:
  - non-DNSE provider ⇒ `{provider.lower()}` (vci/kbs/ssi) ⇒ key `...:budget:vci`.
  - DNSE + domain map sub-bucket ⇒ `dnse:{trades|ohlc|meta}` ⇒ key `...:budget:dnse:trades`.
  - DNSE + domain None/unmapped ⇒ `dnse` ⇒ key `...:budget:dnse`.
  - quota ngày: `{prefix}:budget:{bucket}:day` TTL 86400s.

Mapping domain → sub-bucket (DNSE):

| domain | sub-bucket |
|---|---|
| trades, intraday, intraday_tape, intraday_tape_history, realtime_price | trades |
| daily, ohlc, history | ohlc |
| meta, company, financials, index, session, instruments, foreign | meta |

### 2.3 Lua script (atomic token bucket + quota ngày)

State trong Redis Hash `{key}` fields: `tokens`, `last`, `day_count`, `day_start`. Script atomically refill + check rate + check day quota; chỉ tăng counter khi GRANT; TTL set-on-create (không EXPIRE mỗi call). Clock lấy từ `redis.call('TIME')` để tránh skew.

```
-- KEYS[1]=rate key, KEYS[2]=day key
-- ARGV[1]=capacity, ARGV[2]=rate_per_sec, ARGV[3]=requested(1)
-- ARGV[4]=reserve, ARGV[5]=priority, ARGV[6]=day_quota (0=off)
-- ARGV[7]=day_ttl(86400), ARGV[8]=rate_ttl
local now = redis.call('TIME')
local ts = tonumber(now[1]) + tonumber(now[2])/1000000
-- rate bucket
local tokens = tonumber(redis.call('HGET', KEYS[1], 'tokens'))
local last = tonumber(redis.call('HGET', KEYS[1], 'last'))
if tokens == nil then
  tokens = ARGV[1]; last = ts
  redis.call('EXPIRE', KEYS[1], ARGV[8])
end
local elapsed = ts - last
if elapsed < 0 then elapsed = 0 end
tokens = math.min(tonumber(ARGV[1]), tokens + elapsed * tonumber(ARGV[2]))
-- day quota
local day_count = 0
if ARGV[6] ~= '0' then
  day_count = tonumber(redis.call('GET', KEYS[2]) or '0')
end
local is_protected = (ARGV[5]=='realtime' or ARGV[5]=='catchup' or ARGV[5]=='catch-up' or ARGV[5]=='high')
local granted = 0
if is_protected then
  if tokens >= tonumber(ARGV[3]) and (ARGV[6]=='0' or day_count < tonumber(ARGV[6])) then granted = 1 end
else
  if tokens - tonumber(ARGV[3]) > tonumber(ARGV[4]) and (ARGV[6]=='0' or day_count < tonumber(ARGV[6])) then granted = 1 end
end
if granted == 1 then
  tokens = tokens - tonumber(ARGV[3])
  if ARGV[6] ~= '0' then
    redis.call('INCR', KEYS[2])
    if day_count == 0 then redis.call('EXPIRE', KEYS[2], ARGV[7]) end
  end
end
redis.call('HSET', KEYS[1], 'tokens', tokens, 'last', ts)
if tokens == tonumber(ARGV[1]) and last == ts then end
return granted
```

Quy tắc reserve: non-protected bị từ chối khi `tokens - requested <= reserve`. Protected được cấp khi `tokens >= requested`. TTL rate = max(120, 2*window_seconds); day TTL = 86400 set-on-create.

Rate refill = rpm/60.0. Capacity = burst_limit. Reserve = floor(capacity * reserve_percent / 100) (default 35). `quota_per_day` default None (0 = off).

### 2.4 Config cache

- `_load_config()` gọi `get_soc_vnbroker_config()` và cache kết quả trong module `_CONFIG_CACHE` với TTL 45s (trong khoảng 30–60s). Cung cấp `_invalidate_config_cache()` cho test/ops.
- Đọc:
  - top-level `requests_per_minute` (default 60), `burst_limit` (default 10), `priority_reserve_percent` (default 35), `quota_per_day` (default None).
  - `per_provider_config[provider]`: `requests_per_minute`, `burst_limit`, `priority_reserve_percent`, `quota_per_day`, `sub_buckets`.
  - sub-bucket config: `per_provider_config[provider].sub_buckets[sub]` với `requests_per_minute`, `burst_limit`, `priority_reserve_percent`, `quota_per_day`.

Hàm `_bucket_config(provider, bucket, cfg)`:
- Nếu provider dnse và bucket `dnse:{sub}`: lấy `per_provider_config['dnse'].sub_buckets[sub]`; nếu thiếu ⇒ fallback top-level dnse config.
- Nếu bucket cấp provider (dnse hoặc vci/kbs/ssi): lấy `per_provider_config[provider]`; nếu thiếu ⇒ top-level config.

### 2.5 Local fallback limiter

- `_LocalTokenBucket` in-process, thread-safe (`threading.Lock`), dict keyed by bucket.
- capacity = max(1, int(burst * 0.2)), rate = max(0.01, rpm * 0.2 / 60.0).
- `_local_allow(bucket, capacity, rate)` refill theo monotonic clock, trả bool.
- Warning `BUDGET_REDIS_FALLBACK` throttle 60s/process qua `_last_fallback_warn`.
- Singleton Redis client module-level với `socket_connect_timeout=2`, `socket_timeout=2`, pool. Reset client giữa test (setUp/tearDown) + guard kiểm đúng db.

### 2.6 Quota ngày + 403

- Config `quota_per_day` per bucket (default None = off).
- Key day TTL 86400 set-on-create; chỉ tăng khi GRANT.
- Helper `report_quota_exhausted(provider, bucket)` để caller đánh dấu cooldown (403/OA-401). Wire đầy đủ thuộc S2; S1 expose helper + test. Caller adapter xử lý 403 bằng cách gọi helper (hoặc ghi rõ follow-up S2).

## 3. Thay đổi schema SOC

`service_ops/domain_configs/vnbroker.py`:
- `VnbrokerProviderConfig` thêm:
  - `sub_buckets: dict[str, VnbrokerProviderConfig]` (hoặc `dict[str, dict]`); parse/from_dict/to_dict/validate.
  - `priority_reserve_percent: int | None`.
  - `quota_per_day: int | None`.
- `VnbrokerDomainConfig` thêm top-level `priority_reserve_percent: int = 35`, `quota_per_day: int | None = None`.
- Validate: sub-bucket rpm/burst >= 1 nếu có; reserve 0..100; quota_per_day None hoặc >=1.
- Backward compatible: config cũ không có field ⇒ `{}` / None.

## 4. SOC seed (management command idempotent)

Tạo `market_data/management/commands/seed_provider_budget.py`.

CLI: `seed_provider_budget [--dry-run] [--force]`.
- Mặc định `--dry-run`: in diff, không ghi.
- `--force`: ghi đè config operator (tạo current mới).
- Nếu payload == current: skip, exit 0.
- Deep-merge field (không nuốt timeout/max_retries operator).

Override:
- top-level: `requests_per_minute=500`, `burst_limit=80`, `priority_reserve_percent=35`, `quota_per_day=None`.
- `per_provider_config`:
  - `dnse`: `{requests_per_minute:500, burst_limit:80, priority_reserve_percent:33, quota_per_day:None, sub_buckets:{trades:{requests_per_minute:120,burst_limit:20,priority_reserve_percent:33}, ohlc:{requests_per_minute:400,burst_limit:60}, meta:{requests_per_minute:12,burst_limit:5}}}`
  - `vci`: `{requests_per_minute:240, burst_limit:40}`
  - `kbs`: `{requests_per_minute:180, burst_limit:30}`

Ghi rõ đây là **số đề xuất CHƯA ĐO**, điều chỉnh sau S0 (S0 probe chưa đo được X-RateLimit). Reserve trades = 40/120 ≈ 33% (theo Q2), default reserve_percent 35% chỉ khi config thiếu.

Validate bằng `VnbrokerDomainConfig.from_dict(payload).validate()`; nếu lỗi ⇒ abort (exit code != 0), không lưu.

Deploy order (O4):
1. Deploy với `PROVIDER_BUDGET_ENABLED=false`.
2. Chạy `seed_provider_budget --dry-run` → review diff.
3. Chạy `seed_provider_budget --force`.
4. Verify `get_soc_vnbroker_config()` + `_invalidate_config_cache()`.
5. Set `PROVIDER_BUDGET_ENABLED=true` và restart.
6. Verify Redis key thật `core:1:budget:*` + sub-bucket `dnse:trades` (ghi `CHƯA CHẠY` cho đến khi chạy staging).

## 5. Wiring (vnbroker_adapter.py)

Lazy import để tránh circular; expose `acquire_provider_budget` trong adapter namespace cho test patch.

Điểm gọi + token count:

| Entrypoint | HTTP thật | Token count | Priority | Hành vi khi acquire=False |
|---|---|---|---|---|
| fetch_daily_history | 1 HTTP/symbol | 1/symbol | normal (caller override) | continue source |
| _fetch_intraday_frame | 1 HTTP/symbol/source | 1/symbol/source | normal (caller override) | continue source |
| fetch_price_board_snapshots_batch | fetch_multiple = 1 HTTP/symbol | 1/symbol | normal | continue provider |
| fetch_realtime_price | lookback loop tối đa 4 HTTP | 1 mỗi lần thử (cap lookback) | realtime | return None |
| fetch_intraday_tape_history | 1 HTTP/page + fallback | 1/page | backfill | raise `ProviderBudgetExhausted` |
| fetch_company_info | 4 method → 4 HTTP | 1/method | normal | continue/skip |
| fetch_company_financials | 3 method → 3 HTTP | 1/method | normal | continue/skip |
| get_company_financials_response | wrapper, reuse | 0 (không acquire thêm) | normal | — |

`ProviderBudgetExhausted` phải được xử lý thật:
- `vnbroker_adapter.py` không nuốt thành `[]` (sửa đường fetch_daily_history / tape).
- `data_ingest/tasks.py` retry exception này (backoff 5/10/20 phút).
Ghi file:line cụ thể sẽ sửa trong B6.

Không acquire cho WebSocket (không có WS trong scope S1).

## 6. Priority reserve & caller-controlled

Reserve 35% token cho `realtime`/`catchup` (và alias catch-up/high). Các priority khác (normal/backfill/bulk/low) bị từ chối khi remaining ≤ reserve.

Bảng caller → priority (default `normal` nếu không khai báo):

| Caller | Priority |
|---|---|
| user-facing realtime price/board | realtime |
| catch-up materializer | catchup |
| warm/prefetch nền | normal |
| backfill intraday tick | backfill |
| bulk historical | bulk |

Priority là tham số caller; entrypoint không tự nâng cấp. Reserve chỉ bảo vệ realtime/catchup.

Hằng số `PRIORITY_RESERVE_PERCENT_DEFAULT = 35` (configurable env `PROVIDER_BUDGET_PRIORITY_RESERVE_PERCENT` và SOC config `priority_reserve_percent` / per-bucket).

Khi cạn:
- Mặc định non-blocking: trả `False`, caller skip/fallback/return empty. Không raise (trừ tape partial raise `ProviderBudgetExhausted`).
- Nếu caller truyền `timeout>0`: chờ tối đa `min(timeout, 2.0)s` (poll 50ms) rồi trả `False` nếu vẫn cạn.
- Không bao giờ block warm loop > 2s.

## 7. Test plan (fail-before)

File mới: `market_data/tests/test_provider_budget.py`. Mock layer:
- Redis: patch `market_data.provider_budget._redis_client`. Unit test dùng fake client raise/return; atomic test dùng Redis thật DB 15 với guard.
- Config: patch `market_data.provider_budget.get_soc_vnbroker_config` hoặc `_load_config`; gọi `_invalidate_config_cache()`.
- Wiring: patch `market_data.vnbroker_adapter.acquire_provider_budget`.

Tests fail-before (phải ĐỎ trước implement):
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
13. Wire company_info (4 method → 4 acquire) + financials (3 method → 3 acquire).
14. Seed idempotent + --dry-run/--force.
15. No secret in logs.
16. Quota/day counter (AC9): TTL không reset + không trừ khi bị chặn.
17. Priority caller table (mock).
18. Singleton Redis reset giữa test (setUp/tearDown) + guard kiểm đúng client db.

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
- Baseline pre-existing: ghi origin/dev sha + tên test fail (mẫu `docs/evidence/credential-ssot-0121/gates.md:23-33`).
- Waiver push (nếu pre-push gate drift): `SKIP_PRE_PUSH_GATE=1` + ghi lý do trong commit body (L-M07).

## 9. Rollback

- Kill-switch: env `PROVIDER_BUDGET_ENABLED=false` ⇒ acquire no-op, không chạm Redis. Revert wire nếu cần.
- Seed: rollback = tạo current mới từ payload cũ + verify `get_soc_vnbroker_config()`. Deep-merge không nuốt field operator.

## 10. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode-go/subq-savant-1.4-free#max, opencode/subq-savant-1.4-free#max
```

Lessons áp dụng: [L-002 (multi-agent.md:19), L-M02 (multi-agent.md:94), L-005 (multi-agent.md:55), L-B01 (backend.md:6), L-B02 (backend.md:20), L-V01 (verification.md:10), L-V04 (verification.md:73), L-G02 (build-gates.md:19), L-M08 (multi-agent-2.md:48), L-M05 (multi-agent-2.md:6), L-M07 (multi-agent-2.md:34), L-T01 (tooling-traps.md:44)].

## 11. CHƯA XÁC MINH / cần đo

- Số rpm/burst là đề xuất CHƯA ĐO (điều chỉnh sau S0; S0 probe chưa đo được X-RateLimit).
- Redis topology multi-process trên VPS (atomic test chưa chạy).
- Priority classification cho `_fetch_intraday_frame` (realtime) vs backfill caller chưa đo.
- Whether `core:1:` prefix khớp mọi deployment (env override).
- AC7 regression baseline chưa chạy.
- AC10 latency hot path chưa đo.
- maxmemory-policy Redis staging (CHƯA ĐO).
- Version redis thật trên VPS (requirements pin 6.x).
- Số HTTP thật trong SDK (VCI intraday, fetch_multiple) (CHƯA ĐO).

## 12. GBrain writeback

GBrain writeback: none (planning slice, no durable fact mới ngoài plan).

## 13. Phản biện B3 (tham chiếu ngắn)

Chi tiết objection và ánh xạ nằm trong evidence:
- `docs/evidence/provider-budget-0120/B3-subq-go.md`, `B3-subq.md`, `B3-subq-go-r2.md`, `B3-subq-r2.md`.
Spec duy nhất trong thân plan là các mục §1-§12; §13 không chứa spec thứ hai.
