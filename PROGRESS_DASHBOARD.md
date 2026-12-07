# VNInvest — Progress Dashboard

> ⚠️ **CẢNH BÁO — KHÔNG PHẢI TRẠNG THÁI HIỆN TẠI / NOT CURRENT STATUS**
>
> Tài liệu này là **lịch sử**, **KHÔNG** phải nguồn sự thật duy nhất (SSOT). **Single source of truth (SSOT) duy nhất cho trạng thái hiện hành 2026-12-06:** [`docs/MASTER_TRACKING_2026Q4.md`](docs/MASTER_TRACKING_2026Q4.md) (`dev` @ `4055fcb5c`, origin/dev).
>
> Mọi số trạng thái hiện tại dưới đây (ngày, sprint, build, metric) là **snapshot lịch sử**; **không** dùng số ở đây để chốt quyết định — xem SSOT. Baselines/gates trên snapshot hiện hành: **CHƯA CHẠY** nếu chưa ghi rõ đã chạy. *(trước đây mốc ghi 2026-10-03 — không còn là trạng thái hiện tại.)*
>
> **Lưu ý về các gate "Legacy Decommission A–G" (dòng ~53–61):** chúng tham chiếu việc
> "archive `frontend/`" — nhưng `frontend/` **đã không còn được git-track** (`git ls-files frontend` = 0)
> ⇒ các gate đó **đã vô nghĩa**, không phải việc đang chờ.

---


> **Central progress board** for SaaS migration and feature delivery.

---

## Final Sprint: Legacy Admin JSX → TSX Conversion

| Phase | Status | Details |
|-------|--------|---------|
| 8 AdminCore JSX → TSX | ✅ Done | All 8 TSX files in `packages/web/src/pages/admin/`. Named exports, `coreApiAdapter` cast pattern, inline Vietnamese text. |
| `pageRegistry.js` routes | ✅ Done | 8 `admin-core-*` entries with `status: 'core'` and lazy imports. |
| TypeScript check | ✅ Pass | `tsc --noEmit` — zero errors. |
| Production build | ✅ Pass | `npm run build` — 3161 modules, 0 errors, 10s build. |
| Playwright E2E specs | ✅ Written | `login.spec.ts` (4 tests), `watchlist.spec.ts` (4 tests). |
| Beta deploy (docker-compose.beta.yml) | ✅ Deployed | Container `vninvest-frontend-beta` running on `docker.edusuccess.vn`. |
| Beta HTTP access | ✅ Active | HTTP 200 → 301 redirect, pages verified and responsive. |
| Beta HTTPS cert | ✅ Active | Let's Encrypt SSL active, UI Tailwind v4 styles verified. |
| Shadow run (3 days) | ⏳ In Progress | Started shadow test suite, layout styling fixed and live. |
| Legacy frontend archive | ⏳ Pending | After Pre-Decommission Gates A–G satisfied. |

### Beta Access
- URL: `https://beta.edusuccess.vn`
- Deploy command: `docker compose -f docker-compose.beta.yml up -d`
- Logs: `docker logs -f vninvest-frontend-beta`

---

## Dashboard Migration (2026-06-22)

| Component | Status | Details |
|-----------|--------|---------|
| `runtimeConfig.ts` | ✅ Done | localStorage feature flag `isNewLayoutEnabled()` |
| FullLayout.tsx (sidebarCollapsed removed) | ✅ Done | Desktop sidebar always expanded; `closeMobileSidebar` no longer collapses desktop |
| Sidebar.tsx (always w-72, new active style) | ✅ Done | `bg-blue-600 rounded-lg text-white`; no `collapsed`/`onToggle` props |
| Header.tsx (desktop toggle removed) | ✅ Done | Only mobile hamburger remains |
| `useAlertCenterSnapshot.ts` | ✅ Done | Cursor-based pagination for alert center history |
| `CoreDashboardPositionDeck.tsx` | ✅ Done | Native TSX replacement for immutable `FactsFirstModularPositionDeck.jsx` |
| DashboardPage.tsx (snapshot + heatmap) | ✅ Done | Integrated 3 alert sources + heatmap data build |
| E2E tests (dashboard-ui-fixes.spec.ts) | ✅ Done | 5 new tests: sidebar, active style, header, alerts |
| TypeScript check | ✅ Pass | 0 errors |
| Build | ✅ Pass | 3240 modules |
| Beta deploy | ✅ Done | Container running, HTTP 200 |
| Audit #1: Code committed (was not pushed) | ✅ Done | FullLayout/Header/Sidebar/DashboardPage committed |
| Audit #2: Heatmap missing tracked+watchlist | ✅ Done | Added `heatmapSymbols` + `heatmapData` memo merging holdings, trackedSymbols, watchlistGroups, watchlists |
| Audit #3: Pagination UI missing | ✅ Done | Added prev/next buttons in UnifiedAlertCenter, fixed prop name mapping in DashboardPage |
| Audit #4: E2E test timeout / loop | ✅ Done | Resolved infinite loop in `useAlertCenterSnapshot` and fixed selectors/isolation in Playwright tests |

