# PLAN: DEPTH-CHART-0122 — S7 `RealtimeDepthChartView` đọc depth Redis từ DNSE WS `top_price`

> Slice ID: `DEPTH-CHART-0122` · Branch: `feat/depth-chart-0122` · Worktree: `D:\Mujoco Projects\wt\depth-chart-0122`.
> Plan rev1 commit `9f4d379b5`; rev2 sau B3 vòng 1: `B3-hy4.md` (`1305ab050`, AGREE + reservation R-A/R-B/R-C) + `B3-deepseek.md` (`9bc1e2b10`, NEED_REVISION O1–O8).
> Tác giả plan: planner Tier-E `opencode/subq-savant-1.4-free#max` — chỉ planning, **KHÔNG** sửa source.
> Strategy: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` §8 dòng S7 (`:227`), quyết định Q5 (`:52`), nguồn depth (`:101`, `:128`).
> Predecessor SSOT: `docs/PLAN_DNSE_WS_REALTIME_0121.md` (S3, đã merge) + `docs/PLAN_INTRADAY_DNSE_RT_1217.md:431` (Directive F1).
> Baseline regression khóa: **`e4b23a932`** (`origin/dev` hiện tại đã fetch, chứa S3 DNSE WS). `c6010a51b` chỉ là mốc lịch sử: thiếu module S3 (`git cat-file -e c6010a51b:packages/core/backend/src/market_data/dnse_ws_stream.py` → exit 128) nên **KHÔNG** dùng để chạy lệnh 5 module.
> Rollback: `DEPTH_CHART_WS_ENABLED=false` (default) — đường cũ nguyên vẹn, không migration.

## 0. Identity + vòng audit (LIMIT 3)

### 0.1 Identity

| Vai trò | Model#variant | Ghi chú |
|---|---|---|
| Coordinator | `opencode-go/muse-ember-1.1-free` | Brief không nêu variant ⇒ coordinator tự xác nhận highest variant từ `tools.opencode.models` trước mỗi dispatch; nếu model không có variant ghi `highest-variant: none-available` |
| Planner (plan này) | `opencode/subq-savant-1.4-free#max` | |
| Coder | `opencode-go/subq-savant-1.4-free#max` | khác slot provider với planner |
| Auditor B3/B8 #1 | `opencode/hy4-flash-free#high` | đã chạy vòng 1: AGREE + reservation |
| Auditor B3/B8 #2 | `opencode/deepseek-v4.1-flash-free#max` | đã chạy vòng 1: NEED_REVISION |

- Cặp auditor thật phải là **2 model+provider slot khác nhau**, khác coordinator/planner/coder của bước đang audit, khác family nhau. Không đủ slot hợp lệ ⇒ ghi `CHƯA CHẠY` + blocker, không hạ xuống 1 auditor.
- **LIMIT:** tối đa 3 vòng sửa plan/code (B3/B8). Lỗi hạ tầng (rate-limit/quota/model unavailable) không tính vào 3 vòng.

### 0.2 B3 vòng 1 — ánh xạ verdict → vị trí plan (rev2)

| Nguồn | Mức | Objection (tóm tắt) | Đóng ở |
|---|---|---|---|
| O1 | **BLOCKER** | Level `{price, volume}` phá consumer widget thật (`size` required) | §1.3, §5.2, §5.3, D9, AC7 |
| O2 | Major | `chartEnterpriseBinding.js` biến unavailable-200 thành snapshot truthy | §5.2 limitation, AC7, §10 R9 |
| O3 | Major | Lệnh VPS §9.2 thiếu `DEPTH_CHART_REDIS_INTEGRATION=1` + `REDIS_URL` db 3 | §9.2 |
| O4 | Major | Baseline `c6010a51b` thiếu module S3 | Header, AC8, §9.2 |
| O5 | Major/medium | Qty key lạ (`q` fallback) + AC9 triage S3-gap vs S7-parser-gap | §5.4, D4, D10, AC9 |
| O6 | Medium | Partial `data_quality`; empty-book; bool; `volume:0` thật | §5.3, D3, AC4 |
| O7 | Minor | Trade-off stale 60s vs TTL 300s cho mã ít giao dịch | D2, AC3 |
| O8 | Minor | Teardown §9.2 chỉ là comment | §9.2 |
| R-A (hy4) | Reservation cao | Schema live `top_price` + nhịp tick chưa đo | AC9, §10 R1 |
| R-B (hy4) | Reservation nhỏ | `data_quality` partial phải 1 giá trị duy nhất + assert AC4 | D3, AC4 |
| R-C (hy4) | Reservation nhỏ | Thiếu test âm tính nested non-literal | AC4 |

## Lessons áp dụng (file thật đã kiểm)

| Lesson | Nguồn | Áp dụng vào |
|---|---|---|
| L-002 | `docs/LESSONS/multi-agent.md:19` | Claim `DEPTH-CHART-0122` đã mở trước dòng đầu; planner chỉ ghi docs trong claim |
| L-M02 | `docs/LESSONS/multi-agent.md:94` (trùng ID ở `migrations.md` theo `INDEX.md:139`) | Branch `feat/depth-chart-0122` khớp claim; coder không đổi tên |
| L-005 | `docs/LESSONS/multi-agent.md:55` | Làm trong worktree riêng `wt\depth-chart-0122`; không tạo worktree mới khi còn thay đổi chưa commit |
| L-B01 | `docs/LESSONS/backend.md:6` | Không chạy BE test trên SQLite/local — Postgres tạm trên VPS (§9) |
| L-B02 | `docs/LESSONS/backend.md:20` | Test slice nằm 2 nơi: unit mới `src/market_serving/tests/`, regression cũ `packages/core/backend/tests/` (chỉ đọc) |
| L-V01 | `docs/LESSONS/verification.md:10` | Mỗi phép đo có đối chứng dương tính (valid hash → có levels; invalid → unavailable) |
| L-V04 | `docs/LESSONS/verification.md:73` | Assert giá trị THẬT (price/volume/size cụ thể), không chỉ `bids != []` |
| L-G02 | `docs/LESSONS/build-gates.md:19` | Cổng chưa chạy ghi `CHƯA CHẠY` + lệnh tái hiện; không báo PASS |
| L-M08 | `docs/LESSONS/multi-agent-2.md:48` | Rule 17: E2E/verify trên VPS staging `14.225.255.47`, không local |

