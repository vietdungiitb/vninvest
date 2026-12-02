# AUDIT — `adj_close` có bị điều chỉnh 2 lần? Bản đồ sai lệch & đường khôi phục

- **Ngày**: 2026-12-01 · **Loại**: audit + đo read-only, **docs-only** (không sửa source, không ghi DB, không deploy).
- **Người yêu cầu**: Owner — *"adj_close bị hiệu chỉnh 2 lần, backfill làm sai lệch, không biết sai ở đâu để khôi phục"*.
- **Môi trường đo**: staging VPS `14.225.255.47`, DB `vninvest_core` (container `vninvest-core-db`), API container `vninvest-core-api:cutover`.
- **Nguồn sự thật dùng để đối chiếu**: giá VCI/KBS trả về **hôm nay** qua `market_data.vnbroker_adapter.fetch_daily_history` (chính là nguồn đã điều chỉnh mà Owner mô tả).
- **Nguyên tắc**: mọi khẳng định kèm `file:line` hoặc số đo tái lập được; phần chưa đo ghi **CHƯA XÁC MINH**.

---

## 0. Kết luận ngược với giả thuyết ban đầu (đọc trước)

**`adj_close` KHÔNG bị điều chỉnh 2 lần.** Đo 6 mã × ~1.000 phiên (2023-01-01 → 2026-11-28), so trực tiếp với giá VCI:

| Mã | Cohort | n | `adj_close` / giá VCI (median) | Khớp ≤1% |
|---|---|---|---|---|
| VIC | `cafef\|anchor_provider` | 707 | **1.0000** | 707/707 |
| VIC | `vnbroker_legacy\|self_computed` | 223 | 1.0000 | 223/223 |
| TRA | `cafef\|self_computed` | 746 | 1.0000 | 746/746 |
| DC4 | `vnbroker_legacy\|vnbroker_legacy_relabel` | 709 | 1.0000 | 709/709 |
| TV2 | `vnbroker_legacy\|vnbroker_legacy_relabel` | 709 | 1.0000 | 709/709 |
| NO1 | `vnbroker_legacy\|vnbroker_legacy_relabel` | 708 | 1.0004 | 708/708 |
| **VAF** | **`vnbroker_fallback\|anchor_provider`** | 776 | **1.1037** | **53/776** |

⇒ Chỉ **một** cohort lệch provider: `vnbroker_fallback|anchor_provider` (1.423.281 dòng, 708 mã), lệch **+5% … +27%** (p10 1.0526 · p90 1.2718). Đây là **thiếu điều chỉnh** (anchor cũ), không phải điều chỉnh 2 lần.

**Nến sai vì lý do khác: trộn hai basis trong cùng một dòng.** `cafef|anchor_provider` có `adj_close` đúng nhưng O/H/L vẫn là giá raw:

```
VIC 2025-11-06   O 206.000  H 211.500  L 203.800  C 103.900   (-49,56% hiển thị)
CafeF cùng ngày  close_raw 207.800 → close_adjusted 103.900
⇒ C đúng, O/H/L là giá raw (gấp đôi basis adjusted)
```

---

## 1. Phạm vi & số đo tổng

| | |
|---|---|
| Tổng dòng `market_data_dailyprice` | **4.610.293** |
| Số mã | **1.900** |
| Dòng **trộn basis** (`adj_factor < 1`, O/H/L raw) | **519.978** |
| Dòng **không có `adj_close`** (không render được) | **86.404** |
| Dòng **lệch provider** (anchor cũ) | **1.423.281** |

### 1.1. Bản đồ theo cohort

