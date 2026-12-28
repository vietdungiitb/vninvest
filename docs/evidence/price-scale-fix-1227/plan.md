# PLAN — PRICE-SCALE-FIX-1227 (P0 sửa lệch thang giá x1000)

- Slice: `PRICE-SCALE-FIX-1227` (P0). Branch: `feat/price-scale-fix-1227`. Worktree: `D:\Mujoco Projects\wt\vninvest-price-scale-fix-1227`. Claim agent: `price-scale-fix-1227`.
- Nguồn: `docs/AUDIT_PRICE_SCALE_MISMATCH_2026-12-27.md` (đọc toàn văn, 2026-12-27, VPS staging `14.225.255.47`, image `vninvest-core-api:cutover`, repo `@ dbf332d07`).
- Coordinator: `opencode-go/muse-ember-1.1#max`. Planner: `opencode-go/iceman-contributor-free` (variant: none-available; dự trữ kích hoạt vì hy4+deepseek lỗi provider lúc dispatch thật). Coder (sau B3): `opencode/hy4-flash-free#high`. Auditors (B3): `opencode-go/beam-contributor#max` + `opencode/iceman-free` (slot 2 none-available).
- Lý do đổi vai/pool (v2, B3): pool tạm thời theo Owner = beam + hy4 + 2 iceman (flint bỏ vì chết cấu trúc lỗi token 262144). hy4 là coder chính; nếu hy4 lỗi provider lúc dispatch code thì coordinator (`muse-ember-1.1#max`) code thay và phải khai báo lại trong gates/B8. Beam làm auditor 1 nên không code. Vẫn 2 auditor độc lập, khác coordinator/planner/coder.

## EVIDENCE-START
1. **Baseline (đo thật, từ audit):** IntradayTick/IntradayBar chứa đồng thời 2 thang (VND đầy đủ và nghìn đồng) từ 2026-12-21. Tổng 21.745 bar lỗi / 58 mã (21/12-25/12, `rest`/`dnse_backfill`), ~872k tick thang nghìn / ~700 symbol-days (100-140+ mã/ngày, `rest`/`rest_dnse`/`dnse_ws`; `rest_vci` là ngoại lệ đúng thang VND đầy đủ — FPT 23/12). DailyPrice đúng thang. Lệnh tái hiện (audit §2, chạy read-only trên VPS staging, psql vào DB) — **semantics ref thống nhất với guard code = `effective_close`** (audit gốc dùng `raw_close`; trên mẫu VIC/VHM/VNM đã đối chiếu tương đương vì raw_close==effective_close; **repair và verify PHẢI dùng cùng một semantics `effective_close`** = `COALESCE(dp.adj_close, dp.raw_close)`, đúng `market_data/pricing.py:effective_close`):
   - (a) bar lệch (verify): `SELECT date(b.datetime AT TIME ZONE 'Asia/Ho_Chi_Minh') d, b.timeframe, b.source, count(*), count(DISTINCT b.symbol) FROM market_data_intradaybar b JOIN LATERAL (SELECT COALESCE(dp.adj_close, dp.raw_close) AS ref FROM market_data_dailyprice dp WHERE dp.symbol=b.symbol AND dp.date<=date(b.datetime AT TIME ZONE 'Asia/Ho_Chi_Minh') ORDER BY dp.date DESC LIMIT 1) r ON true WHERE r.ref>=5000 AND b.close>0 AND b.close<1000 AND (r.ref/b.close)>=100 AND date(b.datetime AT TIME ZONE 'Asia/Ho_Chi_Minh')>='2026-12-21' GROUP BY 1,2,3 ORDER BY 1,2,3;`
   - (b) tick lệch (verify): `SELECT date(t.timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh') d, t.source, count(*), count(DISTINCT t.symbol) FROM market_data_intradaytick t JOIN LATERAL (SELECT COALESCE(dp.adj_close, dp.raw_close) AS ref FROM market_data_dailyprice dp WHERE dp.symbol=t.symbol AND dp.date<=date(t.timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh') ORDER BY dp.date DESC LIMIT 1) r ON true WHERE r.ref>=5000 AND t.price>0 AND t.price<1000 AND (r.ref/t.price)>=100 AND date(t.timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh')>='2026-12-21' GROUP BY 1,2 ORDER BY 1,2;`
   (LATERAL chọn DailyPrice mới nhất `date <= ngày tick` — không join cùng ngày, để không bỏ sót ngày thiếu DailyPrice như 25/12 VIC.)
