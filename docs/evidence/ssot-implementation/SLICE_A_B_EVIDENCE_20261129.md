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

## 4. CHƯA CHẠY

- `--dry-run/--backup/--apply` của slice B trên staging — code chưa merge/deploy. Không tự apply 2,3M dòng trước khi có backup + deploy.
- BE DB-tests (`data_ingest/tests/test_tasks.py`) — 15 errors do `OperationalError: connection timeout expired` (không có Postgres local). Chạy trên staging sau deploy.
- `admin.py:53`, `models.py:115`, `seed_qa_user_dataset.py:161` vẫn đọc `close` — cột vẫn tồn tại để rollback; đây là việc của slice D, **không phải blocker slice A** (đã ghi trong plan).
