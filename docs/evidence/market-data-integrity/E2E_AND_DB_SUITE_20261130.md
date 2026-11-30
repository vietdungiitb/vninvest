# E2E `/bars/` + S6 DB SUITE — chốt 2026-11-30 (QĐ-10)

> Chạy thật trên staging `https://docker.edusuccess.vn` sau deploy `dev @ 52fa2474d`.
> Credential test tạo tạm bằng `CorePATCredential.issue_for_service_account`, **đã revoke + xóa SA** sau chạy. Token không ghi vào repo.

## 1. E2E `/bars/` — 5/5 + E4b PASS

Lệnh (biến `$TOKEN`, `$TA`, `$TB` đọc từ file tạm `/tmp/e2e_creds.txt` trên VPS, **đã xóa**):
```bash
curl -s -o /tmp/e.json -w '%{http_code}' -H "Authorization: Bearer $TOKEN" -H "X-Tenant-ID: $TA" \
  "https://docker.edusuccess.vn/core/v1/stock-management/stocks/TCB/bars/?timeframe=D"
```

| # | Kịch bản | Expected | Thực tế | Kết quả |
|---|---|---|---|---|
| E1 | unauth | 401 | **401** | ✅ |
| E2 | PAT tenant A + `X-Tenant-ID: B` | 403 `pat_tenant_mismatch` | **403** `{"error":"pat_tenant_mismatch",...}` | ✅ |
| E3 | PAT `scopes=[]` | 403 thiếu `market:read` | **403** `PAT thiếu scope bắt buộc: market:read.` | ✅ |
| E4 | happy path | 200 + field thật | **200** `price_basis="raw"` + `note` giải thích 7 ex_date chưa parse | ✅ |
| E4b | CVD flag (request 2) | 200 + flag thật | **200** `over_coverage_detected=false`, `cvd_source=partial_tick`, `coverage_ratio=0.3486` — có bucket thật ⇒ không phải default mù | ✅ |
| E5 | unknown symbol | 404 | **404** | ✅ |

Ghi chú E4: `price_basis="raw"` đúng contract (`stock_mgmt_native_views.py:4702`) — không phải lỗi; `note` liệt kê ex_date chưa parse ⇒ D-8 chọn (b) "nhãn theo dữ liệu" hoạt động đúng. QĐ-7 xác nhận flag không nằm ở `/bars/` mà ở endpoint CVD — E4b kiểm chứng đúng chỗ.

## 2. S6 DB-backed suite — 20/20 OK

Lệnh:
```bash
docker run ... vninvest-core-api:cutover -c 'python manage.py test \
  market_serving.tests.test_reconciliation_invariants \
  signal_intelligence.tests.test_recovery_auction_canonical --noinput --keepdb -v 2'
```
Env: `CORE_DATABASE_URL` → DB tạm `test_s6_db_1130` (Postgres), `REDIS_URL=redis://vninvest-core-redis:6379/3`, `CORE_AD_SIGNING_SECRET` set.
Kết quả: `Ran 20 tests in 0.329s — OK`, exit **0**. Bao gồm audit D-6 (`--expect-count` abort không ghi DB), D-1 (`--purge-ticks` cần `--confirm-purge`), symbol filter — tất cả ok.

## 3. Dọn sau thử nghiệm (bắt buộc)
- `revoke_pat` 2 credential test (`e2e-followup-1130`, `-noscope`) → `REVOKED 2`.
- Xóa `CoreServiceAccount name=e2e-followup-1130` → `SA_DELETED`.
- `docker rm -f vninvest_s6_test` + `dropdb test_s6_db_1130`.
- `rm /tmp/e2e_creds.txt /tmp/e2e_pat_issue.txt /tmp/e[1-5].json /tmp/e4b.json /tmp/s6_test.*`.
- Không đụng staging DB `vninvest_core` (chỉ đọc + tạo/revoke credential test).

## 4. Chốt QĐ-10
| Probe | Trạng thái cuối |
|---|---|
| S4/S9 lịch beat | ✅ PASS (DB 17:30) — chu kỳ thật vẫn CHƯA CHẠY |
| S2 D-5 nguyên nhân | ✅ PASS (3 nhánh loại) |
| S1 flag API | ✅ PASS (E4b flag thật + DB 303 bucket) |
| S5 E2E `/bars/` | ✅ PASS (5/5 + E4b) |
| S6 DB suite | ✅ PASS (20/20) |

**Backfill vẫn khóa** (QĐ-11) — probe xong không tự mở; cần Owner quota DNSE + snapshot `IntradayTick` riêng + cấm `--chain`.
