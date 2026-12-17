# PLAN: DNSE-MEASURE-0120 — S0 Đo lường + Live In-Session Probe (DNSE-primary)

> Slice ID: `DNSE-MEASURE-0120` · Branch: `feat/dnse-measure-0120` · Claim: `DNSE-MEASURE-0120` (CAS in-progress).
> Tác giả plan: planner Tier-E (opencode-go/beam-contributor#max). Chỉ planning, **KHÔNG sửa source**.
> Bối cảnh: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` (rev2) §8 slice S0; Binding Technical Directive mục 5 dòng S0; predecessor `docs/PLAN_INTRADAY_DNSE_RT_1217.md`.
> Mục tiêu: instrumentation additive + benchmark per-request + live probe trong giờ + snapshot docs DNSE; không đổi business logic, không enforce budget.

## 0. Phản biện B3 (vòng 1) — ánh xạ blocker/minor → vị trí plan

| # | Objection | Loại | Đóng ở | Bằng chứng file:line |
|---|---|---|---|---|
| O1 | Counter Redis phải fail-open khi cache lỗi | Major | §2 AC2, §7.1 | `vnbroker_adapter.py:18` import cache; pattern `try/except` ở `vnbroker_benchmark.py:303-319` |
| O2 | Benchmark đang đo per-batch, phải per-request | Major | §2 AC3, §7.2 | `vnbroker_benchmark.py:119-145` run_latencies per run (batch) |
| O3 | DNSE chưa có trong benchmark | Major | §2 AC3, §7.2 | `DEFAULT_PROVIDERS = ['KBS', 'VCI']` line 18; `SUPPORTED_PROVIDERS` có 'DNSE' line 20 |
| O4 | Thiếu control case biết trước đáp án (L-V01) | Blocker | §2 AC3, §7.2 | `docs/LESSONS/verification.md:10-21` |
| O5 | Live probe phải CHƯA CHẠY có lý do nếu ngoài giờ | Major | §2 AC4, §8.3 | `PLAN_INTRADAY_DNSE_RT_1217.md` §2 AC7 pattern |
| O6 | Snapshot DNSE docs phải lưu file + nguồn + ngày | Major | §2 AC4, §4 SCOPE | strategy plan §4 snapshot |
| O7 | Vnbroker-side pooling là slice riêng, không code ở đây | Major | §1, §4 Non-goals | directive §4 Q4 |
| O8 | AC6 verify Redis key thật hoặc CHƯA CHẠY | Major | §2 AC6, §8.4 | L-G02 |
| O9 | Coder variant none-available phải kèm bằng chứng | Minor | §5 | plan RT §5 |

Bác bỏ: không bác bỏ objection nào. Tất cả đóng trong plan.

## 1. Mục tiêu + bằng chứng đã tự mở đọc

**Mục tiêu:**
1. Instrumentation additive: bộ đếm Redis `metrics:provider:{provider}:{domain}:{outcome}` theo cửa sổ 1 phút/1 giờ, tại entrypoint `vnbroker_adapter.py` (fetch_daily_history, _fetch_intraday_frame/fetch_intraday_tape, fetch_price_board_snapshots_batch, fetch_realtime_price, fetch_intraday_tape_history, fetch_company_info/financials). Tách module `market_data/provider_metrics.py`.
2. Sửa benchmark per-request p50/p95 + thêm DNSE + control case biết trước đáp án (L-V01).
3. Live In-Session Probe trong giờ (evidence `docs/evidence/dnse-measure-0120/`).
4. Snapshot tài liệu DNSE chính thức (rate limits, WS) vào `DNSE_DOCS_SNAPSHOT.md`.
5. Vnbroker-side pooling/header capture là slice riêng repo vnbroker — plan ghi rõ follow-up, không code trong slice này.
6. Optional: script CLI `measure_provider_load` đọc Redis.

**Bằng chứng tự mở code (HEAD `a326bd6a5`):**

| # | Claim | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | fetch_daily_history entrypoint | `vnbroker_adapter.py:863` | khớp |
| 2 | _fetch_intraday_frame | `vnbroker_adapter.py:299` | khớp |
| 3 | fetch_price_board_snapshots_batch | `vnbroker_adapter.py:707` | khớp |
| 4 | fetch_realtime_price | `vnbroker_adapter.py:651` | khớp |
| 5 | fetch_intraday_tape_history | `vnbroker_adapter.py:1290` | khớp |
| 6 | fetch_company_info | `vnbroker_adapter.py:1443` | khớp |
| 7 | fetch_company_financials | `vnbroker_adapter.py:1520` | khớp |
| 8 | fetch_intraday_tape | `vnbroker_adapter.py:1156` | khớp |
| 9 | benchmark DEFAULT_PROVIDERS | `vnbroker_benchmark.py:18` | khớp (KBS,VCI; DNSE chưa có) |
| 10 | cache import | `vnbroker_adapter.py:18` | khớp |
| 11 | tests benchmark | `tests/test_vnbroker_benchmark.py` | khớp |

## 2. Tiêu chí nghiệm thu (Given/When/Then)

- **AC1** Counter tăng đúng provider/domain/outcome khi mock 1 lời gọi thành công/lỗi/rate-limit (unit test, patch cache):
  - Given patch `market_data.provider_metrics.cache` (hoặc `django.core.cache.cache`) trả fake counter store; When gọi wrapper `record_provider_call(provider='DNSE', domain='intraday', outcome='success')` 1 lần; Then Redis key `metrics:provider:DNSE:intraday:success` tăng 1 cho cả cửa sổ 1 phút và 1 giờ.
  - Given outcome='rate_limited'/'error'; Then key tương ứng tăng.
  - Test dương tính (L-V04): mock 1 success → counter=1 (không phải 0).
- **AC2** Fail-open khi cache lỗi:
  - Given fake cache raise Exception; When `record_provider_call(...)`; Then không raise; log warning chứa provider/domain/outcome nhưng không chứa secret; trả None.
- **AC3** Benchmark per-request percentile đúng với dữ liệu giả lập biết trước (control case pass):
  - Given fake `fetch_price_board_snapshot` trả known latency sequence (ví dụ [0.1,0.2,0.3,0.4,0.5] giây cho 5 request đơn lẻ); When chạy `_benchmark_single_provider_concurrency(..., concurrency=1, runs=5)`; Then `p50_latency_seconds` ≈ 0.3, `p95_latency_seconds` ≈ 0.5 (tolerance ±0.05) và `total_requests=5`.
  - Control case (L-V01): dữ liệu biết trước đáp án; nếu control fail ⇒ loại toàn bộ bảng đo.
  - Given providers=['DNSE']; Then DNSE xuất hiện trong results; default providers vẫn KBS,VCI.
- **AC4** Probe evidence có kết quả hoặc CHƯA CHẠY + lý do; snapshot docs có file:
  - Given probe chạy trong giờ và kết nối được; Then `docs/evidence/dnse-measure-0120/PROBE_REPORT.md` có kết quả (a)(b)(c) + timestamp + lệnh tái hiện.
  - Given ngoài giờ/không kết nối được; Then ghi `CHƯA CHẠY` + lý do + timestamp + lệnh phân biệt (L-G02).
  - `docs/evidence/dnse-measure-0120/DNSE_DOCS_SNAPSHOT.md` tồn tại với nguồn URL + ngày fetch 2026-12-17 + "chưa lưu HTML gốc".
- **AC5** Suite BE pass trên VPS Postgres + không regression baseline:
  - `market_data.tests.test_vnbroker_benchmark`
  - `market_data.tests.test_vnbroker_adapter_circuit_fallback`
  - `market_data.tests.test_vnbroker_realtime_latest`
  - `market_data.tests.test_vnbroker_daily_history_guard`
  - `market_data.tests.test_provider_metrics` (mới)
  - Baseline pre-existing khóa tên test + commit sha trước khi sửa code.
- **AC6** Sau deploy metric xuất hiện trong Redis với key thật (verify `redis-cli --scan --pattern "metrics:provider:*"` + LLEN/GET) hoặc `CHƯA CHẠY` nếu ngoài giờ.

## 3. Ước lượng thời gian

- Instrumentation: ~1-2 giờ (wrapper + wiring 7 entrypoint + tests).
- Benchmark refactor: ~1 giờ (per-request latency list + control test).
- Live probe: phụ thuộc giờ giao dịch; evidence ghi ngay sau probe.
- Tổng: 1 ngày (không bao gồm probe chờ phiên).

## 4. SCOPE + Non-goals + LIMIT + Rollback

**SCOPE (file chạm khi coder implement):**
- `packages/core/backend/src/market_data/provider_metrics.py` (mới) — counter + TTL + fail-open.
- `packages/core/backend/src/market_data/vnbroker_adapter.py` — wiring wrapper tại 7 entrypoint (additive, không đổi logic).
- `packages/core/backend/src/market_data/vnbroker_benchmark.py` — per-request p50/p95, thêm DNSE, control case.
- `packages/core/backend/src/market_data/tests/test_provider_metrics.py` (mới).
- `packages/core/backend/src/market_data/tests/test_vnbroker_benchmark.py` — cập nhật control case.
- `docs/PLAN_DNSE_MEASURE_0120.md` (file này).
- `docs/evidence/dnse-measure-0120/DNSE_DOCS_SNAPSHOT.md`, `PROBE_REPORT.md`, `gates.md`.
- `docs/CLAIMS.md`, `docs/upgrade-standard/AUDIT_LEDGER.md`, handoff.

**Optional:**
- `packages/core/backend/src/market_data/management/commands/measure_provider_load.py` (CLI) — đọc Redis, in snapshot.

**Non-goals (KHÔNG làm):**
- Không enforce budget (S1), không circuit v2 (S2), không WS subscriber (S3), không đổi routing (S4), không đụng VCI/KBS path logic.
- Không sửa vnbroker (pooling/header) — slice riêng repo vnbroker (directive Q4).
- Không mua gói DNSE (Q3 defer).
- Không company/financials DNSE (F2).

**LIMIT:** tối đa 3 vòng sửa plan/code. Sau 3 vòng → blocker + dừng.

**Rollback:**
- Code: revert wrapper calls (git revert commit) — instrumentation additive, không ảnh hưởng business.
- Benchmark: revert `vnbroker_benchmark.py` về per-batch (không đổi hành vi runtime).
- Provider_metrics module: xóa file + import; Redis key tự expire theo TTL.

## 5. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available; bằng chứng model list phải ghi trong brief/ledger)
auditors: opencode/subq-savant-1.4-free#max, opencode/muse-ember-1.1-free#max
```

Auditor độc lập theo provider/slot (Owner directive 2026-12-16). Coordinator phải re-check identity thật từ system-reported trước khi chọn auditor.

## 6. Lessons áp dụng

`Lessons áp dụng: [L-002, L-M02-multi-agent, L-005, L-B01, L-B02, L-V01, L-V04, L-G02, L-M05, L-M07, L-M08]`

Checklist tick (cite file:line):
- [ ] L-002 (`docs/LESSONS/multi-agent.md:19`): khai claim trước khi sửa — proof bằng output CAS claim thật.
- [ ] L-M02-multi-agent (`docs/LESSONS/multi-agent.md:94`): branch = `feat/dnse-measure-0120`.
- [ ] L-005 (`docs/LESSONS/multi-agent.md:55`): `git status --short` sạch + hook verify trước worktree mới.
- [ ] L-B01 (`docs/LESSONS/backend.md:6`): BE test cần Postgres thật trên VPS.
- [ ] L-B02 (`docs/LESSONS/backend.md:20`): xác nhận đường dẫn test đúng.
- [ ] L-V01 (`docs/LESSONS/verification.md:10-21`): mọi script đo phải có control case biết trước đáp án.
- [ ] L-V04 (`docs/LESSONS/verification.md:73-86`): mỗi khẳng định phủ định (AC2 fail-open) phải có test dương tính đi kèm (AC1).
- [ ] L-G02 (`docs/LESSONS/build-gates.md:19-33`): phân biệt PASS/FAIL/CHƯA CHẠY/CHƯA XÁC MINH.
- [ ] L-M05 (`docs/LESSONS/multi-agent-2.md:6-19`): không bỏ bước test DB thật trên Docker/VPS.
- [ ] L-M07 (`docs/LESSONS/multi-agent-2.md:34-46`): gate drift → đo lại 3 lần + ghi lý do.
- [ ] L-M08 (`docs/LESSONS/multi-agent-2.md:48-61`): đọc runbook VPS §12 trước thí nghiệm; dọn sạch container/DB/worktree tạm.

## 7. Cơ chế chi tiết (cho coder)

### 7.1 `market_data/provider_metrics.py` (mới)

```python
"""Redis counter metrics cho provider calls (additive, fail-open)."""

from __future__ import annotations

import logging

from django.core.cache import cache

logger = logging.getLogger(__name__)

_WINDOWS = (('1m', 60), ('1h', 3600))

def _key(provider: str, domain: str, outcome: str, window: str) -> str:
    return f'metrics:provider:{provider}:{domain}:{outcome}:{window}'

def record_provider_call(provider: str, domain: str, outcome: str) -> None:
    """Tăng counter cho provider/domain/outcome ở cả 2 cửa sổ. Fail-open: cache lỗi không raise."""
    provider = str(provider or '').strip().upper()
    domain = str(domain or '').strip().lower()
    outcome = str(outcome or '').strip().lower()
    if not provider or not domain or not outcome:
        return
    for window_label, ttl in _WINDOWS:
        key = _key(provider, domain, outcome, window_label)
        try:
            try:
                cache.add(key, 0, timeout=ttl)
            except Exception:
                pass
            cache.incr(key)
        except Exception as exc:
            logger.warning('provider_metrics record failed: provider=%s domain=%s outcome=%s window=%s err=%s',
                           provider, domain, outcome, window_label, type(exc).__name__)
```

Ghi chú:
- Key format trong AC ghi `metrics:provider:{provider}:{domain}:{outcome}`. Coder có thể append `:1m`/`:1h` suffix để phân biệt cửa sổ, HOẶC dùng 2 key riêng. Plan chấp nhận cả hai miễn là `redis-cli --scan --pattern "metrics:provider:*"` thấy key và có thể GET/LLEN. Coder ghi rõ trong evidence.
- Fail-open: cache lỗi không raise (AC2). Không log secret (chỉ provider/domain/outcome/type lỗi).
- TTL: 60s cho 1 phút, 3600s cho 1 giờ.

### 7.2 Wiring (additive) tại entrypoint

Tại mỗi entrypoint, bọc call provider bằng try/except và gọi `record_provider_call` với outcome:
- `success` nếu trả dữ liệu non-empty / success path.
- `error` nếu exception thường.
- `rate_limited` nếu `_is_rate_limited_exception(exc)` True.
- `empty` nếu frame rỗng (không tăng failure circuit, nhưng đếm metric).

Entrypoint + domain label:
| Entrypoint | domain | outcome mapping |
|---|---|---|
| `fetch_daily_history` | `daily` | success/empty/error/rate_limited per source attempt |
| `_fetch_intraday_frame` | `intraday` | success/empty/error/rate_limited |
| `fetch_intraday_tape` | `intraday_tape` | success/empty/error |
| `fetch_price_board_snapshots_batch` | `price_board` | success/empty/error/rate_limited |
| `fetch_realtime_price` | `realtime_price` | success/empty/error |
| `fetch_intraday_tape_history` | `intraday_tape_history` | success/empty/error/rate_limited |
| `fetch_company_info` | `company` | success/error |
| `fetch_company_financials` | `financials` | success/error |

Wiring additive: không đổi return/exception behavior. Chỉ thêm call `record_provider_call` trong các nhánh hiện có (success/except/empty). Import lazy trong hàm để tránh circular: `from market_data.provider_metrics import record_provider_call`.

### 7.3 Benchmark refactor (`vnbroker_benchmark.py`)

Hiện tại latency đo per-run (batch) — `run_latencies` append thời gian cả run (concurrency batch). Cần đo **per-request** p50/p95.

Thay đổi:
1. Trong `_run_worker_once` (hoặc wrapper `_run_worker_once_timed`), đo thời gian mỗi request đơn lẻ: `started = time.perf_counter()`; gọi fetch; `latency = time.perf_counter() - started`; trả `(counter, latency)`.
2. `_benchmark_single_provider_concurrency` thu thập list `request_latencies` (mỗi request 1 phần tử), tính p50/p95 trên list này (không phải run_latencies). Giữ `run_latencies` cho elapsed nếu cần.
3. Thêm DNSE vào default? Giữ `DEFAULT_PROVIDERS = ['KBS', 'VCI']` (DNSE cần credential; không mặc định). Nhưng `SUPPORTED_PROVIDERS` đã có DNSE. Khi user truyền `providers=['DNSE']`, benchmark chạy DNSE (fetch_price_board_snapshot source='DNSE' — hiện DNSE không dùng ở price board; sẽ fail gracefully; ghi evidence). Plan ghi rõ: DNSE benchmark ở S0 là best-effort; chính thức S4 routing.
4. Control case (L-V01): trong test, mock `fetch_price_board_snapshot` với known latency. Thêm helper `_measure_latency` có thể inject clock? Để test deterministic, coder có thể patch `time.perf_counter` hoặc wrapper. Plan gợi ý: tách hàm `_timed_worker(provider, symbol) -> (counter, latency)` để test patch dễ. Control case biết trước đáp án: latency list `[0.1,0.2,0.3,0.4,0.5]` → p50=0.3, p95=0.5 (hoặc nearest-rank). Test assert tolerance ±0.05.

### 7.4 Live In-Session Probe (evidence)

Chạy trong giờ giao dịch (09:00-15:00 ICT). Evidence file `docs/evidence/dnse-measure-0120/PROBE_REPORT.md` chứa:

(a) Quota DNSE tính theo api_key hay account/user:
- Gọi DNSE endpoint (ví dụ `fetch_daily_history` hoặc REST intraday) với cùng api_key 2 lần liên tiếp và ghi `X-RateLimit-Limit/Remaining/Reset` header (cần vnbroker-side capture — slice riêng; nếu chưa capture được, ghi `CHƯA XÁC MINH` + lý do).
- Nếu có 2 api_key khác nhau, đối chiếu header Limit có khác không. Nếu chỉ 1 key, ghi `CHƯA XÁC MINH` + lý do.

(b) Live `auth_success.rate_limit.subscriptions_max`:
- Kết nối DNSE WS (qua vnbroker hoặc script), ghi `subscriptions_max` từ `auth_success` (100 hay 200; đơn vị channel hay symbol×channel). Nếu chưa chạy được → `CHƯA CHẠY` + lý do.

(c) Payload thật trong phiên của các kênh tick, tick_extra, top_price (qtty), ohlc, ohlc_closed, foreign, market_index, session:
- Lưu mẫu an toàn (JSON scrubbed, không token/api key) vào `docs/evidence/dnse-measure-0120/samples/` (vd `tick.sample.json`). Mỗi mẫu ghi timestamp + channel + field list.

Ngoài giờ/không kết nối: ghi `CHƯA CHẠY` + timestamp + lý do + lệnh phân biệt (L-G02). Không bịa số.

### 7.5 DNSE Docs Snapshot (`docs/evidence/dnse-measure-0120/DNSE_DOCS_SNAPSHOT.md`)

Nội dung (từ strategy plan §4, coordinator fetch 2026-12-17):
- Nguồn URL: `developers.dnse.com.vn/docs/guide/ratelimits`, `developers.dnse.com.vn/docs/guide/market-data/connect`.
- Ngày fetch: 2026-12-17.
- Ghi rõ "chưa lưu HTML gốc" (coordinator fetch, không lưu HTML).
- Rate limits: OHLC 50k/h · 100k/ngày; trades/quotes/foreign 10k/h; session/index 1k/h; working dates 100/h; instruments 1k/h; Volume profile/bid-ask/expected price 10k/h.
- Header `X-RateLimit-Limit/Remaining/Reset`; 429 rate; 403 quota ngày (OA-401).
- WS base `wss://ws-openapi.dnse.com.vn`: ≤8h conn, ping/pong 3 phút, ≤10 conn/user, subscriptions_max live báo 100 (mâu thuẫn doc 200). Kênh list.

### 7.6 Vnbroker-side follow-up (slice riêng)

Ghi rõ trong plan: pooling `requests.Session()` + capture `X-RateLimit-*`/`Retry-After` ở `dnse/core/http_client.py:146` và heartbeat deadline + `qtty` ở `dnse/websocket.py` là slice riêng repo vnbroker, không code trong slice này. AC4 probe (a) phụ thuộc slice này để capture header; nếu chưa có → ghi `CHƯA XÁC MINH`.

### 7.7 CLI optional `measure_provider_load`

Management command `measure_provider_load` đọc Redis key `metrics:provider:*` và in snapshot (provider/domain/outcome + count per window) + timestamp. Dùng cho tái hiện sau 1 chu kỳ. Không bắt buộc AC.

## 8. Task breakdown cho coder

### 8.1 Fail-before trên VPS staging

Quy trình theo runbook §12.3:
1. Push nhánh: `git push origin feat/dnse-measure-0120` (waiver `SKIP_PRE_PUSH_GATE=1` nếu pre-push đỏ — đo 3 lần + ghi lý do, L-M07).
2. Trên VPS: worktree tạm `/tmp/wt-dnse-measure-0120`.
3. DB tạm `dnse_measure_0120` trên `vninvest-core-db`.
4. Chạy:
```
docker run --rm --network vninvest-staging_vninvest_network \
  -v /tmp/wt-dnse-measure-0120/packages/core/backend:/app \
  -e CORE_DATABASE_URL="postgresql://vninvest:${PW}@vninvest-core-db:5432/dnse_measure_0120" \
  -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:staging \
  manage.py test market_data.tests.test_provider_metrics market_data.tests.test_vnbroker_benchmark market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_daily_history_guard --noinput
```
5. Teardown: DROP DATABASE ... WITH (FORCE); worktree remove; prune.

RED trên `origin/dev`: chạy test mới trên code cũ để log RED trước khi sửa. Baseline pre-existing khóa tên test + commit sha trước khi sửa code.

Test cụ thể:
- `market_data/tests/test_provider_metrics.py` (mới):
  - `test_record_provider_call_increments_both_windows`: patch cache fake; assert key `metrics:provider:DNSE:intraday:success` (hoặc với suffix window) tăng 1 ở cả 2 cửa sổ sau 1 call; assert dương tính counter=1.
  - `test_record_provider_call_fail_open`: fake cache raise; assert không raise; assert warning log.
  - `test_record_provider_call_rate_limited_outcome`: outcome='rate_limited' → key rate_limited tăng.
  - `test_record_provider_call_empty_outcome`: outcome='empty' → key empty tăng.
  - `test_record_provider_call_empty_args_noop`: provider/domain/outcome rỗng → không gọi cache.
- `market_data/tests/test_vnbroker_benchmark.py` (cập nhật):
  - `test_control_case_known_latency`: patch `fetch_price_board_snapshot` trả known latency; assert p50/p95 tolerance.
  - Giữ `test_run_price_board_provider_benchmark_builds_cached_report`.

### 8.2 Gates
- BE tests trên VPS Postgres (§8.1) exit 0.
- `python manage.py check` exit 0.
- `makemigrations --check --dry-run` exit 0.
- `node packages/web/scripts/check-multi-agent.mjs` nếu repo có.

### 8.3 Deploy sau merge
- Merge `--ff-only`, push (waiver nếu cần, ghi evidence).
- Deploy staging: `bash scripts/deploy-staging.sh` rồi `--verify`.
- Ops guardrails §5 strategy plan: không enqueue backfill thêm; kiểm in-flight trước.

### 8.4 Verify sau deploy
- `redis-cli --scan --pattern "metrics:provider:*"` thấy key; `GET`/`LLEN` trả count.
- Trong giờ: chạy 1 chu kỳ (warm chunk hoặc gọi trực tiếp entrypoint) → metric tăng.
- Ngoài giờ: ghi `CHƯA CHẠY` + lý do + timestamp + lệnh phân biệt.

## 9. Rủi ro / câu hỏi mở

1. Cache backend trên staging có phải Redis không? Nếu Django cache là LocMem/DB, key không xuất hiện trong Redis → AC6 `CHƯA CHẠY` + ghi lý do; coder verify `CACHES` setting. Plan không bịa.
2. vnbroker-side header capture chưa có → probe (a) `CHƯA XÁC MINH` cho đến slice vnbroker riêng.
3. WS subscriptions_max live báo 100 vs doc 200 → probe (b) xác nhận; nếu không chạy được → `CHƯA CHẠY`.
4. Benchmark DNSE ở price board thực tế không dùng DNSE (adapter override VCI) → DNSE benchmark best-effort, chính thức S4.
5. Wiring additive có thể tăng số call Redis → monitor; nếu latency tăng >5% → cân nhắc batch/async (follow-up).
6. Secret handling: wrapper chỉ nhận provider/domain/outcome, không secret. Log không chứa secret.

**Câu hỏi mở cho Owner:**
- Cache backend staging là Redis hay DB? (ảnh hưởng AC6 verify command)
- Có cần CLI `measure_provider_load` trong slice này hay để S9?

## Definition of Done

- [ ] AC1-AC6 theo §2.
- [ ] BE tests pass trên VPS Postgres; không regression.
- [ ] Merge `--ff-only` vào `dev`, push (waiver nếu cần, ghi evidence).
- [ ] Ledger entry + handoff ghi theo Rule 19.
- [ ] Evidence `docs/evidence/dnse-measure-0120/` với commit sha, exit code từng cổng, AC pass/fail (`CHƯA CHẠY` nếu chưa verify).
- [ ] Claim close (status done) sau merge.
- [ ] `DNSE_DOCS_SNAPSHOT.md` tồn tại với nguồn + ngày fetch + "chưa lưu HTML gốc".
- [ ] Probe report có kết quả hoặc `CHƯA CHẠY` + lý do.
