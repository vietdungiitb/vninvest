# Verify slice S1+S2 — realtime price gốc + stale trung thực (2026-11-30)

Branch `feat/realtime-price-s1s2` · Plan `PLAN_REALTIME_S1S2_20261130.md` · Entry 740.

## 1. Fail-before

- `pytest .../test_vnbroker_batch_symbol_filter.py` trước khi sửa: `ImportError: cannot import name 'filter_fetchable_symbols'`.
- Code cũ `vnbroker_materializer.py:287` `'stale': False`, `:285` `'market_status': 'open'` cứng dù `live=0`.
- Probe staging: 1.942 symbol → VCI fail `Invalid derivative or bond symbol`; regex `fullmatch` giữ 1.498, bỏ 444, **0 mã StockProfile bị cắt**.

## 2. Fix

- **S1**: helper `filter_fetchable_symbols` (regex `^[A-Z]{2,3}[0-9]{0,2}$` + **fullmatch**, sort, dedup) trong `vnbroker_adapter.py`; guard tại `fetch_price_board_snapshots_batch` trước `fetch_multiple`; cùng filter ở 5 call-site: `data_ingest/tasks.py` (`_get_default_global_registry_symbols`), `service_ops/tasks.py` (`_fetch_symbols_from_provider`), `service_ops/dataops_market_data.py` (`select_market_data_queue_tier_symbols`), `market_serving/realtime_prefetch.py` (`_collect_universe_symbols`), `market_serving/vnbroker_materializer.py` (`_normalize_target_symbols`). Guard adapter là SSOT chặn mọi caller khác.
- **S2**: `stale = live is None`, `market_status = SymbolSnapshot.MarketStatusChoices.OPEN if live else CLOSED`; `_SNAPSHOT_COMPARE_FIELDS` đã có cả 2 ⇒ bulk upsert cập nhật row cũ. Không đổi FE (badge đã có), không đụng S3 fallback.

## 3. Gate

| Lệnh | Kết quả |
|---|---|
| `pytest .../test_vnbroker_batch_symbol_filter.py -q` | **3 passed** (filter, control 676 mã hợp lệ, provider chỉ nhận `['NT2','TPB']`) |
| `node scripts/pre-push-gate.mjs` | **36 PASS / 0 FAIL** |
| `node packages/web/scripts/check-multi-agent.mjs` | 0 lỗi, 0 trùng số migration |
| `makemigrations --check --dry-run` | No changes detected |
| `py_compile` 5 file BE | exit 0 |

## 4. Sau deploy staging (PR #684)

| Kiểm chứng | Kết quả |
|---|---|
| `manage.py test market_serving.tests.test_queue_recovery_snapshot_bulk --noinput --keepdb` (DB riêng `vninvest_core_keytest`) | **Ran 6 tests — OK** (gồm stale/closed, live/open, dedup stale alert) |
| Probe shell `materialize_symbol_snapshot_from_vnbroker(['TPB'])` (live có giá) | `updated=1`, snapshot `12150.00 / stale=False / open` — đúng |
| Probe shell patch batch `{}` (live=0) | `updated=1`, snapshot `12150.00 / **stale=True** / **closed**` — S2 chứng minh end-to-end |
| Khôi phục staging | chạy lại materializer bình thường → `stale=False / open` |

`fetched_at` **không đổi** giữa các lần (materializer không ghi field; `auto_now` chỉ chạy khi row được save qua ORM khác) — đúng cảnh báo false-green của review, không dùng làm gate.

## 5. CHƯA CHẠY

- So sánh giá TPB trước/sau 5 phút **trong giờ giao dịch** (thời điểm probe là ngoài giờ, VCI trả đúng 12150). Không báo PASS cho phép đo này.
- HTTP probe endpoint có auth — không chạy; contract được khóa bằng DB test + shell probe.
