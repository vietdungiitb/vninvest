# PLAN — PRICE-SCALE-FIX-1227 (P0 sửa lệch thang giá x1000)

- Slice: PRICE-SCALE-FIX-1227 (P0). Branch: eat/price-scale-fix-1227. Worktree: D:\Mujoco Projects\wt\vninvest-price-scale-fix-1227. Claim agent: price-scale-fix-1227.
- Nguồn: docs/AUDIT_PRICE_SCALE_MISMATCH_2026-12-27.md (đọc toàn văn, 2026-12-27, VPS staging 14.225.255.47, image ninvest-core-api:cutover, repo @ dbf332d07).
- Planner: opencode-go/iceman-contributor-free (variant: none-available; dự trữ kích hoạt vì hy4+deepseek lỗi provider lúc dispatch thật). Coordinator: opencode-go/muse-ember-1.1#max. Coder (sau B3): opencode-go/beam-contributor#max. Auditors (dự kiến): opencode/mimo-v2.6-flash-free + slot thứ hai **chốt tại B3** (deepseek/hy4 lỗi provider từng vòng).

## EVIDENCE-START
1. **Baseline (đo thật, từ audit):** IntradayTick/IntradayBar chứa đồng thời 2 thang (VND đầy đủ và nghìn đồng) từ 2026-12-21. Tổng 21.745 bar lỗi / 58 mã (21/12-25/12, `rest`/`dnse_backfill`), ~872k tick thang nghìn / ~700 symbol-days (100-140+ mã/ngày, `rest`/`rest_dnse`/`dnse_ws`; `rest_vci` là ngoại lệ đúng thang VND đầy đủ — FPT 23/12). DailyPrice đúng thang. Lệnh tái hiện (audit §2, chạy read-only trên VPS staging, psql vào DB): (a) bar lệch: `SELECT date(datetime AT TIME ZONE 'Asia/Ho_Chi_Minh') d, timeframe, source, count(*), count(DISTINCT symbol) FROM market_data_intradaybar b JOIN market_data_dailyprice dp ON dp.symbol=b.symbol AND dp.date=date(b.datetime AT TIME ZONE 'Asia/Ho_Chi_Minh') WHERE dp.raw_close>=5000 AND b.close>0 AND b.close<1000 AND (dp.raw_close/b.close)>=100 AND date(b.datetime AT TIME ZONE 'Asia/Ho_Chi_Minh')>='2026-12-21' GROUP BY 1,2,3 ORDER BY 1,2;` (b) tick lệch: `SELECT date(t.timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh') d, t.source, count(*), count(DISTINCT t.symbol) FROM market_data_intradaytick t JOIN market_data_dailyprice dp ON dp.symbol=t.symbol AND dp.date=date(t.timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh') WHERE dp.raw_close>=5000 AND t.price>0 AND t.price<1000 AND (dp.raw_close/t.price)>=100 AND date(t.timestamp AT TIME ZONE 'Asia/Ho_Chi_Minh')>='2026-12-21' GROUP BY 1,2 ORDER BY 1,2;` (ref audit dùng `raw_close`; guard code dùng `effective_close` — tương đương trên mẫu VIC/VHM đã đối chiếu).
2. **Critical properties (không được hỏng):** (P1) Mọi giá tick/bar ghi mới vào DB phải ở thang VND đầy đủ khi có ref DailyPrice hợp lệ (không còn nhân-1000-lệch). (P2) Không làm hỏng đường đã-đúng: `dnse_system`/`vnbroker_intraday`/`rest_vci` đúng thang, depth chart (quy ước nghìn đồng riêng, không đụng), DailyPrice. (P3) Dữ liệu lịch sử 21-25/12 được sửa nhất quán (giá + dedup_key + bar tái tổng hợp + facts/whale materialize lại) và truy vấn audit §2 trả 0. (P4) Không double-normalize (giá đã đúng không bị ×1000). (P5) Idempotent/dedup không nuốt tick thật (seq per-batch giữ nguyên). Refusal: ref=None hoặc ref<5000 hoặc price>=1000 hoặc ratio<100 → giữ nguyên (không đoán).
3. **Vị trí gates:** `docs/evidence/price-scale-fix-1227/gates.md` (B6 coder điền) + commit plan này. Verify code bằng unit test chạy trên VPS staging (image `:cutover`, src mount, DB tạm, `DROP ... WITH (FORCE)`). Verify dữ liệu bằng truy vấn §2 (read-only) + mẫu VIC/VHM/FPT.

