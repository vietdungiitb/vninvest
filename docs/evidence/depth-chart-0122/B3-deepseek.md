# B3 Audit Verdict — DEPTH-CHART-0122 (S7 `RealtimeDepthChartView` đọc depth Redis từ DNSE WS `top_price`)

- Ngày: 2026-12-19 (ICT)
- Repo: `vninvest` · Worktree: `D:\Mujoco Projects\wt\depth-chart-0122` · Branch: `feat/depth-chart-0122`
- Object: `docs/PLAN_DEPTH_CHART_0122.md` (commit plan `9f4d379b5`; worktree HEAD khi audit `1305ab050`). Trên HEAD có commit verdict của auditor kia, **KHÔNG đọc nội dung file verdict đó** trước khi chốt verdict này.
- `origin/dev`: `e4b23a932e77657862bc1d85d55825ceb8fa62a5` · `HEAD` worktree: `1305ab0501624b9bad6fbff2c5a09ce02cae19e1` (worktree sạch khi bắt đầu).
- Mode: B3 độc lập, chỉ đọc + ghi đúng file verdict này; không sửa source; không đọc verdict slot kia.
- Heartbeat: `node scripts/coord-claim.cjs heartbeat --slice DEPTH-CHART-0122` → exit 0 (đầu phiên + ngay trước khi ghi verdict).
- Claim: `origin/vnsc-claims:DEPTH-CHART-0122.json` = `in-progress`; `files` gồm `docs/evidence/depth-chart-0122/**`.

## Identity header

- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode/subq-savant-1.4-free#max`
- coder (dự kiến): `opencode-go/subq-savant-1.4-free#max`
- auditor (seat này): `opencode/deepseek-v4.1-flash-free#max`
- auditor kia (seat 1): `opencode/hy4-flash-free#high` (không đọc verdict trước khi chốt)

## Verdict

**NEED_REVISION** — O1–O4 (blocker/major) + O5–O6 (major/medium) + O7–O8 (minor/reservation).

Hướng kiến trúc (view flag-aware đọc Redis hash S3, fail-closed taxonomy, không đổi writer/route/auth) là đúng và bằng chứng nền tảng đa số chính xác. Tuy nhiên plan chưa thể chuyển sang code vì:
1. Shape level `{price, volume}` **không tương thích consumer widget thật** (`@vninvestcharts/widget`, repo twin `vninvestcharts-widget`) mà plan chưa hề kiểm — cả 2 đường tiêu thụ widget đều đọc `size`, không phải `volume`.
2. Lệnh VPS §9.2 **không thể chạy integration test Redis** như AC1/§8.2 mô tả (thiếu env gate + thiếu `REDIS_URL` db 3 ⇒ skip hoặc trỏ `localhost:6379/1`).
3. Baseline AC8 `c6010a51b` **không chứa module S3** (`dnse_ws_stream.py`, `test_dnse_ws_stream_prodpath.py` exit 128) nên lệnh baseline với đủ 5 module sẽ lỗi import, không phải pre-existing đỏ thật.
4. Consumer enterprise `chartEnterpriseBinding.js` biến mọi response 200 unavailable thành snapshot truthy, mất `data_quality`/`note`; plan đã thấy `withNote` nhưng chưa xử lý/ghi limitation hay AC.
5. AC9/parser chưa có extension point cho tên key qty khác `qtty`/`quantity` (chính parser tick S3 dùng fallback `q` tại `dnse_ws_stream.py:819`) và chưa phân biệt lỗi S3 gap vs lỗi parser S7.

Điểm cộng (đã xác minh đúng, giữ nguyên): view/route/auth (`native_views.py:967-987`, `urls.py:40`), writer/TTL/DB S3 (`dnse_ws_stream.py:389-392,830-842`, `settings.py:483,486-496`), pattern Redis client (D7 khớp `market_data/vnbroker_provider_health.py:161-188`), decode repr (`ast.literal_eval` fallback), quy tắc qtty D3/AC4, flag-off parity AC6, §9.1 static gates + scripts tồn tại, runbook §12.3 khớp, lessons table đúng file/line.

## Bảng đối chiếu 6 trọng tâm