2. **Critical properties (không được hỏng):** (P1) Mọi giá tick/bar ghi mới vào DB phải ở thang VND đầy đủ khi có ref DailyPrice hợp lệ (không còn nhân-1000-lệch). (P2) Không làm hỏng đường đã-đúng: `dnse_system`/`vnbroker_intraday`/`rest_vci` đúng thang, depth chart (quy ước nghìn đồng riêng, không đụng), DailyPrice. (P3) Dữ liệu lịch sử 21-25/12 được sửa nhất quán (giá + dedup_key + bar tái tổng hợp + facts/whale materialize lại) và truy vấn verify §1 trả 0. (P4) Không double-normalize (giá đã đúng không bị ×1000). (P5) Idempotent/dedup không nuốt tick thật (seq per-batch giữ nguyên; không xoá same-tuple tick hợp lệ có dedup_key khác). Refusal: ref=None hoặc ref<5000 hoặc price>=1000 hoặc ratio<100 → giữ nguyên (không đoán).
3. **Vị trí gates:** `docs/evidence/price-scale-fix-1227/gates.md` (B6 coder điền) + commit plan này. Verify code bằng unit test chạy trên VPS staging (image `:cutover`, src mount, DB tạm, `DROP ... WITH (FORCE)`). Verify dữ liệu bằng truy vấn §1 (read-only) + mẫu VIC/VHM/FPT.

## 1. Đối chiếu code thật vs audit (điểm lệch/khớp)

| Điểm audit | Code thật (đọc tại worktree) | Kết luận |
|---|---|---|
| Bridge `_build_tick_row_from_stream` lấy `price` thẳng `:588`, ghi `:617`, không guard | Khớp: `dnse_ws_stream.py:579-623` lấy `price = fields.get('price')` (:588), không normalize, trả dict `price` nguyên (:617). Dedup REST key build tại :600-613 dùng price raw; bridge rewrite seq tại :743-750 dùng `row['price']` — **normalize PHẢI xảy ra trước build key/seq**. | Đúng, là điểm lệch đầu tiên path WS/REST-stream→DB. |
| `_normalize_intraday_trade_rows` giữ nguyên giá `:253` | Khớp: `vnbroker_adapter.py:230-260`, `price: float(row.get('price') or 0)` (:253) không guard. Được `fetch_intraday_tape` gọi (:1522) rồi publish stream (:1532-1533). | Đúng. |
| `fetch_intraday_tape_history` có guard | Khớp: `vnbroker_adapter.py:1719-1775` resolve `ref_close` 1 lần/symbol+date qua `effective_close` (:1720-1730), guard ×1000 (:1754-1755, :1774-1775). | Đã an toàn. |
| `_normalize_intraday_trade_row` có guard | Khớp: `data_ingest/tasks.py:356-370` guard bằng `ref_close` (:368-370). | Đã an toàn. |
| `recompute_bar_payloads_from_ticks` không guard | Khớp: `intraday_bar_recompute.py:48-53` nhận `price` thẳng, không ref/guard. Ghi thẳng open/high/low/close. | Đúng, cần tham số `ref_close` tuỳ chọn. |
| `_build_intraday_bar_payloads` có guard | Khớp: `tasks.py:401-454` tự resolve ref (max date trong trades, `date__lte`, `effective_close`) và guard (:429-430). | Đã an toàn. |
| `_synthesize_bars_from_db_ticks` đi qua `_build_intraday_bar_payloads` | Khớp: `tasks.py:3333` gọi `_build_intraday_bar_payloads` rồi chỉ override source (:3335-3336). | Giữ nguyên. |
| WS writer `_build_stream_fields` ghi giá thẳng | Khớp: `dnse_ws_stream.py:881-910`, `price` thẳng (:889), `'price': str(price)` (:903). Không guard (hot path). | Không sửa ở writer; chốt guard ở bridge + normalize để stream→DB sạch. |
| Backfill tick system/user | `tasks.py:2825-2845` và `2965-3005` build từ ticks do `fetch_intraday_tape_history` trả về (đã guard). | Đã an toàn. |
| `tick_dedup` key phụ thuộc giá | Khớp: `build_rest_dedup_key` hash gồm `price` (`_norm_price`) (`tick_dedup.py:64-95`). seq per-batch tính theo base tuple có price (`dnse_ws_stream.py:743-750`, `assign_dedup_keys`). | Repair đổi giá ⇒ PHẢI tính lại dedup_key REST. Key `ws:` = `ws:{symbol}:{entry_id}` không phụ thuộc giá — giữ nguyên. |

**Kết luận lệch so audit:** không có lệch làm đổi root cause. Bổ sung: (1) `_synthesize_bars_from_db_ticks` đọc price float từ DB nhưng đi qua `_build_intraday_bar_payloads` có guard nên self-heal (vẫn cần repair tick gốc). (2) `recompute_bar_payloads_from_ticks` chọn `dnse_only` khi có dnse rows (:52) — sau repair giữ source, không đổi.

## 2. Thiết kế code tối thiểu (P0, vá tại điểm lệch đầu tiên + defence-in-depth)

