# KẾ HOẠCH TRIỂN KHAI — CVD Phase 2: True Coverage, CVD Candles OHLC, Anchor Reset & Signal Analytics (REV.2)

- **REV.2** — Đóng toàn bộ 4 objection `P1` (`O1..O4`) và 3 objection `P2` (`O5..O7`) từ Audit B3 vòng 1 (`docs/evidence/cvd-tv-upgrade/AUDIT_PLAN_CVD_PHASE2_20261128.md`).
- **Ngày lập:** 2026-11-28 · **Vai trò:** Kiến trúc sư & Quản lý kỹ thuật (`vninvest`) · **Trạng thái:** `PROPOSED — chờ Re-Audit B3 vòng 2 & Owner duyệt Q-C1..Q-C5`
- **Branch tài liệu:** `docs/cvd-tv-analysis-plan` · **Baseline worktree:** `origin/dev @ 012fa38f0` (Ledger head: **Entry 683**)
- **Tài liệu nền tảng đã đọc & trích dẫn:**
  - `docs/evidence/cvd-tv-upgrade/ANALYSIS_TV_CVD_AND_STAGING_GROUNDTRUTH_20261128.md` (số liệu 3 CSV TV + staging DB)
  - `docs/evidence/cvd-tv-upgrade/SUPERVISORY_REVIEW_S5_M05_20261128.md` (phát hiện `SR-01..SR-04` trên `feat/m05-market-cvd`)
  - `docs/PLAN_MARKET_DATA_INTEGRITY_1127.md` & `docs/evidence/market-data-integrity/CONSENSUS_1127.md` (chương trình nền `S0..S6`)
- **Lessons áp dụng:** `[L-001, L-002, L-003, L-005, L-007, L-008, L-M01, multi-agent.md#L-M02, migrations.md#L-M02, L-M04, L-B01, L-B03, L-V01, L-V02, L-V03, L-V04, L-T01]`

---

## 0. Quyết định cần Owner chốt (`Q-C1..Q-C5`)

| # | Câu hỏi | Khuyến nghị REV.2 | Mặc định nếu im lặng |
|---|---|---|---|
| **Q-C1** | Ngưỡng phân loại `cvd_source`: khi nào gắn `full_tick` vs `partial_tick`? | `raw_ratio = tick_shares / DailyPrice.volume`; `coverage_ratio = min(raw_ratio, 1.0)`: `>= 0.80` → `'full_tick'`, `(0, 0.80)` → `'partial_tick'`, `0` → `'whale_fallback_only'` | `>= 0.80` = `full_tick` |
| **Q-C2** | Đơn vị hiển thị mặc định của `Market CVD` & `CVD Candles`: VND (`price * volume`) hay Shares (`volume`)? | Giữ `unit='vnd'` làm chính (khớp `SessionFactsBucket` S5 & TV parity về độ lớn dòng tiền), bổ sung additive `market_buy_shares` / `market_sell_shares` | `unit='vnd'`, thêm shares additive |
| **Q-C3** | Dữ liệu lịch sử trước `2026-05-22` (chưa có `IntradayTick`, chỉ có `IntradayBar 1m`): có bật fallback `bar_polarity_proxy_1m` không? | **KHÔNG bật mặc định** (Rule 15 — giữ nguyên không bịa nếu chưa backfill) | Chỉ dùng `IntradayTick` (`coverage_from` trở đi) |
| **Q-C4** | Khi nào bật `enableCVD = true` mặc định trên `VNStockChartPanel.js`? | Chỉ bật mặc định sau khi **C1** (coverage thật) + **S4** (backfill canary ≥95% coverage) xong; trong lúc chưa xong giữ `enableCVD=false` mặc định + cho phép opt-in kèm trust badge | Giữ `enableCVD=false` mặc định tới hết C1+C4 |
| **Q-C5** | Thẩm quyền & thứ tự triển khai `C1..C4` so với `S4..S6`? | **KHÔNG chạy C1 trước khi `S1→S2→S3→S5` merge vào `dev`**. Chạy `S6` trước `C1` (hoặc đồng bộ schema `data_quality` giữa `S6` và `C1`). Mở từng slice riêng `C1 → C2 → C3 → C4` (1 claim + 1 branch + 1 PR) | Chờ `S5` (và `S6` nếu không gộp contract) xong mới mở `C1` |