| # | Trọng tâm | Kết quả | Bằng chứng chính (file:line) |
|---|---|---|---|
| 1 | View/auth/route/nguồn cũ/consumer thật (repo + widget) | **PARTIAL** — view/route/auth/nguồn cũ đúng; **bỏ sót consumer widget twin repo** (O1, O2) | `native_views.py:967-987` (auth `:973`, `market:read` `:976-977`); `urls.py:40`; `useOrderBook.js:19-30`; `StockOrderBookWidget.jsx:58-91,154-173`; `chartEnterpriseBinding.js:13-21,32-43,109-118`; **widget:** `vninvestcharts-widget/src/widget/adapters/depthChartClient.ts:17-38,41-59`, `VNInvestDataAdapter.ts:579-601`, `components/panels/OrderbookDomPanel.tsx:19-33,47-63`; tarball `packages/web/vendor/vninvestcharts-widget-0.4.7-ent.tgz` |
| 2 | Fail-closed unavailable vs empty thật + badge FE | **PARTIAL** — backend D6/AC2/AC5 đúng; consumer enterprise che unavailable (O2); empty-book + partial value chưa chốt (O6) | Plan `:43,92-93,113-114,159-171,173-183,201`; `StockOrderBookWidget.jsx:154-161` (badge chỉ khi `data_quality==='unavailable' \|\| is_mock`); `chartEnterpriseBinding.js:13-21,32-43`; `OrderbookDomPanel.tsx:47-63` |
| 3 | Redis TTL 300/refresh tick vs stale 60s; integration test ZZTEST+EXPIRE 60+DEL & DB | **PARTIAL** — writer TTL/DB3/stale design khớp; **lệnh §9.2 thiếu env ⇒ integration không chạy được** (O3); trade-off 60s illiquid chưa ghi (O7) | `dnse_ws_stream.py:389-392,830-842`; `settings.py:483` (default `redis://localhost:6379/1`), `:491` (gap 60); `docker-compose.prod.yml:56-58,94` (`core-redis`, db 3); `docker-compose.staging.yml:35` (`vninvest-staging`); plan `:53,90,197,232,260-275` |
| 4 | qtty validation 0/âm/NaN/sai kiểu; partial spread/tổng KL; volume:0 thật | **PARTIAL/PASS-có-ghi-chú** — D3/§5.4/AC4 đúng & đo được; thiếu `bool`, empty-list, `data_quality` partial (O6); spread partial đúng logic (None nếu thiếu phía/âm, round 4); không có field tổng KL; volume 0 không phát đúng fail-closed nhưng chưa ghi lý do | Plan `:99-112,190-192,198`; `StockOrderBookWidget.jsx:66-84,163-168`; `dnse_ws_stream.py:819` (`q` fallback tick) |
| 5 | AC1–AC9 đo được; AC9 live `top_price`; schema khác giả thuyết | **PARTIAL** — AC1–AC6 đo được, fail-before rõ; AC7 sai consumer (O1); AC8 sai baseline (O4); AC9 thiếu extension/triage (O5) | Plan `:88-126`; AC7 `:118-120`; AC8 `:121-123`; AC9 `:124-126`; R1/R2 `:294-295`; D4 `:199` |
| 6 | Regression 5 module baseline, runbook VPS test/teardown, lessons | **PARTIAL** — 5 module tồn tại trên `origin/dev`, runbook §12.3 khớp, lessons/citation đúng; baseline `c6010a51b` thiếu module S3 (O4); cleanup chỉ là comment (O8) | `STAGING_VPS_RUNBOOK.md:438-440,442-471`; plan `:7,121-123,234-238,244-275`; git evidence bên dưới; lessons `docs/LESSONS/*` |

## Findings / Objections

### O1 (blocker) — Level shape `{price, volume}` phá consumer widget thật; AC7 "parity consumer" sai cho `@vninvestcharts/widget`

