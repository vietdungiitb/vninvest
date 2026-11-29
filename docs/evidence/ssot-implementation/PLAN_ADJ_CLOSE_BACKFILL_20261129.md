# Kế hoạch backfill `adj_close` cho dòng `vnbroker_legacy` — Rev.3 (2026-11-29)

**Lessons áp dụng: [L-001, L-002, L-007, L-V01, L-V02, L-V03, L-V04]** · Audit v1: `NEED_REVISION` (4 objection, XEM phần §6).

## 1. Baseline đo bằng lệnh thật

```sql
select price_source, count(*), count(adj_close) from market_data_dailyprice group by 1 order by 2 desc;
```

| price_source | tổng | có adj_close | thiếu adj_close |
|---|---:|---:|---:|
| `vnbroker_fallback` | 2.652.970 | 2.652.970 | 0 |
| `cafef` | 1.018.759 | 1.018.759 | 0 |
| `vnbroker_legacy` | 857.292 | 5.137 | **852.155** |
| `unmapped_cafef` | 79.502 | 2.238 | 77.264 |

Chỉ xử lý `vnbroker_legacy AND adj_close IS NULL`. `unmapped_cafef` là raw CafeF — **giữ NULL** (Owner bác rename raw→adjusted, Entry 688).

## 2. Oracle & phản chứng (đóng objection 1 & 3)

Bằng chứng có lệnh/artifact/timestamp tại `LEGACY_ADJUSTED_ORACLE_20261129.md`:
- VCI `.history()` trả chuỗi adjusted (TPB 2022-01-04: provider `16723.81` vs DB raw `42750` / adj `17940`).
- AST 2018: provider khớp `close` legacy từng số.
- Probe seed `20261129`: 10 mã × 3 ngày → `matched=30 ok=29 bad=1` (`SMA 2010-10-19` lệch 7,15%). ⇒ **không apply đại trà**.
- Oracle `CafefDailyPrice.close_adjusted` **không dùng được cùng ngày** (`date_inter=0` cho ACB/AST/…); dùng làm **negative control** (raw≠adjusted) thay vì oracle chính.

** Định nghĩa (thống nhất, không tự mâu thuẫn)**:
- "**ngày trượt**" = provider không trả đúng ngày đó (error/timeout/empty) **hoặc** `_diff_ratio(close, provider_close) > TOLERANCE`.
- "**mã trượt**" = mã có **≥1 ngày trượt** trong các ngày được kiểm. Mã trượt bị **loại khỏi phạm vi backfill**, giữ `adj_close=NULL`, ghi `skipped_symbols`.
- Ngưỡng halt: `matched_ratio = matched_rows / sampled_rows < 0,90` **hoặc** `skipped_symbols / checked_symbols > 0,10`. Không halt chỉ vì có 1 mã trượt.

**Thuật toán xác minh** (dùng chung `TOLERANCE` / `_diff_ratio` từ `cafef/integrity.py`, không tự định nghĩa ngưỡng):
- `--verify-sample`: seed `20261129`, **10 mã × 3 ngày = 30 ngày** (đầu/giữa/cuối). Với artifact hiện tại: `matched=30/30 ngày=100%` (provider trả giá), `within_tolerance=29/30=96,7%`, `skipped=1/10 mã=10%` ⇒ **PASS** (ngưỡng halt là `matched<90%` hoặc `skipped>10%`), SMA bị loại.
- Trước `--apply`: xác minh **mỗi mã** legacy bằng 1 ngày đại diện; mã trượt ⇒ loại; nếu >10% mã trượt ⇒ halt, 0 UPDATE.
- **Control dương tính/tiêu cực**: với 1 ngày có cả `close_raw` và `close_adjusted` của CafeF, assert `_diff_ratio(raw, adjusted) > TOLERANCE` (oracle phân biệt được raw/adjusted); nếu control sai ⇒ halt.

## 3. Tương thích integrity (đóng objection 2)

