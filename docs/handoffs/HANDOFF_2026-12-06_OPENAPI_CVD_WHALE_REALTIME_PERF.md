# THẨM ĐỊNH ĐỘC LẬP, QUYẾT ĐỊNH CHỈ ĐẠO & KẾ HOẠCH BÀN GIAO CODE — Hiệu năng OpenAPI CVD & Whale Realtime

- **Ngày thẩm định:** 2026-12-06
- **Người thẩm định:** Chuyên gia đánh giá thẩm định dự án (độc lập, đại diện Owner chốt quyết định — đội code thực thi trực tiếp, **không cần hỏi lại**)
- **Tài liệu đầu vào được thẩm định:** `docs/AUDIT_OPENAPI_CVD_WHALE_REALTIME_PERF_2026-12-06.md`
- **Tài liệu nền đã đối chiếu:**
  - `docs/AUDIT_STOCK_DETAIL_SLOW_LOAD_20261121.md`
  - `docs/AUDIT_BE_REQUEST_WHALE_CVD_REALTIME_2026-11-24.md`
  - `docs/DECISION_WHALE_CVD_API_CONTRACT_20261124.md` (REV.2.1/REV.2.2 — D1..D5)
  - `docs/LESSONS/migrations.md` (L-M01, L-M02, L-M04) & `docs/LESSONS/backend.md` (L-B01..L-B04)
- **Phương pháp thẩm định:** Đọc trực tiếp source code hiện hành của backend (`packages/core/backend/src/`), infra (`entrypoint.sh`, `portainer-stack-vninvest.yml`, `infra/pgbouncer/pgbouncer.ini`, `packages/web/docker/nginx.conf`), và frontend (`packages/web/src/`). **CHƯA CHẠY** DB `EXPLAIN`, BE test suite trên Postgres, load test `k6`, hay Playwright E2E trong phiên thẩm định tĩnh này.

> [!IMPORTANT]
> **VERDICT THẨM ĐỊNH: CÓ ĐIỀU KIỆN (APPROVED WITH MANDATORY CORRECTIONS).**
> Hướng chẩn đoán 3 lớp của báo cáo `2026-12-06` đúng về bản chất, nhưng **có 2 sai lệch hiện trạng nghiêm trọng ở lớp Systemic (F-01, F-02)** và **bỏ sót 7 lỗi/điểm mù thật trong codebase** (bao gồm 1 bug sai dữ liệu `summary` khi phân trang cursor ở whale feed, 1 endpoint 9.5s bị bỏ quên trong Findings, 1 endpoint 11.6s gọi lặp 2 lần, và 2 bug lệch múi giờ `UTC` vs `ICT +07:00`). Đội code **KHÔNG** thực hiện theo bản nháp cũ mà phải thực thi đúng **Quyết định D-PERF-01..07** và **Task Table T-01..T-11** trong tài liệu này.

---

## 1. Kết quả Audit & Phản biện độc lập đối chiếu Codebase thật

### 1.1. Sai lệch hiện trạng trong báo cáo `AUDIT_OPENAPI_CVD_WHALE_REALTIME_PERF_2026-12-06.md`

| Mục báo cáo cũ | Báo cáo cũ viết | Codebase thật hiện hành | Phán quyết thẩm định |
|---|---|---|---|
| **F-01** (`ops_audit/middleware.py:35-39,74`) | "mỗi request ghi `AuditEvent` đồng bộ, INSERT ~0.3–0.6s" (chép lại từ audit 2026-11-21) | `ops_audit/middleware.py:20-55,93,130` **ĐÃ** áp dụng Phase A (`S3 — fast data service`): đẩy `AuditEvent.objects.create` sang `ThreadPoolExecutor(max_workers=2)`. Dòng `:35-39` hiện là `_audit_write_done`, `:74` là docstring. | **Báo cáo cũ lạc hậu 1 phần**, nhưng F-01 **chưa xong**: (1) vẫn ghi audit cho **mọi** request kể cả `/health/`, `/api/health/`, `/metrics`, `OPTIONS`, `401` GET (`:98-100` chỉ skip `/core/v1/audit-log`); (2) `_pending_futures` (`:28`) không giới hạn; (3) **Bug rò rỉ/treo DB connection trong thread pool**: 2 thread `audit-write-*` không gọi `django.db.close_old_connections()`, không nhận signal `request_finished`; (4) **Bẫy phụ thuộc**: `ops_audit/tasks.py:227,269` (`aggregate_api_call_rollup`), `identity_access/tasks.py:523` (`cross_ref_pat_audit_events`), và `identity_access/views_usage.py:73` đọc `AuditEvent.metadata` — nếu tắt log GET bừa bãi sẽ làm hỏng rollup analytics & PAT cross-ref. |
| **F-02** (Daphne + `CONN_MAX_AGE`) | "`settings.py:236` `CONN_MAX_AGE=0`; 2 daphne worker; tăng daphne worker" | `entrypoint.sh:36-40` chạy **1 Daphne HTTP (`:8100`) + 1 Daphne WS (`:8101`)** (khớp `packages/web/docker/nginx.conf:49-52,339`). Toàn bộ HTTP đi qua **1 process Daphne duy nhất**, và toàn bộ `MIDDLEWARE` (`settings.py:143-155`) + DRF `APIView` là **sync** ⇒ Django `ASGIHandler` ép chạy qua `sync_to_async(..., thread_sensitive=True)`, **xếp hàng tuần tự trên 1 thread**. Thêm nữa, `infra/pgbouncer/pgbouncer.ini:10` là **`pool_mode = transaction`** — nên `CORE_DB_CONN_MAX_AGE=0` trên staging là **có chủ đích** cho PgBouncer transaction pool. | **Chẩn đoán sai cơ chế.** Không phải tăng thêm process Daphne cho HTTP hay ép `CONN_MAX_AGE=60` vào PgBouncer transaction pool; **`gunicorn>=21.0` đã có sẵn** trong `packages/core/backend/requirements.txt:12` và `WSGI_APPLICATION` đã có ở `settings.py:188`. Phải chuyển HTTP `:8100` sang **Gunicorn `gthread` (`wsgi:application`)**, giữ Daphne `:8101` riêng cho WebSocket. |
| **F-07** (`session_facts_engine.py`) | Mô tả đúng việc tính 6 windows và delete+bulk_create | `_SERIES_WINDOWS_BY_LABEL` (`session_facts_engine.py:56-63`) đúng là 6 windows (`5m..1D`). Tuy nhiên báo cáo **bỏ sót** 2 bug: (1) thiếu `transaction.atomic()` quanh delete+insert (`:374-392`); (2) vẫn recompute toàn bộ symbol mỗi 5 phút 24/7 dù `WhaleAlertCanonical` không có tick mới. | **Bổ sung phạm vi sửa** (dirty-check + `transaction.atomic()`). |
| **F-09** (Frontend paths) | Trích `WatchlistDetailPanel.tsx:66-71`, `Header.tsx:93-97`, `useWhaleAnalyticsData.js` | Đường dẫn đúng trong repo: `packages/web/src/pages/watchlist/components/WatchlistDetailPanel.tsx:56-93`, `packages/web/src/layouts/full/vertical/header/Header.tsx:90-98`, `packages/web/src/hooks/useWhaleAnalyticsData.js:30-192`. | **Chuẩn hóa đường dẫn** để đội FE không tìm nhầm file. |

