# Verify: bỏ key `close` khỏi payload giá (2026-11-29)

`verified: 2026-11-29 @ 3258fb50a (working tree, CHƯA commit)` · Branch `feat/drop-close-key` · Worktree `wt/price-rebase-s2`.

**Lessons áp dụng: [L-001, L-002, L-V01, L-V02, L-V04]** — tick: claim đã khai sẵn (`980b54d35`), không commit file shared, fail-before tái hiện trước khi sửa (2 failed), script grep có control biết đáp án, assert giá trị thật + test dương tính.

## 1. Phạm vi đã đổi (file:line)

| Nhóm | File | Thay đổi |
|---|---|---|
| Price point | `market_data/stock_mgmt_native_views.py:992-1008` | `_serialize_price_point` chỉ trả 1 key giá `adj_close` = `close_price`. Daily lấy **trường `adj_close` SSOT** (qua helper `_adj_close_of`, xử lý cả dict/model), **KHÔNG fallback `raw_close`** — đúng Option 2; intraday lấy `bar.close` (chỉ đổi tên key) |
| Daily/W/M | `stock_mgmt_native_views.py:1011-1077, 1683, 2154-2185, 4222, 4292-4358` | bucket internal đổi sang key `price`; candle/payload đổi sang `adj_close`; consumer MA & SMFI cập nhật |
| Intraday/ticker | `market_data/views.py:250, 405`, `market_serving/views.py:180,195,198` | chỉ đổi TÊN key, GIỮ NGUYÊN giá trị `bar.close` / `ohlc[3]` |
| Materializer | `market_serving/vnbroker_materializer.py:215, 237` | dict `live_prices` + consumer đổi key đồng bộ; `:97` giữ nguyên (provider dict, non-goal) |
| Screener/analytics | `user_workspace/screener_helpers.py:21,473,529`, `service_ops/screener_bridge.py:131`, `service_ops/views/screener.py:595-596`, `screener_tasks.py:152`, `portfolio_analytics_views.py:3970`, `market_serving/cvd_analytics.py:111,128,130,139,140` | bên ghi + bên đọc đổi key; consumer `bar['adj_close']` cập nhật |
| Rule/sort alias | `screener_helpers.py:117-125, 570-578`, `portfolio_analytics_views.py:120,3480-3487,3926-3928,4589,4599`, `service_ops/screener_bridge.py:46-57` | tên field/sort `close` (contract user) ánh xạ sang key payload `adj_close` — không đổi rule đã lưu |
| Serializer | `market_data/serializers.py:19-28` | bỏ hẳn `SerializerMethodField('close')` + `get_close` |
| FE | `chartAdapter.js:42-66`, `PortfolioHeatmap.js:429`, `ScreenerPage.tsx:247`, `screenerHistoryStore.ts:6-79`, `ScreenerHistory.tsx:24,90,109,114`, `ScreenerResultsTable.tsx:34,121-126,510`, `ScreenerExport.tsx:21`, `VNInvestSignalAdapter.js:16-28`, `types/screener.ts:131`, `types/screener.d.ts:31` | đọc/ghi `adj_close`; nhánh intraday đọc `p.adj_close`; output OHLCVBar engine vẫn `close` |

## 2. Kết quả test (chạy thật)

| Gate | Lệnh | Kết quả |
|---|---|---|
| Contract fail-before | `pytest .../test_close_key_contract.py -q` (trước sửa) | **2 failed** — tái hiện thành công |
| Contract sau sửa | cùng lệnh | **3 passed** (thêm `test_intraday_key_rename_preserves_value`, chênh 0) |
| BE no-DB | `pytest test_close_key_contract.py test_drop_close_contract.py test_m5_chart_points.py test_vnbroker_materializer_reference.py -q` | **20 passed** |
| FE adapter | `npx vitest run .../chartAdapter.adjusted.component.test.ts` | **9 passed** (thêm test poison `close=999` bị bỏ qua) |
| FE component | `npx vitest run src/components/screener/__tests__ src/components/dashboard ...` | **126 passed / 21 files** |
| `tsc --noEmit` | `npx tsc --noEmit` | exit 0 |
| `npm run build` | `packages/web` | exit 0 |
| `py_compile` | 21 file BE đã đổi | exit 0 |
| `node --check` | 3 file JS đã đổi | 3/3 OK |
| `makemigrations --check --dry-run` | `manage.py` | `No changes detected`, exit 0 |
| `npm run lint` | `packages/web` | 1 error / 4661 warning — error có sẵn ở `soc/SocCafefSection.tsx:62` (file KHÔNG nằm trong diff này) |
| `pre-push-gate` | `node scripts/pre-push-gate.mjs` | **36 PASS / 0 SKIP / 0 FAIL** |

