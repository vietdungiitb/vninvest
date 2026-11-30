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

## 3. Gate & kết quả cuối

- Deploy `PR #674` (patch test 1) → DB-test `--keepdb` vẫn 1 fail: `test_core_v1_market_data_technicals_bulk_route_returns_native_contract` — **cùng cơ chế**, đúng dự báo audit H.4.
- Deploy `PR #675` (patch test 2) → `manage.py test ... --noinput --keepdb` trên staging (DB riêng `vninvest_core_keytest`): **Ran 103 tests — OK (103/103)**.
- `pre-push-gate`: 2 FAIL do **môi trường** — shared junction `packages/web/node_modules` rỗng ⇒ không tìm thấy `typescript/bin/tsc` và i18next-scanner. Không chạy `npm install` khi chưa có phép; 34 gate còn lại PASS. Không báo PASS cho 2 gate chưa chạy được.
- Cache v3, `_compute_rsi14`, `_display_adj_close` và production `thread_sensitive=False` **giữ nguyên**.

## 3b. Dọn tài liệu phụ (PR #676)

- Ledger: Entry 733 (drop-close) → **735**, Entry 732 (fixture expectation) → **736**, Entry 731 ghi chú trùng nội dung; `check-ledger-entry` PASS.
- `docs/CLAIMS.md:2071-2072`: control char `\b`/`\f` thay bằng backtick; `git diff --numstat` = 2/2 dòng.
- Claim `technicals-isolation-v2` → `done`.

## 3c. Gate môi trường đã đóng (2026-11-30, Owner cho phép cài dependency)

- `npm ci` từ chối do `package-lock.json` lệch `package.json` (thiếu `monaco-editor`, `dompurify`, `marked`, …). Dùng `npm install --no-save --package-lock=false` — **không sửa** `package.json`/`package-lock.json` (`git status --short` sạch cho 2 file này).
- `npx tsc --noEmit`: exit 0.
- `node scripts/pre-push-gate.mjs`: **36 PASS / 0 SKIP / 0 FAIL**.
- `npm run test:components` (full vitest): **1373 passed / 18 failed**, 8 file fail. Baseline chạy trên worktree `origin/dev` (đã xoá sau khi đo) với cùng 8 file: **8 failed / 18 failed / 3 errors** — **giống hệt**, chứng minh pre-existing, không phải regression từ drop-close hay test isolation.

## 4. Phát hiện phụ (tách ticket riêng)

- Ledger: 2× `## Entry 733` (dòng 1 và 30), Entry 731 trùng nội dung — PR #673 tạo va chạm mới.
- `docs/CLAIMS.md:2071-2072` có control char `\b`/`\f` thay backtick ⇒ claim identity mismatch.
- `git grep "## Entry" -- scripts/` → 0: không có gate uniqueness/monotonic cho số Entry.