| `price_source` | `adj_basis` | rows | symbols | d_min | d_max | factor<1 | adj NULL | Tình trạng |
|---|---|---|---|---|---|---|---|---|
| `vnbroker_fallback` | `anchor_provider` | 1.423.281 | 708 | 2005-01-08 | 2026-11-17 | 0 | 0 | **LỆCH +5…27%** (anchor cũ) |
| `vnbroker_fallback` | `self_computed` | 1.229.689 | 964 | 2002-05-02 | 2026-11-27 | 0 | 0 | ĐÚNG |
| `cafef` | `anchor_provider` | 594.190 | 286 | 2011-01-04 | 2025-12-31 | **519.978** | 0 | **`adj_close` đúng, O/H/L raw** |
| `vnbroker_legacy` | `self_computed` | 438.322 | 1.392 | 2000-07-28 | 2026-12-01 | 0 | 0 | ĐÚNG |
| `cafef` | `self_computed` | 424.569 | 408 | 2011-01-04 | 2025-12-31 | 0 | 0 | ĐÚNG |
| `vnbroker_legacy` | `vnbroker_legacy_relabel` | 369.997 | 331 | 2000-07-28 | 2026-11-26 | 0 | 0 | ĐÚNG; 72.200 dòng có `adj_factor=1` **sai metadata** |
| `vnbroker_legacy` | *(rỗng)* | 50.743 | 49 | 2005-03-01 | 2026-11-02 | 0 | **50.614** | **KHÔNG RENDER** |
| `unmapped_cafef` | `self_computed` | 43.262 | 219 | 2011-01-04 | 2025-12-31 | 0 | 0 | ĐÚNG |
| `unmapped_cafef` | *(rỗng)* | 36.240 | 255 | 2011-01-19 | 2025-11-28 | 0 | **35.790** | **KHÔNG RENDER** |

### 1.2. Quy mô thiệt hại trước 2026-01-01 (đúng mốc Owner nêu)

| Cohort | rows_pre2026 | trộn basis | không render |
|---|---|---|---|
| `vnbroker_fallback\|anchor_provider` | **1.417.563** | 0 | 0 |
| `vnbroker_fallback\|self_computed` | 1.093.616 | 0 | 0 |
| `cafef\|anchor_provider` | **594.190** | **519.978** | 0 |
| `cafef\|self_computed` | 424.569 | 0 | 0 |
| `vnbroker_legacy\|relabel` | 368.555 | 0 | 0 |
| `vnbroker_legacy\|self_computed` | 296.211 | 0 | 0 |
| `vnbroker_legacy` *(rỗng)* | 50.225 | 0 | **50.096** |
| `unmapped_cafef\|self_computed` | 43.262 | 0 | 0 |
| `unmapped_cafef` *(rỗng)* | 36.240 | 0 | **35.790** |

Tổng dòng cần can thiệp (không trùng nhau): **519.978** (trộn basis) + **1.417.563** (anchor cũ) + **86.404** (thiếu adj) ≈ **2,02 triệu / 4,61 triệu dòng**.

---

## 2. Root cause — trộn basis ở tầng đọc

### 2.1. Nhánh 1D lấy O/H/L raw, C adjusted

`packages/core/backend/src/market_data/stock_mgmt_native_views.py` (`origin/dev`), `_aggregate_daily_rows` tại **:1043**:

```python
if timeframe == 'D':
    return [
        _serialize_price_point(
            datetime.combine(row.date, time.min), row.open, row.high, row.low,   # :1046 raw
            _display_adj_close(row), row.volume,                                  # :1047 adjusted
            adj_close=_display_adj_close(row),
```

Không hề gọi `effective_ohlc` ⇒ O/H/L giữ nguyên basis raw trong khi close ở basis adjusted.

### 2.2. Nhánh W/M làm ĐÚNG — cùng file, khác helper

`_aggregate_daily_to_ohlcv_bars` tại **:4338**:

```python
eff = effective_ohlc(row, enabled=adjusted)   # :4355 — scale O/H/L theo adj_factor
o, h, l, _ = (_to_float(v) for v in eff)
c = _to_float(adj)
```

⇒ 1W/1M đúng, **1D sai**. Đây là lỗi nội bộ file, không phải lỗi dữ liệu.

### 2.3. Hệ quả: hai tầng cùng scale

`packages/web/src/adapters/chartAdapter.js` (`origin/dev`) — `mapToBar` nhân O/H/L với `factor` khi có `adj_factor`. Nếu BE sửa :1046 mà FE vẫn scale ⇒ **scale 2 lần** ở chiều ngược lại. Phải chọn **một chủ sở hữu duy nhất**, và theo mô hình Owner chốt thì chủ sở hữu là **lúc ghi**, không phải lúc đọc.

### 2.4. Vì sao `vnbroker_fallback|anchor_provider` lệch

Cohort này neo vào vintage CafeF (`anchor_provider`), trong khi dữ liệu CafeF staging **dừng 2025-12-31** và VCI đã áp thêm sự kiện 2026. Đo VAF: `adj_close` cao hơn VCI 10,4% (p50), tăng dần về quá khứ (p90 27,2%). Cùng một hệ số áp cho cả O/H/L ⇒ nội bộ nhất quán nhưng **basis cũ**, không phải double-adjust.

