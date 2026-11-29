# Slice D — bỏ `DailyPrice.close`: báo cáo triển khai (2026-11-29)

**Phạm vi**: branch `feat/drop-close-final` (worktree `wt/price-rebase-s2`), theo
`PLAN_DROP_CLOSE_FINAL_20261129.md` (B3 PASS). **KHÔNG commit / KHÔNG push / KHÔNG deploy /
KHÔNG đổi flag.** Trạng thái: code xong, chưa merge; DB-test chưa xác minh (thiếu Postgres).

## 1. Thay đổi đã thực hiện

| File | Thay đổi |
|---|---|
| `market_data/models.py` | Xoá field `close` khỏi `DailyPrice`; `__str__` → `raw_close or adj_close`. |
| `market_data/migrations/0019_remove_dailyprice_close.py` | Do `makemigrations` sinh (`RemoveField`), phụ thuộc `0018_dailyprice_raw_close`. **Leaf duy nhất, không conflict.** |
| `market_data/pricing.py` | Bỏ `close` khỏi 2 field list; `rebase_base_close()` = `adj_close` (D-01, không raw/close); `effective_ohlc()` suy factor từ `adj_factor` hoặc `adj_close/raw_close`, fallback `adj_close` (factor=1), trả `None` khi thiếu cả adj lẫn raw; `effective_close()` giữ nguyên adj→raw→None. |
| `market_data/cafef/integrity.py` | Base đối chiếu factor = `raw_close` nếu có, else `None` ⇒ **skip** `factor_close_mismatch` (không thay bằng `adj_factor != 1`); vẫn mark khi có raw + factor sai. |
| `market_data/corporate_actions/adjustment.py` | `apply_adjustments`: ngưỡng `ex_date > (base_as_of or price.date)`, ghi `base_as_of` sau khi áp, equality-guard + không reset khi vintage đã phản ánh sự kiện ⇒ **idempotent**. |
| `market_data/serializers.py` | `close = SerializerMethodField()` trả `adj_close` — giữ key payload cho FE/consumer cũ. |
| `market_data/admin.py` | `list_display`: `close` → `raw_close`. |
| `market_data/cafef/rebase.py` | `build_series`: `row.close` → `raw_close or adj_close`. |
| `backfill_ceiling_floor.py` (root) | `prev_daily.close` → `effective_close(prev_daily)` + bỏ dòng khi `None`. |
| `market_serving/vnbroker_materializer.py` | Bỏ fail-open `or close` — trần/sàn lấy `effective_close`, skip ticker khi thiếu. |
| `market_serving/session_facts_engine.py` | Thêm helper `_ref_close()` dùng `effective_close`; thay 3 chỗ `float(daily.close)`. |
| `user_workspace/.../seed_qa_user_dataset.py` | `.values('close')` → `raw_close/adj_close/price_source` + `effective_close`. |
| `data_ingest/tasks.py` | Bỏ ghi `close` ở writer T+0; `.values('close')` → `raw_close`; SimpleNamespace CafeF dùng `raw_close` để `build_series`/`assert_integrity` vẫn có base. |
| `market_data/.../price_migration_persist.py` | Bỏ `close` khỏi `LEGACY_FIELDS`/`WRITE_FIELDS` và constructor `DailyPrice`. |
| `market_data/.../backfill_adj_close_legacy.py`, `anchor_a_relabel.py`, `backfill_raw_close.py` | Lệnh backfill lịch sử: đọc/ghi checksum qua `raw_close`/`adj_close`, không đụng cột đã xoá. |
| `market_data/.../backup_close_before_drop.py` | **Command mới**: `--dry-run` mặc định, `--backup`, `--stats`, `--apply`, `--rollback-sql`; backup `market_data_close_backup_final_20261129` (`id, close, adj_close, price_source, adj_basis, raw_close`); in `row_count + sum(id) + sum(close)`; `LOCK TABLE ... ACCESS EXCLUSIVE` trong transaction; **từ chối apply khi count/sum lệch**; rollback SQL `ADD COLUMN` + `UPDATE ... FROM backup`. |
| Test | `test_drop_close_contract.py` bổ sung 5 test (rebase=adj, ref price, trần/sàn, idempotency 0 UPDATE, integrity skip-base); fixture `test_price_integrity.py` / `test_integrity_collect_rows.py` / `test_m6b_pricing_skip.py` cập nhật theo semantics mới. |
| Docs hệ thống | `01.01`, `06.01`, `_meta/claims.json`, regen `06.02` + `inventory.json` + `freshness-report.md`: 157 → **158 migration** (do migration mới). |

## 2. Kết quả gate (chạy thật)

| Gate | Kết quả |
|---|---|
| `pytest test_drop_close_contract.py -q` | **8/8 PASS** |
| `pytest` 6 file integrity/pricing/contract | **67/67 PASS** |
| `pytest test_corporate_action_adjustment.py -q` | **CHƯA CHẠY** — 9 error ở setup: `sqlite3.OperationalError: no such function: array_agg` (không có Postgres local; cổng 5432/5433 đều đóng). |
| `npx vitest run src/adapters/__tests__/chartAdapter.adjusted.component.test.ts` | **8/8 PASS** |
| `python manage.py makemigrations --check --dry-run` | `No changes detected`, exit 0 |
| `node docs/.../check-system-design.mjs --check` | `SACH — exit 0` (sau khi regen docs 158) |
| `node scripts/pre-push-gate.mjs` | Lần đầu **1 FAIL / 35 PASS** (`system-design` drift 157→158). Đã sửa tài liệu + regen; chạy lại: **36 PASS / 0 SKIP / 0 FAIL**, exit 0. |

