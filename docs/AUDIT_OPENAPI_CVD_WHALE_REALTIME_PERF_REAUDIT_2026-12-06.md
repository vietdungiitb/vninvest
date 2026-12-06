# AUDIT RE-AUDIT — OpenAPI CVD / Whale realtime performance (D-PERF-01..07, T-01..T-11)

- **Ngày re-audit:** 2026-12-06
- **Repo / branch:** `D:\Mujoco Projects\vninvest-latest` / `dev`
- **Đối tượng:** 20 file modified + 4 file untracked (chưa commit), đối chiếu handoff
  `docs/handoffs/HANDOFF_2026-12-06_OPENAPI_CVD_WHALE_REALTIME_PERF.md`.
- **Phạm vi:** `SessionFactsCvdView`, `build_whale_feed_payload`, `build_whale_buckets`,
  `RealtimeWhaleFeedAggregateView`, `PortfolioWhaleAnalyticsView`, materializer/freshness,
  `signal_intelligence` models/migrations, frontend transport/adapter dedupe.
- **Phương pháp:** đọc diff + code tĩnh, đối chiếu AC trong handoff §2–§4. Không commit.
  Không chạy backend test (theo yêu cầu). Có chạy targeted frontend vitest cho 4 file đã sửa.
- **Kết quả targeted frontend test:** 4 file / 28 test PASS
  (`transport-ttl-abort.component.test.ts`, `WatchlistDetailPanel.component.test.tsx`,
  `WhaleBubbleChart.component.test.tsx`, `useStockDetailPageModel.component.test.js`).
  Lưu ý: `market-session-facts-slash.test.js` là Jest-style và **không** nằm trong
  `vitest.config.ts:12` (`include: src/**/*.component.test.*`), nên không được `test:components` chạy.
- **Kết luận ngắn:** chưa đạt gate. Có **1 P0** (T-03 index/migration hoàn toàn thiếu) và **7 P1**
  (regression cap/price/cache key, thiếu freshness, cache test isolation, frontend vẫn duplicate
  whale-analytics). Các phần systemic/frontend transport cơ bản đã đúng.

---

## 1. Bảng tổng hợp phát hiện

| ID | Mức | Vùng | Tóm tắt | Trạng thái AC |
|---|---|---|---|---|
| P0-1 | P0 | DB / T-03 | Thiếu toàn bộ 4 index + migration `0006` concurrent | **Không đạt** |
| P1-1 | P1 | Whale feed | Bỏ `_WHALE_TICK_QUERY_CAP` + `data_quality='truncated'`; test cap cũ không thể pass | Regression |
| P1-2 | P1 | Whale buckets | Bỏ `'price'` khỏi `.values()` nhưng fallback vẫn đọc `row.get('price')` → luôn `None` | Regression |
| P1-3 | P1 | Whale buckets | Cache key chỉ dùng `date()` trong khi filter dùng datetime → sai/ trả nhầm bucket | Bug |
| P1-4 | P1 | Whale feed | Payload thiếu `data_as_of` / `freshness_seconds` (D-PERF-05.3) | **Không đạt** |
| P1-5 | P1 | CVD freshness | `freshness_seconds` tính từ `bucket_ts` (đầu bucket) → 1D lệch nhiều giờ, có thể fail gate ≤360s | Risk |
| P1-6 | P1 | Test infra | `TESTING` dùng LocMem process-wide, test lại không `cache.clear()` → payload/bucket dính giữa test | Gate không tin cậy |
| P1-7 | P1 | Frontend / T-09 | WhaleBubbleChart tự tạo adapter + gọi `compact=1`, page model `compact=0` → vẫn 2 request whale-analytics | **Không đạt** |
| P2-1 | P2 | Whale feed | Cache key payload thiếu `alert_limit` (view hiện không truyền nên rủi ro thấp) | Minor |
| P2-2 | P2 | Frontend | `StockDetailPage` đổi bubble chart sang `timeframe="1h"` (trước `session`) | Behavior change |
| P2-3 | P2 | Transport | TTL cache key chỉ theo path, không phân biệt user/tenant/auth | Cross-user stale 15s |
| P2-4 | P2 | Materializer | `_MAX_ALERTS_PER_RUN=200` nhưng không `select_related('unified_alert')` → N+1 | Perf |
| P2-5 | P2 | Rotation | Whale-detect và order-flow dùng chung `sig:whale_detect:offset:*` → nhảy 2 lần/chu kỳ | Fairness |
| P2-6 | P2 | Portfolio | Dead code no-op `if '_cache_key' in globals() or True: pass` | Cleanup |
| P2-7 | P2 | Native views | `return None` lặp 2 dòng liên tiếp (`native_views.py:1237-1238`) | Cleanup |
| P2-8 | P2 | Ops audit test | Test skip mới không `flush_audit_events` → async write có thể race count | Test flaky |
| P2-9 | P2 | Deploy | `analytics_heavy` concurrency=4 có ở `docker-compose.core.yml` nhưng **không** ở `portainer-stack-vninvest.yml` | Cần xác nhận stack |
| P2-10 | P2 | Frontend test gate | Trailing-slash test là Jest-style, không được vitest `test:components` chạy | Gate coverage |

