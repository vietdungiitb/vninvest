# AUDIT — OpenAPI CVD realtime & Whale alert trả dữ liệu chậm (performance)

- **Ngày audit:** 2026-12-06
- **Phạm vi:** OpenAPI endpoints phục vụ biểu đồ/overlay CVD realtime và whale alert:
  - `GET /core/v1/session-facts/{symbol}/cvd/` (`SessionFactsCvdView`)
  - `GET /core/v1/realtime/whale-feed/{symbol}/` (`RealtimeWhaleFeedView`, `build_whale_feed_payload`, `build_whale_buckets`)
  - `GET /core/v1/realtime/whale-feed-aggregate/{symbol}/`
  - Luồng dữ liệu liên quan: IntradayTick → detect whale → WhaleAlertCanonical → SessionFacts/SessionFactsBucket → API; frontend callsites/fan-out.
- **Phương pháp:** audit tĩnh codebase + đối chiếu 3 subagent độc lập (backend performance, materialization pipeline, frontend fan-out). Không chạy code/DB. Mọi khẳng định kèm `file:line`.
- **Tài liệu liên quan đã đọc:** `docs/AUDIT_STOCK_DETAIL_SLOW_LOAD_20261121.md`, `docs/AUDIT_BE_REQUEST_WHALE_CVD_REALTIME_2026-11-24.md`, `docs/DECISION_WHALE_CVD_API_CONTRACT_20261124.md`.
- **Kết luận ngắn:** chậm **không chỉ do endpoint CVD/whale**, mà do 3 lớp chồng lên nhau: (1) systemic backend (audit middleware + Daphne 2 worker) làm mọi request 5–12s; (2) endpoint whale feed **O(N) in-memory** + thiếu cache/index; (3) frontend fan-out trùng request + waterfall. Materialization lag 5–15 phút làm dữ liệu “realtime” thực chất là near-realtime theo batch.

## 1. As-Is data flow

1. `IntradayTick` (`market_data/models.py:285-310`, `side` là aggressor thật) được hydrate mỗi 300s (`settings.py:769-774`).
2. `detect_and_store_global_whale_alerts` mỗi 300s (`settings.py:855-859`) → `OrderFlowEvent` + `WhaleAlertCanonical` (per-tick `whale_tick:`).
3. `materialize_whale_feed_aggregate` mỗi 300s (`settings.py:870-874`) → thêm aggregate rows vào `WhaleAlertCanonical`.
4. `materialize_session_facts` mỗi 300s (`settings.py:667-671`) → `SessionFacts` + `SessionFactsBucket` từ per-tick rows.
5. `materialize_unified_alerts` (signal) mỗi 120s (`settings.py:879-883`) → `UnifiedAlert`.
6. API đọc read model + cache Redis TTL 30s (CVD) hoặc không cache (whale feed).

## 2. Bằng chứng chậm (đã đo ở staging)

Từ `docs/AUDIT_STOCK_DETAIL_SLOW_LOAD_20261121.md:23-44`:
- `/core/v1/session-facts/VIC/cvd?window=1h` (thiếu slash) = **301 mất 8.697ms**.
- `/core/v1/session-facts/VIC/cvd/?window=1h` = **200 mất 3.013ms**.
- `/core/v1/realtime/whale-feed-aggregate/VIC/?limit=50` = **9.569ms**.
- `/core/v1/stock-management/stocks/VIC/order-flow/?window=1h` = **9.544ms**.
- `auth/me` = **4.826ms**, `overview` = **11.710ms**.

Root cause hệ thống đã xác nhận (`AUDIT_STOCK_DETAIL_SLOW_LOAD_20261121.md:74-91`):
- `ops_audit/middleware.py:35-39,74`: mỗi request ghi `AuditEvent` vào bảng 819MB/12 index; INSERT ~0.3–0.6s.
- `settings.py:236`: `CONN_MAX_AGE` mặc định 60s (đã xác nhận container = 0 ở phiên trước).
- Chỉ 2 tiến trình daphne (`docker top`) → sync middleware/ORM chặn event loop, request xếp hàng.

## 3. Findings chi tiết

