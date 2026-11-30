# PLAN E2E `/bars/` — tenant/PAT + price_basis/over_coverage_detected (2026-11-30)

- **Phạm vi:** slice `s5-bars-e2e` — CHỈ thiết kế kịch bản E2E + unit test; **KHÔNG chạy staging**.
- **Branch/worktree:** `feat/s5-bars-e2e` @ `5aa0d23d6` · `D:\Mujoco Projects\wt\s5-bars-e2e`.
- **Lessons áp dụng:** `[L-001, L-002, L-007, L-V04, L-T01, L-T02, L-B01, L-B02]`.
- **Checklist đã tick:** claim có sẵn trước khi sửa (`5aa0d23d6`) · chỉ sửa 2 file được phép · mọi citation mở đúng file · assert status 403 thật + có test dương tính · mọi con số/lệnh kèm lệnh tái tạo · chạy gate EOL/numstat · không báo PASS cho thứ chưa chạy.

## 0. Bằng chứng nguồn (đọc thật, ngày 2026-11-30)

| Nguồn | `file:line` | Nội dung |
|---|---|---|
| Route | `packages/core/backend/src/market_data/core_urls.py:76` | `path('stock-management/stocks/<str:symbol>/bars/', StockManagementOHLCVBarsView.as_view(), name='market-data-stock-ohlcv-bars')` |
| Prefix | `packages/core/backend/src/market_data/tests/test_ohlcv_bars_native_api.py:20` | `_URL = '/core/v1/stock-management/stocks/{symbol}/bars/'` |
| View | `packages/core/backend/src/market_data/stock_mgmt_native_views.py:4525,4533` | `class StockManagementOHLCVBarsView(APIView)` · `permission_classes = TENANT_PERMISSION_CLASSES` |
| Permission list | `packages/core/backend/src/market_data/stock_mgmt_native_views.py:356` | `TENANT_PERMISSION_CLASSES = [permissions.IsAuthenticated, IsTenantActive]` ⇒ unauth 401 |
| Scope guard | `packages/core/backend/src/market_data/stock_mgmt_native_views.py:4567-4568` | `require_pat_scopes_or_human_session(request, 'market:read')` ngay đầu `get()` |
| Scope/tenant helper | `packages/core/backend/src/identity_access/permissions.py:39-52` | human session bypass; machine PAT thiếu scope ⇒ `PermissionDenied('PAT thiếu scope bắt buộc: …')` |
| Tenant match | `packages/core/backend/src/identity_access/permissions.py:55-77` | `request.tenant` thiếu ⇒ fail-closed 403; `public_id` PAT != `request.tenant.public_id` ⇒ 403 |
| Middleware cross-tenant | `packages/core/backend/src/identity_access/middleware.py:90-106` | machine PAT + `X-Tenant-ID` khác tenant phát hành ⇒ `403 {"error":"pat_tenant_mismatch"}` (trước khi vào view) |
| Response fields | `packages/core/backend/src/market_data/stock_mgmt_native_views.py:4692-4704` | `symbol, timeframe, bars, has_more_before, has_more_after, next_before, next_after, snapshot_id, adjusted, price_basis, note`; `price_basis = 'adjusted' if adjusted else 'raw'` (`:4702`) |
| `adjusted` thật | `packages/core/backend/src/market_data/stock_mgmt_native_views.py:4288-4318` | `adjusted=True` chỉ khi **mọi** bar có `adj_close` + `adj_factor` **và** không có `AdjFactor` `PARTIAL`; ngược lại `False` + `note` |
| 404 symbol | `packages/core/backend/src/market_data/stock_mgmt_native_views.py:4659-4661` + unit test `market_data/tests/test_ohlcv_bars_native_api.py:131-133` | `_symbol_exists_for_stock_chart` sai ⇒ `NotFound` 404 |
| Unit 401 hiện có | `market_data/tests/test_ohlcv_bars_native_api.py:50-54` | `test_unauthenticated_returns_401` |
| Fixture PAT hiện có | `market_data/tests/test_index_constituents.py:17-44,66-74` | `CoreTenant` + `CoreServiceAccount` + `CorePATCredential.issue_for_service_account` + `APIClient` với `Bearer` và `X-Tenant-ID` |
| Middleware PAT thật | `identity_access/tests/test_pat_tenant_binding.py:94-104` | PAT T1 + header T2 ⇒ 403 `pat_tenant_mismatch` |
| `over_coverage_detected` | `market_serving/views.py:950` (top-level), `:916` (mỗi bucket), `:611` (history) · model `market_serving/models.py:145` · engine `market_serving/session_facts_engine.py:530` | flag **thuộc endpoint session-facts CVD**, KHÔNG thuộc `/bars/` |
| URL session-facts | `market_serving/urls.py:24` + `vninvest_core/urls.py:58` | `/core/v1/session-facts/<symbol>/cvd/` |