---

## 2. Chi tiết P0

### P0-1 — T-03: index + migration hoàn toàn thiếu

**Bằng chứng**
- `packages/core/backend/src/signal_intelligence/models.py:97-104` — `WhaleAlertCanonical.Meta.indexes`
  vẫn chỉ có 2 index cũ (`symbol/session_date/side`, `is_dark_flow/executed_at`). Không có
  `['symbol','executed_at']`, `['symbol','session_date','matched_value']`, `['symbol','matched_value']`.
- `packages/core/backend/src/signal_intelligence/migrations/` chỉ có `0001`..`0005`;
  **không có `0006_*.py`**, không có `AddIndexConcurrently`, không `atomic = False`.
- `UnifiedAlert` cũng không có `['symbol','triggered_at']`.

**Impact / root cause**
- D-PERF-04 (T-03, priority P0 trong handoff) chưa được thực hiện. Trên dữ liệu lớn,
  whale feed / buckets / `UnifiedAlert[:50]` vẫn `Seq Scan`.
- Gate DB Plan (§4.2) không thể PASS: không có index để chứng minh `Index Scan`; `EXPLAIN ANALYZE`
  mục tiêu < 20ms không có cơ sở.
- `makemigrations --check --dry-run` hiện **không** phản ánh thiếu index (vì models cũng chưa khai báo),
  nên gate này sẽ "xanh giả" — càng nguy hiểm vì tưởng đã đạt.

**Cách sửa đề xuất**
1. Thêm 4 index đúng tên trong handoff D-PERF-04 vào `models.py:101` (3 cho `WhaleAlertCanonical`,
   1 cho `UnifiedAlert`).
2. Sinh `0006_*` bằng `makemigrations`, rồi đổi operation sang
   `django.contrib.postgres.operations.AddIndexConcurrently` + `atomic = False`
   (mẫu: `service_ops/migrations/0016_runlog_lookup_indexes_concurrently.py`).

**Test / validation**
- `python src/manage.py makemigrations --check --dry-run` → exit 0.
- `migrate` sạch; `SELECT indexrelid::regclass, indisvalid FROM pg_index WHERE NOT indisvalid;` = 0 dòng.
- `EXPLAIN (ANALYZE, BUFFERS)` cho feed page-1/summary, buckets, aggregate, `UnifiedAlert[:50]`.

---

## 3. Chi tiết P1

### P1-1 — Whale feed bỏ cap/`truncated`, test cũ không thể pass

**Bằng chứng**
- Diff `native_views.py` đã xóa `capped_rows = list(per_tick[:_WHALE_TICK_QUERY_CAP])` và
  `truncated = len(capped_rows) > _WHALE_TICK_QUERY_CAP`.
- `native_views.py:531-543` payload hardcode `'data_quality': 'provider_side_from_tick'` (dòng 540),
  không còn nhánh `truncated`.
- `packages/core/backend/src/market_data/tests/test_whale_cvd_full_tf.py:221-246`
  (`test_whale_feed_query_cap_keeps_newest`) patch `_WHALE_TICK_QUERY_CAP=2` rồi kỳ vọng
  `data_quality == 'truncated'` và **đúng 2** whale_orders.
- Bucket path: `native_views.py:640-643` cắt `[:CAP]` rồi `truncated = len(capped) > CAP`
  (luôn `False`), tái lặp ở `:751`; test `:248-269` cũng kỳ vọng `'truncated'`.

**Impact / root cause**
- Feed giờ phân trang bằng `limit+1` (`:482-483`), response vẫn bounded (limit ≤ 1000), nên
  rủi ro payload khổng lồ không còn; nhưng **mất tín hiệu truncation** và test cũ fail.