### 2.5. `adj_factor` là metadata không đáng tin

- 72.200 dòng `vnbroker_legacy|vnbroker_legacy_relabel` có `adj_factor = 1.0` nhưng `adj_close ≠ raw_close` (TV2 2025-11-06: `raw 35.300`, `adj 34.323`, implied 0,9723).
- 14.722 dòng `vnbroker_fallback|anchor_provider` tương tự.
- **Đã kiểm chứng**: `adj_close` của các dòng này khớp provider và khớp CafeF ⇒ **giá trị đúng, factor sai**. Bất kỳ consumer nào scale theo `adj_factor` sẽ ra sai.

---

## 3. Công thức khôi phục — đã kiểm chứng với provider

Kiểm chứng bằng cách so `O` sau khi sửa với `open` của VCI cùng ngày (2023-01-01 → 2026-11-28):

| Cohort | Công thức | Sai số p50 | Sai số p90 | Khớp ≤0,1% |
|---|---|---|---|---|
| `cafef`, `adj_factor < 1` | `O/H/L ×= adj_factor` | 0.0 | 0.000229 | **967/969** (VIC) |
| `vnbroker_fallback\|anchor_provider` | `O/H/L/C ×= provider_close / adj_close` (theo từng dòng) | 0.0 | 0.0 | **913/915** (VAF) |
| `cafef\|self_computed`, `vnbroker_legacy|*` | không sửa | 0.0 | ~1e-4 | 971/971 |
| `vnbroker_legacy` *(rỗng)*, `unmapped_cafef` *(rỗng)* | cần nguồn bổ sung `adj_close` | — | — | CHƯA CHẠY |

⇒ Khôi phục **chính xác đến làm tròn giá**, không phải ước lượng. Đây là câu trả lời cho "không biết sai ở đâu": sai ở **hai cohort xác định**, với **công thức xác định**, đo được từng dòng.

---

## 4. Mô hình đích Owner chốt (đơn giản hoá)

Một dòng / một mã / một ngày. Chỉ hai khái niệm giá:

| Cột | Nguồn | Vai trò |
|---|---|---|
| `adj_close` | **VCI/KBS** (đã điều chỉnh) | **SSOT** cho mọi hàm OpenAPI |
| `raw_close` | **CafeF** (`close_raw`) | tham chiếu, không hiển thị |
| `open/high/low` | **VCI/KBS**, cùng vintage với `adj_close` | vẽ nến |

Hệ quả: `adj_factor`, `adj_basis`, `adj_version` **rời khỏi đường hiển thị**. `price_source` chỉ còn giá trị audit. Không tầng nào được scale khi đọc ⇒ lỗi trộn basis trở thành **không thể tái diễn** về mặt cấu trúc.

### Ràng buộc kỹ thuật phải biết trước

`fetch_daily_history` gửi `{'timeFrame': 'ONE_DAY', 'to': <epoch>, 'countBack': 1021}`
(bằng chứng: log payload của `vnbroker.core.utils.client` khi probe) ⇒ **luôn trả tối đa 1.021 phiên gần nhất, bỏ qua `start_date`**. Muốn lấy lịch sử sâu (2000–2022) phải **phân trang bằng `end_date` lùi dần**, không gọi một lần.

---

## 5. Đề xuất thứ tự sửa

| # | Slice | Nội dung | Dòng ảnh hưởng | Ưu tiên |
|---|---|---|---|---|
| S0 | Dừng sai ngay | Nhánh 1D dùng `effective_ohlc` (hoặc bỏ scale ở FE) — **chọn 1 chủ sở hữu** | 519.978 | **P0** |
| S1 | Sửa nến lịch sử | `O/H/L ×= adj_factor` cho `cafef` factor<1; backup + verify | 519.978 | **P0** |
| S2 | Re-anchor | `vnbroker_fallback\|anchor_provider` ← provider theo từng dòng; fetch phân trang | 1.423.281 | **P0** |
| S3 | Lấp thiếu | 86.404 dòng `adj_close IS NULL` (77 mã cohort rỗng) | 86.404 | P1 |
| S4 | Đơn giản hoá schema | Bỏ `adj_factor`/`adj_basis`/`adj_version` khỏi payload & display; gộp `price_source` | toàn bộ | P1 |
| S5 | Chốt chặn | Test: mọi bar trả ra phải thoả `low ≤ open,close ≤ high` **và** `|adj_close/raw_close - 1|` khớp factor khi factor tồn tại | — | P0 |