---

## Legacy Decommission Gates

| Gate | Condition | Status |
|------|-----------|--------|
| A: All SaaS pages live | All 8 AdminCore TSX deployed, routes registered | ✅ |
| B: No legacy fetch in SaaS | All pages use `coreApiAdapter` | ✅ |
| C: Parity score >= 99% | Shadow run (3 days) | ⏳ |
| D: Legacy read-only | Legacy `frontend/` git archived | ⏳ |
| E: Zero legacy deps | No JS imports from `frontend/` | ⏳ |
| F: CI passes without legacy | Build passes after `frontend/` moved | ⏳ |
| G: Sign-off | Tech Lead sign-off | ⏳ |

---

## Core Migration Metrics (lịch sử — snapshot cũ, KHÔNG phải trạng thái hiện tại; SSOT = docs/MASTER_TRACKING_2026Q4.md)

| Metric | (lịch sử) | Target |
|--------|---------|--------|
| SaaS pages (core) | 8 (AdminCore) + 26+ existing | All legacy replaced |
| TS/TSX files converted | 34+ | All |
| Build errors | 0 | 0 |
| TypeScript errors | 0 | 0 |
| Beta HTTP status | 200 | 200/301 |
| Beta HTTPS status | 200 | 200 |

---

---

## Tenant Lifecycle & Order Flow Fix (2026-06-23)

| Fix | Status | Details |
|-----|--------|---------|
| `TenantLifecycleView` in `views_tenant.py` | ✅ Done | Returns `plan`/`status`/`tenant_id`/`tenant_code`/`display_name` via `_get_request_tenant()` |
| Route `/tenant/lifecycle/` in `urls.py` | ✅ Done | Both `/tenant/lifecycle/` and `/tenant/lifecycle` registered |
| `authTokenStorage` fallback in `coreApiAdapter.js` | ✅ Done | `getToken: getToken ?? (() => authTokenStorage.getAccessToken())` — fixes 401 when adapter created without explicit token |
| Python syntax check | ✅ Pass | Both `views_tenant.py` and `urls.py` |
| TypeScript check | ✅ Pass | `npx tsc --noEmit` — 0 errors |
| Dev build | ✅ Done | `./start_dev.ps1` — all core images rebuilt, frontend building |
| Audit ledger | ✅ Done | Entry 10 added to `CODE_CHANGE_AUDIT_LEDGER.md` |
---

## Heatmap Drill-down Fix & Symbol Dialog (2026-06-23)

| Fix / Feature | Status | Details |
|---|---|---|
| `nodeClick: false` on Treemap/Sunburst | ✅ Done | Disables ECharts native drill-down to prevent leaf node canvas crashes |
| Custom Info Dialog Overlay | ✅ Done | Premium glass-strong card showing stock metadata (Symbol, Company, Industry, Price, Change %, Vol, Market Cap, Volatility) |
| SVG Sparkline Trend | ✅ Done | Lightweight SVG `<path>` plotting 24H price trend data |
| `coreApiAdapter` API Integrations | ✅ Done | `getStockChartHistory(symbol, { timeframe: '1H', days: 1 })` |
| i18n support | ✅ Done | Fully localized Vietnamese/English text keys mapped to `I18N` |
| Navigation on Click | ✅ Done | Clicking symbol name in dialog navigates to `/stocks/SYMBOL` |
| TypeScript verification | ✅ Pass | `tsc --noEmit` on web packages has 0 errors |
| Build verification | ✅ Pass | `npm run build` compiled 3244 modules successfully in ~12s |

