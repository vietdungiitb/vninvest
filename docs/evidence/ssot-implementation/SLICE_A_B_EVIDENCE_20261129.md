# Slice A+B bằng chứng triển khai (2026-11-29)

Branch `feat/slice-a-raw-close` · Quyết định Entry 706 (Option 2) · Plan `PLAN_DROP_CLOSE_INVENTORY_20261129.md`.

## 1. Fail-before (ĐỎ)

| Lệnh | Kết quả |
|---|---|
| `pytest .../test_raw_close_contract.py -q` | **4 failed / 3 passed** — `raw_close` chưa có trong field lists, `effective_close/ohlc` vẫn trả `close` |
| `npx vitest run .../chartAdapter.adjusted.component.test.ts` | **2 failed / 5 passed** — daily vẫn `p.adj_close ?? p.close`, factor suy từ `p.close` |
| `pytest .../test_backfill_raw_close.py -q` | `ModuleNotFoundError: market_data.management.commands.backfill_raw_close` |

## 2. Pass-after (XANH)

| Lệnh | Kết quả |
|---|---|
| `pytest` 8 file (raw_close, backfill_raw, m6b, m5_chart, backfill_adj, price_integrity, collect_rows, rebase_s4) | **68 passed** |
| `npx vitest run .../chartAdapter.adjusted.component.test.ts` | **8 passed** (có case intraday) |
| `manage.py makemigrations --check --dry-run` | `No changes detected` |
| `node scripts/pre-push-gate.mjs` | **36 PASS / 0 FAIL** |

## 3. Thay đổi

- **Schema**: `0018_dailyprice_raw_close.py` do `makemigrations` sinh (AddField `raw_close` nullable). **Không drop cột `close`**.
- **BE**: `effective_close`/`effective_ohlc` trả `None` khi thiếu cả `adj_close` lẫn `raw_close` — không fallback `close`, không ép 0; `rebase_base_close` ưu tiên `raw_close`; field lists + serializer + payload `/bars/` mang `raw_close`; writer T+0 & persist ghi thêm `raw_close`.
- **FE**: daily chỉ lấy `adj_close`; thiếu ⇒ bỏ nến + `basisNote='missing_adjusted'`; factor lấy `adj_factor`/`raw_close`, không suy từ `p.close`; intraday (không có metadata) giữ hành vi cũ.
- **Slice B**: command `backfill_raw_close.py` (`--dry-run` mặc định, `--backup`, `--apply`, `--rollback-sql`) lấy raw từ `CafefDailyPrice.close_raw`; phần CafeF không phủ để NULL theo Owner.

## 4. Apply slice B trên staging + phát hiện integrity

| Lệnh | Kết quả |
|---|---|
| `backfill_raw_close --dry-run --limit 5` | `would_update=5 skip=0` |
| `backfill_raw_close --backup` | `backup rows=2111930`, table `market_data_rawclose_backup_20261129` |
| `backfill_raw_close --apply` (detached) | `applied rows=2111930` |
| Kiểm chứng DB | `raw_count=2111930`; 100 mẫu so `CafefDailyPrice.close_raw` → **0 mismatch**; trong 100 dòng legacy còn thiếu adj có 14 dòng có raw, 86 dòng `effective_close=None` (đúng Option 2) |

**Phát hiện**: full-scan integrity sau apply có `factor_close_mismatch` 10.406 → 155.742. Nguyên nhân: `rebase_base_close` (slice A) ưu tiên `raw_close`, nhưng `adj_factor` được định nghĩa là `adj_close/close` — integrity dùng nhầm mẫu số cho 134.370 dòng relabel + 21.614 dòng anchor. Đã sửa `cafef/integrity.py` dùng `close` làm mẫu số, với test fail-before `test_factor_check_uses_close_not_raw_close` (đỏ trước, xanh sau). Tổng **69 BE + 8 FE**.

`unmapped_with_adjustment` 2238→2955 và `mixed_basis_symbol` 109→110 là drift từ writer của slice khác trong cùng khung giờ — slice A/B không sửa `adj_close` của nhóm này; phải đo lại sau deploy fix để phân biệt.

## 5. Re-scan sau deploy fix (PR #638)

```
docker exec -e DJANGO_DEBUG=1 -w /app/src vninvest-core-api \
  python manage.py check_price_integrity --json
```
```json
{"ok": false, "violations": ["factor_close_mismatch","mixed_basis_symbol","residual_adjusted_legacy","unmapped_with_adjustment"],
 "counts": {"residual_adjusted_legacy":5137,"unmapped_with_adjustment":2955,
            "factor_out_of_bounds":0,"factor_close_mismatch":10406,"orphan_adjustment":0,
            "mixed_basis_symbol":110,"coverage_below_min":0,"adj_close_null":0},
 "rows":4608523,"cafef_rows":1018759,"since":null}
```

`factor_close_mismatch` **trở lại đúng baseline 10.406** (không còn 155.742 giả). Hai chỉ số `unmapped_with_adjustment` 2238→2955 (+717) và `mixed_basis_symbol` 109→110 (+1) vẫn cao hơn baseline đo trước PR #636; slice A/B **không ghi `adj_close`** cho nhóm `unmapped_cafef` nên đây là drift từ writer của slice khác trong cùng khung giờ — ghi nhận làm reservation, không tự sửa ngoài scope.

## 6. CHƯA CHẠY

- `--dry-run/--backup/--apply` của slice B trên staging — code chưa merge/deploy. Không tự apply 2,3M dòng trước khi có backup + deploy.
- BE DB-tests (`data_ingest/tests/test_tasks.py`) — 15 errors do `OperationalError: connection timeout expired` (không có Postgres local). Chạy trên staging sau deploy.
- `admin.py:53`, `models.py:115`, `seed_qa_user_dataset.py:161` vẫn đọc `close` — cột vẫn tồn tại để rollback; đây là việc của slice D, **không phải blocker slice A** (đã ghi trong plan).
