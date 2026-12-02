# KẾ HOẠCH — Đơn giản hoá giá: `adj_close` ← VCI/KBS, `raw_close` ← CafeF (S0 → S5)

- **Ngày**: 2026-12-01 · **Branch**: `feat/price-adj-simplify` (worktree `D:/Mujoco Projects/wt/price-adj-simplify`, base `origin/dev` @ `13c7b389d`).
- **Bằng chứng**: `docs/AUDIT_ADJ_CLOSE_SIMPLIFY_20261201.md` (số đo staging + công thức khôi phục đã kiểm chứng với provider).
- **Lessons áp dụng**: `[L-001, L-002, L-003, L-007, L-V01, L-V02, L-V03, L-V04, L-M02]` — không commit file shared (không đụng `package.json`/`requirements.txt`/`docker-compose*`); mỗi AC có test fail-before; sau lệnh ghi file phải `git status --short`; số liệu phải có control.

## 0. Mô hình đích (Owner chốt 2026-12-01)

Một dòng / một mã / một ngày. Hai khái niệm giá duy nhất:

| Cột | Nguồn | Vai trò |
|---|---|---|
| `adj_close` | **VCI/KBS** (đã điều chỉnh) | **SSOT** cho mọi hàm OpenAPI |
| `raw_close` | **CafeF** `close_raw` | tham chiếu, không hiển thị |
| `open/high/low` | **VCI/KBS**, cùng vintage với `adj_close` | vẽ nến |

**Luật cứng**: không tầng nào được scale giá khi đọc. Giá đã điều chỉnh tại nguồn ⇒ sửa một lần lúc ghi, không sửa lại lúc serve.

## 1. Hiện trạng đo được (tóm tắt)

| Nhóm | Dòng | Vấn đề | Hành động |
|---|---|---|---|
| `cafef` + `adj_factor < 1` | 519.978 | O/H/L raw, `adj_close` đúng | **S1**: `O/H/L ×= adj_factor` |
| `vnbroker_fallback\|anchor_provider` | 1.423.281 | cả dòng lệch +5…27% do anchor cũ | **S2**: re-anchor theo provider |
| `adj_close IS NULL` | 86.404 | không render | **S3**: lấp từ provider, còn thiếu ⇒ để NULL |
| 1D/W/M points | — | trộn basis (O/H/L raw + C adjusted) | **S0** |
| `adj_factor`/`raw_close` trong payload | — | FE scale lại lần 2 | **S4** |

## 2. Slice

### S0 — Chặn trộn basis ở tầng serve (P0)

**S0.1 BE** `packages/core/backend/src/market_data/stock_mgmt_native_views.py`

- Thêm helper:
  ```python
  def _display_ohlc(row):
      """O/H/L cùng basis với adj_close.
      Chỉ scale khi dòng khai báo O/H/L còn ở basis raw (`adj_factor != 1`).
      Dòng provider đã adjusted có factor=1 ⇒ giữ nguyên (không scale lần 2)."""
  ```
- `_aggregate_daily_rows` nhánh `D` (:1046-1047): dùng `_display_ohlc`.
- `_aggregate_daily_rows` nhánh `W`/`M` (:1071-1073, :1086-1087): dùng `_display_ohlc` cho open/high/low của từng phiên trước khi bucket.
- `_aggregate_daily_to_ohlcv_bars` (:4355): thay `effective_ohlc(..., enabled=adjusted)` bằng `_display_ohlc` + `_display_adj_close` để **một đường duy nhất**, bỏ nhánh `unmapped_cafef` bị loại âm thầm.

**AC S0.1**: với fixture VIC (`open=206000, high=211500, low=203800, adj_close=103900, adj_factor=0.5`):
- `low <= open, adj_close <= high` đúng.
- `abs(open - 103000) < 0.01` (206000×0.5).
- Row provider (`adj_factor=1`, `adj_close != raw_close`) **không bị scale**.

**S0.2 FE** `packages/web/src/adapters/chartAdapter.js`