### F-01 (P0) Systemic: audit middleware chặn mọi request
- **file:line:** `ops_audit/middleware.py:35-39,74`; `ops_audit/middleware.py:25-28,52-54`.
- **Thực tế:** ghi AuditEvent cho mọi request, kể cả 401/health; bảng 1.37M dòng/819MB/12 index; `_pending_futures` deque không backpressure.
- **Tác động:** ~0.3–0.6s/request, nhân lên khi frontend fan-out 10–15 request.
- **Fix:** giới hạn ghi audit (chỉ write/sensitive), async queue/Celery, archive/partition bảng, bỏ index `_like` thừa.

### F-02 (P0) Systemic: Daphne worker thiếu
- **file:line:** `settings.py:236`; bằng chứng `docker top` 2 daphne (audit trước).
- **Tác động:** sync middleware + ORM trong ASGI event loop → xếp hàng.
- **Fix:** tăng worker daphne và/hoặc đưa sync middleware vào threadpool (`sync_to_async`).

### F-03 (P0) Whale feed payload O(N) in-memory, không cache
- **file:line:** `native_views.py:378-472` (`build_whale_feed_payload`), đặc biệt `all_rows = list(per_tick)` `:418`, summary loop `:421-424`, `max(...)` `:458`, alert query `:447-448`.
- **Thực tế:** materialize toàn bộ per-tick của session vào RAM, tính summary trong Python, không DB pagination/cache.
- **Tác động:** symbol hoạt động có thể hàng nghìn dòng; latency tăng tuyến tính; memory pressure.
- **Fix:** DB-level slicing + aggregate (Sum/Count), cache Redis keyed by symbol/session/cursor/min/limit TTL 30–60s, thêm throttle.

### F-04 (P0) Whale buckets mặc định 365 ngày, không cache
- **file:line:** `native_views.py:492-587` (`build_whale_buckets`), `list(qs.values(...))` `:517`, default range `d_from = today - 365` `:543`, `d_to = today` `:544`, 2 `DailyPrice` query `:546-549,563-564`.
- **Tác động:** payload rất lớn cho window 4h/1W; không cache.
- **Fix:** mặc định theo `from/to` hoặc session hiện tại; giới hạn range; cache keyed by symbol/window/from/to/min TTL 60s.

### F-05 (P1) Thiếu index cho truy vấn whale
- **file:line:** `signal_intelligence/models.py:95` (`executed_at` không `db_index`); `:101-104` indexes `(symbol, session_date, side)`, `(is_dark_flow, executed_at)`; `:67-70` UnifiedAlert indexes.
- **Thực tế:** query filter/order by `executed_at` (`native_views.py:389,402-403,513-515`) và `UnifiedAlert.filter(symbol).order_by('-triggered_at')` (`:447`) không được composite index `(symbol, triggered_at)` / `(symbol, executed_at)`.
- **Fix:** migration thêm index `(symbol, executed_at)` và `(symbol, session_date, matched_value)` cho WhaleAlertCanonical; `(symbol, triggered_at)` cho UnifiedAlert. (Cần makemigrations, không đặt số tay.)

### F-06 (P1) CVD fallback 2 query tuần tự + cache key theo revision
- **file:line:** `views.py:53-66` (`_get_materialized_session_facts`), `:75-88` (`_get_materialized_session_fact_buckets`), `:404-407` (cache key versioned), `:283` TTL 30s.
- **Thực tế:** khi không có trade_date, query today rồi fallback `order_by('-session_date')`; cache key theo `computed_at` timestamp nên invalidation tốt nhưng fallback có thể trộn session.
- **Fix:** gộp thành 1 query `filter(symbol).order_by('-session_date')[:1]` (hoặc today-first với Q); thêm cache cho fallback; giữ version key.

### F-07 (P1) Materializer CVD recomputes 6 windows + delete/bulk insert mỗi 5 phút
- **file:line:** `session_facts_engine.py:247-268` (`_build_bucket_rows`), `:374-392` (delete + bulk_create), `:403-416` (coverage refresh per symbol).
- **Tác động:** write amplification; partial failure risk (delete rồi insert); CPU spikes trên `realtime_prefetch` queue.
- **Fix:** transactional replace; chỉ materialize window được request hoặc hot set; giảm tần suất coverage refresh; cân nhắc incremental update thay vì full recompute.