- **Plan:** §5.2 dòng 171 ghi *"Level shape consumer chấp nhận: `{price, volume, orders?}` ... widget chỉ render `price`,`volume`"*; §5.3 dòng 178 `bids: [{price: float, volume: number}]`; AC7 dòng 119 *"mỗi level chỉ có `{'price','volume'}`"* + dòng 120 chỉ đối chiếu `StockOrderBookWidget.jsx`, `useOrderBook.js`, `chartEnterpriseBinding.js` (đều trong `packages/web`).
- **Thực tế consumer widget (`vninvestcharts-widget`, repo twin):**
  - `src/widget/adapters/depthChartClient.ts:17-38`: `OrderbookDepthLevel {price, size}`; `isLevelArray` yêu cầu `typeof level.price === "number" && typeof level.size === "number"`. Payload level `{price, volume}` (không `size`) ⇒ `isLevelArray` false ⇒ `fetchOrderbookDepth` trả `null` (`:55`), `VNInvestDataAdapter.ts:584-587` coi unavailable ⇒ widget không bao giờ hiển thị depth thật.
  - `src/widget/adapters/VNInvestDataAdapter.ts:589-593`: map `{price: level.price, size: level.size}`.
  - `src/widget/components/panels/OrderbookDomPanel.tsx:19-33`: render `level.price` + **`level.size`** (`:29`).
  - Tarball thật repo vninvest dùng: `packages/web/package.json:107` pin `@vninvestcharts/widget: file:vendor/vninvestcharts-widget-0.4.7-ent.tgz`; giải nén tarball kiểm chứng: `dist/adapters-reference/index.cjs` có `function Je(t){... typeof e.price=="number" && typeof e.size=="number"}`; `dist/chunk-F3FS3VMV.js` render `orderbook-level-*` bằng `[... n.price, ... n.size]`.
  - Đường enterprise dock: `chartEnterpriseBinding.js:32-43` trả `bids: raw.bids ?? []` (raw levels `{price, volume}`) không map; `@vninvestcharts/widget` `OrderbookDomPanel.tsx:19-33,55-63` render `level.size` = `undefined` ⇒ cột khối lượng trống.
- **Impact:** S7 "shape parity consumer" thất bại ở chính widget enterprise dock và widget standalone; AC7 test (`test_response_shape_contract`) sẽ xanh nhưng runtime widget hỏng. Plan thiếu hẳn bằng chứng từ repo `vninvestcharts-widget` (chỉ đọc web test `StockOrderBookWidget.test.jsx:10-24` dùng `volume`).
- **Yêu cầu sửa:** chốt level shape tương thích cả 2 consumer. Tối thiểu BE: phát `{price, volume, size}` với `size == volume` (additive, `StockOrderBookWidget` bỏ qua key thừa), hoặc chuyển hẳn sang `size` và cập nhật consumer web; cập nhật §5.2 dòng 171 (bỏ câu sai "widget chỉ render price,volume"), §5.3 dòng 178-179, AC7 dòng 119-120, test AC7, và ghi citation widget twin repo vào evidence. Nếu chọn sửa consumer thay vì thêm `size` ⇒ cần mở scope/claim cho `packages/web` + repo widget (hiện non-goal dòng 141) và coordinator chốt.

### O2 (major) — Enterprise consumer biến response 200 unavailable thành snapshot truthy, mất `data_quality`/`note`

- **Plan:** §5.2 dòng 169 chỉ ghi *"`withNote` bỏ note BE khi snapshot truthy"*; AC7 dòng 120 vẫn đưa `chartEnterpriseBinding.js:32-43` vào danh sách consumer contract; §10 risks không có mục nào; §9 không có verification/test nào cho đường này.
- **Thực tế code:** `packages/web/src/lib/chartEnterpriseBinding.js:13-21` `withNote` kiểm tra truthiness: `return snapshot ? { snapshot, note: null } : empty(note);`. `getOrderbookDepthWithNote` (`:32-43`) gọi `coreApiAdapter.getRealtimeDepthChart(symbol)` (raw response; `core/market.js:415-418`) rồi map thành object `{symbol, bids: raw.bids ?? [], asks: raw.asks ?? [], spread: raw.spread ?? null, timestamp: raw.timestamp ?? null}` — **luôn truthy kể cả khi `raw.data_quality === 'unavailable'`, `bids/asks=[]`**. Kết quả: `{snapshot: {...}, note: null}`. `OrderbookDomPanelHost.tsx:31-43` ưu tiên `getOrderbookDepthWithNote`, truyền snapshot truthy xuống `OrderbookDomPanel.tsx:47-63` ⇒ render `data-testid="orderbook-dom"` bảng rỗng + timestamp, KHÔNG render `orderbook-empty` + note; không badge unavailable (widget panel không có badge). Người dùng thấy "sổ lệnh trống" như dữ liệu thật thay vì unavailable có lý do.
- **Phạm vi:** hành vi này đã tồn tại ở legacy flag-off, nhưng S7 thêm taxonomy `note` mới (`orderbook_stale`, `orderbook_redis_unavailable`, `orderbook_invalid_payload`, `dnse_ws_top_price_partial`, `:201`) mà consumer enterprise không bao giờ thấy; plan biết `withNote` nhưng không ghi nhận hệ quả/limitation/AC. AC7 khẳng định "parity consumer" trong khi hành vi thực tế không được kiểm.
- **Yêu cầu sửa:** coordinator chốt 1 trong 2: (a) giữ non-goal BE-only ⇒ ghi rõ **known limitation** trong §10 + evidence + follow-up slice sửa `chartEnterpriseBinding.js` để khi `data_quality==='unavailable'` hoặc `bids.length===0 && asks.length===0` trả `{snapshot:null, note}`; đồng thời sửa AC7 dòng 120 không claim parity cho binding khi chưa test; hoặc (b) mở scope/claim `packages/web/**` + FE test cho binding (truyền `data_quality`/`note` đúng). Ghi rõ trong plan quyết định + test path.