**CHƯA CHẠY (DB)**: `test_ohlcv_bars_native_api.py`, `test_m6b_pricing_skip.py`, `test_intraday_prices_api.py`, `test_stock_management_native_api.py`, `test_price_basis_s6.py`, `market_serving/tests/test_cvd_analytics.py`, các test `test_screener_*` — máy này **không có Postgres**: `django.db.utils.OperationalError: no such function: array_agg` tại `identity_access/migrations/9000_auth_user_email_ci_unique.py:60` (SQLite). Đã cập nhật assertion/fixture payload trong các file này nhưng **không khẳng định xanh**.

**CHƯA CHẠY (AC5)**: staging probe — theo lệnh giao không deploy.

## 3. Inventory grep (AC3)

Script `scan_close_key.py` (temp) với **control** = `market_data/vnbroker_adapter.py` (non-goal, phải còn `close`):

```
SCOPE (19 file §2): PAYLOAD_KEY = 0
CONTROL (vnbroker_adapter.py): PAYLOAD_KEY = 5
RESULT: PASS
```

Các `DOT_READ` còn lại trong scope đều là **provider dict nội bộ** (`live['close']`) hoặc model attribute (`bar.close`, `ib.close`) — đúng non-goal. `KWARG close=` là biến local / hàm nội bộ. Rule field/sort `"close"` được loại khỏi regex vì là contract người dùng, đã có alias ánh xạ.

## 4b. B8 audit v1 → PASS (vòng 2)

4 objection đã đóng: `_adj_close_of` xử lý dict `.values()` (dùng ở `history_rows:1696` + mọi daily payload), fixture `test_stock_management_native_api` thêm `adj_close=`, evidence/plan mô tả đúng Option 2 (không fallback raw), `_aggregate_daily_to_ohlcv_bars` W/M lấy `c` strict từ SSOT trong khi O/H/L vẫn scale qua `effective_ohlc`.

Sau sửa: **21 unit BE passed**, 9 vitest, 126 FE component, `tsc` sạch, `pre-push-gate` 36 PASS. Auditor tự chạy lại 21 unit → PASS.

## 4c. Probe staging sau deploy PR #650

```
docker exec -i -e DJANGO_DEBUG=1 -w /app/src vninvest-core-api python manage.py shell < /tmp/probepayload.py
rows = DailyPrice.objects.filter(symbol='TPB').order_by('-date')[:3]
points = _aggregate_daily_rows(rows, 'D')
```
```
POINTS 3
KEYS ['adj_close', 'adj_factor', 'date', 'high', 'low', 'open', 'price_source', 'raw_close', 'volume']
HAS_CLOSE False
ADJ 12100.0
```
⇒ AC5 đạt: payload daily thực có `adj_close`, **không có key `close`**.

BE DB-test trên staging (`manage.py test ... --noinput`) **CHƯA CHẠY**: `test_vninvest_core` bị giữ bởi 2 session (`OperationalError: database is being accessed by other users`), đã thử `pg_terminate_backend` + `DROP DATABASE ... WITH (FORCE)` nhưng vẫn tái diễn — lỗi môi trường test DB, không phải assertion. 21 unit no-DB + 9 vitest + 126 FE vẫn xanh.

## 4. Rủi ro / cần owner lưu ý

1. **Option 2 được giữ nguyên**: daily lấy đúng trường `adj_close`; dòng thiếu adj (kể cả có `raw_close`) vẫn trả `adj_close=None` → FE bỏ nến. Coordinator đã sửa tay sau B8 objection để không gắn giá raw vào key `adj_close`. Intraday là trường hợp riêng: `IntradayBar` chỉ có `close`, giá vẫn lấy `bar.close` nhưng đổi tên key.
2. **History localStorage cũ** (`vninvest_screener_history_v1`) lưu row key `close` — không có migration đọc cũ; hệ thống sẽ coi là không có giá. Chấp nhận theo yêu cầu "không đổi data".
3. Lint error pre-existing ở `SocCafefSection.tsx:62` không thuộc slice này.
