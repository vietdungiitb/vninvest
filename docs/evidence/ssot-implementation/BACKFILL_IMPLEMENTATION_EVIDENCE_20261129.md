# Bằng chứng triển khai backfill adj_close (2026-11-29)

Slice `adj-close-backfill` · Branch `feat/adj-close-backfill` · Plan Rev.3.

## 1. Fail-before (ĐỎ)

```
python -m pytest .../test_backfill_adj_close_legacy.py -q
E ModuleNotFoundError: No module named 'market_data.management.commands.backfill_adj_close_legacy'
1 error during collection
```
Chạy **trước** khi tạo command — đúng TDD.

## 2. Pass-after (XANH)

| Lệnh (trên worktree `price-rebase-s2`) | Kết quả |
|---|---|
| `python -m pytest .../test_backfill_adj_close_legacy.py -q` | **16 passed** |
| `python -m pytest` 6 file (backfill + price_integrity + check command + collect_rows + m6b + m5_chart) | **51 passed** |
| `python -m py_compile backfill_adj_close_legacy.py` | exit 0 |
| `python manage.py makemigrations --check --dry-run` | `No changes detected` (cảnh báo DB local timeout — không ảnh hưởng kết luận) |
| `node scripts/pre-push-gate.mjs` | **36 PASS / 0 FAIL** |
| `node packages/web/scripts/check-multi-agent.mjs` | 0 lỗi, 0 trùng migration |

16 test gồm 7 `call_command` bao phủ AC1/AC2/AC3/rollback/happy path: dry-run 0 ghi, backup refuse overwrite, apply refuse missing backup, checksum mismatch halt, provider verification halt, rollback SQL đúng cú pháp (`SET adj_close=b.adj_close`, không qualify alias đích), apply chỉ ghi row đủ điều kiện.

## 3. Staging deploy + DB-tests (step 1 của Owner)

Sau khi migration `0016` của agent khác chạy xong (~30 phút, `id` tiến tới 5.006.175), retry:

| Lệnh | Kết quả |
|---|---|
| `ssh … 'cd /opt/vninvest && bash scripts/deploy-staging.sh'` | `[ ok ] API healthy`, RC 0 |
| `bash scripts/deploy-staging.sh --verify` | 13 container running, config hợp lệ, `/api/health/` 2xx, 0 container chết, 4 worker ổn định (0 restart) |
| `docker exec … python manage.py test user_workspace.tests.test_m5b_nav_adjusted --noinput -v 1` (host DB đổi từ `pgbouncer:6432` → `core-db:5432` để tạo test DB) | **Ran 3 tests … OK** |

`pytest` không có trong image (`No module named pytest`) — dùng Django test runner.

## 4. Baseline integrity full-scan (trước apply)

```
docker exec -e DJANGO_DEBUG=1 -w /app/src vninvest-core-api \
  python manage.py check_price_integrity --json
```
```json
{"ok": false, "violations": ["factor_close_mismatch","mixed_basis_symbol","residual_adjusted_legacy","unmapped_with_adjustment"],
 "counts": {"residual_adjusted_legacy":5137,"unmapped_with_adjustment":2238,
            "factor_out_of_bounds":0,"factor_close_mismatch":10406,"orphan_adjustment":0,
            "mixed_basis_symbol":109,"coverage_below_min":0,"adj_close_null":0},
 "rows":4608523,"cafef_rows":1018759,"since":null}
```
⇒ Gate sau apply là **counts không tăng**, không phải `ok=true`. `adj_close_null=0` dù có ~929k dòng NULL — reservation (code chưa mark), không dùng làm gate.

## 5. B8 audit v1 → đã đóng

| Objection | Fix | Evidence |
|---|---|---|
| Rollback SQL qualify alias đích | `SET {col}=b.{col}` | test `test_rollback_sql_uses_unqualified_set_columns` |
| `handle()` không có test | 7 test `call_command` | §2 |
| Evidence chat-only | file này + §1-4 + Entry 700 | đây |

## 6. CHƯA CHẠY

`--verify-sample`, `--backup`, `--apply` trên staging — code chưa deploy (branch chưa merge). Không tự động apply dữ liệu 852k dòng trước khi có PR merge + backup + verify sample xanh.