### O3 (major) — Lệnh VPS §9.2 không chạy được `test_redis_integration_roundtrip` trên Redis db 3

- **Plan:** AC1 dòng 90 và §8.2 dòng 232 yêu cầu integration test chạy khi `DEPTH_CHART_REDIS_INTEGRATION=1`, nối `REDIS_URL` thật staging db 3, seed `vninvest:depth:ZZTEST` + `EXPIRE 60`, `DEL finally`. Nhưng lệnh §9.2 dòng 264-271 chỉ truyền `-e CORE_DATABASE_URL=... -e DJANGO_DEBUG=1` — **KHÔNG có `-e DEPTH_CHART_REDIS_INTEGRATION=1`, KHÔNG có `-e REDIS_URL=...`**.
- **Hệ quả tại runtime:**
  - Thiếu `DEPTH_CHART_REDIS_INTEGRATION` ⇒ test bị skip (plan nói skip trừ khi env =1) ⇒ AC1 integration xanh giả với `skipped`; không có bằng chứng Redis thật.
  - Kể cả thêm gate env, `settings.py:483` default `REDIS_URL='redis://localhost:6379/1'`; trong container tạm không có Redis ở `localhost:6379` ⇒ connection refused; nếu có thì sai DB (staging thật là db 3). Staging/prod dùng `REDIS_URL: redis://core-redis:6379/3` (`docker-compose.prod.yml:94`; network overlay project `vninvest-staging`, `docker-compose.staging.yml:35`; redis service `core-redis` container `vninvest-core-redis`, `docker-compose.prod.yml:56-58`).
  - Lệnh `python manage.py test ...` cũng không ghi rõ phải xác nhận test này **chạy** (không `skipped`) trong output evidence.
- **Yêu cầu sửa:** cập nhật §9.2 thêm `-e REDIS_URL=redis://core-redis:6379/3 -e DEPTH_CHART_REDIS_INTEGRATION=1` (đúng network `vninvest-staging_vninvest_network`), ghi bắt buộc kiểm output `test_redis_integration_roundtrip ... ok` (không skip) khi có Redis staging, và ghi `CHƯA CHẠY` + lý do nếu không chạy; thêm bước xác nhận `reset_redis_client()`/settings override trong test để không dính client cache từ unit test (T2 đã có `reset_redis_client()` — ghi rõ test integration gọi nó). Cân nhắc thêm assert `DEL`/`EXISTS 0` sau `finally` trong test.

### O4 (major) — Baseline regression `c6010a51b` không tồn tại module S3; lệnh 5 module tại baseline sẽ lỗi import

- **Plan:** dòng 7 *"Baseline regression khóa: `c6010a51b`"*; AC8 dòng 121-123 so baseline `c6010a51b` với lệnh gồm `market_data.tests.test_dnse_ws_stream_prodpath`; §9.2 dòng 275 *"chạy đúng lệnh trên với `origin/dev` (hoặc commit `c6010a51b`)"*.
- **Thực tế git:** `c6010a51b` là ancestor của `origin/dev` (`git merge-base --is-ancestor` exit 0) nhưng **trước S3 merge**:
  - `git cat-file -e c6010a51b:packages/core/backend/src/market_data/dnse_ws_stream.py` → exit 128.
  - `git cat-file -e c6010a51b:packages/core/backend/src/market_data/tests/test_dnse_ws_stream_prodpath.py` → exit 128.
  - `git log --oneline c6010a51b..origin/dev -- packages/core/backend/src/market_data/dnse_ws_stream.py` → `0db2da211`, `be9dddd3d`, `835402941` (S3 merge sau baseline).