- `mapToBar`: bỏ `scale = factor`; dùng thẳng `p.open/high/low`. BE là chủ sở hữu duy nhất.
- `parseBars`: bỏ phụ thuộc `adj_factor` khi xét `hasAdjMetadata`/`withFactor`; giữ `price_source` cho `basis`.
- **AC S0.2**: test `chartAdapter.adjusted.component.test.ts` cập nhật — payload factor 0.5 với O/H/L **đã scale** phải cho bar y nguyên, không nhân thêm.

> Rủi ro đã biết: nếu deploy FE mới + BE cũ ⇒ nến vẫn sai (nhưng không tệ hơn hiện tại). Deploy **BE trước**, FE sau; ghi rõ trong PR.

### S1 — Sửa 519.978 dòng `cafef` (P0, data)

Command mới `rescale_cafef_ohlc.py` (theo khuôn `anchor_a_relabel.py`):
- `--dry-run` (mặc định, 0 ghi) · `--backup` · `--apply` · `--rollback-sql` · `--limit`.
- Backup `market_data_cafef_ohlc_backup_20261201 (id, open, high, low, adj_factor)`; `--apply` từ chối nếu backup thiếu hoặc lệch số dòng.
- Ghi: `open = round(open*factor,2)`, tương tự high/low; `adj_factor = 1`; keyset 5.000 dòng/batch, 1 transaction.
- **AC S1**: sau apply, `count(price_source='cafef' AND adj_factor<>1) = 0`; verify 20 mã × 250 phiên `|open*factor_old/provider_open − 1| ≤ 0.001`.

### S2 — Re-anchor 1.423.281 dòng (P0, data)

Command mới `reanchor_provider_cohort.py`:
- Cohort: `price_source='vnbroker_fallback' AND adj_basis='anchor_provider'`.
- Với mỗi symbol: lấy provider history **phân trang bằng `end_date`** (`fetch_daily_history` luôn `countBack=1021`, bỏ qua `start_date` — bằng chứng trong audit §4).
- `ratio = provider_close / adj_close` theo từng ngày; ghi `open/high/low/adj_close ×= ratio`, `adj_factor=1`, `adj_basis='provider_current'`.
- Ngày provider không phủ ⇒ **giữ nguyên + đếm vào `uncovered`**, không nội suy.
- `--symbols`, `--batch-size`, `--dry-run`, `--backup`, `--apply`, `--rollback-sql`, `--resume-from`.
- **AC S2**: sample 5 mã, `|adj_close/provider_close − 1| ≤ 0.001` cho ≥99% ngày provider phủ; `uncovered` báo cáo tường minh.

### S3 — Lấp 86.404 dòng thiếu `adj_close` (P1, data)

Command `fill_missing_adj_close.py`:
- Cohort `adj_close IS NULL` (50.614 `vnbroker_legacy` rỗng basis + 35.790 `unmapped_cafef`).
- Lấp từ provider nếu có ngày tương ứng; không có ⇒ **giữ NULL** + báo cáo (không bịa giá).
- **AC S3**: `count(adj_close IS NULL)` giảm đúng bằng số dòng provider phủ; không dòng nào `adj_close = 0`.

### S4 — Bỏ scale khỏi đường đọc (P1)

- `_serialize_price_point`: bỏ key `adj_factor`, `raw_close` khỏi payload daily (giữ `price_source` cho chẩn đoán).
- `_aggregate_daily_to_ohlcv_bars`: bỏ metadata `adj_factor` khỏi bar.
- Cập nhật `test_m5_chart_points.py` (đang assert `adj_factor` trong payload).
- **KHÔNG** drop cột DB trong slice này — cột giữ làm audit; drop là migration riêng sau khi S1/S2 xong.
- **AC S4**: payload daily không còn `adj_factor`/`raw_close`; FE không còn đọc 2 key này (`grep` = 0).

### S5 — Test bất biến (P0)

File mới `packages/core/backend/src/market_data/tests/test_daily_ohlc_basis.py`:
1. `test_daily_bar_ohlc_invariant` — fail-before trên fixture VIC (hiện `low=203800 > close=103900`).
2. `test_provider_row_not_rescaled` — factor=1, `adj_close != raw_close` ⇒ O/H/L giữ nguyên.
3. `test_weekly_bucket_no_mixed_basis` — bucket W có factor<1 phải scale trước khi max/min.
4. `test_points_and_bars_agree` — cùng rows, `_aggregate_daily_rows(rows,'D')` và `_aggregate_daily_to_ohlcv_bars(rows,'D')` cho cùng O/H/L/C.
5. `test_unmapped_cafef_still_rendered` — không bị loại âm thầm (chống hồi quy 43.262 dòng).

