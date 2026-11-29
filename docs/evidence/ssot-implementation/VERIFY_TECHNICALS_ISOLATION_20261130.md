# Đóng test technicals/bulk — root cause test isolation (2026-11-30)

Audit độc lập: `docs/AUDIT_TECHNICALS_BULK_TEST_ISOLATION_20261130.md` (trên worktree `feat/broker-config-r1`).

## 1. Root cause (đã xác minh A/B)

- `StockManagementTechnicalsView.dispatch` (`stock_mgmt_native_views.py:1611-1623`) dùng `sync_to_async(..., thread_sensitive=False)` từ commit `fb213ab1a` (2026-11-14) — **trước drop-close 2 tuần**, PRE-EXISTING.
- Dưới `django.test.TestCase`, 60 fixture nằm trong transaction chưa commit của thread test; thread view (connection khác) đọc `history_rows=[]` (`:1679-1687`) ⇒ `date=None` (`:1744`), `stale=True` (`:1740`), `rsi_14=None` (`:1721-1725,:1756`).
- A/B trên VPS cùng fixture/URL: `TestCase` → `rsi14=None`; `TransactionTestCase` → `rsi14=100.0`, `date=2026-11-19`, `stale=False`.

## 2. Fix (1 file test)

`packages/core/backend/src/market_data/tests/test_stock_management_native_api.py`:
- Thêm `_same_thread_dispatch` + `patch.object(StockManagementTechnicalsView, 'dispatch', ...)` **chỉ trong test đang fail**.
- Giữ nguyên `cache.clear()`, fixture `adj_close`/`price_source='core'`, mọi assertion.
- Thêm `assertIsNotNone(payload['technicals'][0]['rsi_14'])` ở test thứ 2 (tránh `None == None` false confidence).
- **Không đổi** `thread_sensitive`, cache v3, `_compute_rsi14`, `_display_adj_close`.

## 3. Gate

- `pre-push-gate`: 2 FAIL do **môi trường** — shared junction `packages/web/node_modules` rỗng ⇒ không tìm thấy `typescript/bin/tsc` và i18next-scanner. Không chạy `npm install` khi chưa có phép. Các gate còn lại 34 PASS.
- Pytest/BE DB-test trên staging với `--keepdb`: sẽ cập nhật sau khi deploy.
- Không tự báo PASS cho gate chưa chạy.

## 4. Phát hiện phụ (tách ticket riêng)

- Ledger: 2× `## Entry 733` (dòng 1 và 30), Entry 731 trùng nội dung — PR #673 tạo va chạm mới.
- `docs/CLAIMS.md:2071-2072` có control char `\b`/`\f` thay backtick ⇒ claim identity mismatch.
- `git grep "## Entry" -- scripts/` → 0: không có gate uniqueness/monotonic cho số Entry.