### 2.1 Helper chuẩn hoá dùng chung (một nơi, tái dùng)
- **File mới:** `packages/core/backend/src/market_data/price_scale.py`
- **Hàm:**
  - `normalize_thousand_vnd_price(price, ref_close) -> tuple[normalized, bool]`
    - Ngữ nghĩa guard (giống hệt AUD-01 hiện hữu): `ref = _to_float(ref_close)`; nếu `ref is None` → `(price, False)`. Nếu `ref >= 5000` và `0 < p < 1000` và `(ref / p) >= 100` (p là giá dương đã parse) → `(price * 1000 cùng kiểu, True)`. Ngược lại `(price, False)`.
    - Giữ kiểu đầu vào: `Decimal` → nhân `Decimal('1000')`; `float/int` → `float(p*1000)`; `str` → parse float, nhân, trả string số ổn định.
  - `normalize_price_str(price_str, ref_close) -> str | None` (mỏng, cho bridge): parse→normalize→trả string; `None`/rỗng giữ nguyên.
  - `resolve_ref_close_for_symbol_date(symbol, trade_date) -> float | None` (`trade_date` là `datetime.date` hoặc `YYYY-MM-DD` str): `DailyPrice.objects.filter(symbol=symbol_upper, date__lte=trade_date).order_by('-date').first()` rồi `effective_close(dp)` → float hoặc None; nuốt exception → None. (đúng pattern đang lặp ở `vnbroker_adapter.py:1720-1730` và `tasks.py:405-424`).
- **Không đổi semantics:** ngưỡng `ref>=5000`, `0<price<1000`, `ratio>=100` y hệt guard hiện có (3 vị trí). Không mở rộng sang mã <5000đ.

### 2.2 Áp dụng (defence-in-depth, vá mọi đường ghi)
- **(i) `dnse_ws_stream.py` — `_build_tick_row_from_stream` (điểm lệch đầu tiên WS/REST-stream→DB):**
  - Thêm tham số tuỳ chọn `ref_close: float | None = None` (default None, tương thích). Sau khi lấy `price = fields.get('price')` (:588) và **TRƯỚC khi build dedup key/rest key/seq** (:600-613): `price = normalize_price_str(price, ref_close)` → giá ghi DB và giá đưa vào dedup key đều đã chuẩn hoá. (B5: normalize phải xảy ra trước build key; bridge rewrite seq :743-750 đọc `row['price']` đã normalize nên giữ nguyên logic seq.)
  - **Cache ref trong tiến trình bridge:** module-level `_REF_CLOSE_CACHE: dict[tuple[str,str], tuple[float|None,float]] = {}` (key `(symbol, trade_date_ict_iso)` → `(ref, monotonic_ts)`). Hàm `_get_ref_close_cached(symbol, ts_utc) -> float|None`: đổi `ts` sang ngày ICT (`ts.astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).date().isoformat()`; fallback UTC date nếu lỗi tz), tra cache; miss hoặc `monotonic()-cached_mono > 300` (TTL 300s) → resolve `resolve_ref_close_for_symbol_date(symbol, trade_date_ict)` và lưu. **Cơ chế:** key tách theo ngày nên tự xoay ngày; TTL 300s bắt kịp DailyPrice cập nhật trong phiên. Thêm `_clear_ref_close_cache()` cho test. (Không query DB trong hot writer; chỉ bridge thread.) **B4:** sau repair/DailyPrice adj_close đổi, phải invalidate cache (restart bridge process hoặc gọi clear) — ghi trong OPS-2.
  - `bridge_consume_once`: với mỗi entry, parse ts để lấy ref (`_get_ref_close_cached(symbol, ts)`) và truyền `ref_close` vào `_build_tick_row_from_stream`. Cache-hit O(1); batch ≤200. Giữ nguyên logic fence/seq/rest-dedup.
- **(ii) `vnbroker_adapter.py` — `_normalize_intraday_trade_rows`:**
  - Đổi chữ ký: `_normalize_intraday_trade_rows(frame, symbol_upper, *, ref_close: float | None = None) -> list[dict[str, Any]]`.
  - Resolve ref 1 lần nếu `ref_close is None`: lấy ngày lớn nhất từ frame (từ cột time đã sort, convert sang date) → `resolve_ref_close_for_symbol_date(symbol_upper, max_date)`.
  - Trong vòng lặp, sau khi có `price` float (:253): `price, _ = normalize_thousand_vnd_price(price, ref_close)` trước khi append.
  - `fetch_intraday_tape` (:1522) giữ nguyên call (tự resolve) — không đổi hành vi ngoài.
- **(iii) `data_ingest/intraday_bar_recompute.py` — `recompute_bar_payloads_from_ticks`:**
  - Đổi chữ ký thêm `ref_close: float | None = None` (keyword-only, default None, tương thích ngược).
  - Sau khi `price = Decimal(str(row['price']))` (:58): nếu `ref_close is not None` thì normalize (Decimal) qua helper; nếu None → giữ nguyên. Cập nhật docstring.
- **(iv) `data_ingest/tasks.py` — warm path truyền ref cho recompute (B3):**
  - Tại block :611-630, resolve ref 1 lần cho symbol + **ngày ICT của `max(bucket_starts).astimezone(Asia/Ho_Chi_Minh).date()`** (không dùng min/range_start) — nhất quán với `_build_intraday_bar_payloads` (`tasks.py:408-418` dùng max trade date). Dùng `resolve_ref_close_for_symbol_date(symbol, max_bucket_date_ict)`; truyền `ref_close=ref_close` vào `recompute_bar_payloads_from_ticks(...)`.
- **(v) `_synthesize_bars_from_db_ticks` — GIỮ NGUYÊN.** Lý do: gọi `_build_intraday_bar_payloads` (:3333) vốn tự resolve ref (max date trong trades, `date__lte`, `effective_close`) và áp guard (:429-430). Chỉ override source sau đó.

