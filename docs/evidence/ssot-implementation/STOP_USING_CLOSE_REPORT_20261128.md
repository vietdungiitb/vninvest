# Ngừng đọc trực tiếp `DailyPrice.close` — báo cáo slice (2026-11-28)

- **Branch/worktree:** `feat/stop-using-close` @ `D:\Mujoco Projects\wt\price-rebase-s2` (HEAD `71ac76b65`).
- **Phạm vi:** consumer runtime ngừng đọc `DailyPrice.close`; **không** xoá/không rename cột, **không** migration, **không** đổi `PRICE_ADJUSTED_DISPLAY` (đang = 1), **không** deploy/commit/push.
- **Nguồn gốc:** `docs/CODE_CHANGE_AUDIT_LEDGER.md` Entry 687–690 (blocker xoá close) + `docs/evidence/ssot-implementation/BLOCKER_DROP_CLOSE_20261128.md` §2.
- **Lessons áp dụng:** `[L-V04, L-007, L-001, L-A01]` — assert giá trị thật (không assert rỗng/None); thiếu DB ⇒ ghi `CHƯA CHẠY`; không commit file shared / không checkout hoàn tác.

## 1. Điểm tương thích duy nhất — `market_data/pricing.py`

| Dòng | Thay đổi |
|---|---|
| `:23,:29` | `DAILY_PRICE_VALUE_FIELDS` / `PRICE_AUDIT_VALUE_FIELDS` — **literal `'close'` chỉ còn nằm ở file này**; consumer dùng hằng số. |
| `:38` | `_field()` đọc được cả model instance lẫn dict `.values()`. |
| `:54` | `rebase_base_close()` — base re-apply hệ số: ưu tiên close thô (giữ idempotent), fallback `adj_close` khi close NULL. |
| `:64` | `effective_close()` — `adj_close` là SSOT; fallback `close` khi NULL; **bỏ `raise ValueError`**, trả `None` khi cả hai NULL. |
| `:81` | `effective_ohlc()` — trả `None` khi cả adj lẫn close đều None; adj có mà thiếu factor ⇒ suy `factor = adj_close/close`. |

Hành vi flag `unmapped_cafef` (R1) giữ nguyên; `PRICE_ADJUSTED_DISPLAY` không đổi. `adj_close` được ưu tiên ngay cả khi flag tắt — đây là hệ quả bắt buộc của "adj_close là giá hệ thống" và là lý do các test cũ assert raw close được cập nhật.

## 2. Consumer đã đổi (18 file, không commit)

| File | Đổi |
|---|---|
| `market_data/stock_mgmt_native_views.py` | `:602,:1648` query qua hằng số; `:618,:627,:1014,:1039,:1052,:1678,:1690,:1694-1695,:1915-1916,:2249,:4287` dùng `effective_close`; `:1277,:2169,:2297` bỏ ép `None→0`; `:4309` dùng `effective_ohlc` cho O/H/L/C cùng basis. |
| `market_serving/vnbroker_materializer.py` | `:108` reference price = `effective_close`; `:197,:203` query qua hằng số; `:238,:253,:255` fallback DB + trần/sàn dùng `effective_close`. |
| `market_serving/materializers.py` | `:84` query qua hằng số; `:107,:119` latest/previous close = `effective_close`, bỏ `or 0`. |
| `market_serving/native_views.py` | `:584-586` bucket price = `effective_close`. |
| `market_data/corporate_actions/adjustment.py` | `:33` `_prev_close()`, `:182,:189` dùng `effective_close` (adj SSOT); `:246` dùng `rebase_base_close` (tránh double-adjust khi chạy lại). |
| `market_data/cafef/integrity.py` | `:40` thêm `adj_close_null` vào `VIOLATION_CODES` (**không mark**, count luôn 0); `:89` factor check dùng base qua `rebase_base_close`; `:169` collector qua hằng số. |
| `data_ingest/tasks.py` | `:3784-3795` drift sentinel đọc `values(*DAILY_PRICE_VALUE_FIELDS)` + `effective_close`, bỏ dòng thiếu giá. Các `close` còn lại là **write-path** dữ liệu provider thô (giữ để rollback) — không phải consumer. |
| `advisory/views.py` | `:969` backtest price rows dùng `effective_close`. |
| `advisory/advisory_helpers.py` | `:235-238` đổi `None→0` thành `continue`. |
| `user_workspace/portfolio_analytics_views.py` | `:598` NAV dùng `effective_close`; `:632` benchmark, `:2938-2947` reference/latest, `:3592`, `:3923` sort, `:4594` exit price — đều qua helper/field adjusted, không ép 0. |
| `user_workspace/screener_helpers.py` | `:387-392` bỏ `None→0`, bỏ dòng có OHLC thiếu. |
| `service_ops/*` | **Không đổi** — audit không tìm thấy đọc trực tiếp `DailyPrice.close` (chỉ pass-through key `'close'` từ screener đã adjusted + `close()` là method đóng session). |
| `packages/web/src/adapters/chartAdapter.js` | `mapToBar`: close luôn `Number(p.adj_close)`, thiếu ⇒ `null` → bỏ nến; factor suy từ `adj_close/close` khi thiếu; `parseBars` lọc row thiếu adj trước khi tính basis. |
| 6 file test | Cập nhật assert theo adjusted price: `test_m6b_pricing_skip.py`, `test_price_integrity.py`, `test_m5_chart_points.py`, `test_ohlcv_bars_native_api.py`, `test_nav_basis_s6.py`, `test_m5b_nav_adjusted.py`; viết lại `chartAdapter.adjusted.component.test.ts`. |

