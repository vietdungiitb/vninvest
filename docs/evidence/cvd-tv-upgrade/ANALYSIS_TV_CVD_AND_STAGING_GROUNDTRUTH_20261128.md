# Phân tích Định lượng CVD TradingView (3 file CSV) & Đối chiếu Ground-Truth Staging `vninvest`

- **Ngày lập:** 2026-11-28 · **Branch:** `docs/cvd-tv-analysis-plan` · **Base:** `origin/dev @ 012fa38f0`
- **Claim:** `cvd-tv-analysis-plan` (`docs/CLAIMS.md`, doc-only S0)
- **Phạm vi:** Phân tích 3 file CSV CVD xuất từ TradingView (`HOSE_DLY_VHM, 1D.csv`, `HOSE_DLY_VIC, 60.csv`, `HOSE_DLY_VIC, 1D.csv`) + đối chiếu trực tiếp với dữ liệu thật trên VPS Staging DB (`14.225.255.47`, `vninvest-core-db` đọc qua `vninvest-core-api`, read-only).

---

## 1. Giải phẫu 3 file CSV CVD TradingView (`HOSE_DLY_*`)

| File nguồn | Số bar | Khoảng thời gian (`+07:00`) | Độ phân giải intrabar | Chu kỳ reset CVD (`CVD before = 0`) | Kích thước |
|---|---:|---|---|---|---|
| `C:\Users\Pham Viet Dung\Downloads\HOSE_DLY_VHM, 1D.csv` | 300 | `2025-09-16 09:00` → `2026-11-27 09:00` | 30m (`9` intrabar/ngày ở 286/300 bar) | Theo tháng (`1M`, 14 lần) | 109.032 bytes |
| `C:\Users\Pham Viet Dung\Downloads\HOSE_DLY_VIC, 60.csv` | 1.255 | `2025-11-24 09:00` → `2026-11-27 14:00` | 1m (`45/60/30/60/31` intrabar theo khung 60m) | Theo ngày (`1D`, 251 lần) | — |
| `C:\Users\Pham Viet Dung\Downloads\HOSE_DLY_VIC, 1D.csv` | 328 | `2025-08-04 09:00` → `2026-11-27 09:00` | 30m (`9` intrabar/ngày ở 327/328 bar, 1 ngày `10`) | Theo tháng (`1M`, 15 lần) | — |

### Cấu trúc 65 cột (`col[0..64]`)
1. **`col[0..12]` — OHLC, Volume Profile & Signal Flags:** `time, open, high, low, close`, `Bearish Absorption + Confirm`, `Bullish Absorption + Confirm`, `Short Divergence`, `Long Divergence`, `SMA Trendfilter`, `VAH, VAL, POC`.
2. **`col[13..32]` — Volume Delta & CVD Core (PineCoders/TV)** *(khối `col[13..25]` — 13 cột dữ liệu chính — bị nhân đôi y hệt 0 sai khác ở `col[33..45]`; `col[26]`, `col[30]`, `col[37]`, `col[46]` là cột phân cách `═══`, `col[27..32]` là metadata visible bars/trend, và `col[47..50]` là bản sao `CVD (Open..Close)` để trống)*:
   - `Volume delta for the bar = Up volume + Dn volume` (trong đó `Dn volume <= 0`; 0 sai lệch trên 100% dòng).
   - `Total volume = Up volume - Dn volume` (0 sai lệch trên 100% dòng).
   - `CVD after this bar = CVD before this bar + Volume delta` (0 sai lệch trên 100% dòng).
   - Metadata chất lượng: `Max intrabar up/dn volume`, `Intrabars in this bar`, `Average intrabars`, `Chart bars covered`, `Chart bars`, `Total visible bars`.
