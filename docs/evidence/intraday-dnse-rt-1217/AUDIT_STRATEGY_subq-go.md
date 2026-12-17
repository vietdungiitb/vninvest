# AUDIT STRATEGY — DNSE_PRIMARY_STRATEGY_PLAN.md

> Slot auditor: `subq-go` (`opencode/subq-savant-1.4-free#max`, highest-variant `max`) · Ngày 2026-12-17
> Đối tượng: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md`
> Revision kiểm: `78c061d9206eabd90360a332b25b8819e57fcd70` (HEAD worktree `D:\Mujoco Projects\wt\intraday-dnse-rt-1217`, branch `feat/intraday-dnse-rt-1217`) — **KHỚP** sha được giao.
> Phương pháp: chỉ đọc; mở file thật trong worktree; đối chiếu `vnbroker` 3.11.0 tại `D:\Mujoco Projects\vnbroker` (`pyproject.toml` version = 3.11.0); tài liệu DNSE chính thức `developers.dnse.com.vn/docs/guide/market-data/connect` + `/docs/guide/ratelimits`.
> Không đọc verdict của slot auditor khác trước khi chốt. Ký hiệu `P:<n>` = dòng trong plan đang audit.

## 1. Verdict

**NEED_REVISION**

Bốn objection chặn (O1-O4); các điểm nhỏ m1-m13 ở §3. Điểm mạnh và các claim đã kiểm đúng vẫn giữ nguyên (§2, §8).

- **O1 (major) — Budget "một bucket/provider" mâu thuẫn với rate limit DNSE vốn theo TỪNG endpoint.** Plan viết `Redis token bucket per provider` (P:82) và `budget tách theo provider` (P:84), trong khi chính bảng P:88 trích DNSE docs cho thấy giới hạn khác nhau từng endpoint: OHLC 50.000/h nhưng trades/quotes/foreign/expected-price chỉ 10.000/h, index/session 1.000/h, working_dates 100/h (`developers.dnse.com.vn/docs/guide/ratelimits`). Đề xuất DNSE 600 rpm (P:89) = **36.000 req/h**: an toàn cho OHLC nhưng **gấp 3,6 lần** trần 10.000/h của trades/quotes/foreign, **36 lần** trần 1.000/h của index/session và **360 lần** trần 100/h của working_dates. Một bucket theo provider không thể enforce các trần theo endpoint này. Sửa: key `budget:{provider}:{endpoint|domain}:{hour|day}`, hai cửa sổ (rate/h + quota/ngày), tách lớp realtime (ưu tiên) vs backfill, giữ headroom.
- **O2 (major) — Quota/ngày bị bỏ khỏi thiết kế budget dù rủi ro 403 đã được nêu.** §3.2 chỉ liệt kê rate/h (P:88); DNSE docs còn quota/24h cho từng endpoint (OHLC 100.000/ngày, trades/quotes/foreign 100.000/ngày, index/session 10.000/ngày, working_dates 1.000/ngày). Ở 600 rpm liên tục, quota 100k bị đốt trong ~2,8h. §6 nêu rủi ro `quota ngày 403 (OA-401)` (P:246) nhưng S1 AC (P:168) không có cửa sổ ngày, không có hành vi khi 403 (pause tới `X-RateLimit-Reset`, metrics, backoff phân biệt 429/403), và không có test quota.
- **O3 (major) — S3 (WS DNSE) thiếu sizing stream/connection, singleton và ngữ nghĩa delivery.** Plan nêu đúng trần `10 connections/user, 200 streams/connection` (P:57; khớp DNSE docs) nhưng: (a) không đếm universe × channel để biết cần bao nhiêu stream (đơn vị "stream" chưa định nghĩa — per channel hay per channel×symbol; nếu per channel×symbol thì 6 kênh × N mã rất nhanh vượt 2.000 stream khả dụng); (b) không có leader-lock/singleton cho subscriber trong khi deploy overlap hoặc chạy 2 instance sẽ đốt connection và nhân đôi stream (P:70-71 chỉ nói "một subscriber"); (c) chưa chốt pub/sub hay Redis Stream (P:71 "hoặc") — pub/sub mất message khi consumer down, không có replay/gap-recovery; (d) chưa có offset/dedup/at-least-once; (e) chưa có quy trình overlap hai key khi rotate credential cho WS đang sống (P:130 chỉ nói "rotation có version"). S3 AC (P:182) chưa phủ các mục này.
- **O4 (major) — Thứ tự slice tự mâu thuẫn và đặt WS trước lớp chống tải.** S3 (P:148) khai dependency `S0, S5` nhưng S5 nằm SAU S3 trong bảng (P:150), dù chính S5 ghi "ưu tiên trước S3"; nếu thi hành theo số thứ tự thì S3 bị chặn. S3 (WS realtime) lại đứng trước S6 (cắt tải trùng, P:151) và S9 (backpressure, P:154): lúc WS lên sẽ chạy song song với polling 24/7 hiện tại, không có queue/backpressure/metrics. S10 (P:155) chỉ phụ thuộc S0,S1,S2,S4, không có S6/S9, nên có thể bật daily DNSE thêm tải khi chưa có session gate/backpressure. S4 (routing sang DNSE) có thể lên trước S5 (credential SSOT) vì S4 không phụ thuộc S5. Sửa: chốt một thứ tự thi hành tuyến tính (S0 → S5 → S1 → S2 → S4 → S6 → S3 → S9 → S7/S8 → S10) hoặc renumber, và thêm dependency S10 ⊇ {S6, S9}.
## 2. Bảng citation đã kiểm (25 mục, mở file trực tiếp)

| # | Citation trong plan | Vị trí thật đã mở | Kết quả |
|---|---|---|---|
| 1 | `vnbroker_adapter.py:33-35` (P:37) | `_SUPPORTED_PROVIDER_SOURCES` :34, `_DAILY_HISTORY_ALLOWED_SOURCES = ('VCI','KBS')` :35 | KHỚP ý; lệch 2 dòng |
| 2 | `vnbroker_adapter.py:375-390` (P:37) | `_resolve_daily_history_source` — DNSE hard-disable + warn `DNSE_DAILY_OHLCV_DISABLED` :375-390 | KHỚP |
| 3 | `vnbroker_adapter.py:231-257` (P:38) | `_fetch_intraday_frame` đúng khoảng; nhưng :244 `Vnbroker().stock(...)` dùng credential env, KHÔNG phải system credential | KHỚP khoảng / CHÊNH ngữ nghĩa |
| 4 | `vnbroker_adapter.py:235-236` (P:187) | `config = get_active_config()`; `preferred_source = config.data_source` — và `_build_intraday_source_candidates` :158-172 dùng `fallback_to_config=False` nên SOC preferred bị bỏ qua | KHỚP |
| 5 | `vnbroker_adapter.py:661-675` (P:41) | price-board chỉ VCI/KBS, override VCI, cap primary+1 fallback | KHỚP |
| 6 | `vnbroker_adapter.py:1370-1440` (P:46) | `fetch_company_info` đúng 4 method overview/officers/shareholders/events | KHỚP |
| 7 | `native_views.py:967-987` (P:42) | `RealtimeDepthChartView` trả bids/asks rỗng + note `orderbook_not_available`; docstring "vnbroker không cung cấp order book" :970-971 | KHỚP |
| 8 | `domain_configs/vnbroker.py:147-148` (P:79) | `requests_per_minute: int = 60`; `burst_limit: int = 10` | KHỚP |
| 9 | `data_ingest/tasks.py:2658-2775` (P:39) | task `backfill_intraday_tick_system` khai báo :2658-2665, thân task tới >2775 | KHỚP |
| 10 | `data_ingest/tasks.py:2687-2703` (P:122) | `SystemBrokerCredential` purpose `backfill` :2693-2696 → fallback `get_system_provider_credentials` :2697-2703 | KHỚP |
| 11 | `data_ingest/tasks.py:2705-2759` (P:137) | presence/coverage check trước bulk_create | KHỚP |
| 12 | `signal_intelligence/tasks.py:79-271` (P:51) | task `detect_and_store_global_whale_alerts` :79-271 (return :266-271); `IntradayTick` :102, :131 | KHỚP |
| 13 | `session_facts_engine.py:114-129` (P:51) | `_load_session_rows` | KHỚP |
| 14 | `session_facts_engine.py:456-468` (P:51) | `_load_intraday_tick_values` (+ `_prefer_dnse_tick_rows` :450-453) | KHỚP |
| 15 | `session_facts_engine.py:629-644` (P:51) | `compute_market_cvd_from_ticks` | KHỚP |
| 16 | `realtime_prefetch.py:562-581` (P:188) | SOC `preferred_provider` → `data_source` → VCI, có `_provider_available` | KHỚP |
| 17 | `client.py:34-48` (P:79) | module-level limiter tắt mặc định, opt-in `configure_rate_limiter` | KHỚP một phần (xem m4) |
| 18 | `async_client.py:423-425` + `rate_limiter.py:44-53` (P:79) | `get_provider_limiter(netloc, Config.RATE_LIMIT_RPM)` trong khi `TokenBucketRateLimiter.__init__` nhận `rate` = token/giây ⇒ bug đơn vị (RPM=300 bị dùng như 300 token/s) | KHỚP |
| 19 | `http_client.py:146-152` (P:79) | `requests.request(...)` trần (timeout), không retry/proxy/pool/limiter | KHỚP |
| 20 | Bảng rate DNSE (P:88) | DNSE docs Rate Limits: OHLC 50k/h, trades 10k/h, latest trades 10k/h, quotes 10k/h, foreign 10k/h, session 1k/h, expected price 10k/h, market index 1k/h, closed price 1k/h, working dates 100/h, instruments 1k/h | KHỚP rate/h; THIẾU quota/ngày |
| 21 | WS limits (P:57) | DNSE docs connect: `wss://ws-openapi.dnse.com.vn`, 8h/connection, server PING 3 phút, PONG ≤1 phút, tối đa 10 connections/user, 200 streams/connection | KHỚP |
| 22 | `vnbroker lib:` price_depth cả 3 (P:42) | `explorer/dnse/quote.py:524`, `explorer/vci/quote.py:726`, `explorer/kbs/quote.py:762` | KHỚP |
| 23 | `vnbroker lib:` fetch_multiple max_concurrency=8, không key (P:41) | `explorer/dnse/quote.py:670-677` — classmethod, `max_concurrency: int = 8`, không có tham số api_key | KHỚP |
| 24 | `vnbroker lib:` WS thật ở connector, facade chỉ vci/kbs/auto (P:75) | `connector/dnse/websocket.py` tồn tại; `api/stream.py:144-147` `valid_sources = ["vci", "kbs", "auto"]` | KHỚP |
| 25 | 8 lessons (P:280-287) | `docs/LESSONS/{multi-agent.md:19,55,94; backend.md:6,20; verification.md:10,73; build-gates.md:19}` đúng tiêu đề tương ứng | KHỚP theo dòng |