`cafef/integrity.py:106-107` mark `residual_adjusted_legacy` cho mọi dòng legacy có adj; `:103-104,122-124` mark `mixed_basis_symbol`. Sau backfill gate sẽ đỏ. Sửa trong slice này:
- Thêm `adj_basis` vào `PRICE_AUDIT_VALUE_FIELDS` (`pricing.py:29-31`) để collector đọc được.
- Miễn `residual_adjusted_legacy` và `foreign_adjusted` khi **đúng** `adj_basis='vnbroker_legacy_relabel'`; mọi basis khác vẫn bị mark. Thêm unit test dương tính (basis khác vẫn vi phạm) + âm tính (basis mới không vi phạm).
- `adj_factor=1` và `adj_close=close=base_close` ⇒ `factor_close_mismatch` không phát sinh.
- **Gate integrity phải quét TOÀN BỘ dòng**, KHÔNG dùng `--since 2026-01-01` (sẽ bỏ sót toàn bộ dòng 2010–2025 vừa ghi). Trước apply chạy baseline `check_price_integrity --json` (full scan) và lưu counts; sau apply chạy lại lệnh **y hệt** và assert **mọi count không tăng** so với baseline. Baseline đo 2026-11-29: `ok=false` (có sẵn `factor_close_mismatch=10406`, `residual_adjusted_legacy=5137`, `unmapped_with_adjustment=2238`, `mixed_basis_symbol=109`) — vì thế **không được kỳ vọng `ok=true`**; tiêu chí là không phát sinh violation mới. `adj_close_null` hiện luôn 0 dù có ~929k dòng NULL (code chưa mark) — ghi reservation, không dùng làm gate.

## 4. Backup / apply / rollback (đóng objection 4)

- Bảng `market_data_adjclose_legacy_backup_20261129`: `CREATE TABLE AS SELECT id, close, adj_close, adj_factor, is_adjusted, adj_as_of, adj_version, adj_basis FROM market_data_dailyprice WHERE price_source='vnbroker_legacy' AND adj_close IS NULL`.
- `--backup`: từ chối nếu bảng đã tồn tại; ghi `row_count` + checksum `sum(id)` + `sum(close)`. Expected baseline `852.155`; nếu mã bị loại bởi verifier, expected = tổng dòng của mã còn lại — được in ra và dùng làm giá trị chặn.
- `--apply`: từ chối nếu backup thiếu, checksum lệch, hoặc vẫn còn dòng legacy `adj_close IS NOT NULL` (guard chạy lại kiểu `anchor_a_relabel.py:97-101`). Ghi `adj_close=close, adj_factor=1, is_adjusted=True, adj_as_of=now, adj_version=F+1, adj_basis='vnbroker_legacy_relabel'`; **giữ nguyên `close` và `price_source`**.
- `--rollback-sql`: `UPDATE … SET 6 field FROM backup WHERE d.id=b.id`.

## 5. AC

- **AC1**: `--dry-run` mặc định, 0 UPDATE; in `would_update` + `skipped_symbols`.
- **AC2**: backup/count/checksum sai ⇒ `CommandError`, 0 UPDATE.
- **AC3**: ngày trượt ⇒ mã đó bị loại; `matched_ratio<90%` hoặc `skipped_ratio>10%` ⇒ halt, 0 UPDATE. Một mã trượt trong 10 (đúng 10%, không `>10%`) chỉ loại mã đó, không halt.
- **AC4**: apply xong chỉ các mã đạt: `adj_close=close`; `unmapped_cafef` và `close` không đổi.
- **AC5**: verify có **oracle độc lập** — sampled applied rows khớp provider + control CafeF raw≠adjusted; so `effective_close` trước/sau chỉ là sanity (không phải bằng chứng chính, vì phép gán tự sinh ra chênh 0).
- **AC6**: integrity gate **full scan không `--since`** sau apply: mọi `counts.*` không tăng so với baseline (baseline `ok=false`, không kỳ vọng chuyển sang true).
- **AC7**: TDD fail-before; gate; B8 AGREE; staging deploy xong (`0016` phải xong) mới backup/apply.

## 6. Objection v1 đã đóng

| # | Objection | Cách đóng |
|---|---|---|
| 1 | AC5 xanh giả | §2 oracle provider + control CafeF; AC5 tách bằng chứng chính vs sanity |
| 2 | integrity đỏ sau apply | §3 miễn basis mới + test dương/âm + gate sau apply |
| 3 | tiền đề 1 mã, AC3 không fail-closed | §2 probe 10×3 có artifact + verify từng mã + dùng `TOLERANCE`/`_diff_ratio` |
| 4 | backup thiếu count/checksum/guard | §4 checksum + refuse overwrite/re-run + schema tường minh |

## 7. SCOPE / LIMIT

1 command mới + test + `pricing.py`/`integrity.py` + evidence/ledger. Không migration, không FE, không đổi flag, không xoá cột `close`. LIMIT 3 vòng; STOP nếu provider control hỏng hoặc integrity vẫn đỏ.

**Deploy staging vẫn bị chặn bởi migration `0016` của agent khác** — mọi lệnh apply chỉ chạy sau khi retry deploy + `--verify` thành công.