- **Impact:** chạy baseline đúng lệnh §9.2 tại `c6010a51b` ⇒ Django test runner không import được nhãn `market_data.tests.test_dnse_ws_stream_prodpath` ⇒ đỏ do thiếu module chứ không phải pre-existing đỏ thật; so sánh "đỏ mới = rỗng" mất giá trị. `origin/dev` hiện tại `e4b23a932` mới có đủ 5 module (4 module legacy + module mới của slice).
- **Yêu cầu sửa:** đổi baseline chuẩn thành `origin/dev` `e4b23a932` (merge-base thực tế của slice = trạng thái ngay trước dòng code đầu) cho dòng 7, AC8 dòng 121-123, §9.2 dòng 275; nếu muốn nhắc `c6010a51b` thì ghi rõ "chỉ là mốc lịch sử, thiếu module S3, không dùng để chạy lệnh 5 module". Ghi kết quả baseline thật (`Ran ... / FAILED ...` hoặc `OK (skipped=...)`) vào evidence trước khi sửa code.

### O5 (major/medium) — AC9/parser thiếu extension point cho key qty lạ + triage nhầm "S3 gap" vs "S7 parser gap"

- **Plan:** §5.4 dòng 190 chỉ nhận qty `qtty` (ưu tiên) → fallback `quantity`; D4 dòng 199 chỉ định nghĩa extension point 1 chỗ cho side key (`_BID_KEYS`/`_ASK_KEYS`); R1 dòng 294 nói "Parser bảng mở rộng 1 chỗ"; AC9 dòng 126: *"Nếu hash rỗng hoặc schema không nhận dạng được: ghi CHƯA CHẠY + ... báo coordinator S3 gap"*.
- **Bằng chứng:** chính parser tick DNSE của S3 (`packages/core/backend/src/market_data/dnse_ws_stream.py:819`) đọc volume theo fallback `payload.get('volume') or payload.get('qtty') or payload.get('matchQtty') or payload.get('q') or 0` — tức live frame có thể dùng `q`/`matchQtty`/`volume`. S3 chỉ passthrough raw `str(v)` `top_price` (`:840-841`), không chuẩn hóa tên key. Nếu live `top_price` level dùng `q` (hoặc key khác), S7 parser (`qtty`/`quantity`) bỏ toàn bộ level ⇒ `orderbook_invalid_payload`; AC9 sẽ báo nhầm "S3 gap" dù S3 ghi đúng raw, lỗi thực ra ở parser S7.
- **Yêu cầu sửa:** bổ sung bảng key qty với extension point rõ (`_QTY_KEYS`/helper tách 1 chỗ, tối thiểu ghi nhận `q`/`matchQtty`/`volume` là candidate chờ AC9 — hoặc quyết định chỉ `qtty`/`quantity` kèm test/ghi chú), bổ sung decision tree AC9: (i) hash không có `vninvest:depth:<sym>` hoặc không có dict `top_price`/`topPrice` ⇒ S3/writer gap (`dnse_ws_stream.py:830-833`); (ii) hash có levels nhưng key tên lạ ⇒ S7 parser gap (báo coordinator S7, không đổ cho S3); (iii) hash có nhưng `updated_at` là ISO lạ/không parse ⇒ `orderbook_invalid_payload` kèm evidence scrub. Ghi rõ ai sửa (S7/engine-only slice sau) trong AC9/evidence.

### O6 (medium) — Partial/empty-book/bool/`volume:0` còn mơ hồ, AC4 chưa pin hành vi

