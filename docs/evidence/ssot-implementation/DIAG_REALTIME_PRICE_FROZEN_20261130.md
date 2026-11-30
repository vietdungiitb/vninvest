# Tại sao giá TPB trên trang WORKSTATION không đổi theo realtime (2026-11-30)

**Yêu cầu**: người dùng thấy giá `12.150,00` giữ nguyên dù giá realtime đã đổi; ảnh chụp có banner "Bộ lọc theo phiên chọn: Thứ Hai, 30 tháng 11, 2026".

> **Đính chính 2026-11-30** sau review độc lập `REVIEW_REALTIME_PRICE_FROZEN_20261130.md`: 5 `file:line` ở bản đầu trỏ sai (FE realtime, header page, stale, daily fallback, cơ chế fallback), thứ tự ưu tiên bị đảo, và tiêu chí `fetched_at` là false-green. Root cause giữ nguyên; phần §3/§5/§6 đã sửa theo bằng chứng mới.

## 1. Kết luận ngắn

Không phải do banner lọc phiên, không phải do drop-close/payload `adj_close`. Giá header bị **đóng băng vì lớp realtime provider KBS đang mở circuit**, `fetch_price_board_snapshots_batch()` trả `{}` ⇒ `materialize_symbol_snapshot_from_vnbroker()` rơi về `DailyPrice` cuối ngày (giá daily, cập nhật 1 lần/ngày) rồi ghi vào `SymbolSnapshot` với `stale=False`.

## 2. Bằng chứng (đo thật trên staging)

| Kiểm chứng | Kết quả |
|---|---|
| Header UI | `StockDetailHeader.js:43` đọc `snapshot.current_price ?? snapshot.price ?? ...` |
| Nguồn snapshot BE | `stock_mgmt_native_views.py:572-642`: `_build_price_change_map`; `:621` `current_price = _to_float(snapshot.get('price'))` (KHÔNG phải `effective_close`); `:613` fallback `_to_float(latest_daily.get('close'))`; `:648` trả `stale` |
| DB TPB | `session_date=2026-11-30`, `price=12150.00`, `stale=f`, `source=vnbroker_native`, `fetched_at=02:17:16Z`. **`fetched_at` không dùng làm tín hiệu freshness** (materializer không ghi field; `auto_now` vẫn chạy khi dùng DailyPrice) — nghiệm thu bằng `stale`/`source` |
| Worker log | `materialize_symbol_snapshot (vnbroker): upserted 169 snapshots (inserted=0 updated=169 skipped_existing=47 **live=0**)` |
| Provider health | `kbs`: `circuit_state=open`, `consecutive_failures=6`; `vci`: `circuit_state=closed`, `consecutive_failures=0` |
| Cấu hình | `VnbrokerRuntimeConfig(id=1, data_source='KBS', is_active=True)`; `_normalize_supported_source:278-293` chọn config khi không có SOC `preferred_provider` |
| Adapter | `vnbroker_adapter.py:575-581`: nếu `is_circuit_open(normalized_source)` ⇒ log + **`return {}`** (không fallback VCI) |
| Lỗi gây circuit | worker log: `fetch_price_board_snapshots_batch failed: Invalid derivative or bond symbol. Symbol must be in format of VN30F1M, ...` (batch 1942 mã gồm mã phái sinh/trái phiếu) |
| Ghi stale sai | `vnbroker_materializer.py:270` `'stale': False` cứng kể cả khi dùng fallback DailyPrice (`live=0`); `_SNAPSHOT_COMPARE_FIELDS:29` đã có `stale` ⇒ bulk upsert sửa được row cũ |

## 3. Vì sao banner "Bộ lọc theo phiên" không phải nguyên nhân

- `StockSessionWitness.js:14-22` chỉ hiển thị `selectedSession`; realtime forward thực sự ở `useStockDetailPageModel.js:361-382` (`handleRealtimeSnapshot` + throttle 250ms) và `:384-396` (subscription `quotesBySymbol[symbol]`); **`416-421` là advisoryFallbackFlags, không phải realtime**. Luồng này không kiểm tra `selectedSession`.
- `packages/web/src/pages/StockDetailPage.tsx:385-394` truyền `snapshot` thẳng cho `StockDetailHeader` (**bản đầu ghi sai `:409-412`, là `WorkstationLayout`**).
- Banner là hệ quả của việc người dùng click vào nến/phiên, không khóa giá.

## 4. Tác động

- Mã có live price = 0 ⇒ header, `/realtime/ticker/`, `/realtime/tickers/`, danh sách chứng khoán đều dùng giá daily cũ trong khi `stale=False` ⇒ người dùng tưởng đang realtime.
- VCI khỏe nhưng không được dùng do thiếu fallback khi circuit KBS mở.
- Batch fetch 1942 mã chứa mã phái sinh làm provider failure lặp lại → circuit mở (6 lần).

## 5. Phương án đề xuất (chưa implement)

Thứ tự đã đảo theo bằng chứng A/B 1942 vs 1400 (xem review §1):

