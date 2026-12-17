# PLAN: INTRADAY-VCI-FIRST-1216 — VCI-first intraday + bỏ qua provider chết + circuit per-(symbol,provider)

> **Owner waiver vượt LIMIT (duyệt trực tiếp 17/12):** slice được audit thêm B3 vong 4 (vượt LIMIT 3 vòng) theo verdict r3 (118cdf40b, dc5388fd7). Ghi rõ waiver này trong plan/ledger.
> Slice ID: `INTRADAY-VCI-FIRST-1216` · Branch: `feat/intraday-vci-first-1216` · Claim commit: `7ae882886`.
> Tác giả plan: planner Tier-E (opencode-go/beam-contributor#max). Chỉ planning, **KHÔNG sửa source**.
> Revision B3 vong 4 (commit này): đóng N1-N6 per waiver.
> Mục tiêu: intraday tick/bar được hydrate lại (warmed_up_count>0) bằng VCI, không bị KBS burn timeout và warm circuit deadlock.

## 0. Phản biện B3 (vòng 1-4) — ánh xạ blocker → vị trí plan

| Blocker/Minor | Loại | Đã đóng ở | Bằng chứng file:line |
|---|---|---|---|
| N1 (subq-go) AC3 "cùng attempt" mâu thuẫn | Blocker | AC3, §7.3, §8.1 | plan:85 (cũ) → bỏ từ "cùng attempt" |
| N2 (subq-go) consumer runtime cho `_circuit_open_provider` | Blocker | §7.1, §8.1 | `_fetch_intraday_frame` trước mỗi source |
| N3 (subq-go) lệnh verify KBS health row | Minor | AC4, §7.5 | `docker exec -w /app/src ...` |
| N4 (subq-go) per_symbol_timeout dead code | Minor | §7.3, §8.1 | `tasks.py:233-254` (không dùng plan_item timeout) |
| N5 (subq-go) text plan:96 khớp pseudo :259-262 | Minor | §3, §7.3 | sửa số |
| N6 (subq-go) test exception assert provider key | Minor | §8.1 | `_circuit_record_provider(symbol, provider, False)` |
| O4 (subq-go) + O4 (iceman): giữ `_circuit_open(symbol)` đầu loop | Blocker (đã đóng v3) | §4 SCOPE, §7.3, AC2, AC5 | `tasks.py:496-498`, `test_queue_recovery_slice_c.py:151-172` |
| O7 (subq-go) + O2 (iceman): không đổi signature fetch | Blocker (đã đóng v3) | §4 SCOPE, §7.1, §7.3, §8.1 | `vnbroker_adapter.py:1065`, `:226-246` |
| R1 (subq-go): bỏ `max(2,T//N)` | Blocker (đã đóng v3) | §3, §7.3, §8.1 | `tasks.py:456-457` |
| R2 (subq-go): tape rỗng không failure/circuit | Blocker (đã đóng v3) | §4 SCOPE, §7.3 | `tasks.py:550-551` |
| R3 (subq-go): nhánh exception ghi provider key mới | Blocker (đã đóng v3) | §4 SCOPE, §7.3 | `tasks.py:648-651` |
| O1 (iceman) + R4 (subq-go): baseline tên test + SHA; AC3 patch preferred=KBS | Blocker (đã đóng v3) | AC5, §8.1 | `gates.md:61-65,85-93`; handoff §(f) lines 38-51; base `1e112eb3d` |

Bác bỏ: không bác bỏ blocker nào.

## 1. Mục tiêu + bằng chứng đã tự mở đọc

**Mục tiêu:** intraday tick/bar được hydrate lại (warmed_up_count>0) bằng VCI, không bị KBS burn timeout và warm circuit deadlock.

**Bằng chứng tự mở code (HEAD `7ae882886`):**

| # | Claim coordinator | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | `_build_intraday_source_candidates` ra `['KBS','VCI','DNSE']` khi preferred=KBS | `market_data/vnbroker_adapter.py:156-167` | khớp |
| 2 | `_fetch_intraday_frame` swallow exception, không record_provider_failure | `market_data/vnbroker_adapter.py:226-246` | khớp |
| 3 | `_fetch_tape_with_timeout` per-symbol 8s, thread | `data_ingest/tasks.py:449-471` | khớp |
| 4 | `_DEFAULT_WARM_PER_SYMBOL_TIMEOUT_SECONDS=8` | `data_ingest/tasks.py:114` | khớp |
| 5 | warm circuit per symbol, skip 24h | `data_ingest/tasks.py:128-159` | khớp |
| 6 | `_hydrate_intraday_symbols` skip circuit + record fail on timeout | `data_ingest/tasks.py:491-506` | khớp |
| 7 | FR-03 bound 600s | `data_ingest/tasks.py:108-112` | khớp (30×8=240s + DB < 600s) |
| 8 | global planner intraday path | `market_data/global_symbol_planner.py:215-260` | khớp |
| 9 | provider health is_circuit_open | `market_data/vnbroker_provider_health.py:180-207` | khớp |
| 10 | get_active_config row creation | `market_data/vnbroker_adapter.py:268-284` | filter(is_active=True).first(); row `Default Config` |
| 11 | IntradayTick db_table | `market_data/models.py:361` | `market_data_intraday_tick` |
| 12 | test_queue_recovery callsite positional | `data_ingest/tests/test_queue_recovery_slice_c.py:151-185` | `_circuit_record('X01', False)` positional |
| 13 | exception branch trong hydrate | `data_ingest/tasks.py:648-651` | `_circuit_record(symbol, False)` (cũ) |
| 14 | empty tape hiện tại | `data_ingest/tasks.py:550-551` | `if not normalized_trades: continue` (không record, không failed) |
| 15 | VCI intraday standalone OK (100 rows/1.0s) | coordinator đo 16/12 tối | CHƯA XÁC MINH độc lập |

**Số đo coordinator (CHƯA XÁC MINH độc lập từ repo):** IntradayTick max = 2026-12-03 07:59 UTC; warm chunk warmed_up_count=0/sources=[]/inserted=0; cache VNM=4,VCB=4,VIC=4; VCI standalone 100 rows/1.0s.

## 2. Tiêu chí nghiệm thu (Given/When/Then)

- **AC1** Candidate list chính xác theo config + health state:
  - Given patch config preferred=KBS và patch `is_circuit_open` trả True cho KBS, và patch `_provider_available` trả False cho SSI (mặc định thiếu key), When `_build_intraday_source_candidates('KBS')`, Then assert == `['VCI', 'DNSE']` (KBS bị bỏ qua, VCI đầu tiên). DNSE vẫn ở list (không bị `_provider_available` lọc — chỉ SSI bị lọc `:50-53`), fail nhanh thiếu key.
  - Given `is_circuit_open('KBS')` False, Then assert starts with `'KBS'` (hành vi cũ).
- **AC2** Warm circuit per-(symbol,provider) qua hàm MỚI (giữ callsite cũ):
  - `_circuit_record(symbol, ok)` và `_circuit_open(symbol)` giữ nguyên (backward compat, `test_queue_recovery_slice_c.py:151-185`).
  - `_circuit_record_provider(symbol, provider, ok)` + `_circuit_open_provider(symbol, provider)` mới.
  - Giữ `_circuit_open(symbol)` ở ĐẦU LOOP (`tasks.py:496-498`) và `skipped_circuit += 1` per-symbol (compatibility `test_queue_recovery_slice_c.py:151-172`: `skipped_circuit==1`, `failed_count==0`).
  - Given `_circuit_record_provider('VNM', 'KBS', False)` ×3 → `_circuit_open_provider('VNM','KBS')` True; `_circuit_open_provider('VNM','VCI')` False.
  - Given `_circuit_record_provider('VNM', 'VCI', True)` → key `warm:circuit:VNM:VCI` bị xóa; assert equality exact `assertEqual(_circuit_key_provider('VNM','KBS'), 'warm:circuit:VNM:KBS')`.
  - VCI success reset đúng scope (không reset toàn symbol).
- **AC3** Timeout budget + VCI fallback (KHÔNG "cùng attempt"):
  - Given patch preferred=KBS (qua `get_active_config`/`get_soc_vnbroker_config`) và mock KBS fail nhanh (không timeout 8s) → VCI success; When hydrate, Then assert `warmed_up_count=1`, `sources=['VCI']`, không `_timed_out` trong result, elapsed < budget.
  - Giải thích: VCI fallback xảy ra ở attempt SAU (chứ không phải cùng attempt), do per-symbol timeout ngắn; mock KBS fail nhanh để tránh assert không chứng minh được.
  - Timeout per-symbol GIỮ NGUYÊN giá trị caller truyền (`T=1 -> 1s`, `None -> None`/không timeout như `tasks.py:456-457`). Không dùng `max(2, T//N)`.
  - Không assert `future.cancelled()/done()` (bất khả thi với thread đang chạy); `shutdown(cancel_futures=True)` đã có `tasks.py:469`.
- **AC4** Ops mitigation (thứ tự chốt §7.5) + verify tick mới:
  - Baseline capture (tick max/count) → ops đổi data_source KBS→VCI + xóa `warm:circuit:*` → verify trong cửa sổ giao dịch (nếu ngoài giờ → CHƯA CHẠY) → deploy code → verify lại.
  - Tiêu chí: `VnbrokerRuntimeConfig.data_source='VCI'` cho row active; cache rỗng; `market_data_intraday_tick` max timestamp > thời điểm ops.
  - Verify KBS health row: `docker exec -w /app/src vninvest-core-api python manage.py shell -c "from market_data.vnbroker_provider_health import get_provider_health; print(get_provider_health('KBS'))"` — nếu không có row thì code-skip chưa hiệu lực, `data_source=VCI` là đường chính.
- **AC5** Test liên quan pass trên VPS Postgres (liệt kê module):
  - `data_ingest.tests.test_tasks`
  - `data_ingest.tests.test_queue_recovery_slice_c` (bổ sung — WarmCircuitBreakerTest)
  - `market_data.tests.test_vnbroker_daily_history_guard`
  - `market_data.tests.test_vnbroker_adapter_circuit_fallback`
  - `service_ops.tests.test_soc_tasks`
  - Không regression 2 contract test slice VCI-GUARD.
  - Baseline pre-existing 5 failure (handoff VCI-GUARD §(f) lines 38-51; `docs/evidence/ingest-vci-guard-1216/gates.md:61-65,85-93`; base `1e112eb3d`): RED 82 tests / 15 fail + 1 error; GREEN 82 / 5 fail. Coder phân biệt đỏ mới bằng tên test + commit sha.
- **AC6** (ops, falsifiable): sau deploy + ops, warm chunk có `warmed_up_count>0, sources non-empty`. Nếu ngoài giờ giao dịch → ghi `CHƯA CHẠY` + cách phân biệt (so tick max trước/sau, hoặc chạy warm manual trong giờ) — không PASS.

## 3. Ước lượng thời gian

- Warm chunk 30 mã, VCI-first ~1s/mã → ~30s + DB/normalize → **< 60s**, dưới FR-03 bound 600s (`tasks.py:108-112`).
- Timeout per-symbol GIỮ NGUYÊN T (caller truyền). Nếu T=8 và có 3 candidates, tổng có thể 24s/symbol (vượt 8s) — nhưng code skip KBS khi circuit mở nên thường chỉ 1 candidate. Nếu KBS circuit không mở, timeout outer `_fetch_tape_with_timeout` vẫn là T=8 cho toàn fetch (KBS burn 8s rồi fail fast, VCI không kịp) — đây là rủi ro đã ghi §9.
- Hiện tại burn 8s/mã × 3 nguồn = 24s/symbol → 720s > 600s. Sau code skip circuit mở: ≤8s/symbol → 240s < 600s.

## 4. SCOPE + Non-goals + LIMIT + Rollback

**SCOPE (file chạm khi coder implement):**

- `packages/core/backend/src/market_data/vnbroker_adapter.py:156-167` — `_build_intraday_source_candidates`: skip source nếu `is_circuit_open(source)` True.
- `packages/core/backend/src/data_ingest/tasks.py:128-159` — GIỮ nguyên `_circuit_record(symbol, ok)`/`_circuit_open(symbol)`; THÊM `_circuit_record_provider(symbol, provider, ok)` + `_circuit_open_provider(symbol, provider)` + `_circuit_key_provider(symbol, provider)`.
- `packages/core/backend/src/data_ingest/tasks.py:496-498` — GIỮ `_circuit_open(symbol)` đầu loop + `skipped_circuit += 1`.
- `packages/core/backend/src/data_ingest/tasks.py:449-471` — `_fetch_tape_with_timeout`: GIỮ signature `fetch_intraday_tape(symbol, page_size, bypass_cache)` (không thêm source); timeout T nguyên.
- `packages/core/backend/src/data_ingest/tasks.py:473-506` — `_hydrate_intraday_symbols`: giữ `_circuit_open(symbol)` đầu loop; rỗng → `continue` (không record, không failed); exception branch → `_circuit_record_provider(symbol, resolved_source or 'UNKNOWN', False)` (R3) + giữ `_circuit_record(symbol, False)` ở nhánh timeout.
- `packages/core/backend/src/data_ingest/tasks.py:648-651` — exception branch ghi provider key mới.
- `packages/core/backend/src/market_data/vnbroker_adapter.py:226-246` — consumer runtime: trước mỗi source attempt, `if _circuit_open_provider(symbol_upper, source_code): continue` (record provider failure nếu cần); sau fetch thành công/thất bại, `_circuit_record_provider(symbol_upper, source_code, ok)`.
- Tests:
  - `data_ingest/tests/test_tasks.py` — AC1/AC2/AC3.
  - `data_ingest/tests/test_queue_recovery_slice_c.py` — giữ nguyên (WarmCircuitBreakerTest).
  - `market_data/tests/test_vnbroker_daily_history_guard.py` — AC1 candidate order.

**Non-goals (xác nhận, KHÔNG làm):**

- **Không** đổi interval realtime jobs (price-board, warm, prefetch).
- **Không** đổi threshold/cooldown circuit sức khỏe (`DEFAULT_CIRCUIT_THRESHOLD=5`, cooldown 300s).
- **Không** đổi `soft_time_limit`/`time_limit`.
- **Không** đổi PT kwargs / beat schedule.
- **Không** đổi DNSE credential flow.
- **Không** xử lý backlog queue (EOD DNSE kẹt) — slice ops riêng.
- **Không** loại DNSE khỏi intraday candidates khi thiếu key.

**LIMIT:** tối đa 3 vòng sửa plan/code. Owner waiver vượt LIMIT cho vong 4 (duyệt trực tiếp 17/12) — ghi rõ waiver trong plan/ledger. Sau vong này nếu vẫn NEED_REVISION → ghi blocker + dừng, không loop.

**Rollback (code + runtime):**

- Code: revert `_build_intraday_source_candidates` (bỏ skip circuit), revert hydrate loop, giữ hàm mới (backward compat).
- Runtime: đổi `data_source` về KBS: `VnbrokerRuntimeConfig.objects.filter(is_active=True).first().data_source='KBS'`; circuit cache TTL 24h tự hết, hoặc xóa `warm:circuit:*`.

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
- [ ] L-V04 (`docs/LESSONS/verification.md:73`): assert giá trị thật (candidate list exact, cache key equality).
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

### 7.2 Warm circuit: GIỮ cũ + THÊM provider (song song)

```python
def _circuit_key(symbol):
    return f'warm:circuit:{str(symbol or "").upper()}'  # backward compat

def _circuit_key_provider(symbol, provider):
    return f'warm:circuit:{str(symbol or "").upper()}:{str(provider or "").upper()}'

def _circuit_open(symbol):
    # backward compat: key cũ
    try:
        from django.core.cache import cache as _cache
        fails = int(_cache.get(_circuit_key(symbol)) or 0)
        return fails >= _read_int_env('WARM_CIRCUIT_FAIL_THRESHOLD', _CIRCUIT_FAIL_THRESHOLD)
    except Exception:
        return False

def _circuit_open_provider(symbol, provider):
    try:
        from django.core.cache import cache as _cache
        fails = int(_cache.get(_circuit_key_provider(symbol, provider)) or 0)
        return fails >= _read_int_env('WARM_CIRCUIT_FAIL_THRESHOLD', _CIRCUIT_FAIL_THRESHOLD)
    except Exception:
        return False

def _circuit_record(symbol, ok):
    # backward compat
    try:
        from django.core.cache import cache as _cache
        key = _circuit_key(symbol)
        if ok:
            _cache.delete(key)
        else:
            fails = int(_cache.get(key) or 0) + 1
            _cache.set(key, fails, timeout=_CIRCUIT_SKIP_TIMEOUT_SECONDS)
    except Exception:
        pass

def _circuit_record_provider(symbol, provider, ok):
    try:
        from django.core.cache import cache as _cache
        key = _circuit_key_provider(symbol, provider)
        if ok:
            _cache.delete(key)
        else:
            fails = int(_cache.get(key) or 0) + 1
            _cache.set(key, fails, timeout=_CIRCUIT_SKIP_TIMEOUT_SECONDS)
    except Exception:
        pass
```

### 7.3 Hydrate: GIỮ `_circuit_open(symbol)` đầu loop + rỗng không record + exception provider key + consumer runtime trong adapter

```python
for plan_item in symbol_plan:
    symbol = str(plan_item.get('symbol') or '').strip().upper()
    if not symbol:
        continue
    # GIỮ NGUYÊN (compatibility WarmCircuitBreakerTest)
    if _circuit_open(symbol):
        skipped_circuit += 1
        continue
    symbol_page_size = max(int(plan_item.get('page_size') or page_size), 1000)
    per_symbol_timeout = per_symbol_timeout_seconds  # GIỮ T từ caller, không dùng plan_item (dead code)
    resolved_source = ''
    try:
        tape_result = _fetch_tape_with_timeout(symbol, symbol_page_size, per_symbol_timeout, bypass_cache=bypass_cache)
        if tape_result.get('_timed_out'):
            timed_out_symbols.append(symbol)
            failed_symbols.append(symbol)
            _circuit_record(symbol, False)  # GIỮ (compatibility)
            continue
        raw_trades = list(tape_result.get('trades') or [])
        resolved_source = str(tape_result.get('source') or '').strip()
        if not raw_trades:
            continue  # R2: rỗng KHÔNG record circuit, KHÔNG failed
        ... normalize ...
        if not normalized_trades:
            continue  # R2
        warmed_up_count += 1
        _circuit_record(symbol, True)  # compat
        if resolved_source:
            _circuit_record_provider(symbol, resolved_source, True)
        if resolved_source and resolved_source not in sources:
            sources.append(resolved_source)
    except Exception as exc:
        logger.warning('warm_intraday_universe [%s] failed: %s', symbol, exc)
        failed_symbols.append(symbol)
        if resolved_source:
            _circuit_record_provider(symbol, resolved_source, False)  # R3
        else:
            _circuit_record(symbol, False)
```

Consumer runtime trong adapter (`_fetch_intraday_frame`, `vnbroker_adapter.py:226-246`):
```python
for source in _build_intraday_source_candidates(preferred_source):
    if _circuit_open_provider(symbol_upper, source):
        logger.info('Bỏ qua %s (warm circuit open) cho %s', source, symbol_upper)
        continue
    try:
        client = Vnbroker().stock(symbol=symbol_upper, source=source)
        frame = client.quote.intraday(symbol=symbol_upper, page_size=page_size)
        if frame is not None and not frame.empty:
            _circuit_record_provider(symbol_upper, source, True)
            return frame, source
        _circuit_record_provider(symbol_upper, source, False)
    except Exception as exc:
        last_error = exc
        _circuit_record_provider(symbol_upper, source, False)
        logger.warning('Intraday fetch failed for %s via %s: %s', symbol_upper, source, exc)
```
(Nếu `_circuit_open_provider` import được trong adapter; nếu không, expose qua `data_ingest.tasks` import.)

### 7.4 Thread cancellation (giữ nguyên)

`_fetch_tape_with_timeout` giữ `executor.shutdown(wait=False, cancel_futures=True)` trên timeout (`tasks.py:469`). Không assert `future.cancelled()/done()`.

### 7.5 Ops mitigation (thứ tự chốt — Owner: coordinator/ops VPS)

1. **Baseline capture (trước ops):**
   ```
   docker exec vninvest-core-db psql -U vninvest -d vninvest_core -c "SELECT count(*) AS n, max(timestamp) AS max_ts FROM market_data_intraday_tick;"
   docker exec -w /app/src vninvest-core-api python manage.py shell -c "from market_data.vnbroker_provider_health import get_provider_health; print(get_provider_health('KBS'))"
   ```
2. **Ops đổi data_source KBS→VCI + xóa circuit cache:**
   ```
   docker exec vninvest-core-api python manage.py shell -c "from market_data.models import VnbrokerRuntimeConfig; cfg=VnbrokerRuntimeConfig.objects.filter(is_active=True).first(); cfg.data_source='VCI'; cfg.save(update_fields=['data_source']); print(cfg.name, cfg.data_source)"
   docker exec vninvest-core-api python manage.py shell -c "from django.core.cache import cache; cache.delete_pattern('warm:circuit:*'); print('deleted')"
   ```
3. **Verify trong cửa sổ giao dịch:** chạy warm manual hoặc chờ beat, query lại:
   ```
   docker exec vninvest-core-db psql -U vninvest -d vninvest_core -c "SELECT count(*) AS n, max(timestamp) AS max_ts FROM market_data_intraday_tick;"
   ```
   `max_ts` phải > thời điểm ops. Nếu ngoài giờ giao dịch → ghi `CHƯA CHẠY` + lý do (L-G02), không PASS.
4. **Deploy code** (sau ops verify).
5. **Verify lại** sau deploy: warm chunk `warmed_up_count>0, sources non-empty`.

**Rollback ops:** đổi data_source về KBS: `VnbrokerRuntimeConfig.objects.filter(is_active=True).first().data_source='KBS'`; circuit cache TTL 24h tự hết, hoặc xóa `warm:circuit:*`.

## 8. Task breakdown cho coder

### 8.1 Fail-before trên VPS staging

Quy trình (image `:cutover`, DB tạm, teardown race, push origin trước worktree):
1. Push nhánh: `git push origin feat/intraday-vci-first-1216`.
2. Trên VPS: `cd /opt/vninvest && git fetch origin feat/intraday-vci-first-1216 && git worktree add /tmp/wt-intraday-vci-first-1216 origin/feat/intraday-vci-first-1216`.
3. Tạo DB tạm `intraday_vci_first_1216` trên `vninvest-core-db`.
4. Chạy:
   ```
   docker run --rm --network vninvest-staging_vninvest_network \
     -v /tmp/wt-intraday-vci-first-1216/packages/core/backend:/app \
     -e CORE_DATABASE_URL="postgresql://vninvest:${PW}@vninvest-core-db:5432/intraday_vci_first_1216" \
     -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:cutover \
     manage.py test data_ingest.tests.test_tasks data_ingest.tests.test_queue_recovery_slice_c market_data.tests.test_vnbroker_daily_history_guard market_data.tests.test_vnbroker_adapter_circuit_fallback service_ops.tests.test_soc_tasks --noinput
   ```
5. Teardown race: `CORE_DB_CONN_MAX_AGE=0` + `DROP DATABASE ... WITH (FORCE)`; dọn DB tạm + worktree (bắt buộc kể cả khi đỏ).

**Fail-before (RED thật):** viết test trước, chạy trên `origin/dev` log RED, sau sửa xanh. Bằng chứng RED là assertion nào (tên test + failure).

Test cụ thể:
- `test_tasks.py`:
  - `test_build_intraday_source_candidates_skips_open_circuit`: patch preferred=KBS + is_circuit_open(KBS)=True → assert `result == ['VCI', 'DNSE']`; is_circuit_open(KBS)=False → assert result[0]=='KBS'.
  - `test_circuit_key_provider_exact_equality`: assertEqual `_circuit_key_provider('VNM','KBS')` == `'warm:circuit:VNM:KBS'`.
  - `test_circuit_open_per_provider`: `_circuit_record_provider('VNM','KBS', False)` ×3 → `_circuit_open_provider('VNM','KBS')` True; `_circuit_open_provider('VNM','VCI')` False.
  - `test_hydrate_vci_fallback_on_kbs_fail`: patch preferred=KBS (qua `get_active_config`/`get_soc_vnbroker_config`) + mock KBS fail nhanh → VCI success; assert `warmed_up_count==1`, `sources==['VCI']`, không `_timed_out`, elapsed < budget. (N1: không dùng "cùng attempt")
  - `test_hydrate_empty_tape_no_circuit_poison`: tape rỗng → assert `_circuit_record`/`_circuit_record_provider` not called, `failed_count==0`, `fetch_intraday_tape` call_count theo hiện tại (`test_tasks.py:602,674,753`).
  - `test_hydrate_exception_records_provider_key`: mock exception → assert `_circuit_record_provider(symbol, provider, False)` được gọi (N6).
  - `test_hydrate_timeout_keeps_old_circuit_key`: timeout → assert `_circuit_record(symbol, False)` called (compat).
  - `test_consumer_runtime_skips_open_provider_circuit`: mock `_circuit_open_provider(symbol, 'KBS')=True` → assert KBS not attempted in adapter (consumer test).
- `test_queue_recovery_slice_c.py`: giữ nguyên (WarmCircuitBreakerTest) — không phá callsite positional.

### 8.2 Gates

- `node packages/web/scripts/check-multi-agent.mjs` exit 0.
- BE tests trên VPS Postgres.
- `makemigrations --check --dry-run` exit 0.

### 8.3 Deploy sau merge (chỉ code, không PT kwargs)

- Merge `--ff-only`, push.
- Deploy staging: `bash scripts/deploy-staging.sh` rồi `--verify`.
- Ops mitigation §7.5 (chốt thứ tự: baseline→ops(verify)→deploy→verify).

### 8.4 Verify sau deploy

- Warm chunk: `warmed_up_count>0, sources non-empty` (AC6; nếu ngoài giờ → CHƯA CHẠY).
- `market_data_intraday_tick` max timestamp tăng sau ops.
- Log không còn `_timed_out` rò rỉ liên tục.

## 9. Rủi ro / câu hỏi mở

1. **DNSE không key** → fallback chain thực tế chỉ còn VCI khi KBS chết. DNSE vẫn ở candidates (không filtered), fail nhanh thiếu key. Nếu noise, thêm `_provider_available` cho DNSE trong follow-up.
2. **Thread leak hiện tại** — Python thread không hủy ngay; `shutdown(wait=False, cancel_futures=True)` chỉ cancel chưa bắt đầu. vnbroker call blocking có thể chạy nền thêm 30s+. Risk RAM phình. Mitigation: per-symbol timeout T + executor per symbol; theo dõi. Nếu nghiêm trọng, refactor fetch sang async/cancellable (follow-up).
3. **EOD DNSE kẹt queue** — xác minh bằng `celery inspect active` / run-log absence. Slice ops riêng (backlog queue).
4. **Backward compat circuit key** — test cũ dùng `_circuit_record('X01', False)` positional; giữ nguyên. Test mới dùng hàm provider.
5. **Provider health circuit cho KBS** — intraday `_fetch_intraday_frame` hiện không record_provider_failure, nên KBS có thể không có health row → `is_circuit_open('KBS')` False → không skip. Ops mitigation (đổi data_source) là chính; code skip chỉ hiệu quả khi KBS đã có health row (daily path record). Nếu sau ops KBS vẫn first và fail, cân nhắc record_provider_failure trong `_fetch_intraday_frame` (follow-up) — nhưng scope slice này chỉ skip khi circuit mở. Verify KBS health row (AC4).

## 10. Definition of Done

- [ ] AC1-AC6 pass (unit test trên VPS Postgres).
- [ ] AC5: suite liệt kê pass (gồm test_queue_recovery_slice_c); không regression 2 contract test slice VCI-GUARD.
- [ ] check-multi-agent exit 0; BE tests pass; makemigrations --check exit 0.
- [ ] Merge `--ff-only` vào `dev`, push.
- [ ] Ledger entry + handoff ghi theo Rule 19.
- [ ] `docs/evidence/intraday-vci-first-1216/gates.md` (lowercase) với commit sha, exit code từng cổng, AC pass/fail (AC4/AC6 ghi CHƯA CHẠY nếu chưa verify).
- [ ] Claim close (status done) sau merge.
- [ ] Ops mitigation §7.5 đã thực hiện và verify tick mới (hoặc ghi CHƯA CHẠY).
