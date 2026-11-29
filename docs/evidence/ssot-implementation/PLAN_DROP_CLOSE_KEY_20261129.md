# Slice: bỏ triệt để key `close` khỏi payload giá (2026-11-29)

**Lessons áp dụng: [L-001, L-002, L-V01, L-V02, L-V04]** · Branch `feat/drop-close-key` · Sau Entry 717 (cột DB `close` đã xoá).

> Ghi chú audit: 3 vòng B3 đều NEED_REVISION chỉ vì sót consumer nội bộ (không đổi thiết kế). Vòng bổ sung này chỉ thêm `vnbroker_materializer.py:237`, `cvd_analytics.py:111`, `screener_helpers.py:21` vào inventory — ghi nhận là ngoại lệ hoàn tất phạm vi, không phải sửa kiến trúc.

## 1. Inventory (lệnh tái hiện)

```
pwsh -File /tmp/scan_close_key.ps1 -Root <repo> -OutFile docs/evidence/ssot-implementation/CLOSE_KEY_INVENTORY_20261129.txt
regex = ['"]close['"]\s*: | \.close\b | \bclose\s*=
```
**339 hit**: 88 `PAYLOAD_KEY`, 96 `DOT_READ`, 154 `KWARG`.

## 2. Phạm vi — đổi `close` → `adj_close` (mọi payload GIÁ trả ra API)

| Nhóm | File | Ghi chú |
|---|---|---|
| Chart/bars daily+W/M | `market_data/stock_mgmt_native_views.py:999,1041,1683,4292,4327,4350`, `_aggregate_daily_to_ohlcv_bars:4322` | key price point |
| Intraday bar/ticker | `stock_mgmt_native_views.py:2160,2178,4222`, **`market_data/views.py:405` (`IntradayPricesView`, route thật `market_data/urls.py:10`)**, `market_serving/views.py:180,195,198`, `vnbroker_materializer.py:215` **và consumer nội bộ cùng file `:237` (`live['close']` → `live['adj_close']`)**; `:250` (`StockChartView`) dù chưa có route cũng đổi cho triệt để | `IntradayBar` vẫn chỉ có cột `close` (không có `adj_close`) — **giá trị lấy từ `bar.close``, chỉ đổi TÊN KEY thành `adj_close`**; ghi rõ basis intraday trong evidence |
| Screener/analytics | `user_workspace/screener_helpers.py:473,529` **và `:21` (`row.get('close')` khi rank scan-cache)**, `screener_bridge.py:131`, `screener_tasks.py:152`, `portfolio_analytics_views.py:3970`, **`market_serving/cvd_analytics.py:111` (`bar.get('close')` từ `_bar()`)** | giá hiển thị + consumer nội bộ; đổi cả bên ghi lẫn bên đọc |
| Serializer | `market_data/serializers.py` | bỏ `SerializerMethodField('close')` — `adj_close` đã có |
| FE consumer | `chartAdapter.js` (cả nhánh intraday), `PortfolioHeatmap.js`, **`ScreenerPage.tsx:247`** (ghi history row), `screenerHistoryStore.ts:61-72` (đọc history row), `ScreenerHistory.tsx`, `ScreenerResultsTable.tsx`, `VNInvestSignalAdapter.js` | đọc/ghi `p.adj_close` thay `p.close`; history row đổi key đồng bộ 2 chiều |
| Test | các file test payload/contract tương ứng | assert key mới |

**Non-goal (giữ nguyên `close`)**: dict nội bộ provider/import (`vnbroker_adapter.py`, `cafef/diff.py`, `cafef/fallback.py`, `cafef/rebase.py`, `price_migration_diff.py`, `intraday_bar_recompute.py`, `data_ingest/tasks.py`), fixture test nội bộ, SQL backup/rollback lịch sử. Đây không phải API contract — không gây nhầm lẫn ở ranh giới FE/BE.

## 3. AC

- **AC1**: `pytest .../test_close_key_contract.py -q` — test fail-before: payload `_serialize_price_point` **không có key `close`**, có `adj_close`; serializer không trả `close`.
- **AC2**: FE `npx vitest run src/adapters/__tests__/chartAdapter.adjusted.component.test.ts` + component tests screener/heatmap xanh với payload chỉ có `adj_close`.
- **AC3**: grep inventory lại — **0 `PAYLOAD_KEY close`** trong các file thuộc §2 (KHÔNG tính non-goal). Lệnh grep kèm file:line trong evidence.
- **AC4**: giá không đổi — daily `adj_close` lấy đúng **trường SSOT `row.adj_close`** (helper `_adj_close_of` xử lý dict/model), **KHÔNG fallback `raw_close`** — dòng thiếu adj vẫn `None` và FE bỏ nến; **intraday `adj_close` lấy đúng `bar.close`** (chỉ đổi key, không đổi số). Test `test_intraday_key_rename_preserves_value` assert chênh 0 và `chartAdapter` nhánh intraday vẫn render được.
- **AC5**: staging deploy + probe tái tạo bằng `docker exec -i -e DJANGO_DEBUG=1 -w /app/src vninvest-core-api python manage.py shell` với: lấy 2 `DailyPrice` thật của AAH, gọi `_aggregate_daily_rows(rows, 'D')`, print `sorted(points[0].keys())` — assert có `adj_close`, **không có `close`**. (Không dùng HTTP vì endpoint cần tenant/PAT scope `market:read` — ghi rõ HTTP probe là CHƯA CHẠY nếu không có token.) Integrity full-scan không violation mới.

## 4. SCOPE / LIMIT / rollback

~15 file BE + 6 FE + test. Không migration, không data, không đổi flag. Rollback: revert code (deploy trước đó vẫn có key `close`). LIMIT 3 vòng audit; STOP nếu contract FE cũ phản đối không có rationale trung thực.
