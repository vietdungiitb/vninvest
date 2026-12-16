# PLAN: INGEST-VCI-GUARD-1216 — siét VCI delay / backoff / circuit

> Slice ID: `INGEST-VCI-GUARD-1216` · Branch: `feat/ingest-vci-guard-1216` · Claim commit: `a89cf1cfd`.
> Tác giả plan: planner Tier-E (opencode-go/beam-contributor#max). Chỉ planning, **KHÔNG sửa source**.
> Plan trước liên quan: `docs/PLAN_INGEST_REDUCE_1216.md` (§8.1 ghi nhận follow-up bug circuit_opened_at; §8.2 ghi nhận fallback KBS còn sót).
> Mục tiêu: Owner duyệt giảm tần suất VCI để tránh bị chặn IP như KBS (VCI hiện là đường daily duy nhất). Siét 3 điểm: delay, phân loại rate-limit + backoff dài, fix circuit refresh.

## 1. Mục tiêu + bằng chứng đã tự mở đọc

**Mục tiêu:** giảm rủi ro VCI bị chặn IP và tránh KBS bị gọi lặp (40522 failures) bằng 3 thay đổi tối thiểu:

1. Delay VCI daily backfill `0.5s → 1.5s` (KBS/default không đổi).
2. Phân loại rate-limit (`418`/`429`/`RateLimitError`/`'rate limit'`/`'too many requests'`) trong đường daily-history: ghi `rate_limited=True`, backoff **dài (thứ tự giây)** trước khi retry; lỗi thường giữ backoff ngắn cũ.
3. Fix bug `circuit_opened_at` không refresh khi fail lại ở ngưỡng/half-open (KBS bị gọi liên tục).

**Bằng chứng (đã mở file xác minh, HEAD `a89cf1cfd`):**

| # | Claim coordinator | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | `_HISTORY_PROVIDERS=['VCI']` | `packages/core/backend/src/data_ingest/tasks.py:78-80` | khớp |
| 2 | delay/retry VCI 0.5, 3 lần, backoff 0.5→2.0 | `packages/core/backend/src/data_ingest/tasks.py:83-90` | khớp (`_PROVIDER_INTER_SYMBOL_DELAY['VCI']=0.5`, `_DAILY_HISTORY_RETRY_ATTEMPTS=3`, `_DAILY_HISTORY_RETRY_BACKOFF_SECONDS=0.5`, `_..._MAX=2.0`) |
| 3 | `_fetch_daily_history_with_retry` chỉ retry khi raise | `packages/core/backend/src/data_ingest/tasks.py:750-782` | khớp (except Exception → sleep ngắn → retry; return rows nếu thành công) |
| 4 | `fetch_daily_history` swallow mọi exception, record_provider_failure không rate_limited | `packages/core/backend/src/market_data/vnbroker_adapter.py:737-843` (đặc biệt `:807`, `:837`) | khớp (`record_provider_failure(current_source, 'empty DataFrame')` và `record_provider_failure(current_source, str(exc))` đều không truyền `rate_limited`) |
| 5 | `_DAILY_HISTORY_ALLOWED_SOURCES=('VCI','KBS')` | `packages/core/backend/src/market_data/vnbroker_adapter.py:33` | khớp (KBS vẫn trong fallback chain) |
| 6 | record_provider_failure có param rate_limited | `packages/core/backend/src/market_data/vnbroker_provider_health.py:143-176` | khớp (param `rate_limited: bool=False`, cộng `rate_limited_requests`) |
| 7 | BUG circuit: opened_at chỉ set khi None | `packages/core/backend/src/market_data/vnbroker_provider_health.py:167-170` | khớp (`if row.circuit_opened_at is None: row.circuit_opened_at = now`) |
| 8 | is_circuit_open half-open sau cooldown | `packages/core/backend/src/market_data/vnbroker_provider_health.py:197-205` | khớp |
| 9 | `_RateLimitWatcher` intraday pattern | `packages/core/backend/src/market_data/vnbroker_adapter.py:63-73`, `:1201-1218` | khớp (intercept log 'rate limit') |
| 10 | DnseRateLimitError precedent | `packages/core/backend/src/market_data/vnbroker_adapter.py:59-61` | khớp (class chuyên dụng cho DNSE) |
| 11 | Caller data_ingest | `packages/core/backend/src/data_ingest/tasks.py:770` (`rows = fetch_daily_history(symbol, **history_kwargs)`) | khớp |
| 12 | Caller management commands (4) | `market_data/management/commands/reanchor_provider_cohort.py:43`, `reanchor_all_to_provider.py:55`, `fill_missing_adj_close.py:35`, `backfill_adj_close_legacy.py:102` | khớp (tất cả wrap `try/except Exception` → `rows=[]`) |
| 13 | service_ops SOC tests | `service_ops/tests/test_soc_tasks.py:1216-1230` | khớp (fetch_daily_history source KBS) |
| 14 | soft_time_limit | `packages/core/backend/src/data_ingest/tasks.py:2211-2217` | `time_limit=11400`, `soft_time_limit=10800` |
| 15 | universe ~1498 | `docs/PLAN_INGEST_REDUCE_1216.md` §1 dòng 11; ledger Entry 208 | 1.498 giữ / 444 bỏ (CHƯA XÁC MINH lại trong slice này) |
| 16 | delay dùng cho daily backfill | `packages/core/backend/src/data_ingest/tasks.py:2022, 2058` | `_PROVIDER_INTER_SYMBOL_DELAY.get(provider.upper(), _DEFAULT_INTER_SYMBOL_DELAY)` |
| 17 | tests hiện có | `data_ingest/tests/test_tasks.py:68-92` (retry RuntimeError), `market_data/tests/test_vnbroker_daily_history_guard.py`, `test_vnbroker_adapter_circuit_fallback.py`, `service_ops/tests/test_soc_tasks.py`, `service_ops/tests/test_dataops_backfill_fixes.py:119` | khớp |

**Lưu ý trung thực số liệu:** các đếm "418/429" bằng grep log trước đây có false-positive từ mili-giây timestamp — KHÔNG dùng làm bằng chứng rate-limit đã xảy ra. Bằng chứng thật để lại là `rate_limited_requests` chưa bao giờ được ghi trong đường daily (hiện = 0 theo coordinator đo 16/12). Plan không dựa vào số đếm log.

## 2. Tiêu chí nghiệm thu (Given/When/Then)

- **AC1** Delay VCI daily == 1.5 (KBS/default không đổi):
  - Given code sau merge, When đọc `_PROVIDER_INTER_SYMBOL_DELAY`, Then `_PROVIDER_INTER_SYMBOL_DELAY['VCI'] == 1.5`, `_PROVIDER_INTER_SYMBOL_DELAY['KBS'] == 0.12`, `_DEFAULT_INTER_SYMBOL_DELAY == 0.12`.
- **AC2** Rate-limit → backoff dài (lỗi thường giữ backoff ngắn cũ):
  - Given `_fetch_daily_history_with_retry` với `fetch_daily_history` raise `VnbrokerRateLimitError`, When retry, Then `time.sleep` được gọi với giá trị **∈ {10.0, 20.0}** (base 10s, factor 2, max 30s) — không phải {0.5, 1.0, 2.0}.
  - Given `fetch_daily_history` raise `RuntimeError` thường, When retry, Then `time.sleep` ∈ {0.5, 1.0} (không đổi hành vi cũ).
  - Test patch `data_ingest.tasks.time.sleep` để đo, không chờ thật.
- **AC3** `record_provider_failure` được gọi với `rate_limited=True` khi daily-history gặp tín hiệu rate-limit, và KHÔNG ghi nhầm khi lỗi thường:
  - Given `fetch_daily_history('ACB', source='VCI')` và `quote_client.history` raise `Exception('429 Too Many Requests')` (hoặc HTTP error status_code=429/418), Then `record_provider_failure` được gọi với `rate_limited=True` (assert kwargs).
  - Given raise `Exception('connection timeout')` thường, Then `record_provider_failure` được gọi **không** `rate_limited=True` (default False) — assert `rate_limited` không True.
  - Empty DataFrame → `rate_limited=False` (không đổi).
- **AC4** Circuit refresh:
  - Given row `VnbrokerProviderHealth` state `OPEN`, `circuit_opened_at = now - cooldown - 1s`, `consecutive_failures = threshold-1` (hoặc threshold=1 qua patch config), When `is_circuit_open(provider)` chuyển `HALF_OPEN` rồi `record_provider_failure(provider, '...', rate_limited=True)`, Then `circuit_opened_at` mới ≈ now (Δ ≤ 2s) và `is_circuit_open(provider) is True` ngay sau đó.
  - KBS (40522 failures) không bị gọi lại liên tục sau fix (theo dõi qua log/count).
- **AC5** Test liên quan pass trên VPS Postgres (liệt kê module):
  - `data_ingest.tests.test_tasks` (đặc biệt `test_fetch_and_upsert_bucket_retries_with_bounded_attempts`, test mới rate-limit backoff)
  - `market_data.tests.test_vnbroker_daily_history_guard`
  - `market_data.tests.test_vnbroker_adapter_circuit_fallback` (2 contract test của slice trước — không regression)
  - `service_ops.tests.test_soc_tasks`
  - `service_ops.tests.test_dataops_backfill_fixes`
  - `market_data.tests.test_vnbroker_provider_health` (nếu có) / test mới circuit refresh
  - Không regression 2 contract test của slice trước: `test_vnbroker_daily_history_guard` (2 test) và `test_vnbroker_adapter_circuit_fallback` (`HalfOpenTransitionTests`).
- **AC6** (ops, sau deploy): `rate_limited_requests` cho VCI bắt đầu được ghi khi gặp 418/429; không có `SoftTimeLimitExceeded` cho job đêm days=10.

## 3. Ước lượng thời gian

Giả định: n=1498 mã, serial (workers=1), delay VCI 1.5s/mã, HTTP latency trung bình 0.3-1.0s/mã, retry chỉ khi lỗi.

- Job đêm `days=10`: sàn delay `1498 × 1.5 = 2247s` + latency `~450-1500s` + retry (nếu có) → **ước lượng 3000-6000s**, dưới `soft_time_limit=10800s` (`tasks.py:2216`). Margin ~5000s.
- Job sâu Chủ nhật `days=1825`: cùng 1498 request, payload lớn hơn → **ước lượng 3500-9000s**, dưới 10800s nhưng margin hẹp (~2000s). Nếu rate-limit backoff kích hoạt trên nhiều mã, có thể vượt.
- Nếu CN ≥ 9000s hoặc xảy ra `SoftTimeLimitExceeded`: **escalate** (ghi blocker + đề xuất `max_workers>1` hoặc tách batch) — **không** tự ý đổi code trong slice này (Non-goals).
- Nếu rate-limit backoff kích hoạt diện rộng (≥ 10% mã): thời lượng có thể vượt 10800s → ghi blocker, không tự nới soft_time_limit trong slice này.

## 4. SCOPE + Non-goals + LIMIT + Rollback

**SCOPE (file chạm khi coder implement):**

- `packages/core/backend/src/data_ingest/tasks.py:84` — `_PROVIDER_INTER_SYMBOL_DELAY['VCI']`: `0.5 → 1.5`.
- `packages/core/backend/src/data_ingest/tasks.py:750-782` — `_fetch_daily_history_with_retry`: phân nhánh backoff dài khi exception là `VnbrokerRateLimitError`.
- `packages/core/backend/src/data_ingest/tasks.py` (import) — import `VnbrokerRateLimitError` từ adapter.
- `packages/core/backend/src/data_ingest/tasks.py:88-90` — thêm hằng số backoff rate-limit: `_DAILY_HISTORY_RATE_LIMIT_BACKOFF_SECONDS = 10.0`, `_DAILY_HISTORY_RATE_LIMIT_BACKOFF_MAX_SECONDS = 30.0`.
- `packages/core/backend/src/market_data/vnbroker_adapter.py` — thêm class `VnbrokerRateLimitError(VnbrokerAdapterError)` (sát `DnseRateLimitError:59-61`); thêm helper `_is_rate_limited_exception(exc)`; sửa `fetch_daily_history` except block (`:835-838`) để: nếu rate-limit → `record_provider_failure(current_source, str(exc), rate_limited=True)` + raise `VnbrokerRateLimitError`; ngược lại giữ swallow + fallback.
- `packages/core/backend/src/market_data/vnbroker_provider_health.py:167-170` — refresh `circuit_opened_at` khi fail lại ở ngưỡng/half-open (xem §6 cơ chế).
- Tests (file chạm):
  - `packages/core/backend/src/data_ingest/tests/test_tasks.py` — AC1 (delay), AC2 (backoff).
  - `packages/core/backend/src/market_data/tests/test_vnbroker_daily_history_guard.py` — AC3 (rate_limited flag).
  - `packages/core/backend/src/market_data/tests/test_vnbroker_provider_health.py` (tạo mới nếu chưa có) — AC4 (circuit refresh).
- (Tuỳ chọn) comment stale trong `service_ops/scheduler_catalog.py:85`, `service_ops/registry.py:216` — chỉ comment.

**Non-goals (xác nhận, KHÔNG làm):**

- **Không** đổi interval/realtime jobs (price-board, warm, prefetch) trong slice này — là follow-up ops riêng (lý do: scope siét VCI daily; realtime có cadence riêng và đã có watcher; tránh blast radius).
- **Không** thêm provider mới.
- **Không** đổi threshold/cooldown mặc định của circuit (`DEFAULT_CIRCUIT_THRESHOLD=5`, `_cooldown_seconds=300`) — chỉ fix refresh opened_at.
- **Không** đụng `soft_time_limit`/`time_limit` (10800/11400).
- **Không** sửa `service_ops/beat_reconcile.py` (kwargs sync là PR riêng — slice trước §8.1).
- **Không** đụng job sâu Chủ nhật (`deep-history-bootstrap-weekly`, days=1825) trong settings.
- **Không** đưa 403 vào classifier mặc định (chưa có bằng chứng).
- **Không** đổi `_DAILY_HISTORY_ALLOWED_SOURCES` (VCI/KBS vẫn allowed ở adapter; KBS bị circuit chặn).

**LIMIT:** tối đa 3 vòng sửa plan/code. Sau 3 vòng chưa xanh → ghi blocker + partial state, dừng.

**Rollback (revert):**

- `tasks.py:84`: `1.5 → 0.5`.
- `tasks.py` backoff: xoá hằng số rate-limit + nhánh; giữ backoff ngắn.
- `vnbroker_adapter.py`: xoá `VnbrokerRateLimitError` usage (hoặc giữ class unused), revert except block swallow-all.
- `vnbroker_provider_health.py:167-170`: revert `if row.circuit_opened_at is None`.
- Ops: không có thay đổi PT kwargs → không cần rollback DB.

## 5. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode/subq-savant-1.4-free#max, opencode-go/subq-savant-1.4-free#max
```

Auditor độc lập theo provider/slot (2 provider khác nhau của cùng model family subq-savant), khác coordinator và khác family coordinator (muse-ember). Coder không có variant reasoning → ghi `highest-variant: none-available`.

## 6. Lessons áp dụng

`Lessons áp dụng: [L-002, L-M02-multi-agent, L-005, L-B01, L-B02, L-V01, L-V04, L-G02]`

Checklist tick (đã mở file lesson thật — cite file:line):

- [ ] L-002 (`docs/LESSONS/multi-agent.md:19`): khai claim TRƯỚC khi sửa — claim commit `a89cf1cfd` đã có; coder không code khi claim stale.
- [ ] L-M02-multi-agent (`docs/LESSONS/multi-agent.md:94`): tên branch = `feat/<tên-agent>` đúng y ký tự (`feat/ingest-vci-guard-1216`); preflight chặn nếu lệch.
- [ ] L-005 (`docs/LESSONS/multi-agent.md:55`): `git status --short` sạch + hook verify trước khi tạo worktree mới.
- [ ] L-B01 (`docs/LESSONS/backend.md:6`): BE test cần Postgres thật trên VPS, không SQLite; thiếu → `CHƯA CHẠY`.
- [ ] L-B02 (`docs/LESSONS/backend.md:20`): xác nhận đường dẫn test đúng (`backend/src/.../tests/` vs `backend/tests/`) trước khi kết luận lỗi.
- [ ] L-V01 (`docs/LESSONS/verification.md:10`): phép đo/backoff assert phải có control biết trước đáp án; patch `time.sleep` để đo, không chờ thật.
- [ ] L-V04 (`docs/LESSONS/verification.md:73`): assert giá trị thật (`rate_limited=True`, sleep ∈ {10,20}), không chỉ `assertNotIn`/rỗng; có test dương tính.
- [ ] L-G02 (`docs/LESSONS/build-gates.md:19`): không báo PASS cho thứ chưa chạy — ghi `CHƯA CHẠY` + lý do.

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
```
Trong except:
- nếu `isinstance(exc, VnbrokerRateLimitError)`: backoff = `min(10.0 * 2^(attempt-1), 30.0)` → {10.0, 20.0}.
- ngược lại: backoff cũ → {0.5, 1.0} (capped 2.0).
- `time.sleep(backoff)`.

Import: `from market_data.vnbroker_adapter import fetch_daily_history, VnbrokerRateLimitError`.

### 7.2 Phân loại trong `fetch_daily_history`

Thêm:
```python
class VnbrokerRateLimitError(VnbrokerAdapterError):
    """VCI/KBS trả về rate limit (418/429/...) — caller nên retry sau backoff dài."""
```

Helper:
```python
def _is_rate_limited_exception(exc) -> bool:
    # status code attribute / response
    for attr in ('status_code', 'status', 'code'):
        if getattr(exc, attr, None) in (418, 429):
            return True
    resp = getattr(exc, 'response', None)
    if resp is not None and getattr(resp, 'status_code', None) in (418, 429):
        return True
    name = type(exc).__name__.lower()
    if 'ratelimit' in name or 'rate_limit' in name:
        return True
    msg = str(exc).lower()
    return any(tok in msg for tok in ('rate limit', 'too many requests', '429', '418'))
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
Lưu ý: rate-limit → **không fallback** (tránh KBS timeout) và raise để outer retry. Empty DataFrame → giữ `record_provider_failure(..., 'empty DataFrame')` (rate_limited default False).

### 7.3 Fix circuit (`vnbroker_provider_health.py:167-170`)

Hiện:
```python
if row.consecutive_failures >= max(1, threshold):
    row.circuit_state = model.CircuitStateChoices.OPEN
    if row.circuit_opened_at is None:
        row.circuit_opened_at = now
```
Sửa: refresh `opened_at` khi fail lại ở ngưỡng/half-open, không refresh khi đang OPEN trong cooldown:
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
`is_circuit_open` đã chuyển OPEN→HALF_OPEN khi cooldown hết; failure sau đó sẽ refresh. Nếu đang OPEN trong cooldown, không có call nào tới provider (is_circuit_open True) nên không refresh — tránh kéo dài cooldown vô hạn từ failure lẻ.

### 7.4 Caller management commands

4 command wrap `fetch_daily_history` trong `try/except Exception` → `rows=[]`. Với thay đổi raise rate-limit:
- Chúng vẫn catch và skip symbol (không crash).
- Không có long sleep ở tầng command (chấp nhận; ops tool).
- Nếu muốn retry, có thể gọi `_fetch_daily_history_with_retry` — nhưng plan **không** bắt buộc; giữ scope. Ghi rõ trong risk.

## 8. Task breakdown cho coder

### 8.1 Fail-before trên VPS staging

Theo `docs/STAGING_VPS_RUNBOOK.md` §12.3 (container dùng-một-lần + DB tạm, xoá sau chạy). Tóm tắt:
1. Push nhánh: `git push origin feat/ingest-vci-guard-1216`.
2. Trên VPS: `cd /opt/vninvest && git fetch origin feat/ingest-vci-guard-1216 && git worktree add /tmp/wt-ingest-vci-guard-1216 origin/feat/ingest-vci-guard-1216`.
3. Tạo DB tạm `ingest_vci_guard_1216` trên `vninvest-core-db`.
4. Chạy:
   ```
   docker run --rm --network vninvest-staging_vninvest_network \
     -v /tmp/wt-ingest-vci-guard-1216/packages/core/backend:/app \
     -e CORE_DATABASE_URL="postgresql://vninvest:${PW}@vninvest-core-db:5432/ingest_vci_guard_1216" \
     -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:staging \
     manage.py test data_ingest.tests.test_tasks market_data.tests.test_vnbroker_daily_history_guard market_data.tests.test_vnbroker_adapter_circuit_fallback service_ops.tests.test_soc_tasks service_ops.tests.test_dataops_backfill_fixes --noinput
   ```
5. Dọn DB tạm + worktree (bắt buộc kể cả khi đỏ).

**Fail-before (chứng minh test đỏ trên code cũ):** chạy suite trên `origin/dev` trước khi sửa và lưu log; sau sửa phải xanh. Coder chứng minh ít nhất 1 test mới (ví dụ assert `_PROVIDER_INTER_SYMBOL_DELAY['VCI'] == 1.5` hoặc backoff rate-limit) đỏ trên code cũ.

Test cụ thể cần viết (patch `time.sleep` để đo, không chờ thật):
- `test_tasks.py`:
  - `test_provider_inter_symbol_delay_vci_is_1_5`: assert `_PROVIDER_INTER_SYMBOL_DELAY['VCI'] == 1.5`, `['KBS'] == 0.12`, `_DEFAULT_INTER_SYMBOL_DELAY == 0.12`.
  - `test_fetch_and_upsert_bucket_rate_limit_uses_long_backoff`: patch `data_ingest.tasks.fetch_daily_history` side_effect = `VnbrokerRateLimitError('429')`, patch `data_ingest.tasks.time.sleep`; assert sleep called với `10.0` (lần retry 1) và tổng 2 lần sleep {10.0, 20.0}; call_count fetch = 3.
  - `test_fetch_and_upsert_bucket_normal_error_keeps_short_backoff`: side_effect = `RuntimeError` (đã có `test_fetch_and_upsert_bucket_retries_with_bounded_attempts`) — giữ nguyên, sleep ∈ {0.5, 1.0}.
- `test_vnbroker_daily_history_guard.py`:
  - `test_fetch_daily_history_records_rate_limited_on_429`: patch quote_client.history raise `Exception('429 Too Many Requests')`; patch `record_provider_failure`; assert called với `rate_limited=True`.
  - `test_fetch_daily_history_records_rate_limited_on_418`: raise `Exception('... 418 ...')` hoặc HTTP error status_code=418.
  - `test_fetch_daily_history_normal_error_not_rate_limited`: raise `Exception('connection timeout')`; assert `record_provider_failure` called không `rate_limited=True` (hoặc `rate_limited=False`).
- `test_vnbroker_provider_health.py` (mới):
  - `test_circuit_opened_at_refreshes_on_half_open_failure`: patch config threshold=1; tạo row OPEN với opened_at = now - cooldown - 1s; gọi `is_circuit_open` (→ HALF_OPEN); gọi `record_provider_failure(provider, 'boom', rate_limited=True)`; assert `circuit_opened_at` mới ≈ now (Δ ≤ 2s) và `is_circuit_open(provider) is True`.

### 8.2 Gates

- `node packages/web/scripts/check-multi-agent.mjs` exit 0.
- `node scripts/pre-push-gate.mjs` (VPS staging).
- `node scripts/check-experiment-env.mjs` (quét dòng mới gọi docker phải có dấu hiệu VPS).
- BE tests trên VPS Postgres (§8.1).
- `makemigrations --check --dry-run` exit 0 (không đổi model).

### 8.3 Deploy sau merge (chỉ code+test; không PT kwargs change)

- Merge `--ff-only` vào `dev`, push.
- Deploy staging: `bash scripts/deploy-staging.sh` (deploy thật) rồi `bash scripts/deploy-staging.sh --verify`.
- **Không** cần cập nhật PT kwargs (không đổi days/settings).
- Restart core-worker/core-beat không bắt buộc (code mới load khi container restart; deploy script xử lý).

### 8.4 Verify sau deploy

- `GET /operator/soc/vnbroker/provider-health/` payload: `rate_limited_requests` cho VCI bắt đầu được ghi khi gặp 418/429.
- Job đêm days=10: kiểm tra `ServiceRunLog`/`BackfillExecutionRun` không `SoftTimeLimitExceeded`; thời lượng < 10800s.
- Job sâu CN days=1825: đo thời lượng lần chạy đầu sau deploy; nếu ≥ 9000s hoặc `SoftTimeLimitExceeded` → escalate (không sửa trong slice).
- Theo dõi log KBS: không còn 40522 failures lặp mỗi cycle.

## 9. Rủi ro / câu hỏi mở

1. **403 chưa đưa vào classifier** — nếu VCI trả 403 thật sự là rate-limit, sẽ bị bỏ sót. Chưa có bằng chứng (grep log false-positive). Nếu sau deploy thấy 403 lặp + rate_limited=0, mở slice follow-up để thêm 403 vào classifier (cần Owner duyệt vì 403 có thể là auth).
2. **Watcher log race khi nhiều thread** — `_RateLimitWatcher` (intraday) attach/remove handler trên logger 'vnbroker' global; daily path hiện không dùng watcher (chỉ inspect exception). Nếu vnbroker lib chỉ log 'rate limit' mà không raise, classifier sẽ bỏ sót. Mitigation: `_is_rate_limited_exception` + message inspection; nếu sau deploy rate_limited=0 dù log có 'rate limit', bổ sung watcher pattern cho daily (follow-up).
3. **Caller management commands** — nếu chọn raise-exception (đã chọn), 4 command skip symbol khi rate-limit (không retry, không sleep). Chấp nhận vì là ops tool; nếu cần retry, gọi `_fetch_daily_history_with_retry` trong follow-up. Không đổi trong slice này để giữ scope.
4. **Rate-limit backoff diện rộng** có thể làm job đêm vượt 10800s. Không nới soft_time_limit trong slice; ghi blocker + escalate.
5. **KBS vẫn trong fallback chain** — slice này không loại KBS khỏi `_DAILY_HISTORY_ALLOWED_SOURCES` (Non-goals slice trước §8.2). Circuit fix giảm gọi lặp nhưng KBS vẫn được thử khi VCI fail. Theo dõi số lần thử KBS trong log.
6. **Universe 1498** chưa xác minh lại trong slice này (CHƯA XÁC MINH) — dùng số từ slice trước. Nếu thực tế khác, ước lượng thời gian §3 điều chỉnh.
7. **Test VnbrokerRateLimitError import** trong test_tasks — coder phải import từ `market_data.vnbroker_adapter` (hoặc patch `data_ingest.tasks.VnbrokerRateLimitError` nếu re-export). Plan đề xuất import trực tiếp trong test: `from market_data.vnbroker_adapter import VnbrokerRateLimitError`.

## 10. Definition of Done

- [ ] AC1, AC2, AC3 pass (unit test trên VPS Postgres).
- [ ] AC4 pass (circuit refresh).
- [ ] AC5: suite liệt kê pass; không regression 2 contract test slice trước.
- [ ] check-multi-agent exit 0; pre-push-gate + check-experiment-env exit 0.
- [ ] Merge `--ff-only` vào `dev`, push.
- [ ] Ledger entry + handoff ghi theo Rule 19.
- [ ] `docs/evidence/ingest-vci-guard-1216/gates.md` (lowercase) với commit sha, exit code từng cổng, AC pass/fail.
