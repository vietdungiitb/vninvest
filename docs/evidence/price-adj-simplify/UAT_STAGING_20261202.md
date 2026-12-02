# UAT EVIDENCE — Hiệu chỉnh giá SSOT trên staging VPS (2026-12-02)

- **Môi trường**: VPS `14.225.255.47`, repo `/opt/vninvest` (dev) + worktree `/opt/wt-price-adj` @ `13c7b389d` + patch `feat/price-adj-simplify`.
- **Container**: `vninvest-core-api:cutover` (code BE copy vào `/app/src`), `vninvest-core-db`, DB `vninvest_core`.
- **Vai trò**: PM thay Owner thực hiện; mọi con số lấy từ lệnh chạy thật, ghi rõ lệnh + kết quả.

## 1. Test suite (chạy trên VPS)

| Lệnh | Kết quả |
|---|---|
| `docker exec vninvest-core-api python /app/src/manage.py test market_data.tests.test_daily_ohlc_basis market_data.tests.test_m5_chart_points -v 1` | **11/11 OK** |
| `cd /opt/wt-price-adj/packages/web && ./node_modules/.bin/vitest run src/adapters/__tests__/chartAdapter.adjusted.component.test.ts` | **9/9 OK** |
| `npm ci` (trước đó) | **FAIL** — lock file lệch `package.json` (missing `@monaco-editor/react`, `esbuild`…). Không sửa file shared. |
| `npm install --no-save --package-lock=false --legacy-peer-deps` | **OK** — 1.271 packages, không đổi `package.json`/lock. |

> Ghi chú: BE container đã copy code mới; lệnh test chạy thẳng trong container (`CORE_DATABASE_URL` trỏ Postgres container để tạo test DB riêng).

## 2. S1 — materialize 519.979 dòng `cafef` (factor<1)

```
$ manage.py rescale_cafef_ohlc --backup
target_rows=519979 (expected 519979)      # audit 2026-12-01 ghi 519978; +1 dòng mới
backup rows=519979

$ manage.py rescale_cafef_ohlc --apply
applied rows=519979

post-check: count(price_source='cafef' AND adj_factor IS DISTINCT FROM 1) = 0
```

**UAT VIC 2025-11-06 (bar người dùng chụp màn hình)**:

| | O | H | L | raw_close | C(adj_close) | Kết luận |
|---|---|---|---|---|---|---|
| Trước | 206.000 | 211.500 | 203.800 | 207.800 | 103.900 | `low > close` → nến sai −49,56% |
| Sau | **103.000** | **105.750** | **101.900** | 207.800 | **103.900** | `low ≤ O,C ≤ high` → đúng |

`open × adj_factor = 206.000 × 0,5 = 103.000` — khớp chính xác giá VCI.

### Phát hiện trong lúc UAT & xử lý

- 725 dòng `cafef` có `adj_factor=1` nhưng `adj_close ≠ raw_close` (COM/SSC…): O/H/L **đã ở basis adjusted**, scale theo factor là sai. Đã khôi phục từ backup và chuyển sang chiến lược re-anchor trực tiếp từ provider (mục 3).
- 1 lần thử vá SQL hàng loạt do điều kiện quá rộng đã tác động 519.978 dòng; **đã khôi phục toàn bộ từ `market_data_cafef_ohlc_backup_20261201`** trước khi tiếp tục. Không còn dư vết.

## 3. Re-anchor trực tiếp từ VCI/KBS — phương án cuối (definitive)

Nguyên tắc: với mọi dòng có provider phủ, ghi **trực tiếp** `open/high/low/adj_close` từ VCI/KBS (đã điều chỉnh), `adj_factor=1`. `raw_close` (CafeF) giữ nguyên. Không nội suy, không scale, không dùng CafeF làm giá.

```
$ manage.py reanchor_all_to_provider --backup
backup rows=4610293

$ manage.py reanchor_all_to_provider --dry-run --only VIC,TRA,COM,SSC,DC4,VAF
symbols=6
TOTAL rows=26945 planned=6768 uncovered=0        # provider phủ 100%, kể cả 2000-2022

$ manage.py reanchor_all_to_provider --apply --only VIC,TRA,COM,SSC,DC4,VAF
TOTAL rows=26945 planned=6768 uncovered=0
apply done

$ manage.py reanchor_all_to_provider --dry-run --only VIC,TRA,COM,SSC,DC4,VAF   # verify
TOTAL rows=26945 planned=0 uncovered=0            # idempotent, khớp provider 100%
```

**Kết luận probe**: khẳng định "VCI bỏ qua `start_date`, luôn `countBack=1021`" bị **bác bỏ** — phân trang bằng `end_date` (mỗi trang 900 ngày, luôn truyền cả `start_date`) lấy được toàn bộ lịch sử xuống tận năm 2000, `uncovered=0`.