## 1. Đối chiếu code thật vs audit (điểm lệch/khớp)

| Điểm audit | Code thật (đọc tại worktree) | Kết luận |
|---|---|---|
| Bridge `_build_tick_row_from_stream` lấy `price` thẳng `:588`, ghi `:617`, không guard | Khớp: `dnse_ws_stream.py:579-623` lấy `price = fields.get('price')` (:588), không normalize, trả dict `price` nguyên (:617). Dedup REST rewrite xảy ra SAU ở `bridge_consume_once :742-752` (seq per-batch) — guard phải đặt trước khi build key. | Đúng, là điểm lệch đầu tiên path WS/REST-stream→DB. |
| `_normalize_intraday_trade_rows` giữ nguyên giá `:253` | Khớp: `vnbroker_adapter.py:230-260`, `price: float(row.get('price') or 0)` (:253) không guard. Được `fetch_intraday_tape` gọi (:1522) rồi publish stream (:1532-1533). | Đúng. |
| `fetch_intraday_tape_history` có guard | Khớp: `vnbroker_adapter.py:1719-1775` resolve `ref_close` 1 lần/symbol+date qua `effective_close` (:1720-1730), guard ×1000 (:1754-1755, :1774-1775). | Đã an toàn (belt hiện hữu). |
| `_normalize_intraday_trade_row` có guard | Khớp: `data_ingest/tasks.py:356-370` guard bằng `ref_close` (:368-370). | Đã an toàn. |
| `recompute_bar_payloads_from_ticks` không guard | Khớp: `intraday_bar_recompute.py:48-53` nhận `price` thẳng, không ref/guard. Ghi thẳng open/high/low/close. | Đúng, cần tham số `ref_close` tuỳ chọn. |
| `_build_intraday_bar_payloads` có guard | Khớp: `tasks.py:401-454` tự resolve ref (max date trong trades, `date__lte`, `effective_close`) và guard (:429-430). | Đã an toàn. |
| `_synthesize_bars_from_db_ticks` đi qua `_build_intraday_bar_payloads` | Khớp: `tasks.py:3333` gọi `_build_intraday_bar_payloads` rồi chỉ override source (:3335-3336). Nên bar synth đi qua guard. | Giữ nguyên (đúng như audit). |
| WS writer `_build_stream_fields` ghi giá thẳng | Khớp: `dnse_ws_stream.py:881-910`, `price = payload.get('matchPrice')...` (:889), `'price': str(price)` (:903). Không guard (hot path, không nên query DB). | Không sửa ở writer; chốt guard ở bridge + normalize để stream→DB sạch. |
| Backfill tick system/user | `tasks.py:2815-2865` và `2955-3005` build `IntradayTick` từ ticks do `fetch_intraday_tape_history` trả về (đã guard) → không tự normalize nhưng input đã sạch. | Đã an toàn nhờ history guard. |
| `tick_dedup` key phụ thuộc giá | Khớp: `build_rest_dedup_key`/`build_dedup_key` hash gồm `price` (`_norm_price`) (:65-95). seq per-batch tính theo base tuple có price (:743-750 bridge, `assign_dedup_keys`). | Repair đổi giá ⇒ PHẢI tính lại dedup_key REST. Key `ws:` là `ws:{symbol}:{entry_id}` (không phụ thuộc giá) — giữ nguyên. |