---

## 1. Bằng chứng hiện trạng & Khoảng trống cần giải quyết (tự mở đọc tại `origin/dev@012fa38f0` & `m05-market-cvd`)

| Hạng mục | Thực tế hiện tại (`file:line`) | Vấn đề / Khoảng trống | Slice xử lý |
|---|---|---|---|
| **Coverage thật vs giả** | `feat/m05-market-cvd`: `session_facts_engine.py:407-408` gán cứng `cvd_source='full_tick'`, `coverage_ratio=1.0 if total else 0.0`; `views.py:546,688` gán `'verified'`. Staging thật `VHM` chỉ đạt **5,5–63,2%**, `VIC` **25,6%** so với `DailyPrice.volume` (`market_data/models.py:63,75`). | Báo `full_tick` / `verified` giả khi mất 40–95% khối lượng khớp lệnh. | **C1** |
| **Naive datetime, top-level history & unit mismatch** | `feat/m05-market-cvd`: `session_facts_engine.py:352-357` dùng naive `datetime.combine` trong khi `settings.py:354-356` là `TIME_ZONE='Asia/Ho_Chi_Minh'`, `USE_TZ=True`; `views.py:548-554,689-693` đọc `buckets[0]`; staging có **15 rows/5 mã** `tick.price < 1000` dù `DailyPrice.close >= 5000` (trong khi `55.386` rows khác là penny/CW thật). | Nguy cơ lệch biên UTC/ICT, sai tổng quan đầu response, và sai 1.000× `price*volume` cho 15 tick lỗi đơn vị. | **C1** |
| **CVD Candles OHLC chuẩn** | `origin/dev`: `market_serving/models.py:115-147` (`SessionFactsBucket`) chỉ lưu `cumulative_cvd` cuối bucket, chưa có excursion nội bucket. CSV TV lỗi `H < max(O,C)` ở 31–38% bar do lấy `max_intrabar_up`. | Thiếu hình thái nến CVD (rút chân/áp lực nội nến) và cần chống vỡ OHLC trên cả row pre-C2. | **C2** |
| **Anchor Reset (`1D`/`1W`/`1M`)** | `origin/dev`: `market_serving/views.py:381-665` (`SessionFactsCvdView`) cộng dồn tuyến tính toàn khoảng `period`, chưa hỗ trợ reset đầu ngày/tuần/tháng; `stock_mgmt_native_views.py:1070-1160` chỉ dùng `WhaleAlertCanonical`. | Biểu đồ 3M–1Y bị trôi thang đo nếu không reset theo chu kỳ như TV (`1D` trên 60m, `1M` trên 1D). | **C3** |
| **Absorption & Divergence** | `origin/dev`: `session_facts_engine.py:35-38` (`:221`) `dark_flow_score` chỉ tính `\|net_cvd\| / total * 100`, **không dùng biên độ giá** `(High - Low) / Close`; chưa có `cvd_divergence` / `absorption_signal`. | Chưa phát hiện hấp thụ tại vùng giá hẹp và phân kỳ giá–CVD. | **C3** |
| **FE Wiring & Trust UX** | `origin/dev`: `VNStockChartPanel.js:52,529,534` mặc định `enableCVD = false`; `useStockDetailPageModel.js:7,126,190` gọi `getSessionFactsCvd` cố định `1h` và `getDarkMoneyHistory` cho `1D/1W`; `StockDetailPage.tsx:142-184` ghi đè `chartOrderFlowData` bằng `darkMoneyData`; `VNInvestSignalAdapter.js:68-80` (`mapToCvdSeries`) bỏ qua `delta`/`cvd_source`/`coverage_ratio`. | Người dùng chưa thấy `Market CVD` ở cả intraday lẫn `1D`, chưa có trust badge `% coverage`. | **C4** |

---

## 2. Kiến trúc & Kế hoạch 4 Slice (`C1 → C4`)

> **Dependency Gate & Migration Rule:** Chỉ mở `C1` sau khi `S1`, `S2`, `S3`, `S5` đã merge vào `dev`. **Không tự đặt số migration** — luôn để `manage.py makemigrations` sinh từ head mới nhất trên `dev` (`L-M01`, `migrations.md#L-M02`).