## 1. Mục tiêu + bằng chứng đã tự mở đọc

### 1.1 Mục tiêu

1. `RealtimeDepthChartView` (`GET /core/v1/realtime/depth-chart/<symbol>/`) khi `DEPTH_CHART_WS_ENABLED=true` đọc Redis hash `vninvest:depth:{SYMBOL}` do S3 ghi, trả **đúng 7 khóa response hiện hữu** với levels `{price, volume, size}`.
2. Validate số liệu (`qtty`/`quantity`/`q`, `price`): cấp thiếu/sai kiểu/bool/không dương bị **BỎ QUA**; không bịa số 0; toàn bộ cấp hỏng ⇒ `unavailable`.
3. Fail-closed: thiếu key / stale quá ngưỡng / Redis lỗi / hash không nhận dạng / empty-book ⇒ `data_quality='unavailable'` + `note` lý do, HTTP 200 theo convention hiện hữu; **KHÔNG** fallback REST `price_depth`, **KHÔNG** mock.
4. Flag `DEPTH_CHART_WS_ENABLED` (default `false`): tắt ⇒ payload y hệt hiện tại.

### 1.2 Output THẬT của S3 (SSOT cho S7, không suy đoán từ docs DNSE)

| Thuộc tính | Giá trị thật | Bằng chứng |
|---|---|---|
| Redis type | **Hash** (`HSET mapping`) | `market_data/dnse_ws_stream.py:391` |
| Key | `vninvest:depth:{SYMBOL}` (uppercase) | `dnse_ws_stream.py:390` |
| TTL | **300s**, `EXPIRE` refresh mỗi lần ghi | `dnse_ws_stream.py:392` |
| DB | Cùng `settings.REDIS_URL` với S3 | `dnse_ws_stream.py:214-217`, `vninvest_core/settings.py:483`; staging/prod `REDIS_URL: redis://core-redis:6379/3` (`docker-compose.prod.yml:94,148`) |
| Field writer thêm | `symbol`, `source='dnse_ws'`, `leader_fence`, `updated_at` (ISO UTC, đồng hồ writer) | `dnse_ws_stream.py:834-839` |
| Field từ `top_price` | Phẳng hóa `str(k) -> str(v)` của dict `top_price`/`topPrice` | `dnse_ws_stream.py:840-842` |
| Hệ quả kiểu dữ liệu | list/dict con lưu bằng **Python repr** (`str(v)`), không phải JSON | `dnse_ws_stream.py:841` + `str()` semantics |
| `qtty` | Nằm trong cấu trúc level của `top_price` (passthrough); S3 giữ raw, parse defer S7 | `PLAN_DNSE_WS_REALTIME_0121.md:60,87`; Q5 `DNSE_PRIMARY_STRATEGY_PLAN.md:52` |
| Qty key fallback thực tế đã dùng ở parser tick S3 | `volume` → `qtty` → `matchQtty` → **`q`** | `dnse_ws_stream.py:819` |
| Điều kiện ghi | Chỉ ghi khi payload có dict `top_price`/`topPrice` | `dnse_ws_stream.py:830-833` |

### 1.3 View + consumer hiện hữu (đã kiểm cả widget đóng gói)

**Backend view:** `market_serving/native_views.py:967-987` trả `{symbol, bids: [], asks: [], spread: None, timestamp: now ISO, data_quality: 'unavailable', note: 'orderbook_not_available'}`. Route `market_serving/urls.py:40`; quyền `IsAuthenticated` (`:973`) + PAT scope `market:read` (`:976-977`); API spec `docs/system-design/07-API-SPEC/07.02-danh-muc-api.md:1327`. Nguồn cũ REST `price_depth` **không phải bid/ask thật** (F1: `DNSE_PRIMARY_STRATEGY_PLAN.md:37,52`).

**Consumer 1 — web widget:** `useOrderBook` poll 5s (`packages/web/src/components/workstation/hooks/useOrderBook.js:19-80`) → `StockOrderBookWidget` đọc level `price`, `volume` (`StockOrderBookWidget.jsx:58-91`), badge khi `data_quality==='unavailable' || is_mock` (`:154-161`), `timestamp` (`:169-173`), `spread` khi là number (`:163-168`).

**Consumer 2 — widget enterprise đóng gói (`@vninvestcharts/widget`):**
- Repo vninvest pin tarball `@vninvestcharts/widget: file:vendor/vninvestcharts-widget-0.4.7-ent.tgz` (`packages/web/package.json:107`).
- Giải nén tarball thật (2026-12-19, temp ngoài repo): `dist/dts/widget/adapters/depthChartClient.d.ts` khai `OrderbookDepthLevel {price: number; size: number}`; `dist/adapters-reference/index.cjs` có `function Je(t){...typeof e.price=="number"&&typeof e.size=="number"}` và `Xe()` trả `null` nếu `!Je(bids)||!Je(asks)` ⇒ level thiếu `size` bị coi là unavailable.
- Adapter nội bộ widget map `{price: o.price, size: o.size}` và đã xử lý `data_quality==='unavailable'` hoặc bids/asks rỗng thành `{snapshot:null, note}`.
- `OrderbookDomPanelHost`/`OrderbookDomPanel` không có source trong repo vninvest (`grep packages/web/src` = 0 hit); contract xác minh qua tarball `dist/dts/widget/components/panels/OrderbookDomPanel.d.ts` (`snapshot: OrderbookSnapshot | null; note?: string | null`).
- Twin source xác nhận cùng contract: `D:\Mujoco Projects\vninvestcharts-widget\src\widget\adapters\depthChartClient.ts:18-19,32-36,55` (checkout sibling, ngoài repo này; tarball pin là artifact có thẩm quyền cho vninvest).

**Consumer 3 — enterprise dock host binding:** `packages/web/src/lib/chartEnterpriseBinding.js:13-21,32-43` tự map raw response thành `{symbol,bids,asks,spread,timestamp}` → luôn truthy kể cả unavailable ⇒ widget nhận snapshot rỗng thay vì `{snapshot:null,note}`. Đây là **known limitation của FE**, ngoài scope BE slice này (O2; §5.2, §10 R9).