**Kết luận lệch so audit:** không có lệch làm đổi root cause. Bổ sung 2 điểm audit chưa nêu rõ: (1) `_synthesize_bars_from_db_ticks` đọc `price` từ DB dạng float (`float(row['price'])` :3316) — nếu tick DB đã bẩn thì bar bẩn; nhưng nó đi qua guard `_build_intraday_bar_payloads` nên self-heal khi ref resolve được (vẫn cần repair tick gốc). (2) `recompute_bar_payloads_from_ticks` chọn `dnse_only` khi có dnse rows (:52) — sau repair giá vẫn giữ source, logic chọn source không đổi.

## 2. Thiết kế code tối thiểu (P0, vá tại điểm lệch đầu tiên + defence-in-depth)

### 2.1 Helper chuẩn hoá dùng chung (một nơi, tái dùng)
- **File mới:** `packages/core/backend/src/market_data/price_scale.py`
- **Hàm:**
  - `normalize_thousand_vnd_price(price, ref_close) -> tuple[normalized, bool]`
    - Ngữ nghĩa guard (giống hệt AUD-01 hiện hữu): `ref = _to_float(ref_close)`; nếu `ref is None` → `(price, False)`. Nếu `ref >= 5000` và `0 < p < 1000` và `(ref / p) >= 100` (p là giá dương đã parse) → `(price * 1000 cùng kiểu, True)`. Ngược lại `(price, False)`.
    - Giữ kiểu đầu vào: `Decimal` → nhân `Decimal('1000')`; `float/int` → `float(p*1000)`; `str` → parse float, nhân, trả `str(int(...) )` hay `str(normalized)` (coder chọn biểu diễn ổn định, nhưng phải giữ ý nghĩa số; ưu tiên trả string của số nguyên VND như input vốn là string). Dùng được bởi cả 3 đường.
  - `normalize_price_str(price_str, ref_close) -> str | None` (mỏng, cho bridge): parse→normalize→trả string; `None`/rỗng giữ nguyên.
  - `resolve_ref_close_for_symbol_date(symbol, trade_date) -> float | None` (`trade_date` là `datetime.date` hoặc `YYYY-MM-DD` str): `DailyPrice.objects.filter(symbol=symbol_upper, date__lte=trade_date).order_by('-date').first()` rồi `effective_close(dp)` → float hoặc None; nuốt exception → None. (đúng pattern đang lặp ở `vnbroker_adapter.py:1720-1730` và `tasks.py:405-424`).
- **Không đổi semantics:** ngưỡng `ref>=5000`, `0<price<1000`, `ratio>=100` y hệt guard hiện có (3 vị trí). Không mở rộng sang mã <5000đ.

### 2.2 Áp dụng (defence-in-depth, vá mọi đường ghi)
- **(i) `dnse_ws_stream.py` — `_build_tick_row_from_stream` (điểm lệch đầu tiên WS/REST-stream→DB):**
  - Thêm tham số tuỳ chọn `ref_close: float | None = None` (default None, tương thích). Sau khi lấy `price = fields.get('price')` (:588) và trước khi build dedup/return: `price = normalize_price_str(price, ref_close)` → giá ghi DB và giá đưa vào dedup key đều đã chuẩn hoá.
  - **Cache ref trong tiến trình bridge:** module-level `_REF_CLOSE_CACHE: dict[tuple[str,str], tuple[float|None,float]] = {}` (key `(symbol, trade_date_ict_iso)` → `(ref, monotonic_ts)`). Hàm `_get_ref_close_cached(symbol, ts_utc) -> float|None`: đổi `ts` sang ngày ICT (`ts.astimezone(ZoneInfo('Asia/Ho_Chi_Minh')).date().isoformat()`; fallback UTC date nếu lỗi tz), tra cache; miss hoặc `monotonic()-cached_mono > 300` (TTL 300s) → resolve `resolve_ref_close_for_symbol_date(symbol, trade_date_ict)` và lưu. **Cơ chế:** key đã tách theo ngày nên tự xoay ngày; TTL 300s bắt kịp DailyPrice cập nhật trong phiên. Thêm `_clear_ref_close_cache()` cho test. (Không query DB trong hot writer; chỉ bridge thread).
  - `bridge_consume_once`: với mỗi entry, parse ts để lấy ref (`_get_ref_close_cached(symbol, ts)`) và truyền `ref_close` vào `_build_tick_row_from_stream`. Ref lookup cache-hit O(1); tối ưu per-batch không bắt buộc (batch ≤200). Giữ nguyên logic fence/seq/rest-dedup.
  - Lưu ý thứ tự: normalize giá TRƯỚC khi build rest key trong `_build_tick_row_from_stream` và TRƯỚC khi bridge rewrite seq (:742-750 dùng `row['price']` đã normalize) — nên chỉ cần guard ở builder, phần seq giữ nguyên.