## 1. CONTRADICTIONS (plan giao vs code thật)

| Yêu cầu giao | Thực tế code | Tác động | Xử lý trong plan này |
|---|---|---|---|
| Happy path `/bars/` kiểm tra cả `price_basis` **và** `over_coverage_detected` | `/bars/` chỉ trả `price_basis` (`stock_mgmt_native_views.py:4702`); grep toàn repo: `over_coverage_detected` **không có** trong `stock_mgmt_native_views.py` | Nếu assert field này trên response `/bars/` ⇒ luôn thiếu ⇒ E2E đỏ sai hoặc bỏ qua âm thầm | Tách happy path thành **2 request**: `/bars/` kiểm `price_basis`; `/session-facts/<symbol>/cvd/` kiểm `over_coverage_detected` |
| "`over_coverage_detected` … phải là giá trị thật, không phải default False mù" | `views.py:950` trả `bool(bucket_rows[0].get('over_coverage_detected', False))`, `:916` trả `bool(b.get(..., False))` — nếu bucket rỗng thì `False` là giá trị hợp lệ nhưng **không phải bằng chứng** | Chỉ assert `is False` thì luôn xanh kể cả khi chưa có bucket/data | Phải đối chiếu với DB/`cvd_source`/`coverage_ratio`: expectation = giá trị đã biết của bucket thật; nếu `bucket_count == 0` thì ghi rõ "không có dữ liệu để kiểm chứng", KHÔNG tính là PASS |

## 2. Biến curl (KHÔNG ghi secret thật)

```bash
HOST='https://docker.edusuccess.vn'
SYMBOL='TCB'
PAT='<machine PAT của tenant A, scopes chứa market:read>'   # thay lúc chạy, KHÔNG commit
TENANT_ID='<public_id tenant A>'                             # thay lúc chạy
TENANT_ID_B='<public_id tenant B — khác tenant phát hành PAT>'
PAT_NO_SCOPE='<machine PAT tenant A, scopes=[]>'
```

## 3. Bảng 5 kịch bản E2E (CHƯA CHẠY)