### 2.3 Liệt kê mọi đường ghi IntradayTick / IntradayBar (grep thực tế) và trạng thái

| # | Đường ghi | File:line | Trạng thái sau fix |
|---|---|---|---|
| T1 | Bridge stream→DB `IntradayTick.objects.bulk_create` | `dnse_ws_stream.py:626-647` (rows từ `_build_tick_row_from_stream` :579-623) | **SỬA (i)** — normalize trước build key/seq + cache ref theo (symbol,date ICT) TTL 300s. |
| T2 | Warm realtime `IntradayTick` + `bulk_create` | `data_ingest/tasks.py:580-593` (từ `_normalize_intraday_trade_row` :356-383, có guard :368-370) | **ĐÃ AN TOÀN**. |
| T3 | Backfill system `IntradayTick` bulk_create | `data_ingest/tasks.py:2825-2845` (ticks từ `fetch_intraday_tape_history` có guard :1754-1775) | **ĐÃ AN TOÀN**. |
| T4 | Backfill user `IntradayTick` bulk_create | `data_ingest/tasks.py:2965-3005` (ticks từ `fetch_intraday_tape_history`) | **ĐÃ AN TOÀN**. |
| B1 | Warm bar recompute `IntradayBar` bulk_create | `data_ingest/tasks.py:644-660` dùng `recompute_bar_payloads_from_ticks` (:623-630) **không guard** | **SỬA (iii)(iv)** — thêm `ref_close` optional + warm truyền ref (max bucket date ICT). |
| B2 | Synthesize bar `IntradayBar` bulk_create | `data_ingest/tasks.py:3365-3379` dùng `_build_intraday_bar_payloads` (có guard :429-430) | **ĐÃ AN TOÀN**. |
| B3 | `_build_intraday_bar_payloads` (tự có guard) | `data_ingest/tasks.py:401-454` | **ĐÃ AN TOÀN**. |
| S1 | `fetch_intraday_tape` publish stream (không ghi DB) | `vnbroker_adapter.py:1521-1533` → `_normalize_intraday_trade_rows` (chưa guard) → `_publish_intraday_stream` | **SỬA (ii)** để stream mang giá đúng (defence-in-depth). |
| S2 | WS writer `_build_stream_fields` (ghi Redis stream, không DB) | `dnse_ws_stream.py:881-910` | **KHÔNG SỬA** (hot path). Giá thô trên stream được bridge (i) chuẩn hoá trước khi vào DB. |
| S3 | Depth chart (Redis hash) | `dnse_ws_stream.py:912-936` | **KHÔNG ĐỤNG** (quy ước thang riêng). |

Không có đường ghi IntradayTick/IntradayBar nào khác ngoài các điểm trên (grep toàn `packages/core/backend/src`, loại tests/migrations).

## 3. Test plan (RED → GREEN)

**File mới:** `packages/core/backend/src/market_data/tests/test_price_scale_guard_1227.py`

### 3.1 Các ca bắt buộc (map P1-P4)
- `test_normalize_helper_vic_thousand_vnd` (P1/P4): `normalize_thousand_vnd_price(237, 239100)` → (237000, True) (float); `normalize_thousand_vnd_price(Decimal('237'), Decimal('239100'))` → (Decimal('237000'), True). Giữ nguyên: `(239100,239100)` ratio 1; `(237,None)`; `(237,4000)` ref<5000. Vùng bẩn đúng spec (0<price<1000, ref>=5000, ratio>=100) phải normalize.
- `test_bridge_build_tick_row_normalizes_thousand_vnd` (T1): fields `{'price':'237','volume':'100','side':'buy','timestamp':'2026-12-24T03:00:00+00:00','source':'rest_dnse','match_type':''}`; gọi `_build_tick_row_from_stream('VIC','1-0',fields, ref_close=239100)` → `row['price']` đã scale (237000 dạng tương đương), `row['dedup_key']` tính trên giá đã chuẩn hoá (khác key tính từ 237). Mutation: ref_close=None / bỏ guard → price vẫn 237 (RED).
- `test_bridge_build_tick_row_keeps_correct_price` (P4): price `'239100'`, ref 239100 → giữ nguyên; price `'237'`, ref None → giữ nguyên.
- `test_adapter_normalize_rows_scales_thousand_vnd` (S1/T): DataFrame 1 dòng `time='2026-12-24 10:00:00+07:00', price=237, volume=100, side='mua'`; patch `market_data.price_scale.resolve_ref_close_for_symbol_date` (hoặc điểm dùng) trả 239100.0 → row price == 237000.0.
- `test_adapter_normalize_rows_keeps_vnd` (P4): price 239100 ref 239100 → 239100.0.
- `test_recompute_bar_payloads_from_ticks_with_ref_close` (B1): tick rows `{'timestamp': aware_dt, 'price': 237, 'volume': 10, 'source':'dnse_system'}`, `ref_close=239100`, affected_keys chứa bucket → bar open/high/low/close == Decimal('237000'). `ref_close=None` → == Decimal('237') (hành vi cũ, tương thích).
- `test_recompute_does_not_double_normalize` (P4): tick giá 239100 ref_close 239100 → 239100.
- `test_warm_intraday_universe_passes_ref_close_to_recompute` (integration seam, T-04 warm path; bắt buộc): test task-level trên DB test. Setup: tạo `DailyPrice(symbol='VIC', date=D, raw_close=239100, adj_close=239100, ...)` (hoặc patch `effective_close`/`resolve_ref_close_for_symbol_date` trả 239100). Patch `vnbroker_adapter.fetch_intraday_tape`/đường fetch warm để trả trade normalized có giá 237 (thang nghìn) hoặc đi qua luồng warm tạo tick 237 trong DB; patch/spy `data_ingest.intraday_bar_recompute.recompute_bar_payloads_from_ticks` (wrap để vẫn chạy thật). Gọi hàm warm path (block `tasks.py:~611-660` qua `warm_intraday_universe` hoặc hàm bao tương đương) cho symbol VIC với affected bucket chứa tick đó. Assert: (a) `recompute_bar_payloads_from_ticks` được gọi với `ref_close` khác None (==239100.0). (b) `IntradayBar` kết quả cho bucket có open/high/low/close == 237000 (thang VND), không phải 237. Unit test thuần recompute ở case trên giữ nguyên.