---

## Stock Details Page Normal Mode Cutover (2026-06-23)

| Fix / Feature | Status | Details |
|---|---|---|
| Route Redirection | ✅ Done | Swapped route mapping in `pageRegistry.js` for `"core-stock-detail"` to import `./StockDetailPage.tsx` directly instead of `./market/ShellStockDetailPage.tsx` |
| URL Parameter Resolution | ✅ Done | Updated `StockDetailPage.tsx` to resolve `symbol` using useParams() from react-router-dom when mounted directly as a route component without symbol props |
| TypeScript check | ✅ Pass | `npx tsc --noEmit` — 0 errors |
| Build verification | ✅ Pass | `npm run build` compiled 3243 modules successfully |

---

---

## Tenant Admin Console Migration (2026-06-23)

| Fix / Feature | Status | Details |
|---|---|---|
| `response.ok` → direct JSON in 7 TSX pages | ✅ Done | Home, Members, ServiceAccounts, PATs, Usage, Billing, AuditLogs — all fixed |
| `localStorage` → `sessionStorage` for `tenant_id` | ✅ Done | `transport.js`: `tenantIdStorage` helper (get/set/clear) via `sessionStorage` |
| `coreApiAdapter.js` re-export | ✅ Done | `tenantIdStorage` exported for consumer access |
| `coreApiAdapter.d.ts` method signatures | ✅ Done | Added `coreGet`/`corePost`/`corePut`/`corePatch`/`coreDelete` + `TenantIdStorage` interface |
| `TenantAdminSSOPage.tsx` port | ✅ Done | New 331-line TSX, `createElement`, Enterprise plan gate, SSO test section, endpoint `/core/v1/partner/sso/` |
| Route registration | ✅ Done | `pageRegistry.js` + `main.tsx` (`tenant-admin/sso`) |
| i18n keys (vi/en) | ✅ Done | 28 keys per locale in `tenantSSO` block |
| TypeScript check | ✅ Pass | `npx tsc --noEmit` — 0 errors |
| Build | ✅ Pass | 3244 modules, `TenantAdminSSOPage.js` 8.68 kB |
| Dev stack refresh | ✅ In Progress | `./start_dev.ps1` building |

---

## TenantAdminHomePage Redesign — Frontend Review (2026-06-23)

| Fix / Feature | Status | Details |
|---|---|---|
| i18n via `useI18n()` | ✅ Done | All text through `t()` keys (`tenantHome.*`, `plans.*`, `common.*`) |
| Permission gating via `ability.can()` | ✅ Done | Nav links filtered + `readAccess` metric card |
| User identity display | ✅ Done | Username/email/plan from `usePortfolio().userIdentity` / `userPlan` |
| Quota caps display | ✅ Done | API calls, AI regenerations, whale symbols, exports/day from `userEntitlements.quota` |
| SPA navigation (`<Link>` instead of `<a>`) | ✅ Done | Client-side transitions via react-router-dom |
| No-tenant context state | ✅ Done | Graceful i18n message when `activeTenantId` is null |
| Metric cards (plan, ability, quota, access) | ✅ Done | 4 `renderShellMetric` cards in hero section |
| Identity summary card | ✅ Done | `renderSummaryCard` with username, email, plan |
| Quota summary card | ✅ Done | `renderSummaryCard` with 4 quota values + unlimited support |
| ShellPageTemplate CSS classes | ✅ Done | `ShellPageChrome`, `ShellPanel`, `shellPage__surfaceCard`, etc. |
| TypeScript check | ✅ Pass | `npx tsc --noEmit` — 0 errors |
| Build | ✅ Pass | 3244 modules, 0 errors, chunk 3.85 kB |
| Dev stack refresh | ✅ Done | `./start_dev.ps1` — all services built, healthy, smoke checks pass |
| Audit ledger | ✅ Done | Entry 13 added to `CODE_CHANGE_AUDIT_LEDGER.md` |
| Remaining pages need i18n & permission gating | ⏳ Deferred | Members, ServiceAccounts, PATs, Usage, Billing, AuditLogs, Capabilities, SSO |