### 1.2. Các lỗi và điểm mù nghiêm trọng báo cáo `2026-12-06` đã BỎ SÓT

1. **P0 Correctness Bug trong `build_whale_feed_payload` (`market_serving/native_views.py:407-425,458`):**
   - Bộ lọc cursor (`per_tick = per_tick.filter(Q(executed_at__lt=last_ts) | ...)`) chạy **trước** `all_rows = list(per_tick)`, sau đó `summary`, `updated_at`, và `revision` lại được tính trên `all_rows`.
   - Hệ quả: từ **trang 2 trở đi (`?cursor=...`)**, `summary` bị mất toàn bộ các lệnh ở trang trước, `revision` và `updated_at` bị tụt lùi — vi phạm trực tiếp `DECISION_WHALE_CVD_API_CONTRACT_20261124.md` D3 (`summary` phải tính trên **toàn cửa sổ `from..to`**).
   - Ngoài ra, `RealtimeWhaleFeedView` (`native_views.py:624`) đang **im lặng clamp** `limit > 1000` thành `1000` thay vì trả `400 LIMIT_EXCEEDED` như D3 quy định.

2. **P0 Audit Blind Spot — `RealtimeWhaleFeedAggregateView` (`native_views.py:1156-1616`):**
   - Có mặt trong phạm vi báo cáo (dòng 7 & 27, đo được **9.569ms** ở staging) nhưng **hoàn toàn vắng mặt trong §3 Findings**.
   - Thực trạng: không có `throttle_classes` (kế thừa `RealtimeUnifiedAlertsView` `:787`), không có Redis cache, query `order_by('-executed_at', '-alert_id')` (`:1268`) và `order_by('-matched_value', '-alert_id')` (`:1259`) đều **thiếu index**, và chứa dead code (`:1205-1242` 2 nhánh `if` trả về giống hệt nhau, `:1411` `return None` thừa).
   - **Cảnh báo bắt buộc:** `RealtimeWhaleFeedAggregateView` **KHÔNG** được thêm filter `alert__source_ref__startswith='whale_tick:'` vì test compat `test_native_views.py:179` dùng `source_ref='COMPAT001-TEST-VCI'`. Khi cache endpoint này, **không được cache lẫn `entitlements`** (`_build_entitlements` phụ thuộc `request.user.core_tenant.plan`).

3. **P1 Audit Blind Spot — `PortfolioWhaleAnalyticsView` (`user_workspace/portfolio_analytics_views.py:2749,2847-2940`):**
   - Đây chính là endpoint `/core/v1/workspace/whale-analytics/{symbol}/` bị gọi **2 lần mỗi lần mở mã** (`11.688ms` và `11.654ms` trong `AUDIT_STOCK_DETAIL_SLOW_LOAD_20261121.md:32,36`).
   - Thực trạng: không có `throttle_classes`, không có Redis cache, chạy **8–10 query ORM tuần tự** mỗi request và `list(WhaleAlertCanonical...)` `:2883` tải toàn bộ row của phiên vào RAM.

4. **P1 Bug Múi giờ `UTC` vs `ICT (+07:00)` (`market_serving/views.py:59`, `session_facts_engine.py:133,325`):**
   - `views.py:59` (`today = dj_timezone.now().date()`) và `session_facts_engine.py:325` (`target_date = session_date or now().date()`) dùng **ngày UTC** thay vì `dj_timezone.localdate()` (trong khi `TIME_ZONE = 'Asia/Ho_Chi_Minh'`, `USE_TZ = True`). Trong khoảng **00:00–06:59 ICT**, `now().date()` lùi lại ngày hôm qua!
   - `session_facts_engine.py:133-134` floor `executed_at` trên **UTC** trước khi lưu `SessionFactsBucket`. Với `5m/15m/30m/1h` ranh giới trùng nhau, nhưng với `4h` và `1D`, `1D` bị floor về `00:00 UTC = 07:00 ICT` thay vì `00:00 ICT`.

