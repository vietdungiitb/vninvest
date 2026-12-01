# FINDING — DNSE tape vs DailyPrice.volume mismatch (2026-11-30)

> Đọc từ staging DB, read-only, sau Wave 1 backfill (5 mã × 6 ngày, 2026-11-17..24).

## 1. Bằng chứng (query thật)
```sql
SELECT symbol, count(*) ticks, sum(volume) tick_vol,
  (SELECT volume FROM market_data_dailyprice WHERE symbol=... AND date=...) daily_vol,
  round(tick_vol::numeric / daily_vol, 4) ratio
FROM market_data_intraday_tick WHERE timestamp IN [2026-11-17,2026-11-18) GROUP BY symbol
```

| Symbol | ticks | tick_sum_volume | DailyPrice.volume | ratio |
|---|---|---|---|---|
| AAA | 319 | 369.000 | 346.300 | 1,0656 |
| ABW | 40 | 57.000 | 51.300 | 1,1111 |
| AVG | 50 | 23.900 | 22.500 | 1,0622 |
| ACB | 2.381 | 495.765 | 4.685.400 | **0,1058** |
| ANV | 580 | 42.110 | 411.000 | **0,1025** |
| BID | 6.995 | 535.083 | 5.244.000 | **0,1021** |
| FPT | 1.161 | 4.543.500 | 10.867.000 | 0,4180 |
| HPG | 788 | 3.131.600 | 12.663.000 | 0,2473 |
| VIC | 895 | 927.100 | 1.550.700 | 0,5979 |
| VNM | 865 | 1.448.300 | 2.636.400 | 0,5495 |

`dedup_key` distinct = count tuyệt đối ⇒ không tick nhân đôi (S3 `over_coverage_detected=false` đúng).

## 2. Phát hiện
- **DNSE tape completeness varies 0,1–1,11 theo symbol** — không phải do backfill thiếu (DNSE trả `get_all=True`).
- **DailyPrice.volume** (nguồn VCI/KBS, `price_source=vnbroker_legacy/vnbroker_fallback`) ≠ DNSE tape sum.
- Coverage metric `tick_shares / DailyPrice.volume` là **source-mismatched** ⇒ coverage thấp không phải vì thiếu dữ liệu, mà vì mẫu số đến từ provider khác.
- `over_coverage_detected=false` vẫn đúng vì không có tick nhân đôi.

## 3. Kết luận kỹ thuật
`full_tick` (≥0,80) **không đạt được** với công thức hiện tại, dù backfill đầy đủ DNSE tape. Backfill vẫn có giá trị (tăng tick để tính CVD/side), nhưng coverage metric cần xem lại.

## 4. Lựa chọn (cần Owner/chuyên gia chốt)
- (A) Đổi mẫu số = tổng volume DNSE tape (coverage luôn ≥1,0) — **sai về mặt ý nghĩa** (DailyPrice.volume là chuẩn thị trường).
- (B) Backfill DNSE tape + DailyPrice đồng thời từ **cùng provider** (DNSE) — nhưng DNSE không có daily history (`_DAILY_HISTORY_ALLOWED_SOURCES = ('VCI','KBS')`).
- (C) Giữ `partial_tick` là trạng thái thường trực cho mã có mismatch; chỉ coi `full_tick` khi ratio ≥ 0,80 — chấp nhận coverage thấp cho thị trường VN (không phải lỗi).
- (D) Tính coverage theo `min(tick_shares, daily_volume)` hoặc theo symbol-tier (thanh khoản).

## 5. Khuyến nghị
Chọn **(C)** làm mặc định + mở ticket riêng cho (D) nếu Owner muốn coverage cao hơn. **Không tự đổi công thức coverage trong phiên backfill** (D-10).

---
*Read-only probe · 2026-11-30 · không sửa runtime, không ghi DB.*