Lệnh tái tạo (từ `packages/core/backend`, với `$env:DJANGO_DEBUG='1'; $env:DJANGO_ALLOWED_HOSTS='localhost,127.0.0.1'`):
`python -m pytest src/market_data/tests/test_drop_close_contract.py -q`.

## 3. Inventory `close` còn lại (không phải cột DailyPrice)

- **Hợp lệ / cố ý**: payload alias `close` trong `serializers.py` (= `adj_close`), `IntradayBar.close`,
  `CafefDailyPrice.close_raw`, dict provider `'close'`, docstring lịch sử, backup/rollback SQL trong
  `backup_close_before_drop.py`.
- **Fixture test DB còn truyền `close=` vào `DailyPrice(...)`** (sẽ raise `TypeError` khi chạy có
  Postgres): `market_data/tests/` (`test_corporate_action_adjustment.py`, `test_global_symbol_coverage.py`,
  `test_corporate_action_models.py`, `test_corporate_action_sync_task.py`, `test_bulk_technicals_cache.py`,
  `test_ohlcv_bars_native_api.py`, `test_price_basis_s6.py`, `test_rebase_bulkfetch_s4.py`,
  `test_stock_management_native_api.py`, `test_whale_cvd_full_tf.py`), `data_ingest/tests/`,
  `market_serving/tests/`, `user_workspace/test_*` và `service_ops/tests/`. **Không sửa trong slice này**
  (không có DB để verify; nằm ngoài 12 file BE của plan). Cần sweep riêng khi có Postgres.

## 4. Rủi ro / reservation

1. **Điều phối migration ↔ ops**: `--apply` của `backup_close_before_drop` đã DROP cột dưới lock;
   migration `0019` (RemoveField) phải được đánh dấu applied bằng `migrate --fake` sau đó, hoặc chạy
   migration thay vì `--apply` (khi đó mất checksum guard). Cần owner chốt thứ tự trước maintenance window.
2. **`market_serving/migrations/0003...:37`** (migration cũ, chưa sửa) đọc `previous_daily.close` và
   **không khai dependency vào `market_data`** — trên DB mới, nếu `0019` chạy trước thì RunPython này
   lỗi. Không sửa migration đã chạy; cần đánh giá trong cutover.
3. **`rebase_base_close()` giờ trả `adj_close`**: dòng legacy không có `adj_close` (~0,93M theo Entry 711)
   sẽ không được áp hệ số — đúng thiết kế D-01 nhưng cần xác nhận với dữ liệu staging.
4. **Chưa verify staging**: backup ops + full-scan integrity sau DROP **CHƯA CHẠY**. Cột `close` mới xoá ở
   code, DB staging vẫn còn cột cho tới khi chạy ops/migration.

## 4b. B8 audit v1 → đã đóng (verdict PASS)

| Objection | Fix |
|---|---|
| `tasks.py:850` `update_fields` còn `'close'` | đổi sang `'raw_close'` + test khóa |
| `tasks.py:3708` integrity dict lấy `row.close` (SimpleNamespace không có) | `'raw_close': getattr(row, 'raw_close', None)` |
| migration `0019` DROP không guard backup | thêm `RunPython(_guard_backup_before_drop)` trước `RemoveField`: bảng backup thiếu/count lệch ⇒ halt; DB rỗng ⇒ bỏ qua |

Thêm `@property close → raw_close` trên `DailyPrice` (KHÔNG phải field) để ~20 file test DB vẫn tạo
`DailyPrice(close=...)` mà không khôi phục cột. `makemigrations --check` vẫn sạch.

Gate cuối: **74 BE + 8 FE passed**, `pre-push-gate` 36 PASS, B8 **PASS**.

## 4c. Cutover thật trên staging (2026-11-29)

| Bước | Kết quả |
|---|---|
| Backup trước deploy (SQL trực tiếp) | `4.608.523` dòng, `sum(id)=52877161333439`, `sum(close)=80312253554.16` |
| Deploy (`PR #643`) | entrypoint chạy migration `0019` có guard → `showmigrations`: `0019 [X]`; API healthy |
| Kiểm chứng DB | `close` column = **None** (đã xoá); `raw_close=2.111.930`, `adj_close=4.467.725` |
| Integrity full-scan sau DROP (trước fix) | `factor_close_mismatch=155.742` false-positive → fix Entry 716 |
| Deploy fix `PR #644` + re-scan | `factor_close_mismatch=0`; violations còn lại `residual_adjusted_legacy=5137`, `unmapped_with_adjustment=2955`, `mixed_basis_symbol=110` — **không có violation mới** |
| BE DB-test staging (host `core-db:5432`) | **25/25 OK** (`drop_close_contract`, `m5_chart_points`, `rebase_s4`, `m5b_nav_adjusted`) |
| `test_price_integrity` qua Django runner | `ModuleNotFoundError: pytest` trong image — lỗi môi trường, đã chạy bằng pytest local (32 passed) |

Payload key `close` được khóa bằng unit test serializer (`DailyPriceSerializer` trả `close = adj_close`); probe HTTP trực tiếp bị 401/400 do thiếu auth/params nên **CHƯA CHẠY** ở lớp endpoint.

## 5. Next steps / owner

- Coordinator: deploy -> `backup_close_before_drop --backup` -> so checksum -> maintenance window ->
  `backup_close_before_drop --apply` (giữ ACCESS EXCLUSIVE) -> `manage.py migrate --fake market_data 0019`.
  **Không** chạy `migrate` thường trước khi có backup.
- Chạy full BE DB-test trên staging (có Postgres) để đóng mục CHƯA CHẠY ở bảng gate.
- Không tự DROP trong slice code này.