### Slice C1 — P0/P1 — True Coverage vs `DailyPrice`, Timezone Hardening, Top-level Aggregate & Unit Guard
- **Đích:** `market_serving/session_facts_engine.py`, `market_serving/views.py`, `market_serving/tests/` *(không cần sửa schema model nếu tính từ `tick_shares` + `DailyPrice.volume` lúc materialize; `coverage_ratio` và `cvd_source` đã có từ S5)*.
- **Thiết kế kỹ thuật (đóng `O3`):**
  1. **Signature đầy đủ:**
     - `_aggregate_market_from_rows(rows: list[dict], bucket_minutes: int, *, daily_volume: int | None = None, ref_close: float | None = None) -> dict`
     - `compute_market_cvd_from_ticks(symbol: str, session_date: date, bucket_minutes: int = 15) -> dict`: tự query `DailyPrice.objects.filter(symbol=symbol.upper(), date=session_date).values_list('volume', 'close').first()` (hoặc `prev_close` gần nhất nếu ngày hiện tại chưa có `DailyPrice.close`) và truyền vào `_aggregate_market_from_rows`.
     - `compute_session_facts_for_all_active` truyền cùng `daily_volume`, `ref_close` vào `_aggregate_market_from_rows(tick_rows, 15, ...)` và vào vòng lặp `_build_bucket_rows` (bỏ dòng gọi thừa `:507` của S5).
  2. **Công thức `coverage_ratio` & chống che duplicate tick (`I-2`):**
     - `tick_shares = sum(int(row.get('volume') or 0) for row in valid_rows)` (bao gồm `BUY`, `SELL`, `UNKNOWN`/auction).
     - Nếu `daily_volume and daily_volume > 0`: `raw_ratio = tick_shares / daily_volume`; `coverage_ratio = round(min(raw_ratio, 1.0), 4)`. Nếu `raw_ratio > 1.05`, ghi `logger.warning('... raw_coverage_ratio=%.4f > 1.05', ...)` và đánh dấu `over_coverage_detected = True` (không để `min(..., 1.0)` che mất duplicate tick trước/ngoài S3).
     - Nếu `daily_volume` thiếu hoặc `<= 0`: `coverage_ratio = 0.0` (và khi `tick_shares > 0` → `cvd_source = 'partial_tick'`).
     - Phân loại `cvd_source`: `tick_shares == 0` → `'whale_fallback_only'`; `coverage_ratio >= 0.80` → `'full_tick'`; ngược lại → `'partial_tick'`.
  3. **Ranh giới rõ với `S6` (`PLAN_MARKET_DATA_INTEGRITY_1127.md:130-131`):**
     - `S6` chịu trách nhiệm `GlobalSymbolCoverage.detail` (`market_data/models.py:508`) và invariant `I-1..I-6` với 2 trạng thái chuẩn `{'verified', 'degraded'}`.
     - `C1` **không** ghi đè `GlobalSymbolCoverage.detail` của `S6`; `C1` quản lý trường `data_quality` của **API `SessionFactsCvdView`** theo bảng 3 trạng thái tương thích S6:
       - `metric='whale'` → `'derived_from_whale_alerts'`
       - `metric='market'` & `cvd_source='full_tick'` → `'verified'`
       - `metric='market'` & `cvd_source='partial_tick'` → `'partial_tick'`
       - `metric='market'` & `cvd_source='whale_fallback_only'` → `'degraded'`
       *(Nếu `S6` chạy sau `C1`, `S6` coi `partial_tick` là chưa đạt `verified` để kích hoạt cảnh báo/reconcile.)*
  4. **Timezone (`SR-02`):** `_load_intraday_tick_values` dùng `django_timezone.make_aware(datetime.combine(session_date, time.min), django_timezone.get_current_timezone())` và `end = start + timedelta(days=1)`.
  5. **Top-level History & Single-session (`SR-03` — chốt 1 công thức duy nhất):**
     - `trade_count = sum(int(b.get('trade_count') or 0) for b in buckets)` (nếu `= 0` thì trả `None`).
     - Trên history (`_get_cvd_history`), gom tập các ngày có dữ liệu tick (`tick_days = [b for b in daily_summary if b['trade_count'] > 0 or b['market_buy_value'] > 0 or b['market_sell_value'] > 0 or b['auction_value'] > 0]`):
       - Nếu `len(tick_days) == 0`: `coverage_ratio = 0.0`, `cvd_source = 'whale_fallback_only'`.
       - Nếu `len(tick_days) > 0`: `coverage_ratio = round(sum(d['coverage_ratio'] for d in tick_days) / len(tick_days), 4)` (trung bình cộng trên các ngày có tick — **không** cần query thêm `DailyPrice` tại read-path); `cvd_source = 'full_tick'` nếu **mọi** ngày trong `tick_days` có `cvd_source == 'full_tick'`, ngược lại `'partial_tick'`.
     - Trên single-session (`get()`): lấy `coverage_ratio`, `cvd_source` từ `bucket_rows[0]` (vì mọi bucket cùng `SessionFacts` trong 1 phiên chia sẻ 1 giá trị phiên) nhưng `trade_count = sum(int(r['trade_count'] or 0) for r in bucket_rows)`.
  6. **Guard `price` đơn vị nghìn đồng (`SR-04` — chốt phương án đóng):**
     - Chỉ áp dụng cho tick bất thường đối chiếu **unadjusted `DailyPrice.close`** (hoặc `DailyPrice.close` gần nhất của phiên trước, tuyệt đối **không** dùng `adj_close`): nếu `ref_close is not None and ref_close >= 5000 and 0 < tick_price < 1000 and (ref_close / tick_price) >= 100`, **nhân chuẩn hóa `effective_price = tick_price * 1000`** lúc tính `value` và ghi `logger.warning(...)` (không đụng `55.386` tick penny/CW hợp lệ có `DailyPrice.close < 5000`). Nếu `ref_close is None`, giữ nguyên `tick_price` (không đoán).