5. **P1 `build_whale_buckets` quét không giới hạn thời gian (`native_views.py:507-517`):**
   - Khi caller không truyền `from`/`to`, `DailyPrice` mặc định lùi 365 ngày (`:543`), nhưng queryset `WhaleAlertCanonical` (`:507-515`) **không có bất kỳ ràng buộc ngày nào** (quét toàn bộ lịch sử bảng). Khi caller có truyền `from`/`to`, hàm lại **không** đẩy `session_date__gte/lte` xuống DB (khác với `build_whale_feed_payload:399,404`), làm mất cơ hội dùng index `(symbol, session_date, ...)`. Đồng thời select thừa cột `'price'` (`:517`) không hề dùng.

6. **P1 CVD Cache vẫn chạm Postgres trên mỗi Cache Hit (`market_serving/views.py:389,406-416`):**
   - Để lấy `revision = int(facts.computed_at.timestamp())` làm cache key, `SessionFactsCvdView` luôn gọi `_get_materialized_session_facts()` (1–2 query Postgres) **trước** khi kiểm tra Redis.

7. **P1 Frontend `useStockDetailPageModel.js` tái fetch vô ích theo `activeTimeframe` & tách đôi `inflightGetCache`:**
   - `useStockDetailPageModel.js:12-17` tạo riêng `createCoreApiAdapter(...)` ⇒ tách `inflightGetCache` (`transport.js:440`) khỏi `defaultCoreApiAdapter` (`coreApiAdapter.js:169`) mà `useWhaleAnalyticsData.js` và `Header.tsx` đang dùng.
   - `useStockDetailPageModel.js:159-169` đưa `activeTimeframe` vào dependency array của `loadBlocking()`, dù `loadBlocking` chỉ gọi cứng `DEFAULT_ORDER_FLOW_WINDOW = "1h"` — mỗi lần đổi khung nến (`15m`/`1h`/`1D`) lại bắn lại 4 API blocking không cần thiết!

---

## 2. Các Quyết Định Chỉ Đạo Bắt Buộc (Binding Decisions — Không Hỏi Lại)

Đội code áp dụng nguyên văn 7 quyết định sau, song song với `DECISION_WHALE_CVD_API_CONTRACT_20261124.md` (D1–D5):

### D-PERF-01 — Kiến trúc HTTP/WS & Connection Pool
1. **Chuyển cổng HTTP `:8100` từ Daphne sang Gunicorn WSGI:**
   - Trong `packages/core/backend/entrypoint.sh:36-40`, giữ Daphne trên `${CORE_WS_PORT:-8101}` cho WebSocket (`/ws/*`), và chạy HTTP trên `${CORE_API_PORT:-8100}` bằng:
     ```sh
     gunicorn vninvest_core.wsgi:application \
       --bind "0.0.0.0:${CORE_API_PORT:-8100}" \
       --worker-class gthread \
       --workers "${CORE_GUNICORN_WORKERS:-2}" \
       --threads "${CORE_GUNICORN_THREADS:-8}" \
       --timeout "${CORE_GUNICORN_TIMEOUT:-120}" \
       --graceful-timeout 20 \
       --keep-alive 5
     ```
   - Lý do chọn `workers=2, threads=8`: vừa trong quota `512m` / `0.75 CPU` (`portainer-stack-vninvest.yml:105-106`), vừa xử lý được 16 request đồng thời (và không bị 1–2 tab SSE `SSEStreamingHttpResponse` làm nghẽn toàn bộ HTTP). `--timeout 120` tránh cắt SSE stream quá sớm.
2. **Giữ `CORE_DB_CONN_MAX_AGE=0` khi đi qua PgBouncer `pool_mode = transaction`** (`infra/pgbouncer/pgbouncer.ini:10`):
   - **Cấm** bật `CONN_MAX_AGE=60` khi trỏ qua PgBouncer `transaction` mode (sẽ gây lỗi server-side cursor / session leak). Nếu DB URL trỏ trực tiếp Postgres (dev/local không qua PgBouncer), giữ mặc định `60` ở `settings.py:236`.

### D-PERF-02 — Chính sách `RequestTraceMiddleware` (`ops_audit/middleware.py`)
1. **Giữ nguyên** ghi `AuditEvent` cho các request nghiệp vụ đã xác thực dưới `/core/v1/*` và `/api/*` để **không làm gãy** `ApiCallRollup` (`ops_audit/tasks.py`), `cross_ref_pat_audit_events` (`identity_access/tasks.py`), và `views_usage.py`.
2. **Bỏ qua (skip trước `_submit_audit_event`)** các nhóm noise sau:
   - Method `OPTIONS`, `HEAD`.
   - Path bắt đầu bằng: `/core/v1/audit-log`, `/health`, `/api/health`, `/core/v1/health`, `/metrics`, `/static/`, `/favicon.ico`.
   - Request chưa xác thực (`actor_user_id is None`) có `method in ('GET', 'HEAD')` và `status_code == 401` (vẫn ghi `401`/`403` trên `/core/v1/auth/` và mọi mutation `POST/PUT/PATCH/DELETE` để bảo toàn security audit).