---

---

## SaaS Full Independence B1-B2 (2026-06-24)

| Item | Status | Details |
|------|--------|---------|
| B1: Proxy Gateway (`legacy_proxy.py`) | ✅ Done | `httpx.Client`, hop-by-hop stripped, 5s connect / 120s read / 30s write / 5s pool timeout, 502 JSON on backend down |
| B1: Proxy route last in `urls.py` | ✅ Done | Native routes take priority (no explicit exclusion list needed) |
| B1: `LEGACY_BACKEND_URL` env | ✅ Done | `settings.py` env var, default `http://backend:8000` |
| B2.1: Email backend config | ✅ Done | EMAIL_HOST/PORT/USE_TLS from env in `settings.py` |
| B2.2: Native register endpoint | ✅ Done | 3-layer spam shield + transactional outbox + email verification |
| B2.3: Native verify/resend email | ✅ Done | POST `/api/auth/verify-email/` + `/api/auth/resend-verification/` |
| B2.4: Native password reset | ✅ Done | DB-backed tokens, rate-limited, POST `/api/auth/password-reset/` + `/password-reset/confirm/` |
| B2.5: User migration script | ✅ Done | `scripts/migrate_users_to_core.py`, idempotent, `--dry-run`, reads `LEGACY_DATABASE_URL` |
| B2.6: Auth compat routes | ✅ Done | `identity_access/api_urls.py` with `/api/auth/*` → native views, included BEFORE proxy |
| Model/DB alignment | ✅ Fixed | Added `allowed_symbols`, `features` to `CoreServiceAccount`, `gateway_rate_tier_override` to `CoreTenant`; migration 0018 faked |
| Register endpoint | ✅ Verified | POST `/api/auth/register/` → 201 with correct Vietnamese response |
| Native auth routes | ✅ Verified | OPTIONS/POST `/api/auth/token/` → 200/401 (native, not proxied) |
| Proxy catch-all preserved | ✅ Verified | `/api/nonexistent-route` → 502 `LEGACY_BACKEND_DOWN` |
| Audit ledger | ✅ Done | Entries 14-18 added to `CODE_CHANGE_AUDIT_LEDGER.md` |

## Multi-tenant Hardening: OW-01/02/03/04/06 (2026-10-03)

Audit entry: **Entry 241** — `docs/CODE_CHANGE_AUDIT_LEDGER.md`

| Muc | Trang thai | Files |
|------|-----------|-------|
| OW-02 `commercial/views.py` 500 cho member | **Đã sửa — 4 call site** | `packages/core/backend/src/commercial/views.py`, `commercial/views_analytics.py`, `vninvest_core/tests/test_commercial_tenant_scope.py` |
| OW-04 `STRICT_TURNSTILE_ENFORCEMENT` sai giá trị vẫn tắt check | **Đã sửa — allowlist + fail-closed production** | `packages/core/backend/src/vninvest_core/env_validation.py`, `vninvest_core/tests/test_env_validation.py` |
| OW-01 giả định thiếu JSON 404 handler | **Đã đóng — tiền đề sai** | `docs/OPEN_WORK_20260927.md` |
| OW-03 SOC mất tầm nhìn cross-tenant | **Không phải lỗi — endpoint đã có sẵn từ R4** | `docs/OPEN_WORK_20260927.md` |
| OW-06 errata `P0-LEGAL-01` | **Errata đã ghi** | `docs/OPEN_WORK_20260927.md`, Entry 241 |

Kiem chung: 29 test OK tren PostgreSQL 5433 (khong SQLite) - baseline
`commercial` + `vninvest_core.tests` **51 fail truoc == 51 fail sau**, khong fail moi.
`check-multi-agent` PASS, `scan-secrets` OK. **CI CHUA CHAY.**

**Con mo:** 5 call site `_get_tenant(user)` trong
`identity_access/commercial_partner_views.py` (can kiem frontend truoc) va
`AGENTS.md:73` van ghi sai P0-LEGAL-01 (`AGENTS.md` thuoc deny-list).

## Billing Read Gate: viewer/editor khong doc hoa don (2026-10-03)

