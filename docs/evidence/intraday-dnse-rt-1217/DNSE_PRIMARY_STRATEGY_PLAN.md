# KẾ HOẠCH CHIẾN LƯỢC: DNSE-PRIMARY DATA PLATFORM (vninvest + Widget) — Revision 2

> Slice ID: `INTRADAY-DNSE-RT-1217` (plan tổng hợp) · Branch: `feat/intraday-dnse-rt-1217` · Claim commit: `1d5cfbcd2`.
> Tác giả plan: planner Tier-E (opencode-go/beam-contributor#max). Chỉ planning, **KHÔNG sửa source**.
> Revision 2 theo: `AUDIT_STRATEGY_muse.md` @ `151a081ef`, `AUDIT_STRATEGY_subq-go.md` @ `75cbe470a`, và **Binding Technical Directive** của Owner (Q1-Q8, F1-F6, lộ trình 10 slice) — đây là quyết định chốt, không tự đặt.
> Plan RT liên quan: `docs/PLAN_INTRADAY_DNSE_RT_1217.md` @ `ee55de861`.

## 0. Nguyên tắc đọc và bằng chứng

- Mọi khẳng định kỹ thuật BE kèm `file:line` repo (đã tự mở đọc hoặc trích từ audit/directive).
- Khẳng định từ vnbroker lib ghi tiền tố `vnbroker lib:` (introspect/container theo directive).
- Khẳng định từ tài liệu DNSE chính thức ghi tiền tố `DNSE docs:` (developers.dnse.com.vn, coordinator fetch 2026-12-17).
- Số đo không có bằng chứng ghi `CHƯA XÁC MINH`/`CHƯA ĐO`, không bịa.
- Không sửa source trong slice planning này.

## 1. Mục tiêu + nguyên tắc thiết kế

**Mục tiêu (đo được):**
1. DNSE là nguồn chính cho dữ liệu thị trường realtime + history + index/foreign + WebSocket depth.
2. VCI/KBS là fallback theo thế mạnh, không phải nguồn chính mặc định.
3. Không vượt rate limit/quota DNSE: budget chung theo endpoint + cửa sổ ngày, routing theo thế mạnh, circuit v2, backpressure.
4. Bộ dữ liệu đồng bộ giữa vninvest BE và Widget, không trả rỗng giả.
5. Credential DNSE an toàn: resolver SSOT, fail-closed, không log secret, không query string token.

**Nguyên tắc thiết kế (SSOT):**
1. **Tài liệu DNSE chính thức là SSOT về rate limit/channel** — docstring/code cũ có thể sai (F1: docstring `RealtimeDepthChartView` nói không có order book là đúng ở REST, nhưng capability `price_depth` không phải bid/ask).
2. **Routing theo thế mạnh provider**, không fallback mù; DNSE **không** dùng cho Company/Financials (F2).
3. **Một ngân sách request dùng chung** cho toàn BE, nhưng **sub-bucket theo endpoint DNSE** + cửa sổ rate/giờ và quota/ngày (F3, O1/O2).
4. **Đo trước khi đặt số**: mọi rpm/burst/cooldown là đề xuất khởi điểm, phải đo S0; không bịa số đo (L-V01 control case).
5. **Fail-closed cho credential**: thiếu credential → abort/empty trung thực, không fallback im lặng.
6. **Không scope creep**: company expand S8 loại bỏ; depth chart phụ thuộc cứng WS.

## 2. Sáu phát hiện phản biện độc lập từ mã nguồn thật (F1-F6)

| # | Tiền đề sai | Bằng chứng mã nguồn thật | Yêu cầu sửa bắt buộc |
|---|---|---|---|
| F1 (CRITICAL) | Plan/Q5: cả 3 provider có `price_depth` (order book); docstring cũ sai. | `vnbroker lib: explorer/dnse/quote.py:524-571` chỉ `get_security_definition` (trần/sàn/tham chiếu, 0 bid/ask); `kbs/quote.py:762-771` luôn raise `NotImplementedError`; `vci/quote.py:726` + `vci/const.py:66-72` trả Volume-by-Price. | Docstring cũ `native_views.py:970` đúng ở REST. Sổ lệnh bid/ask thật **duy nhất** từ DNSE WS `top_price.{board_id}`. S7 phụ thuộc cứng S3; không dùng REST `price_depth`. |
| F2 (CRITICAL) | Plan/Q6-Q7: DNSE có company/financials; cả 3 provider financials giống nhau. | `vnbroker lib: explorer/dnse/company.py:4-7,131-285` STUB rỗng 100%; `financial.py:4-6` STUB rỗng 100%; `trading_stats`/`ratio_summary` không tồn tại ở KBS/VCI. | Bác bỏ S8 mở rộng theo DNSE và Q7 unify 3 provider. **CẤM** route Company/Financials sang DNSE (chỉ KBS → VCI). |
| F3 (CRITICAL) | Đề xuất ngân sách phẳng DNSE 600 rpm (P cũ 89, Q2) & VCI 1200 / KBS 900. | DNSE docs rate: `intraday/trades` 10.000/h (≈166 rpm), `instruments/index/session` 1.000/h (≈16.6 rpm), chỉ `history` 50.000/h (≈833 rpm). SOC mặc định `domain_configs/vnbroker.py:147-148` = 60 rpm / burst 10. | Đặt phẳng DNSE 600 rpm vượt trần trades 3,6 lần → cháy quota. Bắt buộc **sub-bucket theo nhóm endpoint DNSE** + migration seed `ServiceConfig.per_provider_config` trong S1. |
| F4 (CRITICAL) | Plan bỏ qua bẫy thực tế đã đo trên DNSE WS/HTTP. | `vnbroker lib: docs/provider/DNSE_WEBSOCKET.md:169-201` server gửi `bid[].qtty`/`offer[].qtty` (không phải `quantity`); live báo `subscriptions_max=100` (mâu thuẫn doc 200); `websocket.py:102,428` gửi `{"action":"ping"}` thay vì `pong`; `PONG_DEADLINE_SECONDS=60` định nghĩa nhưng không enforce; `http_client.py:146-152` `requests.request()` trần, không pool, không bắt header. | Sửa `http_client.py` pooling + header capture; sửa `websocket.py` heartbeat deadline + `qtty`; chạy **Live In-Session Schema & Limit Probe** trong S0 trước S3. |
| F5 (HIGH) | `SystemBrokerCredential` (Q1) & lỗ hổng khuếch đại REST 24/7 (S6). | `identity_access/models.py:973-976` `SystemBrokerCredential.provider` `unique=True`; `realtime_prefetch.py:68,366` đã có session gate, nhưng `ingest-price-board-60s` (`settings.py:760`, `tasks.py:1004`, ~1.942 mã/180s) và `warm-intraday-realtime-5m` (`settings.py:778`, `tasks.py:1153`) chạy 24/7 không session gate; `prefetch_realtime_ticker_shard` (`realtime_prefetch.py:599-608`) gọi lẻ `fetch_realtime_price`, hàm này lặp `lookback_days in (0,3,7,30)` (`vnbroker_adapter.py:524-538`) → tối đa 4 REST/mã. | Giữ 1 row system credential trước, thiết kế multi-purpose slot trong S5a. **Đẩy S6 lên sớm (ngay sau S1/S2, trước S3)** để cắt ngay 60-80% tải REST thừa. |
| F6 (HIGH) | Bẫy `order='asc'` ở slice RT hiện tại & Proxy KBS (Q4) không có consumer. | `vnbroker lib: explorer/dnse/quote.py:394` mặc định `order='asc'` và `get_all=False`; `grep proxy vnbroker_adapter.py = 0`. | Slice RT-1217 bắt buộc truyền `order='desc'` rồi sort lại asc. Bác bỏ sửa proxy KBS trong lộ trình này. |

## 3. Quyết định chuyên môn chốt Q1-Q8 (binding)

| # | Quyết định chốt | Hướng dẫn thực thi bắt buộc |
|---|---|---|
| Q1 | Dùng **01 key hệ thống chung** cho realtime + backfill S0→S3; phân lập tải bằng Sub-budget Priority Redis (S1). Chỉ tách key vật lý thứ 2 nếu S0 chứng minh quota tính theo `api_key` hoặc phục vụ zero-downtime rotation. | `SystemBrokerCredential.provider` `unique=True` (`identity_access/models.py:974`); đổi `allowed_purposes=['backfill','realtime']` trên row hiện hữu. WS không tốn REST quota. Rủi ro backfill ăn REST realtime chặn bằng Priority Reserve S1 (realtime/catch-up 35%, backfill ≤65%). S5a thiết kế `resolve_dnse_credentials(purpose)` hỗ trợ key riêng theo purpose nếu cấu hình thêm. |
| Q2 | **Bác bỏ số phẳng.** Bộ khởi điểm an toàn 2 tầng: DNSE `dnse:trades` 120 rpm burst 20 (reserve realtime/catch-up 40, backfill 80); `dnse:ohlc` 400 rpm burst 60; `dnse:meta` 12 rpm burst 5; tổng trần DNSE 500 rpm burst 80. VCI 240 rpm burst 40. KBS 180 rpm burst 30. | S1 phải có data migration/SOC seed ghi các số vào `ServiceConfig.per_provider_config` để không dính mặc định 60 rpm / burst 10. Sau S0 tinh chỉnh qua SOC. |
| Q3 | **Không mua gói DNSE ngay (defer).** Chỉ xem xét mua nếu sau 5 phiên ổn định với S1+S6+S3 mà (a) nhu cầu WS vượt cứng trần `10 conn × subscriptions_max`, hoặc (b) REST catch-up/S10 vượt >70% quota gói hiện tại. | Hoàn thành S1+S6+S3 trước. |
| Q4 | **Không làm proxy KBS (backlog P3).** Chuyển lực `vnbroker` sang 2 fix thực sự: (1) `requests.Session()` pooling + capture rate-limit headers ở `dnse/core/http_client.py:146`; (2) sửa heartbeat deadline & `qtty` ở `dnse/websocket.py`. | `vninvest` không dùng proxy ở bất kỳ đâu (`grep proxy vnbroker_adapter.py = 0`); vai trò KBS thu hẹp về company/financials (cache ≥24h) + fallback cấp 2. |
| Q5 | **Có làm depth chart (ưu tiên trung bình, sau S3), nhưng đổi nguồn sang DNSE WS `top_price`.** | Bác bỏ REST `price_depth()` (F1). S3 ghi snapshot `top_price` (parse `qtty`, fallback `quantity`) vào Redis; S7 chỉ nối `RealtimeDepthChartView` đọc Redis, fail-closed `unavailable` khi ngoài phiên/chưa subscribe. |
| Q6 | **Không mở rộng company info theo DNSE; giữ nguyên 4 method; loại bỏ S8 khỏi roadmap.** | `DNSECompany` stub rỗng 100%; `trading_stats`/`ratio_summary` không tồn tại ở KBS/VCI (F2). Giữ `overview/officers/shareholders/events` tại `fetch_company_info`, route KBS primary → VCI fallback, tuyệt đối không gọi DNSE. Mở lại như backlog P3 khi có spec UI/Widget cụ thể. |
| Q7 | **Không unify 3 provider cho financials.** | `DNSEFinance` stub rỗng 100%; chỉ KBS/VCI thật. S4 chỉ thêm fallback KBS → VCI, cache TTL ≥24h, wire budget/circuit. Không slice riêng. |
| Q8 | **Không cho S3 chạy trước S5. Tách S5 thành S5a và S5b.** | S5a (Resolver SSOT) bắt buộc trước S3; S5b (tắt `?token=` + pepper) tách ra sau, không block S3, vì `vninvestcharts-widget/src/widget/adapters/alertStreamClient.ts:10,42-43` vẫn dùng `?token=` và bỏ default pepper ngay sẽ làm chết toàn bộ PAT hiện hành. |

## 4. Snapshot tài liệu DNSE chính thức (coordinator fetch 2026-12-17)

Nguồn: `developers.dnse.com.vn/docs/guide/ratelimits` và `developers.dnse.com.vn/docs/guide/market-data/connect`; coordinator tự fetch 2026-12-17. **Chưa lưu HTML gốc** trong evidence — S0 bắt buộc lưu snapshot vào `docs/evidence/intraday-dnse-rt-1217/`.

**Rate limit theo APIKey + endpoint (rate/h + quota/24h):**
- OHLC lịch sử: 50.000/h · 100.000/ngày
- Lịch sử khớp lệnh: 10.000/h · 100.000/ngày
- Latest Trades: 10.000/h
- Volume profile: 10.000/h
- Bid/ask history + latest: 10.000/h
- Khối ngoại: 10.000/h
- Phiên: 1.000/h
- Giá dự khớp: 10.000/h
- Chỉ số: 1.000/h
- Ngày làm việc: 100/h
- Instruments: 1.000/h

Header `X-RateLimit-Limit/Remaining/Reset`; vượt rate → 429; vượt quota ngày → 403 (OA-401).

**WebSocket `wss://ws-openapi.dnse.com.vn`:** kết nối ≤8h, ping/pong 3 phút, ≤10 connections/user, subscriptions_max live báo 100 (mâu thuẫn doc 200). Kênh: `tick.{board_id}` + `tick_extra` (side/avg), board G1 lô chẵn, G4 lô lẻ, T1/T3/T4/T6 thỏa thuận; `top_price.{board_id}` (bid/ask; HOSE 3 mức, HNX/UPCOM 10); `ohlc.{resolution}` + `ohlc_closed`; `expected_price`; `market_index`; `foreign`; `estimated_market_index` (VN30); `session`; `market_index_influence`; `security_definition`.

## 5. Ops Guardrails trước khi mở slice mới

1. **Siết an toàn backfill đang chạy:**
   - **CẤM** enqueue thêm batch backfill khi chưa kiểm tra in-flight bằng lệnh cụ thể trên staging (`celery inspect active` / `reserved` + `LLEN` các queue).
   - **CẤM** enqueue trùng `(symbol, date)`: `backfill_intraday_tick_system` (`data_ingest/tasks.py:2729-2799`) không có distributed lock theo `(symbol, date)`; 2 task trùng sẽ gọi DNSE gấp đôi, double-purge `vnbroker_intraday`, và nếu `force=True` sẽ xóa `dnse_system` của nhau.
   - Mọi lệnh backfill trước khi S1 live **BẮT BUỘC** đi qua `SystemBackfillTriggerView` với `missing_only=True` và chạy `dry_run=True` trước để kiểm đếm số cặp + ước lượng trang phân trang, giữ nguyên trần `rate_limit='20/m'` (`tasks.py:2635,2662`).
   - **CHƯA xả queue backlog `manual_on_demand / eod / offhours`** cho đến khi: (a) tự đo lại số thực tế trên staging (không hành động theo con số chưa xác minh 46k/6k/15k), và (b) S1 budget đã bật hoặc có trần rate-limit kiểm soát.
2. **Trạng thái thật hiện tại (ghi nhận, không enqueue thêm):** backfill gap DNSE đang chạy nền từ 10:31 ICT 17/12 (180+ cặp OK, 0 rate-limit, 361.773 tick `dnse_system` từ 04/12) — không enqueue thêm.
3. **Chốt kỹ thuật cho slice RT hiện tại (`INTRADAY-DNSE-RT-1217` @ `ee55de861`):** bản vá ngắn hạn cho đường REST tape, cho phép đi tiếp B3→implement sau khi 2 auditor chốt, với 03 điều kiện bắt buộc:
   1. Dùng đúng signature đã xác minh của `DNSEQuote.intraday` (`vnbroker lib: explorer/dnse/quote.py:386-452`): gọi `q.intraday(symbol=symbol_upper, date=today_str, page_size=page_size, get_all=False, order='desc')` rồi chuẩn hóa sort tăng dần theo `time` (tránh bẫy `order='asc'` chỉ lấy 50 lệnh đầu phiên 09:00!).
   2. Empty frame **KHÔNG** gọi `_circuit_record_provider(..., False)`.
   3. Khi gặp `RateLimitError` trên đường realtime: swallow + record failure + fallback ngay sang VCI/KBS (không retry để tránh block warm loop). Không log `api_key`/`api_secret`.
   Nếu plan RT chưa có 3 điều kiện này thì coder phải áp dụng ở B6 (không sửa plan RT trong worktree khác).

## 6. Bảng coverage: dataset -> provider -> model -> widget

| Dataset | Provider chính | Fallback | Nguồn dữ liệu | Model BE | Endpoint/widget | Ghi chú |
|---|---|---|---|---|---|---|
| Daily OHLCV | VCI (hiện tại) | KBS | REST `history` | `DailyPrice` | chart bars | DNSE hard-disabled (`vnbroker_adapter.py:35,375-390`, warn `DNSE_DAILY_OHLCV_DISABLED`); DNSE capability `history` quota 50k/h. Bật DNSE daily là S10 tùy chọn. |
| Intraday tick realtime (tape) | DNSE (mục tiêu S4) | VCI → KBS | REST `intraday` (page_size) | `IntradayTick` | `RealtimeIntradayView`, tape | RT-1217 thêm DNSE qua credential hệ thống (`vnbroker_adapter.py:231-257` uses env credential; system credential ở `tasks.py:2687-2703`). Target DNSE primary. |
| Intraday tick history (backfill) | DNSE (`dnse_system`) | fail-closed nếu thiếu credential | REST `intraday(date, get_all, page_size=1000)` | `IntradayTick` | backfill/catch-up | VNM 2026-12-15 → 2.628 ticks (coordinator đo, **CHƯA XÁC MINH độc lập**). `tasks.py:2658-2775`. |
| Intraday bar realtime | DNSE (mục tiêu) | VCI → KBS | REST `intraday` | `IntradayBar`/`IntradayTick` | `RealtimeIntradayView` | Cần đo format/latency; model ownership cần làm rõ (m10). |
| Price board / snapshot realtime | VCI | KBS | REST `fetch_multiple` | `DailyPrice`/cache | `RealtimePriceBoardView`, `RealtimeTickerView` | `vnbroker_adapter.py:661-675`: DNSE/SSI không dùng ở đường này. DNSE `fetch_multiple` max_concurrency=8 và không truyền key (`vnbroker lib: quote.py:670-677`). |
| Order book / depth | DNSE WS `top_price` (mục tiêu S7) | fail-closed unavailable | WS `top_price.{board_id}` | Redis `vninvest:depth:{symbol}` | `RealtimeDepthChartView` | REST `price_depth` **không phải bid/ask** (F1). |
| Latest trade / close price | VCI/KBS (realtime price) | VCI/KBS | REST `close_price` (DNSE only), `history` | `DailyPrice`/cache | `RealtimeTickerView` | DNSE `close_price` capability; consumer hiện không dùng (CHƯA XÁC MINH). |
| Foreign flow + foreign room | DNSE (mục tiêu) | VCI/KBS (nếu có) | WS `foreign`; REST `foreign` | CHƯA XÁC MINH model | CHƯA XÁC MINH | Payload có `foreignerOrderLimitQuantity`, `foreignerBuyPossibleQuantity` (foreign room). |
| Index / breadth | VCI (hiện tại) | KBS | REST `market_index`, `estimated_market_index` (DNSE VN30) | index/breadth | `RealtimeBreadthView` | DNSE capability `estimated_market_index` (VN30). |
| Session + trading calendar | DNSE (mục tiêu) | n/a | WS `session`; REST `working_dates` (100/h) | CHƯA XÁC MINH model | CHƯA XÁC MINH | Session gate và mọi quyết định trong/ngoài phiên cần nguồn chuẩn. |
| Security definition (trần/sàn/tham chiếu/trạng thái) | DNSE (mục tiêu) | n/a | WS `security_definition`; REST DNSE `get_security_definition` | CHƯA XÁC MINH model | CHƯA XÁC MINH | Không validate giá tick/halt → whale/CVD nhiễu. |
| Expected price ATO/ATC | DNSE (mục tiêu) | n/a | WS `expected_price` | CHƯA XÁC MINH model | CHƯA XÁC MINH | Thiếu dữ liệu phiên định kỳ. |
| Odd-lot / put-through | DNSE (hiện đang consume) | n/a | REST DNSE intraday board G4/T1/T3/T4/T6 | `IntradayTick` | tape | `_DNSE_PUT_THROUGH_BOARDS` `vnbroker_adapter.py:1129`, board G4 `:1308-1310`, put-through `:1311-1313`. |
| Market index influence | DNSE (mục tiêu) | n/a | WS `market_index_influence` | CHƯA XÁC MINH model | CHƯA XÁC MINH | Kênh metadata, chưa có consumer. |
| Company profile | KBS primary | VCI | REST `overview/officers/shareholders/events` | company cache/model? | fundamentals | `fetch_company_info` chỉ dùng 4 method (`vnbroker_adapter.py:1370-1440`); CẤM DNSE (F2). |
| News | KBS/VCI | n/a | REST `news` (VCI/KBS; DNSE `explorer/dnse/news.py:35,184` là stub rỗng) | news cache/model? | fundamentals/news | BE consumer CHƯA XÁC MINH. |
| Financials | KBS primary | VCI | REST `balance_sheet/cash_flow/financial_ratios/income_statement/ratio` | financial cache/model? | fundamentals | CẤM DNSE (F2); cả KBS/VCI có 5 method. |
| Corporate actions | VCI only | n/a | REST `corporate_actions` | corporate actions model | fundamentals | VCI-only capability. |
| Listing / symbols | VCI/KBS | DNSE | REST `listing` | `GlobalSymbolRegistry` | symbol search | `_LISTING_SEED_DATA` `vnbroker_adapter.py`; DNSE listing capability có. |
| Whale/CVD/Session facts | Phụ thuộc `IntradayTick` | n/a | Derived từ tick | `WhaleAlertCanonical`, `OrderFlowEvent`, `SessionFacts*` | whale-feed, order-flow, session-facts | `signal_intelligence/tasks.py:79-271` đọc tick `:102,131`; `session_facts_engine.py:114-129,456-468,629-644`. Nếu tick rỗng → whale/CVD rỗng. |
| Consumer SSE/WS push | `signal_intelligence` / `user_workspace` | n/a | Push path | CHƯA XÁC MINH | CHƯA XÁC MINH | Consumer map cần bổ sung push path (m10). |

## 7. Kiến trúc đích

### 7.1 Realtime qua DNSE WebSocket (channels + fanout)

`DNSE docs:` WebSocket `wss://ws-openapi.dnse.com.vn`; kết nối ≤8h, ping/pong 3 phút, ≤10 connections/user, subscriptions_max live báo 100 (mâu thuẫn doc 200).

Kênh cần subscribe (theo domain): `tick.{board_id}` + `tick_extra` (side/avg), board G1 lô chẵn, G4 lô lẻ, T1/T3/T4/T6 thỏa thuận; `top_price.{board_id}` (bid/ask; HOSE 3 mức, HNX/UPCOM 10); `ohlc.{resolution}` + `ohlc_closed`; `expected_price`; `market_index`; `foreign`; `estimated_market_index` (VN30); `session`; `market_index_influence`; `security_definition`.

Kiến trúc BE:
- Một subscriber DNSE WS (service riêng/worker) duy trì kết nối, reconnect trước 8h, ping 3 phút.
- Fanout qua **Redis Streams** (`XADD MAXLEN ~`): `vninvest:ticks:{symbol}` (tái sử dụng format `vnbroker_adapter.py:216-226`), `vninvest:bars:{symbol}`; `top_price` ghi Redis Hash/String `vninvest:depth:{symbol}` (TTL 300s). **CẤM Pub/Sub cho tick** (lossy làm hỏng Whale/CVD/SessionFacts).
- Consumers (materializer, SessionFacts, whale) đọc từ Redis/DB, không gọi REST cho realtime.
- Chỉ dùng REST cho catch-up/backfill và gap.

Lưu ý: `vnbroker lib:` WebSocket thật ở `connector/dnse/websocket.py`; facade `api/stream.py` chỉ nhận vci/kbs/auto, không DNSE. Không dùng facade cho DNSE WS.

### 7.2 REST budget chung (`market_data/provider_budget.py`)

Hiện trạng: SOC config `requests_per_minute`/`burst_limit` (`domain_configs/vnbroker.py:147-148`) không có consumer runtime; per-call limiter mặc định tắt (`client.py:34-48`); async limiter bug đơn vị (`async_client.py:423-425`, `rate_limiter.py:44-53`); không có semaphore toàn cục; DNSE connector không retry/proxy/pool/limiter (`http_client.py:146-152`).

Kiến trúc đích:
- Redis token bucket **per `provider:bucket`** (Lua atomic), key `budget:{provider}:{bucket}:{window}`.
- Sub-bucket DNSE theo nhóm endpoint: `dnse:trades`, `dnse:ohlc`, `dnse:meta` + Priority Reserve ngay trong S1: hạng `realtime`/`catchup` reserve 35% token; hạng `backfill`/`bulk` bị từ chối khi token còn lại ≤35%.
- Hai cửa sổ: rate/h + quota/24h (O2).
- Wire tại các entrypoint provider trong `vnbroker_adapter.py`, kể cả `fetch_intraday_tape_history` phân trang — **mỗi page = 1 token**.
- Retry/backoff theo `Retry-After`/429; phân biệt 429 (rate) vs 403 (quota ngày OA-401) vs transport.
- Redis-down fallback: KHÔNG fail-open vô hạn — tự động chuyển sang local in-process limiter trần cứng 20% quota/worker + emit `BUDGET_REDIS_FALLBACK`.

Số liệu rpm/burst khởi điểm (ĐỀ XUẤT — phải đo S0, không phải số đo): DNSE `dnse:trades` 120 rpm burst 20; `dnse:ohlc` 400 rpm burst 60; `dnse:meta` 12 rpm burst 5; tổng trần DNSE 500 rpm burst 80. VCI 240 rpm burst 40. KBS 180 rpm burst 30.

### 7.3 Circuit breaker v2 (Redis)

Hiện trạng: consecutive_failures không window; HALF_OPEN mở toang; ghi DB mỗi request; intraday + DNSE tape không ghi health; frame rỗng tính failure ở daily-history.

Kiến trúc đích:
- State trên Redis: `circuit:{provider}:{domain}` với CLOSED/OPEN/HALF_OPEN.
- Phân loại lỗi: `rate_limited` (429), `quota_exhausted` (403/OA-401), `auth` (401), `timeout`, `transport`, `empty`.
- HALF_OPEN atomic single-probe: `SET circuit:probe:{provider}:{domain} 1 NX EX 30` — chỉ 1 worker thăm dò.
- Chỉ ghi DB `VnbrokerProviderHealth` khi transition hoặc flush định kỳ ≥60s.
- Áp dụng cho mọi provider path (intraday, daily, price board, company).
- Bất biến: `empty` frame không tăng failure count, không mở circuit.

### 7.4 Routing dict theo thế mạnh (đề xuất, bắt buộc)

| Domain | Primary | Fallback | Lý do |
|---|---|---|---|
| Daily OHLCV | VCI (hiện tại) | KBS | BE hiện hard-disable DNSE daily; DNSE capability + quota có. |
| Intraday tick realtime | DNSE (mục tiêu) | VCI → KBS | DNSE realtime tape + WS; credential hệ thống. |
| Intraday history | DNSE | fail-closed | Backfill đã chạy. |
| Price board | VCI | KBS | BE hiện chỉ VCI/KBS; DNSE `fetch_multiple` không truyền key. |
| Depth | DNSE WS `top_price` | fail-closed unavailable | REST `price_depth` không phải bid/ask (F1). |
| Foreign | DNSE | VCI/KBS (nếu có) | DNSE capability. |
| Index | VCI (hiện tại) | KBS | DNSE capability `estimated_market_index` VN30. |
| Company | KBS | VCI | Capability coverage lớn nhất KBS. CẤM DNSE (F2). |
| News | KBS/VCI | n/a | DNSE `explorer/dnse/news.py:35,184` stub rỗng. |
| Financials | KBS | VCI + cache TTL ≥24h | CẤM DNSE (F2). |
| Corporate actions | VCI only | n/a | VCI-only. |
| Listing | VCI/KBS | DNSE | Cả 3 có. |

### 7.5 Credential resolver SSOT

Hiện trạng: 3 store DNSE song song, 2 hệ mã hóa; backfill dùng `SystemBrokerCredential` rồi fallback legacy (`tasks.py:2687-2703`); raw PAT qua query string (`?token=`) cạnh `?ticket=`; `CORE_PAT_PEPPER` default dev (`identity_access/models.py:40`); `get_secrets()` nuốt lỗi decrypt trả `{}` (`:1000-1006`); secret rải qua env nhiều container.

Kiến trúc đích:
- Một resolver SSOT: `identity_access/broker_credentials.py::resolve_dnse_credentials(purpose)` trả `(api_key, api_secret, source_store)` hoặc None.
- Ưu tiên: SecretStore versioned (BROKER_SECRET_KEY) cho user+system; fallback legacy có cảnh báo; migrate dần.
- Fail-closed: thiếu credential → abort/empty, log không secret.
- WS connector dùng cùng resolver (không đọc env riêng).
- Tắt `?token=` compat sau migration ticket; pepper bắt buộc env (không default), dual-pepper verification.
- Least privilege: credential scope theo purpose (realtime/backfill/company), rotation có version.

### 7.6 Backfill / catch-up

- Dùng DNSE history cho gap (đã chứng minh).
- Queue backlog xử lý theo thứ tự: manual_on_demand → eod → offhours (số coordinator báo, **CHƯA XÁC MINH**).
- Rate budget + circuit v2 + retry/backoff.
- Idempotency/presence check hiện có (`tasks.py:2705-2759`).
- Trước khi S1 live: bắt buộc `missing_only=True` + `dry_run=True` qua `SystemBackfillTriggerView`.

## 8. Lộ trình & đặc tả kỹ thuật đã hiệu chỉnh (10 slice — binding directive)

**Thay đổi chiến lược về thứ tự:** Đẩy **S6 (Cắt tải trùng)** lên chạy **TRƯỚC S3** (ngay sau S1/S2) để giảm ngay 60-80% tải REST thừa; tách **S5** thành **S5a** (trước S3) và **S5b** (song song/sau S3); **loại bỏ S8** khỏi lộ trình.

```mermaid
flowchart LR
  S0["S0: Đo lường + Live Probe"] --> S5a["S5a: Credential SSOT"]
  S0 --> S1["S1: Budget Chung + Reserve"]
  S1 --> S2["S2: Circuit Breaker v2"]
  S2 --> S6["S6: Cắt tải trùng 24/7"]
  S6 --> S4["S4: Routing theo thế mạnh"]
  S5a --> S3["S3: DNSE WS + Redis Streams"]
  S4 --> S3
  S3 --> S7["S7: Depth Chart thật (WS)"]
  S5a -.-> S5b["S5b: Tắt ?token= & Dual-Pepper"]
  S3 --> S9["S9: Backpressure & Observability"]
  S4 -.-> S10["S10 (Tùy chọn): DNSE Daily"]
```

### Bảng tổng hợp 10 slice thi hành

| Thứ tự | Slice ID | Dependency cứng | Trọng tâm thay đổi & AC bắt buộc | Rollback |
|---|---|---|---|---|
| 1 | S0 `DNSE-MEASURE-0120` | Không | Instrumentation tối thiểu additive + Live In-Session Probe + lưu snapshot DNSE docs. | Xóa instrumentation / revert benchmark. |
| 2 | S5a `CREDENTIAL-SSOT-0121` | S0 (có thể song song S1) | `resolve_dnse_credentials(purpose)` SSOT; sửa `get_secrets()` phân biệt chưa cấu hình vs lỗi giải mã; wire RT/backfill; AC L-V04 dương tính + âm tính. | Giữ fallback `get_system_provider_credentials()`. |
| 3 | S1 `PROVIDER-BUDGET-0120` | S0 | Redis Lua atomic token bucket per `provider:bucket`; sub-bucket DNSE + Priority Reserve; data migration/SOC seed; Redis-down local cap 20%; wire mọi entrypoint REST (mỗi page = 1 token); AC đa tiến trình + priority + Redis-down. | Flag `PROVIDER_BUDGET_ENABLED=false` hoặc revert wire. |
| 4 | S2 `CIRCUIT-V2-0120` | S1 | Redis circuit state; classify lỗi; HALF_OPEN atomic single-probe; chỉ ghi DB transition/flush ≥60s; wire intraday/backfill; bất biến empty không poison. | Flag `CIRCUIT_V2_REDIS_ENABLED=false`. |
| 5 | S6 `CUT-DUPLICATE-LOAD-0121` | S0, S1, S2 | Giữ session gate prefetch; đóng 2 lỗ hổng 24/7 (price board ~1.942 mã/180s; warm intraday 300s + trùng hydrate-leg); triệt tiêu khuếch đại REST (fetch_realtime_price lookback 4 lần); AC req/h giảm + freshness EOD. | Env flag `TICKER_PREFETCH_SESSION_ONLY` + `PRICE_BOARD_SESSION_ONLY` + `WARM_INTRADAY_SESSION_ONLY`. |
| 6 | S4 `ROUTING-BY-STRENGTH-0121` | S1, S2 | Bảng `DOMAIN_PROVIDER_ROUTING` SSOT; intraday DNSE→VCI→KBS; daily VCI→KBS; price board VCI→KBS; company/financials KBS→VCI (CẤM DNSE); corporate actions VCI only; listing VCI/KBS→DNSE. | Revert về `preferred_provider` đơn tuyến. |
| 7 | S3 `DNSE-WS-REALTIME-0121` | S0, S5a, S1, S2, S4 | Sửa `vnbroker` (http_client pooling + header capture; websocket heartbeat deadline + `qtty`); service độc lập + singleton leader lock; quản trị trần conn/subscription; proactive reconnect <8h; Redis Streams fanout; gap catch-up; observability. | Tắt service, bật REST warm fallback + AC verify dữ liệu vẫn chảy. |
| 8 | S7 `DEPTH-CHART-0122` | S3 | Nối `RealtimeDepthChartView` đọc Redis `vninvest:depth:{symbol}` từ S3; validate `qtty`; fail-closed unavailable; không sinh dữ liệu giả. | Flag `DEPTH_CHART_WS_ENABLED=false`. |
| 9 | S5b `CREDENTIAL-HARDENING-0122` | S5a (độc lập S3) | Telemetry `auth_method=token` ≥1 chu kỳ deploy; migrate widget `alertStreamClient.ts` + test sang ticket-only; env flag `WS_ALLOW_QUERY_TOKEN_COMPAT`; dual-pepper verification + runbook rotation. | Bật lại compat flag + giữ legacy pepper. |
| 10 | S9 `BACKPRESSURE-OBS-0122` | S1-S6 | Tách worker pool/queue realtime_catchup vs backfill_bulk vs offhours; dashboard SOC theo dõi % bucket, circuit transitions, WS conn/subs, queue depth/lag; alert 80% budget hoặc silent-stall. | Revert concurrency/queue routing. |
| Tùy chọn | S10 `DNSE-DAILY-ENABLE-0122` | S0, S1, S2, S4, S6 | Chỉ mở khi (a) `dnse:ohlc` còn dư ≥50% quota sau vận hành thực tế S6/S3, và (b) parity giá điều chỉnh/giá thô DNSE khớp VCI/KBS. Nếu không → giữ VCI primary. | Giữ `DNSE_DAILY_OHLCV_DISABLED`. |

## 9. Đối chiếu & đóng objection audit

### 9.1 Muse O1-O8 (đóng theo directive/rev2)

| Objection | Trạng thái rev2 | Vị trí đóng |
|---|---|---|
| O1 S0 không đo được | **Đóng**: S0 cho phép instrumentation tối thiểu additive + Live In-Session Probe; S1 AC atomic/multi-process. | §8 S0/S1; §7.2. |
| O2 enqueue backfill không an toàn | **Đóng**: Ops Guardrails cấm enqueue trùng, bắt buộc `missing_only` + `dry_run`, chưa xả backlog cho đến khi đo lại + S1 bật. | §5. |
| O3 S6 chẩn đoán sai hiện trạng | **Đóng**: S6 giữ session gate đã có, đóng 2 lỗ hổng 24/7 thực sự + triệt tiêu khuếch đại REST, AC freshness EOD. | §8 S6. |
| O4 S5 rollback không khớp tắt `?token=` | **Đóng**: tách S5a (resolver) và S5b (tắt compat + dual-pepper), telemetry ≥1 chu kỳ deploy, migrate widget alert-stream. | §8 S5a/S5b; §7.5. |
| O5 rủi ro WS/reconnect vắng | **Đóng**: S3 dùng Redis Streams, singleton leader lock, proactive reconnect <8h, gap catch-up, silent-stall alert. | §7.1; §8 S3. |
| O6 S1 budget thiếu priority/atomic/mặc định SOC | **Đóng**: sub-bucket endpoint + Priority Reserve + data migration/SOC seed + Redis-down local cap + Lua atomic + AC đa tiến trình. | §7.2; §8 S1. |
| O7 checklist lessons paraphrase sai | **Đóng**: §10 viết lại đúng L-V01/L-V04 và thêm L-M05/L-M07/L-M08; L-002 proof bằng CAS. | §10. |
| O8 nhãn số liệu & thứ tự slice | **Đóng**: 2.628 ticks nhất quán `CHƯA XÁC MINH độc lập`; snapshot DNSE docs; thứ tự S0→S5a→S1→S2→S6→S4→S3→S7→S5b→S9 (S10 tùy chọn). | §4; §8. |

### 9.2 Subq-go O1-O4 (đóng)

- **O1 budget theo endpoint**: đóng bằng sub-bucket DNSE (`dnse:trades`, `dnse:ohlc`, `dnse:meta`) + cửa sổ rate/h và quota/ngày (§7.2, §8 S1).
- **O2 quota/ngày bị bỏ**: đóng bằng hai cửa sổ rate+quota, hành vi 403 pause tới `X-RateLimit-Reset`, metrics/backoff phân biệt 429/403, AC quota (§7.2, §8 S1).
- **O3 WS sizing/delivery**: đóng bằng quản trị trần conn/subscription, singleton leader lock, Redis Streams, gap catch-up, observability (§7.1, §8 S3).
- **O4 thứ tự slice mâu thuẫn**: đóng bằng mermaid + bảng thứ tự S0→S5a→S1→S2→S6→S4→S3→S7→S5b→S9, S10 phụ thuộc S6/S9 (§8).

### 9.3 Sửa 2 lỗi citation của subq-go

- `vnbroker_adapter.py:33-35` → sửa thành `:35` (`_DAILY_HISTORY_ALLOWED_SOURCES = ('VCI','KBS')`), các dòng 33-34 là logger/`_SUPPORTED_PROVIDER_SOURCES`.
- `vnbroker_adapter.py:231-257` `_fetch_intraday_frame` dùng `Vnbroker().stock(...)` với credential env, **không phải system credential**; cơ chế system credential nằm ở `data_ingest/tasks.py:2687-2703` và `fetch_intraday_tape_history` (`vnbroker_adapter.py:1210+`). Trong rev2 mọi chỗ realtime tape đều ghi rõ "uses env credential; system credential ở tasks.py".
- Bổ sung m3: DNSE `explorer/dnse/news.py:35,184` tồn tại nhưng là stub rỗng; câu chữ rev2 sửa "DNSE không có news endpoint usable" (không phải không có class).
- Bổ sung m4: sync limiter mặc định tắt nếu chưa cấu hình, nhưng bug đơn vị async (`async_client.py:423-425`) và sync cũng dùng provider limiter khi `_rate_limiter` bật (`client.py:250-254`); rev2 ghi rõ.

## 10. Quy chuẩn nghiệm thu & Lessons bắt buộc

Mọi slice trong lộ trình **KHÔNG ĐƯỢC PASS B3/B8** nếu thiếu bất kỳ điều kiện nào sau đây:

1. **Sửa đúng checklist Lessons (`docs/LESSONS/`):**
   - **L-002 (`multi-agent.md:19`):** mọi claim phải dẫn chứng bằng output lệnh CAS claim thật (`npm run claim:sync` / `claim show`), **không** trích nhầm commit closeout slice cũ (`1d5cfbcd2`).
   - **L-V01 (`verification.md:10-21`):** mọi script đo (đặc biệt S0) **bắt buộc có control case biết trước đáp án** để kiểm chứng độ chính xác của công cụ đo (control hỏng ⇒ loại bỏ toàn bộ bảng đo).
   - **L-V04 (`verification.md:73-84`):** mọi khẳng định phủ định/fail-closed (vd: S5a "thiếu credential trả None", S1 "vượt trần bị chặn") **bắt buộc kèm test dương tính tương ứng** (có credential trả đúng giá trị; dưới trần được cấp token) để tránh xanh giả.
   - **L-G02 (`build-gates.md:19-33`):** nhất quán nhãn `CHƯA XÁC MINH` / `CHƯA CHẠY` xuyên suốt tài liệu (sửa sự thiếu nhất quán ở 2.628 ticks); mọi tài liệu DNSE tham chiếu phải lưu snapshot vào `docs/evidence/intraday-dnse-rt-1217/`.
   - **Bổ sung 3 lesson bắt buộc cho toàn bộ slice BE:**
     - **L-M05 (`multi-agent-2.md:6-19`):** không bỏ bước test DB thật trên Docker/VPS.
     - **L-M07 (`multi-agent-2.md:34-46`):** khi gặp gate drift trên worktree, phải đo lại đủ 3 lần và ghi rõ nguyên nhân trước khi cân nhắc bypass.
     - **L-M08 (`multi-agent-2.md:48-61`):** đọc runbook VPS §12 trước mọi thí nghiệm; dọn sạch container tạm, DB tạm (`DROP DATABASE ... WITH (FORCE)`) và worktree tạm kể cả khi test đỏ.

2. **Thủ tục bàn giao cho Planner & Coordinator:**
   - Planner đã cập nhật `DNSE_PRIMARY_STRATEGY_PLAN.md` phản ánh toàn bộ F1-F6, O1-O8, Quyết định Q1-Q8 và thứ tự 10 slice (sau khi 2 auditor hiện tại hoàn tất ghi file để tránh commit race trên `wt/intraday-dnse-rt-1217`).
   - Coordinator khởi động S0 ngay sau khi slice RT-1217 (`ee55de861`) hoàn tất vòng B3-B8 hoặc trên worktree/slice claim độc lập (`DNSE-MEASURE-0120`), đồng thời đảm bảo tuân thủ nghiêm §5 (Ops Guardrails) cho tiến trình backfill nền đang chạy.

## 11. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode/subq-savant-1.4-free#max, opencode/muse-ember-1.1-free#max
```

Auditor độc lập theo provider/slot (Owner directive 2026-12-16). Coordinator phải re-check identity thật từ system-reported trước khi chọn auditor.

## 12. CHƯA XÁC MINH / cần đo

- Baseline req/h thực tế theo provider/domain (S0).
- Latency p50/p95 DNSE REST/WS.
- WS reconnect stability (≤8h), subscriptions_max thực tế 100 vs 200, schema live tick/top_price/ohlc/foreign.
- Quota headers thực tế (X-RateLimit-Remaining/Reset) và quota tính theo api_key hay account/user.
- Queue backlog chính xác (≈46k/6k/15k là coordinator báo).
- Consumer financial/news/foreign/index/session/security_definition/expected_price.
- Endpoint widget chính xác (dùng native view names, path CHƯA XÁC MINH).
- Credential key names trong `SystemBrokerCredential` (client_id/client_secret vs api_key/api_secret).
- Signature realtime intraday DNSEQuote và bẫy `order='asc'`.
- Whether DNSE daily should be enabled (quota).
- Universe/backlog exact counts và số symbol.