3. **Chặn tràn hàng đợi & rò rỉ DB connection trong `audit_executor`:**
   - Giới hạn `_PENDING_MAX = 500`: nếu `len(_pending_futures) >= _PENDING_MAX`, drop event mới và log warning theo chu kỳ (không OOM, không block HTTP).
   - Tạo wrapper `_write_audit_event_safe(payload)` chạy trong `audit_executor`: luôn gọi `close_old_connections()` trong khối `try ... finally` quanh `AuditEvent.objects.create(**payload)` để thread pool không giữ connection chết/tràn PgBouncer.
4. **Dọn bảng `ops_audit_auditevent` (tách riêng thành Ops Task off-peak, không chặn PR code):**
   - Viết management command hoặc SQL runbook archive/purge `action='access'` cũ hơn `90 ngày` theo batch `10.000` row/lần, và `DROP INDEX CONCURRENTLY` các index `_like` dư thừa nếu xác nhận trên Postgres staging không có query `LIKE 'foo%'` cần `varchar_pattern_ops`.

### D-PERF-03 — Hợp đồng Tối ưu Query & Cache (Chống O(N) & Stale Cache)
1. **Whale Feed (`build_whale_feed_payload`, `native_views.py:378-471`):**
   - **Tách 2 queryset:** `base_qs` (chỉ lọc `symbol`, `whale_tick:`, `min_value`, `session_date`/`from_dt`/`to_dt`, **KHÔNG** lọc `cursor`) và `page_qs` (kế thừa `base_qs`, lọc thêm `cursor`, `.order_by('-executed_at', '-pk')[:limit + 1]`).
   - **Tính `summary`, `updated_at`, `revision` bằng 1 DB Aggregate Query trên `base_qs`** (dùng `Sum('matched_value', filter=Q(...))` cho 6 ô `whale_buy/sell`, `shark_buy/sell`, `small_buy/sell`, và `Max('executed_at')`). `buy_value = whale_buy + shark_buy + small_buy` (và tương tự `sell_value`) — **tuyệt đối không** gọi `list(per_tick)`!
   - **Cache Redis:**
     - Lưu version token `core:whale_rev:{symbol}` (TTL 30s) và chủ động bump/delete trong `_bulk_write_whale_canonical` (`signal_intelligence/tasks.py`) khi có tick mới.
     - Cache toàn payload theo key `core:whale_feed:v1:{symbol}:{rev}:{scope_hash}:m{min_value}:l{limit}:c{cursor_hash}` với **TTL = 20s** (khi cửa sổ chạm hôm nay) hoặc **120s** (nếu `to_dt < localdate()`). Fail-open về DB nếu Redis lỗi.
     - Cache riêng `alerts[]` theo key `core:whale_alerts_top:{symbol}:{alert_limit}:{rev}` (TTL 20s).
   - **Chuẩn hóa `limit`:** Nếu `limit > 1000` (hoặc `<= 0` / không phải số nguyên), trả **`400 LIMIT_EXCEEDED` / `INVALID_LIMIT`** đúng `DECISION` D3 (kiểm tra test hiện có trước khi đổi; nếu không test nào mong đợi clamp im lặng >1000 thì áp dụng `400`).
2. **Whale Buckets (`build_whale_buckets`, `native_views.py:492-587`):**
   - **Bound mặc định khi thiếu `from`/`to`:** `4h` → `30 ngày` gần nhất; `1D` → `90 ngày` gần nhất; `1W` → `365 ngày` gần nhất. Nếu caller truyền range > `365 ngày`, clamp `d_from = max(d_from, d_to - 365 days)` (giữ backward compatibility).
   - **Đẩy filter `session_date__range=(d_from, d_to)` vào `WhaleAlertCanonical` queryset** và bỏ `'price'` khỏi `.values('side', 'matched_value', 'executed_at')`.
   - **Aggregate trên DB khi có thể, hoặc cache Redis bắt buộc:** key `core:whale_buckets:v1:{symbol}:{window}:{d_from}:{d_to}:{min_value}:{rev}`, **TTL = 30s** (nếu `d_to >= localdate()`) / **300s** (lịch sử).
3. **Whale Feed Aggregate (`RealtimeWhaleFeedAggregateView`, `native_views.py:1156-1616`):**
   - Gắn `throttle_classes = [MarketDataThrottle]`.
   - **Giữ nguyên** bộ lọc `WhaleAlertCanonical` (không thêm `whale_tick:` để không vỡ `COMPAT001`).
   - **Cache kết quả truy vấn (KHÔNG cache `entitlements`):** tách hàm pure tạo `(results, next_cursor, has_more, weights_version)` và cache khi `scope_source == 'kwarg'` hoặc `scope == 'custom'` (key gồm `symbols`, `session_date`, `window`, `sort`, `limit`, `cursor`), **TTL = 15s**. `_build_entitlements(request)` luôn chạy theo từng request user. (Với `scope in ('watchlist', 'tracked')`, không cache chung cross-user.)
4. **CVD (`SessionFactsCvdView` & `_get_materialized_session_facts`, `market_serving/views.py`):**
   - Sửa `views.py:59` thành `today = dj_timezone.localdate()`.
   - Gộp 2 query ở `_get_materialized_session_facts` (`:61-65`) thành **1 query**: `SessionFacts.objects.filter(symbol=normalized_symbol, session_date__lte=today).order_by('-session_date').first()`.
   - Cache metadata `(session_date, revision, cvd_normalized, whale_net_flow, total_buy_volume, total_sell_volume, computed_at)` tại key `core:cvd_meta:v1:{symbol}:{trade_date or 'latest'}` (**TTL = 15s**) và cập nhật/xóa key này ngay trong `compute_session_facts_for_all_active` khi upsert `SessionFacts` ⇒ cache hit tốn **0 DB query**, max lag nếu miss invalidation <= 15s.