- **`data_quality` cho partial:** §5.3 dòng 182 ghi `'realtime' (hoặc partial)`; AC4 dòng 111 chỉ assert `note=='dnse_ws_top_price_partial'`, không nói `data_quality` là `'realtime'` hay `'partial'`; AC7 test chỉ kiểm 7 khóa + level shape. Coder sẽ tự chọn ⇒ test/contract không đo được. Cần chốt 1 giá trị duy nhất (ví dụ `data_quality='partial'` nếu muốn honest; hoặc `'realtime'` + `note` partial) + assert trong `test_partial_side_served` và §5.3.
- **Empty book hợp lệ:** trường hợp hash có `bid="[]"` và `offer="[]"` (2 side key tồn tại, decode hợp lệ, 0 level) chưa được định nghĩa: `realtime` với `bids=[]/asks=[]` (web `StockOrderBookWidget.jsx:154-161` không hiện badge unavailable vì `data_quality!=='unavailable'` ⇒ sổ rỗng trông như thật) hay `unavailable` (`orderbook_invalid_payload`/`orderbook_not_available`). D6 dòng 201 nói `orderbook_invalid_payload` khi "không side/level/updated_at hợp lệ" nhưng AC4 dòng 110 chỉ nói "mọi cấp của cả 2 phía đều hỏng". Đề xuất fail-closed: không có level hợp lệ nào ở cả 2 phía ⇒ `unavailable` (`orderbook_invalid_payload` hoặc `orderbook_not_available` — chốt 1) + test riêng.
- **Numeric validation:** D3/§5.4 dòng 191 yêu cầu "qty numeric hữu hạn > 0" nhưng không loại `bool`; Python `isinstance(True, int)` là True ⇒ `qtty: true` có thể lọt thành `volume=1`. Cần ghi "loại `bool`" + test `test_qtty_bool_skips_level` (tương tự price).
- **`volume:0`:** AC4 dòng 106/112 cấm phát `volume:0`, đúng fail-closed, nhưng chưa ghi lý do (không phân biệt được level thật KL=0 với field thiếu/0 mặc định) — thêm 1 dòng vào D3/§5.4 để B8/reviewer sau không "sửa nhầm" thành nhận 0.

### O7 (minor/reservation) — Trade-off ngưỡng stale 60s vs TTL 300s cho symbol kém thanh khoản trong phiên

- **Plan D2 dòng 197:** default `DEPTH_CHART_STALE_SECONDS=60` giải thích bằng `DNSE_WS_GAP_THRESHOLD_SECONDS` (`settings.py:491`) + TTL 300 là backstop; chỉ nêu trường hợp "ngoài phiên".
- **Hệ quả chưa ghi:** trong phiên, nếu DNSE WS không gửi `top_price` cho một symbol (kém thanh khoản / không tick) >60s trong khi hash vẫn còn TTL tới 300s (`dnse_ws_stream.py:392`), endpoint trả `unavailable` dù sổ lệnh có thể vẫn còn hiệu lực. Đây có thể là lựa chọn fail-closed đúng (stale quote không nên hiển thị realtime), nhưng phải ghi thành **quyết định/trade-off chấp nhận** + test biên (age 59s vs 61s) và cách xử lý nếu Owner muốn nới (env đã có sẵn). Không phải blocker.

### O8 (minor) — §9.2 "Dọn BẮT BUỘC" chỉ là comment, không có lệnh teardown thực thi được

- **Plan** dòng 272: `# Dọn BẮT BUỘC: DROP DATABASE depth0122; git worktree remove --force /tmp/wt-depth-chart-0122; git worktree prune` — nằm trong comment, không phải command; nếu test đỏ/SSH rớt giữa chừng dễ còn DB `depth0122`, worktree treo trên VPS (vi phạm Rule 17/18: container/worktree dùng một lần rồi xoá, không để rác).
- **Yêu cầu sửa:** viết 3 lệnh tường minh (kèm `docker exec vninvest-core-db psql ... -c "DROP DATABASE IF EXISTS depth0122;"`, `git worktree remove --force ...`, `git worktree prune`) và ghi "chạy kể cả khi test đỏ"; nếu dùng `&&` chuỗi cần đảm bảo teardown chạy độc lập (block riêng). Cân nhắc kiểm `git worktree list` sau dọn trong evidence.

## Điểm đã xác minh đúng (giữ nguyên trong plan/code)