### F-08 (P1) Freshness lag 5–15 phút + caps không rotate
- **file:line:** `settings.py:667-671,855-859,870-874,879-883`; `signal_intelligence/tasks.py:25,106-111` (cap 500 symbols, no rotation); `signal_intelligence/materializers.py:18,794-795` (cap 30 whale rows).
- **Thực tế:** detect 300s + whale feed 300s + session facts 300s + unified 120s; symbols ngoài top-500 ticks có thể không được xử lý trong một run; whale feed chỉ refresh 30 rows/run.
- **Fix:** tăng worker concurrency cho `analytics_heavy`; round-robin/cursor cho detect; tăng cap whale feed; thêm `expire_seconds` cho beat entries (hiện chỉ warm có 600s); cân nhắc event-driven materialization per symbol khi có tick mới (phức tạp, optional).

### F-09 (P1) Frontend fan-out trùng request + waterfall
- **file:line:** `useStockDetailPageModel.js:123-132,172-200`; `WhaleBubbleChart.jsx:629-640,681-688`; `WatchlistDetailPanel.tsx:66-71`; `useWhaleAnalyticsData.js:71,100,158-184`; `Header.tsx:93-97`.
- **Thực tế:** whale analytics snapshot gọi 2 lần (compact 0/1, timeframe 1h/session); order flow gọi 2 lần (30m/1h); chart có spinner riêng; bootstrap tuần tự; polling 30s; adapter instances không share inflight cache.
- **Fix:** share adapter/React Query cache; truyền data qua props; hủy request trùng; progressive rendering; AbortController; TTL cache 30s trong transport.

### F-10 (P1) Trailing slash CVD đã sửa nhưng cần giữ chuẩn
- **file:line:** `market.js:293-301` (slash-terminated), `transport.js:429-435` (chỉ retry 401).
- **Thực tế:** thiếu slash gây 301 mất 8.7s (đã fix). Các route whale đã slash-terminated `market.js:263,278,400,457`.
- **Fix:** lint/contract test bắt buộc trailing slash cho mọi core route; thêm retry có kiểm soát cho 5xx/network.

### F-11 (P2) Throttle không nhất quán
- **file:line:** `RealtimeWhaleFeedView` `:603` không khai `throttle_classes`; `views.py:173,366` dùng `MarketDataThrottle` 120/min; `settings.py:399,405` user 1000/h, realtime_data 120/min.
- **Fix:** gán `throttle_classes = [MarketDataThrottle]` (hoặc realtime bucket) cho whale feed view.

### F-12 (P2) Data honesty / contract
- **file:line:** `session_facts_engine.py:38,221` (dark_flow là proxy); `:122-127,163-165` (buy/sell volume thực chất là VND); `:107-113` (chỉ per-tick rows); `materializers.py:806-813,925-928` (aggregate rows với executed_at = run time); `session_facts_engine.py:138-144` (UNKNOWN side vẫn cộng vào total).
- **Fix:** gắn `unit: "vnd"` (đã có ở CVD), label `data_quality` rõ ràng, tài liệu proxy; xử lý unknown side nhất quán; tránh double-count aggregate rows trong UnifiedAlert.

## 4. Ưu tiên xử lý

1. **P0 systemic (F-01, F-02):** audit middleware + Daphne. Mang lại ~70–80% cải thiện.
2. **P0 endpoint whale (F-03, F-04):** bỏ O(N) in-memory + cache.
3. **P1 DB/index (F-05) + CVD (F-06, F-07).**
4. **P1 freshness (F-08) + frontend (F-09, F-10).**
5. **P2 (F-11, F-12).**

## 5. Giải pháp đề xuất (implementation plan)

### Phase 0 — Systemic (Owner infra/backend)
- Sửa `ops_audit/middleware.py`: chỉ ghi audit cho request thay đổi trạng thái/nhạy cảm; đưa INSERT sang queue/Celery; archive bảng cũ; bỏ index `_like` thừa.
- Tăng Daphne worker (2→N) hoặc tách sync middleware vào threadpool.
- **AC:** `auth/me` < 500ms, `overview` < 1s trên staging (đo bằng curl/Playwright).

### Phase 1 — Whale feed hot path (Owner backend)
- Thêm index migration (không đặt số tay) cho WhaleAlertCanonical/UnifiedAlert.
- Refactor `build_whale_feed_payload`: DB slicing + aggregate summary + cache Redis.
- Refactor `build_whale_buckets`: default range theo request/session; cache.
- Gán throttle cho `RealtimeWhaleFeedView`.
- **AC:** whale feed p95 < 1s; `assertNumQueries` không tăng tuyến tính với số row.