5. **Whale Analytics Snapshot (`PortfolioWhaleAnalyticsView`, `user_workspace/portfolio_analytics_views.py:2749`):**
   - Gắn `throttle_classes = [MarketDataThrottle]`.
   - Lọc `alert__source_ref__startswith='whale_tick:'` (xác nhận trước với `test_portfolio_whale_analytics_compat.py` và `test_portfolio_whale_analytics_native.py` xem fixture có `whale_tick:` chưa — nếu fixture test dùng `source_ref` khác thì giữ nguyên filter hiện hữu ở view này và chỉ tối ưu cache + query!).
   - Cache response theo `(symbol, timeframe, resolved_trade_date, compact, include_baseline, limit)` với **TTL = 15s** (hoặc kẹp `whale_rev`).

### D-PERF-04 — Migration Index An toàn (Tuân thủ L-M01, L-M02, L-M04, L-B01, L-B03)
1. **Cấm đặt số migration bằng tay.** Trước khi chạy `makemigrations`, bắt buộc đồng bộ đúng HEAD `dev` (`signal_intelligence` hiện tại là `0005_advisorysignalevent_marketanomalyevent_and_more`).
2. **Index cần thêm trên `signal_intelligence/models.py`:**
   - `WhaleAlertCanonical.Meta.indexes`:
     - `models.Index(fields=['symbol', 'executed_at'], name='sig_whale_sym_exec_idx')`
     - `models.Index(fields=['symbol', 'session_date', 'matched_value'], name='sig_whale_sym_dt_val_idx')`
     - `models.Index(fields=['symbol', 'matched_value'], name='sig_whale_sym_val_idx')` (phục vụ `sort=matched_value` trên `window != session`)
   - `UnifiedAlert.Meta.indexes`:
     - `models.Index(fields=['symbol', 'triggered_at'], name='sig_unif_sym_trig_idx')`
3. **Bắt buộc dùng `AddIndexConcurrently` + `atomic = False`** (theo đúng mẫu có sẵn tại `service_ops/migrations/0016_runlog_lookup_indexes_concurrently.py`):
   - Sinh migration bằng `makemigrations`, sau đó chuyển các operation `AddIndex` sang `django.contrib.postgres.operations.AddIndexConcurrently` và đặt `atomic = False` trên `class Migration`.
   - Kiểm tra `makemigrations --check --dry-run` trả exit `0` ("No changes detected") sau khi chỉnh `AddIndexConcurrently`.
   - Vì dùng `CONCURRENTLY`, không lock bảng khi deploy, nhưng vẫn khuyến nghị chạy migration vào giờ thấp điểm (ngoài 09:00–15:00 ICT) và có bước kiểm tra `pg_indexes` không có index `INVALID`.

### D-PERF-05 — Materializer & Freshness Pipeline
1. **Sửa `session_facts_engine.py`:**
   - Dòng `:325`: đổi `now().date()` thành `dj_timezone.localdate()`.
   - Dòng `:358-393`: bọc `SessionFacts.objects.update_or_create` + `SessionFactsBucket.objects.filter(...).delete()` + `bulk_create(...)` trong `with transaction.atomic():`.
   - **Dirty-check chống ghi thừa 24/7:** trước khi xóa/tạo lại bucket cho 1 `symbol`, query 1 dòng `WhaleAlertCanonical.objects.filter(symbol=symbol, session_date=target_date, alert__source_ref__startswith='whale_tick:').aggregate(latest=Max('executed_at'), cnt=Count('pk'))`. Nếu `facts_obj` đã tồn tại (`not facts_obj.stale`) và `facts_obj.computed_at >= latest` và có bucket trong `SessionFactsBucket` → **skip** symbol đó (và **không** gọi `refresh_global_symbol_coverage`).
   - **Chuẩn hóa bucket timezone `4h`/`1D`:** kiểm tra test `test_session_facts_api.py` trước; chuyển `executed_at` qua `dj_timezone.localtime(executed_at)` trong `_compute_session_facts_from_rows` (`:133`) để `1D` floor đúng `00:00:00+07:00` và lưu test fail-before (nếu không phá test cũ).
2. **Sửa `signal_intelligence/tasks.py` & `materializers.py` & `settings.py`:**
   - Rotation chống bỏ đói symbol ngoài top-500 (`tasks.py:25,106-111`): giữ ưu tiên top-250 symbol có nhiều tick nhất, 250 slot còn lại xoay vòng theo offset Redis (`sig:whale_detect:offset:{session_date}`, TTL 86400) qua toàn bộ symbol còn lại của phiên.
   - Tăng `_MAX_ALERTS_PER_RUN` (`materializers.py:18`) từ `30` lên `200` (hoặc lọc thêm `unified_alert__isnull=True` ưu tiên row chưa sync để tránh quét lặp 30 row cũ mãi!).
   - Thêm `'expire_seconds': 300` cho `materialize-session-facts-5m`, `detect-whale-alerts-5m`, `detect-order-flow-5m`, `materialize-whale-feed-5m`, và `'expire_seconds': 120` cho `materialize-unified-alerts-signal-2m` trong `settings.py:667-671,855-883`.
   - Tăng worker queue `analytics_heavy` trên staging lên `--concurrency=4` (trong cấu hình compose/deploy worker).
3. **Observability Freshness (additive):**
   - Thêm `data_as_of` (ISO `+07:00` của tick/whale mới nhất, `null` nếu empty) và `freshness_seconds` (`max(0, int((now - data_as_of).total_seconds()))`, `null` nếu empty) vào response của `SessionFactsCvdView` (cả nhánh empty lẫn nhánh data) và `build_whale_feed_payload`.