### 3.2 Mutation / planted-bug (evidence-verify)
- Coder chứng minh RED bằng cách tạm vô hiệu guard (comment nhánh normalize hoặc bỏ truyền ref) chạy test đích → FAIL, rồi khôi phục → GREEN. Ghi log tóm tắt trong `docs/evidence/price-scale-fix-1227/gates.md`. Mỗi ca chính là planted-bug target tự thân (assert giá đúng). Bắt buộc có ít nhất 1 test integration seam warm-path (khóa việc truyền ref_close từ `tasks.py` vào `recompute_bar_payloads_from_ticks`) ngoài unit test recompute thuần.

### 3.3 Lệnh chạy test (VPS staging, theo quy ước repo/ledger)

Chuẩn bị (SSH `-o BatchMode=yes -i $HOME/.ssh/id_ed25519 root@14.225.255.47`):
```bash
# sync src lên VPS (chỉ src backend)
rsync -az --delete packages/core/backend/src/ root@14.225.255.47:/tmp/price1000_src/
# tạo DB tạm
ssh -o BatchMode=yes -i $HOME/.ssh/id_ed25519 root@14.225.255.47 "docker exec vninvest-postgres psql -U vninvest -c 'CREATE DATABASE vninvest_test_price1000;'"
```
Chạy (image `:cutover`, mount src, DB tạm):
```bash
ssh -o BatchMode=yes -i $HOME/.ssh/id_ed25519 root@14.225.255.47 "docker run --rm --name price1000-test --network vninvest-staging_vninvest_network -v /tmp/price1000_src:/app/src -e DJANGO_SETTINGS_MODULE=config.settings -e DATABASE_URL=postgres://vninvest:vninvest@vninvest-postgres:5432/vninvest_test_price1000 -e REDIS_URL=redis://vninvest-redis:6379/15 --entrypoint python vninvest-core-api:cutover /app/src/manage.py test --noinput -v 2 market_data.tests.test_price_scale_guard_1227 market_data.tests.test_dnse_ws_stream_runtime data_ingest.tests.test_auction_isolation"
```
(Điều chỉnh `DATABASE_URL/REDIS_URL` theo secret staging thực tế nếu khác; coder đọc `.env`/compose staging trên VPS để lấy đúng DSN — không hardcode secret vào repo.)
Teardown bắt buộc:
```bash
ssh -o BatchMode=yes -i $HOME/.ssh/id_ed25519 root@14.225.255.47 "docker exec vninvest-postgres psql -U vninvest -c 'DROP DATABASE IF EXISTS vninvest_test_price1000 WITH (FORCE); DROP DATABASE IF EXISTS test_vninvest_test_price1000 WITH (FORCE);'"
```
Suite liên quan thêm (chạy nếu tồn tại): `data_ingest.tests.test_intraday_bar_no_partial_overwrite` (grep tên thật trước khi chạy). Ghi exit code từng lệnh vào gates.

## 4. Sửa dữ liệu (coordinator ops, SAU deploy code + verify) — KHÔNG chạy trong slice code này

### 4.1 So sánh phương án

| Tiêu chí | (A) Chuẩn hoá tại chỗ ×1000 + tính lại dedup_key REST + khử trùng theo key-collision | (B) Xoá tick thang nghìn + refill backfill guarded |
|---|---|---|
| Độ phủ | Giữ nguyên mọi tick thật đã thu (kể cả WS realtime `dnse_ws` chỉ có lúc stream). | Phụ thuộc backfill DNSE trả đủ tape 21-25/12; tick WS realtime (146k `dnse_ws` 24/12) **không refill được** từ backfill REST → mất dữ liệu. |
| Rủi ro dedup | Phải tính lại `dedup_key` cho REST (key hash có price) rồi khử trùng; `ws:` key không đổi. Va chạm key xử lý theo dedup_key mới (deterministic). Không xoá same-tuple tick hợp lệ có key khác. | Tránh rủi ro sửa key nhưng tạo rủi ro mất tape. |
| Độ phức tạp | SQL/script có kiểm soát, chạy batch, dry-run đếm được. | Nhiều job backfill, phụ thuộc rate limit/provider, không deterministic. |
| Rollback | Backup bảng → restore. | Xoá rồi backfill thiếu thì khó phục hồi. |
| Quy mô ~872k tick / ~700 symbol-days | Chạy theo batch (day,symbol). | Lớn, không ổn định. |

