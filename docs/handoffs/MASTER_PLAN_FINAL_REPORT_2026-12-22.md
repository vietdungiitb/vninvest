# BÁO CÁO TỔNG KẾT MASTER PLAN DNSE-PRIMARY — để Owner audit nghiệm thu trước khi chốt

**Ngày lập:** 22/12/2026 (cập nhật 24/12/2026) · **Phạm vi:** toàn bộ lộ trình 10 slice (S0, S5a, S1, S2, S6, S4, S3, S7, S5b, S9, S10-có-điều-kiện) + slice hardening thư viện vnbroker + fix live WS + backfill dữ liệu 14–18/12.
**Cách đọc:** mỗi mục ghi rõ (1) kết quả đạt, (2) bằng chứng kiểm chứng được (PR/commit/test/VPS), (3) phần còn treo với điều kiện đóng. Số liệu đo trực tiếp ghi kèm thời điểm đo.

---

## 1. Kết luận một dòng

Hệ thống đã vận hành đúng thiết kế rev2 ở mức code/deploy: **DNSE là nguồn primary cho tick/intraday/tape**, VCI cho daily/price-board dự phòng, KBS chỉ là fallback cuối chain (đang bị chặn IP từ VPS), mọi luồng đều qua budget + circuit + routing + session-gate. WS realtime đã có bằng chứng sạch ngày 24/12 (Entry 785: 146439 tick `dnse_ws`/VN30, dedup=0). Phần còn lại của master plan là **đo lường theo thời gian** (telemetry 7 ngày theo DEC-03, soak live) và **quyết định vận hành** (tắt `?token=`, rotate pepper, S10) — không còn hạng mục code nền tảng nào chưa làm. Trạng thái tổng: **CONDITIONAL / CHƯA CLOSED** do DEC-02 chưa đạt (0 ngày hợp lệ liên tiếp).

## 2. Từng slice

### S0 — DNSE-MEASURE-0120 ✅ (PR #735)
- Metrics Redis `core:1:metrics:provider:*` (TTL 1m/1h), benchmark p50/p95 từng request, snapshot docs DNSE.
- Bằng chứng: AC6 PASS sau deploy (key thật tồn tại). Còn treo gốc: live probe trong phiên (đã thực hiện một phần qua S3/S7).

### S5a — CREDENTIAL-SSOT-0121 ✅ (PR #736)
- `resolve_dnse_credentials(purpose)` SSOT, `get_secrets()` phân biệt chưa-cấu-hình vs lỗi giải mã; DNSE system credential `allowed_purposes=['backfill','realtime','listing']` trên staging.

### S1 — PROVIDER-BUDGET-0120 ✅ (PR #737, ledger Entry 770)
- Token bucket Redis Lua atomic (rate + day quota), sub-bucket DNSE `trades/ohlc/meta`, reserve 35% cho realtime/catchup, local-cap khi Redis lỗi, kill-switch.
- Seed staging đã áp: DNSE 500 rpm/80 burst (trades 120/20, ohlc 400/60, meta 12/5), VCI 240/40, KBS 180/30.
- Treo: AC10 đo latency p95 trước/sau budget — CHƯA ĐO.

### S2 — CIRCUIT-V2-0120 ✅ (PR #738, Entry 771)
- Circuit state Redis `core:1:circuit:{provider}:{domain}` + aggregate, phân loại 6 lớp lỗi theo exception thật của vnbroker, `acquire_probe` half-open single-probe, DB mirror chỉ khi transition/flush ≥60s, empty frame không poison, kill-switch OFF = legacy thật.
- Sau deploy verify Redis: `kbs:price_board` half_open với 42.957 failures seed từ DB cũ — circuit cũ được kế thừa không mất dấu.

### S6 — CUT-DUPLICATE-LOAD-0121 ✅ (PR #739, Entry 772)
- Session-gate đóng 3 đường chạy 24/7 (price-board 180s, warm intraday 300s, materialize snapshot 60s — chỉ chặn live REST, giữ fallback DailyPrice EOD); `fetch_realtime_price` gộp lookback (0,3,7,30) → 1 call `today-30d`.
- Đo sau deploy: ngoài phiên delta metrics trong 130s = +0 (gate chặn thật). % giảm so baseline CHƯA XÁC MINH (chưa đo baseline trước merge) — đã ghi trung thực ở Entry 772.