### D-PERF-06 — Frontend Deduplication & Transport Cache
1. **Dùng chung 1 adapter/transport cache:** trong `useStockDetailPageModel.js:12-17`, bỏ `createCoreApiAdapter` riêng và dùng `defaultCoreApiAdapter` (`coreApiAdapter.js:169`) (chỉ tạo mới nếu `env?.getToken` được truyền tường minh khác mặc định — e.g. trong unit test).
2. **Thêm TTL memory cache + `AbortController` vào `packages/web/src/adapters/core/transport.js`:**
   - `coreGet(path, options = {})` nhận `ttlMs` (mặc định `0` để an toàn tuyệt đối cho auth/portfolio/stateful GET) và `signal` (`AbortSignal` truyền vào `fetch`). Lưu ý: nếu request có `signal`, **không** gắn chung vào `inflightGetCache` không-signal để tránh 1 caller abort làm hỏng caller khác (chỉ share inflight cho các caller không truyền signal, hoặc tách bucket).
   - Bật `ttlMs: 15_000` (15s) trong `packages/web/src/adapters/core/market.js` cho các read-only market endpoints (`getSessionFactsCvd`, `getStockOrderFlow`, `getWhaleAnalyticsSnapshot`, `getWhaleFeedAggregate`, `getDarkMoneyHistory`).
3. **Loại bỏ duplicate requests ở Stock Detail & WhaleBubbleChart:**
   - `useStockDetailPageModel.js:159-169`: **bỏ `activeTimeframe`** khỏi dependency array của `useEffect` gọi `loadBlocking()` (giữ `[env, symbol, loadBlocking]`).
   - `WhaleBubbleChart.jsx:629-646,674-708`: thêm prop `orderFlowSignals` (optional) từ `useStockDetailPageModel` (hoặc dùng `window: '1h'` khớp `DEFAULT_ORDER_FLOW_WINDOW` để ăn chung TTL/inflight cache 15s) và chỉ tự fetch khi prop không được truyền; khi `StockDetailPage` render `WhaleBubbleChart` ở chế độ non-controlled, truyền `timeframe="1h"` hoặc data từ model để triệt tiêu request trùng `30m` + `compact=1`.
   - `WatchlistDetailPanel.tsx:66-71`: gọi `getWhaleFeedAggregate` trước; chỉ gọi fallback `getWhaleAnalyticsSnapshot` khi `whaleRes` lỗi hoặc trả mảng rỗng (không bắn song song cả 2 mỗi lần click dòng watchlist!).
   - `PortfolioContext.js:612-625`: giữ nguyên thứ tự nếu `fetchPortfolios` phụ thuộc `syncAuthState` set tenant/user state, **hoặc** chạy `Promise.all([syncAuthState, fetchPortfolios])` nếu `fetchPortfolios` chỉ cần `accessToken` (kiểm tra thân hàm `fetchPortfolios` khi code; chỉ song song hóa nếu 0 dependency).
4. **Chống mất trailing slash:** thêm unit test trong `packages/web` verify mọi URL builder trong `packages/web/src/adapters/core/market.js` đều kết thúc bằng `/` (trước `?query`), và chạy kiểm tra `core-route-manifest.json`.

### D-PERF-07 — Non-Goals (Không được làm trong đợt này)
- Không xây endpoint tick-based mới (theo D1/D4 của `DECISION_WHALE_CVD_API_CONTRACT_20261124.md`).
- Không cam kết SLA `<1s` từ thời điểm khớp lệnh sàn.
- Không sửa bundle/chunk của widget chart (`VNStockChartPanel` không phải nút thắt).
- Không sửa path `/core/v1/advisory/latest/{symbol}/` hay `/core/v1/billing/subscription`.

---

## 3. Kế hoạch thực thi chi tiết (Execution Plan & Handoff Task Table)

Thứ tự bắt buộc: **Phase 0 (Systemic)** → **Phase 1 (DB Indexes + Hot-path Endpoints)** → **Phase 2 (CVD + Materializer + Freshness)** → **Phase 3 (Frontend)** → **Phase 4 (Verification & Evidence)**.
*Ghi chú quy trình repo:* Trước khi code từng nhóm, mở claim trong `docs/CLAIMS.md` + nhánh riêng (`feat/perf-openapi-cvd-whale`), viết test **fail-before** trước khi sửa logic (L-V04), chạy full test trên **Postgres riêng** (L-B01, tuyệt đối không dùng SQLite), và kiểm `git diff --numstat`.