### Test phải có (fail-before → pass-after)

1. **Bất biến nến**: `low ≤ min(open, close)` và `max(open, close) ≤ high` cho mọi bar 1D — hiện VIC 2025-11-06 **fail** (C 103.900 < L 203.800).
2. **Bất biến basis**: nếu `adj_factor < 1` thì `open × adj_factor` phải nằm trong `[low_adj, high_adj]`.
3. **Parity provider**: sample 20 mã × 250 phiên, `|adj_close / provider_close − 1| ≤ 0.1%`.
4. **Không double-scale**: payload 1D và 1W của cùng mã phải cho cùng mức giá tại cùng ngày.

---

## 6. Điều chưa xác minh

- **CHƯA XÁC MINH**: bundle frontend đang chạy trên staging có chứa fix scale của `chartAdapter.js` (`a6db4361f`, Entry 732) hay không — container `vninvest-frontend` không tìm thấy thư mục assets (`find / -maxdepth 4 -name index.html` chỉ ra `./root`, `./run`).
- **CHƯA CHẠY**: công thức S3 cho 2 cohort `adj_close IS NULL` (cần chọn nguồn: VCI phân trang, hoặc giữ NULL và ẩn nến).
- **CHƯA CHẠY**: ảnh hưởng của S4 lên các consumer đọc `adj_factor` (`pricing.effective_ohlc`, `chartAdapter`, `_aggregate_daily_to_ohlcv_bars`, test M5).
- **CHƯA XÁC MINH**: `CafefDailyPrice` staging dừng `2025-12-31` — không dùng được làm chuẩn cho bất kỳ sự kiện 2026 nào.

## 7. Bước tiếp theo

1. Owner chốt **chủ sở hữu scale duy nhất** (đề xuất: lúc ghi; đọc không scale).
2. Mở worktree từ `origin/dev` (cây chính đang bẩn ở `feat/broker-config-r1`, không dùng).
3. Claim `price-adj-simplify` trong `docs/CLAIMS.md`.
4. Làm S0 + S5 trước (chặn tái diễn), rồi S1 (backup + verify), rồi S2 theo từng batch 5.000 dòng như `anchor_a_relabel`.
5. Cập nhật `docs/CODE_CHANGE_AUDIT_LEDGER.md` khi merge (hiện ledger đang có sửa đổi chưa commit của agent khác — không chạm để tránh trộn hunk).

## 8. Phản biện độc lập kế hoạch (2026-12-01, read-only)

Auditor: `general` subagent, CHỈ ĐỌC, base `13c7b389d`. **Verdict: NEED_REVISION.**

### 5 finding nghiêm trọng nhất

| # | File:line | Thực tế | Tác động | Sửa |
|---|---|---|---|---|
| F1 | `stock_mgmt_native_views.py:1002-1017` (`_display_adj_close`) | S3 chỉ lấp `adj_close`, không sửa O/H/L ⇒ sinh cohort trộn-basis mới; guard `vnbroker_legacy and not basis` ⇒ dòng lấp xong vẫn không render | AC S3 xanh nhưng dữ liệu tệ hơn | S3 đổi sang re-anchor O/H/L/C như S2 |
| F2 | `:4321-4335` (`_ohlcv_bar_from_daily`), `:1711-1720` (technicals bulk), `:4288-4318` (`_bars_adjustment_metadata`), `:405` (cache v3) | S0.1 bỏ sót 2/4 đường O/H/L; S4 làm `price_basis` của `/bars/` sai toàn cục; cache 300s giữ số cũ | 2 API công khai vẫn sai basis; dashboard `range_position_pct` sai | Thêm 2 dòng vào S0.1; S4 sửa metadata sang tín hiệu `adj_close is not None`; bump cache → v4 |
| F3 | `cafef/integrity.py:99,132-134`; `check_price_integrity.py:37-40`; `data_ingest/tasks.py:3594-3596` | `factor_close_mismatch` cho `cafef`: sau S1, `adj_factor=1` nhưng `adj_close/raw_close=0.5` ⇒ **519.978 violation mới** | Gate integrity đỏ; agent sau "sửa" bằng trả factor về 0.5 ⇒ tái nhiễm | Thêm slice S1.5 định nghĩa lại `factor_close_mismatch` khi `adj_factor=1` (materialized); baseline + no-increase |
| F4 | `stock_mgmt_native_views.py:1068-1094` (W/M trộn); `audit §2.2` | Audit sai: `/chart/` W/M/1Y **cũng** trộn basis (không chỉ 1D); `_aggregate_daily_to_ohlcv_bars` không có nhánh D ⇒ bucket theo tháng | AC S5 #4 không thể pass | Sửa audit §2.2; đổi test #4 thành W/W |
| F5 | `vnbroker_adapter.py:797-802`; `vci/quote.py:222-256`; `kbs/quote.py:425-438,530-531` | Khẳng định "`fetch_daily_history` bỏ qua `start_date`" **SAI**: VCI tính `countBack = len(bdate_range(start,end))+1`; KBS gửi `sdate`/`edate` | S2 nếu chỉ truyền `end_date` ⇒ `days=365` default ⇒ cắt cụt lịch sử 2000-2022 | Bỏ câu đó; bắt buộc truyền cả `start_date`+`end_date`; thêm AC probe |