### 1.4 Bảng bằng chứng then chốt

| # | Sự thật | File:line đã đọc |
|---|---|---|
| 1 | Depth hash + TTL 300s | `packages/core/backend/src/market_data/dnse_ws_stream.py:389-392` |
| 2 | Depth fields = meta writer ∪ flatten top_price (str) | `dnse_ws_stream.py:830-842` |
| 3 | Qty fallback có `q` | `dnse_ws_stream.py:819` |
| 4 | Redis URL dùng chung S3/S7; staging db 3 | `dnse_ws_stream.py:214-217`; `vninvest_core/settings.py:483`; `docker-compose.prod.yml:94,148` |
| 5 | View hiện tại trả rỗng trung thực | `market_serving/native_views.py:967-987` |
| 6 | Route + auth | `market_serving/urls.py:40`; `native_views.py:973-977` |
| 7 | Web consumer level `volume` | `packages/web/src/components/workstation/hooks/useOrderBook.js:19-80`; `StockOrderBookWidget.jsx:58-91,144-174` |
| 8 | Widget tarball pin + level `size` bắt buộc | `packages/web/package.json:107`; tarball `vendor/vninvestcharts-widget-0.4.7-ent.tgz` → `dist/dts/widget/adapters/depthChartClient.d.ts`, `dist/adapters-reference/index.cjs` |
| 9 | Enterprise host binding che unavailable | `packages/web/src/lib/chartEnterpriseBinding.js:13-21,32-43` |
| 10 | qtty defer S7, fallback quantity | `docs/PLAN_DNSE_WS_REALTIME_0121.md:60,87`; `DNSE_PRIMARY_STRATEGY_PLAN.md:52` |
| 11 | vnbroker REST quotes dùng `bid`/`offer` + `qtty` | site-packages `vnbroker/connector/dnse/services/market_service.py:204-206` (ngoài repo, đọc local) |
| 12 | Tests cũ phải giữ xanh | `packages/core/backend/tests/test_workstation_endpoints.py:87-129,289-318`; `src/market_serving/tests/test_dot2_honest_contract.py:81-91`; `tests/test_w0_6_data_honesty.py:219-235` |
## 2. Tiêu chí nghiệm thu (Given/When/Then)

> Test module mới: `packages/core/backend/src/market_serving/tests/test_depth_chart_ws_0122.py` (`market_serving.tests.test_depth_chart_ws_0122`). Mọi test view dùng `override_settings(DEPTH_CHART_WS_ENABLED=True)` + patch `market_serving.depth_source._get_redis_client` trả fake `hgetall`. Không phụ thuộc env ambient.

- **AC1** Có depth tươi trong Redis ⇒ trả đúng shape cũ với số liệu khớp bản ghi.
  - Given hash `vninvest:depth:VNM` có `updated_at=now-5s`, `bid="[{'price': 100000, 'qtty': 500}]"`, `offer="[{'price': 100100, 'qtty': 300}]"`; When `GET /core/v1/realtime/depth-chart/VNM/` (flag on); Then HTTP 200, `bids==[{'price':100000.0,'volume':500,'size':500}]`, `asks==[{'price':100100.0,'volume':300,'size':300}]`, `spread==100.0`, `timestamp==updated_at`, `data_quality=='realtime'`, `note=='dnse_ws_top_price'`.
  - Integration (VPS, Redis db thật của staging): Given seed hash thật cho symbol `ZZTEST` (không nằm trong hot symbols, kèm `EXPIRE 60` tự lành), When gọi view thật qua `RequestFactory`/test client (gọi `reset_redis_client()` trước), Then cùng assert; `finally` `DEL vninvest:depth:ZZTEST` + assert `EXISTS == 0`. Test `test_redis_integration_roundtrip`, skip trừ khi `DEPTH_CHART_REDIS_INTEGRATION=1`.
  - Fail-before: code hiện tại (`native_views.py:967-987`) luôn trả rỗng ⇒ các assert level ĐỎ trên code cũ (L-V04: assert giá trị thật, có test dương tính).
- **AC2** Không có key ⇒ unavailable, 0 dữ liệu giả.
  - Given `hgetall` trả `{}`; When GET (flag on); Then 200, `bids==[]`, `asks==[]`, `spread is None`, `data_quality=='unavailable'`, `note=='orderbook_not_available'`, `timestamp` là ISO parse được; `test_missing_key_unavailable`.
- **AC3** Stale quá ngưỡng ⇒ unavailable; trong ngưỡng ⇒ trả kèm timestamp; test biên.
  - Given `updated_at = now - 61s` (mặc định 60s); Then unavailable, `note=='orderbook_stale'` (`test_age_61s_unavailable`).
  - Given `updated_at = now - 59s` (hash 2 phia hop le nhu AC1); Then `data_quality=='realtime'`, `timestamp==updated_at` (`test_age_59s_available`).
  - Given `override_settings(DEPTH_CHART_STALE_SECONDS=5)` + age 6s; Then unavailable (`test_stale_threshold_env_override`) — chứng minh env-tunable cho Owner muốn nới (O7).
  - Given `updated_at = now + 65s` (tương lai xa, clock skew); Then unavailable (`test_far_future_timestamp_unavailable`).
  - Given thiếu `updated_at` hoặc không parse được; Then unavailable `note=='orderbook_invalid_payload'` (`test_missing_updated_at_unavailable`).