| # | Kịch bản | URL | Auth | Expected status | Expected fields / kiểm chứng |
|---|---|---|---|---|---|
| E1 | Unauth | `/core/v1/stock-management/stocks/{SYMBOL}/bars/?timeframe=D` | Không có `Authorization` | **401** | body lỗi; `IsAuthenticated` (`stock_mgmt_native_views.py:356,4533`); unit đối chiếu `test_ohlcv_bars_native_api.py:50-54` |
| E2 | PAT cross-tenant | `/core/v1/stock-management/stocks/{SYMBOL}/bars/?timeframe=D` | `Authorization: Bearer $PAT` (tenant A) + `X-Tenant-ID: $TENANT_ID_B` | **403** | `error == 'pat_tenant_mismatch'` (`middleware.py:100-105`); phòng khi middleware bị skip ⇒ `_assert_pat_tenant_match` (`permissions.py:55-77`) vẫn chặn |
| E3 | PAT thiếu scope | `/core/v1/stock-management/stocks/{SYMBOL}/bars/?timeframe=D` | `Authorization: Bearer $PAT_NO_SCOPE` + `X-Tenant-ID: $TENANT_ID` | **403** | detail chứa `market:read` (`permissions.py:47-52`); **không** chấp nhận 401/404 |
| E4 | Happy path + flag thật | `/core/v1/stock-management/stocks/{SYMBOL}/bars/?timeframe=D&limit=50` | `Authorization: Bearer $PAT` + `X-Tenant-ID: $TENANT_ID` | **200** | envelope có đủ 11 field (`:4692-4704`); `bars` phần tử có `timestamp/open/high/low/adj_close/volume`; **`price_basis` phải khớp trạng thái dữ liệu thật**: chỉ `'adjusted'` khi mọi bar có `adj_close` + `adj_factor` và không có `AdjFactor` PARTIAL (`:4288-4318`), ngược lại `'raw'` + `note` giải thích. **Không** chấp nhận chỉ "field tồn tại" |
| E4b | `over_coverage_detected` thật (request thứ 2 của happy path) | `/core/v1/session-facts/{SYMBOL}/cvd/?window=1h&metric=market` | cùng PAT tenant A | **200** | top-level `over_coverage_detected` (`views.py:950`) + `cvd_series[].over_coverage_detected` (`:916`) + `coverage_ratio`, `cvd_source`, `bucket_count`. Expectation lấy từ bucket thật (`market_serving/models.py:145`; engine `:530` `raw_ratio > 1.05`). Nếu `bucket_count == 0` ⇒ ghi **KHÔNG CÓ DỮ LIỆU ĐỂ KIỂM CHỨNG**, không báo PASS |
| E5 | Unknown symbol | `/core/v1/stock-management/stocks/ZZZUNK/bars/?timeframe=D` | `Authorization: Bearer $PAT` + `X-Tenant-ID: $TENANT_ID` | **404** | `NotFound` (`:4659-4661`); unit hiện có `test_ohlcv_bars_native_api.py:131-133` — giữ đối chiếu, không đụng |

### Lệnh curl tái tạo (chưa chạy — cần PAT/tenant thật + Owner gate)

```bash
# E1 — 401 unauth
curl -sS -w '\nHTTP %{http_code}\n' "$HOST/core/v1/stock-management/stocks/$SYMBOL/bars/?timeframe=D"

# E2 — 403 cross-tenant (PAT tenant A, X-Tenant-ID tenant B)
curl -sS -w '\nHTTP %{http_code}\n' \
  -H "Authorization: Bearer $PAT" -H "X-Tenant-ID: $TENANT_ID_B" \
  "$HOST/core/v1/stock-management/stocks/$SYMBOL/bars/?timeframe=D"

# E3 — 403 PAT thiếu market:read
curl -sS -w '\nHTTP %{http_code}\n' \
  -H "Authorization: Bearer $PAT_NO_SCOPE" -H "X-Tenant-ID: $TENANT_ID" \
  "$HOST/core/v1/stock-management/stocks/$SYMBOL/bars/?timeframe=D"

# E4 — 200 happy path: price_basis thật
curl -sS -w '\nHTTP %{http_code}\n' \
  -H "Authorization: Bearer $PAT" -H "X-Tenant-ID: $TENANT_ID" \
  "$HOST/core/v1/stock-management/stocks/$SYMBOL/bars/?timeframe=D&limit=50"

# E4b — 200: over_coverage_detected thật (endpoint KHÁC /bars/)
curl -sS -w '\nHTTP %{http_code}\n' \
  -H "Authorization: Bearer $PAT" -H "X-Tenant-ID: $TENANT_ID" \
  "$HOST/core/v1/session-facts/$SYMBOL/cvd/?window=1h&metric=market"

# E5 — 404 unknown symbol
curl -sS -w '\nHTTP %{http_code}\n' \
  -H "Authorization: Bearer $PAT" -H "X-Tenant-ID: $TENANT_ID" \
  "$HOST/core/v1/stock-management/stocks/ZZZUNK/bars/?timeframe=D"
```

## 4. Unit test bổ sung (phạm vi được phép)

File: `packages/core/backend/src/market_data/tests/test_ohlcv_bars_native_api.py` — append class `OHLCVBarsPATTestCase`:

- `test_pat_wrong_tenant_returns_403` — PAT tenant A + `X-Tenant-ID` tenant B ⇒ **assert 403** + `error == 'pat_tenant_mismatch'` (giá trị thật, không assert rỗng — L-V04).
- `test_pat_missing_market_read_scope_returns_403` — PAT `scopes=[]` + đúng tenant ⇒ **assert 403** + detail chứa `market:read`.
- `test_pat_with_market_read_scope_returns_200_with_real_price_basis` — **test dương tính** (L-V04): PAT đúng tenant/scope + bar có `adj_close`/`adj_factor` thật ⇒ 200 và `price_basis == 'adjusted'`. Thiếu test này thì "luôn 403" vẫn xanh.