- **Given / When / Then & Fail-before (đỏ thật) + Control:**
  - **Fail-before 1 (`SR-01`):** `DailyPrice(symbol='VHM', volume=3_123_700)` + ticks tổng `651_700` CP (`20,86%`) → `GET /core/v1/session-facts/VHM/cvd/?metric=market` phải trả `coverage_ratio ≈ 0.2086`, `cvd_source == 'partial_tick'`, `data_quality == 'partial_tick'` (**đỏ trước khi sửa**: S5 trả `1.0`, `'full_tick'`, `'verified'`).
  - **Control dương tính 1:** `DailyPrice(volume=1_000_000)` + ticks tổng `950_000` CP → `coverage_ratio == 0.95`, `cvd_source == 'full_tick'`, `data_quality == 'verified'`.
  - **Fail-before 2 (`SR-03`):** 2 bucket có `trade_count = 10` và `25` → top-level `trade_count == 35` (**đỏ trước khi sửa**: trả `10`). History 3 ngày (`ngày 1` `whale_fallback_only cov=0`, `ngày 2` `partial_tick cov=0.5`, `ngày 3` `full_tick cov=1.0`) → top-level `coverage_ratio == 0.75`, `cvd_source == 'partial_tick'`; history 3 ngày đều `whale_fallback_only` → `'whale_fallback_only'`.
  - **Fail-before 3 (`SR-04`):** (a) `DailyPrice(close=50000)` + tick `price=50.0, vol=100` → `value = 5_000_000` VND; (b) **Control penny/CW:** `DailyPrice(close=500)` + tick `price=500, vol=100` → `value = 50_000` VND (không bị nhân 1000×).