- **AC4** `qtty` thiếu/sai kiểu/âm/bool ở 1 cấp ⇒ đúng quy tắc đã chốt; toàn bộ cấp hỏng ⇒ unavailable.
  - Bảng ca (mỗi ca 1 test; side `bid` 1 level trừ khi ghi khác):
    | Ca | `qtty` | `quantity` | `q` | Kỳ vọng |
    |---|---|---|---|---|
    | thiếu hẳn | — | — | — | cấp bị bỏ, không có volume 0 (`test_qtty_missing_skips_level`) |
    | sai kiểu + quantity tốt | `'abc'` | `250` | — | bỏ cấp, KHÔNG fallback ngầm (`test_qtty_invalid_does_not_fallback_to_quantity`) |
    | âm | `-100` | — | — | bỏ (`test_qtty_negative_skips_level`) |
    | bằng 0 | `0` | — | — | bỏ (`test_qtty_zero_skips_level`) |
    | float string | `'100.0'` | — | — | nhận, `volume==100`, `size==100` (`test_qtty_float_string_accepted`) |
    | thiếu qtty, có quantity | — | `250` | — | nhận 250 (`test_quantity_fallback_when_qtty_absent`) |
    | thiếu qtty+quantity, có q | — | — | `150` | nhận 150 (`test_q_fallback_when_qtty_quantity_absent`) |
    | bool | `True` | — | — | bỏ, không thành 1 (`test_qtty_bool_skips_level`) |
    | bool ở price | level `{'price': True, 'qtty': 100}` | — | — | bỏ (`test_price_bool_skips_level`) |
    | nested non-literal | `"[{'price': 100000, 'qtty': nan}]"` cả 2 phía | — | — | `literal_eval` fail ⇒ raw string ⇒ unavailable `orderbook_invalid_payload` (`test_nested_non_literal_unavailable`) |
    | 1 phía non-literal, 1 phía tốt | `bid` non-literal, `offer` tốt | — | — | partial, phía tốt được trả (`test_partial_side_served`) |
  - Given mọi cấp của cả 2 phía đều hỏng; Then unavailable, `note=='orderbook_invalid_payload'` (`test_all_levels_invalid_unavailable`).
  - Given cả 2 side decode hợp lệ nhưng đều rỗng (`bid=[]`, `offer=[]`); Then unavailable, `note=='orderbook_not_available'` (`test_empty_book_unavailable`) — lý do D3.
  - Given 1 side hợp lệ, side kia hỏng; Then trả phía hợp lệ, `data_quality=='partial'`, `note=='dnse_ws_top_price_partial'` (`test_partial_side_served`).
  - Given 1 level hỏng bị bỏ nhưng side còn level hợp lệ khác; Then `data_quality=='partial'` (`test_partial_when_level_dropped`).
  - Given mọi level hợp lệ ở cả 2 phía; Then `data_quality=='realtime'` (`test_realtime_when_all_levels_valid`).
  - Bất biến: không level nào có `volume <= 0` hoặc `size <= 0` trong mọi response (`test_no_fake_zero_volume`).
- **AC5** Redis lỗi ⇒ unavailable sạch, không 500.
  - Given fake client `hgetall` raise `redis.ConnectionError` (và biến thể `OSError`); When GET; Then 200, unavailable, `note=='orderbook_redis_unavailable'`; không exception; log warning không chứa secret (`test_redis_error_unavailable`).
- **AC6** Flag tắt ⇒ đường cũ nguyên vẹn.
  - Given `override_settings(DEPTH_CHART_WS_ENABLED=False)`; When GET; Then payload đúng baseline hiện hữu 7 khóa/giá trị như `native_views.py:979-987` (timestamp parseable, gần now); so field-by-field (`test_flag_off_legacy_payload_parity`).
  - Given flag off + Redis có hash tươi; Then KHÔNG gọi `hgetall` (patch assert not called — `test_flag_off_does_not_read_redis`).
- **AC7** Response shape parity với consumer hiện hữu (field-by-field, BE-only).
  - Given mọi nhánh AC1–AC6; Then `set(response.keys()) == {'symbol','bids','asks','spread','timestamp','data_quality','note'}` (đúng 7 khóa; KHÔNG `is_mock`, KHÔNG `source`, KHÔNG `age_seconds`); mỗi level có đúng `{'price','volume','size'}` với `size == volume`; `bids` giảm dần theo price, `asks` tăng dần; `spread` là `number|null` (`test_response_shape_contract`, `test_levels_sorted_and_spread`, `test_level_carries_size_equal_volume`).
  - Contract đối chiếu: web `StockOrderBookWidget.jsx:58-91` (đọc `volume`) + widget tarball `depthChartClient.d.ts` (`size` bắt buộc, `packages/web/package.json:107`) + `useOrderBook.js:19-80`.
  - **KHÔNG** assert hành vi enterprise host binding `chartEnterpriseBinding.js` (limitation §5.2, O2): AC7 chỉ chứng minh BE response đúng taxonomy, không tuyên bố FE enterprise xử lý đúng.
- **AC8** Regression module depth/view không đỏ mới so baseline **`e4b23a932`**.
  - Lệnh VPS (§9.2): `manage.py test market_serving.tests.test_depth_chart_ws_0122 tests.test_workstation_endpoints market_serving.tests.test_dot2_honest_contract tests.test_w0_6_data_honesty market_data.tests.test_dnse_ws_stream_prodpath --noinput`.
  - Pass: danh sách đỏ mới = rỗng so baseline ghi trước khi sửa (pre-existing đỏ phải liệt kê kèm tên test). Baseline phải chạy trên `e4b23a932`; không dùng `c6010a51b` (thiếu module S3).
- **AC9** Post-deploy (B9): trong phiên có tick `top_price` thật ⇒ view trả dữ liệu thật từ WS.
  - Given phiên giao dịch (2026-12-21 09:00 ICT nếu 2026-12-19 ngoài phiên), DNSE WS chạy, hot symbol VNM; When `redis-cli -n 3 HGETALL vninvest:depth:VNM` có fields và `curl` endpoint với PAT `market:read`; Then levels response khớp hash, qty cùng đơn vị với hash, `data_quality in {'realtime','partial'}`.
  - **Triage bắt buộc khi lệch (O5, D10):** (i) hash rỗng/`EXISTS 0` trong khi `vninvest:ticks:<sym>` vẫn có tick ⇒ **S3/writer gap** (`dnse_ws_stream.py:830-833` chỉ ghi khi có dict `top_price`/`topPrice`) → báo coordinator S3, KHÔNG sửa writer trong slice này; (ii) hash có level nhưng tên key lạ ⇒ **S7 parser gap** → mở rộng duy nhất mapping trong `_map_level` (`_SIDE_KEYS`/`_PRICE_KEYS`/`_QTY_KEYS`) + thêm test, không đổ cho S3; (iii) `updated_at` không parse ⇒ `orderbook_invalid_payload` + evidence scrub, kiểm tra format/clock writer; (iv) hash tươi nhưng stale > ngưỡng trong phiên ⇒ kiểm tra nhịp `top_price`/subscription S3 trước khi nới ngưỡng.
  - Nếu chưa đo được: ghi `CHƯA CHẠY` + evidence hash thật (scrub) + 2 lệnh tái hiện. **CẤM tuyên bố production correctness trước AC9** (R-A) trong mọi ghi chép của slice (plan, ledger, handoff, PR).
