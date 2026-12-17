# KẾ HOẠCH CHIẾN LƯỢC: DNSE-PRIMARY DATA PLATFORM (vninvest + Widget)

> Slice ID: `INTRADAY-DNSE-RT-1217` (plan tổng hợp) · Branch: `feat/intraday-dnse-rt-1217` · Claim commit: `1d5cfbcd2`.
> Tác giả plan: planner Tier-E (opencode-go/beam-contributor#max). Chỉ planning, **KHÔNG sửa source**.
> Mục tiêu người dùng: tích hợp đồng bộ DNSE, VCI, KBS để tạo bộ dữ liệu đầy đủ cho vninvest + Widget mà không bị rate limit; **DNSE là nguồn cung cấp dữ liệu chính**.
> Tài liệu này hợp nhất 5 báo cáo nghiên cứu (tài liệu DNSE chính thức, vnbroker lib 3.11.0, kiến trúc rate-limit BE, consumer map, bảo mật credential) thành kế hoạch chiến lược + thứ tự slice.

## 0. Nguyên tắc đọc và bằng chứng

- Mọi khẳng định kỹ thuật BE kèm `file:line` repo (đã tự mở đọc hoặc trích từ báo cáo nghiên cứu đã xác minh).
- Khẳng định từ vnbroker lib ghi tiền tố `vnbroker lib:` (introspect container vnbroker 3.11.0).
- Khẳng định từ tài liệu DNSE chính thức ghi tiền tố `DNSE docs:` (developers.dnse.com.vn, coordinator fetch).
- Số đo không có bằng chứng ghi `CHƯA XÁC MINH`/`CHƯA ĐO`, không bịa.
- Không sửa source trong slice planning này.

## 1. Mục tiêu + nguyên tắc thiết kế

**Mục tiêu (đo được):**
1. DNSE là nguồn chính cho dữ liệu thị trường (realtime + history + depth + foreign + index + company/news/financials khi có capability).
2. VCI/KBS là fallback theo thế mạnh, không phải nguồn chính mặc định.
3. Không vượt rate limit/quota DNSE: budget chung, routing theo thế mạnh, circuit v2, backpressure.
4. Bộ dữ liệu đồng bộ giữa vninvest BE và Widget (endpoints đã map), không trả rỗng giả.
5. Credential DNSE an toàn: resolver SSOT, fail-closed, không log secret, không query string token.

**Nguyên tắc thiết kế (SSOT):**
1. **Tài liệu DNSE chính thức là SSOT về rate limit/channel** — code/docstring cũ có thể sai (ví dụ docstring `RealtimeDepthChartView` nói vnbroker không cung cấp order book, nhưng cả 3 provider đều có `price_depth`).
2. **Routing theo thế mạnh provider**, không fallback mù: mỗi domain chọn provider chính theo capability đã đo.
3. **Một ngân sách request dùng chung** cho toàn BE (không per-call/per-worker), cấu hình từ SOC, fail-open ngắn hạn.
4. **Đo trước khi đặt số**: mọi rpm/burst/cooldown là đề xuất khởi điểm, phải đo S0; không bịa số đo.
5. **Fail-closed cho credential**: thiếu credential → abort/empty trung thực, không fallback im lặng.
6. **Không scope creep**: depth-chart, company mở rộng, financial unify là follow-up riêng, không nhét vào slice realtime.

## 2. Bảng coverage: dataset -> provider -> model -> widget

| Dataset | Provider chính (hiện tại) | Fallback | Nguồn dữ liệu | Model BE | Endpoint/widget (native view) | Ghi chú / mục tiêu |
|---|---|---|---|---|---|---|
| Daily OHLCV | VCI (config/data_source) | KBS | REST `history` (VCI/KBS) | `DailyPrice` | chart bars (OHLCV) | DNSE hard-disabled (`vnbroker_adapter.py:33-35,375-390`, warn `DNSE_DAILY_OHLCV_DISABLED`); DNSE capability `history` có quota 50k/h (DNSE docs). Bật DNSE daily là follow-up riêng. |
| Intraday tick realtime (tape) | VCI/KBS theo `data_source`/SOC preferred | KBS/VCI | REST `intraday` (page_size) | `IntradayTick` | `RealtimeIntradayView`, tape | Slice RT-1217 thêm DNSE qua credential hệ thống (`vnbroker_adapter.py:231-257`). Target: DNSE primary khi credential sẵn sàng. |
| Intraday tick history (backfill) | DNSE (`dnse_system`) | không (fail-closed nếu thiếu credential) | REST `intraday(date, get_all, page_size=1000)` | `IntradayTick` | backfill/catch-up | Đã chứng minh VNM 2026-12-15 → 2.628 ticks (coordinator đo, CHƯA XÁC MINH độc lập). `tasks.py:2658-2775`. |
| Intraday bar realtime | VCI/KBS (same as tick) | KBS/VCI | REST `intraday` | `IntradayBar`/`IntradayTick` | `RealtimeIntradayView` | Cần đo format/latency. |
| Price board / snapshot realtime | VCI/KBS only | VCI/KBS | REST `fetch_multiple` (VCI async/KBS) | `DailyPrice`/cache | `RealtimePriceBoardView`, `RealtimeTickerView` | `vnbroker_adapter.py:661-675`: DNSE/SSI không dùng ở đường này. DNSE `fetch_multiple` có max_concurrency=8 và **không truyền key** (vnbroker lib) → cần credential handling riêng nếu bật. |
| Order book / depth | Chưa có (trả rỗng) | n/a | REST `price_depth` (DNSE/VCI/KBS đều có) | n/a | `RealtimeDepthChartView` (note `orderbook_not_available`) | Docstring cũ sai; capability có ở cả 3 (native_views.py:967-987). Follow-up `DEPTH-CHART` (không scope RT). |
| Latest trade / close price | VCI/KBS (realtime price) | VCI/KBS | REST `close_price` (DNSE only), `history` | `DailyPrice`/cache | `RealtimeTickerView` | DNSE `close_price` capability; consumer hiện không dùng (CHƯA XÁC MINH). |
| Foreign flow | CHƯA XÁC MINH consumer | n/a | REST `foreign` (DNSE) | CHƯA XÁC MINH | CHƯA XÁC MINH | Capability DNSE có; BE consumer chưa xác minh. |
| Index / breadth | VCI/KBS (global planner) | VCI/KBS | REST `market_index`, `estimated_market_index` (DNSE VN30) | `DailyPrice`/index | `RealtimeBreadthView` | Capability DNSE có; consumer hiện CHƯA XÁC MINH. |
| Company profile | KBS default (`source='KBS'`) | VCI | REST `overview/officers/shareholders/events` | company cache/model? | fundamentals endpoint | `fetch_company_info` chỉ dùng 4 method (`vnbroker_adapter.py:1370-1440`); bỏ affiliate/news/subsidiaries/trading_stats/ratio_summary. |
| News | KBS default | VCI | REST `news` (VCI/KBS; DNSE không có `news` ở explorer) | news cache/model? | fundamentals/news | `fetch_company_info` không fetch news (`:1370`); BE consumer CHƯA XÁC MINH. |
| Financials | KBS default | VCI | REST `balance_sheet/cash_flow/financial_ratios/income_statement/ratio` | financial cache/model? | fundamentals | Cả 3 provider đều có cùng 5 method (vnbroker lib). |
| Corporate actions | VCI (capability) | KBS | REST `corporate_actions` (VCI only) | corporate actions model | fundamentals | VCI-only capability; consumer CHƯA XÁC MINH. |
| Listing / symbols | VCI/KBS (seed) | DNSE/KBS | REST `listing` (DNSE/VCI/KBS) | `GlobalSymbolRegistry` | symbol search | `vnbroker_adapter.py` listing seed `_LISTING_SEED_DATA`; DNSE listing capability có. |
| Whale/CVD/Session facts | Phụ thuộc `IntradayTick` | n/a | Derived từ tick | `WhaleAlertCanonical`, `OrderFlowEvent`, `SessionFacts*` | whale-feed, order-flow, session-facts | `signal_intelligence/tasks.py:79-271` đọc tick `:102,131`; `session_facts_engine.py:114-129,456-468,629-644`. Nếu tick rỗng → whale/CVD rỗng. |

## 3. Kiến trúc đích

### 3.1 Realtime qua DNSE WebSocket (channels + fanout)

`DNSE docs:` WebSocket `wss://ws-openapi.dnse.com.vn`; kết nối ≤8h, ping/pong 3 phút, ≤10 connections/user, ≤200 streams/connection.

Kênh cần subscribe (theo domain):
- `tick.{board_id}` + `tick_extra`: tick realtime (side/avg), board G1 lô chẵn, G4 lô lẻ, T1/T3/T4/T6 thỏa thuận.
- `top_price.{board_id}`: bid/ask (HOSE 3 mức, HNX/UPCOM 10) → feeding depth-chart.
- `ohlc.{resolution}` + `ohlc_closed`: bar realtime.
- `expected_price`: giá dự khớp.
- `market_index`, `estimated_market_index`: index / VN30.
- `foreign`: khối ngoại.
- `session`: phiên.
- `market_index_influence`, `security_definition`: metadata.

Kiến trúc BE:
- Một subscriber DNSE WS (service riêng/worker) duy trì kết nối, reconnect trước 8h, ping 3 phút.
- Fanout qua Redis pub/sub hoặc stream `vninvest:ticks:{symbol}`, `vninvest:depth:{symbol}`, `vninvest:bars:{symbol}`.
- Consumers (materializer, SessionFacts, whale) đọc từ Redis/DB, không gọi REST cho realtime.
- Chỉ dùng REST cho catch-up/backfill và gap.

Lưu ý: `vnbroker lib:` WebSocket thật ở `connector/dnse/websocket.py`; facade `api/stream.py` chỉ nhận vci/kbs/auto, không DNSE. Không dùng facade cho DNSE WS.

### 3.2 REST budget chung (`market_data/provider_budget.py`)

Hiện trạng: SOC config `requests_per_minute`/`burst_limit` (`domain_configs/vnbroker.py:147-148`) **không có consumer runtime**; per-call limiter mặc định tắt (`client.py:34-48`); async limiter bug đơn vị (`async_client.py:423-425`, `rate_limiter.py:44-53`); không có semaphore toàn cục; DNSE connector không retry/proxy/pool/limiter (`http_client.py:146-152`).

Kiến trúc đích:
- Redis token bucket per provider: key `budget:{provider}:{window}`, rpm/burst từ SOC config (cache 30-60s), fail-open ngắn hạn nếu Redis lỗi.
- Wire tại các entrypoint provider trong `vnbroker_adapter.py` (fetch_daily_history, fetch_intraday_tape, fetch_realtime_price, fetch_price_board_snapshots_batch, fetch_company_info, fetch_intraday_tape_history).
- Ưu tiên DNSE cho domain chính, VCI/KBS cho fallback; budget tách theo provider.
- Retry/backoff theo `Retry-After`/429; phân biệt 429 (rate) vs 403 (quota ngày) vs transport.

Số liệu rpm/burst khởi điểm (ĐỀ XUẤT — phải đo S0, không phải số đo):
- DNSE REST: OHLC history 50.000/h (≈833 rpm) nhưng burst thấp hơn; intraday 10.000/h; latest trades 10.000/h; price_depth 10.000/h; foreign 10.000/h; index 1.000/h; working_dates 100/h; instruments 1.000/h; session 1.000/h.
- Khởi điểm an toàn đề xuất: DNSE 600 rpm burst 100, VCI 1200 rpm burst 200, KBS 900 rpm burst 150. **ĐỀ XUẤT, phải đo S0.**

### 3.3 Circuit breaker v2 (Redis)

Hiện trạng: consecutive_failures không window; HALF_OPEN mở toang; ghi DB mỗi request; intraday + DNSE tape không ghi health; frame rỗng tính failure ở daily-history.

Kiến trúc đích:
- State trên Redis: `circuit:{provider}:{symbol}` với CLOSED/OPEN/HALF_OPEN.
- Phân loại lỗi: `rate_limited`, `transport`, `timeout`, `empty`, `auth`.
- HALF_OPEN chỉ cho 1 probe; success → CLOSED, fail → OPEN với cooldown backoff.
- Ghi DB chỉ khi transition (không mỗi request).
- Áp dụng cho mọi provider path (intraday, daily, price board, company).
- Empty frame không poison circuit (giữ rule slice VCI-FIRST: rỗng → continue, không record failure).

### 3.4 Routing dict theo thế mạnh (đề xuất)

| Domain | Primary | Fallback | Lý do |
|---|---|---|---|
| Daily OHLCV | VCI (hiện tại) / DNSE (mục tiêu nếu bật) | KBS | BE hiện hard-disable DNSE daily; DNSE capability + quota có. |
| Intraday tick realtime | DNSE (mục tiêu) | VCI → KBS | DNSE realtime tape + WS; credential hệ thống. |
| Intraday history | DNSE | không (fail-closed) | Backfill đã chạy. |
| Price board | VCI | KBS | BE hiện chỉ VCI/KBS; DNSE fetch_multiple không truyền key. |
| Depth | DNSE/VCI/KBS (price_depth) | VCI/KBS | Capability có ở cả 3; BE hiện trả rỗng. |
| Foreign | DNSE | VCI/KBS (nếu có) | DNSE capability. |
| Index | VCI (hiện tại) | KBS | DNSE capability estimated_market_index VN30. |
| Company | KBS (hiện tại) | VCI | Capability coverage lớn nhất KBS. |
| News | VCI/KBS | n/a | DNSE không có news explorer. |
| Financials | KBS/VCI (bất kỳ) | n/a | Cả 3 giống nhau. |
| Corporate actions | VCI | n/a | VCI-only. |
| Listing | VCI/KBS | DNSE | Cả 3 có. |

### 3.5 Credential resolver SSOT

Hiện trạng: 3 store DNSE song song, 2 hệ mã hóa; backfill dùng `SystemBrokerCredential` rồi fallback legacy (`tasks.py:2687-2703`); raw PAT qua query string (`?token=`) cạnh `?ticket=`; `CORE_PAT_PEPPER` default dev; `get_secrets()` nuốt lỗi decrypt trả `{}`; secret rải qua env nhiều container.

Kiến trúc đích:
- Một resolver SSOT: `identity_access/broker_credentials.py::resolve_dnse_credentials(purpose)` trả `(api_key, api_secret, source_store)` hoặc None.
- Ưu tiên: SecretStore versioned (BROKER_SECRET_KEY) cho user+system; fallback legacy có cảnh báo; migrate dần.
- Fail-closed: thiếu credential → abort/empty, log không secret.
- WS connector dùng cùng resolver (không đọc env riêng).
- Tắt `?token=` compat sau migration ticket; pepper bắt buộc env (không default).
- Least privilege: credential scope theo purpose (realtime/backfill/company), rotation có version.

### 3.6 Backfill / catch-up

- Dùng DNSE history cho gap (đã chứng minh).
- Queue backlog xử lý theo thứ tự: manual_on_demand (≈46k) → eod (≈6k) → offhours (≈15k) (số coordinator báo, CHƯA XÁC MINH).
- Rate budget + circuit v2 + retry/backoff.
- Idempotency/presence check hiện có (`tasks.py:2705-2759`).

## 4. Kế hoạch slice theo thứ tự triển khai

Ưu tiên: đo → budget → circuit → WS → routing → credential → cắt tải → backpressure. Mỗi slice nhỏ, merge được, rollback riêng.

| # | Slice ID (đề xuất) | Mục tiêu | Dependency | Độ phức tạp |
|---|---|---|---|---|
| S0 | `DNSE-MEASURE-0120` | Đo baseline req/h theo provider/domain, latency, WS stability, quota headers | none | Thấp |
| S1 | `PROVIDER-BUDGET-0120` | `market_data/provider_budget.py` Redis token bucket + wire entrypoints | S0 | Trung bình |
| S2 | `CIRCUIT-V2-0120` | Circuit Redis v2, classify lỗi, half-open 1 probe, transition logging | S1 | Trung bình |
| S3 | `DNSE-WS-REALTIME-0121` | Subscriber WS DNSE + Redis fanout + reconnect/ping | S0, S5 (credential) | Cao |
| S4 | `ROUTING-BY-STRENGTH-0121` | Routing dict theo thế mạnh + config SOC | S1, S2 | Trung bình |
| S5 | `CREDENTIAL-SSOT-0121` | Resolver SSOT + migrate stores + tắt `?token=` | none (ưu tiên trước S3) | Trung bình |
| S6 | `CUT-DUPLICATE-LOAD-0121` | Session gate, dedup price board, bỏ full-universe ngoài phiên | S1, S4 | Trung bình |
| S7 | `DEPTH-CHART-0122` | Dùng `price_depth` thật, bids/asks real | S3/S4 | Trung bình |
| S8 | `COMPANY-EXPAND-0122` | Mở rộng company info theo capability provider | S4 | Thấp-Trung bình |
| S9 | `BACKPRESSURE-OBS-0122` | Queue/worker pool, metrics, alert, dashboard | S1-S6 | Trung bình-Cao |
| S10 | `DNSE-DAILY-ENABLE-0122` | Bật DNSE daily (nếu quota/budget cho phép) | S0, S1, S2, S4 | Trung bình |

### 4.1 S0 — Đo lường (không sửa runtime)

- **Mục tiêu:** đo req/h theo provider/domain, latency p50/p95, WS reconnect, quota headers, queue depth.
- **SCOPE:** scripts đo (không source runtime) + evidence `docs/evidence/dnse-measure-*/`.
- **AC:** có bảng số liệu kèm lệnh tái hiện; identify top consumers; không PASS nếu chưa đo.
- **Rollback:** n/a (chỉ đo).

### 4.2 S1 — Budget chung

- **Mục tiêu:** `market_data/provider_budget.py` token bucket Redis per provider, wire entrypoints.
- **SCOPE:** new file `packages/core/backend/src/market_data/provider_budget.py`; sửa `vnbroker_adapter.py` entrypoints (`fetch_daily_history`, `fetch_intraday_tape`, `fetch_realtime_price`, `fetch_price_board_snapshots_batch`, `fetch_company_info`, `fetch_intraday_tape_history`).
- **AC:** unit test token bucket (mock Redis); SOC config rpm/burst có hiệu lực; fail-open ngắn hạn khi Redis lỗi; không vượt budget trong test load.
- **Rollback:** revert entrypoint calls (budget becomes no-op).

### 4.3 S2 — Circuit v2

- **Mục tiêu:** Redis circuit classify lỗi, half-open 1 probe, transition logging.
- **SCOPE:** `market_data/vnbroker_provider_health.py` + adapter consumers.
- **AC:** state transitions tested; HALF_OPEN only one probe; empty frame không poison; intraday/DNSE tape ghi health.
- **Rollback:** revert to in-memory/cache circuit (slice VCI-FIRST compat).

### 4.4 S3 — DNSE WebSocket realtime

- **Mục tiêu:** subscriber WS + Redis fanout, reconnect <8h, ping 3 phút, ≤10 conn/≤200 streams.
- **SCOPE:** new service `market_data/dnse_ws_subscriber.py` (hoặc worker), Redis pub/sub; credential resolver (S5).
- **AC:** reconnect test; fanout tick/depth/bar; no REST polling for realtime; log reconnect count.
- **Rollback:** disable subscriber, fallback REST polling.

### 4.5 S4 — Routing theo thế mạnh

- **Mục tiêu:** routing dict per domain, SOC preferred respected everywhere (fix intraday ignore SOC: `vnbroker_adapter.py:235-236`).
- **SCOPE:** adapter + `realtime_prefetch.py:562-581` + company/financial path.
- **AC:** routing table tests; intraday uses SOC preferred; fallback chain deterministic.
- **Rollback:** revert to data_source only.

### 4.6 S5 — Credential SSOT

- **Mục tiêu:** `resolve_dnse_credentials(purpose)`; migrate legacy; tắt `?token=`.
- **SCOPE:** `identity_access/broker_credentials.py` (new); `user_workspace` WS/SSE auth; settings pepper.
- **AC:** resolver tests; no secret in logs; missing credential fail-closed; ticket-only WS.
- **Rollback:** keep legacy fallback (resolver returns legacy).

### 4.7 S6 — Cắt tải trùng

- **Mục tiêu:** session gate (chỉ fetch trong phiên), dedup price board, remove 24/7 full-universe polling.
- **SCOPE:** `realtime_prefetch.py`, beat schedule, price board.
- **AC:** outside session no full-universe fetch; dedup count; req/h giảm (đo).
- **Rollback:** restore schedule.

### 4.8 S7 — Depth chart thật

- **Mục tiêu:** `RealtimeDepthChartView` dùng `price_depth` (native_views.py:967-987).
- **SCOPE:** native_views + adapter depth helper.
- **AC:** bids/asks non-empty in test/staging; no synthetic data.
- **Rollback:** revert to empty + note.

### 4.9 S8 — Company expand

- **Mục tiêu:** fetch affiliate/news/subsidiaries/trading_stats/ratio_summary theo capability (`fetch_company_info:1370`).
- **SCOPE:** adapter company/financials.
- **AC:** provider capability matrix tests; no crash on missing method.
- **Rollback:** revert to 4 methods.

### 4.10 S9 — Backpressure + observability

- **Mục tiêu:** queue concurrency/worker pools, metrics, alert, dashboard.
- **SCOPE:** celery config, monitoring, SOC panel.
- **AC:** queue depth metric; alert on rate limit; no head-of-line blocking.
- **Rollback:** restore concurrency.

### 4.11 S10 — DNSE daily enable (tùy chọn)

- **Mục tiêu:** bật DNSE daily nếu S0 budget cho phép.
- **SCOPE:** adapter `_DAILY_HISTORY_ALLOWED_SOURCES`, `_resolve_daily_history_source`.
- **AC:** DNSE daily returns data; fallback VCI/KBS; no regression.
- **Rollback:** hard-disable DNSE daily (current).

## 5. Việc làm NGAY (không chờ slice)

1. **Backfill gap tick 04/12-16/12** bằng DNSE history (đã chứng minh chạy: VNM 2026-12-15 → 2.628 ticks). Chạy `backfill_intraday_tick_system` cho symbols ưu tiên (VN30/VN100) theo ngày thiếu. Theo dõi AC5/AC6 slice INTRADAY-VCI-FIRST.
2. **Xử lý queue backlog** theo thứ tự: manual_on_demand (≈46k) → eod (≈6k) → offhours (≈15k) (số coordinator báo, CHƯA XÁC MINH). Dùng rate budget + circuit; không hammer DNSE.
3. **Verify credential staging**: `SystemBrokerCredential` provider `dnse` purpose `backfill` tồn tại (đã có theo coordinator). Chạy masked_preview, không log secret.
4. **Verify KBS health row** (slice VCI-FIRST AC4): `get_provider_health('KBS')` — nếu không có row thì code-skip chưa hiệu lực.
5. **Ops mitigation slice VCI-FIRST** (baseline → đổi data_source KBS→VCI → verify tick mới → deploy → verify) theo thứ tự chốt.
6. **Theo dõi warmed_up_count/sources** sau deploy; nếu ngoài giờ → ghi CHƯA CHẠY + cách phân biệt.

## 6. Rủi ro chính + câu hỏi cần Owner chốt

**Rủi ro chính:**
1. DNSE quota ngày 403 (OA-401) nếu backfill lớn không budget → phải S1 trước scale.
2. WS DNSE ≤10 connections/≤200 streams → cần subscriber tập trung, không mỗi worker.
3. Credential rải qua env/3 store → rủi ro leak; cần S5.
4. VCI/KBS stream polling 1s × mọi symbol → tải cao; cần S6.
5. Circuit half-open hiện tại mở toang → cần S2.
6. Whale/CVD/SessionFacts rỗng nếu tick rỗng → phải backfill gap.
7. Company/news capability khác nhau → routing theo thế mạnh tránh gọi method không tồn tại.

**Câu hỏi cần Owner chốt:**
1. Dùng key DNSE hệ thống cho realtime (cùng backfill) hay key riêng? (Ảnh hưởng quota/budget và rotation.)
2. Ngân sách rpm khởi điểm có chấp nhận đề xuất (DNSE 600, VCI 1200, KBS 900) hay cần số khác? (Phải đo S0.)
3. Có mua/gói DNSE trả phí (tăng quota) không? (Ảnh hưởng S10/S6.)
4. Proxy/egress cho KBS (hiện fetch_multiple mất proxy) có cần sửa không?
5. Depth chart có ưu tiên không? (S7)
6. Company info mở rộng (affiliate/news/subsidiaries/trading_stats/ratio_summary) có cần không, hay giữ 4 method?
7. Financial unify across 3 provider có cần không (hiện cả 3 giống nhau)?
8. Có cho phép S3 (DNSE WS) chạy trước S5 (credential SSOT) nếu dùng env hiện tại không? (Khuyến nghị S5 trước.)

## 7. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode/subq-savant-1.4-free#max, opencode/muse-ember-1.1-free#max
```

Auditor độc lập theo provider/slot (Owner directive 2026-12-16). Coordinator phải re-check identity thật từ system-reported trước khi chọn auditor.

## 8. Lessons áp dụng

`Lessons áp dụng: [L-002, L-M02-multi-agent, L-005, L-B01, L-B02, L-V01, L-V04, L-G02]`

Checklist tick (cite file:line):
- [ ] L-002 (`docs/LESSONS/multi-agent.md:19`): khai claim TRƯỚC khi sửa — claim commit `1d5cfbcd2` đã có.
- [ ] L-M02-multi-agent (`docs/LESSONS/multi-agent.md:94`): branch = `feat/intraday-dnse-rt-1217` đúng y ký tự.
- [ ] L-005 (`docs/LESSONS/multi-agent.md:55`): `git status --short` sạch + hook verify trước worktree mới.
- [ ] L-B01 (`docs/LESSONS/backend.md:6`): BE test cần Postgres thật trên VPS.
- [ ] L-B02 (`docs/LESSONS/backend.md:20`): xác nhận đường dẫn test đúng.
- [ ] L-V01 (`docs/LESSONS/verification.md:10`): mock per-source để đo, không chờ thật.
- [ ] L-V04 (`docs/LESSONS/verification.md:73`): assert giá trị thật (budget/token, secret không log).
- [ ] L-G02 (`docs/LESSONS/build-gates.md:19`): không báo PASS cho thứ chưa chạy.

## 9. CHƯA XÁC MINH / cần đo

- Baseline req/h thực tế theo provider/domain (S0).
- Latency p50/p95 DNSE REST/WS.
- WS reconnect stability (≤8h).
- Quota headers thực tế (X-RateLimit-Remaining/Reset).
- Queue backlog chính xác (≈46k/6k/15k là coordinator báo).
- Consumer financial/news/foreign/index (BE có dùng không).
- Endpoint widget chính xác (dùng native view names, path CHƯA XÁC MINH).
- Credential key names trong `SystemBrokerCredential` (client_id/client_secret vs api_key/api_secret).
- Signature realtime intraday DNSEQuote.
- Whether DNSE daily should be enabled (quota).

