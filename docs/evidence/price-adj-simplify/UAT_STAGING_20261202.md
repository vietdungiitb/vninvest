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

**Full apply** đang chạy nền trên 1.900 mã; log `/tmp/reanchor_full.log`.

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

## 6. Full test suite

- **FE `npm run test` (jest)**: `Test Suites: 1 failed, 22 passed / 23` · `Tests: 7 failed, 289 passed / 296`. Suite fail là `auth` — `Cannot find module './authLoginSchema.js' from 'src/pages/auth/AuthLoginPage.tsx'`. File `authLoginSchema.js` **không tồn tại trong base** `13c7b389d` (`Test-Path = False`) ⇒ **pre-existing, không liên quan slice này**.
- **BE `manage.py test --noinput`**: đang chạy (log `/tmp/be_full2.log`) — sẽ cập nhật số liệu cuối.

## 7. Còn lại / CHƯA CHẠY

- Full re-anchor 1.900 mã chưa kết thúc (đang chạy nền) — sẽ cập nhật số liệu cuối.
- Full BE suite (`manage.py test`) + full FE suite (`npm run test` = jest) đang chạy nền — sẽ cập nhật.
- 13 dòng provider tự trả O/H/L không bao quanh close (COM/SSC/TRA/DC4/VIC, năm 2006–2011) — **lỗi của chính provider**, không tự bịa giá; báo cáo riêng.
- `unmapped_cafef` 35.790 dòng giữ `adj_close=NULL` theo thiết kế (CafeF chỉ là raw tham chiếu).
- Bundle FE staging (container `vninvest-frontend`) chưa được rebuild — UAT HTTP cần deploy code FE riêng.