1. **S1 · P0 — lọc symbol (sửa gốc)**: lọc mã phái sinh/trái phiếu khỏi universe 1.942 **trước** `fetch_multiple` (universe builder + guard trong adapter). Không copy cơ chế từ `_resolve_daily_history_source` — hàm `:323-353` **chỉ đổi chuỗi source**, không thử provider thứ hai; `is_circuit_open()` còn có side effect `OPEN→HALF_OPEN` (`:201-204`).
2. **S2 · P0 — stale trung thực**: `stale = not bool(live)` tại `:270` (và `market_status` — xem §8 Q3). FE **không đổi**: badge đã có `StockDetailHeader.js:87` + i18n 2 locale.
3. **S3 · P1 — fallback provider (có điều kiện)**: chỉ sau S1, và chỉ ship sau probe VCI trên đúng universe đã lọc; cơ chế mới phải thiết kế + test riêng (candidate list, `_provider_available`, không gọi trùng provider, `record_provider_success/failure`, xử lý mọi circuit mở).
4. **S4 · P2 — tách ticket**: hot/warm/cold tier (`groups=[]`, `cold=no_symbols` dù `active_symbols=1942`).

## 6. Validation khi implement

- **S1**: fail-before với `['TPB','41B5G9000','CMWG2613','BAB122032']` — chỉ `TPB` tới provider; control dương tính: danh sách toàn mã hợp lệ không bị cắt.
- **S2**: `live=0` + có DailyPrice ⇒ `SymbolSnapshot.stale=True` và bulk upsert update được row cũ; control `live` có giá ⇒ `stale=False`. **Không dùng `fetched_at` làm gate**.
- **S3**: probe VCI trên đúng universe sau lọc (xem §8 Q1) mới được phép ship.
- FE không đổi; nếu thêm test regression badge thì assert `StockDetailHeader.js:87`.
- Staging: so sánh `price`/`stale`/`source` trước/sau 5 phút trong giờ giao dịch.

## 8. Trả lời 3 câu hỏi Owner (probe read-only 2026-11-30)

**Q1 — Probe VCI với đúng 1.942 mã có trả live thật không? (quyết định S3)**

- Không. Gọi trực tiếp `VCI.fetch_multiple` với đúng 1.942 symbol `GlobalSymbolRegistry(is_active=True)` ⇒ cùng lỗi `Invalid derivative or bond symbol ... Supported prefixes: VN30, VN100, GB05, GB10`, **0 kết quả**. Fallback VCI trên universe chưa lọc không cứu được giá và có thể mở circuit VCI (`record_provider_failure`).
- Sau lọc sơ bộ `^[A-Z]{3}$` (1.413 mã) ⇒ `VCI_FILTERED_RESULT 1412 of 1413` (probe trực tiếp thư viện, không đi qua adapter/health). ⇒ VCI **có triển vọng sau S1**, nhưng S3 vẫn **CHƯA XÁC MINH** qua adapter đầy đủ (`_provider_available`, `record_provider_success`, circuit state) — phải probe lại sau S1 mới được ship.

**Q2 — Có sửa luôn `fetch_realtime_price` per-symbol không?**

- Không đưa vào slice này. Probe trực tiếp VCI: `TPB rows 3`, `CMWG2613 rows 3`, `41B5G9000 rows 0`, `BAB122032 rows 0` — đường per-symbol không fail hàng loạt như log KBS; lỗi nằm ở symbol universe.
- Consumer: `useRealtimeFeedCore.js:6` dùng `getRealtimeTickers` (batch) → `RealtimeTickerListView:114-159` đọc `SymbolSnapshot` DB. `getRealtimeTicker` (`:7`) hiện không có local read (`docs/evidence/api02/map/fe.csv` ghi `<no local read>`). Cache `realtime:ticker:{symbol}` (`realtime_prefetch.py:569`) chỉ có **1 hit ghi**, không có reader trong repo.
- ⇒ Không nằm trên đường giá header. Tách ticket riêng (P2) để dọn universe/circuit cho prefetch.

**Q3 — `market_status='open'` ghi cứng lúc fallback DailyPrice có phải bịa dữ liệu, sửa trong S2 không?**

- Có. `vnbroker_materializer.py:285` (bản review ghi `:268`, đã dời dòng) luôn `'market_status': 'open'` kể cả `live=0`. Model có `MarketStatusChoices.CLOSED/PRE_OPEN/HALTED/...` (`market_serving/models.py:17-23`); `RealtimeTickerView:89` trả field này cho client. Ghi `open` khi dùng giá daily là bịa trạng thái phiên.
- Đưa vào **S2**: `market_status = MarketStatusChoices.OPEN if live else MarketStatusChoices.CLOSED` cùng lúc với `stale = not bool(live)`; control dương tính `live` có giá ⇒ `open`.

## 7. Phạm vi / trung thực

Đây là điều tra bằng log/DB/source thật. **Chưa đổi code**, chưa chạy fix, không báo PASS cho phương án đề xuất. Banner lọc phiên được loại trừ bằng trace code ở mục 3.