- **View hiện tại + auth + route:** `native_views.py:967-987` trả đúng 7 khóa legacy; `permission_classes = [permissions.IsAuthenticated]` (`:973`); `require_pat_scopes_or_human_session(request, 'market:read')` (`:976-977`); route `urls.py:40` `realtime/depth-chart/<str:symbol>/`. Khớp plan §1.3 dòng 62-63.
- **S3 writer/output:** `packages/core/backend/src/market_data/dnse_ws_stream.py:389-392` `HSET vninvest:depth:{SYMBOL}` + `EXPIRE 300`; `_build_depth_fields` `:830-842` chỉ ghi khi payload có dict `top_price`/`topPrice` (`:830-833`), flatten `str(k)->str(v)` có thể đè `updated_at` nếu trùng tên (`:840-841`) — R4 trong plan là có căn cứ; HGETALL decode bằng `ast.literal_eval` fallback là cần thiết vì `str()` cho Python repr.
- **Settings/Redis DB:** `settings.py:483` `REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/1')`; `:486-496` khối `DNSE_WS_*`, `:491` gap threshold 60; staging/prod `REDIS_URL: redis://core-redis:6379/3` (`docker-compose.prod.yml:94`; cùng giá trị `docker-compose.yml:75`), `core-redis` container `vninvest-core-redis` (`docker-compose.prod.yml:56-58`), overlay `name: vninvest-staging` (`docker-compose.staging.yml:35`); plan §1.2 dòng 53 đúng DB 3.
- **Web consumer:** `useOrderBook.js:19-30` poll 5s + unwrap `response.data ?? response`; `StockOrderBookWidget.jsx:58-91` đọc `volume`, spread `:163-168`, badge unavailable/is_mock `:154-161`; `core/market.js:415-418` gọi `/realtime/depth-chart/{symbol}/`; `chartEnterpriseBinding.js:32-43,109-118` (finding O2).
- **D7 Redis client:** pattern `redis.Redis.from_url(..., socket_connect_timeout=..., socket_timeout=..., decode_responses=True)` + cache module + reset khớp `packages/core/backend/src/market_data/vnbroker_provider_health.py:161-188`; `redis>=6.1.0,<7.0` có trong `packages/core/backend/requirements.txt:9`.
- **Regression modules & baseline:** 4 module legacy + module mới tồn tại trên `origin/dev` `e4b23a932` (`tests/test_workstation_endpoints.py`, `tests/test_w0_6_data_honesty.py`, `market_serving/tests/test_dot2_honest_contract.py`, `market_data/tests/test_dnse_ws_stream_prodpath.py`, các `__init__.py`); `c6010a51b` là ancestor của `origin/dev` nhưng thiếu module S3 (O4).
- **Runbook/§9.1:** `STAGING_VPS_RUNBOOK.md:442-471` §12.3 mô tả đúng container tạm + DB tạm + `--entrypoint python` + mount code; `:438-440` cho phép static checks local; các script §9.1 tồn tại (`scripts/normalize-eol.mjs`, `packages/web/scripts/check-multi-agent.mjs`, `scripts/check-lessons.mjs`, `scripts/check-experiment-env.mjs`).
- **Lessons table:** L-002/L-005/L-M02 (`docs/LESSONS/multi-agent.md:19,55,94`), L-B01/L-B02 (`backend.md:6,20`), L-V01/L-V04 (`verification.md:10,73`), L-G02 (`build-gates.md:19`), L-M08 (`multi-agent-2.md:48`) — tất cả tồn tại đúng file:line.

## Bằng chứng tái hiện (read-only)

```bash
# Baseline thiếu module S3:
git cat-file -e c6010a51b:packages/core/backend/src/market_data/dnse_ws_stream.py            # exit 128
git cat-file -e c6010a51b:packages/core/backend/src/market_data/tests/test_dnse_ws_stream_prodpath.py  # exit 128
git merge-base --is-ancestor c6010a51b origin/dev                                             # exit 0
git log --oneline c6010a51b..origin/dev -- packages/core/backend/src/market_data/dnse_ws_stream.py
# => 0db2da211, be9dddd3d, 835402941 (S3 merge sau c6010a51b)

# Widget consumer thật (tarball vninvest đang pin, packages/web/package.json:107):
tar -xzf packages/web/vendor/vninvestcharts-widget-0.4.7-ent.tgz -C /tmp/widget047
# dist/adapters-reference/index.cjs: Je(t) kiểm tra typeof e.price=="number" && typeof e.size=="number"
# dist/chunk-F3FS3VMV.js: orderbook-levels render [n.price, n.size]

# Redis/DB config:
# settings.py:483 REDIS_URL default redis://localhost:6379/1
# docker-compose.prod.yml:94 REDIS_URL: redis://core-redis:6379/3
# docker-compose.staging.yml:35 name: vninvest-staging
```

## Ghi chú phạm vi

- Không sửa source; chỉ tạo file verdict này trong claim `docs/evidence/depth-chart-0122/**`.
- Không chạy test/SSH VPS ở B3 (plan-only audit); mọi kết luận dựa trên đọc file tại worktree + `git` read-only + giải nén tarball trong temp.
- Không đọc `B3-hy4.md` trước khi chốt verdict này; verdict chỉ phản ánh kiểm chứng độc lập của seat `deepseek`.