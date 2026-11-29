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

## 6. Staging verify-sample + backup (sau PR #628 merge/deploy)

| Lệnh | Kết quả |
|---|---|
| `docker exec … manage.py backfill_adj_close_legacy --verify-sample` | `matched=30/30 within_tolerance=29/30 skipped_symbols=1/10 ['SMA']` → **PASS** |
| `docker exec … manage.py backfill_adj_close_legacy --backup` | `backup rows=852155 table=market_data_adjclose_legacy_backup_20261129` |
| `docker exec … manage.py backfill_adj_close_legacy --rollback-sql` | `UPDATE market_data_dailyprice d SET adj_close=b.adj_close, … FROM market_data_adjclose_legacy_backup_20261129 b WHERE d.id=b.id;` |

Lần `--apply` đầu bị ngắt khi SSH rơi: log có `apply_verification: matched=907/907 within_tolerance=854/907 skipped_symbols=53/907` (5,84% ≤10% ⇒ không halt), nhưng DB kiểm chứng `legacy_null=852155`, `relabelled=0` — **0 dòng được ghi**. Lần chạy lại dùng `nohup` detached trên VPS.

## 7. Apply thật trên staging (kết quả cuối)

Hai lần chạy `--apply` (lần đầu SSH rơi nhưng process vẫn chạy tiếp, lần thứ hai chạy detached) — log thật:

```
apply_verification: matched=907/907 within_tolerance=854/907 skipped_symbols=53/907 [...]
applied rows=787904 skipped_symbols=53          # /tmp/apply_adj.log
applied rows=4680  skipped_symbols=53           # /tmp/apply_adj2.log (phần còn lại)
```

Trạng thái DB sau apply (truy vấn thật):

| Kiểm chứng | Kết quả |
|---|---|
| `adj_basis='vnbroker_legacy_relabel'` | **787.904 dòng / 854 mã** |
| `vnbroker_legacy` còn `adj_close=NULL` | **64.251 dòng / đúng 53 mã bị loại** (SMA, AFX, …, 5,84% ≤10%) |
| So với backup: `adj_close <> b.close` | **0 dòng** — giá hiển thị không đổi |
| 100 mã random: value mismatch / `price_source` / `adj_factor` | `0` / `vnbroker_legacy` / `Decimal('1')` |
| Integrity **full scan sau apply** | counts **y hệt baseline**: `residual_adjusted_legacy=5137`, `unmapped_with_adjustment=2238`, `factor_close_mismatch=10406`, `mixed_basis_symbol=109` — **không violation mới** (`ok=false` là từ trước) |

Lưu ý: baseline `adj_close_null=0` dù có dòng NULL — reservation cũ, không dùng làm gate.

## 8. Kết luận

Step 1 (deploy + BE DB-tests) và step 2 (backfill 787.904 dòng, có backup + verify + rollback) **đã xong**. Step 3 (xoá cột `close`) vẫn chưa mở — cần slice mới với inventory đầy đủ; cột `close` hiện vẫn là fallback duy nhất trong `pricing.py`.