3. **`col[51..54]` — CVD Candles:** `CVD (Open)`, `CVD (High`, `CVD (Low)`, `CVD (Close)`.
4. **`col[59..64]` — Secondary Delta & Divergence Oscillator:**
   - `col[59] Plot`: chỉ có giá trị khác 0 ở **49 phiên cuối** (`2026-09-21` → `2026-11-27`) trong `VHM_1D` (49 bar), `VIC_1D` (49 bar) và `VIC_60` (245 bar).
   - `col[62..64]`: `CVD Divergence Area`, `Bullish Divergence Spike`, `Bearish Divergence Spike`.

---

## 2. Năm phát hiện định lượng từ 3 file CSV

### 2.1. Sai lệch cực lớn giữa intrabar 1m vs 30m trên cùng 250 ngày trùng nhau (`VIC`)
TradingView dùng dữ liệu delayed OHLCV (`HOSE_DLY_*`), phân cực 100% volume mỗi intrabar theo chiều nến (`close >= open` vs `close < open`). Đối chiếu **250 ngày trùng nhau** (`2025-11-24` → `2026-11-27`) giữa tổng 5 bar `VIC, 60.csv` (intrabar 1m) và bar `VIC, 1D.csv` (intrabar 30m):

| Chỉ số đối chiếu (`VIC`, 250 ngày trùng nhau) | Kết quả đo được |
|---|---|
| Khớp `Total volume` hàng ngày (`sum(60m) == 1D`) | **250 / 250 ngày (max diff = 0 CP)** |
| Tỷ lệ **ngược dấu** `Volume delta` ngày (`1m` vs `30m`) | **64 / 250 ngày (25,6%)** (`186` cùng dấu = `74,4%`) |
| Tương quan Pearson `r` (Daily Delta `1m` vs `30m`) | **`r = 0,7590`** |
| Mean `\|Delta_1m\|` / Mean `\|Delta_30m\|` | `1.165.402 CP` / `1.670.559 CP` |
| Sai số tuyệt đối trung bình (`MAE` = `mean(\|Delta_1m - Delta_30m\|)`) | **`1.141.354 CP/ngày`** |
| Tổng tích lũy 250 ngày (`1m` vs `30m`) | `1m = +13.351.000 CP` vs `30m = +3.478.000 CP` (chênh `+9.873.000 CP`, lệch **~3,84×**) |
| Số tháng **ngược dấu CVD tháng** | **4 / 13 tháng** |

Bảng 4 tháng đảo chiều hoàn toàn giữa 1m và 30m:

| Tháng | Tổng Delta `1m` (CP) | Tổng Delta `30m` (CP) | Chênh lệch (`1m - 30m`) | Trạng thái |
|---|---:|---:|---:|---|
| `2025-11` | `-49.400` | `+2.785.800` | `-2.835.200` | **NGƯỢC DẤU** |
| `2025-12` | `-19.804.100` | `+865.900` | `-20.670.000` | **NGƯỢC DẤU** |
| `2026-02` | `+2.428.200` | `-3.314.400` | `+5.742.600` | **NGƯỢC DẤU** |
| `2026-10` | `+958.100` | `-702.500` | `+1.660.600` | **NGƯỢC DẤU** |

Một số phiên đơn lẻ có chênh lệch lớn nhất: `2025-12-26` (`1m = -10.326.300` vs `30m = -1.528.500`, lệch `8.797.800`), `2026-01-28` (`-5.219.700` vs `-146.700`, lệch `5.073.000`), `2026-08-05` (`+1.343.200` vs `-3.042.400`, **ngược dấu**, lệch `4.385.600`).

### 2.2. Đối chiếu 3 cấp độ phân giải trên 49 phiên cuối (`2026-09-21` → `2026-11-27`, `VIC`)
`col[59] Plot` có `sum(VIC_60) == VIC_1D` chính xác **49/49 ngày (max diff = `0,00`)**, chứng tỏ `col[59]` là nguồn intrabar siêu mịn (nhiều khả năng 1S/5S/tick bị TV cắt ~50 phiên gần nhất):