### S4 — ROUTING-BY-STRENGTH-0121 ✅ (PR #740, Entry 773+774)
- Bảng `DOMAIN_PROVIDER_ROUTING` 8 domain là SSOT hằng số (không seed DB), bảng thắng config, mọi explicit-source qua sanitizer fail-closed; DNSE bị cấm tuyệt đối ở daily/company/financials; corporate_actions VCI-only; listing VCI→KBS→DNSE có credential.
- B8 bắt được lỗi thật thiếu vòng fallback company/financials KBS→VCI — đã fix và re-audit PASS x2.

### S3 — DNSE-WS-REALTIME-0121 ✅ code (PR #741, Entry 775) + live verify tiếp diễn
- WS qua celery task trên queue `realtime_stream`, leader lock Redis có fencing + self-stop, trần subscriptions cấu hình được, proactive reconnect 7.5h, fanout Redis Streams đúng schema hiện hữu, bridge consumer-group ghi `IntradayTick` dedupe theo entry ID, gap catch-up qua REST trong budget/circuit/routing.
- **Live 21/12 phát hiện sự cố thật** — đã có slice fix riêng bên dưới và **đã verify lại live 22/12**: bridge pending 200→0, DB có tick nguồn dnse_ws (bị ô nhiễm theo CONTRA-1, không dùng làm bằng chứng AC3).
- AC2 đã chốt `subscriptions_max=100` và AC12 soak trọn phiên PASS ở Slice 2 (Entry 785, PR #755: 146439 tick `dnse_ws`, dedup=0); cổng DEC-02 tắt `?token=` còn chờ 7 ngày hợp lệ `token=0` theo DEC-03.

### S7 — DEPTH-CHART-0122 ✅ code (PR #742, Entry 776)
- `RealtimeDepthChartView` đọc hash `vninvest:depth:{symbol}` do S3 ghi, decode repr fail-closed, level `{price, volume, size}` khớp cả hai consumer (web + enterprise tarball 0.4.7-ent đòi `size`), `data_quality` realtime/partial/unavailable, stale 60s, taxonomy unavailable 4 loại — không bao giờ trả dữ liệu giả.
- Flag `DEPTH_CHART_WS_ENABLED` mặc định tắt (deploy an toàn); bật sau khi AC9 live đạt — hash depth chỉ sống trong phiên (TTL 300s) nên mọi kiểm chứng phải làm trong giờ giao dịch.

### S5b — CREDENTIAL-HARDENING-0122 ✅ phần BE (PR #744 + compose `a4ad396b7`, Entry 778)
- Telemetry `auth_method` chỉ đếm auth thành công ở đủ 5 điểm WS/SSE (khóa ngày TTL 14 ngày); ticket consume nguyên tử bằng GETDEL (đã chứng minh Redis thật 2 process chỉ 1 thắng); dual-pepper PAT tại cả 2 đường verify với rehash-on-use fail-open; dormant query tính cả PAT `expires_at=NULL` và trạng thái `rotating`.
- Flag compat mặc định `true` — **chưa tắt `?token=`**; điều kiện tắt: đo 7 ngày hợp lệ token=0 + Slice 4A mobile đã ship PR #752; Slice 4B widget SSE ticket-only PR #389 (repo vninvestcharts-widget) đã merge+deploy staging.
- Coordinator đã thêm passthrough compose cho 2 env mới và verify trong container không lộ giá trị (previous rỗng, flag `true` tường minh).

### S9 — BACKPRESSURE-OBS-0122 ✅ (PR #745, Entry 779)
- Tách queue: `realtime_catchup` (warm + WS gap), `backfill_bulk` (backfill hệ thống) khỏi `manual_on_demand`; `TASK_ROUTES` là SSOT duy nhất sau khi bỏ mọi `queue=` override cứng; guard chỉ ở đầu enqueue (beat bỏ qua lượt dispatch khi quá ngưỡng bằng signal, không tự re-enqueue trong thân task);
- SOC observability: % budget còn lại (sau refill, đọc cả quota ngày), circuit transitions từ mirror, WS conn/subs, queue depth/lag theo span thực (`CHUA_DO` tường minh khi thiếu mẫu); alert ≥80% budget đã dùng và silent-stall đa tín hiệu.
- Inventory tự động 103 task (test fail khi còn task chưa phân loại); allowlist **49 tác vụ** giữ nguyên default `celery` đang chờ Owner phê chuẩn (xem mục 6). DEC-01 chốt 24 tác vụ OWNER_APPROVED (Entry 782).

### VNBROKER-HARDEN-0120 ✅ (repo vnbroker, PR #11, publish 3.12.0)
- Sửa tại nguồn: API callback công khai thay `_message_handler` private, enforce pong deadline, `connection_expired` tự reconnect, fix rò heartbeat task, dispatcher queue không chặn reader, tách `ws_channels.py`/`ws_dispatch.py`, REST pooling + expose `X-RateLimit-*`, sửa đơn vị async limiter (RPM/60), stub DNSECompany/Finance raise `NotImplementedError` kèm migration note.
- Đã merge `main`, Release v3.12.0, PyPI `latest=3.12.0` đã xác minh trực tiếp. Bản này là nền của slice nâng pin bên dưới.

### VN-BROKER-312-UPGRADE-1219 ✅ (PR #743, Entry 777)
- Pin `vnbroker==3.12.0`, `dnse_ws_stream` dùng public `on_message`/`set_message_handler`, bỏ shim private (AST-gate + self-test gieo vi phạm), watchdog theo pha phiên. Container staging đã xác minh `vnbroker.__version__ == 3.12.0` sau deploy.

### DNSE-WS-LIVE-FIX-1221 ✅ (PR #747, Entry 780) — fix khẩn phát hiện qua live verification
- **Nguyên nhân gốc vụ mất tick DNSE:** beat entry của bridge có `expire_seconds: 10` → backlog queue >10s là Celery discard mọi message (log "Discarding revoked task"), dù WS kết nối và frame về đầy đủ. Fix: bỏ expire cho bridge (an toàn nhờ consumer group + dedup entry ID), sửa mapping frame thật, bridge dead-letter per-entry.
- **Live verify sau deploy (22/12):** pending 200→0, lag→0, 0 discard; DB có tick nguồn dnse_ws (bị ô nhiễm theo CONTRA-1, không dùng làm bằng chứng AC3).

### Slice 1 — DNSE-WS-PROVENANCE-FIX-1222 ✅ (PR #748, Entry 781)
- Gỡ nhãn giả REST: `_publish_intraday_stream(..., source='rest')`, caller cache-miss truyền `rest_{native}`; consumer name `bridge-{hostname}` bỏ pid; log `frames_skipped` throttle 60s. Compose thêm passthrough `DEPTH_CHART_WS_ENABLED`/`DEPTH_CHART_STALE_SECONDS` cho core-api và `QUEUE_ROUTING_SPLIT_ENABLED` cho 5 service.
- RED→GREEN 9/9 targeted Redis thật + regression 125; mutation đỏ. Sau deploy: env trong container đúng mẫu (depth tắt mặc định, stale 60, routing split bật) đo bằng printenv không lộ secret.
- Dọn dữ liệu: audit 22/12 khớp mẫu worker (2.585 tick nhãn giả / 215 nhóm trống / 287 row trùng) → `--apply` xóa 287 row trùng giữ min(id); dọn 25.131 consumer chữ ký cũ (tên chứa pid, idle>3600000ms, pending=0) trên 149 stream group. Row `dnse_ws` còn lại 2.298 dòng (đã dedup) vẫn mang nhãn ô nhiễm theo CONTRA-1 → **không dùng làm bằng chứng AC3**.

### Slice 2 — DNSE-LIVE-SOAK-1224 ✅ (PR #755, Entry 785)
- WS live thật trên VPS: bật `DEPTH_CHART_WS_ENABLED=true`, cập nhật `VnbrokerRuntimeConfig` pk=1 `extra.dnse_ws.hot_symbols` = VN30 30 mã, enqueue 5 chuỗi whale+facts 14–18/12, recorder soak 15 phút/lần 08:55–14:56.
- AC9 PASS (snapshot khớp hash realtime/spread/size==volume, fail-closed ngoài phiên); AC2 `subscriptions_max=100` từ auth_success, VN30 đủ chỗ; AC12 PASS (frames_trade +147992, 146439 tick `dnse_ws`/VN30, dedup groups=0, 1 leader/1 connect/0 disconnect, bridge pending 0, Redis 73–81MB); AC10 PASS (budget ON p50 0,320ms/p95 0,447ms vs OFF p50 0,0017ms, ngưỡng 5ms); CONTRA-5 đóng (SSOT 14–18/12).
- B8 interim + cuối: AGREE x4 (subq#max, muse-ember-1.1-free#max, hy4-flash-free#high, deepseek#max), 0 blocker. Evidence: `docs/evidence/dnse-live-soak-1224/gates.md`.
- Chuỗi liên quan: `DNSE-WS-LIVE-FIX-1221` vòng 2 PR #746 `1d8f96ba2` (bridge expire 10s + mapping + source), live-fix PR #747 `dd706d35e` (XADD source/leader_fence), vòng 3 PR #751 `11a86503b` / Entry 783 (bridge hết đái slot + subscribe trade_extra).

### Slice 3 — S9-QUEUE-ALLOWLIST-REROUTE-1222 ✅ (PR #750, Entry 782)
- `queue_policy.py` thêm 25 task DEC-01 vào domain đích (backfill_bulk_lane 3, offhours_eod 1, offhours_enrichment 11, manual_operations 6) + domain mới `analytics_heavy_lane` queue `analytics_heavy` (4 task); `LEGACY_ROUTE_OVERRIDES` +25 (`-> celery`) + `LEGACY_SCHEDULER_QUEUE_OVERRIDES` 5 entry đổi queue thật theo bảng triple §5.1; `build_scheduler_queue_map()` flag-aware.
- `settings.py`: 11 beat IN_BEAT dùng `SCHEDULER_QUEUE_MAP.get(map_key, queue_dich)` (key theo từng entry, gồm `daily-db-backup-2am` bỏ literal `celery`). `queue_allowlist.py`: xóa đúng 25, còn 24 task OWNER_APPROVED. Evidence JSON `total:24`, `status:OWNER_APPROVED`.
- Tests & gates VPS: baseline AC5 `Ran 46 tests OK`; RED baseline+test mới `Ran 20, FAILED (failures=4, errors=2)`; GREEN classification `Ran 20 OK`; AC5 regression 4 module `Ran 52 OK` (46+6 mới, 0 đỏ mới); `manage.py check` exit 0; mutation xóa route `ingest_daily_prices` đỏ; normalize-eol exit 0.
- Merge + deploy: PR #750 merged `810db78ce`; deploy staging PASS; verify consumer core-worker consume `backfill_bulk`/`screener`, realtime-prefetch consume `realtime_catchup`; LLEN queue mới = 0 lần đầu (chưa có task đến), `celery` còn 6.578 đang rã dần.
- Còn treo: AC6 post-deploy (consumer thật + LLEN đủ 5 queue, compose ghcr/core thiếu `backfill_bulk`) thuộc B9/coordinator; rollout/rollback DB `PeriodicTask.queue` chỉ có cơ chế, chưa chạy thật.

### Slice 4A — MOBILE-WS-TICKET-1222 ✅ (PR #752, Entry 784)
- `packages/mobile`: `fetchWsTicket(accessToken, apiBase)` POST `/core/v1/auth/ws-ticket/` Bearer, response flat `{ticket, expiresIn}`, fail-closed null (kể cả runtime thiếu `AbortController` — tạo trong try, không signal khi không có), timeout 15s theo precedent widget; URL chỉ mang `?ticket=`; `openRealtimeSocket(ticket, ctor?)` là nơi duy nhất `new WebSocket`; backoff 1s→30s với generation guard (mỗi attempt fetch ticket MỚI, kết quả của generation cũ bị bỏ qua), polling chỉ trong cửa sổ backoff, reset attempt khi effect đổi dependency. WhaleScreen chỉ mount socket qua helper.
- Kiểm chứng: RED trên code cũ (16 failed/1 passed) → GREEN vitest 19/19 + `check:mobile` PASS; mutation cache-ticket-cũ và bỏ generation-check đều đỏ. B8 PASS x2 (beam + subq-oc) trước hardening AbortController sau-audit (coordinator spot-check diff).
- Merge: PR #752 merged `90ee2c764` (gồm hardening AbortController trước merge). Mobile app build thật/lên store nằm ngoài slice (AC6 B9 khi phát hành app).
- Còn lại: Slice 4B widget SSE ticket-only ở repo `vninvestcharts-widget`; tắt flag `?token=` toàn hệ thống chỉ khi đủ 3 cổng DEC-02 (cả hai slice ship + telemetry 7 ngày token=0 theo ngưỡng DEC-03).

## 3. Backfill dữ liệu 14–18/12 (yêu cầu phát sinh trong phiên)

- Nguyên nhân thiếu ban đầu: realtime capture 14–16/12 gãy (KBS-first + circuit poison thời điểm đó); đợt backfill chọn lọc trước đó chỉ phủ 63 mã.
- Đã bù toàn bộ universe có DailyPrice: 14/12 **304827 tick / 854 mã** · 15/12 **294875 / 820** · 16/12 **323096 / 859** (đều nguồn `dnse_system` qua tape DNSE trong budget S1). 17–18/12 bù tiếp và synthesize xong: nến 1H mỗi ngày 2.863–3.186 nến toàn thị trường, VIC đủ 5 nến/ngày cả 5 ngày.
- SSOT Entry 785: 14/12 304827 · 15/12 294875 · 16/12 323096 · 17/12 306268 (+17) · 18/12 342202 (+1);
304827
294875
323096
306268
342202 bars 1H đủ 5 ngày; whale 1579/1359/1396/1110/1613; facts 4111/4274 cặp, 163 cặp thiếu (lớp skip của `session_facts_engine`, liệt kê ở `dnse-live-soak-1224/gates.md` §7.3).
- Phần empty (~110–150 mã/ngày) là mã không có giao dịch ngày đó — đã ghi nhận trạng thái `empty`, không phải lỗi.
- Giới hạn đã biết: chuỗi enrichment (bars/facts/whale) không queue được từ shell trực tiếp; bars đã được synthesize riêng cho 14–18/12, facts/whale cho các mã vừa bù có thể chạy bổ sung khi cần.

## 4. Các sự cố vận hành đã xử lý trong toàn trình (để đối chiếu khi audit)

1. **KBS chặn IP VPS** (`14.225.255.47`): kết nối bị drop âm thầm (timeout 30s) — đo lại 22/12 vẫn block (`HTTP=000`, exit 28). Hệ thống sống được nhờ routing S4 (KBS cuối chain, circuit tự mở rồi rơi xuống VCI/DNSE). Muốn dứt điểm cần KBS whitelist IP.
2. **Circuit poison 24h theo (symbol,provider)** làm intraday tê liệt — đã thay bằng circuit S2 theo (provider,domain) + probe.
3. **Tải trùng REST 24/7** (price-board 180s toàn universe, warm 300s, lookback ×4) — đã gate theo phiên ở S6.
4. **Bridge WS bị discard bởi expire 10s** — fix ở mục live-fix; đây là lỗi chỉ lộ khi chạy live thật, test fake không bao giờ thấy.
5. **Env không tới container** (compose không có `environment:` mapping): đã gặp ở cả S3 (env-file) lẫn S5b (pepper/flag) — quy trình từ nay: mọi biến mới phải có passthrough compose + verify trong container bằng phép đếm không lộ giá trị.

## 5. Ma trận cổng kiểm chứng tổng (tất cả trên VPS staging trừ khi ghi khác)

| Hạng mục | Kết quả |
|---|---|
| Targeted tests từng slice | Đỏ trên baseline → xanh sau fix (RED/GREEN có số liệu từng slice trong gates.md) |
| Regression đối chiếu baseline | 0 đỏ mới ở mọi slice (khớp tên test fail pre-existing đã ghi) |
| Mutation kiểm chứng test | Mọi slice đều có mutation ở tầng thật (gỡ handler, bỏ size, hạ priority, phá route…) — đều đỏ đúng |
| B8 hai ghế độc lập | Đạt ở mọi slice (sau tối đa 3 vòng lặp sửa) |
| Deploy staging | PASS từng slice (sha trên VPS = merge commit, health ok) |
| Live verification | S3/S7: tick vào DB thật (22/12), depth trong phiên; AC2/AC12 soak theo DEC-02 (7 ngày hợp lệ) |

## 6. Quyết định chốt & còn treo (DEC-01..DEC-09)

Liên kết văn bản audit: `docs/handoffs/HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md`.

| DEC | Nội dung | Trạng thái |
|---|---|---|
| DEC-01 | Allowlist 49 tác vụ default celery → chốt 24 tác vụ OWNER_APPROVED (Entry 782, PR #750) | Đã chốt |
| DEC-02 | Tắt `?token=` khi cả hai slice FE/Mobile ship + 7 ngày hợp lệ token=0 theo DEC-03 | CHƯA ĐẠT (0 ngày hợp lệ) |
| DEC-03 | Ngưỡng auth: staging 5/ngày (ws≥3 ∧ sse≥2), prod 20/ngày (ws≥10 ∧ sse≥10) | Đã chốt (runbook) |
| DEC-04 | Soak live WS ≥7 ngày + AC9/AC10/AC12 | Đang đo |
| DEC-05 | S10 DNSE daily = NO-GO (giữ VCI → KBS), điều kiện mở lại ≥5 phiên thỏa 3 cổng | NO-GO chính thức |
| DEC-06 | Depth chart bật `DEPTH_CHART_WS_ENABLED=true` sau AC9 | Đã bật 24/12 |
| DEC-07 | Queue allowlist/reroute (DEC-01) | Đã ship |
| DEC-08 | Chuỗi enqueue whale+facts 14–18/12 | Đã chạy |
| DEC-09 | KBS whitelist IP VPS 14.225.255.47 | Chờ KBS (ngoài code) |

Còn treo cần Owner: điều kiện 6 auth hardening (pepper PREVIOUS còn, compat còn true); xác nhận ship Slice 4B widget (repo widget) và revoke 5 dormant PAT nội bộ; KBS chặn IP VPS (DEC-09, không làm proxy). S10 giữ NO-GO cho tới khi có ≥5 phiên số đo cho thấy quota dư ≥50% + parity giá đạt.

## 7. Cách audit lại độc lập (lệnh tái hiện nhanh)

- `git log --oneline origin/dev -30` — chuỗi merge PR #735…#755 + closeout tương ứng.
- Đọc vùng Entry 766–788 trong `docs/CODE_CHANGE_AUDIT_LEDGER.md` (đã khử trùng `776/780/782`, `live-fix-2 → 787`, entry slice này = 788) — mỗi slice một mục, có PR + số đo.
- Trên staging: đếm tick theo ngày/nguồn bằng `market_data` shell (`IntradayTick` group by date+source), xem `core:1:metrics:dnse_ws:*` trong Redis db3, LLEN các queue và `XINFO GROUPS vninvest:ticks:VNM` (pending/lag).
- Mỗi slice có `docs/evidence/<slice>/gates.md` + verdict B3/B8 riêng để đối chiếu chéo số liệu của worker và auditor.

---
*Báo cáo đã commit qua PR này; Owner audit theo nội dung đã merge.*