## 3. Scope / Non-goals / File chạm

Claim `origin/vnsc-claims:DEPTH-CHART-0122.json`: `files = packages/core/backend/src/**, docs/PLAN_DEPTH_CHART_0122.md, docs/evidence/depth-chart-0122/**, docs/CLAIMS.md, docs/CODE_CHANGE_AUDIT_LEDGER.md, docs/handoffs/**`.

| Loại | File | Thay đổi |
|---|---|---|
| Modify | `packages/core/backend/src/vninvest_core/settings.py` | +2 hằng số cạnh khối DNSE_WS (`:485-496`) |
| New | `packages/core/backend/src/market_serving/depth_source.py` | Đọc/parse/validate Redis depth (~110 dòng) |
| Modify | `packages/core/backend/src/market_serving/native_views.py` | Chỉ thân `RealtimeDepthChartView.get` (`:975-987`) |
| New | `packages/core/backend/src/market_serving/tests/test_depth_chart_ws_0122.py` | Unit + integration-gated tests |
| Docs | Plan này, `docs/evidence/depth-chart-0122/**`, ledger, handoff | Theo claim |

**Non-goals (KHÔNG làm):**
- KHÔNG sửa S3 writer `market_data/dnse_ws_stream.py` (chỉ đọc hash S3 đã ghi).
- KHÔNG sửa FE/consumer (shape giữ nguyên + additive `size`); KHÔNG đổi route/auth/throttle; KHÔNG sửa `chartEnterpriseBinding.js` (limitation ghi nhận, follow-up slice FE).
- KHÔNG dùng REST `price_depth`, KHÔNG đọc `SymbolSnapshot`, KHÔNG mock/sinh số.
- KHÔNG mua quota, KHÔNG thêm dependency (`redis` đã có trong requirements vì S3 dùng).
- KHÔNG sửa `packages/core/backend/tests/**` (ngoài claim) — regression chỉ đọc.
- KHÔNG đổi `data_quality` legacy; các giá trị mới `realtime`/`partial` chỉ ở nhánh flag-on.

## 4. Rollback

- `DEPTH_CHART_WS_ENABLED=false` (default trong settings) ⇒ nhánh code cũ nguyên vẹn; rollback chỉ là set env false/không set.
- Không migration, không thay đổi schema Redis (S7 chỉ đọc key S3).
- Nếu code mới lỗi: `git revert <sha>` an toàn vì view read-only Redis.

## 5. Hợp đồng dữ liệu (contract)

### 5.1 Nguồn S3 (tóm tắt từ §1.2)

`HSET vninvest:depth:{SYMBOL} symbol source leader_fence updated_at <top_price flatten>` + `EXPIRE 300`; `top_price` values stringify bằng `str()`. `qtty` nằm trong level structures của `top_price`; S3 không parse.

### 5.2 Response hiện hữu (consumer contract, field-by-field)

| Field | Legacy value (flag off / unavailable) | Consumer đọc ở đâu | Ghi chú |
|---|---|---|---|
| `symbol` | uppercase | widget enterprise | |
| `bids` | `[]` | web widget `:58-91`; tarball `depthChartClient` | |
| `asks` | `[]` | web widget `:62-91`; tarball `depthChartClient` | |
| `spread` | `None` | web `:163-168` (`typeof === number`) | |
| `timestamp` | now ISO | web `:169-173`; tarball d.ts `timestamp: string` | |
| `data_quality` | `'unavailable'` | web badge `:154-161` | |
| `note` | `'orderbook_not_available'` | host binding fallback `chartEnterpriseBinding.js:13-21` | `withNote` bỏ note BE khi snapshot truthy |

**Level shape (hai consumer khác nhau — O1):**

| Consumer | Field level đọc | Bằng chứng |
|---|---|---|
| `StockOrderBookWidget` (web) | `price`, `volume` | `StockOrderBookWidget.jsx:58-91,144-174`; fixture `StockOrderBookWidget.test.jsx:10-24` |
| `@vninvestcharts/widget` 0.4.7-ent (pinned tarball) | `price`, **`size`** (bắt buộc `typeof number`) | `packages/web/package.json:107`; `dist/dts/widget/adapters/depthChartClient.d.ts` (`OrderbookDepthLevel {price, size}`); `dist/adapters-reference/index.cjs` (`isLevelArray` check `size`) |

⇒ Mỗi level BE phát **cả `volume` và `size` cùng giá trị** (additive, D9). Response vẫn đúng 7 khóa.

**Known limitation (O2, ghi tường minh):** `packages/web/src/lib/chartEnterpriseBinding.js:13-21,32-43` map raw response thành object truthy kể cả khi `data_quality==='unavailable'` (bids/asks rỗng) ⇒ `withNote` trả `{snapshot:{...}, note:null}`; widget enterprise hiển thị bảng rỗng + timestamp thay vì trạng thái unavailable có lý do. Hành vi FE này nằm ngoài slice BE; AC7 chỉ assert BE response đúng taxonomy. Follow-up: slice FE sửa binding trả `{snapshot:null, note}` khi `data_quality==='unavailable'` hoặc bids/asks rỗng (tarball nội bộ widget đã làm đúng nhưng bị host binding override).

### 5.3 Response mới (giữ đúng 7 khóa)

| Field | Flag on + dữ liệu hợp lệ | Flag on + unavailable |
|---|---|---|
| `symbol` | uppercase | uppercase |
| `bids` | `[{price: float, volume: number, size: number}]` sort price desc | `[]` |
| `asks` | `[{price: float, volume: number, size: number}]` sort price asc | `[]` |
| `spread` | `asks[0].price - bids[0].price` (round 4) nếu 2 phía; `None` nếu thiếu phía hoặc âm | `None` |
| `timestamp` | `updated_at` (ISO từ hash) | `timezone.now().isoformat()` (parity) |
| `data_quality` | `'realtime'` hoặc `'partial'` (định nghĩa dưới) | `'unavailable'` |
| `note` | `'dnse_ws_top_price'` / `'dnse_ws_top_price_partial'` | lý do (§6 D6) |