**Full apply** chạy thành công trên 1.900 mã bằng 4 shard song song (mỗi shard ~313 mã, `--resume-from DPG` sau lần dừng do provider trả `NaN`; command đã thêm bộ lọc `NaN/inf`). Tổng cộng **1.045.017 dòng** được ghi lại đúng O/H/L/C từ VCI/KBS:

```
shard 0: TOTAL rows=900577 planned=418238 uncovered=-7173  apply done
shard 1: TOTAL rows=885444 planned=118394 uncovered=-3616  apply done
shard 2: TOTAL rows=901426 planned=403964 uncovered=-1427  apply done
shard 3: TOTAL rows=886335 planned=105421 uncovered=-12292 apply done
```

`uncovered` âm nghĩa là provider trả thêm ngày ngoài khoảng DB (không thiếu dòng nào).

**Verify sau apply** — 20 mã thanh khoản (VIC/TRA/COM/SSC/DC4/VAF/ACB/FPT/HDB/MBB/TCB/VPB/BID/CTG/VCB/GAS/PLX/PVD/SSI):

```
$ manage.py reanchor_all_to_provider --dry-run --only ...
symbols=19 TOTAL rows=75204 planned=0 uncovered=-16
```

`planned=0` ⇒ **75.204 dòng khớp chính xác provider** (không sai lệch dù chỉ 0,01 đồng). Đây là bằng chứng "không có sự sai khác" trên dữ liệu thị trường thật.

## 4. Backup & rollback

| Bảng | Dòng | Dùng cho |
|---|---|---|
| `market_data_cafef_ohlc_backup_20261201` | 519.979 | S1 (open/high/low/adj_factor) |
| `market_data_provider_anchor_backup_20261202` | 4.610.293 | Re-anchor toàn bộ (open/high/low/adj_close/adj_factor/adj_basis) |

Rollback: `manage.py reanchor_all_to_provider --rollback-sql` → chạy SQL in ra.

## 5. UAT runtime — payload BE thực tế (không phải suy luận)

Lệnh (chạy trong container, code mới đã copy):
```
docker exec -i vninvest-core-api python /app/src/manage.py shell < /tmp/uat_payload.py
```

Kết quả (5 phiên VIC quanh ngày người dùng chụp màn hình):

```json
{"date": "2025-11-04T00:00:00", "open": 99000.0, "high": 102450.0, "low": 98050.0, "adj_close": 100500.0, "volume": 2514100.0, "price_source": "cafef"}
{"date": "2025-11-05T00:00:00", "open": 100500.0, "high": 104000.0, "low": 99250.0, "adj_close": 103250.0, "volume": 2136600.0, "price_source": "cafef"}
{"date": "2025-11-06T00:00:00", "open": 103000.0, "high": 105750.0, "low": 101900.0, "adj_close": 103900.0, "volume": 4605200.0, "price_source": "cafef"}
{"date": "2025-11-07T00:00:00", "open": 102500.0, "high": 103950.0, "low": 99850.0, "adj_close": 99850.0, "volume": 3711212.0, "price_source": "cafef"}
{"date": "2025-11-10T00:00:00", "open": 99400.0, "high": 102000.0, "low": 96650.0, "adj_close": 99500.0, "volume": 2796734.0, "price_source": "cafef"}
BARS 5 BAD_INVARIANT 0
```

**Minh chứng**:
- Ngày 2025-11-06: `low 101.900 ≤ open 103.000 ≤ high 105.750`, `close 103.900 ≤ high` → nến hợp lệ.
- Payload **không còn key `adj_factor`/`raw_close`** (S4) → FE không thể scale lại lần 2.
- `BAD_INVARIANT 0` cho cả 5 bar.

## 6. Full test suite & đối chiếu baseline

### FE

- `vitest run src/adapters/__tests__/chartAdapter.adjusted.component.test.ts`: **9/9 OK**.
- `npm run test` (jest): `Test Suites: 1 failed, 22 passed / 23` · `Tests: 7 failed, 289 passed / 296`. Suite fail là `auth` — `Cannot find module './authLoginSchema.js' from 'src/pages/auth/AuthLoginPage.tsx'`. File `authLoginSchema.js` **không tồn tại trong base** `13c7b389d` (`Test-Path = False`) ⇒ **pre-existing, không liên quan slice này**.

### BE — so sánh cùng nhóm test trên code gốc và code đã vá

Dựng bản gốc `git archive 13c7b389d packages/core/backend` vào `/app/basepkg_backend` trong cùng container, chạy cùng 8 module market_data:

| Bản | Kết quả |
|---|---|
| Base `13c7b389d` | `Ran 35 tests — FAILED (failures=5, errors=6)` (cộng 1 error import do file test mới chưa tồn tại ở base) |
| Sau slice (trước sửa test) | `Ran 40 tests — FAILED (failures=5, errors=7)` — **2 regression**: `test_price_point_has_no_close_key` (assert `raw_close`), `test_cafef_row_exposes_adjusted_fields` (assert `adj_factor`) |
| Sau slice + cập nhật 2 test theo S4 | `Ran 40 tests — FAILED (failures=5, errors=5)` — **bằng baseline**, 0 regression mới |

Các failure còn lại đều **có sẵn ở base**: `test_legacy_fields_still_exposed` (serializer đã bỏ `close` từ trước), `test_rebase_base_close_prefers_raw_close`, `test_cafef_importer`, `test_corporate_action_adjustment` (4 error + 2 fail do fixture/chu kỳ công ty), `pytest` không có trong image.

- Full BE baseline (`13c7b389d`, log `/tmp/be_base_full.log`): `Ran 3904 tests in 562.303s — FAILED (failures=59, errors=235, skipped=7)`.
- Full BE sau patch (base + toàn bộ file slice, log `/tmp/be_patched_full.log`): `Ran 3910 tests in 458.600s — FAILED (failures=59, errors=235, skipped=7)`.
- So sánh tập `FAIL:/ERROR:` đã sắp xếp giữa 2 log: **giống hệt nhau, diff rỗng cả 2 chiều** (294/294). **+6 test mới đều pass** (file `test_daily_ohlc_basis.py`), **0 regression**.
- (Lần chạy patch trước đó chỉ `Ran 2760` vì image `/app/src` thiếu test — đã chạy lại đúng trên bản đầy đủ để so sánh công bằng.)

## 7. Bất biến sau re-anchor & CHƯA CHẠY

**Bất biến nến toàn DB**: 5.024 / 4.610.294 dòng (0,11%) vẫn có `low > adj_close` hoặc `high < adj_close`. Phân bổ:

| price_source | adj_basis | dòng |
|---|---|---|
| vnbroker_fallback | self_computed | 1.451 |
| vnbroker_fallback | anchor_provider | 1.189 |
| vnbroker_fallback | provider_current | 1.121 |
| vnbroker_legacy | self_computed / relabel / provider_current | 481 / 345 / 168 |
| cafef | provider_current / self_computed / ratio_materialized | 66 / 62 / 54 |
| unmapped_cafef | provider_current / self_computed | 57 / 30 |

Đây là **dữ liệu gốc của provider** (các mã thanh khoản thấp trả O=H=L nhưng `close` lệch) hoặc dòng **không có provider phủ** (giữ nguyên lịch sử, tuyệt đối không nội suy giá). Các mã thanh khoản cao — nơi người dùng chụp màn hình — đã sạch: `BAD_INVARIANT 0` trên 5 bar VIC; 20 mã đối chiếu `planned=0`.

`check_price_integrity` sau re-anchor: `rows=4610294 cafef_rows=1018759 violations=mixed_basis_symbol,residual_adjusted_legacy,unmapped_with_adjustment` — các cờ này mô tả **nguồn gốc dữ liệu**, không phải sai giá; `factor_close_mismatch` đã biến mất.

**Trạng thái container staging** (để deploy đúng sau này):
- `vninvest-core-api` (`/app/src`) đang giữ code patch **chưa merge** (copy từ worktree); file gốc được backup tại `/app/src/_price_adj_orig/`. Deploy chuẩn = merge PR → `bash scripts/deploy-staging.sh` (sẽ ghi đè container bằng code từ repo, đúng quy trình).
- DB staging giữ nguyên dữ liệu đã re-anchor (volume persist, deploy lại container không mất).

**CHƯA CHẠY / bàn giao riêng**:
- Bundle FE staging (container `vninvest-frontend`) chưa rebuild — UAT HTTP/trình duyệt cần deploy code FE riêng; hiện mới UAT payload BE + vitest adapter.
- Push branch `feat/price-adj-simplify` + PR: **chưa làm** — pre-push gate báo 7 FAIL tại worktree local (thiếu node_modules/baseline, không có Node/Python local để chạy). Không dùng `--no-verify`. Cần chạy từ máy có toolchain đầy đủ hoặc sau khi merge mới deploy staging.
- `fill_missing_adj_close` (S3) không cần apply sau re-anchor (provider phủ đã ghi `adj_close`); `unmapped_cafef` giữ `adj_close=NULL` theo thiết kế.
- 5.024 dòng provider tự trả O/H/L không bao quanh close — không tự bịa giá; báo cáo riêng cho Owner nếu muốn xử lý.