| Task | Phase | Priority | Owner | Files chính (exact paths) | Chi tiết thay đổi bắt buộc | Test fail-before & AC |
|---|---|---|---|---|---|---|
| **T-01** | P0 | **P0** | Infra / BE | `packages/core/backend/entrypoint.sh`, `portainer-stack-vninvest.yml` (hoặc compose staging env) | Đổi `:8100` từ `daphne` sang `gunicorn vninvest_core.wsgi:application --worker-class gthread --workers 2 --threads 8 --timeout 120 --graceful-timeout 20 --keep-alive 5`. Giữ `daphne` trên `:8101` cho WS. Đảm bảo `analytics_heavy` worker `--concurrency=4`. | Staging probe: `auth/me` < 300ms, `overview` < 800ms; 10 request song song không xếp hàng tuần tự; WS `:8101` và SSE stream vẫn hoạt động. |
| **T-02** | P0 | **P0** | Backend | `packages/core/backend/src/ops_audit/middleware.py`, `ops_audit/tests/test_async_audit_write.py` | (1) Skip `OPTIONS`/`HEAD`, `/health*`, `/api/health*`, `/core/v1/health*`, `/metrics*`, `/static/`, `/favicon.ico`, và unauthenticated `GET`/`HEAD` 401 ngoài `/auth/`. (2) Bound `_pending_futures` (`_PENDING_MAX=500`). (3) Bọc `close_old_connections()` trong worker thread `audit_executor`. | Unit test verify `/metrics/`, `/core/v1/health/`, `OPTIONS`, `GET 401` không gọi `audit_executor.submit`; `POST /core/v1/auth/` và `GET /core/v1/session-facts/...` (authenticated) vẫn ghi `AuditEvent` cho `ApiCallRollup`. |
| **T-03** | P1 | **P0** | Backend | `packages/core/backend/src/signal_intelligence/models.py`, `signal_intelligence/migrations/0006_*.py` (sinh từ `makemigrations`) | Thêm 3 index trên `WhaleAlertCanonical` (`['symbol', 'executed_at']`, `['symbol', 'session_date', 'matched_value']`, `['symbol', 'matched_value']`) + 1 index trên `UnifiedAlert` (`['symbol', 'triggered_at']`). Chuyển migration sinh ra thành `AddIndexConcurrently` + `atomic = False`. | `makemigrations --check --dry-run` = exit 0; `migrate` sạch trên Postgres; `EXPLAIN ANALYZE` chứng minh Index Scan cho whale feed, whale feed aggregate, và `UnifiedAlert` top-50. |
| **T-04** | P1 | **P0** | Backend | `packages/core/backend/src/market_serving/native_views.py`, `signal_intelligence/tasks.py`, `market_serving/tests/test_native_views.py` | Refactor `build_whale_feed_payload`: tách `base_qs` & `page_qs`; tính `summary` + `updated_at`/`revision` bằng **1 DB aggregate query trên `base_qs`** (fix luôn bug `summary` sai từ page 2!); thêm Redis cache key kèm `whale_rev:{symbol}` (TTL 20s/120s) + bump revision trong `_bulk_write_whale_canonical`; cache `alerts` top-N; gán `throttle_classes = [MarketDataThrottle]` cho `RealtimeWhaleFeedView`; trả `400 LIMIT_EXCEEDED` nếu `limit > 1000`. | Test fail-before: page 2 (`?cursor=...`) giữ nguyên `summary` & `revision` toàn phiên; `assertNumQueries` hằng số O(1) bất kể số row trong phiên (vd. 500 row = <= 4 query); test `429` throttle & `400` limit > 1000. |
| **T-05** | P1 | **P0** | Backend | `packages/core/backend/src/market_serving/native_views.py`, `market_serving/tests/test_native_views.py` | Refactor `build_whale_buckets`: default range `4h=30d, 1D=90d, 1W=365d`, hard-clamp max `365d`; push `session_date__range` lên `WhaleAlertCanonical`; bỏ cột `'price'` thừa; thêm Redis cache TTL 30s/300s. | Test fail-before: gọi bare URL `?window=1D` không quét quá 90 ngày; cache hit không query DB; giữ nguyên `dominance='neutral'` ở empty buckets. |
| **T-06** | P1 | **P0** | Backend | `packages/core/backend/src/market_serving/native_views.py`, `packages/core/backend/src/user_workspace/portfolio_analytics_views.py`, tests tương ứng | (1) `RealtimeWhaleFeedAggregateView`: gán `MarketDataThrottle`, cache `results/has_more/next_cursor` (TTL 15s, **tách `entitlements` per-request**, không cache cross-user cho `watchlist/tracked`), xóa dead code `:1205-1242, :1411`. (2) `PortfolioWhaleAnalyticsView`: gán `MarketDataThrottle`, cache snapshot Redis TTL 15s (check compat fixture trước khi đụng filter `source_ref`). | Test verify user A (free) và user B (enterprise) gọi cùng cache không bị rò `entitlements`; `assertNumQueries` = 0 trên cache hit ở `whale-analytics` và `whale-feed-aggregate`. |
| **T-07** | P2 | **P1** | Backend | `packages/core/backend/src/market_serving/views.py`, `packages/core/backend/tests/test_session_facts_api.py` | Sửa `views.py:59` thành `localdate()`; gộp `_get_materialized_session_facts` thành 1 query (`session_date__lte=today`); cache metadata `(session_date, revision, summary)` TTL 15s tại `core:cvd_meta:v1:...` để cache hit = 0 DB query; thêm `data_as_of` + `freshness_seconds`. | Test fail-before: query `SessionFactsCvdView` khi 00:30 ICT dùng đúng `localdate`; cache hit lần 2 tốn **0 SQL queries** (`assertNumQueries(0)`). |
| **T-08** | P2 | **P1** | Backend | `packages/core/backend/src/market_serving/session_facts_engine.py`, `signal_intelligence/tasks.py`, `signal_intelligence/materializers.py`, `vninvest_core/settings.py` | (1) `session_facts_engine.py`: `localdate()` ở `:325`; `transaction.atomic()` quanh delete+bulk_create; dirty-check skip symbol không có tick mới; localtime trước `_floor_bucket` (verify test `1D`/`4h`). (2) `tasks.py`: round-robin offset cho symbol ngoài top-250. (3) `materializers.py`: `_MAX_ALERTS_PER_RUN = 200` + lọc `unified_alert__isnull=True`. (4) `settings.py`: thêm `expire_seconds` cho beat `session-facts-5m`, `detect-whale-alerts-5m`, `detect-order-flow-5m`, `materialize-whale-feed-5m`, `materialize-unified-alerts-signal-2m`. | Unit test: `compute_session_facts_for_all_active` lần 2 khi không có tick mới phải skip (`upserted == 0` hoặc `buckets_rewritten == 0`); rotation test cover >500 symbols qua 2 lần chạy. |
| **T-09** | P3 | **P1** | Frontend | `packages/web/src/adapters/core/transport.js`, `packages/web/src/adapters/core/market.js`, `packages/web/src/features/stock-detail/hooks/useStockDetailPageModel.js`, `packages/web/src/components/WhaleBubbleChart.jsx`, `packages/web/src/pages/watchlist/components/WatchlistDetailPanel.tsx`, `packages/web/src/context/PortfolioContext.js` | (1) Dùng `defaultCoreApiAdapter` trong `useStockDetailPageModel.js`. (2) Thêm `ttlMs` cache (15s cho market reads) + `AbortController` ở `transport.js`. (3) Xóa `activeTimeframe` khỏi `loadBlocking` deps (`:169`). (4) Bỏ fetch trùng ở `WhaleBubbleChart` (nhận prop hoặc cùng window `1h`) và `WatchlistDetailPanel` (fallback tuần tự khi rỗng/lỗi). (5) Kiểm `PortfolioContext` bootstrap song song hóa nếu an toàn. (6) Test chặn thiếu trailing slash ở `market.js`. | Component tests (`useStockDetailPageModel`, `WhaleBubbleChart`, `WatchlistDetailPanel`, `transport` TTL/abort, `market.js` trailing-slash test) đều xanh; network `/stocks/VIC` không còn request trùng `order-flow` / `whale-analytics`. |
| **T-10** | P4 | **P2** | Ops / DBA | Runbook SQL / `ops_audit` management command | (Tách khỏi critical path code) Archive & purge `ops_audit_auditevent` `action='access'` > 90 ngày theo batch 10k; kiểm tra & `DROP INDEX CONCURRENTLY` các index `_like` thừa trên `ops_audit_auditevent`. | Size bảng `ops_audit_auditevent` giảm rõ rệt; `ApiCallRollup` không mất dữ liệu tổng hợp. |
| **T-11** | P4 | **P1** | QA / Lead | `docs/evidence/` | Chạy full validation sau khi merge từng phase (xem §4). | Đạt toàn bộ ngưỡng SLO ở §4. |