**Định nghĩa `data_quality` (1 giá trị duy nhất mỗi ca — R-B/O6):**

| Giá trị | Điều kiện | Note |
|---|---|---|
| `realtime` | ≥1 level hợp lệ, **0** cấp bị loại, **cả 2 phía** ≥1 level | `dnse_ws_top_price` |
| `partial` | ≥1 level hợp lệ, nhưng (≥1 cấp bị loại **hoặc** 1 phía 0 level) | `dnse_ws_top_price_partial` |
| `unavailable` | 0 level hợp lệ (kể cả empty-book) / không side key / stale / thiếu `updated_at` / Redis lỗi | D6 |

Thứ tự quyết định: kiểm `unavailable` trước (0 level hợp lệ / empty-book), rồi `partial`, còn lại `realtime`.

### 5.4 Mapping hash → levels (extension point 1 chỗ: `_map_level`)

- Side (case-insensitive): `_SIDE_KEYS` = `bid|bids|buy|buys` → bids; `ask|asks|offer|offers|sell|sells` → asks. Không nhận dạng được side nào ⇒ `orderbook_invalid_payload`.
- Value decode: `json.loads` → fallback `ast.literal_eval` (xử lý Python repr của S3) → fallback raw string.
- Side value: list các level, hoặc dict 1 level.
- Level dict: price = key đầu tiên **có mặt** trong `_PRICE_KEYS = ('price','matchPrice','p')`; qty = key đầu tiên **có mặt** trong `_QTY_KEYS = ('qtty','quantity','q')` (O5; `q` có tiền lệ parser tick S3 `dnse_ws_stream.py:819`).
- Fallback chỉ khi key ưu tiên **vắng mặt**; key có mặt nhưng hỏng ⇒ cấp hỏng, không thử key sau.
- Validate: loại `bool` trước (`isinstance(v, bool)` ⇒ invalid, vì `True` là subclass `int`); price/qty phải numeric hữu hạn > 0. Sai ⇒ bỏ cấp (không đổi thành 0).
- `volume = size = int(q)` nếu integral, ngược lại `float(q)`.

## 6. Quyết định thiết kế (chốt)

- **D1 — Flag:** `DEPTH_CHART_WS_ENABLED` đọc từ env trong `settings.py` (convention khối `DNSE_WS_*` `:485-496`), default `false`. Nhánh off giữ NGUYÊN văn code hiện tại trong `get` ⇒ parity theo cấu trúc, không phải theo test.
- **D2 — Ngưỡng stale (O7):** `DEPTH_CHART_STALE_SECONDS` default **60s** (env-tunable). Lý do: S3 dùng gap threshold 60s cho stream (`settings.py:491`); TTL 300 chỉ là backstop. Ngoài phiên, hash có thể còn ≤300s nhưng age > 60 ⇒ unavailable đúng. **Trade-off chấp nhận:** trong phiên, mã ít giao dịch/không có `top_price` mới trong 60s sẽ unavailable dù hash còn TTL tới 300s. Lý do: hiển thị sổ lệnh cũ như realtime là sai tính thật; unavailable đúng hơn. Owner nới bằng env `DEPTH_CHART_STALE_SECONDS`. Test biên 59s/61s. `updated_at` tương lai xa hơn ngưỡng ⇒ unavailable; trong ngưỡng ⇒ clamp age 0.
- **D3 — Quy tắc qty (O5/O6/R-B):** chuỗi `qtty` → `quantity` → `q`, chỉ fallback khi key trước vắng mặt. 0/âm/NaN/bool/sai kiểu ⇒ bỏ cấp. Không bao giờ phát `volume: 0`/`size: 0` cho cấp hỏng: level KL=0 không phải lệnh thật và 0 trùng default khi parse lỗi ⇒ không phân biệt được, nhận 0 là bịa depth. `data_quality` partial là **một giá trị duy nhất** `'partial'` (bảng §5.3). Empty-book (2 side decode hợp lệ nhưng rỗng) ⇒ **unavailable** `orderbook_not_available`: DNSE chỉ gửi top_price khi có trạng thái sổ; sổ rỗng trong phiên gần như là reset/không dữ liệu, và widget enterprise cũng coi bids/asks rỗng là unavailable; không tuyên bố `realtime` cho bảng rỗng.
- **D4 — Side/qty/price keys:** bảng §5.4 gom trong `_map_level` (1 extension point). Hiện dựa trên vnbroker REST `bid`/`offer` + `qtty` (`market_service.py:204-206`), Q5 (`qtty`→`quantity`), và parser tick S3 có `q` (`dnse_ws_stream.py:819`).
- **D5 — Decode:** `json.loads` → `ast.literal_eval` → raw; `literal_eval` chỉ nhận literal, không thực thi code. Token không literal (vd `nan`) ⇒ raw string ⇒ cấp/side bị bỏ (fail-closed), có test âm tính (R-C).
- **D6 — Fail-closed taxonomy:** `orderbook_not_available` (không key hoặc empty-book) · `orderbook_stale` (quá ngưỡng) · `orderbook_invalid_payload` (không side/level/`updated_at` hợp lệ) · `orderbook_redis_unavailable` (exception). Tất cả HTTP 200, `data_quality='unavailable'`, bids/asks rỗng.
- **D7 — Redis client:** `redis.from_url(settings.REDIS_URL, socket_connect_timeout=1, socket_timeout=1, decode_responses=True)` cache module-level + `reset_redis_client()` cho test (pattern `vnbroker_provider_health.py:161-188`). KHÔNG dùng Django cache (KEY_PREFIX `core` sẽ đổi key). Bắt `Exception` ⇒ unavailable, log warning 1 lần (không log URL/secret).
- **D8 — Không fallback sai:** nhánh flag-on không đọc `SymbolSnapshot`, không gọi provider, không trả mock; dữ liệu duy nhất là hash S3.
- **D9 — Level additive (O1):** mỗi level phát `{price, volume, size}` với `size == volume`. 7 khóa response không đổi. Không sửa consumer web/widget trong slice này.
- **D10 — AC9 triage (O5):** cây phân loại (i)–(iv) ở AC9; mapping mở rộng duy nhất trong `_map_level`; S3 gap báo coordinator, S7 parser gap do S7 sửa.
## 7. Thi công (task list, Interfaces Produces/Consumes)