**Chọn (A) là phương án chính.** Lý do: (1) giữ được tick WS realtime `dnse_ws` (146k tick 24/12, 30 mã) vốn không refill được bằng backfill REST — (B) làm mất độ phủ tape; (2) phạm vi xác định deterministic bằng truy vấn verify §1 (LATERAL + effective_close); (3) rủi ro dedup kiểm soát được vì chỉ REST key phụ thuộc giá (`rest:` hash gồm price) còn `ws:` key = `ws:{symbol}:{entry_id}` không đổi, và ta tính lại key + khử trùng CHỈ theo va chạm dedup_key (không xoá mù theo tuple nội dung). **Dự phòng (B) cục bộ:** với (symbol,date) sau (A) vẫn bất thường/không có ref hoặc còn bẩn vượt ngưỡng, xoá tick sai còn lại của (symbol,date) đó và chạy lại backfill guarded (chỉ ngày có backfill phủ). Không dùng (B) toàn cục.

### 4.2 Thứ tự bắt buộc (ops)
1. **Chặn nguồn bẩn trước:** dừng backfill/ingest intraday mới + scale/tạm dừng worker bridge/stream-ingest tới khi code fix deploy staging. Xác nhận bằng `celery inspect active/reserved` + không có tick mới lệch (probe). Đảm bảo không còn tiến trình/consumer bridge cũ chạy song song trước khi bật bridge mới (tránh bridge cũ ghi tiếp giá thô).
2. **Deploy code fix (PR merge → staging)**, verify bằng test xanh (§3) + probe 1 symbol (VIC) không sinh tick thang nghìn mới. **Redis stream backlog sau deploy:** entry cũ còn lại trong stream vẫn mang giá thô, nhưng bridge mới sẽ normalize khi consume (T1, `dnse_ws_stream.py:_build_tick_row_from_stream`) nên tự lành; **không** cần flush stream. Xác nhận không còn consumer bridge cũ chạy song song (OPS-1). Bước kiểm tra bắt buộc: `XINFO GROUPS vninvest:ticks:<symbol>` / `XPENDING` cho group bridge cho thấy consumer cũ không còn pending/active sau drain; lag giảm về 0; không có tiến trình bridge cũ (`ps`/`celery inspect`). **B4:** invalidate cache ref của bridge sau deploy/repair (restart process bridge hoặc gọi `_clear_ref_close_cache()` trong tiến trình mới; cache module-level, TTL 300s).
3. **Sửa dữ liệu (A) — chỉ sau bước 2 xanh (B1: sequencing an toàn với UniqueConstraint `dedup_key` khi <> ''):**
   - **Backup:** `pg_dump` bảng `market_data_intradaytick`, `market_data_intradaybar` (hoặc `CREATE TABLE ..._bak_20261227 AS TABLE ...` theo batch ngày). Ghi rowcount/size.
   - **Dry-run đếm (trước mọi UPDATE):** chạy truy vấn verify §1 (a)(b) lưu danh sách (symbol, day, source, cnt) sẽ bị sửa → evidence. Đồng thời tính trước trong dry-run các nhóm sẽ va chạm `dedup_key` mới (simulate: giá mới + key mới) để biết bản nào sẽ bị gộp; ghi log dự kiến.
   - **Chuẩn hoá tick (batch, chia nhỏ theo ngày+symbol; tránh shared-memory PG):** `SET max_parallel_workers_per_gather=0; SET work_mem='64MB';` cho session. Với mỗi ngày d 2026-12-21..2026-12-25 (và ngày lệch khác thấy ở dry-run): chọn ứng viên `t.price>0 AND t.price<1000` join ref = `effective_close` (`COALESCE(dp.adj_close,dp.raw_close)`) của DailyPrice `date<=d` mới nhất cho symbol (`LATERAL`/subquery), điều kiện `ref>=5000 AND (ref/t.price)>=100`. Xử lý theo **transaction nhỏ từng batch (20-50 symbol/lần)**, mỗi batch theo thứ tự an toàn:
     1. **Xác định tập đích (dry-run trong batch):** tính `new_price = price*1000` và `new_dedup_key` (chỉ REST) cho các row ứng viên.
     2. **Gộp va chạm key TRƯỚC khi ghi key mới (tránh IntegrityError):** trong tập row sẽ đổi giá/key, nếu `new_dedup_key` đụng một row khác còn sống (kể cả row không đổi giá nhưng đã có key đó) hoặc đụng nhau trong batch → giữ 1 row theo ưu tiên nguồn `dnse_system > vnbroker_intraday > rest_vci > rest_dnse > rest > dnse_ws`, tie-break `id` nhỏ nhất; đánh dấu row thừa để xoá. **Chỉ** gộp khi va chạm `dedup_key` (đã chứng minh). Không xoá same-tuple có key khác.
     3. **Áp dụng:** xoá row thừa đã đánh dấu; với row còn lại cần đổi giá: đặt `dedup_key=''` (blank) tạm thời → `UPDATE price = price*1000` → recompute và ghi `dedup_key` mới. (Blank trước vì UniqueConstraint loại trừ `dedup_key<>''`, tránh đụng constraint giữa chừng.) Commit batch; nếu IntegrityError → rollback batch, ghi log, dừng để điều tra (không tiếp tục mù).
   - **Cách tính lại `dedup_key` REST (chỉ row `dedup_key LIKE 'rest:%'` trong tập đã sửa):** **bắt buộc** dùng management command Python (chạy 1 lần) gọi đúng `market_data.tick_dedup.build_rest_dedup_key` (`tick_dedup.py:64-95`, digest sha256(`symbol|ts_iso_utc|norm_price|volume|side|match_type|source|seq_in_key`) prefix `rest:`). **Gán seq (tái hiện đúng semantics bridge, không nuốt same-tuple):** với mỗi nhóm (symbol, ngày ICT) đã sửa, load row REST cần tính lại key ORDER BY `id` ASC (thứ tự hiện có trong DB ≈ thứ tự ingest). Duyệt tuần tự và gán `seq_in_key` theo bộ đếm per-tuple `(symbol, timestamp_norm, norm_price_mới, volume, side, match_type, source)` bắt đầu 0 tăng dần — đúng như `bridge_consume_once` (`dnse_ws_stream.py:741-750`) dùng `rest_seen` per-batch và `build_rest_dedup_key(..., seq_in_key=seq)`. Không dùng ROW_NUMBER mù bỏ qua thứ tự id; không tái hiện hash bằng SQL tay. `bulk_update` chỉ cột `dedup_key` (hoặc qua pha blank→set như trên). Key `ws:` (`ws:{symbol}:{entry_id}`, không phụ thuộc giá) **giữ nguyên**.
   - **Khử trùng CHỈ theo va chạm `dedup_key` (đã nêu ở pha (2) trên, nhắc lại là ràng buộc cứng):** không xoá tick có cùng tuple nội dung (symbol,timestamp,price,volume,side,match_type,source) nhưng `dedup_key` khác nhau — có thể là lệnh lô lẻ cùng giây cùng tuple hợp lệ được bridge phân biệt bằng `seq_in_key` (đúng `dnse_ws_stream.py:741-750` / G-2). Nếu phát hiện trùng tuple nội dung nhưng khác key, chỉ ghi nhận metric, không xoá. Ghi log số dòng bị gộp theo từng (symbol,date,source) và tổng.
   - **Tính lại IntradayBar** cho (symbol,date) bị ảnh hưởng (21/12→nay): gọi `data_ingest.tasks._synthesize_bars_from_db_ticks(symbol, trade_date)` hoặc task `synthesize_intraday_bars_from_ticks` (`data_ingest.tasks.synthesize_intraday_bars_from_ticks`) tuần tự theo batch nhỏ.
   - **Materialize lại facts/whale 21-25/12:** chain `detect_and_store_global_whale_alerts.si(symbol, session_date)` → `materialize_session_facts.si(symbol, session_date)` (giống :2857-2862). Chỉ symbol-day đã sửa.