### Finding phụ (P2)

- `PLAN` AC S1 `|open*factor_old/provider_open − 1| ≤ 0.001` là double-apply (open đã scaled) → sửa thành `open_after/provider_open`.
- AC S1 `count(cafef AND adj_factor<>1)` không đếm dòng `adj_factor IS NULL` (SQL NULL) → dùng `IS DISTINCT FROM 1`.
- AC S1 thiếu `EXPECTED_ROWS = 519978` và guard identity (backup vs target id-set).
- AC S1 không có bất biến sau apply: `low <= adj_close <= high` cho 100% dòng.
- AC S4 "payload daily không còn adj_factor/raw_close" không định nghĩa endpoint → phải liệt kê `/chart/`, `/bars/`, `/market-data/daily-prices/`.
- AC S4 "grep = 0" phải ghi phạm vi: `packages/web/src/adapters/chartAdapter.js`.
- AC S5 #2 (provider row not rescaled) không fail-before được — vi phạm quy tắc "mỗi AC có test fail-before" ở `PLAN:5`.
- AC S5 #5 không chỉ đích danh hàm (chỉ `_aggregate_daily_to_ohlcv_bars` loại `unmapped_cafef`, `_aggregate_daily_rows` D đang render).
- Durability: `cafef/persist.py:26-27,38` và `data_ingest/tasks.py:3604,3644` vẫn ghi `adj_factor = adj_close/close_raw` + O/H/L raw ⇒ chạy lại pipeline **hoàn nguyên S1**. Cần guard "refuse to overwrite rows có adj_factor=1".
- `PLAN:5` cite `L-M02` sai chủ đề (L-M02 = "Tên branch phải là feat/<tên-agent>"). Các ID khác đúng.
- `PLAN:44` "bỏ nhánh unmapped_cafef" — thực tế nhánh nằm ở `pricing.py:94-95`, không trong `_aggregate_daily_to_ohlcv_bars`.

### Những gì auditor không kiểm tra được (đã ghi rõ)

1. Toàn bộ số liệu DB (không kết nối DB, read-only mandate).
2. Kích thước cohort `adj_factor IS NULL` — chưa ai đo. **Blocker cho spec `_display_ohlc`**.
3. Giá trị `PRICE_ADJUSTED_DISPLAY` thật trên staging (tài liệu mâu thuẫn).
4. Bundle FE đang chạy trên staging có chứa `a6db4361f` hay không.
5. Hành vi provider thật (chỉ đọc source `vnbroker 3.11.0`, không gọi API).
6. Không chạy test nào (BE/FE/gate) — mọi "test sẽ fail" là suy ra từ đọc assertion.

### Kết luận

3 thay đổi bắt buộc trước khi duyệt: (1) S3 đổi từ "fill" sang "re-anchor"; (2) S0.1 thêm 2 đường + S4 thêm metadata/cache; (3) thêm slice định nghĩa lại `adj_factor` cho `cafef` (S1.5). Và sửa 2 khẳng định sai: "W/M đúng" (audit §2.2) và "`fetch_daily_history` bỏ qua `start_date`" (audit §4 + PLAN:71).

> Ghi chú tuân thủ `documentation-evidence-rule`: báo cáo này đã được append vào file này (không chỉ trong chat) theo yêu cầu auditor.