| Cấp độ phân giải | Mean `\|Delta\|` (CP/ngày) | Tổng 49 phiên (CP) | Tương quan với `col[59]` | Số ngày cùng dấu với `col[59]` |
|---|---:|---:|---:|---|
| `30m` intrabar (`VIC_1D col[13]`) | `898.796` | **`-6.340.800`** | `r = 0,7646` | `41 / 49` |
| `1m` intrabar (`VIC_60 col[13]`) | `545.114` | **`-2.555.400`** | `r = 0,9388` | `45 / 49` |
| Sub-1m (`col[59] Plot`) | `484.049` | **`+1.002.000`** | `1,0000` | `49 / 49` |

Intrabar càng thô thì độ lớn delta càng bị thổi phồng (`899k → 545k → 484k`) và tổng tích lũy 49 ngày từ `+1,00M` (sub-1m) đổi chiều sang `-2,56M` (1m) và `-6,34M` (30m).

### 2.3. Lỗi hình học OHLC trong `CVD Candles` (`col[51..54]`)
Kiểm tra trên 100% số bar xác nhận TV tính:
- `CVD (Open) = CVD before this bar` (0 sai lệch)
- `CVD (Close) = CVD after this bar` (0 sai lệch)
- `CVD (High) = CVD before + Max intrabar up volume` (0 sai lệch)
- `CVD (Low) = CVD before + Max intrabar dn volume` (0 sai lệch)

Vì lấy cực trị của **1 intrabar đơn lẻ** cộng vào `CVD_Open` thay vì `max`/`min` của chuỗi running CVD trong bar, nến CVD vi phạm điều kiện OHLC (`Low <= min(O,C) <= max(O,C) <= High`) trên tỷ lệ rất lớn:

| Tập dữ liệu | `CVD_High < max(O, C)` | `CVD_Low > min(O, C)` |
|---|---:|---:|
| `VHM_1D` (300 bar) | **93 / 300 (31,0%)** | **108 / 300 (36,0%)** |
| `VIC_60` (1.255 bar) | **474 / 1.255 (37,8%)** | **489 / 1.255 (39,0%)** |
| `VIC_1D` (328 bar) | **118 / 328 (36,0%)** | **97 / 328 (29,6%)** |

### 2.4. Lỗ hổng dữ liệu intrabar im lặng (`VHM_1D`) & Bias HOSE
- **Lỗ hổng im lặng:** `VHM_1D` có **4 ngày** giá OHLC biến động mạnh nhưng `Intrabars in this bar = 0`, `Total volume = 0`, `Volume delta = 0`: `2025-12-10` (O `53.500` → C `51.750`), `2025-12-11` (O `50.900` → C `50.550`), `2026-01-07` (O `75.000` → C `74.750`), `2026-01-08` (O `75.150` → C `69.550`). Ngoài ra 3 ngày kề cận chỉ có `5/9` intrabar: `2025-12-09`, `2025-12-12`, `2026-01-09`.
- **Bias khóa trần/sàn ±7% HOSE:** Bar bị gán **100% một chiều** (`Up=0` hoặc `Dn=0`): `VHM_1D` = `13` bar (`5` up / `8` dn), `VIC_60` = `17` bar (`12` up / `5` dn), `VIC_1D` = `7` bar (`4` up / `3` dn).
- **Tín hiệu phái sinh (`Absorption`, `Divergence`):**
  - `VHM_1D`: `Bullish Absorption + Confirm = 2`, `Long Divergence = 1`, `Bullish/Bearish Divergence Spike = 10 / 11`.
  - `VIC_60`: `Bearish/Bullish Absorption + Confirm = 10 / 2`, `Short/Long Divergence = 1 / 3`, `Spike = 47 / 39`.
  - `VIC_1D`: `Bearish/Bullish Absorption + Confirm = 2 / 3`, `Long Divergence = 1`, `Spike = 8 / 12`.

---

## 3. Ground-Truth VPS Staging DB (`14.225.255.47`, read-only 2026-11-28)

