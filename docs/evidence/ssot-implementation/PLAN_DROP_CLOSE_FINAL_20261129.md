# Slice D — xoá `DailyPrice.close` (2026-11-29)

**Lessons áp dụng: [L-001, L-002, L-M01, L-M02, L-V02, L-V04]** · Kế thừa Entry 706/708/710/711 · Branch `feat/drop-close-final`.

## 1. Điều kiện đã đạt

- Option 2 chốt (Entry 706): 53 mã giữ `adj_close=NULL`, fail-closed có nhãn.
- Slice A/B xong (Entry 708/710): `raw_close` nullable, backfill 2.111.930 dòng, `effective_close/ohlc` không fallback `close`, FE bỏ nhánh raw.
- Integrity re-scan về baseline 10.406 (Entry 711).
- **Nguyên tắc Owner (đã chốt)**: trần/sàn và hệ số bản chất là adjusted price, phải khớp nến hiển thị ⇒ **không dùng raw làm base hệ số nữa**.
- Phản chứng thị trường đã có tại `LEGACY_ADJUSTED_ORACLE_20261129.md:13-22`: TPB 2022-01-04 raw `42750` vs provider adjusted `16723.81`/DB `17940`; dùng raw làm base cho nến adjusted sẽ nhảy basis. Trần/sàn phải lấy `effective_close` cùng basis nến.
- **Định nghĩa lại hệ số**: `rebase_base_close()` trả `adj_close` (base đã adjusted tới `base_as_of`); chỉ áp `factor` cho sự kiện có `ex_date > base_as_of` (`D-01 vintage`, `adjustment.py:119-140`). Không dùng `close` cũng không dùng `raw_close` làm base — tránh double-adjust.
- **Đường ghi phải khớp pure function**: `apply_adjustments` (`adjustment.py:235-250`) hiện dùng `ex_date > price.date` (không có vintage). Đổi ngưỡng thành `base_as_of or price.date` trước khi nhân `product`; test idempotency: chạy 2 lần ⇒ lần 2 **0 UPDATE** (không double-adjust sự kiện cũ).
- `vnbroker_materializer.py:108` bỏ fail-open `or close`; `backfill_ceiling_floor.py:32` đổi `prev_daily.close` → helper `effective_close`.

## 2. Baseline đo thật (staging, 2026-11-29)

| Nhóm | tổng | có raw_close | có adj_close |
|---|---:|---:|---:|
| `vnbroker_fallback`/anchor | 2.652.538 | 912.824 | 2.652.538 |
| `cafef` | 1.018.759 | 1.018.759 | 1.018.759 |
| `vnbroker_legacy`/relabel | 787.904 | 170.413 | 787.904 |
| `unmapped_cafef` | 79.502 | 0 | 2.955 |

`adj_close` có mà `raw_close` NULL: **2.365.204 dòng** — không dùng raw làm nguồn bắt buộc; helper suy factor phải fallback về `adj_close` (factor=1), không kế thừa `close`.

## 3. Consumer `close` còn lại (inventory Entry 704)

| File | Hiện tại | Đổi thành |
|---|---|---|
| `pricing.py` `DAILY_PRICE_VALUE_FIELDS`, `PRICE_AUDIT_VALUE_FIELDS`, `rebase_base_close`, `effective_ohlc` | fallback `close` | base hệ số = `adj_close`; bỏ `close` khỏi field lists |
| `market_data/cafef/integrity.py:96` | mẫu số factor = `close` | mẫu số = `raw_close` → `close` (khi còn) → **None**; khi không có base độc lập thì **bỏ qua** `factor_close_mismatch` (ghi reservation), KHÔNG thay bằng `adj_factor != 1` — giữ nguyên khả năng phát hiện factor sai ở ~2,1M dòng có raw |
| `market_serving/session_facts_engine.py:532,585,630` | `ref_close=float(daily.close)` | `effective_close(daily)` |
| `backfill_ceiling_floor.py:32` | `prev_daily.close` | `effective_close(prev_daily)` |
| `cafef/rebase.py:78` | `row.close` | `raw_close or adj_close` |
| `market_data/admin.py:53` `list_display` | `'close'` | `'raw_close'` |
| `models.py:115` `__str__` | `self.close` | `self.raw_close or self.adj_close` |
| `seed_qa_user_dataset.py:161` `.values("symbol","close")` | `close` | `raw_close` |
| Writer `data_ingest/tasks.py:740`, `price_migration_persist.py:184`, ops commands | ghi `close` | bỏ ghi `close` |
| `serializers.py:23` | model field `'close'` | `SerializerMethodField('close')` trả `adj_close` — giữ key payload cho mọi client (kể cả FE cũ) |

## 4. Migration + ops

- `RemoveField close` do `makemigrations` sinh (không tự đặt số); kiểm leaf nodes trước commit.
- **Ops backup** — lệnh: `docker exec -e DJANGO_DEBUG=1 -w /app/src vninvest-core-api python manage.py backup_close_before_drop --backup` (command mới trong slice này, `--dry-run` mặc định, `--apply`, `--stats`, `--rollback-sql`). Bảng `market_data_close_backup_final_20261129` lưu `id, close, adj_close, price_source, adj_basis, raw_close`; in `row_count + sum(id) + sum(close)`. `--apply` của migration **từ chối** nếu backup thiếu/count lệch.
- **Lock consistency**: trong `--apply` mở `transaction.atomic()` + `LOCK TABLE market_data_dailyprice IN ACCESS EXCLUSIVE MODE` ngay trước lệnh backup rồi giữ tới khi DROP xong (maintenance window, table rewrite 4,6M dòng). Không có lock ⇒ halt.
- Rollback: `--rollback-sql` in `ALTER TABLE market_data_dailyprice ADD COLUMN close ...; UPDATE ... FROM backup ...;` (hoặcDB snapshot).
- Không đổi flag `PRICE_ADJUSTED_DISPLAY=1`.

## 5. AC

- **AC1**: model không còn field `close`; `makemigrations --check` sạch; payload `/bars/`, serializer vẫn trả key `close` = `adj_close`.
- **AC2**: grep inventory sau đổi — không còn query/ghi cột `close` (trừ backup/rollback SQL và alias payload).
- **AC3**: trần/sàn + hệ số dùng adjusted. Lệnh: `python -m pytest packages/core/backend/src/market_data/tests/test_drop_close_contract.py -q` — `test_reference_price_uses_effective_close` (`ref == Decimal('17940')`, không phải raw `42750`), `test_ceiling_floor_follow_adjusted`, `test_serializer_keeps_close_key`, **`test_apply_adjustments_idempotent_with_vintage`** (chạy 2 lần ⇒ lần 2 `0 UPDATE`), **`test_integrity_skips_factor_without_base`** (không có raw/close ⇒ không mark; có raw + factor sai ⇒ vẫn mark). Ngưỡng: chênh 0.
- **AC4**: TDD fail-before (3 test trên đỏ trên code cũ); gate 36 PASS; FE test xanh.
- **AC5**: staging deploy + backup ops + verify integrity full-scan counts không tăng; **không tự DROP trước khi backup có row-count khớp**.

## 6. SCOPE / LIMIT / STOP

~12 file BE + 1 FE + migration + test + evidence. LIMIT 3 vòng audit. STOP nếu test NAV/contract đỏ không có rationale trung thực, hoặc backup count lệch.