### Slice C2 — P1 — True CVD Candles (`cvd_open/high/low/close`) & Dual-Unit (`shares` + `vnd`)
- **Đích:** `market_serving/models.py` + **migration do `makemigrations` sinh** (kế tiếp head `market_serving` sau khi S5 merge, **KHÔNG hardcode số**), `market_serving/session_facts_engine.py`, `market_serving/views.py`, `market_serving/tests/`.
- **Thiết kế kỹ thuật (đóng `O1`):**
  1. **Chốt chính xác 5 field additive mới trên `SessionFactsBucket`:**
     - `market_delta_high = models.BigIntegerField(default=0)` *(excursion dương cực đại nội bucket `>= 0` so với `cvd_open`)*
     - `market_delta_low = models.BigIntegerField(default=0)` *(excursion âm cực đại nội bucket `<= 0` so với `cvd_open`)*
     - `market_buy_shares = models.BigIntegerField(default=0)`
     - `market_sell_shares = models.BigIntegerField(default=0)`
     - `has_intrabar_excursion = models.BooleanField(default=False)` *(phân biệt bucket đã tính excursion thật vs bucket sinh trước C2 còn `default=0`)*
  2. **Thuật toán tính excursion chuẩn OHLC (chống vỡ như TV):**
     - Sửa `_load_intraday_tick_values` (`session_facts_engine.py:354-357`) lấy `.values('pk', 'timestamp', 'price', 'volume', 'side', 'match_type').order_by('timestamp', 'pk')` để thứ tự trong cùng 1 giây là tất định (deterministic).
     - Với mỗi bucket, duyệt tuần tự các tick `side in ('BUY', 'SELL')`:
       `rel = 0; rel_high = 0; rel_low = 0`
       với mỗi tick: `rel += (+val if BUY else -val)`; `rel_high = max(rel_high, rel)`; `rel_low = min(rel_low, rel)`.
       Cuối bucket: `delta = rel`, bất biến tuyệt đối `rel_low <= min(0, delta) <= max(0, delta) <= rel_high`. Lưu `market_delta_high = rel_high`, `market_delta_low = rel_low`, `has_intrabar_excursion = True`.
  3. **Read-path tại `SessionFactsCvdView` (an toàn 100% cho cả bucket pre-C2 & `metric=whale`):**
     - Khi `metric == 'market'`: chạy `running`:
       `cvd_open = running`; `cvd_close = running + delta`;
       Nếu `has_intrabar_excursion`: `cvd_high = max(cvd_open, cvd_close, cvd_open + delta_high)` và `cvd_low = min(cvd_open, cvd_close, cvd_open + delta_low)`.
       Nếu `has_intrabar_excursion == False` (bucket cũ sinh trước C2): clamp an toàn `cvd_high = max(cvd_open, cvd_close)`, `cvd_low = min(cvd_open, cvd_close)` và trả `cvd_ohlc_exact: False` (khi có excursion thật trả `True`). Nhờ vậy **0% bucket có thể vi phạm `cvd_low <= min(O,C) <= max(O,C) <= cvd_high`**.
       Đồng thời trả `buy_shares`, `sell_shares` trong từng item `cvd_series`.
     - Khi `metric == 'whale'`: giữ backward-compat, trả `cvd_open: None, cvd_high: None, cvd_low: None, cvd_close: None, cvd_ohlc_exact: False` (vì `WhaleAlertCanonical` không đại diện 100% nến CVD).
- **Given / When / Then & Fail-before + Control:**
  - **Fail-before 1:** 4 tick tuần tự trong 1 bucket 15m (`+100M`, `+200M`, `-400M`, `+50M`) → `cvd_open=0, cvd_high=300M, cvd_low=-100M, cvd_close=-50M, cvd_ohlc_exact=True`.
  - **Fail-before 2 (pre-C2 fallback):** bucket fixture có `market_buy_value=500M, market_sell_value=100M, market_delta_high=0, market_delta_low=0, has_intrabar_excursion=False` → `cvd_open=0, cvd_close=400M, cvd_high=400M, cvd_low=0, cvd_ohlc_exact=False` (không bị `cvd_high=0 < cvd_close=400M`).
  - **Control dương tính:** 2 bucket liên tiếp ở 2 ngày khác nhau khi query `window=1D&period=1M&metric=market` thỏa `series[1].cvd_open == series[0].cvd_close`.