- **(ii) `vnbroker_adapter.py` — `_normalize_intraday_trade_rows`:**
  - Đổi chữ ký: `_normalize_intraday_trade_rows(frame, symbol_upper, *, ref_close: float | None = None) -> list[dict[str, Any]]`.
  - Resolve ref 1 lần nếu `ref_close is None`: lấy ngày lớn nhất từ frame (từ cột time đã sort, convert sang date ICT/local nhất quán) → `resolve_ref_close_for_symbol_date(symbol_upper, max_date)`.
  - Trong vòng lặp, sau khi có `price` float (:253): `price, _ = normalize_thousand_vnd_price(price, ref_close)` trước khi append.
  - `fetch_intraday_tape` (:1522) giữ nguyên call (tự resolve) — không đổi hành vi ngoài.
- **(iii) `data_ingest/intraday_bar_recompute.py` — `recompute_bar_payloads_from_ticks`:**
  - Đổi chữ ký thêm `ref_close: float | None = None` (keyword-only, default None, tương thích ngược).
  - Sau khi `price = Decimal(str(row['price']))` (:58): nếu `ref_close is not None` thì normalize (Decimal) qua helper; nếu None → giữ nguyên. Cập nhật docstring.
- **(iv) `data_ingest/tasks.py` — warm path truyền ref cho recompute:**
  - Tại block :611-630, resolve ref 1 lần cho symbol + ngày (`max(bucket_start.date())` hoặc `range_start` ngày ICT) bằng `resolve_ref_close_for_symbol_date(...)`; truyền `ref_close=ref_close` vào `recompute_bar_payloads_from_ticks(...)`.
- **(v) `_synthesize_bars_from_db_ticks` — GIỮ NGUYÊN.** Lý do: gọi `_build_intraday_bar_payloads` (:3333) vốn tự resolve ref (max date trong trades, `date__lte`, `effective_close`) và áp guard (:429-430). Chỉ override source sau đó. Giữ nguyên tránh diff thừa; sau repair tick DB, synth cho bar đúng.

### 2.3 Liệt kê mọi đường ghi IntradayTick / IntradayBar (grep thực tế) và trạng thái

| # | Đường ghi | File:line | Trạng thái sau fix |
|---|---|---|---|
| T1 | Bridge stream→DB `IntradayTick.objects.bulk_create` | `dnse_ws_stream.py:626-647` (rows từ `_build_tick_row_from_stream` :579-623) | **SỬA (i)** — normalize tại builder + cache ref theo (symbol,date ICT) TTL 300s. |
| T2 | Warm realtime `IntradayTick` + `bulk_create` | `data_ingest/tasks.py:580-593` (từ `_normalize_intraday_trade_row` :356-383, có guard :368-370) | **ĐÃ AN TOÀN** (guard hiện hữu). |
| T3 | Backfill system `IntradayTick` bulk_create | `data_ingest/tasks.py:2825-2845` (ticks từ `fetch_intraday_tape_history` có guard :1754-1775) | **ĐÃ AN TOÀN**. |
| T4 | Backfill user `IntradayTick` bulk_create | `data_ingest/tasks.py:2965-2985` (ticks từ `fetch_intraday_tape_history`) | **ĐÃ AN TOÀN**. |
| B1 | Warm bar recompute `IntradayBar` bulk_create | `data_ingest/tasks.py:644-660` dùng `recompute_bar_payloads_from_ticks` (:623-630) **không guard** | **SỬA (iii)(iv)** — thêm `ref_close` optional + warm truyền ref. |
| B2 | Synthesize bar `IntradayBar` bulk_create | `data_ingest/tasks.py:3365-3379` dùng `_build_intraday_bar_payloads` (có guard :429-430) | **ĐÃ AN TOÀN**. |
| B3 | `_build_intraday_bar_payloads` (tự có guard) | `data_ingest/tasks.py:401-454` | **ĐÃ AN TOÀN** (giữ nguyên). |
| S1 | `fetch_intraday_tape` publish stream (không ghi DB) | `vnbroker_adapter.py:1521-1533` → `_normalize_intraday_trade_rows` (chưa guard) → `_publish_intraday_stream` | **SỬA (ii)** để stream mang giá đúng (defence-in-depth). |
| S2 | WS writer `_build_stream_fields` (ghi Redis stream, không DB) | `dnse_ws_stream.py:881-910` | **KHÔNG SỬA** (hot path, không DB). Giá thô trên stream được bridge (i) chuẩn hoá trước khi vào DB. |
| S3 | Depth chart (Redis hash) | `dnse_ws_stream.py:912-936` | **KHÔNG ĐỤNG** (quy ước thang riêng). |

