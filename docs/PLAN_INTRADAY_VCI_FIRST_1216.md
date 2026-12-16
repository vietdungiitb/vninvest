# PLAN: INTRADAY-VCI-FIRST-1216 — VCI-first intraday + bỏ qua provider chết + circuit per-(symbol,provider)

> Slice ID: `INTRADAY-VCI-FIRST-1216` · Branch: `feat/intraday-vci-first-1216` · Claim commit: `7ae882886`.
> Tác giả plan: planner Tier-E (opencode-go/beam-contributor#max). Chỉ planning, **KHÔNG sửa source**.
> Mục tiêu: intraday tick/bar đóng băng từ 03/12 vì KBS bị DROP IP + warm circuit tự duy trì deadlock. Siét: VCI-first, bỏ qua provider health-circuit mở, warm circuit per-(symbol,provider), hủy thread khi timeout, ops mitigation.

## 1. Mục tiêu + bằng chứng đã tự mở đọc

**Mục tiêu:** intraday tick/bar được hydrate lại (warmed_up_count>0) bằng VCI, không bị KBS burn timeout và warm circuit deadlock.

**Bằng chứng tự mở code (HEAD `7ae882886`):**

| # | Claim coordinator | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | `_build_intraday_source_candidates` ra `['KBS','VCI','DNSE']` khi preferred=KBS | `market_data/vnbroker_adapter.py:156-167` | khớp (preferred first, rồi fallback; `_INTRADAY_FALLBACK_SOURCES` = `_SUPPORTED_PROVIDER_SOURCES` = VCI,KBS,DNSE,SSI) |
| 2 | `_fetch_intraday_frame` swallow exception, không record_provider_failure | `market_data/vnbroker_adapter.py:226-246` | khớp (last_error, continue; không record) |
| 3 | `_fetch_tape_with_timeout` per-symbol 8s, thread leak | `data_ingest/tasks.py:449-471` | khớp (`ThreadPoolExecutor(max_workers=1)`, `future.result(timeout=...)`, `shutdown(wait=False, cancel_futures=True)` trên timeout) |
| 4 | `_DEFAULT_WARM_PER_SYMBOL_TIMEOUT_SECONDS=8` | `data_ingest/tasks.py:114` | khớp |
| 5 | warm circuit per symbol, skip 24h | `data_ingest/tasks.py:128-159` | khớp (`_circuit_key='warm:circuit:{symbol}'`, threshold 3, skip 24h) |
| 6 | `_hydrate_intraday_symbols` skip circuit + record fail on timeout | `data_ingest/tasks.py:491-506` | khớp (`if _circuit_open(symbol): skipped_circuit++; _circuit_record(symbol, False)` on timeout) |
| 7 | FR-03 bound 600s | `data_ingest/tasks.py:108-112` | khớp (30×8=240s + DB < 600s) |
| 8 | global planner intraday path | `market_data/global_symbol_planner.py:215-260` | khớp (warm_intraday_universe.run(plan_items=...)) |
| 9 | provider health is_circuit_open | `market_data/vnbroker_provider_health.py:178-205` | khớp |
| 10 | VCI intraday standalone OK (100 rows/1.0s) | coordinator đo 16/12 tối | CHƯA XÁC MINH độc lập từ repo — là số đo staging |

**Số đo coordinator (CHƯA XÁC MINH độc lập từ repo):** IntradayTick max = 2026-12-03 07:59 UTC; warm chunk warmed_up_count=0/sources=[]/inserted=0; cache VNM=4,VCB=4,VIC=4; VCI standalone 100 rows/1.0s. Plan coi là giả thuyết đã đo, AC phải verify lại.

## 2. Tiêu chí nghiệm thu (Given/When/Then)

- **AC1** Candidate order khi preferred=KBS nhưng KBS health-circuit mở → KBS bị bỏ qua, VCI thử đầu tiên:
  - Given `is_circuit_open('KBS') is True`, When `_build_intraday_source_candidates('KBS')`, Then result == `['VCI', 'DNSE']` (hoặc `['VCI']` nếu DNSE thiếu key) — KBS không có trong list. Assert order list.
  - Given `is_circuit_open('KBS') is False`, When `_build_intraday_source_candidates('KBS')`, Then result starts with `'KBS'` (giữ hành vi cũ).
- **AC2** Warm circuit per-(symbol,provider):
  - Given `_circuit_record('VNM', 'KBS', False)` ×3, When `_circuit_open('VNM', 'KBS')`, Then True; `_circuit_open('VNM', 'VCI')` Then False.
  - Given sau đó `_circuit_record('VNM', 'VCI', True)`, Then `_circuit_open('VNM', 'VCI')` False và key (VNM,VCI) bị xóa.
  - VCI vẫn được thử và success reset đúng scope (không reset toàn symbol).
- **AC3** Timeout thread bị hủy / VCI fallback hoàn thành trong cùng attempt:
  - Given KBS timeout 8s, When `_fetch_tape_with_timeout` (single-source) timeout, Then future cancelled (`future.cancelled() or future.done()`), executor shutdown với `cancel_futures=True`, và `_hydrate` tiếp tục thử VCI trong cùng symbol; kết quả có source='VCI' nếu VCI trả dữ liệu. Tối thiểu VCI fallback hoàn thành trong cùng attempt (không `_timed_out` rò rỉ).
- **AC4** Ops mitigation (TRƯỚC deploy):
  - Lệnh đổi data_source + xóa circuit cache + verify tick mới (§7.6). Tiêu chí: `VnbrokerRuntimeConfig.data_source='VCI'` cho row default; `warm:circuit:*` cache rỗng; `IntradayTick max timestamp > thời điểm ops` trong 1 chu kỳ warm sau ops.
- **AC5** Test liên quan pass trên VPS Postgres (liệt kê module):
  - `data_ingest.tests.test_tasks` (warm/circuit/timeout tests)
  - `market_data.tests.test_vnbroker_daily_history_guard`
  - `market_data.tests.test_vnbroker_adapter_circuit_fallback`
  - `service_ops.tests.test_soc_tasks`
  - Không regression 2 contract test slice VCI-GUARD (`test_vnbroker_daily_history_guard`, `test_vnbroker_adapter_circuit_fallback`).
- **AC6** (ops, falsifiable): sau deploy + ops, warm chunk có `warmed_up_count>0, sources non-empty`. Nếu ngoài giờ giao dịch (không có tick mới) → ghi `CHƯA CHẠY` + cách phân biệt (so `IntradayTick max` trước/sau, hoặc chạy warm manual trong giờ) — không PASS.

## 3. Ước lượng thời gian

- Warm chunk 30 mã, VCI-first ~1s/mã → ~30s + DB/normalize → **< 60s**, dưới FR-03 bound 600s (`tasks.py:108-112`).
- Hiện tại burn 8s/mã → 240s + normalize → sát bound, deadlock do circuit skip.
- Nếu KBS health-circuit mở, candidate list bỏ KBS → không burn 8s timeout.

## 4. SCOPE + Non-goals + LIMIT + Rollback

**SCOPE (file chạm khi coder implement):**

- `packages/core/backend/src/market_data/vnbroker_adapter.py:156-167` — `_build_intraday_source_candidates`: skip source nếu `is_circuit_open(source)` True (import đã có `:24-27`).
- `packages/core/backend/src/data_ingest/tasks.py:128-159` — `_circuit_key/_circuit_open/_circuit_record`: thêm param `provider` (default None cho backward compat), key `warm:circuit:{symbol}:{provider}`.
- `packages/core/backend/src/data_ingest/tasks.py:449-471` — `_fetch_tape_with_timeout`: thêm param `source` (optional) để fetch single source; hoặc giữ multi-source nhưng trả source on timeout. Plan đề xuất thêm param `source` + loop trong hydrate.
- `packages/core/backend/src/data_ingest/tasks.py:473-506` — `_hydrate_intraday_symbols`: loop candidates; per candidate check `_circuit_open(symbol, source)`; fetch single source; on success `_circuit_record(symbol, source, True)`, warmed++, break; on timeout/fail `_circuit_record(symbol, source, False)`, continue.
- Tests:
  - `data_ingest/tests/test_tasks.py` — AC1/AC2/AC3.
  - `market_data/tests/test_vnbroker_daily_history_guard.py` — AC1 candidate order (mock `is_circuit_open`).

**Non-goals (xác nhận, KHÔNG làm):**

- **Không** đổi interval realtime jobs (price-board, warm, prefetch).
- **Không** đổi threshold/cooldown circuit sức khỏe (`DEFAULT_CIRCUIT_THRESHOLD=5`, cooldown 300s) — chỉ skip provider khi circuit mở.
- **Không** đổi `soft_time_limit`/`time_limit`.
- **Không** đổi PT kwargs / beat schedule.
- **Không** đổi DNSE credential flow.
- **Không** xử lý backlog queue (EOD DNSE kẹt) — slice ops riêng.
- **Không** loại DNSE khỏi intraday candidates khi thiếu key (giữ `continue` hiện tại) — theo dõi.

**LIMIT:** tối đa 3 vòng sửa plan/code. Sau 3 vòng chưa xanh → ghi blocker + partial state, dừng.

**Rollback (code + runtime):**

- Code: revert `_build_intraday_source_candidates` (bỏ skip circuit), revert `_circuit_*` signature (provider param optional → None), revert hydrate loop.
- Runtime: đổi `data_source` về KBS (nếu cần) — `VnbrokerRuntimeConfig.objects.filter(name='default').update(data_source='KBS')`; circuit cache TTL tự hết (24h) hoặc xóa `warm:circuit:*`.

## 5. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode-go/subq-savant-1.4-free#max, opencode/subq-savant-1.4-free#max
```

Auditor độc lập theo provider/slot (Owner directive 2026-12-16).

## 6. Lessons áp dụng

`Lessons áp dụng: [L-002, L-M02-multi-agent, L-005, L-B01, L-B02, L-V01, L-V04, L-G02]`

Checklist tick (cite file:line):

- [ ] L-002 (`docs/LESSONS/multi-agent.md:19`): khai claim TRƯỚC khi sửa — claim commit `7ae882886` đã có.
- [ ] L-M02-multi-agent (`docs/LESSONS/multi-agent.md:94`): branch = `feat/intraday-vci-first-1216` đúng y ký tự.
- [ ] L-005 (`docs/LESSONS/multi-agent.md:55`): `git status --short` sạch + hook verify trước worktree mới.
- [ ] L-B01 (`docs/LESSONS/backend.md:6`): BE test cần Postgres thật trên VPS.
- [ ] L-B02 (`docs/LESSONS/backend.md:20`): xác nhận đường dẫn test đúng.
- [ ] L-V01 (`docs/LESSONS/verification.md:10`): mock per-source để đo, không chờ thật.
- [ ] L-V04 (`docs/LESSONS/verification.md:73`): assert giá trị thật (candidate order, circuit key, thread cancelled).
- [ ] L-G02 (`docs/LESSONS/build-gates.md:19`): không báo PASS cho thứ chưa chạy.

## 7. Cơ chế chi tiết (cho coder)

### 7.1 `_build_intraday_source_candidates` skip provider circuit mở

```python
def _build_intraday_source_candidates(preferred_source):
    candidates = []
    normalized_preferred = _normalize_supported_source(preferred_source, fallback_to_config=False)
    for source in [normalized_preferred, *_INTRADAY_FALLBACK_SOURCES]:
        source_code = str(source or '').strip().upper()
        if not source_code or source_code in candidates:
            continue
        if not _provider_available(source_code):
            logger.info('Bỏ qua SSI trong intraday candidates (thiếu key).')
            continue
        if is_circuit_open(source_code):
            logger.info('Bỏ qua %s trong intraday candidates (circuit open).', source_code)
            continue
        candidates.append(source_code)
    return candidates
```

### 7.2 Warm circuit per-(symbol,provider)

```python
def _circuit_key(symbol, provider=None):
    base = str(symbol or '').upper()
    prov = str(provider or '').upper()
    if prov:
        return f'warm:circuit:{base}:{prov}'
    return f'warm:circuit:{base}'  # backward compat
```
`_circuit_open(symbol, provider=None)`, `_circuit_record(symbol, provider, ok)` (provider default None). Khi provider None, dùng key cũ (backward compat cho test cũ).

### 7.3 Hydrate loop per candidate

```python
for plan_item in symbol_plan:
    symbol = ...
    if not symbol: continue
    candidates = _build_intraday_source_candidates(preferred_source_from_config_or_arg)
    warmed_this_symbol = False
    for source in candidates:
        if _circuit_open(symbol, source):
            skipped_circuit += 1
            continue
        tape_result = _fetch_tape_with_timeout(symbol, symbol_page_size, per_symbol_timeout_seconds, bypass_cache=bypass_cache, source=source)
        if tape_result.get('_timed_out'):
            timed_out_symbols.append(symbol)
            failed_symbols.append(symbol)
            _circuit_record(symbol, source, False)
            continue
        raw_trades = ...
        source = str(tape_result.get('source') or source).strip()
        if not raw_trades:
            _circuit_record(symbol, source, False)
            continue
        ... normalize ...
        if not normalized_trades:
            _circuit_record(symbol, source, False)
            continue
        warmed_up_count += 1
        _circuit_record(symbol, source, True)
        warmed_this_symbol = True
        break
    if not warmed_this_symbol:
        failed_symbols.append(symbol)  # nếu tất cả fail
```

`_fetch_tape_with_timeout` thêm param `source=None`: nếu source given, gọi `fetch_intraday_tape` với source? `fetch_intraday_tape` không nhận source. Need `_fetch_intraday_frame` accept source? Alternatively fetch single source by calling `_fetch_intraday_frame` with preferred source forced via env? Simpler: `_fetch_tape_with_timeout` accepts `source` and calls `fetch_intraday_tape` normally but the frame fetch uses global config preferred; to force source, set a thread-local or pass through. Plan đề xuất refactor `_fetch_intraday_frame(symbol, page_size, source=None)` to accept optional source and use it instead of config preferred. Then `_fetch_tape_with_timeout` passes source. `fetch_intraday_tape` passes source to `_fetch_intraday_frame`. Backward compat: source=None → dùng config preferred (hành vi cũ).

### 7.4 Thread cancellation

`_fetch_tape_with_timeout` giữ `executor.shutdown(wait=False, cancel_futures=True)` trên timeout. Python thread có thể vẫn chạy; AC3 tối thiểu VCI fallback hoàn thành trong cùng attempt. Nếu muốn hủy mạnh hơn, dùng flag `_cancelled` check trong fetch — nhưng vnbroker call blocking không check flag. Chấp nhận giới hạn; ghi risk.

### 7.5 Ops mitigation (TRƯỚC deploy)

Trên VPS (container core-api, DB thật):
1. Đổi data_source:
   ```
   docker exec vninvest-core-api python manage.py shell -c "from market_data.models import VnbrokerRuntimeConfig; VnbrokerRuntimeConfig.objects.filter(name='default').update(data_source='VCI'); print(list(VnbrokerRuntimeConfig.objects.filter(name='default').values('name','data_source')))"
   ```
2. Xóa warm circuit cache:
   ```
   docker exec vninvest-core-api python manage.py shell -c "from django.core.cache import cache; cache.delete_pattern('warm:circuit:*'); print('deleted')"
   ```
   (nếu backend không hỗ trợ delete_pattern, dùng `keys = cache.keys('warm:circuit:*')` rồi delete từng key).
3. Verify tick mới:
   ```
   docker exec vninvest-core-db psql -U vninvest -d vninvest_core -c "SELECT max(timestamp) FROM market_data_intradaytick;"
   ```
   Chạy warm manual (hoặc chờ beat) rồi query lại; max phải > thời điểm ops.

Rollback ops: đổi data_source về KBS nếu cần.

## 8. Task breakdown cho coder

### 8.1 Fail-before trên VPS staging

Quy trình §7.5 + runbook §12.3 (image `:cutover`, DB tạm, teardown race).

Test cụ thể:
- `test_tasks.py`:
  - `test_build_intraday_source_candidates_skips_open_circuit`: mock `is_circuit_open` KBS=True → assert `['VCI', ...]` không có KBS; KBS=False → starts with KBS.
  - `test_circuit_key_per_symbol_provider`: `_circuit_key('VNM','KBS')` != `_circuit_key('VNM','VCI')`; `_circuit_key('VNM')` (backward) = `warm:circuit:VNM`.
  - `test_circuit_open_per_provider`: record KBS 3 lần False → `_circuit_open('VNM','KBS')` True, `_circuit_open('VNM','VCI')` False.
  - `test_hydrate_vci_fallback_on_kbs_timeout`: mock `_fetch_tape_with_timeout` side_effect: KBS timeout dict `_timed_out=True`, VCI success; assert warmed_up_count=1, sources=['VCI'], `_circuit_record` called for KBS False và VCI True.
  - `test_hydrate_thread_cancelled_on_timeout`: mock future; assert `executor.shutdown` called with `cancel_futures=True` (hoặc future cancelled/done).
- `test_vnbroker_daily_history_guard.py`:
  - `test_build_intraday_candidates_skips_open_circuit`: mock `is_circuit_open`.

Fail-before: viết test trước, chạy trên origin/dev log RED, sau sửa xanh.

### 8.2 Gates

- `node packages/web/scripts/check-multi-agent.mjs` exit 0.
- BE tests trên VPS Postgres.
- `makemigrations --check --dry-run` exit 0.

### 8.3 Deploy sau merge (chỉ code, không PT kwargs)

- Merge `--ff-only`, push.
- Deploy staging: `bash scripts/deploy-staging.sh` rồi `--verify`.
- Ops mitigation (§7.5) có thể làm TRƯỚC hoặc SAU deploy; khuyến nghị trước deploy để tick mới ngay.

### 8.4 Verify sau deploy

- Warm chunk: `warmed_up_count>0, sources non-empty` (AC6; nếu ngoài giờ → CHƯA CHẠY).
- `IntradayTick max timestamp` tăng sau ops.
- Log không còn `_timed_out` rò rỉ liên tục.

## 9. Rủi ro / câu hỏi mở

1. **DNSE không key** → fallback chain thực tế chỉ còn VCI khi KBS chết. Có nên loại DNSE khỏi intraday candidates khi thiếu key? Hiện đã `continue` (skip SSI) nhưng DNSE không skip (không key check). Nếu DNSE thiếu key, fetch fail nhanh. Theo dõi; nếu noise, thêm `_provider_available` cho DNSE (cần key env) trong follow-up.
2. **Thread leak hiện tại** — Python thread không hủy ngay; `shutdown(wait=False, cancel_futures=True)` chỉ cancel chưa bắt đầu. vnbroker call blocking có thể chạy nền thêm 30s+. Risk RAM phình. Mitigation: per-symbol timeout 8s + executor per symbol (không reuse); theo dõi. Nếu nghiêm trọng, cần refactor fetch sang async/cancellable (follow-up).
3. **EOD DNSE kẹt queue** — xác minh bằng `celery inspect active` / run-log absence. Slice ops riêng (backlog queue).
4. **Backward compat circuit key** — test cũ có thể dùng `_circuit_key('VNM')`; giữ default None → key cũ. Nếu test mới expect per-provider, cập nhật test tương ứng.
5. **Provider health circuit cho KBS** — intraday `_fetch_intraday_frame` hiện không record_provider_failure, nên KBS có thể không có health row → `is_circuit_open('KBS')` False → không skip. Ops mitigation (đổi data_source) là chính; code skip chỉ hiệu quả khi KBS đã có health row (daily path record). Nếu sau ops KBS vẫn first và fail, cân nhắc record_provider_failure trong `_fetch_intraday_frame` (follow-up) — nhưng scope slice này chỉ skip khi circuit mở.

## 10. Definition of Done

- [ ] AC1-AC6 pass (unit test trên VPS Postgres).
- [ ] AC5: suite liệt kê pass; không regression 2 contract test slice VCI-GUARD.
- [ ] check-multi-agent exit 0; BE tests pass; makemigrations --check exit 0.
- [ ] Merge `--ff-only` vào `dev`, push.
- [ ] Ledger entry + handoff ghi theo Rule 19.
- [ ] `docs/evidence/intraday-vci-first-1216/gates.md` (lowercase) với commit sha, exit code từng cổng, AC pass/fail (AC4/AC6 ghi CHƯA CHẠY nếu chưa verify).
- [ ] Claim close (status done) sau merge.
- [ ] Ops mitigation §7.5 đã thực hiện và verify tick mới (hoặc ghi CHƯA CHẠY).