- Riêng bucket, biểu thức `len(capped) > CAP` là bug logic có sẵn (cắt xong mới so sánh), nên
  `data_quality` bucket không bao giờ `'truncated'`. Refactor không sửa mà còn làm test feed
  chắc chắn fail thêm một lý do (không còn cap).

**Cách sửa đề xuất**
- Quyết định hợp đồng: nếu giữ cap, lấy `limit+1` từ DB rồi `truncated = len(page_rows_with_probe) > limit`,
  trả `data_quality` tương ứng; nếu bỏ cap, cập nhật test `test_whale_feed_query_cap_keeps_newest`
  cho đúng hành vi mới và xóa AC-05 tương ứng.
- Sửa bucket: `truncated = len(capped) >= _WHALE_TICK_QUERY_CAP` (hoặc query `CAP+1`).

**Test / validation**
- Chạy `test_whale_cvd_full_tf.py` trên Postgres; thêm case cap=2 trả 3 rows probe → `truncated`.

### P1-2 — Whale bucket price fallback đọc cột đã bị bỏ

**Bằng chứng**
- `native_views.py:640-642`: `.values('side', 'matched_value', 'executed_at')` — **không còn `'price'`**.
- `native_views.py:712-718`: fallback vẫn `if ... row.get('price'): ... price_map[ex_day] = float(row['price'])`.
  `row` là dict từ `.values()` nên `row.get('price')` luôn `None`.

**Impact / root cause**
- Khi `DailyPrice` của ngày chưa có EOD **và** `IntradayTick` không có dữ liệu, bucket price rơi về
  `0.0` (`:736-738`) thay vì giá tick whale — regression so với BE-S3 (handoff Entry 761 mục 4).
  Chart bubble/whale có thể hiển thị price=0 sai.

**Cách sửa đề xuất**
- Khôi phục `'price'` vào `.values(...)` (rẻ, chỉ thêm 1 cột), hoặc bỏ hẳn fallback đọc `row['price']`
  và lấy giá từ `WhaleAlertCanonical`/IntradayTick khác. Khuyến nghị khôi phục `'price'` để giữ hành vi.

**Test / validation**
- Thêm test: chỉ có `WhaleAlertCanonical` (không DailyPrice, không IntradayTick) → bucket `price`
  bằng giá tick mới nhất, không phải 0.

### P1-3 — Bucket cache key chỉ theo ngày, filter theo datetime

**Bằng chứng**
- `native_views.py:615-617`: `d_from = from_dt.date()`, `d_to = to_dt.date()`,
  key `...:{d_from}:{d_to}:...`.
- `native_views.py:630-635`: filter thật dùng `executed_at__gte=from_dt` / `executed_at__lte=to_dt`
  (datetime đầy đủ).

**Impact / root cause**
- Hai request cùng ngày nhưng khác giờ (`?from=2026-12-06T09:00` vs `...T14:00`) dùng chung cache key
  → request thứ hai nhận bucket của request đầu. Sai dữ liệu trong tối đa TTL 30s (hôm nay) / 300s (lịch sử).

**Cách sửa đề xuất**
- Đưa full ISO (hoặc epoch) của `from_dt`/`to_dt` vào key, ví dụ
  `hashlib.md5(f'{from_dt}|{to_dt}')` (giống `scope_hash` của feed), thay cho `date()`.

**Test / validation**
- Test cache: gọi 2 range khác giờ trong cùng ngày → kết quả khác nhau; cache hit đúng key.

### P1-4 — Whale feed payload thiếu `data_as_of` / `freshness_seconds`

**Bằng chứng**
- `native_views.py:531-543`: payload chỉ có `updated_at`, không `data_as_of`, không `freshness_seconds`.
- Handoff `:146-147` (D-PERF-05.3) yêu cầu thêm cả hai vào `build_whale_feed_payload` (và CVD).
- CVD đã có (`views.py:817-818`, `:1060-1061`), feed thì chưa.

**Impact / root cause**
- Thiếu observability freshness cho whale feed; gate freshness (§4.4) không đo được cho endpoint feed.

**Cách sửa đề xuất**
- `updated_at` đã là `Max('executed_at')` (`:466`, `:450`). Tính `freshness_seconds` từ `updated_at`
  (tái dùng `_freshness_fields` hoặc inline), thêm 2 key vào payload. Nếu empty → `(None, None)`.