### 3.1. Tổng quan bảng dữ liệu thị trường (`vninvest-core-db`)
| Bảng | Số dòng | Số mã | Từ ngày | Đến ngày |
|---|---:|---:|---|---|
| `market_data_intraday_tick` | **5.405.992** | 1.377 | `2026-05-22` | `2026-11-27` |
| `market_data_intraday_bar` (`1m`) | **139.276** | 1.290 | `2026-05-22` | `2026-11-27` |
| `market_data_intraday_bar` (`1H`) | **12.990** | 1.290 | `2026-05-22` | `2026-11-27` |
| `market_data_dailyprice` | **4.608.523** | 1.900 | `2000-07-28` | `2026-11-27` |
| `signal_intelligence_whalealertcanonical` | **51.158** | 591 | `2026-05-22` | `2026-11-27` |
| `market_serving_sessionfacts` | **5.766** | 491 | `2026-05-22` | `2026-11-27` |
| `market_serving_sessionfactsbucket` | **88.620** | 491 | `2026-05-22` | `2026-11-27` |

### 3.2. Phân bố `side` và `price` trên 5.405.992 `IntradayTick` (`source = 'vnbroker_intraday'`)
- `SELL`: **2.708.423** (`50,10%`, `min_price = 3,40`, `max_price = 940.160,00`)
- `BUY`: **2.643.337** (`48,90%`, `min_price = 3,30`, `max_price = 940.000,00`)
- `UNKNOWN`: **54.232** (`1,00%`, `min_price = 10,00`, `max_price = 248.000,00`)
- Phân bố ngưỡng giá: **`5.350.591`** tick có `price >= 1.000` VND; **`55.401` tick (`1,02%`)** có `price < 1.000` (`min = 3,30`).
  - **Kết quả probe đối chiếu `DailyPrice.close` cho `55.401` tick `< 1.000`:** **`55.386` rows (`99,97%`)** là cổ phiếu penny thật (`ATA` 300–500, `PVR` 900–1.000) và chứng quyền (`CHPG*`, `CFPT*`, `CMBB*`, `CMSN*`, `CMWG*` giá 10–840) khớp `DailyPrice.close`; chỉ **`15` rows trên `5` mã** có `tick.price < 1.000` trong khi `DailyPrice.close >= 5.000` (dấu hiệu lỗi đơn vị nghìn đồng). Vì vậy tuyệt đối **không** nhân `1000×` mù theo ngưỡng `price < 1000` mà phải đối chiếu theo tỷ lệ với `DailyPrice.close`.

### 3.3. Phát hiện nghiêm trọng: Coverage thực tế của `IntradayTick` so với `DailyPrice.volume`
Đối chiếu `SUM(IntradayTick.volume)` với `DailyPrice.volume` cho `VHM` (29 phiên gần nhất `2026-10-15` → `2026-11-27`) và `VIC` (`2026-11-27`):

| Mã | Ngày | Số tick | Tổng KL `IntradayTick` | KL `DailyPrice` | **Coverage %** | `Delta (BUY-SELL)` (CP) | `UNKNOWN` vol (CP) |
|---|---|---:|---:|---:|---:|---:|---:|
| `VHM` | `2026-11-27` | 134 | `651.700` | `3.123.700` | **20,9%** | `-135.000` | `437.500` |
| `VHM` | `2026-11-26` | 198 | `1.067.200` | `4.964.200` | **21,5%** | `-191.100` | `674.100` |
| `VHM` | `2026-11-25` | 1.045 | `2.037.900` | `3.643.000` | **55,9%** | `-479.400` | `536.900` |
| `VHM` | `2026-11-23` | 170 | `544.600` | `4.026.000` | **13,5%** | `-13.500` | `414.100` |
| `VHM` | `2026-11-18` | 1.017 | `2.967.200` | `5.014.500` | **59,2%** | `+227.100` | `1.135.500` |
| `VHM` | `2026-10-21` | 205 | `767.700` | `13.847.400` | **5,5%** | `-273.400` | `218.700` |
| `VIC` | `2026-11-27` | 120 | `300.300` | `1.171.600` | **25,6%** | `+30.700` | `220.200` |

