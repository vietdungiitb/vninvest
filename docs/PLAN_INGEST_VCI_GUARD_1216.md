# PLAN: INGEST-VCI-GUARD-1216 — siét VCI delay / backoff / circuit

> Slice ID: `INGEST-VCI-GUARD-1216` · Branch: `feat/ingest-vci-guard-1216` · Claim commit: `a89cf1cfd`.
> Tác giả plan: planner Tier-E (opencode-go/beam-contributor#max). Chỉ planning, **KHÔNG sửa source**.
> Plan trước liên quan: `docs/PLAN_INGEST_REDUCE_1216.md` (§8.1 ghi nhận follow-up bug circuit_opened_at; §8.2 ghi nhận fallback KBS còn sót).
> Revision B3 vong 1 (commit này): đóng O1-O13 theo verdict `docs/evidence/ingest-vci-guard-1216/B3-subq-go.md` (commit `54eea18bf`) và `docs/evidence/ingest-vci-guard-1216/B3-subq.md` (commit `c33143934`).
> B4 errata (16/12/2026, coordinator theo B3 vòng 2 AGREE x2 — `docs/evidence/ingest-vci-guard-1216/B3-subq-go-r2.md` `e3d734872`, `B3-subq-r2.md` `49d0ad3fd`): sửa citation L-T01 ở §6, sửa DoD mâu thuẫn AC5/AC6. Các reservation còn lại giao coder đóng ở B6/B7 (xem `B4-consensus.md`).
> Mục tiêu: Owner duyệt giảm tần suất VCI để tránh bị chặn IP như KBS (VCI hiện là đường daily duy nhất). Siét 3 điểm: delay, phân loại rate-limit + backoff dài, fix circuit refresh.

## 0. Phản biện B3 (vòng 1) — ánh xạ objection → vị trí plan

| Objection | Loại | Đã đóng ở | Bằng chứng file:line |
|---|---|---|---|
| O1 (cả 2) `backfill_adj_close_legacy.py` không try/except | Major | §4 SCOPE + §7.4 | `backfill_adj_close_legacy.py:100-112` (xác nhận không có try) |
| O2 (cả 2) classifier không match số trần | Major | §7.2 + AC3 + §8.1 test âm | `_is_rate_limited_exception` chỉ cụm từ/status code/type |
| O3 (subq) worst-case backoff | Major | §3 + §7.1 budget | 1498×(10+20)s=44940s; budget 300s |
| O4 (subq) SoftTimeLimitExceeded bị nuốt | Major | §4 SCOPE + §7.5 + AC7 | `tasks.py:931-934`, `:2113-2116`, `:2248-2294` |
| O5 (subq-go) rate-limit → không fallback KBS | Major | AC8 + §7.2 + test | assert import_module call count |
| O6 (cả 2) ước lượng thời gian cite đủ 3 nguồn | Major | §3 | `tasks.py:2215`, `scheduler_catalog.py:117`, `PLAN_INGEST_REDUCE_1216.md:192` |
| O7 (subq) AC5 bất khả thi | Major | AC5 + §8.1 | liệt kê module + baseline 4 failure |
| O8 (subq) VPS image cutover + teardown race | Major | §8.1 | ssh xác nhận chỉ `vninvest-core-api:cutover` |
| O9 (subq) pre-push-gate không exit 0 trong worktree | Major | §8.2 + L-M07/L-T01 | waiver `SKIP_PRE_PUSH_GATE=1` như slice trước |
| O10 (subq-go) test lỗi thường patch sleep | Minor | §8.1 | assert sleep ∈ {0.5,1.0} |
| O11 (subq-go) fail-before log RED thật | Minor | §8.1 | tên test + failure trước implement |
| O12 (subq) AC6 falsifiable | Minor | AC6 + DoD | CHƯA CHẠY nếu không có 418/429 + health.json |
| O13 (quy trình) rule auditor độc lập theo provider/slot | Minor | §5 | Owner directive 2026-12-16 |

Bác bỏ: không bác bỏ objection nào. Tất cả đóng trong plan.

## 1. Mục tiêu + bằng chứng đã tự mở đọc

**Mục tiêu:** giảm rủi ro VCI bị chặn IP và tránh KBS bị gọi lặp (40522 failures) bằng 3 thay đổi tối thiểu:

1. Delay VCI daily backfill `0.5s → 1.5s` (KBS/default không đổi).
2. Phân loại rate-limit trong đường daily-history: ghi `rate_limited=True`, backoff **dài (thứ tự giây)** trước khi retry; lỗi thường giữ backoff ngắn cũ. Rate-limit → **không fallback** sang KBS.
3. Fix bug `circuit_opened_at` không refresh khi fail lại ở ngưỡng/half-open (KBS bị gọi liên tục).

**Bằng chứng (đã mở file xác minh, HEAD `a89cf1cfd`):**

| # | Claim coordinator | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | `_HISTORY_PROVIDERS=['VCI']` | `packages/core/backend/src/data_ingest/tasks.py:78-80` | khớp |
| 2 | delay/retry VCI 0.5, 3 lần, backoff 0.5→2.0 | `packages/core/backend/src/data_ingest/tasks.py:83-90` | khớp |
| 3 | `_fetch_daily_history_with_retry` chỉ retry khi raise | `packages/core/backend/src/data_ingest/tasks.py:750-782` | khớp |
| 4 | `fetch_daily_history` swallow mọi exception, record_provider_failure không rate_limited | `packages/core/backend/src/market_data/vnbroker_adapter.py:737-843` (`:807`, `:837`) | khớp |
| 5 | `_DAILY_HISTORY_ALLOWED_SOURCES=('VCI','KBS')` | `packages/core/backend/src/market_data/vnbroker_adapter.py:33` | khớp |
| 6 | record_provider_failure có param rate_limited | `packages/core/backend/src/market_data/vnbroker_provider_health.py:143-176` | khớp |
| 7 | BUG circuit: opened_at chỉ set khi None | `packages/core/backend/src/market_data/vnbroker_provider_health.py:167-170` | khớp |
| 8 | is_circuit_open half-open sau cooldown | `packages/core/backend/src/market_data/vnbroker_provider_health.py:197-205` | khớp |
| 9 | `_RateLimitWatcher` intraday pattern | `packages/core/backend/src/market_data/vnbroker_adapter.py:63-73`, `:1201-1218` | khớp |
| 10 | DnseRateLimitError precedent | `packages/core/backend/src/market_data/vnbroker_adapter.py:59-61` | khớp |
| 11 | Caller data_ingest | `packages/core/backend/src/data_ingest/tasks.py:770` | khớp |
| 12 | Caller management commands | `reanchor_provider_cohort.py:43`, `reanchor_all_to_provider.py:55`, `fill_missing_adj_close.py:35`, `backfill_adj_close_legacy.py:100-112` | 3 command có try/except; **legacy không có** (O1) |
| 13 | service_ops SOC tests | `service_ops/tests/test_soc_tasks.py:1216-1230` | khớp |
| 14 | soft_time_limit | `packages/core/backend/src/data_ingest/tasks.py:2215` | `soft_time_limit=10800` |
| 15 | scheduler_catalog max_expected | `packages/core/backend/src/service_ops/scheduler_catalog.py:117` | `28800` (8h) |
| 16 | ước lượng slice trước | `docs/PLAN_INGEST_REDUCE_1216.md:192` | 5000-15000s cho CN |
| 17 | universe ~1498 | `docs/PLAN_INGEST_REDUCE_1216.md` §1 dòng 11; ledger Entry 208 | 1.498 giữ / 444 bỏ (CHƯA XÁC MINH lại) |
| 18 | delay dùng cho daily backfill | `packages/core/backend/src/data_ingest/tasks.py:2022, 2058` | `_PROVIDER_INTER_SYMBOL_DELAY.get(...)` |
| 19 | SoftTimeLimitExceeded swallow | `packages/core/backend/src/data_ingest/tasks.py:931-934`, `:2113-2116`, `:2248-2294` | O4 |
| 20 | tests hiện có | `data_ingest/tests/test_tasks.py:68-92`, `market_data/tests/test_vnbroker_daily_history_guard.py`, `test_vnbroker_adapter_circuit_fallback.py`, `service_ops/tests/test_soc_tasks.py`, `service_ops/tests/test_dataops_backfill_fixes.py:119` | khớp |

**Lưu ý trung thực số liệu:** các đếm "418/429" bằng grep log trước đây có false-positive từ mili-giây timestamp — KHÔNG dùng làm bằng chứng rate-limit. Bằng chứng thật là `rate_limited_requests` chưa bao giờ được ghi trong đường daily. Plan không dựa vào số đếm log.

## 2. Tiêu chí nghiệm thu (Given/When/Then)

- **AC1** Delay VCI daily == 1.5 (KBS/default không đổi):
  - Given code sau merge, When đọc `_PROVIDER_INTER_SYMBOL_DELAY`, Then `['VCI'] == 1.5`, `['KBS'] == 0.12`, `_DEFAULT_INTER_SYMBOL_DELAY == 0.12`.
- **AC2** Rate-limit → backoff dài (lỗi thường giữ backoff ngắn cũ):
  - Given `_fetch_daily_history_with_retry` với `fetch_daily_history` raise `VnbrokerRateLimitError`, When retry, Then `time.sleep` được gọi với giá trị **∈ {10.0, 20.0}** (base 10s, factor 2, max 30s, budget còn đủ) — không phải {0.5, 1.0, 2.0}.
  - Given `fetch_daily_history` raise `RuntimeError` thường, When retry, Then `time.sleep` ∈ {0.5, 1.0} (patch sleep + assert, không chỉ call_count) — O10.
  - Test patch `data_ingest.tasks.time.sleep` để đo, không chờ thật.
- **AC3** `record_provider_failure` được gọi với `rate_limited=True` khi daily-history gặp tín hiệu rate-limit, và KHÔNG ghi nhầm khi lỗi thường:
  - Given `fetch_daily_history('ACB', source='VCI')` và `quote_client.history` raise exception type `RateLimitError`/`TooManyRequests` hoặc HTTP error status_code=429/418, hoặc message chứa 'too many requests'/'rate limit'/'http 429'/'http 418', Then `record_provider_failure` được gọi với `rate_limited=True`.
  - Given raise `Exception('connection timeout')` thường, Then `record_provider_failure` được gọi không `rate_limited=True`.
  - Negative test bắt buộc (O2): `'timeout after 429ms'`, `'connection refused port 4290'`, `'count 418 rows'` → `rate_limited=False`.
  - Empty DataFrame → `rate_limited=False`.
- **AC4** Circuit refresh:
  - Given row `VnbrokerProviderHealth` state `OPEN`, `circuit_opened_at = now - cooldown - 1s`, `consecutive_failures = threshold-1` (hoặc threshold=1 qua patch config), When `is_circuit_open(provider)` chuyển `HALF_OPEN` rồi `record_provider_failure(provider, '...', rate_limited=True)`, Then `circuit_opened_at` mới ≈ now (Δ ≤ 2s) và `is_circuit_open(provider) is True` ngay sau đó.
- **AC5** Test liên quan pass trên VPS Postgres (liệt kê đủ module):
  - `data_ingest.tests.test_tasks`
  - `market_data.tests.test_vnbroker_daily_history_guard`
  - `market_data.tests.test_vnbroker_adapter_circuit_fallback` (2 contract test slice trước — không regression)
  - `market_data.tests.test_vnbroker_provider_health` (file mới — circuit refresh)
  - `service_ops.tests.test_soc_tasks`
  - `service_ops.tests.test_dataops_backfill_fixes`
  - Baseline pre-existing: slice trước ghi 4 failure BE pre-existing (không phải do slice này) — coder phân biệt đỏ mới bằng tên test + commit sha; đỏ mới = test mới thêm hoặc assertion mới fail.
- **AC6** (ops, falsifiable — O12): nếu trong cửa sổ verify có 418/429 thật → `rate_limited_requests` cho VCI được ghi (>0) và ghi số. Nếu không có 418/429 thật → ghi `CHƯA CHẠY` + lý do trong evidence, **không** PASS. Verify thêm `https://<host>/health.json` so commit. Không có `SoftTimeLimitExceeded` cho job đêm days=10.
- **AC7** (O4) Soft-limit phải failed, không success rỗng:
  - Given backoff dài vượt soft limit, When `_fetch_and_upsert_bucket` hoặc thread runner gặp `SoftTimeLimitExceeded`, Then exception được re-raise (không bị nuốt ở `tasks.py:931-934` / `:2113-2116`), top-level handler `tasks.py:2248-2294` đặt `BackfillExecutionRun.status='failed'` + `ServiceRunLog status='failed'`. Assert không có run báo success với 0 dòng.
- **AC8** (O5) Rate-limit → không fallback KBS:
  - Given `fetch_daily_history('ACB', source='VCI')` và VCI raise rate-limit, Then KBS không được thử (`import_module` cho kbs không được gọi; `record_provider_failure` chỉ cho VCI).
  - Given lỗi thường (ví dụ connection timeout), Then KBS vẫn được thử (fallback) như hiện tại.

## 3. Ước lượng thời gian

Nguồn số (O6):
- `tasks.py:2215` `soft_time_limit=10800` (3h) — **SSOT cho escalate job đêm/CN**.
- `scheduler_catalog.py:117` `max_expected_run_seconds=28800` (8h) — ngưỡng "possibly stuck" của scheduler, không phải time limit.
- `PLAN_INGEST_REDUCE_1216.md:192` ước lượng CN 5000-15000s (đo slice trước, VCI-only, delay 0.5s).

Giả định: n=1498 mã, serial (workers=1), delay VCI 1.5s/mã, HTTP latency trung bình 0.3-1.0s/mã, retry chỉ khi lỗi, **backoff budget 300s/run** (§7.1).

- Job đêm `days=10`: sàn delay `1498 × 1.5 = 2247s` + latency `~450-1500s` + backoff budget ≤300s → **ước lượng 3000-6300s**, dưới 10800s. Margin ~4500s.
- Job sâu Chủ nhật `days=1825`: cùng 1498 request, payload lớn hơn; slice trước đo 5000-15000s với delay 0.5s. Với delay 1.5s (+1498s) và budget 300s → **ước lượng 6800-16800s**. So với soft_time_limit 10800s: có nguy cơ vượt. Quyết định: **escalate nếu ≥ 9000s hoặc SoftTimeLimitExceeded** — ghi blocker + đề xuất `max_workers>1` hoặc tách batch; **không** tự ý đổi code/soft limit trong slice này (Non-goals). So với `max_expected_run_seconds=28800` (8h) thì vẫn dưới ngưỡng "possibly stuck" nếu < 28800s.
- Worst-case backoff nếu không có budget: 1498 × (10+20)s = 44940s (12.48h) > 10800s. Với budget 300s, tổng sleep ≤300s.

## 4. SCOPE + Non-goals + LIMIT + Rollback

**SCOPE (file chạm khi coder implement):**

- `packages/core/backend/src/data_ingest/tasks.py:84` — `_PROVIDER_INTER_SYMBOL_DELAY['VCI']`: `0.5 → 1.5`.
- `packages/core/backend/src/data_ingest/tasks.py:750-782` — `_fetch_daily_history_with_retry`: phân nhánh backoff dài khi exception là `VnbrokerRateLimitError`, thêm budget param.
- `packages/core/backend/src/data_ingest/tasks.py` (import) — import `VnbrokerRateLimitError`, `SoftTimeLimitExceeded` (đã import `:18`).
- `packages/core/backend/src/data_ingest/tasks.py:88-90` — thêm hằng số: `_DAILY_HISTORY_RATE_LIMIT_BACKOFF_SECONDS = 10.0`, `_DAILY_HISTORY_RATE_LIMIT_BACKOFF_MAX_SECONDS = 30.0`, `_DAILY_HISTORY_RATE_LIMIT_BACKOFF_BUDGET_SECONDS = 300.0`.
- `packages/core/backend/src/data_ingest/tasks.py:931-934`, `:2113-2116` — thêm `except SoftTimeLimitExceeded: raise` trước `except Exception`.
- `packages/core/backend/src/data_ingest/tasks.py:2022/2058` — truyền budget vào retry (tạo `{'remaining': 300.0}` per bucket).
- `packages/core/backend/src/market_data/vnbroker_adapter.py` — thêm class `VnbrokerRateLimitError(VnbrokerAdapterError)`; helper `_is_rate_limited_exception(exc)` (type/status code/specific phrases); sửa `fetch_daily_history` except block (`:835-838`) để: rate-limit → `record_provider_failure(..., rate_limited=True)` + raise; ngược lại swallow + fallback.
- `packages/core/backend/src/market_data/vnbroker_provider_health.py:167-170` — refresh `circuit_opened_at` khi fail lại ở ngưỡng/half-open.
- `packages/core/backend/src/market_data/management/commands/backfill_adj_close_legacy.py:100-112` — bọc fetch trong `try/except (VnbrokerRateLimitError, Exception)` → log warning + sleep 5s nếu rate-limit + `return None` (O1).
- Tests:
  - `packages/core/backend/src/data_ingest/tests/test_tasks.py` — AC1, AC2, AC7.
  - `packages/core/backend/src/market_data/tests/test_vnbroker_daily_history_guard.py` — AC3 (incl. negative), AC8.
  - `packages/core/backend/src/market_data/tests/test_vnbroker_provider_health.py` (mới) — AC4.
- (Tuỳ chọn) comment stale trong `service_ops/scheduler_catalog.py:85`, `service_ops/registry.py:216`.

**Non-goals (xác nhận, KHÔNG làm):**

- **Không** đổi interval/realtime jobs (price-board, warm, prefetch) — follow-up ops riêng.
- **Không** thêm provider mới.
- **Không** đổi threshold/cooldown mặc định circuit (`DEFAULT_CIRCUIT_THRESHOLD=5`, `_cooldown_seconds=300`).
- **Không** đụng `soft_time_limit`/`time_limit` (10800/11400).
- **Không** sửa `service_ops/beat_reconcile.py` (kwargs sync PR riêng).
- **Không** đụng job sâu CN (`deep-history-bootstrap-weekly`, days=1825) trong settings.
- **Không** đưa 403 vào classifier mặc định.
- **Không** đổi `_DAILY_HISTORY_ALLOWED_SOURCES`.

**LIMIT:** tối đa 3 vòng sửa plan/code. Sau 3 vòng chưa xanh → ghi blocker + partial state, dừng.

**Rollback (revert + state runtime):**

- Code: `tasks.py:84` 1.5→0.5; xoá hằng số/nhánh rate-limit; `vnbroker_adapter.py` revert except block; `vnbroker_provider_health.py:167-170` revert; `backfill_adj_close_legacy.py` revert try/except.
- Runtime DB (nếu đã deploy): delay về 0.5 tự động sau redeploy (code); circuit row KBS/VCI giữ nguyên (không reset) — không đụng PT kwargs; `rate_limited_requests` chỉ dừng tăng. Không cần migration.

## 5. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode/subq-savant-1.4-free#max, opencode-go/subq-savant-1.4-free#max
```

Auditor độc lập theo provider/slot (Owner directive 2026-12-16): 2 slot subq khác provider; không bắt buộc khác family. Coder không có variant reasoning → `highest-variant: none-available`.

## 6. Lessons áp dụng

`Lessons áp dụng: [L-002, L-M02-multi-agent, L-005, L-B01, L-B02, L-V01, L-V04, L-G02, L-M07, L-T01]`

Checklist tick (cite file:line):

- [ ] L-002 (`docs/LESSONS/multi-agent.md:19`): khai claim TRƯỚC khi sửa — claim commit `a89cf1cfd` đã có.
- [ ] L-M02-multi-agent (`docs/LESSONS/multi-agent.md:94`): branch = `feat/ingest-vci-guard-1216` đúng y ký tự.
- [ ] L-005 (`docs/LESSONS/multi-agent.md:55`): `git status --short` sạch + hook verify trước worktree mới.
- [ ] L-B01 (`docs/LESSONS/backend.md:6`): BE test cần Postgres thật trên VPS.
- [ ] L-B02 (`docs/LESSONS/backend.md:20`): xác nhận đường dẫn test đúng.
- [ ] L-V01 (`docs/LESSONS/verification.md:10`): patch `time.sleep` để đo, không chờ thật.
- [ ] L-V04 (`docs/LESSONS/verification.md:73`): assert giá trị thật + test dương tính.
- [ ] L-G02 (`docs/LESSONS/build-gates.md:19`): không báo PASS cho thứ chưa chạy.
- [ ] L-M07 (`docs/LESSONS/multi-agent-2.md:34`): gate fail chỉ trong worktree → đo 3 lần trước `--no-verify`; waiver `SKIP_PRE_PUSH_GATE=1` như slice trước.
- [ ] L-T01 (`docs/LESSONS/tooling-traps.md:44`): giữ line-ending/EOL đúng blob gốc, `git diff --numstat` khớp dự kiến trước khi stage (B4 errata theo B3-r2 subq N1 + subq-go N4 — dòng :44, không lẫn L-T02 citation ở :66).

## 7. Cơ chế chi tiết (cho coder)

### 7.1 Backoff trong `_fetch_daily_history_with_retry`

Hiện tại (`tasks.py:750-782`): retry khi `fetch_daily_history` raise; backoff ngắn `0.5 * 2^(attempt-1)` capped 2.0.

Sau sửa:
```python
_DAILY_HISTORY_RETRY_ATTEMPTS = 3
_DAILY_HISTORY_RETRY_BACKOFF_SECONDS = 0.5
_DAILY_HISTORY_RETRY_BACKOFF_MAX_SECONDS = 2.0
_DAILY_HISTORY_RATE_LIMIT_BACKOFF_SECONDS = 10.0
_DAILY_HISTORY_RATE_LIMIT_BACKOFF_MAX_SECONDS = 30.0
_DAILY_HISTORY_RATE_LIMIT_BACKOFF_BUDGET_SECONDS = 300.0
```
Signature retry thêm `rate_limit_backoff_budget: dict | None = None` (mutable `{'remaining': 300.0}`). Trong except:
- nếu `isinstance(exc, VnbrokerRateLimitError)`:
  - desired = `min(10.0 * 2^(attempt-1), 30.0)`
  - nếu budget: desired = `min(desired, budget['remaining'])`; budget['remaining'] -= desired
  - backoff = desired
- ngược lại: backoff cũ `min(0.5 * 2^(attempt-1), 2.0)`.
- `time.sleep(backoff)`.

Import: `from market_data.vnbroker_adapter import fetch_daily_history, VnbrokerRateLimitError`.

### 7.2 Phân loại trong `fetch_daily_history`

Thêm:
```python
class VnbrokerRateLimitError(VnbrokerAdapterError):
    """VCI/KBS trả về rate limit — caller nên retry sau backoff dài."""
```

Helper (không match số trần):
```python
_RATE_LIMIT_PHRASES = (
    'too many requests', 'rate limit', 'rate_limit', 'ratelimit',
    'http 429', 'http 418', 'status 429', 'status 418',
    'error 429', 'error 418', 'code 429', 'code 418',
)
def _is_rate_limited_exception(exc) -> bool:
    for attr in ('status_code', 'status', 'code'):
        if getattr(exc, attr, None) in (418, 429):
            return True
    resp = getattr(exc, 'response', None)
    if resp is not None and getattr(resp, 'status_code', None) in (418, 429):
        return True
    name = type(exc).__name__.lower()
    if 'ratelimit' in name or 'rate_limit' in name or 'toomanyrequests' in name:
        return True
    msg = str(exc).lower()
    return any(p in msg for p in _RATE_LIMIT_PHRASES)
```

Sửa except block (`vnbroker_adapter.py:835-838`):
```python
except Exception as exc:
    last_error = exc
    if _is_rate_limited_exception(exc):
        record_provider_failure(current_source, str(exc), rate_limited=True)
        logger.warning('fetch_daily_history %s rate-limited for %s: %s', current_source, symbol_upper, exc)
        raise VnbrokerRateLimitError(f'{current_source} rate limited for {symbol_upper}: {exc}') from exc
    record_provider_failure(current_source, str(exc))
    logger.warning('fetch_daily_history %s failed for %s: %s', current_source, symbol_upper, exc)
    continue
```
Rate-limit → **không fallback** (tránh KBS timeout) và raise để outer retry. Empty DataFrame → `record_provider_failure(..., 'empty DataFrame')` (rate_limited default False).

### 7.3 Fix circuit (`vnbroker_provider_health.py:167-170`)

```python
if row.consecutive_failures >= max(1, threshold):
    was_open = row.circuit_state == model.CircuitStateChoices.OPEN
    was_half_open = row.circuit_state == model.CircuitStateChoices.HALF_OPEN
    row.circuit_state = model.CircuitStateChoices.OPEN
    if (not was_open) or was_half_open or row.circuit_opened_at is None:
        row.circuit_opened_at = now
else:
    row.circuit_state = model.CircuitStateChoices.CLOSED
```

### 7.4 Caller `backfill_adj_close_legacy.py:100-112` (O1)

Bọc fetch:
```python
def _fetcher_for(symbol: str):
    def fetch(trade_date):
        try:
            rows = fetch_daily_history(symbol, start_date=..., end_date=..., source='VCI')
        except Exception as exc:  # noqa: BLE001
            logger.warning('backfill_adj_close_legacy %s failed: %s', symbol, exc)
            if isinstance(exc, VnbrokerRateLimitError):
                time.sleep(5.0)
            return None
        for item in rows:
            if str(item['date'])[:10] == str(trade_date):
                return Decimal(str(item['close']))
        return None
    return fetch
```
Import `VnbrokerRateLimitError` trong command.

### 7.5 Re-raise SoftTimeLimitExceeded (O4)

Trong `_fetch_and_upsert_bucket` (`tasks.py:931`):
```python
except SoftTimeLimitExceeded:
    raise
except Exception as exc:
    ...
```
Trong thread runner (`tasks.py:2115`):
```python
except SoftTimeLimitExceeded:
    raise
except Exception as exc:
    logger.error('backfill thread [%s] raised: %s', provider, exc)
    ...
```
Top-level `tasks.py:2248-2294` đã xử lý SoftTimeLimitExceeded → status failed. Đảm bảo không bị nuốt.

## 8. Task breakdown cho coder

### 8.1 Fail-before trên VPS staging

Quy trình (O8: image chỉ có `cutover`, teardown race đã biết):
1. Push nhánh: `git push origin feat/ingest-vci-guard-1216`.
2. Trên VPS: `cd /opt/vninvest && git fetch origin feat/ingest-vci-guard-1216 && git worktree add /tmp/wt-ingest-vci-guard-1216 origin/feat/ingest-vci-guard-1216`.
3. Tạo DB tạm `ingest_vci_guard_1216` trên `vninvest-core-db`.
4. Chạy (image `:cutover`, không `:staging`):
   ```
   docker run --rm --network vninvest-staging_vninvest_network \
     -v /tmp/wt-ingest-vci-guard-1216/packages/core/backend:/app \
     -e CORE_DATABASE_URL="postgresql://vninvest:${PW}@vninvest-core-db:5432/ingest_vci_guard_1216" \
     -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:cutover \
     manage.py test data_ingest.tests.test_tasks market_data.tests.test_vnbroker_daily_history_guard market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_vnbroker_provider_health service_ops.tests.test_soc_tasks service_ops.tests.test_dataops_backfill_fixes --noinput
   ```
5. Teardown race (đã biết): `CORE_DB_CONN_MAX_AGE=0` + `DROP DATABASE ... WITH (FORCE)` hoặc terminate connections trước DROP. Dọn DB tạm + worktree (bắt buộc kể cả khi đỏ).

**Fail-before (O11):** viết test trước, chạy trên `origin/dev` để log RED thật (tên test + failure) trước khi implement; sau sửa phải xanh. Lưu log vào evidence.

Test cụ thể (patch `time.sleep` để đo, không chờ thật):
- `test_tasks.py`:
  - `test_provider_inter_symbol_delay_vci_is_1_5`: assert delay.
  - `test_fetch_and_upsert_bucket_rate_limit_uses_long_backoff`: patch fetch side_effect=`VnbrokerRateLimitError('429')`, patch sleep; assert sleep called với `10.0` (retry 1) và tổng 2 lần sleep {10.0, 20.0}; fetch call_count=3; budget param truyền vào.
  - `test_fetch_and_upsert_bucket_rate_limit_budget_exhausted`: budget `{'remaining': 0.0}` → sleep `0.0`.
  - `test_fetch_and_upsert_bucket_normal_error_keeps_short_backoff`: side_effect=`RuntimeError`; assert sleep ∈ {0.5,1.0} (patch sleep + assert, không chỉ call_count) — O10.
  - `test_fetch_and_upsert_bucket_reraises_soft_time_limit`: side_effect=`SoftTimeLimitExceeded`; assert propagate.
- `test_vnbroker_daily_history_guard.py`:
  - `test_fetch_daily_history_records_rate_limited_on_429`: HTTP error status_code=429 → rate_limited=True.
  - `test_fetch_daily_history_records_rate_limited_on_418`: status_code=418.
  - `test_fetch_daily_history_records_rate_limited_on_phrase`: message 'Too Many Requests' / 'rate limit'.
  - `test_fetch_daily_history_negative_no_rate_limit_on_bare_numbers`: 'timeout after 429ms', 'connection refused port 4290', 'count 418 rows' → rate_limited=False.
  - `test_fetch_daily_history_normal_error_not_rate_limited`: 'connection timeout' → not rate_limited.
  - `test_fetch_daily_history_rate_limit_no_fallback_to_kbs` (AC8): import_module call count == 1 (VCI only).
  - `test_fetch_daily_history_normal_error_falls_back_to_kbs` (AC8): import_module call count == 2.
- `test_vnbroker_provider_health.py` (mới):
  - `test_circuit_opened_at_refreshes_on_half_open_failure`: patch threshold=1; row OPEN opened_at=now-cooldown-1s; is_circuit_open → HALF_OPEN; record_provider_failure(...); assert opened_at mới ≈ now (Δ≤2s) và is_circuit_open is True.

### 8.2 Gates

- `node packages/web/scripts/check-multi-agent.mjs` exit 0.
- BE tests trên VPS Postgres (§8.1).
- `makemigrations --check --dry-run` exit 0.
- pre-push-gate: **không** yêu cầu exit 0 trong worktree (O9). Chiến lược waiver như slice trước: `SKIP_PRE_PUSH_GATE=1` kill-switch chính thức, kèm bằng chứng đo trên main (drift có sẵn) + ghi PR body/ledger. Bổ sung L-M07 và L-T01.

### 8.3 Deploy sau merge (chỉ code+test; không PT kwargs change)

- Merge `--ff-only` vào `dev`, push.
- Deploy staging: `bash scripts/deploy-staging.sh` rồi `bash scripts/deploy-staging.sh --verify`.
- Không cần cập nhật PT kwargs.

### 8.4 Verify sau deploy

- `GET /operator/soc/vnbroker/provider-health/` payload: `rate_limited_requests` VCI.
- Job đêm days=10: không `SoftTimeLimitExceeded`; thời lượng < 10800s; `health.json` so commit.
- Job sâu CN days=1825: đo thời lượng; nếu ≥9000s hoặc SoftTimeLimitExceeded → escalate.
- Theo dõi log KBS: không còn 40522 failures lặp mỗi cycle.

## 9. Rủi ro / câu hỏi mở

1. **403 chưa đưa vào classifier** — nếu VCI trả 403 thật sự là rate-limit, bỏ sót. Chưa có bằng chứng. Follow-up nếu thấy 403 lặp + rate_limited=0.
2. **Watcher log race** — daily path không dùng watcher (chỉ inspect exception). Nếu vnbroker chỉ log 'rate limit' mà không raise, classifier bỏ sót. Follow-up nếu rate_limited=0 dù log có 'rate limit'.
3. **Caller management commands** — legacy command giờ bắt exception (O1); 3 command còn lại giữ try/except. Không retry/sleep dài ở tầng command (chấp nhận; ops tool).
4. **Rate-limit backoff diện rộng** — budget 300s caps tổng sleep; nếu vẫn vượt 10800s → blocker + escalate.
5. **KBS vẫn trong fallback chain** — circuit fix giảm gọi lặp nhưng KBS vẫn thử khi VCI lỗi thường. Theo dõi.
6. **Universe 1498** chưa xác minh lại (CHƯA XÁC MINH).
7. **Test import** — coder import `VnbrokerRateLimitError` từ `market_data.vnbroker_adapter`.

## 10. Definition of Done

- [ ] AC1-AC5, AC7, AC8 pass (unit test trên VPS Postgres); AC6 đóng theo falsifiable rule ở §2 (có 418/429 thật thì ghi số, không có thì CHƯA CHẠY + lý do — không tính fail slice).
- [ ] AC5: suite liệt kê pass NGOẠI TRỪ 4 failure pre-existing đã đối chứng ở slice trước (phân biệt bằng tên test + sha base); không regression 2 contract test slice trước.
- [ ] check-multi-agent exit 0; BE tests pass; makemigrations --check exit 0.
- [ ] pre-push-gate waiver ghi rõ (SKIP_PRE_PUSH_GATE=1 + bằng chứng).
- [ ] Merge `--ff-only` vào `dev`, push.
- [ ] Ledger entry + handoff ghi theo Rule 19.
- [ ] `docs/evidence/ingest-vci-guard-1216/gates.md` (lowercase) với commit sha, exit code từng cổng, AC pass/fail (AC6 ghi CHƯA CHẠY nếu không có 418/429).
- [ ] Claim close (status done) sau merge.