**Test / validation**
- Test payload có `data_as_of` ISO `+07:00`, `freshness_seconds` không âm; empty → null.

### P1-5 — Freshness CVD lấy mốc đầu bucket, không phải tick mới nhất

**Bằng chứng**
- `views.py:817`: `_freshness_fields(buckets[-1]['bucket_ts'] ...)`
- `views.py:1060`: `_freshness_fields(bucket_rows[-1]['bucket_ts'] ...)`
- `_freshness_fields` (`views.py:43-54`) tính `now - data_as_of`.

**Impact / root cause**
- `bucket_ts` là **đầu** bucket (floor). Với window `1D`, bucket cuối = `00:00` hôm nay → `freshness_seconds`
  có thể lên tới hàng giờ, trong khi dữ liệu tick mới nhất chỉ vài phút. Gate "now - data_as_of ≤ 360s"
  (§4.4) sẽ fail oan dù dữ liệu tươi.

**Cách sửa đề xuất**
- Dùng `max executed_at`/`computed_at`/`revision_dt` (mốc tick mới nhất) thay cho `bucket_ts`.
  Ít nhất với `1D`, lấy mốc từ `SessionFacts.computed_at` hoặc `updated_at` của nguồn.

**Test / validation**
- Test 1D: `freshness_seconds` phản ánh tick mới nhất, không phải 00:00.

### P1-6 — Cache test isolation: LocMem process-wide, không clear giữa test

**Bằng chứng**
- `vninvest_core/settings.py:530-535`: `TESTING` → `LocMemCache` `unique-snowflake`, process-wide.
- `test_whale_cvd_full_tf.py` chỉ có `setUp` (`:13`), **không** `cache.clear()`.
- Code mới thêm cache với key ổn định: feed `native_views.py:416`, buckets `:617`, alerts `:504`,
  CVD meta `views.py:38-40`.

**Impact / root cause**
- Nhiều test method dùng cùng key (cùng symbol/params) sẽ đọc payload/bucket của test trước
  → pass/fail giả, đặc biệt khi test tạo dữ liệu mới nhưng cache còn dữ liệu cũ (TTL 20–300s).
- Đây là hệ quả trực tiếp của việc thêm cache mà không cập nhật teardown test.

**Cách sửa đề xuất**
- Thêm `cache.clear()` trong `setUp`/`tearDown` của các test chạm feed/buckets/CVD, hoặc dùng
  `override_settings` + cache riêng. Không đổi backend cache production.

**Test / validation**
- Chạy lặp toàn bộ `test_whale_cvd_full_tf.py` 2 lần liên tiếp, không flaky.

### P1-7 — Frontend vẫn duplicate whale-analytics (T-09 chưa đạt)

**Bằng chứng**
- `packages/web/src/components/WhaleBubbleChart.jsx:600-602`: tự `createCoreApiAdapter(...)` (không dùng
  `defaultCoreApiAdapter`).
- `WhaleBubbleChart.jsx:691-694`: `getWhaleAnalyticsSnapshot(symbol, { timeframe, compact: 1, ... })`.
- `useStockDetailPageModel.js:15`: trả `defaultCoreApiAdapter`; `:134-138` gọi
  `getWhaleAnalyticsSnapshot(symbol, { timeframe: '1h', compact: 0, includeBaseline: false })`.
- `StockDetailPage.tsx:379`: truyền `timeframe: "1h"` cho chart → cùng timeframe nhưng **khác `compact`**.

**Impact / root cause**
- Order-flow `1h` có thể dedupe nhờ cache module-level của `transport.js:441,447` (Map dùng chung
  trong module), nhưng whale-analytics có URL khác (`compact=0` vs `compact=1`) → **không** dedupe.
  T-09 AC "network `/stocks/VIC` không còn request trùng order-flow / whale-analytics" **không đạt**.
- Chart dùng adapter riêng cũng làm mất tính "một adapter/transport" như D-PERF-06.1 mong muốn
  (dù cache module-level chia sẻ).

**Cách sửa đề xuất**
- Cách nhỏ nhất: thống nhất `compact` giữa page model và chart (đổi một bên), và truyền adapter
  (hoặc data) từ page model xuống chart để dùng chung instance. Hoặc bỏ fetch whale-analytics
  trong chart khi `isControlled`/đã có `externalData`.

**Test / validation**
- Test component đếm số lần gọi `getWhaleAnalyticsSnapshot` khi render `/stocks/VIC` → chỉ 1.

---

## 4. Chi tiết P2