**Nhận xét:**
1. Trên toàn bộ 29 phiên đo được của `VHM`, `coverage` chỉ đạt **5,5% – 63,2%** (không đạt 100%, phản ánh `IntradayTick` hiện bị cắt trang hoặc mất tick trong phiên trước khi S1/S3/S4 backfill chạy).
2. Cột `Total volume` trong CSV TradingView (`VHM 2026-11-27 = 3.123.700`, `VHM 2026-11-26 = 4.964.200`, `VIC 2026-11-27 = 1.171.600`) khớp **chính xác 100%** với `DailyPrice.volume` trong `vninvest-core-db`.

---

## 4. Kết luận Khả năng Áp dụng vào `vninvest`

1. **Không nhập/dùng số liệu CVD TradingView (`HOSE_DLY`)**: trễ, vi phạm ToS, lỗ hổng im lặng (`VHM` 4 ngày = 0), và sai dấu 25,6% ở khung 1D (đảo chiều 4/13 tháng).
2. **Không dùng thuật toán 30m polarity proxy cho khung 1D**, và **không sao chép công thức `CVD High/Low` của TV** (vỡ chuẩn OHLC 31–39% số bar).
3. **Áp dụng mô hình sản phẩm & tính toán trên nguồn `IntradayTick.side` của `vninvest`**:
   - Dùng `SessionFactsBucket` làm kho rollup dài hạn (365 ngày) từ `IntradayTick` (trước khi tick hết retention 7 ngày).
   - Đo `coverage_ratio = tick_shares / DailyPrice.volume` thật thay vì gán cứng `1.0`.
   - Bổ sung `cvd_open / cvd_high / cvd_low / cvd_close` bằng **running cumulative delta nội bucket** (bảo toàn `low <= min(O,C) <= max(O,C) <= high`).
   - Hỗ trợ Anchor Reset (`none | 1D | 1W | 1M`) động từ `delta`, và bộ tính **Absorption + CVD Divergence** kết hợp biên độ giá thật `(H-L)/C`.

---

## 5. Lệnh tái tạo (Reproducibility)

### 5.1. Tái tạo số liệu 3 file CSV TV
```powershell
python -c "
import csv, math
from datetime import datetime, timezone, timedelta
from collections import defaultdict
VN_TZ = timezone(timedelta(hours=7))
def load(p):
    with open(p, 'r', encoding='utf-8-sig') as f:
        r = csv.reader(f); return next(r), list(r)
# Kiểm tra bất biến CVD OHLC và đối chiếu VIC 60m vs 1D
for k, p in [('VHM_1D', r'C:\Users\Pham Viet Dung\Downloads\HOSE_DLY_VHM, 1D.csv'), ('VIC_60', r'C:\Users\Pham Viet Dung\Downloads\HOSE_DLY_VIC, 60.csv'), ('VIC_1D', r'C:\Users\Pham Viet Dung\Downloads\HOSE_DLY_VIC, 1D.csv')]:
    h, rows = load(p)
    hlt = sum(1 for r in rows if float(r[52]) < max(float(r[51]), float(r[54])) - 1e-3)
    lgt = sum(1 for r in rows if float(r[53]) > min(float(r[51]), float(r[54])) + 1e-3)
    print(k, len(rows), 'H<max(O,C)=', hlt, 'L>min(O,C)=', lgt)
"
```

### 5.2. Tái tạo probe read-only trên VPS Staging (`14.225.255.47`)
```powershell
$py = @'
from django.db import connection
with connection.cursor() as cur:
    cur.execute("SELECT side, COUNT(*), MIN(price), MAX(price) FROM market_data_intraday_tick GROUP BY side ORDER BY COUNT(*) DESC")
    print(cur.fetchall())
'@
$py | ssh -o BatchMode=yes -i "$HOME/.ssh/id_ed25519" root@14.225.255.47 "docker exec -i vninvest-core-api python manage.py shell -v 0"
```
*(Ghi chú: Trong phiên 2026-11-28, container dùng `/app/manage.py` không có ở root nên đã chạy qua `python -` kèm `django.setup()` với kết quả `exit 0`.)*