Không có đường ghi IntradayTick/IntradayBar nào khác ngoài các điểm trên (grep toàn `packages/core/backend/src`, loại tests/migrations).

## 3. Test plan (RED → GREEN)

**File mới:** `packages/core/backend/src/market_data/tests/test_price_scale_guard_1227.py`

### 3.1 Các ca bắt buộc (map P1-P4)
- `test_normalize_helper_vic_thousand_vnd` (P1/P4): `normalize_thousand_vnd_price(237, 239100)` → (237000, True) (float); `normalize_thousand_vnd_price(Decimal('237'), Decimal('239100'))` → (Decimal('237000'), True). Giữ nguyên: `(239100,239100)` ratio 1; `(237,None)`; `(237,4000)` ref<5000; `(999,239100)` nhưng ratio 239<100? (999*100? 239100/999~239.34>=100 và 999<1000 => sẽ nhân — đây là vùng bẩn đúng spec; thêm case rõ ràng). Case mã thang nghìn đúng spec: `0 < price < 1000` + `ref>=5000` + `ratio>=100` => normalize.
- `test_bridge_build_tick_row_normalizes_thousand_vnd` (T1): fields `{'price':'237','volume':'100','side':'buy','timestamp':'2026-12-24T03:00:00+00:00','source':'rest_dnse','match_type':''}`; gọi `_build_tick_row_from_stream('VIC','1-0',fields, ref_close=239100)` → `row['price']` đã scale (237000 dạng string/number tương đương), `row['dedup_key']` chứa giá đã chuẩn hoá (so với key tính từ 237 khác). Mutation: ref_close=None / bỏ guard → price vẫn 237 (RED).
- `test_bridge_build_tick_row_keeps_correct_price` (P4): price `'239100'`, ref 239100 → giữ nguyên; price `'237'`, ref None → giữ nguyên.
- `test_adapter_normalize_rows_scales_thousand_vnd` (S1/T): DataFrame 1 dòng `time='2026-12-24 10:00:00+07:00', price=237, volume=100, side='mua'|'buy'`; patch `market_data.price_scale.resolve_ref_close_for_symbol_date` (hoặc patch tại điểm dùng) trả 239100.0 → row price == 237000.0.
- `test_adapter_normalize_rows_keeps_vnd` (P4): price 239100 ref 239100 → 239100.0.
- `test_recompute_bar_payloads_from_ticks_with_ref_close` (B1): tick rows `{'timestamp': aware_dt, 'price': 237, 'volume': 10, 'source':'dnse_system'}`, `ref_close=239100`, affected_keys chứa bucket → bar open/high/low/close == Decimal('237000'). `ref_close=None` → == Decimal('237') (hành vi cũ, tương thích).
- `test_recompute_does_not_double_normalize` (P4): tick giá 239100 ref_close 239100 → 239100.

