# PLAN: INTRADAY-DNSE-RT-1217 — Realtime tape DNSE qua credential hệ thống + khảo sát data DNSE vs VCI/KBS

> Slice ID: `INTRADAY-DNSE-RT-1217` · Branch: `feat/intraday-dnse-rt-1217`.
> Tác giả plan: planner Tier-E (opencode-go/beam-contributor#max). Chỉ planning, **KHÔNG sửa source**.
> Bối cảnh predecessor: `docs/PLAN_INTRADAY_VCI_FIRST_1216.md` (slice VCI-FIRST-1216, merged).
> Mục tiêu: (a) realtime tape dùng DNSE được bằng credential hệ thống (đồng thời với backfill lịch sử, cùng nguồn credential, không log secret); (b) khảo sát DNSE-vs-VCI/KBS capability + dữ liệu BE hiện dùng/chưa dùng, ghi rõ follow-up.

## 0. Phản biện B3 (vòng 1) — ánh xạ blocker/minor → vị trí plan

| # | Loại | Vị trí plan (rev2) | Bằng chứng đóng |
|---|---|---|---|
| O1 | Blocker (Directive điều kiện 1) | §2 AC1, §7.1, §8.1 test `test_dnse_realtime_locked_signature_order_desc` | `vnbroker lib: explorer/dnse/quote.py:386-397`, `order="asc"` mặc định `:394`, `get_trades(order=order)` `:459-466` |
| O2 | Blocker (Directive điều kiện 2) | §2 AC2, §7.1 pseudocode, §8.1 test `test_dnse_realtime_empty_frame_no_circuit_record` | `vnbroker_adapter.py:246-249` (N8), `test_tasks.py:924-949` |
| O3 | Blocker (Directive điều kiện 3) | §2 AC3/AC4, §7.4, §8.1 test `test_dnse_realtime_rate_limit_falls_back` (bắt buộc) | `quote.py:467-479`, `_RateLimitWatcher` `vnbroker_adapter.py:1252-1269`, `DnseRateLimitError` `tasks.py:2766-2774` |
| O4 | Major | §2 AC2, §7.1, §8.1 | `DNSEQuote.__init__` `quote.py:287-295` (env fallback + ValueError), backfill fail-closed `tasks.py:2697-2702` |
| O5 | Major | §2 AC1/AC3, §7.2, §8.1 | lazy import `identity_access.models` trong helper `vnbroker_adapter.py:188`; patch path phải khớp |
| O6 | Major | §3, §5, §6 | CAS claim `origin/vnsc-claims:INTRADAY-DNSE-RT-1217.json` (agent `intraday-dnse-rt-1217`, startedAt `2026-12-17T03:33:57.559Z`); `1d5cfbcd2` là closeout slice trước |
| O7 | Major | §8.1, §8.2 | Runbook `STAGING_VPS_RUNBOOK.md:445-470`, `docs/evidence/ingest-vci-guard-1216/gates.md:87-91` (base `1e112eb3d`) |
| O8 | Major | §4 Rollback, §3, §7.3, §8.1 | timeout ngoài `tasks.py:114,457-478`; circuit cache `vnbroker_provider_health.py:292-293`; `data_source` revert precedent `PLAN_INTRADAY_VCI_FIRST_1216.md:119-122` |
| O9 | Major | §2 AC2/AC3/AC5, §5, §8.1 | sentinel rule L-V04; `CHƯA CHẠY` L-G02; direct call candidates `['DNSE']` |
| m1 | Minor | §7.4 | `_is_rate_limited_exception` `vnbroker_adapter.py:74-97`; `RateLimitError` canonical `vnbroker/core/exceptions.py:292`, re-import `quote.py:18` |
| m2 | Minor | §7.2, §8.3 | `SystemBrokerCredential.provider` unique=True `identity_access/models.py:973-976`; purpose `backfill` tạm tới S5a; `allowed_purposes` |
| m3 | Minor | §7.2 | `get_secrets()` nuốt lỗi giải mã `identity_access/models.py:1000-1006`; helper log cảnh báo không secret |
| m4 | Minor | §9.2, §9.3 | Directive F1/F2: `price_depth` KBS NotImplemented, DNSE security_definition, VCI volume-by-price; `DNSECompany`/`DNSEFinancial` stub rỗng |
| m5 | Minor | §7.1 | `_fetch_dnse_raw_trades` `vnbroker_adapter.py:1173-1207` (order asc + nextPageToken), fallback `q.intraday(get_all=True)` `:1259-1261` |
| m6 | Minor | §5 | coder variant `none-available` phải kèm bằng chứng model list; auditors thực dispatch `opencode/subq-savant-1.4-free#max`, `opencode/muse-ember-1.1-free#max` |

## 1. Mục tiêu + bằng chứng đã tự mở đọc

**Mục tiêu (a):** `_fetch_intraday_frame(symbol)` khi candidates có `DNSE` phải gọi helper `_fetch_dnse_realtime_frame` trong cùng module (import `DNSEQuote` chỉ ở helper; SSOT comment historical tape được thu hẹp), resolve credential hệ thống (`get_system_broker_secrets('dnse','backfill')` → fallback `get_system_provider_credentials()`), trả frame + source `'DNSE'`; không log secret. VCI/KBS path giữ nguyên (`Vnbroker().stock` generic).

**Mục tiêu (b):** khảo sát capability DNSE vs VCI/KBS (introspect vnbroker 3.11.0) và dữ liệu BE hiện dùng/chưa dùng, ghi rõ follow-up; capability introspect ≠ semantics hoạt động (Directive F1/F2).

**Bằng chứng tự mở code (HEAD `ee55de861`):**

| # | Claim | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | Realtime tape fail DNSE "cần api_key..." | `vnbroker_adapter.py:231-257` `_fetch_intraday_frame` | khớp: `Vnbroker().stock(symbol=..., source='DNSE')` → `DNSEQuote` không nhận credential → fail |
| 2 | Backfill lịch sử DNSE chạy OK với system credential | `tasks.py:2658-2775` `backfill_intraday_tick_system` | khớp: resolve `get_system_broker_secrets('dnse','backfill')` → `fetch_intraday_tape_history(..., api_key=, api_secret=, source='dnse_system')` |
| 3 | `Vnbroker().stock` signature không nhận api_key/api_secret | `vnbroker/common/client.py:88-90,127-133` | khớp: `(symbol=None, source=None)`; chỉ SSI truyền key |
| 4 | `DNSEQuote` nhận api_key/api_secret | `vnbroker/explorer/dnse/quote.py:275-282,287-295` | khớp signature; fallback env `DNSE_API_KEY/SECRET`, thiếu cả hai → raise `ValueError` |
| 5 | `fetch_intraday_tape_history` gọi DNSEQuote trực tiếp | `vnbroker_adapter.py:1244-1251` | khớp |
| 6 | `_build_intraday_source_candidates` | `vnbroker_adapter.py:158-172` | khớp: lọc SSI thiếu key, skip circuit mở |
| 7 | `get_system_broker_secrets` | `identity_access/models.py:1016-1034` | khớp: trả dict secrets theo (provider, purpose), None nếu không cấu hình/purpose không allowed |
| 8 | `get_system_provider_credentials` (legacy) | `identity_access/models.py:1037-1056` | khớp: trả tuple (client_id, client_secret) từ DNSECredential admin |
| 9 | `RealtimeDepthChartView` trả rỗng | `market_serving/native_views.py:967-987` | khớp: bids/asks rỗng, note `orderbook_not_available` |
| 10 | fetch_company_info dùng overview/officers/shareholders/events | `vnbroker_adapter.py:1370-1444` | khớp: chỉ 4 method, bỏ qua affiliate/news/subsidiaries/ratio_summary/trading_stats |
| 11 | contract tests slice VCI-FIRST | `test_vnbroker_daily_history_guard.py`, `test_vnbroker_adapter_circuit_fallback.py`, `test_vnbroker_realtime_latest.py`, `test_tasks.py`, `test_queue_recovery_slice_c.py` | baseline; không regression |
| 12 | `_load_quote_class` mapping | `vnbroker_adapter.py:401-416` | khớp: `vnbroker.explorer.{source}.quote.Quote` (SSI → SSIQuote) |
| 13 | Circular import check | grep `vnbroker_adapter` trong `identity_access/` = 0; adapter import circuit functions `vnbroker_adapter.py:23-30` | không circular |

**Số đo coordinator (CHƯA XÁC MINH độc lập từ repo):** VNM 2026-12-15 backfill → 2.628 ticks OK (coordinator đo). VCI/KBS/DNSE capability introspect trên container vnbroker 3.11.0 (coordinator). Realtime tape VNM hiện tại trả source None (fail all) — CHƯA XÁC MINH độc lập.
## 2. Tiêu chí nghiệm thu (Given/When/Then)

- **AC1** Realtime tape DNSE qua credential hệ thống + locked signature:
  - Given patch candidates trả `['DNSE']`, patch `identity_access.models.get_system_broker_secrets` trả `{'client_id':'K-SENTINEL-1217','client_secret':'S-SENTINEL-1217'}` (hoặc legacy `get_system_provider_credentials()` trả `('K-SENTINEL-1217','S-SENTINEL-1217')`), và patch helper `_fetch_dnse_realtime_frame` (hoặc `DNSEQuote`) để bắt kwargs; mock `q.intraday` side_effect: nếu `kwargs.get('order') == 'desc'` trả frame có `time` giảm dần (mới → cũ), nếu không trả frame `time` tăng dần (giả lập bẫy `order='asc'`); When `_fetch_intraday_frame('VNM')`, Then assert helper/`DNSEQuote` constructor kwargs `api_key='K-SENTINEL-1217'`, `api_secret='S-SENTINEL-1217'`, `show_log=False`; assert `q.intraday` called với `symbol='VNM'`, `date=<today VN 'YYYY-MM-DD'>`, `page_size=page_size`, `get_all=False`, `order='desc'`; assert frame trả về sorted tăng dần theo `time`; assert `result == (frame, 'DNSE')`. Trên code cũ (không truyền `order='desc'`) mock trả frame tăng dần → test ĐỎ vì kwargs assertion fail và thứ tự frame không khớp expected sentinel newest.
  - Ghi chú: candidates mặc định preferred=VCI → `['VCI','KBS','DNSE',...]`. Để DNSE chạy trong test, patch `_build_intraday_source_candidates` trả `['DNSE']` hoặc preferred='DNSE'. Assert kwargs chính xác (L-V04).
- **AC2** Không có credential → skip DNSE (fail-closed), không crash:
  - Given `get_system_broker_secrets('dnse','backfill')` trả None và `get_system_provider_credentials()` trả None; When `_fetch_intraday_frame('VNM')` với candidate DNSE, Then `DNSEQuote`/helper **không được gọi**, log chứa sentinel lý do rõ (ví dụ `DNSE realtime skipped: no system credentials`) và không chứa secret; `_circuit_record_provider('VNM','DNSE',...)` **không được gọi** (thiếu cấu hình không phải lỗi provider); VCI/KBS path vẫn chạy `Vnbroker().stock` generic như hiện tại. Test assert không raise, kết quả `(DataFrame empty hoặc frame, source or None)`. Bỏ phương án "gọi public endpoint" (không tồn tại: `DNSEQuote.__init__` raise `ValueError` nếu thiếu key/env).
- **AC3** Không log secret:
  - Given credential sentinel `K-SENTINEL-1217`/`S-SENTINEL-1217`, When chạy `_fetch_intraday_frame` (DNSE path) thành công, Then caplog không chứa sentinel secret; log chỉ symbol/source/count.
  - Given mock `q.intraday` raise `Exception` với message chứa sentinel secret, Then caplog không chứa sentinel; log chỉ symbol/source/loại lỗi.
  - Test dương tính AC1 đã assert sentinel đi vào kwargs, nên AC3 không xanh giả (L-V04).
- **AC4** RateLimitError bắt buộc (không retry, fallback):
  - Given mock `DNSEQuote.intraday` (hoặc helper) raise `RateLimitError` (canonical `vnbroker.core.exceptions.RateLimitError`, re-import `vnbroker.explorer.dnse.quote`; hoặc exception whose `_is_rate_limited_exception` True), When `_fetch_intraday_frame('VNM')`, Then `_circuit_record_provider('VNM','DNSE',False)` được gọi đúng 1 lần; `q.intraday` call count = 1 (không retry); fallback sang VCI/KBS được thử (hoặc `(empty, None)` nếu không còn candidate). Log không chứa secret.
  - Đường tín hiệu thứ hai: nếu mock `DNSEQuote.intraday` trả frame cụt/rỗng sau generic except (không raise) và `_RateLimitWatcher` triggered, helper phải record failure + fallback như backfill (`vnbroker_adapter.py:1252-1269`). Nếu planner chọn không gắn watcher, plan phải ghi giải trình rõ; im lặng bỏ qua không đạt.
- **AC5** Empty frame bất biến:
  - Given mock DNSEQuote trả DataFrame rỗng, Then `_circuit_record_provider('VNM','DNSE',False)` **không được gọi**; `_circuit_record_provider('VNM','DNSE',True)` cũng không được gọi; fallback VCI/KBS vẫn chạy. Song song test dương tính: exception path vẫn record False (AC4).
- **AC6** Suite liên quan pass trên VPS Postgres + không regression:
  - `data_ingest.tests.test_tasks`
  - `data_ingest.tests.test_queue_recovery_slice_c` (WarmCircuitBreakerTest)
  - `market_data.tests.test_vnbroker_daily_history_guard`
  - `market_data.tests.test_vnbroker_adapter_circuit_fallback`
  - `market_data.tests.test_vnbroker_realtime_latest`
  - Baseline pre-existing phải khóa bằng tên test + commit sha trước khi sửa code (§8.1); không regression contract test slice VCI-GUARD.
- **AC7** E2E staging:
  - Trong giờ giao dịch: warm chunk hoặc gọi trực tiếp `_fetch_intraday_frame('VNM')` với candidates `['DNSE']` (không đổi `data_source`) → `sources` chứa `'DNSE'` hoặc frame non-empty; nếu DNSE fail → evidence ghi nguyên nhân.
  - Ngoài giờ giao dịch: ghi `CHƯA CHẠY` kèm timestamp + lệnh phân biệt (so `market_data_intraday_tick` max/count trước-sau, hoặc gọi trực tiếp trong giờ). Không dùng cửa thoát chung chung. Nếu trong giờ mà không chứng kiến được → vẫn `CHƯA CHẠY`; verdict B8 không PASS AC7 cho tới khi có phiên trong giờ.
- **AC8** (khảo sát) Bảng capability DNSE vs VCI/KBS được ghi trong plan §9 với semantics đã verify (Directive F1/F2), mỗi follow-up ghi rõ thuộc slice này hay follow-up.

## 3. Ước lượng thời gian

- Thay đổi chỉ trong `_fetch_intraday_frame` + helper `_fetch_dnse_realtime_frame` (cùng module, ~20-30 dòng) + test. Không thêm beat/queue.
- Credential resolve: 1 query DB (SystemBrokerCredential) hoặc legacy admin query. **Không cache** (rotation hiệu lực ngay lượt gọi sau); assert helper resolve được gọi mỗi lượt (hoặc cache key vắng mặt).
- Timeout: nhánh DNSE kế thừa `_fetch_tape_with_timeout` ngoài adapter với timeout mặc định 8s/symbol (`tasks.py:114,457-478`); thread không bị hủy khi hết giờ. Nhánh DNSE không thêm thread/timeout riêng và không retry nội bộ (điều này cũng bảo đảm điều kiện 3). Ước lượng trần: 8s × số symbol trong chunk, không chỉ 1-2s kỳ vọng.
- Quota tạm (trước S1 budget): O1 khóa 1 HTTP call/symbol/lượt (`get_all=False`, không pagination). Công thức calls/h = `hot_symbols × (60 / beat_interval_minutes)` + hydrate-leg trùng lặp (beat 300s + hydrate 300s có thể nhân đôi); đối chiếu trần DNSE `intraday/trades` 10.000/h. Backfill `manual_on_demand` chạy `rate_limit='20/m'` (`tasks.py:2635,2662`) và mỗi task phân trang tới 500 trang `limit=1000` (`vnbroker_adapter.py:1185-1193`) hoặc fallback `get_all=True, page_size=1000` (`:1261`), nên quota trades dùng chung sẽ căng đúng lúc RT verify. **CHƯA ĐO** số symbol hot thực tế và số trang; không bịa số. Guardrail vận hành: trước bất kỳ verify DNSE thủ công nào phải kiểm in-flight (`celery inspect active/reserved` + độ dài queue) và cấm enqueue backfill trùng `(symbol,date)` (Directive §4.1); nếu gặp RateLimitError qua log/exception trong lúc verify thì dừng verify DNSE, quay về VCI/KBS, ghi evidence — không thử lại liên tục bằng tay.
- Giới hạn tạm trong RT: env `INTRADAY_DNSE_RT_ENABLED` (kill-switch; tắt → skip nhánh DNSE, không record circuit) và `INTRADAY_DNSE_RT_MAX_PAGES=1` (hard cap, mặc định 1, không pagination loop). Temporary tới khi S1 budget (`PROVIDER_BUDGET_ENABLED=true`) + S2 circuit v2 bật; sau đó bỏ env cap và dùng token budget.

## 4. SCOPE + Non-goals + LIMIT + Rollback

**SCOPE (file chạm khi coder implement):**

- `packages/core/backend/src/market_data/vnbroker_adapter.py:231-257` — `_fetch_intraday_frame`: thêm nhánh DNSE gọi helper `_fetch_dnse_realtime_frame` trong cùng module; VCI/KBS giữ `Vnbroker().stock` generic.
- `packages/core/backend/src/market_data/vnbroker_adapter.py` (đầu file) — helper `_resolve_dnse_realtime_credentials()` (lazy import identity_access) để tránh circular import; helper `_fetch_dnse_realtime_frame` import `DNSEQuote` (import `DNSEQuote` chỉ ở helper + `fetch_intraday_tape_history`; SSOT comment/docstring historical tape được thu hẹp, gate grep đếm 2 điểm import và tuyên bố đúng).
- Tests:
  - `market_data/tests/test_vnbroker_intraday_dnse_rt.py` (mới) — AC1-AC5.
  - Giữ nguyên `test_vnbroker_daily_history_guard.py`, `test_vnbroker_realtime_latest.py`, `data_ingest/tests/test_tasks.py`, `test_queue_recovery_slice_c.py`.

**Non-goals (xác nhận, KHÔNG làm):**

- **Không** nối `RealtimeDepthChartView` (market_serving) trong slice này — follow-up WS-only (Directive F1).
- **Không** đổi VCI/KBS realtime path.
- **Không** đổi history/backfill path (`fetch_intraday_tape_history` vẫn SSOT historical tape).
- **Không** thêm beat schedule / queue.
- **Không** đổi `_build_intraday_source_candidates` / health-skip từ slice VCI-FIRST.
- **Không** thêm credential rotation UI / endpoint.
- **Không** thay đổi `get_system_broker_secrets` signature.
- **Không** sửa proxy KBS (Directive Q4 backlog P3).

**LIMIT:** tối đa 3 vòng sửa plan/code. Sau 3 vòng chưa xong → ghi blocker + dừng.

**Rollback (code + runtime):**
- Code: revert nhánh DNSE trong `_fetch_intraday_frame` về `Vnbroker().stock(source='DNSE')` (hành vi cũ fail nhanh).
- Runtime kill-switch: `INTRADAY_DNSE_RT_ENABLED=false` → skip nhánh DNSE, không record circuit (semantics ghi rõ) hoặc revert `VnbrokerRuntimeConfig.data_source` về VCI (precedent tiền nhiệm).
- Circuit cache: xóa key `warm:circuit:*:DNSE` (TTL 24h) bằng Django cache `delete_pattern('warm:circuit:*:DNSE')` hoặc chờ TTL; nếu verify tạm đổi `data_source` sang DNSE, hoàn nguyên về VCI là bước rollback/verify bắt buộc.
- Thread timeout: không thêm thread/timeout riêng; kế thừa `_fetch_tape_with_timeout` ngoài adapter (8s/symbol), thread không bị hủy khi hết giờ (rủi ro thread-leak tiền nhiệm ghi nhận).
- Credential staging giữ nguyên (dùng cho backfill).
## 5. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available; bằng chứng model list phải ghi trong brief/ledger)
auditors: opencode/subq-savant-1.4-free#max, opencode/muse-ember-1.1-free#max
```

Auditor độc lập theo provider/slot (Owner directive 2026-12-16). Coordinator phải re-check identity thật từ system-reported trước khi chọn auditor. Claim slice này phải dẫn chứng bằng CAS output thật (`npm run claim:sync` / `git show origin/vnsc-claims:INTRADAY-DNSE-RT-1217.json`), không dùng commit closeout slice trước (`1d5cfbcd2`).

## 6. Lessons áp dụng

`Lessons áp dụng: [L-002, L-M02-multi-agent, L-005, L-B01, L-B02, L-V01, L-V04, L-G02, L-M05, L-M07, L-M08]`

Checklist tick (cite file:line):

- [ ] L-002 (`docs/LESSONS/multi-agent.md:19`): khai claim TRƯỚC khi sửa — proof bằng output CAS claim thật (`npm run claim:sync` / `claim show`), không trích commit closeout slice trước (`1d5cfbcd2`).
- [ ] L-M02-multi-agent (`docs/LESSONS/multi-agent.md:94`): branch = `feat/intraday-dnse-rt-1217` đúng y ký tự tên agent trong CAS claim.
- [ ] L-005 (`docs/LESSONS/multi-agent.md:55`): `git status --short` sạch + hook verify trước worktree mới.
- [ ] L-B01 (`docs/LESSONS/backend.md:6`): BE test cần Postgres thật trên VPS.
- [ ] L-B02 (`docs/LESSONS/backend.md:20`): xác nhận đường dẫn test đúng.
- [ ] L-V01 (`docs/LESSONS/verification.md:10-21`): mọi script đo/introspect phải có control case biết trước đáp án (control hỏng ⇒ cả lô số/semantics vô giá trị). Với RT: introspect signature đã khóa + control VCI/KBS path đã biết trên cùng container.
- [ ] L-V04 (`docs/LESSONS/verification.md:73-86`): mỗi khẳng định phủ định (AC2 skip, AC4 rate-limit, AC5 empty) phải có test dương tính đi kèm (AC1/AC4) để tránh xanh giả.
- [ ] L-G02 (`docs/LESSONS/build-gates.md:19-33`): phân biệt PASS/FAIL/`CHƯA CHẠY`/`CHƯA XÁC MINH`; nhất quán nhãn số liệu (2.628 ticks `CHƯA XÁC MINH độc lập`).
- [ ] L-M05 (`docs/LESSONS/multi-agent-2.md:6-19`): không bỏ bước test DB thật trên Docker/VPS.
- [ ] L-M07 (`docs/LESSONS/multi-agent-2.md:34-46`): khi gate drift trên worktree, đo lại đủ 3 lần và ghi lý do trước khi cân nhắc `SKIP_PRE_PUSH_GATE=1`.
- [ ] L-M08 (`docs/LESSONS/multi-agent-2.md:48-61`): đọc runbook VPS §12 trước thí nghiệm; dọn sạch container tạm, DB tạm (`DROP DATABASE ... WITH (FORCE)`) và worktree tạm kể cả khi test đỏ.

## 7. Cơ chế chi tiết (cho coder)

### 7.1 Thiết kế `_fetch_intraday_frame` (file:line 231-257) + helper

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
            api_key, api_secret = _resolve_dnse_realtime_credentials()
            if not api_key or not api_secret:
                logger.warning('DNSE realtime skipped: no system credentials (symbol=%s)', symbol_upper)
                continue  # skip, không record circuit, không crash
            frame = _fetch_dnse_realtime_frame(
                symbol_upper, page_size, api_key, api_secret
            )
        else:
            client = Vnbroker().stock(symbol=symbol_upper, source=source)
            frame = client.quote.intraday(symbol=symbol_upper, page_size=page_size)
        if frame is not None and not frame.empty:
            _circuit_record_provider(symbol_upper, source, True)
            return frame, source
        # empty frame: KHÔNG _circuit_record_provider(..., False) (N8; directive điều kiện 2)
    except Exception as exc:
        last_error = exc
        _circuit_record_provider(symbol_upper, source, False)
        # RateLimitError canonical: _is_rate_limited_exception(exc) (vnbroker_adapter.py:74-97)
        # realtime: swallow + record + fallback ngay, không retry, không raise
        logger.warning('Intraday fetch failed for %s via %s: %s', symbol_upper, source, type(exc).__name__)
    ...
```

Helper `_fetch_dnse_realtime_frame` (cùng module, import `DNSEQuote` chỉ tại đây):
```python
def _fetch_dnse_realtime_frame(symbol_upper, page_size, api_key, api_secret):
    from vnbroker.explorer.dnse.quote import DNSEQuote
    q = DNSEQuote(symbol=symbol_upper, api_key=api_key, api_secret=api_secret, show_log=False)
    today_str = ...  # today VN 'YYYY-MM-DD'
    frame = q.intraday(
        symbol=symbol_upper,
        date=today_str,
        page_size=page_size,
        get_all=False,
        order='desc',
    )
    if frame is not None and not frame.empty and 'time' in frame.columns:
        frame = frame.sort_values('time', ascending=True).reset_index(drop=True)
    return frame
```

**Khóa signature (Directive §4.2 điều kiện 1):**
- `q.intraday(symbol=symbol_upper, date=today_str, page_size=page_size, get_all=False, order='desc')`.
- Sau khi lấy, sort tăng dần theo `time` trước khi return/normalize.
- Bỏ các phương án `q.intraday()` mặc định, `latest_trade()`, `get_all=True` khỏi thiết kế realtime.
- Bước introspect trên container VPS vẫn giữ nhưng là bước XÁC NHẬN lại signature đã khóa, không phải chọn tự do.

**SSOT import (muse O5):**
- Chốt hướng: giữ import `DNSEQuote` trong `fetch_intraday_tape_history` cho lịch sử; thêm helper `_fetch_dnse_realtime_frame` trong cùng module, import `DNSEQuote` tại helper. Phạm vi SSOT comment/docstring `vnbroker_adapter.py:1121-1125` và `:1221-1222` được thu hẹp còn "historical tape" (lý do: realtime trả DataFrame và không cần normalize DailyPrice/ref_close). Gate grep sau sửa: đếm import `DNSEQuote` trong `src` = 2 (helper + history) và tuyên bố đúng. (Phương án mở rộng `fetch_intraday_tape_history` hỗ trợ chế độ realtime bị loại vì hàm đó trả list dict đã normalize và query DailyPrice/ref_close, không phù hợp realtime frame.)

**Câu hỏi mở đã khóa:**
- Signature realtime intraday của `DNSEQuote`: không còn "CHƯA XÁC MINH" trong thiết kế; introspect trên container chỉ XÁC NHẬN lại locked signature.
- RateLimitError handling: `_fetch_intraday_frame` hiện bắt Exception chung → log; DNSE quote có `RateLimitError` class riêng (`vnbroker/core/exceptions.py:292`, re-import `quote.py:18`). Realtime path dùng `_is_rate_limited_exception(exc)` (`vnbroker_adapter.py:74-97`) (canonical) thay vì so tên class; swallow + record fail + fallback provider (không raise, không retry) — khác backfill path (raise `DnseRateLimitError` để retry). Ghi rõ trong plan: realtime DNSE rate-limited → fallback VCI/KBS, không retry. Đường tín hiệu thứ hai qua `_RateLimitWatcher` (`vnbroker_adapter.py:1252-1269`) được gắn cho nhánh DNSE realtime như backfill (hoặc ghi giải trình rõ nếu không gắn; im lặng bỏ qua không đạt).

### 7.2 Resolve credential (tránh circular import)

`identity_access` không import adapter (đã kiểm). Adapter import identity_access lazy trong helper (pattern tasks.py:2687-2690). Helper:

```python
def _resolve_dnse_realtime_credentials() -> tuple[str | None, str | None]:
    # Tạm dùng purpose 'backfill' tới S5a (Q1): SystemBrokerCredential.provider unique=True,
    # chỉ 1 row/provider; allowed_purposes phải chứa 'backfill' (và 'realtime' nếu S5a mở rộng).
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
    if not api_key or not api_secret:
        logger.warning('DNSE realtime credentials unavailable or unreadable (symbol scope omitted)')
    return api_key, api_secret
```

Ghi chú key names trong secrets: backfill dùng `system_secrets.get('client_id')` / `('client_secret')` (tasks.py:2695-2696). Nhưng DNSECredential legacy trả `get_client_id()/get_client_secret()`. Secrets dict có thể dùng key `client_id`/`client_secret` (khối get_secrets JSON). Cần coder verify key names trong `SystemBrokerCredential` staging (masked_preview). Plan cho phép fallback keys (`api_key`/`api_secret`) để robust. Không log.
- `get_secrets()` nuốt lỗi giải mã (`identity_access/models.py:1000-1006`) ⇒ helper không phân biệt "chưa cấu hình" vs "lỗi giải mã"; log cảnh báo không secret. S5a sẽ sửa phân biệt `CREDENTIAL_DECRYPT_FAILED` (RT không tự sửa).

### 7.3 Cache credential: KHÔNG cache

- Không cache: rotation hiệu lực ngay lượt gọi sau. Assert helper resolve được gọi mỗi lượt (hoặc cache key vắng mặt) để khóa quyết định (O8).
- Nếu coder thấy N+1 query chậm, thêm cache trong follow-up (không trong slice này).

### 7.4 Xử lý RateLimitError của DNSE

- Import canonical: `_is_rate_limited_exception` (`vnbroker_adapter.py:74-97`) thay vì so tên class; `RateLimitError` canonical nếu import là `vnbroker.core.exceptions.RateLimitError` (`quote.py:18`).
- Realtime path: swallow + record fail + fallback provider (không raise, không retry) — khác backfill path (raise `DnseRateLimitError` để retry). Ghi rõ lý do: realtime có fallback provider; retry sẽ block warm loop.
- `_RateLimitWatcher` (`vnbroker_adapter.py:1252-1269`) gắn cho nhánh DNSE realtime như backfill, hoặc ghi giải trình rõ nếu không gắn; im lặng bỏ qua không đạt.

### 7.5 Giữ `_build_intraday_source_candidates` và health-skip

Không đổi. `_circuit_open_provider` import trong adapter đã có (`vnbroker_adapter.py:23-30`). Kiểm tra adapter hiện đã import `_circuit_open_provider`? grep: adapter import từ `.vnbroker_provider_health` (line 23-30) — `_circuit_open_provider` và `_circuit_record_provider` đã import. OK, không circular.

### 7.6 Circular import check

- adapter → identity_access (lazy, trong helper) — identity_access không import adapter (đã grep: no matches). OK.
- Không import adapter trong identity_access. Plan yêu cầu coder verify `grep -rn "vnbroker_adapter" packages/core/backend/src/identity_access/` = 0.

## 8. Task breakdown cho coder

### 8.1 Fail-before trên VPS staging

Quy trình (theo `STAGING_VPS_RUNBOOK.md:445-470` + precedent slice VCI-FIRST):

1. Pre-check image trên VPS: `docker images | grep vninvest-core-api` (image có thể `:staging` hoặc `:cutover`; dẫn nguồn nếu dùng `:cutover`).
2. Lấy PW không in secret:
   ```bash
   PW=$(grep '^CORE_DB_PASSWORD=' /opt/vninvest/compose.staging.env | cut -d= -f2-)
   ```
3. Push nhánh: `git push origin feat/intraday-dnse-rt-1217` (hoặc `SKIP_PRE_PUSH_GATE=1 git push` nếu pre-push gate đỏ — chỉ sau khi đo gate 3 lần và ghi lý do vào commit body, L-M07/L-G02).
4. Trên VPS: `cd /opt/vninvest && git fetch origin feat/intraday-dnse-rt-1217 && git worktree add /tmp/wt-intraday-dnse-rt-1217 origin/feat/intraday-dnse-rt-1217`.
5. Tạo DB tạm:
   ```bash
   docker exec vninvest-core-db psql -U vninvest -d postgres -c "CREATE DATABASE intraday_dnse_rt_1217;"
   ```
6. Chạy (env `CORE_DB_CONN_MAX_AGE=0` đưa vào lệnh để teardown sạch):
   ```
   docker run --rm --network vninvest-staging_vninvest_network \
     -v /tmp/wt-intraday-dnse-rt-1217/packages/core/backend:/app \
     -e CORE_DATABASE_URL="postgresql://vninvest:${PW}@vninvest-core-db:5432/intraday_dnse_rt_1217" \
     -e CORE_DB_CONN_MAX_AGE=0 -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:cutover \
     manage.py test market_data.tests.test_vnbroker_intraday_dnse_rt market_data.tests.test_vnbroker_daily_history_guard market_data.tests.test_vnbroker_realtime_latest data_ingest.tests.test_tasks data_ingest.tests.test_queue_recovery_slice_c --noinput
   ```
7. Teardown race (bắt buộc kể cả khi đỏ):
   ```bash
   docker exec vninvest-core-db psql -U vninvest -d postgres -c "DROP DATABASE intraday_dnse_rt_1217 WITH (FORCE);"
   git worktree remove --force /tmp/wt-intraday-dnse-rt-1217
   git worktree prune
   docker ps --filter name=intraday-dnse-rt-1217 --format '{{.ID}}' | xargs -r docker rm -f
   ```
8. RED trên `origin/dev`: chạy test mới trên code cũ để log RED trước khi sửa. Cơ chế: checkout worktree riêng từ `origin/dev`, mount code cũ + test mới (hoặc commit test-only trước), ghi tên test + failure + sha vào evidence. Baseline pre-existing phải khóa trước khi sửa code: sha gốc gợi ý `1d5cfbcd2` (đầu predecessor đã merge) + danh sách tên failure pre-existing của đúng 5 label ở lệnh chạy, đo trên VPS và ghi vào evidence TRƯỚC khi sửa code. Nếu thêm `service_ops.tests.test_soc_tasks` so với AC5 tiền nhiệm, phải giải thích trong evidence vì sao omit/include. Không regression contract test slice VCI-GUARD.

**Fail-before (RED thật):** viết test trước, chạy trên `origin/dev` log RED, sau sửa xanh. Bằng chứng RED là assertion nào (tên test + failure).

Test cụ thể (tên + mock tầng + assert):

- `market_data/tests/test_vnbroker_intraday_dnse_rt.py` (mới):
  - `test_dnse_realtime_locked_signature_order_desc`:
    - patch candidates → `['DNSE']`; patch `identity_access.models.get_system_broker_secrets` → `{'client_id':'K-SENTINEL-1217','client_secret':'S-SENTINEL-1217'}`; patch `identity_access.models.get_system_provider_credentials` → None; patch helper `_fetch_dnse_realtime_frame` (hoặc `DNSEQuote`) để bắt kwargs; mock side_effect: nếu `kwargs.get('order') == 'desc'` trả frame `time` giảm dần, nếu không trả frame `time` tăng dần.
    - assert helper/constructor kwargs `api_key='K-SENTINEL-1217'`, `api_secret='S-SENTINEL-1217'`, `show_log=False`; assert `q.intraday` called với `symbol='VNM'`, `date=today_str`, `page_size=page_size`, `get_all=False`, `order='desc'`; assert frame trả về sorted tăng dần theo `time`; assert result `(frame, 'DNSE')`.
  - `test_dnse_realtime_uses_system_credentials`:
    - patch đúng `identity_access.models.get_system_broker_secrets` / `get_system_provider_credentials` (không patch attribute không tồn tại trên adapter); assert helper được gọi với credential sentinel; assert frame non-empty.
  - `test_dnse_realtime_fallback_legacy_credentials`:
    - patch system secrets → None; patch legacy → `('K-SENTINEL-1217','S-SENTINEL-1217')`; assert kwargs sentinel.
  - `test_dnse_realtime_no_credentials_skip_no_crash`:
    - patch cả hai → None; patch candidates → `['DNSE']`; assert helper/`DNSEQuote` không được gọi; log chứa `DNSE realtime skipped: no system credentials`; `_circuit_record_provider('VNM','DNSE',...)` không được gọi; VCI/KBS vẫn được thử (hoặc result `(empty, None)`).
  - `test_dnse_realtime_no_secret_in_logs`:
    - caplog với sentinel `K-SENTINEL-1217`/`S-SENTINEL-1217`; assert sentinel không xuất hiện; assert dương tính AC1 đã assert sentinel đi vào kwargs.
  - `test_dnse_realtime_rate_limit_falls_back` (bắt buộc):
    - mock `DNSEQuote.intraday` raise `RateLimitError` (canonical) hoặc exception `_is_rate_limited_exception` True; assert `_circuit_record_provider('VNM','DNSE',False)` đúng 1 lần; `q.intraday` call count = 1; fallback VCI/KBS được thử (hoặc `(empty, None)`); log không chứa secret.
  - `test_dnse_realtime_empty_frame_no_circuit_record`:
    - mock DNSEQuote trả DataFrame rỗng; assert `_circuit_record_provider('VNM','DNSE',False)` không được gọi; fallback VCI/KBS vẫn chạy.
  - `test_dnse_realtime_exception_still_records_failure`:
    - mock raise generic Exception; assert `_circuit_record_provider('VNM','DNSE',False)` được gọi; fallback VCI/KBS.
  - `test_dnse_realtime_no_cache`:
    - assert helper resolve được gọi mỗi lượt (hoặc cache key vắng mặt).
- Giữ nguyên `test_vnbroker_daily_history_guard.py` (AC6 no regression).
- Giữ nguyên `test_vnbroker_realtime_latest.py`.
- Giữ nguyên `data_ingest/tests/test_tasks.py`, `test_queue_recovery_slice_c.py`.

### 8.2 Gates

- `node packages/web/scripts/check-multi-agent.mjs` exit 0 (nếu repo có).
- BE tests trên VPS Postgres (§8.1).
- `makemigrations --check --dry-run` exit 0.
- `python manage.py check` exit 0.

### 8.3 Deploy sau merge (chỉ code, không PT kwargs)

- Merge `--ff-only`, push (waiver `SKIP_PRE_PUSH_GATE=1` nếu cần, ghi evidence).
- Deploy staging: `bash scripts/deploy-staging.sh` rồi `--verify`.
- Ops: không cần đổi data_source (slice này không đổi config). Credential staging đã có (SystemBrokerCredential provider dnse purpose backfill) — verify presence + `allowed_purposes`.

### 8.4 Verify sau deploy

- Trong giờ giao dịch: warm chunk hoặc gọi trực tiếp `_fetch_intraday_frame('VNM')` với candidates `['DNSE']` (không đổi `data_source`) → `sources` chứa `'DNSE'` hoặc frame non-empty; nếu DNSE fail → evidence ghi nguyên nhân.
- Ngoài giờ giao dịch: ghi `CHƯA CHẠY` kèm timestamp + lệnh phân biệt (so `market_data_intraday_tick` max/count trước-sau, hoặc gọi trực tiếp trong giờ).
- Nếu trong giờ mà không chứng kiến được → vẫn `CHƯA CHẠY`; verdict B8 không PASS AC7 cho tới khi có phiên trong giờ.
- Log không chứa secret.

## 9. Rủi ro / câu hỏi mở + khảo sát DNSE vs VCI/KBS

### 9.1 Rủi ro slice này

1. **Signature realtime intraday của DNSEQuote đã khóa** trong plan (O1); introspect trên container chỉ XÁC NHẬN lại, không chọn tự do. Nếu signature khác → blocker, dừng implement.
2. **Key names trong SystemBrokerCredential secrets CHƯA XÁC MINH** (client_id/client_secret vs api_key/api_secret). Plan cho phép fallback keys; coder verify masked_preview staging.
3. **DNSE rate limit**: `_fetch_intraday_frame` swallow Exception + record fail → fallback VCI/KBS. Realtime không retry (khác backfill). Risk: warm loop gọi DNSE nhiều → rate limit → fallback VCI (đúng ý đồ). Ghi log.
4. **Credential rotation**: không cache → rotation hiệu lực ngay request tiếp theo.
5. **VCI/KBS không đổi**: giữ generic, không regression.
6. **Circular import**: verify grep 0.
7. **Thread timeout**: kế thừa `_fetch_tape_with_timeout` ngoài adapter (8s/symbol); thread không bị hủy khi hết giờ (rủi ro thread-leak tiền nhiệm ghi nhận).
8. **Quota tạm**: trước S1 budget, guardrail in-flight + kill-switch + max 1 page/symbol. Nếu RateLimitError trong verify → dừng, quay VCI/KBS, ghi evidence.

### 9.2 Khảo sát DNSE vs VCI/KBS (capability introspect vnbroker 3.11.0, coordinator; semantics theo Directive F1/F2)

**Quote methods:**

| Method | DNSE | VCI | KBS | BE hiện dùng? | Semantics verify (Directive F1) |
|---|---|---|---|---|---|
| `intraday` | ✓ | ✓ | ✓ | ✓ (realtime tape + backfill DNSE) | ✓ (frame trades) |
| `fetch_multiple` | ✓ | ✓ | ✓ | ? (batch price board dùng VCI/KBS only, xem adapter:661-674) | ✓ (batch) |
| `history` | ✓ | ✓ | ✓ | ✓ (daily history: VCI/KBS; DNSE disabled) | ✓ (OHLC) |
| `history_async` | ✗ | ✓ | ✗ | ? (CHƯA XÁC MINH consumer) | CHƯA XÁC MINH |
| `price_depth` | ✓ (security_definition only) | ✓ (volume-by-price) | raises `NotImplementedError` | ✗ (RealtimeDepthChartView trả rỗng) | **KHÔNG phải bid/ask** (Directive F1) |
| `latest_trade` | ✓ | ✗ | ✗ | ✗ (BE dùng IntradayTick max timestamp) | CHƯA XÁC MINH semantics |
| `close_price` | ✓ | ✗ | ✗ | ? (CHƯA XÁC MINH consumer) | CHƯA XÁC MINH |
| `working_dates` | ✓ | ✗ | ✗ | ? (CHƯA XÁC MINH consumer) | CHƯA XÁC MINH |

**Company methods:**

| Method | DNSE | VCI | KBS | BE hiện dùng? (fetch_company_info:1370-1444) | Semantics verify (Directive F2) |
|---|---|---|---|---|---|
| `overview` | stub empty 100% | ✓ | ✓ | ✓ | DNSE không usable |
| `officers` | stub empty 100% | ✓ | ✓ | ✓ | DNSE không usable |
| `shareholders` | stub empty 100% | ✓ | ✓ | ✓ | DNSE không usable |
| `events` | stub empty 100% | ✓ | ✓ | ✓ | DNSE không usable |
| `affiliate` | stub empty 100% | ✗ | ✓ | ✗ | DNSE không usable |
| `news` | stub empty 100% (`explorer/dnse/news.py:35,184`) | ✓ | ✓ | ✗ | DNSE không usable |
| `subsidiaries` | stub empty 100% | ✓ | ✓ | ✗ | DNSE không usable |
| `trading_stats` | không tồn tại | ✗ | ✗ | ✗ | không tồn tại ở KBS/VCI |
| `ratio_summary` | không tồn tại | ✗ | ✗ | ✗ | không tồn tại ở KBS/VCI |
| `corporate_actions` | ✗ | ✓ | ✗ | ✗ | VCI-only |
| `insider_deals` | ✗ | ✓ | ✓ | ✗ | KBS/VCI |
| `insider_trading` | ✗ | ✗ | ✓ | ✗ | KBS-only |
| `ownership` | ✗ | ✗ | ✓ | ✗ | KBS-only |
| `profile` | ✗ | ✗ | ✓ | ✗ | KBS-only |
| `capital_history` | ✗ | ✗ | ✓ | ✗ | KBS-only |

**Financial methods:** DNSE `DNSEFinancial` stub rỗng 100%; KBS/VCI có `{balance_sheet, cash_flow, financial_ratios, income_statement, ratio}`. BE consumer CHƯA XÁC MINH (grep `financial` adapter). CẤM route Financials sang DNSE.

### 9.3 Phân loại follow-up (mỗi mục ghi rõ thuộc slice này hay follow-up)

**Thuộc slice này (INTRADAY-DNSE-RT-1217):**
- Realtime tape DNSE qua credential hệ thống (§7).

**Follow-up (KHÔNG làm trong slice này, ghi để Owner ưu tiên):**
1. **Depth chart dùng DNSE WS `top_price`** (không phải REST `price_depth`) — theo Directive F1. Slice riêng ghi snapshot `top_price` (parse `qtty`, fallback `quantity`) vào Redis; `RealtimeDepthChartView` đọc Redis, fail-closed `unavailable`.
2. **DNSE `latest_trade` / `close_price`**: có thể thay thế `fetch_realtime_price` path (hiện VCI/KBS only, adapter:661-674). Slice riêng nếu Owner muốn realtime price từ DNSE.
3. **DNSE `working_dates`**: có thể dùng cho trading calendar / session phase. CHƯA XÁC MINH consumer hiện tại. Cần khảo sát trước khi plan.
4. **Company/Financials mở rộng theo DNSE**: **không hợp lệ** theo Directive F2 (`DNSECompany`/`DNSEFinancial` stub rỗng). Nếu cần `subsidiaries`/`insider_deals`/`corporate_actions`, làm qua KBS/VCI, không qua DNSE.
5. **KBS `ownership` / `insider_trading` / `insider_deals` / `profile` / `capital_history`**: bổ sung company info cho KBS. Slice nhỏ.
6. **VCI `corporate_actions` / `insider_deals`**: bổ sung company info cho VCI.
7. **`history_async` (VCI only)**: nếu BE có consumer async batch, cần khảo sát.
8. **`fetch_multiple` consumer**: price board hiện chỉ VCI/KBS (adapter:661-674) — nếu muốn DNSE trong price board, slice riêng + credential.
9. **Financial consumer**: xác định BE có dùng financial methods không — nếu có, unify KBS/VCI (không DNSE).

**Câu hỏi mở cho Owner:**
- Depth chart có ưu tiên không? (ảnh hưởng roadmap)
- Company info mở rộng có cần không, hay giữ 4 method hiện tại?
- Realtime price từ DNSE có cần không (hiện VCI/KBS đủ)?

## 10. Definition of Done

- [ ] AC1-AC5 pass (unit test trên VPS Postgres).
- [ ] AC6: suite liệt kê pass; không regression contract test slice VCI-FIRST; baseline pre-existing khóa tên test + sha trước khi sửa code.
- [ ] check-multi-agent exit 0 (nếu có); BE tests pass; makemigrations --check exit 0.
- [ ] Merge `--ff-only` vào `dev`, push (waiver nếu cần, ghi evidence).
- [ ] Ledger entry + handoff ghi theo Rule 19.
- [ ] `docs/evidence/intraday-dnse-rt-1217/` với commit sha, exit code từng cổng, AC pass/fail (AC7 ghi `CHƯA CHẠY` nếu chưa verify).
- [ ] Claim close (status done) sau merge.
- [ ] AC7: E2E staging verify DNSE trong sources (hoặc `CHƯA CHẠY` có lý do + cách phân biệt).
- [ ] AC8: bảng khảo sát ghi trong plan §9 với semantics đã verify.