### Slice C3 — P1/P2 — Anchor Reset (`none|1D|1W|1M`) & Absorption / CVD Divergence Analytics
- **Đích:** `market_serving/cvd_analytics.py` (mới — pure functions, không side effect), `market_serving/views.py`, `market_serving/tests/test_cvd_analytics.py` (mới).
- **Thiết kế kỹ thuật (đóng `O2`):**
  1. **Validation & Cache Key thống nhất cho cả Single-session và History:**
     - Validate `?anchor` ngay đầu `SessionFactsCvdView.get()` (mặc định `'none'`): chỉ nhận `{'none', '1D', '1W', '1M'}` (case-insensitive ở input, chuẩn hóa `'none'|'1D'|'1W'|'1M'`); giá trị khác → `400 UNSUPPORTED_ANCHOR`.
     - Đưa `{self._anchor}` vào **cả 2 cache key** tại `views.py`:
       - History: `core:cvd_series:v6:{symbol}:{window}:{period}:{self._metric}:{self._anchor}:{start_date}:{end_date}:{revision}`
       - Single-session: `core:cvd_series:v4:{symbol}:{facts.session_date}:{bucket_minutes}:{self._metric}:{self._anchor}:{revision}`
     - Khi tính hiển thị với `anchor != 'none'`: chia segment theo `(local_dt.date() | isocalendar()[:2] | (year, month))`; tại đầu mỗi segment mới reset `running = 0` nên `cvd_open = 0`, `cvd_close = delta`, `cvd_high`/`cvd_low` tính từ `cvd_open = 0`.
  2. **Absorption & CVD Divergence (`market_serving/cvd_analytics.py`):**
     - **Chống false divergence qua biên Anchor Reset:** hàm `compute_cvd_analytics(...)` **luôn** nhận chuỗi `continuous_cvd` (tính với `anchor=none`), **không** dùng `cumulative_cvd` đã reset.
     - **Ngưỡng tin cậy dữ liệu:** chỉ tính `absorption_signal` và `divergence_signal` cho bar khi **`cvd_source == 'full_tick'` (`coverage_ratio >= 0.80`)** — không chạy trên `'partial_tick'` hay `'whale_fallback_only'` (tránh nhiễu từ coverage dao động 5%→60%); trả `analytics_status: 'active' | 'skipped_low_coverage'` và `None` cho bar không đạt.
     - **Nguồn OHLC giá & phạm vi window:**
       - `window == '1D'`: lấy unadjusted OHLC từ `DailyPrice` (`open, high, low, close`).
       - `window == '1h'`: lấy OHLC từ `IntradayBar(timeframe='1H')` (fallback rollup từ `IntradayBar(timeframe='1m')` nếu thiếu `1H`).
       - Các khung `< 1h` (`5m, 15m, 30m`) và `4h`: trong pha C3 chưa kích hoạt analytics mặc định (`analytics_status = 'unsupported_window'`) do staging hiện chỉ lưu `IntradayBar` ở `1m` và `1H` (tránh rollup nặng lúc đọc; có thể mở ở pha sau nếu cần).
     - **Warm-up `median_20`:** khi tính cho khoảng `start_date..end_date`, query trước từ `start_date - timedelta(days=45)` (hoặc lấy tối thiểu `20` trading rows gần nhất trước `start_date` để tránh thiếu mẫu qua kỳ nghỉ Tết dài ngày), sau đó cắt slice đúng `start_date..end_date` trước khi trả response.
     - **Công thức cụ thể:**
       - `range_pct = (high - low) / max(close, eps)`; `median_range = median(range_pct_prev_20)`; `median_abs_delta = median(|delta|_prev_20)`.
       - `bullish_absorption`: `cvd_source=='full_tick'` & `delta <= -1.5 * median_abs_delta` & `range_pct <= 0.7 * median_range` & `close >= open`.
       - `bearish_absorption`: `cvd_source=='full_tick'` & `delta >= 1.5 * median_abs_delta` & `range_pct <= 0.7 * median_range` & `close <= open`.
       - `divergence_score` (`z_cvd_slope - z_price_slope` trên cửa sổ `lookback=14`, phát cờ `bullish_divergence` khi giá tạo Lower Low trong cửa sổ mà `continuous_cvd` tạo Higher Low và `divergence_score >= 1.5`; ngược lại cho `bearish_divergence`).