4. **Verify sau repair:** truy vấn verify §1 (a)(b) trả 0 dòng; spot-check VIC/VHM/FPT (không còn giá <1000 khi ref>=5000; bar 1H liên tục 1 thang; EMA/BB hợp lý); đếm tick xóa trùng nhỏ, có báo cáo; chụp chart staging.
5. **Rollback:** nếu verify fail → ngừng, restore từ backup (`pg_restore`/`INSERT SELECT`), không chạy backfill đè. Giữ backup >=7 ngày.

## 5. Task list cho coder (hy4, sau B3 PASS/AGREE)

| Task | File chạm | Given / When / Then | Lệnh verify |
|---|---|---|---|
| T-01 Thêm helper | `packages/core/backend/src/market_data/price_scale.py` (mới) | Given price=237 ref=239100 / When normalize / Then 237000 cùng kiểu; Given ref None hoặc ratio<100 / Then giữ nguyên | `manage.py test market_data.tests.test_price_scale_guard_1227` |
| T-02 Guard bridge | `packages/core/backend/src/market_data/dnse_ws_stream.py` (import helper, thêm cache ref `_REF_CLOSE_CACHE` + `_get_ref_close_cached` + `_clear_ref_close_cache`, sửa `_build_tick_row_from_stream` nhận `ref_close` và **normalize trước build key/seq** :600-613, sửa `bridge_consume_once` truyền ref) | Given row stream price '237' ref 239100 / When `_build_tick_row_from_stream` / Then row.price chuẩn hoá và dedup_key tính trên giá chuẩn hoá; Given ref None / Then hành vi cũ | test 1227 + `market_data.tests.test_dnse_ws_stream_runtime` |
| T-03 Guard adapter normalize | `packages/core/backend/src/market_data/vnbroker_adapter.py` (`_normalize_intraday_trade_rows` thêm ref resolve/guard; `fetch_intraday_tape` giữ nguyên call) | Given frame price 237 ref 239100 / When normalize / Then 237000.0; Given 239100 / Then giữ nguyên | test 1227 |
| T-04 Guard recompute + seam warm | `packages/core/backend/src/data_ingest/intraday_bar_recompute.py` (thêm `ref_close=None`) + `data_ingest/tasks.py` (warm path truyền ref_close, ref date = max(bucket_starts) theo ICT, block ~611-630) | Given tick DB price 237 ref 239100 / When recompute / Then OHLC 237000; Given ref None / Then như cũ; Given warm_intraday_universe xử lý tick 237 với ref 239100 / When warm path chạy / Then bar lưu ở thang VND và recompute nhận ref_close | test 1227 (gồm test warm-path seam) + `data_ingest.tests.test_auction_isolation` |
| T-05 Evidence + gates | `docs/evidence/price-scale-fix-1227/gates.md` (RED/GREEN/mutation/lệnh/exit) | Given tests chạy / When ghi gates / Then có exit code + log tóm tắt trung thực | n/a (doc) |

