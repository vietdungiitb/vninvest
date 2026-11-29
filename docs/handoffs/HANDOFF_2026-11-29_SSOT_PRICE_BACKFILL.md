# Handoff 2026-11-29 — SSOT giá: deploy, backfill adj_close, mở slice xoá close

- **Trạng thái**: step 1 + 2 `done`; step 3 `in-progress` (mới plan/consensus, chưa đổi schema).
- **PR đã merge**: #628 (code backfill), #630 (evidence apply), #632 (inventory + plan). Ledger Entry 700/701/703/704 (+ 702→705 sau merge).

## Kết quả + evidence

1. **Deploy staging**: migration `0016` của agent khác chạy ~30 phút làm core-api unhealthy; không sửa migration của người khác. Retry sau khi xong → `deploy-staging.sh --verify` xanh (13 container, health 2xx, 0 restart). Evidence `STAGING_DEPLOY_BLOCKED_20261129.md`.
2. **BE DB-tests**: `manage.py test user_workspace.tests.test_m5b_nav_adjusted --noinput` **3/3 OK** (host DB đổi `pgbouncer:6432` → `core-db:5432` để tạo test DB; image không có pytest).
3. **Backfill**: `--verify-sample` PASS (`matched=30/30`, `within=29/30`, SMA trượt 1/10); `--backup rows=852155`; `--apply` ghi **787.904 dòng / 854 mã**, còn **64.251 dòng / 53 mã** giữ NULL. So backup `adj_close<>close=0`; 100 mã random value mismatch 0. Integrity full-scan counts **y hệt baseline**, không violation mới (baseline `ok=false` có sẵn). Evidence `BACKFILL_IMPLEMENTATION_EVIDENCE_20261129.md`, `LEGACY_ADJUSTED_ORACLE_20261129.md`.
4. **Slice xoá close**: inventory **322 hit** sinh bằng lệnh (`CLOSE_USAGE_INVENTORY_20261129.txt`); plan A→B→C→D tại `PLAN_DROP_CLOSE_INVENTORY_20261129.md`, B3 audit **PASS** sau 3 vòng. Chưa đổi schema/code.

## Cập nhật cuối ngày (sau quyết định Entry 706)

- Owner/auditor độc lập chốt **Option 2**: không fetch provider cho 53 mã; `pricing.py`/FE phải fail-closed thật (`PR #634`).
- Slice A+B (`PR #636`): thêm `raw_close` nullable (migration `0018`), `effective_close/ohlc` trả `None` khi thiếu cả adj+raw, FE bỏ nhánh `p.close` + nhãn `missing_adjusted`, command `backfill_raw_close`. 68 BE + 8 FE + B8 PASS.
- Slice B apply staging: **2.111.930 dòng** raw được backfill, 0 mismatch trong 100 mẫu đối chiếu CafeF; backup `market_data_rawclose_backup_20261129` + rollback SQL.
- Fix integrity (`PR #638`): `factor_close_mismatch` tăng giả 155.742 do dùng `raw_close` làm mẫu số; sửa về `close` → re-scan về đúng baseline 10.406. 69 BE + 8 FE.
- Reservation: `unmapped_with_adjustment` +717, `mixed_basis_symbol` +1 so baseline trước PR #636 — drift từ writer slice khác, chưa tự sửa.

## Slice D hoàn tất (Entry 715–717)

- Code: xoá field `close`, migration `0019` do Django sinh + RunPython guard backup, ops command `backup_close_before_drop` (checksum + ACCESS EXCLUSIVE + rollback SQL), serializer alias `close = adj_close`, factor/trần-sàn theo adjusted.
- B8 audit PASS sau 3 objection. 74 BE + 8 FE local; 25/25 BE DB-test trên staging.
- Cutover staging: backup 4.608.523 dòng → deploy (`PR #643`) → migration 0019 apply → cột `close` biến mất. Fix `PR #644` đưa `factor_close_mismatch` về 0, không violation mới.
- Cột `close` tại DB staging **đã xoá**; để restore dùng `market_data_close_backup_final_20261129` + rollback SQL.

## Next steps / owner

1. **Owner chốt 53 mã còn `adj_close=NULL`**: raw CafeF chỉ phủ 297/2000 mẫu (~15%) — fetch provider basis riêng hay chấp nhận không hiển thị. Đây là điều kiện mở slice D (drop cột).
2. Slice A (thêm `raw_close`, đổi reader/writer/FE, giữ `close`) đã có plan + AC + lệnh test riêng; có thể triển khai sau khi owner xác nhận ưu tiên.
3. Không drop cột `close` khi chưa có backup + A/B/C xong; `close` hiện là fallback duy nhất trong `pricing.py`.
