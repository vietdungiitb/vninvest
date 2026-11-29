# Oracle đối chứng cho `vnbroker_legacy.close` (2026-11-29)

Mọi số liệu dưới đây đo trên staging VPS `14.225.255.47` (~07:19–07:35 UTC+7), trong lúc deploy bị chặn bởi migration `0016` (xem `STAGING_DEPLOY_BLOCKED_20261129.md`). Lệnh chạy qua `docker exec -i -e DJANGO_DEBUG=1 -w /app/src vninvest-core-api python manage.py shell < /tmp/<script>.py`.

## 1. Provider VCI trả giá adjusted, khớp dòng legacy

```python
fetch_daily_history('AST', start_date=date(2018,1,1), end_date=date(2018,1,15), source='VCI')
```

| Ngày | provider VCI close | `DailyPrice.close` (`vnbroker_legacy`) |
|---|---:|---:|
| 2018-01-04 | 27884.77 | 27884.77 |
| 2018-01-05 | 29795.39 | 29795.39 |
| 2018-01-08 | 31860.93 | 31860.93 |
| 2018-01-10 | 36456.76 | 36456.76 |
| 2018-01-15 | 33203.53 | 33203.53 |

Cùng nguồn VCI với mã **có anchor** TPB ngày 2022-01-04 trả `16723.81`, trong khi DB `close=42750` (raw CafeF), `adj_close=17940` — chứng tỏ `.history()` trả chuỗi **adjusted**, không phải raw.

## 2. Probe định lượng 10 mã × 3 ngày (seed 20261129)

```python
syms = random.Random(20261129).sample(legacy_null_symbols, 10)
# mỗi mã: ngày đầu / giữa / cuối; so _diff_ratio(close, provider_close) <= TOLERANCE
```

Kết quả: `picked=10 matched=30 ok=29 bad=1`. Mismatch duy nhất: `SMA 2010-10-19`, DB `5995.23` vs provider `5595.35`, ratio `0.0715` (>0.5%).

**Hệ quả**: tiền đề "close đã adjusted" đúng cho ~97% mẫu nhưng **không đúng tuyệt đối**. Không được apply đại trà; phải xác minh từng mã và loại mã trượt khỏi phạm vi backfill (giữ `adj_close=NULL`).

## 3. Oracle CafeF không dùng được cho cùng ngày

- `CafefDailyPrice` có 1806 mã; legacy có 907 mã; giao nhau 533 mã ở mức **symbol**.
- Nhưng với `ACB`, `AST`, `AAA`, … toàn bộ ngày có `CafefDailyPrice` trong DB đều thuộc `price_source='cafef'` (đã có `adj_close`), còn dòng `vnbroker_legacy` ở các ngày **không có** bản ghi CafeF tương ứng (`date_inter=0`).
- Vì vậy không thể lấy `CafefDailyPrice.close_adjusted` làm oracle **cùng symbol+ngày** cho nhóm legacy. Chọn provider VCI làm oracle độc lập; dùng CafeF chỉ làm **negative control** (raw ≠ adjusted) để chứng minh oracle phân biệt được hai basis.

## 4. Raw coverage cho 53 mã bị loại (đo sau apply, 2026-11-29)

```
DailyPrice(price_source='vnbroker_legacy', adj_close__isnull=True) → sample 2000 dòng / 53 mã
join CafefDailyPrice.close_raw theo (symbol, date)
→ có raw: 297 dòng; thiếu: 1703 dòng (~85%)
```

Hệ quả: `raw_close` từ CafeF **không đủ** làm fallback cho cohort 64.251 dòng còn lại — chỉ phủ ~15%. Đây là quyết định basis cần Owner, không phải lỗi kỹ thuật tự sửa được.

## 5. Reservation

Các probe ở mục 1–3 là trước apply; mục 4 là sau apply (Entry 703). Không tự ý đổi basis của 53 mã.