---

## 4. Cổng kiểm thử & Tiêu chí nghiệm thu (Verification Gates & SLOs)

Mọi kết quả dưới đây chỉ được báo **PASS** sau khi chạy thật trên bản code cuối (cấm suy diễn từ audit tĩnh):

1. **Backend Gate (Postgres riêng — tuân thủ L-B01, L-B02):**
   - `python src/manage.py makemigrations --check --dry-run` → exit `0` ("No changes detected").
   - `python src/manage.py test ops_audit market_serving signal_intelligence user_workspace tests` → 100% PASS, 0 skipped assertions.
   - `node scripts/check-lessons.mjs` → 0 lỗi.
2. **DB Plan Gate (trên staging Postgres sau T-03):**
   - Chạy `EXPLAIN (ANALYZE, BUFFERS)` cho 4 query nóng: `build_whale_feed_payload` (page 1 + summary aggregate), `build_whale_buckets`, `RealtimeWhaleFeedAggregateView`, và `UnifiedAlert[:50]`. Xác nhận **không còn `Seq Scan`** trên `WhaleAlertCanonical`/`UnifiedAlert` và execution time mỗi query < 20ms.
   - Xác nhận `SELECT indexrelid::regclass, indisvalid FROM pg_index WHERE NOT indisvalid;` trả **0 dòng** sau `AddIndexConcurrently`.
3. **Frontend Gate:**
   - `node packages/web/scripts/check-multi-agent.mjs` → 0 lỗi.
   - `npm run test:components` (bao gồm test mới cho `transport` TTL/abort, trailing slash `market.js`, `useStockDetailPageModel`, `WhaleBubbleChart`, `WatchlistDetailPanel`) + `npm run build`.
4. **Staging E2E & Load Gate (trên staging sau T-01..T-09):**
   - Chạy `diag-stock-load2.mjs` (Playwright `/stocks/VIC`) và `curl` đối chứng, lưu log vào `docs/evidence/`:
     - `GET /core/v1/auth/me/` < **300ms** (p95)
     - `GET /core/v1/session-facts/VIC/cvd/?window=1h` < **150ms** (cache hit < 50ms)
     - `GET /core/v1/realtime/whale-feed/VIC/?limit=50` < **250ms** (cache hit < 50ms)
     - `GET /core/v1/realtime/whale-feed-aggregate/VIC/?limit=50` < **250ms**
     - `GET /core/v1/workspace/whale-analytics/VIC/?timeframe=1h` < **300ms** (gọi **1 lần**, không lặp `compact=1`)
     - Tổng thời gian render biểu đồ `/stocks/VIC` giảm từ **~30s** xuống **< 4s**.
   - Load test `infra/load-tests/api-load.js` (`k6`): p95 toàn tuyến < 500ms với 20–50 VU, error rate 5xx = 0%, 429 throttle kích hoạt đúng ngưỡng khi vượt `120/min`.
   - Freshness check: đo chênh lệch `now - data_as_of` cho symbol hot trong giờ giao dịch <= **360s** (hydrate 300s + materializer cycle).
