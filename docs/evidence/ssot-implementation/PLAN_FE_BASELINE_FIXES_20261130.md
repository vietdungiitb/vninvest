# Plan: dọn 18 FE test fail pre-existing (2026-11-30)

**Lessons áp dụng: [L-001, L-002, L-V01, L-V02, L-V04]** · Branch `feat/fe-baseline-fixes` · Baseline `origin/dev` chạy cùng 8 file: **8 failed / 18 failed / 3 errors** (giống hệt HEAD) ⇒ pre-existing.

## 1. Nguyên nhân đã đọc source (không đoán)

| Nhóm | File / test | Bằng chứng file:line | Fix (CHỈ test) |
|---|---|---|---|
| A — widget mock thiếu export | `vnstock-chart-panel-error.component.test.tsx` (5 fail) | mock tại `:20-39` thiếu `SaaSFeatureProvider`; `VNStockChartPanel.js:185,640` đọc `widgetModule?.SaaSFeatureProvider`; Vitest báo `No "SaaSFeatureProvider" export is defined on the mock` ⇒ widget không mount, `mock-widget` không tìm thấy | thêm `SaaSFeatureProvider: ({children}) => children` vào mock, giữ mọi export/assert cũ |
| B — SSE thiếu ticket | `soc-signals-stream` (3), `soc-overview-stream` (2) | `fetchStreamTicket.ts:1,10` import binding **`coreApiAdapter`** (không phải `defaultCoreApiAdapter`); `coreApiAdapter.js:177` định nghĩa `corePost`. 2 factory mock chỉ trả `defaultCoreApiAdapter` ⇒ `fetchStreamTicket` catch TypeError ⇒ ticket `null` ⇒ fail-closed, không tạo `EventSource` ⇒ `esInstances[0]` undefined / URL `''` / badge Polling | thêm **cả hai binding** `coreApiAdapter: { corePost: vi.fn().mockResolvedValue({ ticket: 'test-ticket' }) }` và giữ nguyên `defaultCoreApiAdapter`; thêm `waitFor(() => expect(esInstances.length).toBeGreaterThan(0))` trước khi đọc `esInstances[0]` ở 3 test signals (`:207,216,241`) |
| C — thiếu SettingsProvider | `user-settings-ai-link` (3), `user-settings-password-rhf` (2), `page-heading-ac3` (1 qua helper) | `UserSettingsPage.tsx:90` gọi `useSettings()`; `SettingsProvider.tsx:38-40` throw nếu thiếu. 3 test render thiếu provider | wrap `SettingsProvider` trong `renderPage()` của 2 file + `render-route-page.tsx:41-60` (helper dùng chung) |
| D — badge class stale | `StockOrderBookWidget.estimated` (1) | component `StockOrderBookWidget.jsx:154-161` render `FreshnessBadge` (không còn class `.ob-estimated-badge`); test `:46` assert class cũ | assert theo nhãn `Chưa có sổ lệnh` / `workstation.orderBook.unavailableBadge` thay vì class |
| E — token SSOT dời file | `modal-surface-opaque` (1) | `soc.tokens.css:15` vẫn có `--bg-panel-solid` (đục) nhưng `--bg-panel` giờ ở `theme/tokens.css:13` = `var(--color-bg-panel, #0f172a)` và `:74` = `#ffffff`; test `:87,131-135` đọc từ `soc.tokens.css` ⇒ `exec()` null ⇒ `decl[1]` TypeError | đọc từ `theme/tokens.css`; assert **đúng giá trị mới**: base block chứa `var(--color-bg-panel, #0f172a)`, light block chứa `#ffffff`, và `soc.tokens.css` **không còn** khai `--bg-panel:` (đã dời SSOT). KHÔNG đổi thành "chỉ cần đục" (L-V04 — mọi giá trị tùy ý đều pass); giữ control `.pfm-kpi__card` `:99-105` |

## 2. AC

- **AC1**: `npm run test:components` — baseline 1373 passed / 18 failed / 3 errors ⇒ kỳ vọng **1391 passed / 0 failed / 0 errors**. Ngưỡng `≥1373` bị cấm (cho phép xoá tối đa 18 test mà vẫn báo đạt, L-V04). Nếu còn fail ngoài 5 nhóm ⇒ ghi rõ, không tự mở rộng.
- **AC2**: mỗi fix dùng fail-before (log baseline đã có) + pass-after chạy riêng từng file.
- **AC3**: **KHÔNG sửa production**: `VNStockChartPanel.js`, `useSignalStream.ts`, `UserSettingsPage.tsx`, `StockOrderBookWidget.jsx`, `soc.tokens.css` phải giữ nguyên (`git diff --stat` chỉ test files).
- **AC4**: `npx tsc --noEmit` exit 0, `pre-push-gate` 36 PASS, full vitest chạy lại.
- **AC5**: staging deploy + BE 103/103 không bị ảnh hưởng (FE-only, không cần BE test lại nhưng vẫn probe health).

## 3. SCOPE / LIMIT / rollback

~9 file **test-only** + 1 helper test. Không migration, không schema, không flag, không CSS production. LIMIT 3 vòng; STOP nếu có fail mới ngoài 5 nhóm — ghi reservation thay vì sửa tiếp.