| Task | File | Produces | Consumes | Test cycle |
|---|---|---|---|---|
| T1 | `src/vninvest_core/settings.py:485-496` | `settings.DEPTH_CHART_WS_ENABLED` (bool, default False), `settings.DEPTH_CHART_STALE_SECONDS` (int, default 60) | env | `manage.py check` |
| T2 | `src/market_serving/depth_source.py` (new) | `get_depth_snapshot(symbol, *, now=None) -> dict` (6 khóa: bids, asks, spread, timestamp, data_quality, note) + `reset_redis_client()`; nội bộ `_map_level()` là extension point duy nhất | T1 | unit tests AC1–AC5 |
| T3 | `src/market_serving/native_views.py:967-987` | view flag-aware, 7 khóa response | T2 | unit AC6/AC7 |
| T4 | `src/market_serving/tests/test_depth_chart_ws_0122.py` (new) | test suite | T1–T3 | toàn bộ |

Thứ tự: T1 → T2 (fail-before test trước: AC1 đỏ trên code hiện tại) → T3 → T4 → gates.

## 8. Test plan

### 8.1 Unit (`market_serving.tests.test_depth_chart_ws_0122`)

| AC | Test names |
|---|---|
| AC1 | `test_fresh_hash_returns_levels_with_real_values`, `test_redis_integration_roundtrip` (gate env) |
| AC2 | `test_missing_key_unavailable` |
| AC3 | `test_age_61s_unavailable`, `test_age_59s_available`, `test_stale_threshold_env_override`, `test_far_future_timestamp_unavailable`, `test_missing_updated_at_unavailable` |
| AC4 | `test_qtty_missing_skips_level`, `test_qtty_invalid_does_not_fallback_to_quantity`, `test_qtty_negative_skips_level`, `test_qtty_zero_skips_level`, `test_qtty_float_string_accepted`, `test_quantity_fallback_when_qtty_absent`, `test_q_fallback_when_qtty_quantity_absent`, `test_qtty_bool_skips_level`, `test_price_bool_skips_level`, `test_nested_non_literal_unavailable`, `test_partial_side_served`, `test_all_levels_invalid_unavailable`, `test_empty_book_unavailable`, `test_partial_when_level_dropped`, `test_realtime_when_all_levels_valid`, `test_no_fake_zero_volume` |
| AC5 | `test_redis_error_unavailable` |
| AC6 | `test_flag_off_legacy_payload_parity`, `test_flag_off_does_not_read_redis` |
| AC7 | `test_response_shape_contract`, `test_levels_sorted_and_spread`, `test_level_carries_size_equal_volume` |
| AC9 | manual post-deploy (§9.3) — không automatable ngoài phiên |

### 8.2 Integration Redis (VPS staging)

`test_redis_integration_roundtrip` chỉ chạy khi `DEPTH_CHART_REDIS_INTEGRATION=1`; gọi `reset_redis_client()` sau override settings; nối `REDIS_URL` thật (db 3 staging), seed `vninvest:depth:ZZTEST` + `EXPIRE 60`, gọi view thật, `finally` `DEL` + assert `EXISTS == 0`. Không chạm symbol thật.

### 8.3 Regression (AC8)

`market_serving.tests.test_depth_chart_ws_0122`, `tests.test_workstation_endpoints`, `market_serving.tests.test_dot2_honest_contract`, `tests.test_w0_6_data_honesty`, `market_data.tests.test_dnse_ws_stream_prodpath`.

Ghi chú: các test legacy assert `data_quality=='unavailable'` cho FPT/VNM (e.g. `test_workstation_endpoints.py:92-129`, `test_dot2_honest_contract.py:81-91`) chỉ đúng khi flag default false trong môi trường test (container test runbook không set env flag). Nếu ai set env flag khi chạy suite cũ ⇒ phải `override_settings(DEPTH_CHART_WS_ENABLED=False)`; không sửa test ngoài claim.

## 9. Gates + evidence (Rule 17)

### 9.1 Static local (được phép theo `STAGING_VPS_RUNBOOK.md:436-440`)

```bash
cd packages/core/backend
python manage.py check
python manage.py makemigrations --check --dry-run   # mong 0 migration
ruff check src/market_serving/depth_source.py src/market_serving/native_views.py src/vninvest_core/settings.py src/market_serving/tests/test_depth_chart_ws_0122.py   # CHƯA CHẠY nếu repo thiếu ruff config
cd ../..
node scripts/normalize-eol.mjs
node packages/web/scripts/check-multi-agent.mjs
node scripts/check-lessons.mjs
node scripts/check-experiment-env.mjs
```

### 9.2 VPS staging Postgres tạm (L-B01, runbook §12.3) — có env Redis + teardown chạy được

Chạy trên `14.225.255.47` / `/opt/vninvest` (worktree tạm `/tmp/wt-depth-chart-0122`, DB tạm riêng):

```bash
ssh -o BatchMode=yes root@14.225.255.47 'cd /opt/vninvest && git fetch origin feat/depth-chart-0122 \
  && git worktree add /tmp/wt-depth-chart-0122 origin/feat/depth-chart-0122'

ssh -o BatchMode=yes root@14.225.255.47 'PW=$(grep -E "^CORE_DB_PASSWORD=" /opt/vninvest/compose.staging.env | cut -d= -f2-) \
  && docker exec vninvest-core-db psql -U vninvest -d vninvest_core -c "CREATE DATABASE depth0122;" \
  && docker run --rm --network vninvest-staging_vninvest_network \
       -v /tmp/wt-depth-chart-0122/packages/core/backend:/app \
       -e CORE_DATABASE_URL="postgresql://vninvest:${PW}@vninvest-core-db:5432/depth0122" \
       -e DJANGO_DEBUG=1 \
       -e REDIS_URL=redis://core-redis:6379/3 \
       -e DEPTH_CHART_REDIS_INTEGRATION=1 \
       --entrypoint python vninvest-core-api:staging \
       manage.py test market_serving.tests.test_depth_chart_ws_0122 tests.test_workstation_endpoints market_serving.tests.test_dot2_honest_contract tests.test_w0_6_data_honesty market_data.tests.test_dnse_ws_stream_prodpath --noinput'
```