- **P2-1 — Feed cache key thiếu `alert_limit`.** `native_views.py:416` không có `alert_limit`;
  `alerts_key` tại `:504` có. `build_whale_feed_payload` chỉ được gọi từ view `:840` (không truyền
  `alert_limit`) và test `:186`, nên rủi ro thực tế thấp. Nếu sau này caller truyền khác, payload
  sẽ trả `alerts` theo limit của caller đầu tiên. Sửa: thêm `a{alert_limit}` vào key.
- **P2-2 — Bubble chart default đổi sang 1h.** `StockDetailPage.tsx:379` truyền `timeframe="1h"`;
  `WhaleBubbleChart.jsx:605` vẫn default `'session'` khi không có prop. Đây là thay đổi hành vi sản phẩm
  (trước đây chart mặc định session). Cần product xác nhận, không phải bug kỹ thuật.
- **P2-3 — Transport TTL key chỉ theo path.** `transport.js:455` `ttlGetCache.get(path)`; không có
  user/tenant/auth trong key. Adapter mặc định dùng chung → response aggregate (có entitlements)
  có thể bị phục vụ chéo user trong 15s. Rủi ro thấp nhưng nên thêm tenant/user vào key hoặc tắt
  TTL cho endpoint có entitlements.
- **P2-4 — Materializer N+1.** `materializers.py:18` `_MAX_ALERTS_PER_RUN=200`; vòng lặp `:805+`
  có thể chạm `event.unified_alert` mà không `select_related('unified_alert')`, tối đa +200 query/lần.
  Sửa: `.select_related('unified_alert')` trên `qs` (dòng ~791).
- **P2-5 — Rotation offset dùng chung.** `tasks.py:70` key `sig:whale_detect:offset:{session_date}`;
  cả `detect_and_store_global_whale_alerts` (`:135`) và `detect_order_flow` (`:457`) đều gọi
  `_select_symbols` → mỗi chu kỳ offset nhảy 2 lần (một cho mỗi task), giảm fairness. Sửa: key riêng
  theo task (truyền prefix vào `_select_symbols`).
- **P2-6 — Portfolio dead code.** `portfolio_analytics_views.py:3172-3176`:
  `try: if '_cache_key' in globals() or True: pass except: pass` — vô nghĩa. Cache thật ở `:3177-3182`
  hoạt động đúng (key gồm user/tenant). Xóa block no-op.
- **P2-7 — Duplicate `return None`.** `native_views.py:1237-1238` lặp 2 dòng liên tiếp trong
  `_decode_cursor`. Xóa 1 dòng.
- **P2-8 — Middleware test async race.** `packages/core/backend/tests/test_ops_audit.py` (modified)
  thêm test skip nhưng không `flush_audit_events` sau mỗi case; audit write chạy thread pool có thể
  rơi sang test sau → đếm sai. Sửa: gọi `flush_audit_events()` trong tearDown.
- **P2-9 — Deploy compose không đồng nhất.** `packages/core/docker-compose.core.yml:175-179` có
  worker `analytics_heavy` `--concurrency=4` (đạt T-01), nhưng `portainer-stack-vninvest.yml:108-125`
  `core-worker` `command: ["worker"]` không set `CELERY_QUEUES`/`CELERY_CONCURRENCY` → mặc định
  chỉ consume queue `celery` (`entrypoint.sh:56-57`), **không** consume `analytics_heavy`.
  Cần xác nhận stack nào đang deploy staging/production; nếu là portainer thì task analytics_heavy
  sẽ không được xử lý.
- **P2-10 — Trailing-slash test ngoài vitest gate.** `market-session-facts-slash.test.js` dùng
  `@jest/globals`; `vitest.config.ts:12` chỉ include `*.component.test.*`. `npm run test:components`
  không chạy file này (chỉ `npm test` Jest). Nếu gate T-09 dựa vào `test:components` thì test
  trailing-slash chưa được tính.

---

## 5. Phần đã kiểm chứng đúng (không cần sửa)

- **T-01 gunicorn split:** `entrypoint.sh:32-52` chạy `daphne` WS `:8101` + `gunicorn gwsgi/wsgi`
  `:8100` gthread 2 workers × 8 threads, timeout 120, keep-alive 5, graceful 20. Đúng D-PERF-01.
- **Limit contract:** `native_views.py:799-810` trả `400 INVALID_LIMIT` / `LIMIT_EXCEEDED` khi
  `limit <= 0` hoặc `> 1000`. Đúng D-PERF-03.1.