### 3.2 Mutation / planted-bug (evidence-verify)
- Coder chứng minh RED bằng cách tạm vô hiệu guard (comment nhánh normalize hoặc bỏ truyền ref) chạy test đích → FAIL, rồi khôi phục → GREEN. Ghi log tóm tắt trong `docs/evidence/price-scale-fix-1227/gates.md`. Mỗi ca chính là planted-bug target tự thân (assert giá đúng).

### 3.3 Lệnh chạy test (VPS staging, theo quy ước repo/ledger)

Chuẩn bị (SSH `-o BatchMode=yes -i $HOME/.ssh/id_ed25519 root@14.225.255.47`):
```bash
# sync src lên VPS (chỉ src backend)
rsync -az --delete packages/core/backend/src/ root@14.225.255.47:/tmp/price1000_src/
# tạo DB tạm
ssh -o BatchMode=yes -i $HOME/.ssh/id_ed25519 root@14.225.255.47 "docker exec vninvest-postgres psql -U vninvest -c 'CREATE DATABASE vninvest_test_price1000;'"
```
Chạy (image `:cutover`, mount src, DB tạm; dùng env DB/Redis của staging network):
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

| Tiêu chí | (A) Chuẩn hoá tại chỗ ×1000 + tính lại dedup_key REST + khử trùng | (B) Xoá tick thang nghìn + refill backfill guarded |
|---|---|---|
| Độ phủ | Giữ nguyên mọi tick thật đã thu (kể cả WS realtime `dnse_ws` chỉ có lúc stream). | Phụ thuộc backfill DNSE trả đủ tape 21-25/12; tick WS realtime (146k `dnse_ws` 24/12) **không refill được** từ backfill REST → mất dữ liệu. |
| Rủi ro dedup | Phải tính lại `dedup_key` cho REST (key hash có price) rồi khử trùng; `ws:` key không đổi. Có thể tạo trùng REST↔WS khác prefix (hiếm) → xử lý bằng ưu tiên nguồn + khử trùng tuple. | Tránh rủi ro sửa key nhưng tạo rủi ro mất tape. |
| Độ phức tạp | SQL/script có kiểm soát, chạy batch, dry-run đếm được. | Nhiều job backfill, phụ thuộc rate limit/provider, không deterministic. |
| Rollback | Backup bảng → restore. | Xoá rồi backfill thiếu thì khó phục hồi. |
| Quy mô ~872k tick / ~700 symbol-days | Chạy theo batch (day,symbol). | Lớn, không ổn định. |

**Chọn (A) là phương án chính.** Lý do: (1) giữ được tick WS realtime `dnse_ws` (146k ngày 24/12, 30 mã) vốn không refill được bằng backfill REST — (B) làm mất độ phủ tape; (2) phạm vi xác định deterministic bằng truy vấn §2 (join DailyPrice ref) và sửa tại chỗ; (3) rủi ro dedup kiểm soát được vì chỉ REST key phụ thuộc giá (`rest:` hash gồm price) còn `ws:` key = `ws:{symbol}:{entry_id}` không đổi, và ta tính lại key + khử trùng theo ưu tiên nguồn. **Dự phòng (B) cục bộ:** với (symbol,date) sau (A) vẫn bất thường/không có ref hoặc còn bẩn vượt ngưỡng, xoá tick sai còn lại của (symbol,date) đó và chạy lại backfill guarded (chỉ ngày có backfill phủ). Không dùng (B) toàn cục.