- **Given / When / Then & Fail-before + Control (L-V01):**
  - **Fail-before 1 (Anchor Reset):** 3 ngày `2026-10-30`, `2026-11-02`, `2026-11-03` → `anchor=1M` reset `cvd_open=0` tại `2026-11-02` và `cvd_open` tại `11-03` bằng `delta` của `11-02`; `anchor=none` cộng nối tiếp cả 3 ngày; 2 cache key không đè nhau; `?anchor=bad` → `400 UNSUPPORTED_ANCHOR`.
  - **Fail-before 2 (False Divergence & Coverage Gate):**
    - Trên chuỗi 25 ngày qua ranh giới tháng có reset `anchor=1M` nhưng xu hướng thật của giá và CVD cùng tăng đều → `bullish_divergence == False`, `bearish_divergence == False` (chứng minh analytics không đọc chuỗi đã reset).
    - Bar có `cvd_source='partial_tick'` (`coverage_ratio=0.45`) → bị bỏ qua (`absorption_signal=None`, `analytics_status='skipped_low_coverage'`).
  - **Control toán học biết trước đáp án (L-V01):** (a) 25 phiên synthetic với 20 phiên nền sạch + phiên 21 giá giảm tạo Lower Low nhưng `continuous_cvd` tạo Higher Low → `bullish_divergence=True`; (b) 25 phiên nền + phiên cuối `delta = -3 * median`, `range_pct = 0.3 * median`, `close > open` → `bullish_absorption=True`; (c) 25 phiên đồng pha tăng → cả 4 cờ đều `False`.

### Slice C4 — P2 — FE Wiring, Dual-Mode (`Whale` / `Market`), Trust Badge & Widget Handoff
- **Đích (`O4` đã bổ sung đủ):**
  - `packages/web/src/adapters/core/market.js:288` (`getSessionFactsCvd`)
  - `packages/web/src/utils/VNInvestSignalAdapter.js:68-80` (`mapToCvdSeries`)
  - `packages/web/src/features/stock-detail/hooks/useStockDetailPageModel.js`
  - `packages/web/src/features/stock-detail/orderFlowFallback.js`
  - `packages/web/src/pages/StockDetailPage.tsx`
  - `packages/web/src/components/VNStockChartPanel.js`
  - `packages/web/src/i18n/locales/vi/stockDetail.js`, `packages/web/src/i18n/locales/en/stockDetail.js`
  - Component tests (`packages/web/src/features/stock-detail/__tests__/`, `packages/web/src/components/__tests__/`)
- **Thiết kế kỹ thuật (đóng `O4`):**
  1. `market.js:288`: cho phép `getSessionFactsCvd(symbol, params)` truyền `metric` (`whale|market`), `anchor` (`none|1D|1W|1M`), `period`.
  2. `VNInvestSignalAdapter.js:68-80` (`mapToCvdSeries`): forward đầy đủ `delta`, `buy_shares`, `sell_shares`, `cvd_open`, `cvd_high`, `cvd_low`, `cvd_close`, `cvd_ohlc_exact`, `cvd_source`, `coverage_ratio`, `trade_count`, `absorption_signal`, `divergence_signal`.
  3. `useStockDetailPageModel.js` & `StockDetailPage.tsx:141-184` (xử lý rõ `1D` vs `1W`):
     - Thêm state chọn `cvdMetric` (`'whale'` mặc định hoặc `'market'`) và `cvdAnchor` (`'none'|'1D'|'1W'|'1M'`).
     - **Khi intraday (`5m..4h`):** `useStockDetailPageModel` gọi `getSessionFactsCvd(symbol, { window, metric: cvdMetric, anchor: cvdAnchor })` (map `activeTimeframe` sang `5m|15m|30m|1h|4h`).
     - **Khi `1D` (`activeTimeframe` = `'D'`/`'1d'`):** nếu `cvdMetric === 'market'`, fetch `getSessionFactsCvd(symbol, { window: '1D', period: activePeriod || '3M', metric: 'market', anchor: cvdAnchor })` và **không** để `darkMoneyData.cvd_series` (vốn chỉ là `WhaleAlertCanonical`) ghi đè `chartOrderFlowData.cvd_series` tại `StockDetailPage.tsx:163-184`. Nếu `cvdMetric === 'whale'`, giữ luồng cũ hoặc dùng `getSessionFactsCvd(window='1D', metric='whale')`.
     - **Khi `1W` (`activeTimeframe` = `'W'`/`'1w'`):** `SessionFactsCvdView` hiện không hỗ trợ `window=1W` (`views.py:598`) ⇒ giữ `darkMoneyData.cvd_series` (Whale CVD) và hiển thị nhãn rõ ràng trên UI: `"Market CVD chưa hỗ trợ khung 1W — đang hiển thị Whale CVD"` (Rule 15 — không trộn/ngụy trang).
  4. **Trust UX:** Badge trực tiếp ở header khu vực CVD: `full_tick` (`>=80%`) → `"Tick đầy đủ (XX%)"`, `partial_tick` → cảnh báo vàng `"Tick một phần (XX% KL phiên)"`, `whale_fallback_only` → `"Chỉ lệnh lớn ≥500M"`.