**Không chạm:** `vnbroker` package, `DailyPrice` model/migration, depth chart logic, widget, `_synthesize_bars_from_db_ticks` (giữ nguyên, có lý do), backfill task logic ngoài recompute call.

## 5.1 Task ops cho coordinator (sau merge+deploy)
- OPS-1: dừng backfill/ingest intraday mới tới khi code lên staging (scale/disable beat liên quan) — xác nhận bằng `celery inspect`/ps; đảm bảo không còn consumer bridge cũ.
- OPS-2: deploy code + chạy test §3 trên VPS (xanh) + probe 1 symbol; kiểm tra XINFO GROUPS/XPENDING + lag=0 + không process bridge cũ; invalidate cache ref bridge (restart process) sau deploy/repair.
- OPS-3: backup bảng tick/bar + dry-run đếm (lưu evidence) + dry-run va chạm key.
- OPS-4: chạy repair (A) bằng management command Python dùng đúng `build_rest_dedup_key`, sequencing an toàn §4.2 (blank→price→key, gộp chỉ va chạm dedup_key), batch theo ngày/symbol, `max_parallel_workers_per_gather=0`.
- OPS-5: recompute bars (`_synthesize_bars_from_db_ticks` / task) + materialize whale/facts 21-25/12.
- OPS-6: verify truy vấn §1 = 0 + spot-check VIC/VHM/FPT + chụp ảnh chart.
- OPS-7: bật lại ingest; theo dõi 1 phiên.

## 6. Rủi ro & giảm thiểu
- **Cache ref stale (bridge):** cache key gồm (symbol, ngày ICT) + TTL 300s; DailyPrice cùng ngày hiếm khi đổi intraday — chấp nhận; ngày mới tự sang key mới. Ref None → giữ nguyên. **B4:** sau repair hoặc khi DailyPrice adj_close đổi, invalidate cache (restart bridge / clear cache) để không giữ ref cũ.
- **Mã <5000đ:** guard yêu cầu `ref>=5000` nên không kích hoạt (đúng non-goal); mã giá thật <1000 nhưng ref nhỏ được bảo vệ bởi ref>=5000.
- **Dedup sau repair (B1/B2-iceman):** key REST thay đổi khi giá đổi → tính lại bằng đúng `build_rest_dedup_key` với seq per-tuple theo thứ tự `id` ASC (tái hiện `bridge_consume_once:741-750`); chỉ gộp va chạm `dedup_key` sau recompute trong transaction; **không** xoá same-tuple tick có dedup_key khác (lệnh lô lẻ hợp lệ). UniqueConstraint `dedup_key` (khi <> '') buộc sequencing blank→price→key.
- **Shared-memory PG khi join lớn:** chia batch theo ngày + symbol (20-50/lần), `SET max_parallel_workers_per_gather=0`, `work_mem` vừa phải, chạy tuần tự; không 1 UPDATE join toàn bảng.
- **Double-normalize:** guard chỉ nhân khi `0<price<1000` và `ref/price>=100` với `ref>=5000` → giá đã đúng (239100) hoặc đã nhân (237000) đều không thỏa.
- **Bridge chạy bản cũ lúc deploy:** dừng/roll deploy worker+bridge trước rồi bật lại sau deploy (OPS-1/2); xác nhận không consumer cũ song song.

## 7. Non-goals
- Không sửa vnbroker package / DNSE feed.
- Không sửa model/migration `DailyPrice`.
- Không sửa depth chart (quy ước thang riêng).
- Không sửa widget/chart renderer.
- Không mở rộng guard cho mã <5000đ.
- Không backfill lại toàn bộ lịch sử ngoài cửa sổ lệch (chỉ 21/12→nay; mở rộng nếu dry-run thấy ngày khác).

## 8. Rollback code
- Revert commit(s) slice trên `feat/price-scale-fix-1227` / PR; redeploy image trước đó. Không migration DB nên rollback code thuần.
- Dữ liệu: restore từ backup (§4.2). Không xoá backup trước khi verify ỔN >= 1 phiên.