## 3. Verify đã chạy

```
# BE (unit, không cần DB)
cd packages/core/backend
$env:DJANGO_DEBUG='1'; $env:DJANGO_TESTING='true'
$env:DJANGO_SETTINGS_MODULE='vninvest_core.settings'; $env:PYTHONPATH='src'
python -m pytest src/market_data/tests/test_m6b_pricing_skip.py \
  src/market_data/tests/test_price_integrity.py \
  src/market_data/tests/test_integrity_collect_rows.py \
  src/market_data/tests/test_m5_chart_points.py \
  src/market_data/tests/test_adjustment_service.py \
  src/user_workspace/tests/test_nav_basis_s6.py -q
=> 40 passed in 5.04s

# FE
cd packages/web
npx vitest run src/adapters/__tests__/chartAdapter.adjusted.component.test.ts
=> Test Files 1 passed (1) / Tests 5 passed (5)

# syntax
python -m py_compile <12 file backend đã sửa> => PY_COMPILE_OK
node --check packages/web/src/adapters/chartAdapter.js => NODE_CHECK_OK
```

**CHƯA CHẠY:** BE test có `TestCase`/DB (`test_ohlcv_bars_native_api.py`, `test_price_basis_s6.py`, `test_m5b_nav_adjusted.py`, `test_corporate_action_adjustment.py`, `test_stock_management_native_api.py`, advisory/screener DB tests) — không có Postgres local (`127.0.0.1:5432/5433` đều closed); SQLite chết ở migration `9000_auth_user_email_ci_unique.py:60` (`no such function: array_agg`). Không đẩy code lên VPS vì slice cấm deploy.

## 4. Còn sót đọc `close` trực tiếp (ngoài scope đã audit — báo coordinator)

Lệnh tái hiện:
```
grep -rnE "values_list\('close'|values\([^)]*'close'|\.close\b|\['close'\]" packages/core/backend/src --include=*.py
```

- `market_data/management/commands/price_migration_diff.py:46` — command ops đọc `r['close']` để diff migration.
- `market_data/management/commands/anchor_a_relabel.py:51` — **writer** `adj_close = close`.
- `market_data/cafef/rebase.py:77`, `market_data/cafef/fallback.py:104` — writer/fallback lấy raw từ provider.
- `user_workspace/management/commands/seed_qa_user_dataset.py:154,161` — seed QA đọc `values("symbol","close")`.
- `market_data/vnbroker_adapter.py:514-517,633-636,761,958` — raw quote từ provider (không phải `DailyPrice`).
- `data_ingest/tasks.py:733,834,849,3704` — write-path raw provider (giữ cột close để rollback).
- `stock_mgmt_native_views.py:2051,2150,4212` — `IntradayBar.close` (model khác, không có `adj_close`).
- Test fixtures tạo `DailyPrice(close=...)` là dữ liệu, không phải consumer.

## 5. Reservation — đã đóng sau B8 audit

B8 audit vòng 1 cho **NEED_REVISION** (4 objection); coordinator đã sửa và re-audit vòng cuối cho **AGREE / 0 objection**:

1. **Intraday rỗng — ĐÃ ĐÓNG**: `chartAdapter.js` chỉ lọc `adj_close` khi payload có metadata adjusted (`hasAdjMetadata`); `IntradayBar` không có field này nên giữ nguyên `p.close`. `mapToBar` dùng `p.adj_close ?? p.close`.
2. **NAV double-count SPLIT — ĐÃ ĐÓNG**: `portfolio_analytics_views.py:596-601` giữ guard `deltas is not None → rebase_base_close(p)`; `test_nav_basis_s6.py` hoàn nguyên kỳ vọng `10000/12000` (value-preserving). Flag-off `test_m5b_nav_adjusted.py` đổi `42750→17940` có rationale: Owner chốt `adj_close` là giá hệ thống, flag off không quay về raw.
3. **Trộn basis hệ số — ĐÃ ĐÓNG**: `adjustment.py:33,183,190,247` dùng统一 `rebase_base_close`, khớp `apply_adjustments:247`.
4. **FE flag-off lệch basis — ĐÃ ĐÓNG**: `scale = factor` luôn; test FE ghim `open=18044.9122804`.
5. **Conflict marker ledger — ĐÃ DỌN**: bỏ 3 dòng marker, đổi duplicate Entry 683 thành 695.

## 6. Kết quả verify

- BE unit: **38 passed** (5 file: pricing, integrity, chart points, adjustment, nav basis s6).
- FE: **5/5 passed** (`chartAdapter.adjusted.component.test.ts`).
- BE DB-tests (`test_m5b_nav_adjusted.py`): **CHƯA CHẠY** — `psycopg.ConnectionTimeout` (không có Postgres local). Phải chạy trên VPS staging trước khi merge.
- `pre-push-gate`: 36 PASS · B8 audit: **AGREE**.

## 7. Next steps / owner

- Chạy BE DB-tests trên VPS staging (`deploy-staging.sh --verify`) — slice này **không tự deploy**.
- Backfill ~930k dòng `adj_close=NULL` là slice riêng (Phase B); cột `close` giữ lại để rollback.