Audit entry: **Entry 242** — `docs/CODE_CHANGE_AUDIT_LEDGER.md` · PR #73

Owner chot: **VIEWER khong duoc thay hoa don cua thanh vien khac trong cung
tenant.** OW-02 phan 1 chi sua 500 -> 200; `resolve_tenant` bao dam ranh gioi
**tenant**, khong bao dam ranh gioi **vai tro**.

`Invoice` chi co `tenant` FK, **khong co user FK** → "hoa don rieng cua tung
thanh vien" khong ton tai trong schema → chi co the **tu choi viewer endpoint**,
khong loc duoc theo dong.

Dung lai SSOT `SYSTEM_ROLE_PERMISSIONS` (`resolve_tenant.py:27-56`) — bang nay
**da encode san** `billing:read` cho owner/admin, khong cho editor/viewer, va
`custom_role` da duoc ton trong. Khong viet bang role moi.

| Endpoint | Token | viewer | editor |
|---|---|---|---|
| `/core/v1/billing/subscription` | `billing:read` | **403** | **403** |
| `/core/v1/billing/invoices` | `billing:read` | **403** | **403** |
| `/core/v1/partner/billing/cost-trend/` | `billing:read` | **403** | **403** |
| `/core/v1/billing/quota` | `usage:read` | 200 | 200 |

Quota van de viewer xem duoc (`usage:read` co san trong token viewer; quota la
so lieu dung luong khong phai tien). Doi sang billing = doi **hai cho cung
nhau**: `QuotaListView:59` **va** `test_viewer_can_read_quota`.

Kiem chung: 17 test OK tren PostgreSQL 5433. **Negative control bo gate -> 9
fail**, trong do test rò rỉ in ra payload that (`amount_due: 4200000.00`) →
bang chung lo hong la that. Regression baseline 274/51 -> 283/51 fail, 51 ten
IDENTICAL. ruff 3 loi cu trung het HEAD. `check-multi-agent` PASS,
`scan-secrets` OK. **CI CHUA CHAY.**

**Con mo (can claim rieng):** `commercial_partner_views.py:59-61` co
`except Exception` nuot moi loi roi tra `200 + {note}` — fail-open. Hien khong lo
vi `:50` chan truoc, gate moi la lop thu hai. Sua fail-open nay se doi response
5 endpoint `/core/v1/partner/*` dang chay production.

**DA CHOT (Owner, 2026-10-03):**

1. **`editor` van bi khoa billing — giu nguyen.** SSOT cho `editor` co
   `sa:write`/`pat:write`/`forecast:write` nhung co y **khong** co
   `billing:read`; `D07:707` cung ghi "Owner, Admin". Hai nguon doc lap cung
   ket luan. Nhu cau van hanh ("biet plan/han mung con bao nhieu") da duoc
   `usage:read` cho editor. **Neu sau nay can editor xem hoa don: cap
   `custom_role` co `billing:read`** — adapter `RequiresTenantPermission` da ton
   trong `custom_role` san, **khong sua code**.
2. **Staff doc billing qua SOC console, KHONG qua `X-Staff-Switch`.** Da co
   san duong dan rieng: `/api/soc/billing/invoices/`
   (`service_ops/urls.py:76`), guard `[IsAuthenticated, IsAdminUser]`
   (`service_ops/views/base.py:102`) + throttle `SOCOperatorReadThrottle`,
   cross-tenant co chu y. Test `test_non_staff_forbidden` (403) +
   `test_invoices_list_filter_paginate` + `test_invoices_csv_export` — **PASS**.
   **Khong mo staff-switch** vi `middleware.py:174-180` co y ep `viewer` + strip
   `is_staff` (thiet ke H0.1); cap `billing:read` cho staff-switch se cho moi
   staff co token chuyen ho doc tien cua moi tenant, **khong throttle, khong
   audit theo luot doc**.

## Open Risks

| Risk | Impact | Mitigation |
|------|--------|------------|
| LE cert for beta.edusuccess.vn | HTTPS unavailable | Force renewal or wait 3600s |
| Orphan container warnings | Noise in logs | Acceptable — not harmful |
| nginx-proxy generated config | Port parsing edge case | Fixed: VIRTUAL_PORT heredoc mangling |
