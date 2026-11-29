# Handoff 2026-11-29 — SSOT giá: deploy, backfill adj_close, mở slice xoá close

- **Trạng thái**: step 1 + 2 `done`; step 3 `in-progress` (mới plan/consensus, chưa đổi schema).
- **PR đã merge**: #628 (code backfill), #630 (evidence apply), #632 (inventory + plan). Ledger Entry 700/701/703/704 (+ 702→705 sau merge).

## Kết quả + evidence

1. **Deploy staging**: migration `0016` của agent khác chạy ~30 phút làm core-api unhealthy; không sửa migration của người khác. Retry sau khi xong → `deploy-staging.sh --verify` xanh (13 container, health 2xx, 0 restart). Evidence `STAGING_DEPLOY_BLOCKED_20261129.md`.
2. **BE DB-tests**: `manage.py test user_workspace.tests.test_m5b_nav_adjusted --noinput` **3/3 OK** (host DB đổi `pgbouncer:6432` → `core-db:5432` để tạo test DB; image không có pytest).
3. **Backfill**: `--verify-sample` PASS (`matched=30/30`, `within=29/30`, SMA trượt 1/10); `--backup rows=852155`; `--apply` ghi **787.904 dòng / 854 mã**, còn **64.251 dòng / 53 mã** giữ NULL. So backup `adj_close<>close=0`; 100 mã random value mismatch 0. Integrity full-scan counts **y hệt baseline**, không violation mới (baseline `ok=false` có sẵn). Evidence `BACKFILL_IMPLEMENTATION_EVIDENCE_20261129.md`, `LEGACY_ADJUSTED_ORACLE_20261129.md`.
4. **Slice xoá close**: inventory **322 hit** sinh bằng lệnh (`CLOSE_USAGE_INVENTORY_20261129.txt`); plan A→B→C→D tại `PLAN_DROP_CLOSE_INVENTORY_20261129.md`, B3 audit **PASS** sau 3 vòng. Chưa đổi schema/code.

## Next steps / owner

1. **Owner chốt 53 mã còn `adj_close=NULL`**: raw CafeF chỉ phủ 297/2000 mẫu (~15%) — fetch provider basis riêng hay chấp nhận không hiển thị. Đây là điều kiện mở slice D (drop cột).
2. Slice A (thêm `raw_close`, đổi reader/writer/FE, giữ `close`) đã có plan + AC + lệnh test riêng; có thể triển khai sau khi owner xác nhận ưu tiên.
3. Không drop cột `close` khi chưa có backup + A/B/C xong; `close` hiện là fallback duy nhất trong `pricing.py`.