## 2b. Kết quả staging thực tế (2026-12-02, PM thay Owner chạy trên VPS)

- **S1**: apply 519.979 dòng (`expected 519979`, backup khớp); post-check `count(adj_factor<>1)=0`. VIC 2025-11-06 đúng như §3.2.
  Phát hiện trong lúc chạy: 725 dòng `cafef` factor=1 nhưng `low ≤ adj_close` vẫn vi phạm — O/H/L đã ở basis adjusted, không được scale. Đã khôi phục từ backup và chuyển sang chiến lược re-anchor trực tiếp (dưới).
- **S2 (thay thế bằng `reanchor_all_to_provider.py`)**: ghi trực tiếp O/H/L/C từ VCI/KBS, `adj_factor=1`, `adj_basis='provider_current'` cho mọi dòng provider phủ — thay vì nhân `ratio` theo cohort cũ. 4 shard song song trên 1.900 mã: shard `planned` = 418.238 / 118.394 / 403.964 / 105.421 (tổng **1.045.017 dòng**), `uncovered` âm (provider trả thừa ngày, không thiếu).
  Giả định cũ "provider bỏ qua `start_date`" bị **bác bỏ**: phân trang bằng `end_date` + luôn truyền `start_date` lấy đủ lịch sử 2000–2026, probe 6 mã `uncovered=0`.
  Verify 20 mã thanh khoản (75.204 dòng): dry-run `planned=0` ⇒ **khớp provider chính xác 100%**.
  Lỗi gặp: provider đôi khi trả `NaN` → `Decimal('NaN')` bị Django từ chối → đã thêm bộ lọc `NaN/inf`; job từng dừng giữa chừng vì SSH mất kết nối → chạy lại bằng `setsid` + `--resume-from DPG` + 4 shard.
- **S3**: không cần apply sau re-anchor (provider phủ đã ghi `adj_close`); `unmapped_cafef` giữ `adj_close=NULL` theo thiết kế.
- **Bất biến toàn DB sau cùng**: 5.024/4.610.294 dòng (0,11%) còn vi phạm — là dữ liệu gốc provider (mã kém thanh khoản, O=H=L nhưng close lệch) hoặc dòng không provider phủ; không bịa giá. `factor_close_mismatch` biến mất khỏi `check_price_integrity`.
- **Test**: targeted 11/11 + vitest 9/9 OK; full BE patch `3910 tests/59F/235E/7skip` vs baseline `3904/59F/235E/7skip`, tập FAIL/ERROR **giống hệt** (diff rỗng) ⇒ 0 regression. FE jest `7F/289P`, fail `authLoginSchema.js` pre-existing. Chi tiết: `docs/evidence/price-adj-simplify/UAT_STAGING_20261202.md`.

## 3. Thứ tự thực thi & deploy

1. S5 (test đỏ) → S0.1 → S0.2 → S4 (cùng PR, code-only).
2. Deploy **BE trước**, verify API 1D VIC 2025-11-06 ra O/H/L ≈ 103.000/105.750/101.900, C 103.900.
3. S1 trên staging (backup → dry-run → apply → verify).
4. S2 theo từng batch 50 mã, verify sau mỗi batch.
5. S3 sau cùng (phụ thuộc S2 đã có provider cache).

## 4. Rollback

- Code: revert PR (không đổi schema).
- Data S1/S2/S3: `--rollback-sql` in câu `UPDATE ... FROM <backup> WHERE id=...`; backup giữ nguyên đến khi Owner xác nhận.

## 5. Ngoài phạm vi

- Drop cột `adj_factor`/`adj_basis`/`adj_version` khỏi DB (migration riêng).
- Hợp nhất `price_source` thành 2 giá trị (`provider`/`cafef`) — cần quyết định riêng vì ảnh hưởng guard/test hiện có.
- `CafefDailyPrice` stale sau 2025-12-31 — S2 dùng provider, không dùng CafeF.