- **Middleware:** `ops_audit/middleware.py:13,30-34,42,58-62,72-73,77-88` có skip noise,
  `_PENDING_MAX=500` drop có log, `close_old_connections()` trong worker. Đúng T-02.
- **Feed page-2 summary:** `native_views.py:427-467` tính summary/`updated_at`/`revision` bằng 1
  aggregate trên `base_qs` (không phụ thuộc cursor) → fix bug summary page 2. Đúng T-04.
- **Feed aggregate cache:** `native_views.py:1389-1525` build `entitlements` mỗi request,
  `cacheable = scope == 'custom'` (không cache cross-user cho watchlist/tracked). Đúng T-06.
- **Settings expire_seconds:** `settings.py:679,899,907,916,926` đã thêm cho 5 job; `beat_reconcile`
  sync. Đúng T-08.4.
- **Portfolio whale cache:** `portfolio_analytics_views.py:2888-2904` key gồm user + tenant + symbol +
  timeframe + trade_date + limit; throttle `:2768`. Đúng T-06.
- **Session facts engine:** dirty-check `:700-719`, `transaction.atomic` `:745`, `localdate` `:661`,
  localtime bucket. Đúng T-08.
- **WatchlistDetailPanel:** `:66-67` dùng ngày local; `:71-75` aggregate trước; `:86-96` fallback
  tuần tự sang snapshot khi rỗng/lỗi; `sort: "ts"`. Đúng D-PERF-06.3.
- **Page model deps:** `useStockDetailPageModel.js:166-176` đã bỏ `activeTimeframe` khỏi deps. Đúng T-09.3.
- **Transport TTL + abort:** `transport.js:441-508` tách cache có/không signal, không để AbortController
  làm hỏng caller khác; test pass.

---

## 6. Test / validation cần bổ sung (fail-before)

| AC | Test cần có | Trạng thái |
|---|---|---|
| T-03 | `makemigrations --check`; `pg_index indisvalid`; EXPLAIN 4 query | **Thiếu code** |
| T-04 | Page 2 giữ `summary`/`revision`; `assertNumQueries` O(1) | **Chưa thấy test mới** |
| T-05 | Bare `?window=1D` không quét > 90 ngày; cache hit 0 query; neutral bucket | **Chưa thấy** |
| T-06 | User A free vs B enterprise không rò `entitlements`; cache hit 0 query | **Chưa thấy** |
| T-07 | 00:30 ICT dùng `localdate`; cache hit `assertNumQueries(0)` | **Chưa thấy** |
| T-08 | Lần 2 không tick mới → skip; rotation > 500 symbols; 1D/4h timezone | **Chưa thấy** |
| Feed | `LIMIT_EXCEEDED`, `INVALID_LIMIT`, cap `truncated`, `data_as_of` | **Một phần / fail** |
| Freshness | `freshness_seconds` feed & CVD; 1D không lệch 00:00 | **Chưa thấy** |
| Cache isolation | `cache.clear()` hoặc per-test cache | **Thiếu** |

---

## 7. Next steps / owner

1. **BE DB owner (P0):** implement T-03 index + migration `0006` concurrent, chạy gate DB Plan trên
   staging Postgres. Đây là blocker duy nhất P0.
2. **BE market_serving owner (P1):** sửa P1-1..P1-5 (cap/truncated, price fallback, cache key
   datetime, feed freshness, freshness source).
3. **BE test owner (P1-6):** thêm `cache.clear()` và chạy lại `test_whale_cvd_full_tf.py` + các test
   feed/buckets/CVD trên Postgres riêng (không SQLite).
4. **FE owner (P1-7):** thống nhất `compact` và truyền adapter/data từ page model xuống
   `WhaleBubbleChart`; thêm test đếm request.
5. **Ops owner (P2-9):** xác nhận compose đang deploy; nếu là portainer, bổ sung `CELERY_QUEUES`
   gồm `analytics_heavy` + `CELERY_CONCURRENCY`.
6. **Cleanup (P2):** xóa dead code portfolio/native_views, sửa materializer `select_related`,
   tách rotation key, thêm `flush_audit_events` cho test middleware.

> Mọi kết luận trong tài liệu này dựa trên đọc code tĩnh + `git diff` tại thời điểm 2026-12-06;
> các gate hiệu năng/freshness chỉ được coi là PASS sau khi chạy thật trên Postgres/staging.