- **Given / When / Then & Fail-before:**
  - Test Vitest (1) Khi `activeTimeframe='D'` & `cvdMetric='market'` và `getSessionFactsCvd` trả `{cvd_source:'partial_tick', coverage_ratio:0.21, cvd_series:[...]}` → `StockDetailPage` truyền `cvd_series` của Market CVD (không bị `darkMoneyData` ghi đè) và render `"21%"`, không hiển thị `"Verified 100%"`.
  - Test Vitest (2) Khi `activeTimeframe='W'` & `cvdMetric='market'` → vẫn dùng `darkMoneyData` và render nhãn `"Whale CVD"` / `"chưa hỗ trợ 1W"`.
  - Test Vitest (3) `mapToCvdSeries` bảo toàn `cvd_open/high/low/close`, `cvd_source`, `delta`.

---

## 3. Baseline Gates (`origin/dev @ 012fa38f0`)

| Cổng | Trạng thái | Ghi chú |
|---|---|---|
| `node packages/web/scripts/check-multi-agent.mjs` | **PASS (exit 0)** | `15 app, 153 file migration, 393 claim hợp lệ, 0 lỗi` |
| `node scripts/check-lessons.mjs` | **PASS (exit 0)** | `14 file \| 60/60 lesson \| sach` |
| `makemigrations --check --dry-run` | **CHƯA CHẠY** | Tài liệu doc-only S0 không sửa model; chạy ở C1/C2 |
| BE `pytest` (Postgres VPS riêng) | **CHƯA CHẠY** | Cấm local Docker (`L-B01`); chạy ở C1/C2/C3 trên VPS |
| `npx tsc --noEmit` / `vitest` / `npm run build` | **CHƯA CHẠY** | S0 doc-only không sửa FE; chạy ở C4 |

---

## 4. SCOPE / LIMIT / Non-goals / Rollback

- **SCOPE (tổng thể C1..C4):**
  - BE: `market_serving/{models.py, migrations/*, session_facts_engine.py, cvd_analytics.py (new), views.py, tests/*}`
  - FE (chỉ C4): `packages/web/src/adapters/core/market.js`, `packages/web/src/utils/VNInvestSignalAdapter.js`, `packages/web/src/features/stock-detail/**`, `packages/web/src/pages/StockDetailPage.tsx`, `packages/web/src/components/VNStockChartPanel.js`, `packages/web/src/i18n/locales/**`, tests tương ứng.
  - **Không chạm** bất kỳ file nào trong deny-list §2 (`AGENTS.md`, `package.json`, `package-lock.json`, `requirements.txt`, `docker-compose*.yml`, `.env*`).
- **LIMIT:** Tối đa 3 vòng sửa cho mỗi slice; 1 slice = 1 claim + 1 branch `feat/<agent>` + 1 PR; không gộp migration 2 slice.
- **Non-goals:** Không nhập dữ liệu CSV TradingView vào DB; không viết crawler TradingView; không thay đổi hợp đồng mặc định `?metric=whale` của caller cũ; không hỗ trợ `Market CVD` cho khung `1W` trong pha C1–C4; không sửa trực tiếp repo `vninvestcharts-widget`.
- **Rollback:**
  - Các field mới ở `C2` hoàn toàn additive (`default=0`, `has_intrabar_excursion=False`) — revert code không làm hỏng schema hay caller cũ.
  - Anchor reset & analytics (`C3`) tính động ở query/presenter — tắt bằng `anchor=none` hoặc flag/cache version.
  - FE (`C4`) có thể đưa `enableCVD` về `false` bằng 1 dòng prop nếu phát sinh sự cố.
