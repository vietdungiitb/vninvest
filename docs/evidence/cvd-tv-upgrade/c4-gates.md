# BẰNG CHỨNG CỔNG C4 — FE Dual-Mode CVD, Anchor & Trust Badge

- **Ngày:** 2026-11-29 · **Branch:** `feat/c4-fe-wiring` · **Base:** `origin/dev @ d5d924591`
- **Claim:** `c4-fe-wiring` (`2f7e78b72`, trước code) · **Q-C4:** giữ `enableCVD=false` mặc định.

## 1. Thay đổi

| File | Nội dung |
|---|---|
| `adapters/core/market.js` | `getSessionFactsCvd` đã nhận params generic → forward `metric`, `anchor`, `period` (giữ trailing slash F-07) |
| `utils/VNInvestSignalAdapter.js` | `mapToCvdSeries` forward 13 field: `delta`, `buy_shares`, `sell_shares`, `cvd_open/high/low/close`, `cvd_ohlc_exact`, `cvd_source`, `coverage_ratio`, `trade_count`, `absorption_signal`, `divergence_signal` |
| `utils/cvdTrustBadge.js` (mới) | `formatCvdTrustBadge`/`cvdTrustLevel` — hiển thị `% coverage` thật, không claim 100% giả |
| `features/stock-detail/hooks/useStockDetailPageModel.js` | state `cvdMetric='whale'`, `cvdAnchor='none'`, `marketCvdDaily`; fetch `window=1D&period&metric=market&anchor` khi metric=market |
| `pages/StockDetailPage.tsx` | `1D`+market dùng `marketCvdDaily.cvd_series`, **không để darkMoneyData ghi đè**; `1W`+market giữ Whale CVD + nhãn minh bạch; trust badge i18n |
| `components/VNStockChartPanel.js` | render badge `role=status` + select đổi metric/anchor |
| i18n `vi/en/stockDetail.js` | 6 key CVD mới |

## 2. Fail-before / pass-after

| Lần | Kết quả |
|---|---|
| Fail-before | import `cvdTrustBadge.js` không tồn tại + `mapToCvdSeries` thiếu field + adapter test sai URL → `FAILED` |
| Pass-after (bản cuối) | Vitest **5/5 OK** (`cvd-dual-mode.component.test.js`): field preserved, URL `?window=1D&period=3M&metric=market&anchor=1M`, badge `21%`/`95%`/`500M`, không có `100%` giả |

## 2b. Sửa theo re-audit v1 (`C4_REAUDIT.md`, `NEED_REVISION`)

| ID | Mức | Fix |
|---|---|---|
| F1 | P1 | Hook bỏ fetch Market CVD khi `activeTimeframe ∈ {w,1w}`; `resolveChartOrderFlowData` ép `1W+market` về `whale_weekly`; badge đúng nhãn Whale. |
| F2 | P2 | `formatCvdTrustBadge` nhận `t` từ i18n (không hardcode trong `src/utils`); production `StockDetailPage` dùng util thay inline. |
| F3 | P2 | Thêm helper thuần `cvdChartData.js` + 2 test: `1D+market` dùng series Market (0.21), `1W+market` dùng series Whale. |

## 3. Gate

| Gate | Kết quả |
|---|---|
| `npx vitest run <file>` | 5/5 OK |
| `node scripts/pre-push-gate.mjs` | **36 PASS / 0 SKIP / 0 FAIL** (gồm tsc 0 lỗi, i18n hardcoded PASS) |
| `check-i18n-hardcoded-scope --all` | PASS (305 / baseline 309 — giảm 4 vi phạm) |
| `check-multi-agent` | 0 lỗi |

## 4. `CHƯA CHẠY` / reservation

- Deploy staging + E2E browser thực trên 4 CSV TV — Q8.
- Widget `vninvestcharts-widget` tự render CVD candle từ `externalCvdSeries` — không sửa repo widget trong slice này.
- Khung `1h` dùng raw IntradayBar (Entry 705) — đã ghi ở C3.
