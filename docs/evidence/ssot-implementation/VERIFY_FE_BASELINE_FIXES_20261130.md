# Dọn 18 FE test fail pre-existing (2026-11-30)

Branch `feat/fe-baseline-fixes` · Plan `PLAN_FE_BASELINE_FIXES_20261130.md` (B3 PASS) · Baseline `origin/dev`: 8 file / 18 failed / 3 errors (xác minh bằng worktree tạm, đã xoá).

## 1. Fail-before

Log baseline: `npm run test:components` trên `origin/dev` ⇒ **1373 passed / 18 failed**, 8 file fail. 18 fail map đủ 5 nhóm: A5 (widget mock), B5 (SSE ticket), C6 (SettingsProvider), D1 (badge class), E1 (token dời file).

## 2. Fix — 9 file TEST-ONLY

| Nhóm | File | Thay đổi |
|---|---|---|
| A | `vnstock-chart-panel-error.component.test.tsx` | thêm `SaaSFeatureProvider` vào widget mock |
| B | `soc-signals-stream.component.test.tsx`, `soc-overview-stream.component.test.tsx` | thêm binding **`coreApiAdapter.corePost`** (không chỉ `defaultCoreApiAdapter`) trả `{ticket:'test-ticket'}`; `waitFor(esInstances.length>0)` ở 3 test signals |
| C | `user-settings-ai-link.component.test.tsx`, `user-settings-password-rhf.component.test.tsx`, `render-route-page.tsx` | wrap `SettingsProvider` |
| D | `StockOrderBookWidget.estimated.component.test.tsx` | assert `data-testid="freshness-empty"` + `data-note="backend_missing"` thay vì class cũ / chuỗi VI hardcode |
| E | `modal-surface-opaque.component.test.ts` | đọc `--bg-panel` từ `theme/tokens.css:13,74`, assert đúng `var(--color-bg-panel, #0f172a)` / `#ffffff`, khẳng định đã dời khỏi `soc.tokens.css`; giữ control `.pfm-kpi__card` |

`git diff --stat`: **chỉ file test** — không đổi `VNStockChartPanel.js`, `useSignalStream.ts`, `UserSettingsPage.tsx`, `StockOrderBookWidget.jsx`, `soc.tokens.css`. Không migration/flag/data.

## 3. Gate

| Lệnh | Kết quả |
|---|---|
| 8 file fail trước đây | **8 passed / 32 tests** |
| `npm run test:components` full | **215 file / 1391 passed / 0 failed / 0 errors** (đúng AC1) |
| `npx tsc --noEmit` | exit 0 |
| `node scripts/pre-push-gate.mjs` | **36 PASS / 0 SKIP / 0 FAIL** |

Lưu ý: lần đầu thêm chuỗi tiếng Việt vào test D làm gate `ui-check-i18n-hardcoded-scope` đỏ (1 violation mới); đã đổi sang testid/data-note ⇒ gate xanh. Không dùng `--no-verify`.

## 4. Kết luận

18 fail pre-existing đã đóng; không còn fail nào trong full FE suite. Đây là slice test-only — không thay đổi hành vi production.