- Bắt buộc đọc output: `test_redis_integration_roundtrip ... ok` (**không** `skipped`). Nếu Redis staging không tới được ⇒ ghi `CHƯA CHẠY` + lý do, không tính AC1 integration đạt.
- Teardown **chạy từng lệnh, kể cả khi test đỏ / SSH rớt** (block riêng, không nối `&&` với lệnh test):
```bash
ssh -o BatchMode=yes root@14.225.255.47 'docker exec vninvest-core-db psql -U vninvest -d vninvest_core -c "DROP DATABASE IF EXISTS depth0122;"'
ssh -o BatchMode=yes root@14.225.255.47 'docker exec vninvest-core-redis redis-cli -n 3 DEL vninvest:depth:ZZTEST'
ssh -o BatchMode=yes root@14.225.255.47 'cd /opt/vninvest && git worktree remove --force /tmp/wt-depth-chart-0122; git worktree prune; git worktree list'
```
- Baseline trước khi sửa: chạy đúng lệnh trên với `origin/dev` `e4b23a932` (KHÔNG `c6010a51b`) để ghi pre-existing đỏ.

### 9.3 Post-deploy AC9 (staging `https://docker.edusuccess.vn`)

```bash
ssh -o BatchMode=yes root@14.225.255.47 'docker exec vninvest-core-redis redis-cli -n 3 HGETALL vninvest:depth:VNM'
curl -s -H "Authorization: Bearer <PAT market:read>" https://docker.edusuccess.vn/core/v1/realtime/depth-chart/VNM/
```

Pass: hash có fields level + response khớp (`data_quality in {'realtime','partial'}`). Ngoài phiên/không tick ⇒ `CHƯA CHẠY` tới 2026-12-21 09:00 ICT kèm 2 lệnh trên; triage theo cây AC9; **cấm** tuyên bố production correctness trước AC9.

### 9.4 Evidence

`docs/evidence/depth-chart-0122/gates.md` (từng gate + exit code + `CHƯA CHẠY` kèm lý do), `samples/` (hash scrub), B3/B8 verdict files.

## 10. Rủi ro / CHƯA XÁC MINH

| # | Rủi ro | Mức | Xử lý |
|---|---|---|---|
| R1 | Schema live `top_price` chưa xác minh (tên field level, nesting, qty key) | Cao | `_map_level` extension point; AC9 đo thật + triage D10; không đoán thêm field |
| R2 | S3 chỉ ghi depth khi payload có dict `top_price`/`topPrice` (`dnse_ws_stream.py:830-833`); nếu frame DNSE phẳng thì không có hash | Cao | Ngoài scope S7 (không sửa writer); AC9 phát hiện ⇒ báo coordinator S3 gap |
| R3 | Hash value là Python repr (`str(list[dict])`), không phải JSON | Trung bình | Decode `json.loads` → `ast.literal_eval`; token lạ ⇒ fail-closed |
| R4 | `updated_at` bị top_price passthrough đè nếu trùng tên | Thấp | Fail-closed (`orderbook_invalid_payload`) + R1/AC9 |
| R5 | Clock skew API vs writer | Thấp | Cùng VPS; ngưỡng tương lai ± stale |
| R6 | Integration test ghi key thật vào Redis dùng chung | Thấp | Chỉ `ZZTEST` + `EXPIRE 60` + `DEL` trong `finally` + assert `EXISTS 0` |
| R7 | Redis chậm làm endpoint chậm | Thấp | timeout 1s connect/read |
| R8 | Legacy tests bị ảnh hưởng nếu env flag bật khi chạy suite | Thấp | Container test không set flag; ghi chú §8.3 |
| R9 | Enterprise host binding che unavailable (O2) — widget hiện bảng rỗng thay vì badge/note | Trung bình | Known limitation §5.2; follow-up slice FE; AC7 không tuyên bố FE đúng |

CHƯA XÁC MINH: schema live top_price/qty key (R1, R-A) · hash thật có side keys gì (R1) · AC9 live tick (R2) · pre-existing đỏ baseline `e4b23a932` (đo ở §9.2) · hành vi FE enterprise (R9).

## 11. Traceability REQ → task → test

| REQ (từ S7 scope) | Task | Test/AC |
|---|---|---|
| REQ-1 View đọc Redis S3, shape cũ | T2, T3 | AC1, AC7 |
| REQ-2 Validate qtty + số khác | T2 | AC4 |
| REQ-3 Fail-closed (thiếu/stale/lỗi/invalid/empty) | T2, T3 | AC2, AC3, AC5 |
| REQ-4 Flag tắt ⇒ hành vi cũ | T1, T3 | AC6 |
| REQ-5 Staleness + timestamp | T2 | AC3 |
| REQ-6 Không sửa S3 writer / không mua quota | Scope §3 | §3 non-goals |
| REQ-7 Shape parity consumer (web + widget enterprise) | T3, T4 | AC7 (O1) |
| REQ-8 Regression baseline e4b23a932 | T4 | AC8 (O4) |
| REQ-9 Live post-deploy + triage | T3 | AC9 (O5) |
| REQ-10 Partial/empty/bool/volume-0 chốt rõ | T2 | AC4 (O6, R-B, R-C) |

## 12. Self-review plan (5 điểm)

1. Đủ task cho mọi REQ: có bảng §11.
2. Mọi bước kiểm được: unit test names + lệnh VPS §9.
3. Type/signature nhất quán: `get_depth_snapshot(symbol, *, now=None) -> dict` dùng xuyên T2–T4; level `{price, volume, size}` ở D9/AC7.
4. Review Focus có test: (a) Python repr decode + nested non-literal; (b) bẫy qtty hỏng + quantity/q tốt; (c) TTL 300 vs age 60 biên 59/61; (d) Redis down không 500; (e) legacy tests với env flag; (f) size==volume cho widget enterprise.
5. Plan không dài gấp nhiều lần code: doc này kiêm hợp đồng audit/evidence theo convention repo; code ước tính ~110–140 dòng + tests.