Tổng: 25/25 mở được; 23 khớp, 1 lệch khoảng dòng (#1), 1 chênh ngữ nghĩa (#3). Không có citation trỏ file không tồn tại.
## 3. Findings nhỏ (m1-m13) — không chặn riêng lẻ nhưng phải sửa khi revise

- **m1 (citation ngữ nghĩa):** P:38 gán `vnbroker_adapter.py:231-257` cho "DNSE qua credential hệ thống". Tại revision này `_fetch_intraday_frame` :231-257 dùng `Vnbroker().stock(...)` :244 (credential env, không phải `SystemBrokerCredential`); cơ chế system credential nằm ở `data_ingest/tasks.py:2687-2703` và `fetch_intraday_tape_history` (`vnbroker_adapter.py:1210+`). Ngoài ra `git diff --stat origin/dev...HEAD` chỉ có 3 file docs — chưa có thay đổi code nào, nên citation này là đích đến, không phải bằng chứng hiện trạng.
- **m2 (off-by-two):** P:37 `vnbroker_adapter.py:33-35` — tuple thật ở dòng 35; dòng 33-34 là logger/`_SUPPORTED_PROVIDER_SOURCES`.
- **m3 (news):** P:47 "DNSE không có `news` ở explorer". Thực tế `vnbroker/explorer/dnse/news.py:35` có `DNSENews` (đăng ký :184) nhưng là fallback trả DataFrame rỗng vì DNSE OpenAPI không có endpoint news. Ý đúng, câu chữ sai.
- **m4 (rate limiter):** P:79 "per-call limiter mặc định tắt (client.py:34-48)" đúng cho sync khi chưa cấu hình, nhưng đường async luôn vào `get_provider_limiter` với RPM dùng như token/s (`async_client.py:423-425`) và sync cũng dùng provider limiter khi `_rate_limiter` được bật (`client.py:250-254`). Bug đơn vị là thật nhưng mô tả thì chỉ nhắc async.
- **m5 (circuit classify):** P:97-101 khai `empty` là một lớp lỗi nhưng cùng bullet lại yêu cầu "Empty frame không poison circuit" — định nghĩa rõ `empty` là tín hiệu non-failure (metric) để implementer không hiểu ngược.
- **m6 (fallback chain):** P:108 nói intraday fallback `VCI → KBS`; thực tế `_INTRADAY_FALLBACK_SOURCES = _SUPPORTED_PROVIDER_SOURCES` = VCI,KBS,DNSE,SSI (`vnbroker_adapter.py:112`) và preferred có thể là KBS/DNSE/SSI. Không sai về thế mạnh, nhưng chưa mô tả đúng chuỗi hiện tại.
- **m7 (nhất quán chéo provider):** DNSE tick realtime (P:108) nhưng price board vẫn VCI/KBS (P:110) cho cùng symbol ⇒ widget có thể hiển thị tick DNSE và giá board VCI lệch nhau (độ trễ/khác nguồn). Plan chưa có reconciliation/consistency rule hay lý do giữ VCI board.
- **m8 (backlog):** P:135/P:237 dùng "eod"/"offhours"; queue thật là `enrichment_eod` và `enrichment_offhours` (`queue_policy.py:12-15`). Chưa có ước lượng thời gian xả backlog: 67k task × ≥1 request, ở trần intraday 10k/h đã là ≥6,7h; với paging thực tế (2.628 tick VNM ≈ 3 trang page_size 1000) cỡ ~20h; chưa có hành vi pause khi 403 quota.
- **m9 (universe):** Không có con số universe (số symbol) ở bất kỳ đâu, nên không thể kiểm stream/connection hay ước lượng tải.
- **m10 (coverage table):** thiếu dòng cho: `session` + trading calendar (`working_dates`); `security_definition` (trần/sàn/tham chiếu/trạng thái) — các kênh này có ở P:60-67 nhưng không có model/consumer; `expected_price` (ATO/ATC); odd-lot/put-through boards G4/T1/T3/T4/T6 (đã được consume thật ở tape history: `vnbroker_adapter.py:1129, 1306-1316`); foreign room; derivatives/warrants/ETF; index constituents. Phía consumer: thiếu SSE/WS push của `signal_intelligence`/`user_workspace`, và widget surface chỉ là tên native view ("path CHƯA XÁC MINH" P:297) chứ chưa enumerate.
- **m11 (Owner questions):** Q2 (chấp nhận rpm) là quyết định sớm khi chưa có S0; Q4 (KBS proxy) là bugfix kỹ thuật hơn là quyết định Owner; Q8 (S3 trước S5) chính plan đã tự trả lời "khuyến nghị S5 trước" (P:262) nên không cần Owner. Thiếu: quyền phân phối lại market data DNSE cho người dùng widget, retention tick, SLA/latency mục tiêu, thứ tự ưu tiên realtime vs backfill khi chung quota, mức gói DNSE trả phí cụ thể, realtime có thuộc tính năng tier-gated không.
- **m12 (rate list):** P:88 thiếu `expected_price` 10k/h và toàn bộ quota/ngày; tên "price_depth" là method vnbroker còn DNSE docs gọi là Quotes (chấp nhận được nhưng nên ghi rõ mapping).
- **m13 (mâu thuẫn nội tại):** P:38 viết intraday "theo `data_source`/SOC preferred" trong khi P:187 (và code :235-236) xác nhận intraday BỎ QUA SOC preferred. Sửa P:38 thành "theo data_source; SOC preferred chưa áp dụng (S4)".
## 4. Số học & rate limit

**Đã kiểm bằng nguồn chính thức (DNSE docs):**

- Bảng rate/h của plan (P:88) khớp từng dòng với `developers.dnse.com.vn/docs/guide/ratelimits` (OHLC 50k/h; trades/latest trades/quotes/foreign/expected price 10k/h; session/market index/closed price/instruments 1k/h; working dates 100/h). Đây là rate/h **theo từng endpoint và từng API key**, còn quota/24h đi kèm (OHLC 100k/ngày; trades/quotes/foreign 100k/ngày; index/session 10k/ngày; working dates 1k/ngày). Plan chỉ chép nửa đầu.
- `50.000/h ≈ 833 rpm` đúng: 50.000 / 60 = 833,33. Tương tự 10.000/h = 166,67 rpm; 1.000/h = 16,67 rpm; 100/h = 1,67 rpm.
- 429 = vượt rate (header `X-RateLimit-*`), 403 `OA-401` = vượt quota ngày (plan ghi đúng ở P:246 và P:85 một phần).

**Đề xuất rpm (ĐỀ XUẤT chưa đo) — tự mâu thuẫn với chính quota đã nêu:**

- DNSE 600 rpm = 10 req/s = 36.000/h. Chỉ an toàn cho OHLC (50k/h, và vẫn đốt quota 100k/ngày trong ~2,8h nếu chạy liên tục). Với trades/quotes/foreign (10k/h) là 3,6 lần; index/session (1k/h) 36 lần; working dates (100/h) 360 lần.
- VCI 1200 rpm = 72.000/h và KBS 900 rpm = 54.000/h: plan không dẫn tài liệu giới hạn VCI/KBS nào, nên đây là giả thuyết không có cơ sở để audit; bắt buộc S0 phải đo (và nếu VCI/KBS cũng limit theo endpoint thì cùng vấn đề O1).
- Kết luận: các con số có thể giữ làm "khởi điểm đề xuất", nhưng chỉ sau khi budget được thiết kế theo endpoint + cửa sổ ngày (O1/O2); không được merge S1 với một bucket/provider như mô tả hiện tại.

**Các con số khác trong brief:**

- `130k req/h`: **KHÔNG có trong tài liệu này** và không tìm thấy nguồn trong repo docs → CHƯA XÁC MINH, không dùng được làm baseline.
- `worst-case 44.940s`: **KHÔNG có trong tài liệu này**; con số 44.940s khớp `docs/PLAN_INGEST_VCI_GUARD_1216.md:106` (1498 × (10+20)s) của slice INGEST-VCI-GUARD-1216, không phải slice DNSE. Không áp số của slice khác sang đây.
- Universe/backlog: plan chỉ có backlog `≈46k / ≈6k / ≈15k` (P:135, P:237) đã tự ghi CHƯA XÁC MINH; không có universe. Ước lượng xả backlog ở m8; ước lượng stream ở O3.

## 5. Thứ tự slice S0-S10

**Dependency hợp lý:**

- S0 (đo) trước mọi thứ: đúng nguyên tắc "đo trước khi đặt số" (P:29).
- S1 (budget) → S2 (circuit) → S9 (backpressure) là chuỗi hợp lý.
- S5 không phụ thuộc gì và đúng là phải trước S3 (WS cần resolver).
- S6 (cắt tải) phụ thuộc S1/S4 hợp lý.
- S8 (company) phụ thuộc S4 hợp lý.

**Vấn đề (chi tiết ở O4):**

1. S3 phụ thuộc S5 nhưng đứng trước S5 trong bảng → mâu thuẫn thứ tự.
2. S3 lên trước S6/S9 → WS realtime + polling 24/7 song song, không backpressure/metrics.
3. S10 thiếu S6/S9 → bật daily thêm tải khi chưa có session gate/backpressure.
4. S4 có thể lên trước S5 → routing sang DNSE trong khi credential còn rải 3 store.
5. S7 chỉ cần S4 nếu dùng REST `price_depth` (đã có ở cả 3 provider); phụ thuộc S3 là quá chặt nhưng không gây hại.
6. Thiếu slice/hạng mục: migrate consumer sang Redis fanout (SessionFacts/whale/materializer), tắt REST polling sau khi WS chạy, reconciliation DNSE↔VCI, runbook vận hành WS (leader lock, rotation), và tuyên bố non-goal cho trading/derivatives nếu ngoài phạm vi.
## 6. Thiếu sót coverage / consumer (chi tiết cho m10)

| Domain còn thiếu | Bằng chứng khả dụng | Hệ quả nếu không bổ sung |
|---|---|---|
| Session + trading calendar | Kênh `session.{product_group}.{board}` và endpoint `working_dates` (100/h) trong DNSE docs; P:60-67 có liệt kê `session` | S6 (session gate) và mọi quyết định "trong phiên/ngoài phiên" không có nguồn dữ liệu chuẩn |
| Security definition (trần/sàn/tham chiếu/trạng thái) | `security_definition.{board}`; payload có `ceilingPrice/floorPrice/basicPrice/securityStatus` | Không validate được giá tick, không biết mã bị halt; whale/CVD dễ nhiễu khi giá bất thường |
| Expected price ATO/ATC | `expected_price.{board}`; vnbroker `CHANNELS` :146 | Thiếu dữ liệu phiên định kỳ; không có model/consumer |
| Odd-lot / put-through | Đã consume thật: `_DNSE_PUT_THROUGH_BOARDS` :1129, board G4 :1308-1310, put-through :1311-1313 | Coverage table không phản ánh dữ liệu đang chạy; dễ bỏ sót khi tính volume |
| Foreign room | Payload `foreign` có `foreignerOrderLimitQuantity`, `foreignerBuyPossibleQuantity` | Plan chỉ nói "foreign flow"; room là nghiệp vụ khác, chưa có model |
| Price board từ WS | `top_price` realtime trong khi P:110 giữ VCI/KBS board | Hai nguồn giá song song cho cùng symbol, chưa có lý do/nhất quán |
| Derivatives / warrants / ETF | vnbroker có `connector/dnse/trade_derivatives.py`; DNSE docs có nhóm DVX/FIO | Không có non-goal tuyên bố; dễ hiểu nhầm là "bộ dữ liệu đầy đủ" |
| Index constituents | Chưa có trong plan | Breadth/index chỉ có thể tính từ danh sách rổ không có nguồn |
| Consumer SSE/WS push | `signal_intelligence/consumers.py`, `user_workspace` WS auth (P:195 nhắc trong S5 scope) | Consumer map mới chỉ có native views; thiếu push path thực tế |
| `IntradayBar` | P:40 dùng `IntradayBar`/`IntradayTick` lẫn lộn | Không rõ model nào sở hữu bar realtime |
| `market_index_influence` | P:67 liệt kê kênh nhưng không có consumer/model | Kênh "metadata" không mục đích |

## 7. Câu hỏi Owner (8 câu)

| # | Câu hỏi (P:255-262) | Đánh giá |
|---|---|---|
| Q1 | Key DNSE hệ thống dùng cho realtime hay key riêng | ĐÚNG và cần chốt ngay — rate limit tính theo API key, ảnh hưởng quota/budget/rotation |
| Q2 | Chấp nhận rpm đề xuất (DNSE 600, VCI 1200, KBS 900) | CHƯA NÊN hỏi ở dạng "chấp nhận số"; nên hỏi "đồng ý nguyên tắc đo S0 rồi mới chốt số" — hỏi trước khi đo là ngược nguyên tắc P:29 |
| Q3 | Mua/gói DNSE trả phí để tăng quota | ĐÚNG và cần — quyết định S10/S6 |
| Q4 | Sửa proxy/egress KBS | KHÔNG thuộc Owner: đây là bugfix kỹ thuật (fetch_multiple mất proxy), planner/engineer tự quyết theo quy trình |
| Q5 | Ưu tiên depth chart | ĐÚNG (quyết định product S7) |
| Q6 | Mở rộng company info | ĐÚNG (product S8) |
| Q7 | Financial unify | ĐÚNG nhưng có thể hạ ưu tiên: cả 3 provider cùng 5 method |
| Q8 | Cho S3 chạy trước S5 nếu dùng env hiện tại | KHÔNG cần: plan đã tự khuyến nghị S5 trước (P:262); đây là quyết định thứ tự của planner |

**Câu hỏi còn thiếu đáng thêm:** (1) quyền phân phối lại/hiển thị dữ liệu market data DNSE cho end user của widget (license/ToS, không chỉ credential); (2) retention tick/bar và dung lượng; (3) SLA/latency mục tiêu của realtime để quyết định WS vs polling; (4) khi budget chung cạn, ưu tiên realtime hay backfill; (5) realtime DNSE có là tính năng tier-gated (Free/Pro) không; (6) có giữ subscription VCI/KBS sau khi DNSE primary không.

## 8. Điểm đúng cần giữ

1. Nguyên tắc SSOT: DNSE docs là chuẩn cho rate limit/channel, docstring cũ có thể sai (đã kiểm: `native_views.py:970-971` sai so với `price_depth` có thật ở cả 3 provider).
2. Hard-disable DNSE daily là sự thật đúng (`vnbroker_adapter.py:35, 375-390`), và defer việc bật sang S10 kèm rollback là quyết định hợp lý.
3. Citation intraday bỏ qua SOC preferred (`:235-236`) chính xác; fix đặt ở S4 là đúng chỗ.
4. Ràng buộc price board chỉ VCI/KBS (`:661-675`) được ghi đúng, kèm lý do.
5. Các flaw circuit được xác minh thật: không window (`vnbroker_provider_health.py:163`), HALF_OPEN cho probe không giới hạn (`:180-207`), ghi DB mỗi lần gọi (`:177`), frame rỗng tính failure ở daily (`:850-854`) nhưng không poison intraday (`:249-252`), intraday/DNSE tape không ghi health row (chỉ warm-circuit).
6. Các flaw credential được xác minh thật: `CORE_PAT_PEPPER` default dev (`identity_access/models.py:40`), `get_secrets()` nuốt lỗi decrypt trả `{}` (`:1002-1006`), `?token=` compat cạnh `?ticket=` (`identity_access/ws_ticket.py:107`), SOC rpm/burst không có consumer runtime (chỉ console/serializer/default).
7. Kỷ luật bằng chứng: mọi số chưa đo đều ghi CHƯA XÁC MINH/CHƯA ĐO, không bịa; backlog và 2.628 tick VNM được gắn nhãn đúng.
8. Mỗi slice có rollback riêng; S0 là measure-only trước khi sửa runtime.
9. Kiến trúc đích đúng hướng: một subscriber WS + fanout Redis + consumer không gọi REST cho realtime (chỉ cần bổ sung singleton/delivery semantics).
10. Danh sách kênh WS, board G1/G4/T1/T3/T4/T6, HOSE 3 mức/HNX-UPCOM 10 mức khớp tài liệu DNSE chính thức.
11. Nguyên tắc fail-closed credential, không log secret, ticket-only WS là đúng.
12. Identity block (P:266-271) khai đủ coordinator/planner/coder/2 auditors kèm highest-variant; auditor slot khác coordinator theo provider/slot đúng owner directive 2026-12-16.
13. Phân biệt 429 (rate) vs 403 `OA-401` (quota ngày) trong §3.2 là nhận thức đúng, chỉ thiếu cơ chế (O2).

## 9. Giới hạn audit / CHƯA XÁC MINH

- Không chạy runtime/DB/tests: không tái lập được 2.628 tick VNM, backlog 46k/6k/15k, hay widget endpoint path.
- `vnbroker` đối chiếu là checkout địa phương có `pyproject.toml` version 3.11.0, không introspect container như báo cáo gốc; nếu container khác checkout này thì một số dòng có thể lệch.
- Tài liệu DNSE đọc bản public ngày 2026-12-17; rate limit/channel có thể thay đổi.
- Không đọc verdict của slot auditor khác; verdict này độc lập tại revision `78c061d9`.
- Không chạy gate: đây là docs-only audit, không sửa source.