Fixture dùng lại pattern repo có sẵn (`test_index_constituents.py:17-44`): `CoreTenant` + `TenantMember` + `CoreServiceAccount` + `CorePATCredential.issue_for_service_account`; không mock, đi qua middleware/drf auth thật.

## 5. CHƯA CHẠY — fail-before / staging

**Unit test red→green: CHƯA CHẠY.** Lệnh đã thử (trong worktree, không ghi file vào repo):

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'; $env:DJANGO_DEBUG='1'
$env:CORE_DATABASE_URL='sqlite:///C:/Users/Pham Viet Dung/AppData/Local/Temp/opencode/s5-bars-probe.sqlite3'
python manage.py test market_data.tests.test_ohlcv_bars_native_api.OHLCVBarsAuthTestCase.test_unauthenticated_returns_401 -v 1
# EXIT=1
```

Kết quả thật: `django.db.utils.OperationalError: no such function: array_agg` tại `identity_access/migrations/9000_auth_user_email_ci_unique.py:60` (lúc tạo test DB). Nguyên nhân: không có Postgres local (`Test-NetConnection 127.0.0.1 -Port 5433` → `False`, `:5432` → `False`) và migration dùng hàm riêng Postgres (L-B01). Không suy ra PASS; chưa chạy được thì không có red→green thật.

**E2E staging (E1–E5): CHƯA CHẠY.** Lý do: (1) cần PAT machine thật + 2 tenant thật (`market:read` / không scope) — không được ghi secret vào repo; (2) `price_basis`/`over_coverage_detected` cần dữ liệu thật đã backfill để đối chiếu, không phải default; (3) theo nhiệm vụ slice này chỉ design + unit test, việc chạy staging phải qua Owner gate. Host đích `https://docker.edusuccess.vn` theo runbook mặc định.

## 6. Gates chạy được trong slice này

| Gate | Lệnh | Kết quả thật |
|---|---|---|
| Syntax test file (không DB) | `python -c "import ast,pathlib;ast.parse(pathlib.Path('<...>/test_ohlcv_bars_native_api.py').read_text(encoding='utf-8'));print('AST OK')"` | `AST OK`, `AST_EXIT=0` |
| Multi-agent | `node packages/web/scripts/check-multi-agent.mjs` | `0 lỗi, 0 trùng số migration — PASS`, `GATE_EXIT=0` (có cảnh báo path stale trong CLAIMS.md cũ, không phải file slice này) |
| EOL check | `node scripts/normalize-eol.mjs` | lần đầu `EOL_EXIT=1`: `HEAD=lf worktree=crlf` cho file test |
| EOL fix + recheck | `node scripts/normalize-eol.mjs --fix` rồi `node scripts/normalize-eol.mjs` | `da sua ... -> lf`; `normalize-eol — OK (1 file thay doi...)`, `CHECK_EXIT=0` |
| Numstat | `git diff --numstat` | `120 0 packages/core/backend/src/market_data/tests/test_ohlcv_bars_native_api.py` (6 dòng import + 114 dòng class); file plan là file mới (untracked) |
| BE test | lệnh ở §5 | **CHƯA CHẠY** (`EXIT=1`, `no such function: array_agg`) |
| E2E staging | curl ở §3 | **CHƯA CHẠY** (Owner gate + PAT/tenant thật) |

## 7. Next steps / owner

1. Owner cung cấp PAT/tenant staging (không commit) + xác nhận symbol có dữ liệu `adj_factor` thật và bucket CVD có sẵn.
2. Chạy E1–E5 trên `https://docker.edusuccess.vn`, lưu response thật vào `docs/evidence/market-data-integrity/` (không lưu token).
3. Dựng Postgres riêng cho agent rồi chạy lại unit test red→green thật; cập nhật §5 bằng output thật.
4. Nếu E4/E4b lệch expectation ⇒ mở ticket riêng, KHÔNG tự đổi code runtime trong slice này.