### 4.2 Thứ tự bắt buộc (ops)
1. **Chặn nguồn bẩn trước:** dừng backfill/ingest intraday mới + scale/tạm dừng worker bridge/stream-ingest tới khi code fix deploy staging. Xác nhận bằng `celery inspect active/reserved` + không có tick mới lệch (probe).
2. **Deploy code fix (PR merge → staging)**, verify bằng test xanh (§3) + probe 1 symbol (VIC) không sinh tick thang nghìn mới.
3. **Sửa dữ liệu (A) — chỉ sau bước 2 xanh:**
   - **Backup:** `pg_dump` bảng `market_data_intradaytick`, `market_data_intradaybar` (hoặc `CREATE TABLE ..._bak_20261227 AS TABLE ...` theo batch ngày). Ghi rowcount/size.
   - **Dry-run đếm:** chạy truy vấn §2.1/§2.2 lưu danh sách (symbol, day, source, cnt) sẽ bị sửa → evidence.
   - **Chuẩn hoá tick (batch, chia nhỏ theo ngày+symbol; tránh shared-memory PG):** `SET max_parallel_workers_per_gather=0; SET work_mem='64MB';` cho session. Với mỗi ngày d 2026-12-21..2026-12-25 (và ngày lệch khác thấy ở dry-run): chọn ứng viên `t.price>0 AND t.price<1000` join ref = `effective_close` của DailyPrice `date<=d` mới nhất cho symbol (`LATERAL`/subquery), điều kiện `ref>=5000 AND (ref/t.price)>=100`. `UPDATE market_data_intradaytick` theo batch (vd 20-50 symbol/lần), transaction nhỏ.
   - **Tính lại `dedup_key` REST cho tick đã đổi giá (chỉ row `dedup_key LIKE 'rest:%'` trong tập đã sửa):** **khuyến nghị mạnh** dùng management command Python (chạy 1 lần) gọi đúng `market_data.tick_dedup.build_rest_dedup_key`/`assign_rest_dedup_keys` để bảo toàn format key/seq; không tự tái hiện hash bằng SQL tay. Command duyệt theo (symbol,day) batch, load rows đã sửa, tính lại key với seq ổn định theo `id`/timestamp, bulk_update. Key `ws:` giữ nguyên.
   - **Khử trùng sau sửa:** tìm trùng `dedup_key` và/hoặc tuple (symbol,timestamp,price,volume,side,match_type,source) → giữ 1 bản ưu tiên nguồn `dnse_system > vnbroker_intraday > rest_vci > rest_dnse > rest > dnse_ws`, tie-break `id` nhỏ nhất; xoá bản thừa. Báo cáo số xoá.
   - **Tính lại IntradayBar** cho (symbol,date) bị ảnh hưởng (21/12→nay): gọi `data_ingest.tasks._synthesize_bars_from_db_ticks(symbol, trade_date)` hoặc task `synthesize_intraday_bars_from_ticks` (`data_ingest.tasks.synthesize_intraday_bars_from_ticks`) tuần tự theo batch nhỏ.
   - **Materialize lại facts/whale 21-25/12:** chain `detect_and_store_global_whale_alerts.si(symbol, session_date)` → `materialize_session_facts.si(symbol, session_date)` (giống :2857-2862). Chỉ symbol-day đã sửa.
4. **Verify sau repair:** truy vấn §2.1/§2.2 trả 0 dòng; spot-check VIC/VHM/FPT (không còn giá <1000 khi ref>=5000; bar 1H liên tục 1 thang; EMA/BB hợp lý); đếm tick xóa trùng nhỏ, có báo cáo; chụp chart staging.
5. **Rollback:** nếu verify fail → ngừng, restore từ backup (`pg_restore`/`INSERT SELECT`), không chạy backfill đè. Giữ backup >=7 ngày.

## 5. Task list cho coder (beam, sau B3 PASS/AGREE)

