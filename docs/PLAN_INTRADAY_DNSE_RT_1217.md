# PLAN: INTRADAY-DNSE-RT-1217 — Realtime tape DNSE qua credential hệ thống + khảo sát data DNSE vs VCI/KBS

> Slice ID: `INTRADAY-DNSE-RT-1217` · Branch: `feat/intraday-dnse-rt-1217` · Claim commit: `1d5cfbcd2`.
> Tác giả plan: planner Tier-E (opencode-go/beam-contributor#max). Chỉ planning, **KHÔNG sửa source**.
> Bối cảnh predecessor: `docs/PLAN_INTRADAY_VCI_FIRST_1216.md` (slice VCI-FIRST-1216, merged).
> Mục tiêu: (a) realtime tape dùng DNSE được bằng credential hệ thống (đồng thời với backfill lịch sử, cùng nguồn credential, không log secret); (b) khảo sát DNSE-vs-VCI/KBS capability + dữ liệu BE hiện dùng/chưa dùng, ghi rõ follow-up.

## 0. Phản biện B3 (điền sau audit) — placeholder

Chưa audit. Plan này được viết để submit B3. Khi auditor trả verdict, điền bảng ánh xạ blocker → vị trí plan ở đây (mẫu: `docs/PLAN_INTRADAY_VCI_FIRST_1216.md` §0).

## 1. Mục tiêu + bằng chứng đã tự mở đọc

**Mục tiêu (a):** `_fetch_intraday_frame(symbol)` khi candidates có `DNSE` phải gọi `DNSEQuote` trực tiếp với credential hệ thống (`get_system_broker_secrets('dnse','backfill')` → fallback `get_system_provider_credentials()`), trả frame + source `'DNSE'`; không log secret. VCI/KBS path giữ nguyên (Vnbroker generic).

**Mục tiêu (b):** khảo sát capability DNSE vs VCI/KBS (introspect vnbroker 3.11.0) và dữ liệu BE hiện dùng/chưa dùng, ghi follow-up.

**Bằng chứng tự mở code (HEAD `1d5cfbcd2`):**

| # | Claim coordinator | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | Realtime tape fail DNSE "cần api_key..." | `packages/core/backend/src/market_data/vnbroker_adapter.py:231-257` `_fetch_intraday_frame` | khớp: `Vnbroker().stock(symbol=..., source='DNSE')` → `DNSEQuote` không nhận credential → fail |
| 2 | Backfill lịch sử DNSE chạy OK với system credential | `packages/core/backend/src/data_ingest/tasks.py:2658-2775` `backfill_intraday_tick_system` | khớp: resolve `get_system_broker_secrets('dnse','backfill')` → `fetch_intraday_tape_history(..., api_key=, api_secret=, source='dnse_system')` |
| 3 | `Vnbroker().stock` signature không nhận api_key/api_secret | introspect vnbroker 3.11.0 (coordinator) | khớp: `(symbol=None, source=None)` |
| 4 | `DNSEQuote` nhận api_key/api_secret | introspect vnbroker 3.11.0 (coordinator) | khớp: `DNSEQuote(symbol, api_key=None, api_secret=None, show_log=False, **kwargs)` |
| 5 | `fetch_intraday_tape_history` gọi DNSEQuote trực tiếp | `vnbroker_adapter.py:1244-1251` | khớp |
| 6 | `_build_intraday_source_candidates` | `vnbroker_adapter.py:158-172` | khớp: lọc SSI thiếu key, skip circuit mở |
| 7 | `get_system_broker_secrets` | `identity_access/models.py:1016-1035` | khớp: trả dict secrets theo (provider, purpose), None nếu không cấu hình/purpose không allowed |
| 8 | `get_system_provider_credentials` (legacy) | `identity_access/models.py:1037-1057` | khớp: trả tuple (client_id, client_secret) từ DNSECredential admin |
| 9 | `RealtimeDepthChartView` trả rỗng | `market_serving/native_views.py:967-987` | khớp: bids/asks rỗng, note `orderbook_not_available` |
| 10 | fetch_company_info dùng overview/officers/shareholders/events | `vnbroker_adapter.py:1370-1440` | khớp: chỉ 4 method, bỏ qua affiliate/news/subsidiaries/ratio_summary/trading_stats |
| 11 | contract tests slice VCI-FIRST | `market_data/tests/test_vnbroker_daily_history_guard.py`, `data_ingest/tests/test_tasks.py` | baseline; không regression |
| 12 | `_load_quote_class` mapping | `vnbroker_adapter.py:401-416` | khớp: `vnbroker.explorer.{source}.quote.Quote` (SSI → SSIQuote) |

**Số đo coordinator (CHƯA XÁC MINH độc lập từ repo):** VNM 2026-12-15 backfill → 2.628 ticks OK (coordinator đo). VCI/KBS/DNSE capability introspect trên container vnbroker 3.11.0 (coordinator). Realtime tape VNM hiện tại trả source None (fail all) — CHƯA XÁC MINH độc lập.

## 2. Tiêu chí nghiệm thu (Given/When/Then)

- **AC1** Realtime tape DNSE qua credential hệ thống:
  - Given patch `get_system_broker_secrets('dnse','backfill')` trả `{'client_id':'K','client_secret':'S'}` (hoặc legacy `get_system_provider_credentials()` trả `('K','S')`), và patch `DNSEQuote` (import path `vnbroker.explorer.dnse.quote.DNSEQuote`) để bắt kwargs; When `_fetch_intraday_frame('VNM')` với candidates chứa `'DNSE'` (preferred DNSE hoặc fallback), Then assert `DNSEQuote` được gọi với `api_key='K'`, `api_secret='S'`, `show_log=False`, và `client.quote.intraday(...)` (hoặc `DNSEQuote.intraday`) trả frame non-empty → kết quả trả `(frame, 'DNSE')`. Secret không xuất hiện trong caplog.
  - Ghi chú: candidates mặc định preferred=VCI → candidates `['VCI','KBS','DNSE',...]`. Để DNSE chạy, preferred phải là DNSE hoặc VCI/KBS fail. Test nên patch `_build_intraday_source_candidates` trả `['DNSE']` hoặc preferred='DNSE' để cô lập. Assert kwargs chính xác.
- **AC2** Không có credential → hành vi cũ giữ nguyên:
  - Given `get_system_broker_secrets('dnse','backfill')` trả None và `get_system_provider_credentials()` trả None; When `_fetch_intraday_frame('VNM')` với candidate DNSE, Then DNSEQuote được gọi với `api_key=None, api_secret=None` (public endpoint) hoặc skip với log rõ — KHÔNG crash; VCI/KBS path vẫn chạy Vnbroker generic như hiện tại. Test assert không raise, kết quả `(DataFrame empty hoặc frame, source or None)`.
  - Nếu chọn "skip khi không có credential": assert DNSE không được attempt, log chứa "no system credentials" hoặc tương đương, VCI/KBS vẫn attempt. Quyết định thiết kế §7.1 (khuyến nghị: gọi DNSEQuote với None như backfill public endpoint, khớp hành vi cũ "fail nhanh với log rõ" — coordinator bối cảnh nói "Vnbroker generic fail nhanh với log rõ"). Plan khuyến nghị: **giữ hành vi cũ** (Vnbroker().stock source='DNSE' fail nhanh) khi không có credential? Xem §7.1 trade-off.
- **AC3** Không log secret:
  - Given credential có giá trị, When chạy `_fetch_intraday_frame` (DNSE path), Then caplog không chứa chuỗi secret (assert `'K' not in caplog.text` và `'S' not in caplog.text`); log chỉ symbol/source/count.
- **AC4** Suite liên quan pass trên VPS Postgres + không regression 2 contract test slice INTRADAY-VCI-FIRST:
  - `data_ingest.tests.test_tasks`
  - `data_ingest.tests.test_queue_recovery_slice_c` (WarmCircuitBreakerTest)
  - `market_data.tests.test_vnbroker_daily_history_guard`
  - `market_data.tests.test_vnbroker_adapter_circuit_fallback`
  - `market_data.tests.test_vnbroker_realtime_latest`
  - Không regression 2 contract test slice VCI-GUARD (tên test cụ thể từ handoff VCI-FIRST §(f) — coder điền). Baseline pre-existing failure phải được phân biệt bằng tên test + commit sha (L-G02).
- **AC5** E2E staging: sau deploy, warm chunk có DNSE trong `sources` (hoặc `CHƯA CHẠY` nếu ngoài giờ/không chứng kiến được, kèm cách phân biệt: so tick max trước/sau, hoặc chạy warm manual trong giờ; ghi rõ lý do).
- **AC6** (khảo sát) Bảng capability DNSE vs VCI/KBS được ghi trong plan §9 + mỗi follow-up ghi rõ thuộc slice này hay follow-up (không scope creep).

## 3. Ước lượng thời gian

- Thay đổi chỉ trong `_fetch_intraday_frame` (1 nhánh DNSE ~10-15 dòng + import credential lazy). Không thêm beat/queue.
- Credential resolve: 1 query DB (SystemBrokerCredential) hoặc legacy admin query. Có thể cache ngắn hạn (§7.3) để tránh N query khi warm 30 mã; khuyến nghị **không cache** hoặc cache TTL ≤60s (trade-off §9).
- DNSE realtime intraday latency coordinator đo ~? CHƯA XÁC MINH. Backfill 2.628 ticks cho VNM ~? CHƯA XÁC MINH. Ước lượng warm 30 mã × ~1-2s = 30-60s, dưới FR-03 bound 600s.

## 4. SCOPE + Non-goals + LIMIT + Rollback

**SCOPE (file chạm khi coder implement):**

- `packages/core/backend/src/market_data/vnbroker_adapter.py:231-257` — `_fetch_intraday_frame`: thêm nhánh DNSE gọi `DNSEQuote` trực tiếp với credential hệ thống; VCI/KBS giữ `Vnbroker().stock` generic.
- `packages/core/backend/src/market_data/vnbroker_adapter.py` (đầu file) — có thể thêm helper `_resolve_dnse_realtime_credentials()` (lazy import identity_access) để tránh circular import.
- Tests:
  - `market_data/tests/test_vnbroker_adapter_circuit_fallback.py` hoặc test mới `market_data/tests/test_vnbroker_intraday_dnse_rt.py` — AC1/AC2/AC3.
  - Giữ nguyên `test_vnbroker_daily_history_guard.py`, `test_vnbroker_realtime_latest.py`, `data_ingest/tests/test_tasks.py`, `test_queue_recovery_slice_c.py`.

**Non-goals (xác nhận, KHÔNG làm):**

- **Không** nối `RealtimeDepthChartView` (market_serving) dù DNSE có `price_depth` — follow-up riêng (§9).
- **Không** đổi VCI/KBS realtime path.
- **Không** đổi history/backfill path (`fetch_intraday_tape_history` đã SSOT).
- **Không** thêm beat schedule / queue.
- **Không** đổi `_build_intraday_source_candidates` / health-skip từ slice VCI-FIRST.
- **Không** thêm credential rotation UI / endpoint.
- **Không** thay đổi `get_system_broker_secrets` signature.

**LIMIT:** tối đa 3 vòng sửa plan/code. Sau 3 vòng chưa xong → ghi blocker + dừng.

**Rollback (code + runtime):**

- Code: revert nhánh DNSE trong `_fetch_intraday_frame` về `Vnbroker().stock(source='DNSE')` (hành vi cũ fail nhanh).
- Runtime: không có thay đổi config/DB; chỉ code. Credential staging giữ nguyên (dùng cho backfill).

## 5. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode-go/subq-savant-1.4-free#max, opencode/iceman-free
```

Auditor độc lập theo provider/slot (Owner directive 2026-12-16). Coordinator phải re-check identity thật từ system-reported trước khi chọn auditor.

## 6. Lessons áp dụng

`Lessons áp dụng: [L-002, L-M02-multi-agent, L-005, L-B01, L-B02, L-V01, L-V04, L-G02]`

Checklist tick (cite file:line):

- [ ] L-002 (`docs/LESSONS/multi-agent.md:19`): khai claim TRƯỚC khi sửa — claim commit `1d5cfbcd2` đã có.
- [ ] L-M02-multi-agent (`docs/LESSONS/multi-agent.md:94`): branch = `feat/intraday-dnse-rt-1217` đúng y ký tự.
- [ ] L-005 (`docs/LESSONS/multi-agent.md:55`): `git status --short` sạch + hook verify trước worktree mới.
- [ ] L-B01 (`docs/LESSONS/backend.md:6`): BE test cần Postgres thật trên VPS.
- [ ] L-B02 (`docs/LESSONS/backend.md:20`): xác nhận đường dẫn test đúng.
- [ ] L-V01 (`docs/LESSONS/verification.md:10`): mock per-source để đo, không chờ thật.
- [ ] L-V04 (`docs/LESSONS/verification.md:73`): assert giá trị thật (kwargs DNSEQuote, secret không trong caplog).
- [ ] L-G02 (`docs/LESSONS/build-gates.md:19`): không báo PASS cho thứ chưa chạy.

## 7. Cơ chế chi tiết (cho coder)

### 7.1 Thiết kế `_fetch_intraday_frame` (file:line 231-257)

Hiện tại:
```python
def _fetch_intraday_frame(symbol, page_size=50):
    from vnbroker import Vnbroker
    symbol_upper = symbol.upper()
    config = get_active_config()
    preferred_source = getattr(config, 'data_source', None)
    last_error = None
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
        except Exception as exc:
            last_error = exc
            _circuit_record_provider(symbol_upper, source, False)
            logger.warning('Intraday fetch failed for %s via %s: %s', symbol_upper, source, exc)
    ...
```

Thiết kế mới (chỉ thêm nhánh DNSE, giữ VCI/KBS generic):
```python
for source in _build_intraday_source_candidates(preferred_source):
    if _circuit_open_provider(symbol_upper, source):
        logger.info('Bỏ qua %s (warm circuit open) cho %s', source, symbol_upper)
        continue
    try:
        if source == 'DNSE':
            # DNSE realtime: Vnbroker().stock() KHÔNG truyền được credential →
            # gọi DNSEQuote trực tiếp với system credential (đồng nhất backfill).
            api_key, api_secret = _resolve_dnse_realtime_credentials()
            from vnbroker.explorer.dnse.quote import DNSEQuote
            q = DNSEQuote(symbol=symbol_upper, api_key=api_key, api_secret=api_secret, show_log=False)
            frame = q.intraday(...)  # cần xác định signature realtime intraday của DNSEQuote
        else:
            client = Vnbroker().stock(symbol=symbol_upper, source=source)
            frame = client.quote.intraday(symbol=symbol_upper, page_size=page_size)
        if frame is not None and not frame.empty:
            _circuit_record_provider(symbol_upper, source, True)
            return frame, source
        _circuit_record_provider(symbol_upper, source, False)  # empty frame → record fail? giữ hành vi cũ: không record (N8 slice trước: frame rỗng KHÔNG record provider failure)
    except Exception as exc:
        last_error = exc
        if _is_rate_limited_exception(exc) or type(exc).__name__ == 'RateLimitError':
            # DNSE RateLimitError → raise? _fetch_intraday_frame hiện swallow. Giữ swallow + record fail.
            pass
        _circuit_record_provider(symbol_upper, source, False)
        logger.warning('Intraday fetch failed for %s via %s: %s', symbol_upper, source, exc)
```

**Câu hỏi mở cần coder verify trước implement (CHƯA XÁC MINH):**
- Signature realtime intraday của `DNSEQuote`: coordinator introspect chỉ thấy method `intraday` (tên). Cần inspect `inspect.signature(DNSEQuote.intraday)` trên container để biết params (page_size? date? get_all?). Backfill dùng `q.intraday(date=trade_date_str, get_all=True, page_size=1000)` cho lịch sử. Realtime (hôm nay) có thể `q.intraday()` hoặc `q.latest_trade()` hoặc `q.intraday(date=today, get_all=True, page_size=page_size)`. Coder phải introspect và ghi evidence trước khi code. Không đoán.
- Nếu `DNSEQuote.intraday` yêu cầu `date`, dùng `date=today.isoformat()`.
- RateLimitError handling: `_fetch_intraday_frame` hiện bắt Exception chung → log; DNSE quote có `RateLimitError` class riêng (import `from vnbroker.explorer.dnse.quote import RateLimitError` hoặc `type(exc).__name__ == 'RateLimitError'`). Giữ swallow + record fail (không raise) để VCI/KBS fallback. Backfill path mới raise `DnseRateLimitError` để retry; realtime path không retry (fallback provider). Ghi rõ trong plan: realtime DNSE rate-limited → fallback VCI/KBS, không retry.

### 7.2 Resolve credential (tránh circular import)

`identity_access` không import adapter (đã kiểm). Adapter import identity_access lazy trong hàm (pattern tasks.py:2687-2690). Helper:

```python
def _resolve_dnse_realtime_credentials() -> tuple[str | None, str | None]:
    # Ưu tiên SystemBrokerCredential (purpose backfill) — đồng nhất backfill.
    try:
        from identity_access.models import get_system_broker_secrets, get_system_provider_credentials
    except Exception:
        return None, None
    api_key = api_secret = None
    try:
        secrets = get_system_broker_secrets('dnse', 'backfill')
    except Exception:
        secrets = None
    if secrets:
        api_key = secrets.get('client_id') or secrets.get('api_key')
        api_secret = secrets.get('client_secret') or secrets.get('api_secret')
    if not api_key or not api_secret:
        try:
            creds = get_system_provider_credentials()
        except Exception:
            creds = None
        if creds:
            api_key, api_secret = creds
    return api_key, api_secret
```

Ghi chú key names trong secrets: backfill dùng `system_secrets.get('client_id')` / `('client_secret')` (tasks.py:2695-2696). Nhưng DNSECredential legacy trả `get_client_id()/get_client_secret()`. Secrets dict có thể dùng key `client_id`/`client_secret` (khối get_secrets JSON). Cần coder verify key names trong `SystemBrokerCredential` staging (masked_preview). Plan cho phép fallback keys (`api_key`/`api_secret`) để robust. Không log.

### 7.3 Cache credential: KHÔNG cache (khuyến nghị) hoặc TTL ≤60s

- Trade-off: warm 30 mã × 1 query = 30 query DB; legacy query (`get_system_provider_credentials`) filter admin staff + select_related — nhẹ. SystemBrokerCredential query filter provider — nhẹ. Không cache đơn giản nhất, dễ test (mock function trả giá trị). 
- Nếu cache: dùng Django cache key `dnse:rt:creds` TTL 60s; risk credential rotation delay ≤60s (chấp nhận). Plan khuyến nghị **không cache** (YAGNI); nếu coder thấy N+1 query chậm, thêm cache trong follow-up. Ghi rõ trong plan để auditor cân nhắc.

### 7.4 Xử lý RateLimitError của DNSE

- Import path: `from vnbroker.explorer.dnse.quote import DNSEQuote` (khớp fetch_intraday_tape_history:1244).
- RateLimitError: kiểm tra `type(exc).__name__ == 'RateLimitError'` hoặc `'rate limit' in str(exc).lower()` (pattern tasks.py:2766-2769 và adapter `_is_rate_limited_exception`).
- Realtime path: swallow + record fail + fallback provider (không raise, không retry) — khác backfill path (raise DnseRateLimitError retry). Ghi rõ lý do: realtime có fallback provider; retry sẽ block warm loop.

### 7.5 Giữ `_build_intraday_source_candidates` và health-skip

Không đổi. `_circuit_open_provider` import trong adapter đã có (tasks.py consumer). Kiểm tra adapter hiện đã import `_circuit_open_provider`? grep: adapter import từ `.vnbroker_provider_health` (line 23-30) — `_circuit_open_provider` và `_circuit_record_provider` đã import. OK, không circular.

### 7.6 Circular import check

- adapter → identity_access (lazy, trong hàm) — identity_access không import adapter (đã grep: no matches). OK.
- Không import adapter trong identity_access. Plan yêu cầu coder verify `grep -rn "vnbroker_adapter" packages/core/backend/src/identity_access/` = 0.

## 8. Task breakdown cho coder

### 8.1 Fail-before trên VPS staging

Quy trình (image `:cutover`, DB tạm, teardown race, push origin trước worktree) — theo `docs/PLAN_INTRADAY_VCI_FIRST_1216.md` §8.1:

1. Push nhánh: `git push origin feat/intraday-dnse-rt-1217` (hoặc `SKIP_PRE_PUSH_GATE=1 git push` nếu pre-push gate đỏ — ghi evidence).
2. Trên VPS: `cd /opt/vninvest && git fetch origin feat/intraday-dnse-rt-1217 && git worktree add /tmp/wt-intraday-dnse-rt-1217 origin/feat/intraday-dnse-rt-1217`.
3. Tạo DB tạm `intraday_dnse_rt_1217` trên `vninvest-core-db`.
4. Chạy:
   ```
   docker run --rm --network vninvest-staging_vninvest_network \
     -v /tmp/wt-intraday-dnse-rt-1217/packages/core/backend:/app \
     -e CORE_DATABASE_URL="postgresql://vninvest:${PW}@vninvest-core-db:5432/intraday_dnse_rt_1217" \
     -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:cutover \
     manage.py test market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_vnbroker_daily_history_guard market_data.tests.test_vnbroker_realtime_latest data_ingest.tests.test_tasks data_ingest.tests.test_queue_recovery_slice_c --noinput
   ```
5. Teardown race: `CORE_DB_CONN_MAX_AGE=0` + `DROP DATABASE ... WITH (FORCE)`; dọn DB tạm + worktree (bắt buộc kể cả khi đỏ).

**Fail-before (RED thật):** viết test trước, chạy trên `origin/dev` log RED, sau sửa xanh. Bằng chứng RED là assertion nào (tên test + failure).

Test cụ thể (tên + mock tầng + assert):

- `market_data/tests/test_vnbroker_intraday_dnse_rt.py` (mới) hoặc thêm vào `test_vnbroker_adapter_circuit_fallback.py`:
  - `test_dnse_realtime_uses_system_credentials`: 
    - patch `market_data.vnbroker_adapter.get_system_broker_secrets` → `{'client_id':'K','client_secret':'S'}` (hoặc patch `identity_access.models.get_system_broker_secrets`); patch `market_data.vnbroker_adapter.get_system_provider_credentials` → None; patch import `vnbroker.explorer.dnse.quote.DNSEQuote` → Mock; patch `_build_intraday_source_candidates` → `['DNSE']` (hoặc preferred DNSE).
    - assert `DNSEQuote` called with `symbol='VNM'` (hoặc positional), `api_key='K'`, `api_secret='S'`, `show_log=False`; assert returned `(frame, 'DNSE')`; assert `frame` is mocked non-empty.
  - `test_dnse_realtime_fallback_legacy_credentials`:
    - patch `get_system_broker_secrets` → None; patch `get_system_provider_credentials` → `('K2','S2')`; assert kwargs `api_key='K2'`, `api_secret='S2'`.
  - `test_dnse_realtime_no_credentials_no_crash`:
    - patch cả hai → None; patch `_build_intraday_source_candidates` → `['DNSE']`; patch DNSEQuote → Mock trả frame (hoặc side_effect). Assert không raise; nếu DNSEQuote gọi với None → assert kwargs `api_key=None, api_secret=None`. (Nếu chọn skip: assert DNSEQuote not called + log.)
  - `test_dnse_realtime_no_secret_in_logs`:
    - caplog; assert `'K' not in caplog.text` và `'S' not in caplog.text` (L-V04).
  - `test_dnse_realtime_rate_limit_falls_back` (optional, nếu mock DNSEQuote raise RateLimitError): assert `_circuit_record_provider('VNM','DNSE', False)` called, result `(empty, None)` hoặc fallback VCI. (CHƯA XÁC MINH signature)
- Giữ nguyên `test_vnbroker_daily_history_guard.py` (AC4 no regression).
- Giữ nguyên `test_queue_recovery_slice_c.py` (WarmCircuitBreakerTest).
- `data_ingest/tests/test_tasks.py`: không đổi; nếu thêm test intraday DNSE realtime ở tasks level (không cần — slice chỉ adapter).

### 8.2 Gates

- `node packages/web/scripts/check-multi-agent.mjs` exit 0 (nếu repo có).
- BE tests trên VPS Postgres (§8.1).
- `makemigrations --check --dry-run` exit 0.
- `python manage.py check` exit 0.

### 8.3 Deploy sau merge (chỉ code, không PT kwargs)

- Merge `--ff-only`, push (waiver `SKIP_PRE_PUSH_GATE=1` nếu cần, ghi evidence).
- Deploy staging: `bash scripts/deploy-staging.sh` rồi `--verify`.
- Ops: không cần đổi data_source (slice này không đổi config). Credential staging đã có (SystemBrokerCredential provider dnse purpose backfill) — verify presence.

### 8.4 Verify sau deploy

- Warm chunk: `sources` chứa `'DNSE'` khi preferred DNSE hoặc VCI/KBS fail. Nếu preferred VCI và VCI OK → sources không chứa DNSE (đúng, vì candidates VCI first). Để chứng minh DNSE realtime hoạt động, chạy warm với preferred DNSE tạm thời hoặc gọi `_fetch_intraday_frame('VNM')` trực tiếp với candidates `['DNSE']` trên staging (script). Ghi evidence.
- `market_data_intraday_tick` max timestamp tăng sau warm (nếu trong giờ).
- Log không chứa secret.

## 9. Rủi ro / câu hỏi mở + khảo sát DNSE vs VCI/KBS

### 9.1 Rủi ro slice này

1. **Signature realtime intraday của DNSEQuote CHƯA XÁC MINH** (introspect cần chạy trên container). Coder phải verify trước implement; nếu khác, điều chỉnh §7.1. Không đoán.
2. **Key names trong SystemBrokerCredential secrets CHƯA XÁC MINH** (client_id/client_secret vs api_key/api_secret). Plan cho phép fallback keys; coder verify masked_preview staging.
3. **DNSE rate limit**: `_fetch_intraday_frame` swallow Exception + record fail → fallback VCI/KBS. Realtime không retry (khác backfill). Risk: warm loop gọi DNSE nhiều → rate limit → fallback VCI (đúng ý đồ). Ghi log.
4. **Credential rotation**: không cache → rotation hiệu lực ngay request tiếp theo. Nếu cache TTL ≤60s → delay ≤60s. Plan khuyến nghị không cache.
5. **VCI/KBS không đổi**: giữ generic, không regression.
6. **Circular import**: verify grep 0.

### 9.2 Khảo sát DNSE vs VCI/KBS (capability introspect vnbroker 3.11.0, coordinator)

**Quote methods:**

| Method | DNSE | VCI | KBS | BE hiện dùng? |
|---|---|---|---|---|
| `intraday` | ✓ | ✓ | ✓ | ✓ (realtime tape + backfill DNSE) |
| `fetch_multiple` | ✓ | ✓ | ✓ | ? (batch price board dùng VCI/KBS only, xem adapter:661-674) |
| `history` | ✓ | ✓ | ✓ | ✓ (daily history: VCI/KBS; DNSE disabled) |
| `history_async` | ✗ | ✓ | ✗ | ? (CHƯA XÁC MINH consumer) |
| `price_depth` | ✓ | ✓ | ✓ | ✗ (RealtimeDepthChartView trả rỗng) |
| `latest_trade` | ✓ | ✗ | ✗ | ✗ (BE dùng IntradayTick max timestamp) |
| `close_price` | ✓ | ✗ | ✗ | ? (CHƯA XÁC MINH consumer) |
| `working_dates` | ✓ | ✗ | ✗ | ? (CHƯA XÁC MINH consumer) |

**Company methods:**

| Method | DNSE | VCI | KBS | BE hiện dùng? (fetch_company_info:1370-1440) |
|---|---|---|---|---|
| `overview` | ✓ | ✓ | ✓ | ✓ |
| `officers` | ✓ | ✓ | ✓ | ✓ |
| `shareholders` | ✓ | ✓ | ✓ | ✓ |
| `events` | ✓ | ✓ | ✓ | ✓ |
| `affiliate` | ✓ | ✗ | ✓ | ✗ |
| `news` | ✗ | ✓ | ✓ | ✗ |
| `subsidiaries` | ✓ | ✓ | ✓ | ✗ |
| `trading_stats` | ✓ | ✗ | ✗ | ✗ |
| `ratio_summary` | ✓ | ✗ | ✗ | ✗ |
| `corporate_actions` | ✗ | ✓ | ✗ | ✗ |
| `insider_deals` | ✗ | ✓ | ✓ | ✗ |
| `insider_trading` | ✗ | ✗ | ✓ | ✗ |
| `ownership` | ✗ | ✗ | ✓ | ✗ |
| `profile` | ✗ | ✗ | ✓ | ✗ |
| `capital_history` | ✗ | ✗ | ✓ | ✗ |

**Financial methods:** cả 3 đều `{balance_sheet, cash_flow, financial_ratios, income_statement, ratio}` → không khác biệt. BE consumer CHƯA XÁC MINH (grep `financial` adapter).

### 9.3 Phân loại follow-up (mỗi mục ghi rõ thuộc slice này hay follow-up)

**Thuộc slice này (INTRADAY-DNSE-RT-1217):**
- Realtime tape DNSE qua credential hệ thống (§7).

**Follow-up (KHÔNG làm trong slice này, ghi để Owner ưu tiên):**
1. **Depth chart dùng `price_depth`** (DNSE/VCI/KBS đều có): cập nhật `RealtimeDepthChartView` (market_serving/native_views.py:967) để fetch order book thật thay vì trả rỗng. Slice riêng: `DEPTH-CHART-1217` (hoặc gộp). Cần xác định contract bids/asks + cache + permission.
2. **DNSE `latest_trade` / `close_price`**: có thể thay thế `fetch_realtime_price` path (hiện VCI/KBS only, adapter:661-674). Slice riêng nếu Owner muốn realtime price từ DNSE.
3. **DNSE `working_dates`**: có thể dùng cho trading calendar / session phase. CHƯA XÁC MINH consumer hiện tại. Cần khảo sát trước khi plan.
4. **DNSE `trading_stats` / `ratio_summary`**: bổ sung company info (hiện fetch_company_info chỉ 4 method). Slice nhỏ: mở rộng fetch_company_info với affiliate/news/subsidiaries/ratio_summary/trading_stats theo source capabilities.
5. **KBS `ownership` / `insider_trading` / `insider_deals` / `profile` / `capital_history`**: bổ sung company info cho KBS. Slice nhỏ.
6. **VCI `corporate_actions` / `insider_deals`**: bổ sung company info cho VCI.
7. **`history_async` (VCI only)**: nếu BE có consumer async batch, cần khảo sát.
8. **`fetch_multiple` consumer**: price board hiện chỉ VCI/KBS (adapter:661-674) — nếu muốn DNSE trong price board, slice riêng + credential.
9. **Financial consumer**: xác định BE có dùng financial methods không (grep needed) — nếu có, unify across 3 (không khác biệt).

**Câu hỏi mở cho Owner:**
- Depth chart có ưu tiên không? (ảnh hưởng roadmap)
- Company info mở rộng có cần không, hay giữ 4 method hiện tại?
- Realtime price từ DNSE có cần không (hiện VCI/KBS đủ)?

## 10. Definition of Done

- [ ] AC1-AC3 pass (unit test trên VPS Postgres).
- [ ] AC4: suite liệt kê pass; không regression 2 contract test slice VCI-FIRST.
- [ ] check-multi-agent exit 0 (nếu có); BE tests pass; makemigrations --check exit 0.
- [ ] Merge `--ff-only` vào `dev`, push (waiver nếu cần, ghi evidence).
- [ ] Ledger entry + handoff ghi theo Rule 19.
- [ ] `docs/evidence/intraday-dnse-rt-1217/` với commit sha, exit code từng cổng, AC pass/fail (AC5 ghi CHƯA CHẠY nếu chưa verify).
- [ ] Claim close (status done) sau merge.
- [ ] AC5: E2E staging verify DNSE trong sources (hoặc CHƯA CHẠY có lý do + cách phân biệt).
- [ ] AC6: bảng khảo sát ghi trong plan §9 (đã có).