### Phase 2 — CVD + materializer (Owner backend)
- Tối ưu `_get_materialized_session_facts` (1 query).
- Transactional replace bucket; giảm recompute 6 windows nếu có thể.
- Freshness: round-robin detect, tăng cap whale feed, thêm `expire_seconds`, worker concurrency.
- Thêm field `data_as_of`/`freshness_seconds` vào response.

### Phase 3 — Frontend (Owner FE)
- Share adapter/React Query cache; bỏ duplicate calls; progressive rendering; AbortController; TTL cache transport.
- Giữ trailing slash; thêm contract test.

### Phase 4 — Data honesty (Owner backend + widget)
- Document units/proxy/aggregate vs per-tick; cập nhật OpenAPI schema.

## 6. Non-goals

- Không xây endpoint tick-based mới (theo D1/D4 đã chốt).
- Không claim SLA <1s từ khớp lệnh (chưa có nguồn tick/second).
- Không tối ưu bundle widget (không phải nút thắt).
- Không đổi path `advisory/latest` hay `billing/subscription`.

## 7. Tests / validation cần chạy

- Backend: `assertNumQueries` cho CVD/whale feed; migration check; load test k6 trên staging.
- DB: EXPLAIN cho query whale feed/buckets.
- Frontend: component tests `useStockDetailPageModel`, `WhaleBubbleChart`; Playwright timing script `diag-stock-load2.mjs`.
- Freshness: đo lag giữa tick mới nhất và `updated_at` API.

## 8. Handoff task table

| ID | Priority | Owner | Files chính | Mô tả ngắn |
|---|---|---|---|---|
| T1 | P0 | infra/backend | `ops_audit/middleware.py`, settings | Giới hạn audit write + worker |
| T2 | P0 | infra | docker compose daphne | Tăng worker |
| T3 | P0 | backend | `market_serving/native_views.py` | Refactor whale feed O(N)→DB+cache |
| T4 | P0 | backend | `market_serving/native_views.py` | Whale buckets range+cache |
| T5 | P1 | backend | `signal_intelligence/models.py` + migration | Index whale |
| T6 | P1 | backend | `market_serving/views.py` | CVD 1 query + cache |
| T7 | P1 | backend | `session_facts_engine.py` | Transactional bucket replace |
| T8 | P1 | backend | `settings.py`, tasks/materializers | Freshness caps/rotation/expire |
| T9 | P1 | frontend | `useStockDetailPageModel.js`, `WhaleBubbleChart.jsx`, transport | Dedup + progressive + cache |
| T10 | P2 | backend/frontend | OpenAPI schema/docs | Units/proxy honesty |

## 9. Rủi ro

- Thay đổi middleware audit có thể ảnh hưởng compliance/audit trail → cần waiver/owner infra.
- Migration index trên bảng lớn cần chạy off-peak.
- Cache có thể che dữ liệu mới → TTL ngắn (30–60s) + version key.
- Freshness phụ thuộc queue worker; nếu `analytics_heavy` quá tải, lag vẫn cao.

## 10. Independent review (cross-check 3 subagent)

- Backend subagent xác nhận O(N) in-memory, thiếu index, không cache whale feed, throttle không nhất quán.
- Pipeline subagent xác nhận lag 5–15 phút, cap 500/30, dual writers, proxy dark flow, unknown side inflation.
- Frontend subagent xác nhận duplicate calls, waterfall, không TTL cache, adapter instances không share.
- **Kết luận phản biện:** endpoint-specific optimization (whale feed) là cần thiết nhưng **không đủ** nếu không xử lý systemic (F-01/F-02). Ưu tiên đúng thứ tự P0 systemic → P0 endpoint → P1.

## 11. Next steps / Owner

- Owner infra chốt F-01/F-02 và deploy staging.
- Backend mở claim + branch theo T3–T8; test fail-before.
- Frontend thực hiện T9 sau khi backend xanh để đo hiệu quả riêng.
- Re-run Playwright/curl + k6 + EXPLAIN; lưu evidence vào `docs/evidence/`.
- **CHƯA CHẠY:** full BE suite, E2E visual, DB EXPLAIN, staging soak (không thuộc phạm vi chẩn đoán này).