| Task | File chạm | Given / When / Then | Lệnh verify |
|---|---|---|---|
| T-01 Thêm helper | `packages/core/backend/src/market_data/price_scale.py` (mới) | Given price=237 ref=239100 / When normalize / Then 237000 cùng kiểu; Given ref None hoặc ratio<100 / Then giữ nguyên | `manage.py test market_data.tests.test_price_scale_guard_1227` |
| T-02 Guard bridge | `packages/core/backend/src/market_data/dnse_ws_stream.py` (import helper, thêm cache ref `_REF_CLOSE_CACHE` + `_get_ref_close_cached` + `_clear_ref_close_cache`, sửa `_build_tick_row_from_stream` nhận `ref_close`, sửa `bridge_consume_once` truyền ref) | Given row stream price '237' ref 239100 / When `_build_tick_row_from_stream` / Then row.price chuẩn hoá và dedup_key tính trên giá chuẩn hoá; Given ref None / Then hành vi cũ | test 1227 + `market_data.tests.test_dnse_ws_stream_runtime` |
| T-03 Guard adapter normalize | `packages/core/backend/src/market_data/vnbroker_adapter.py` (`_normalize_intraday_trade_rows` thêm ref resolve/guard; `fetch_intraday_tape` giữ nguyên call) | Given frame price 237 ref 239100 / When normalize / Then 237000.0; Given 239100 / Then giữ nguyên | test 1227 |
| T-04 Guard recompute | `packages/core/backend/src/data_ingest/intraday_bar_recompute.py` (thêm `ref_close=None`) + `data_ingest/tasks.py` (warm path truyền ref_close) | Given tick DB price 237 ref 239100 / When recompute / Then OHLC 237000; Given ref None / Then như cũ | test 1227 + `data_ingest.tests.test_auction_isolation` |
| T-05 Evidence + gates | `docs/evidence/price-scale-fix-1227/gates.md` (RED/GREEN/mutation/lệnh/exit) | Given tests chạy / When ghi gates / Then có exit code + log tóm tắt trung thực | n/a (doc) |

**Không chạm:** `vnbroker` package, `DailyPrice` model/migration, depth chart logic, widget, `_synthesize_bars_from_db_ticks` (giữ nguyên, có lý do), backfill task logic ngoài recompute call.

## 5.1 Task ops cho coordinator (sau merge+deploy)
- OPS-1: dừng backfill/ingest intraday mới tới khi code lên staging (scale/disable beat liên quan) — xác nhận bằng `celery inspect`/ps.
- OPS-2: deploy code + chạy test §3 trên VPS (xanh) + probe 1 symbol.
- OPS-3: backup bảng tick/bar + dry-run đếm (lưu evidence).
- OPS-4: chạy repair (A) bằng script/management command dùng đúng `build_rest_dedup_key` + batch theo ngày/symbol, `max_parallel_workers_per_gather=0`.
- OPS-5: khử trùng + recompute bars (`_synthesize_bars_from_db_ticks` / task) + materialize whale/facts 21-25/12.
- OPS-6: verify truy vấn §2 = 0 + spot-check VIC/VHM/FPT + chụp ảnh chart.
- OPS-7: bật lại ingest; theo dõi 1 phiên.

## 6. Rủi ro & giảm thiểu
- **Cache ref stale (bridge):** cache key gồm (symbol, ngày ICT) + TTL 300s; DailyPrice cùng ngày hiếm khi đổi intraday — chấp nhận; ngày mới tự sang key mới. Ref None → giữ nguyên (fail-safe).
- **Mã <5000đ:** guard yêu cầu `ref>=5000` nên không kích hoạt (đúng non-goal); mã giá thật <1000 nhưng ref nhỏ được bảo vệ bởi ref>=5000.
- **Dedup sau repair:** key REST thay đổi khi giá đổi → phải recompute key bằng đúng hàm `build_rest_dedup_key` (tránh lệch format) rồi khử trùng theo ưu tiên nguồn. `ws:` key không đổi. Khử trùng bổ sung theo tuple nội dung (symbol,ts,price,volume,side,match_type) giữ ưu tiên `dnse_system>vnbroker_intraday>rest_vci>rest_dnse/rest>dnse_ws`.
- **Shared-memory PG khi join lớn:** chia batch theo ngày + symbol (20-50/lần), `SET max_parallel_workers_per_gather=0`, `work_mem` vừa phải, chạy tuần tự; không 1 UPDATE join toàn bảng.
- **Double-normalize:** guard chỉ nhân khi `0<price<1000` và `ref/price>=100` với `ref>=5000` → giá đã đúng (239100) hoặc đã nhân (237000) đều không thỏa.
- **Bridge chạy bản cũ lúc deploy:** dừng/roll deploy worker+bridge trước rồi bật lại sau deploy (OPS-1/2).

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
