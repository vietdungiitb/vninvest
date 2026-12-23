# Kế hoạch Slice 4A - MOBILE-WS-TICKET-1222

> **Slice ID:** `MOBILE-WS-TICKET-1222` · **Branch:** `feat/mobile-ws-ticket-1222` (từ `origin/dev` `f537468f0`) · **Claim:** `MOBILE-WS-TICKET-1222`
> **Repo:** `vninvest` (phần mobile) · **Worktree:** `D:\Mujoco Projects\wt\mobile-ws-ticket-1222` · **HEAD claim:** `122927344`
> **Nguồn đặc tả:** `D:\Mujoco Projects\vninvest\docs\handoffs\HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md` Slice 4A (:235-238), DEC-02 (:54), DEC-03 (:55) - đọc từ checkout chính (không có trong worktree).
> **Ngày lập:** 2026-12-23
> **Mục tiêu:** mobile chỉ dùng ticket one-use (`?ticket=`) cho WS realtime, fail-closed khi không lấy được ticket; bỏ hẳn `?token=` trong `packages/mobile`.

## EVIDENCE-START

1. **Baseline đo thật (2026-12-23, tự mở code):** `packages/mobile/src/services/realtime.ts:17-19` build `${wsBase}/ws/realtime/?token=${...}`; caller duy nhất `packages/mobile/src/screens/WhaleScreen.tsx:217-223` (`getAccessToken()` -> `new WebSocket(buildRealtimeWebSocketUrl(accessToken))`, fallback `startPolling` ở `:219,281,285`); `packages/mobile` KHÔNG có test runner/config (chỉ `check-mobile-config.mjs`, `check-mobile-navigation.mjs`; vitest chỉ ở root devDependencies `package.json:19-21`); BE ticket `POST /core/v1/auth/ws-ticket/` trả flat `{ticket, expiresIn}` (`identity_access/views_ws_ticket.py:1-6,21-23,26-55`). Lệnh: `rg -n "token=" packages/mobile/src`; `rg -n "new WebSocket" packages/mobile/src`; `rg -n "ticket|expiresIn" packages/core/backend/src/identity_access/views_ws_ticket.py`.
2. **Critical property:** "token dài hạn KHÔNG BAO GIỜ nằm trong URL WS (chỉ ticket one-use đã encode), và KHÔNG mở socket khi chưa có ticket". Nháp 6 câu evidence-verify: **State** = `accessToken` (SecureStore), `ticket` (string|null), `socket` (mở/không); **Transitions** = `getAccessToken -> fetchWsTicket -> buildRealtimeWebSocketUrl -> new WebSocket`; **Preconditions** = có accessToken và fetch ticket thành công; **Postconditions** = URL chỉ có `?ticket=` đã `encodeURIComponent`; không `new WebSocket` khi ticket null/rỗng; **Invariants** = URL/log không chứa `token=`/giá trị token; fetch fail-closed null (không throw); **Liveness** = ticket null => fallback polling, màn hình không treo. **Values thử** = ticket chứa `+/=&? %`, ticket rỗng/whitespace, HTTP 200 thiếu `ticket`, 401, network reject, accessToken null. **Refusal semantics** = fail-closed trả null, không mở socket, không log credential. **Planted-bug dự kiến** = (i) trả lại `?token=` => AC1 ĐỎ; (ii) bỏ null-check => AC2 ĐỎ.
3. **Verify-ledger:** `docs/evidence/mobile-ws-ticket-1222/gates.md` mục `mobile-ws-ticket` (row property/command/red evidence/status).

## 1. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/subq-savant-1.4-free#max
worker/coder: opencode/muse-ember-1.1-free#max
auditor 1: opencode/subq-savant-1.4-free#max
auditor 2: opencode-go/beam-contributor#max
```

`iceman` là model dự trữ. Độc lập auditor theo model+provider slot (Owner 2026-12-16): auditor 1 `opencode/subq` khác planner `opencode-go/subq`; auditor 2 `opencode-go/beam` khác family; hai auditor khác nhau và khác worker `opencode/muse-ember`. Coordinator re-check identity từ system-reported trước dispatch.

## 2. Lessons áp dụng (đúng file thật)

- **L-002** (`docs/LESSONS/multi-agent.md:19`): khai claim TRƯỚC khi sửa dòng đầu tiên.
- **L-M02-multi-agent** (`docs/LESSONS/multi-agent.md:94`): branch/claim strict short-name.
- **L-005** (`docs/LESSONS/multi-agent.md:55`): không tạo worktree mới khi hook chưa commit thay đổi.
- **L-B01** (`docs/LESSONS/backend.md:6`): BE test cần Postgres thật (áp cho phần BE contract nếu chạm).
- **L-B02** (`docs/LESSONS/backend.md:20`): test của một slice nằm hai thư mục (mobile tests + BE tests).
- **L-V01** (`docs/LESSONS/verification.md:10`): mọi script đo có control case biết trước đáp án.
- **L-V04** (`docs/LESSONS/verification.md:73`): khẳng định fail-closed kèm test dương tính.
- **L-G02** (`docs/LESSONS/build-gates.md:19`): nhất quán nhãn `CHƯA XÁC MINH`/`CHƯA CHẠY`.
- **L-M08** (`docs/LESSONS/multi-agent-2.md:48`): đọc runbook VPS §12 trước thí nghiệm; dọn tài nguyên tạm.

## 3. Scope / Non-goals / Claim

**SCOPE (theo claim CAS `MOBILE-WS-TICKET-1222`: `packages/mobile/**` + docs):**

- `packages/mobile/src/services/realtime.ts` - `fetchWsTicket`, `buildRealtimeWebSocketUrl(ticket)`, `openRealtimeSocket(ticket, ctor?)`, `nextReconnectDelayMs(attempt)`, `shouldRetryRealtime(...)`.
- `packages/mobile/src/screens/WhaleScreen.tsx` - lấy ticket trước khi mở socket, fail-closed fallback polling.
- `packages/mobile/vitest.config.ts` (MỚI) + `packages/mobile/package.json` (script test) - dùng vitest root devDep.
- `packages/mobile/src/services/__tests__/realtime.test.ts` (MỚI).
- `docs/PLAN_MOBILE_WS_TICKET_1222.md` (file này) + evidence `docs/evidence/mobile-ws-ticket-1222/`.

**Non-goals:**

- Không đổi BE ticket endpoint/contract (`POST /core/v1/auth/ws-ticket/`, flat `{ticket, expiresIn}`).
- Không sửa widget/web (`WIDGET-SSE-TICKET-ONLY-1222` là slice repo khác).
- Không đổi `WS_ALLOW_QUERY_TOKEN_COMPAT` của BE (DEC-02 giữ `true` tới khi đủ 3 điều kiện).
- Không thêm dependency runtime mới cho mobile (chỉ test runner dev).
- Không đổi logic subscribe/whale alert handling của WhaleScreen.

**Claim CAS:** `origin/vnsc-claims:MOBILE-WS-TICKET-1222.json` in-progress; files gồm `packages/mobile/src/services/realtime.ts`, `packages/mobile/src/screens/WhaleScreen.tsx`, `packages/mobile/**`, plan, evidence, claims, ledger, handoffs; `denyExemptions: []`.

## 4. Baseline & đo lường (B1)

- Baseline sha `f537468f0` (origin/dev); HEAD claim `122927344`.
- Mobile CHƯA có test runner/config (đo 2026-12-23); vitest có ở root devDependencies (`package.json:20`) nhưng không có config mobile.
- Baseline type-check mobile: **CHƯA XÁC MINH** (`typescript` chỉ thấy ở `packages/web/package.json:144`; root không khai).
- Baseline test mobile: **CHƯA ĐO** (không có test hiện hữu).
- BE ws-ticket contract: đọc trực tiếp `identity_access/views_ws_ticket.py` (flat `{ticket, expiresIn}`) - không suy đoán từ audit.

## 5. Hiện trạng đã tự xác minh (file:line)

| Thành phần | File:line | Hiện trạng |
|---|---|---|
| URL WS | `packages/mobile/src/services/realtime.ts:17-19` | `?token=${encodeURIComponent(accessToken)}` |
| Normalize base | `realtime.ts:3-15` | http/https -> ws/wss; giữ nguyên logic |
| Caller duy nhất | `packages/mobile/src/screens/WhaleScreen.tsx:15,217-223` | `getAccessToken()` -> `new WebSocket(url)`; null => `startPolling` |
| Fallback | `WhaleScreen.tsx:219,273-286` | error/close/catch => `startPolling`; không có backoff riêng |
| Access token storage | `packages/mobile/src/services/tokenStorage.ts:1-8` | `expo-secure-store` key `vninvest_access_token` |
| API base | `packages/mobile/src/runtimeConfig.js`; `coreApiClient.ts:11-14` | `API_BASE_URL` + `/core/v1` |
| BE ticket issue | `packages/core/backend/src/identity_access/views_ws_ticket.py:26-55` | `POST /core/v1/auth/ws-ticket/`, Bearer auth, flat `{ticket, expiresIn}` |
| Ticket backend | `identity_access/ws_ticket.py:23-51` | random opaque, cache TTL 60s/30s, single-use |
| Test infra mobile | `packages/mobile/package.json:7-10`; root `package.json:19-21` | Chỉ script check config/navigation; vitest ở root |
---

## 6. Quyết định thiết kế

### 6.1 `fetchWsTicket(accessToken, apiBase): Promise<string | null>`

- `POST ${apiBase.replace(/\/+$/,'')}/core/v1/auth/ws-ticket/`, header `Authorization: Bearer ${accessToken}`, `Content-Type: application/json`, body `{}` (giống widget `VNInvestClient.fetchWsTicket`).
- Timeout: `AbortController` + `setTimeout` 15000ms (mobile chưa có precedent fetch-timeout - đã grep `http.ts`/`coreApiClient.ts` không thấy; 15s theo pattern ticket fetch của widget - ghi comment trong code vì mobile chưa có precedent), `clearTimeout` trong `finally`.
- Fail-closed trả `null` khi: `!accessToken`, `!apiBase`, `!res.ok` (401/403/5xx), fetch reject/abort, JSON parse lỗi, `typeof ticket !== 'string'` hoặc `ticket.trim()===''`.
- KHÔNG log accessToken/ticket; lỗi log tối đa status code.
- Export để test; WhaleScreen gọi với `API_BASE_URL` từ `runtimeConfig.js`.

### 6.2 `buildRealtimeWebSocketUrl(ticket: string)`

- Giữ `normalizeWsBase`; trả `${wsBase}/ws/realtime/?ticket=${encodeURIComponent(ticket)}`.
- Bỏ hẳn nhánh `?token=`; grep sau sửa: `rg -n "token=" packages/mobile/src/services/realtime.ts` => 0.

### 6.3 WhaleScreen: fail-closed + backoff retry bắt buộc (HANDOFF Slice 4A:237)

- Pure helpers trong `realtime.ts` (testable không cần react-native test lib):
  - `buildRealtimeWebSocketUrl(ticket)` (§6.2).
  - `openRealtimeSocket(ticket, ctor = globalThis.WebSocket): WebSocket | null` - `null`/rỗng/whitespace ⇒ `null` (KHÔNG gọi ctor); có ticket ⇒ `new ctor(buildRealtimeWebSocketUrl(ticket))`. **`new WebSocket` CHỈ nằm trong helper này.**
  - `nextReconnectDelayMs(attempt, baseMs = 1000, capMs = 30000): number` = `min(cap, base * 2^max(0, attempt-1))` (trần 30s).
  - `shouldRetryRealtime({accessToken, unmounted}): boolean` - false khi unmounted hoặc accessToken null (đăng xuất/mất phiên).
- WhaleScreen (`WhaleScreen.tsx:199-296`):
  - Thêm `retryAttemptRef`, `retryTimerRef`; `scheduleReconnect()`: `if (!shouldRetryRealtime(...)) return;` `const delay = nextReconnectDelayMs(retryAttemptRef.current++)`; `retryTimerRef.current = setTimeout(initSocket, delay)`; `startPolling(...)` chỉ trong lúc chờ backoff.
  - `initSocket`: `getAccessToken()` null ⇒ polling, KHÔNG retry; `fetchWsTicket(accessToken, API_BASE_URL)` null ⇒ `scheduleReconnect()`; ticket có ⇒ `const ws = openRealtimeSocket(ticket)`; `ws` null ⇒ `scheduleReconnect()`, ngược lại gán `wsRef.current = ws`, `ws.onopen` ⇒ `retryAttemptRef.current = 0; clearPolling()`.
  - `ws.onclose` (MỌI code, kể cả 4401), `ws.onerror`, `catch` ⇒ `scheduleReconnect()`; mỗi lần reconnect `initSocket` gọi `fetchWsTicket` MỚI - không cache/tái dùng ticket cũ.
  - Cleanup `useEffect`: `cancelled = true`, `clearTimeout(retryTimerRef.current)`, `closeSocket()`, `clearPolling()`.
- Polling fallback giữ `startPolling` hiện hữu (10s), chỉ chạy trong cửa sổ backoff.

### 6.4 Caller khác trong mobile

- Grep `buildRealtimeWebSocketUrl|new WebSocket|token=` toàn `packages/mobile`: chỉ `realtime.ts` + `WhaleScreen.tsx` (đã liệt kê §5). Không còn caller khác; nếu coder tìm thêm phải xử lý cùng cơ chế và cập nhật bảng.

### 6.5 Test (vitest)

- Config mới `packages/mobile/vitest.config.ts`: `root: __dirname` (quan trọng - nếu không, vitest lấy root = process.cwd() = repo root và `include: ['src/**/*.test.ts']` khớp 0 file), `environment: 'node'`, `include: ['src/**/*.test.ts']`; script `"test": "vitest run"` trong `packages/mobile/package.json`.
- `packages/mobile/src/services/__tests__/realtime.test.ts`:
  - `test_url_is_ticket_only`, `test_url_encodes_special_chars` (round-trip decode = gốc).
  - `test_open_socket_null_never_calls_ctor` (fake ctor: null/''/'   ' => 0 lần gọi, trả null).
  - `test_open_socket_ticket_uses_url` (fake ctor bắt URL; ticket có ký tự đặc biệt => URL `?ticket=` đã encode).
  - `test_fetch_ws_ticket_happy_path` (mock fetch 200 `{ticket:'T',expiresIn:60}` => 'T', đúng endpoint + Bearer header).
  - `test_fetch_ws_ticket_fail_closed` (401, network reject, 200 thiếu `ticket`, `ticket:''` => null).
  - `test_backoff_grows_and_caps`: `nextReconnectDelayMs(1..8)` = 1000,2000,4000,8000,16000,30000,30000,30000.
  - `test_backoff_reset_semantics`: sau success attempt=0 => 1000; `shouldRetryRealtime` false khi accessToken null.
- `packages/mobile/src/screens/__tests__/WhaleScreen.ws.static.test.ts` (đọc source, KHÔNG render RN):
  - `new WebSocket` KHÔNG xuất hiện trong `WhaleScreen.tsx` (chỉ trong `openRealtimeSocket`).
  - `initSocket` gọi `fetchWsTicket`; `onclose`/`onerror`/`catch` gọi `scheduleReconnect`; cleanup có `clearTimeout`.
- Control case (L-V01): mock fetch 200 `{ticket:'ok'}` => dương tính; 401 => âm tính; `openRealtimeSocket('T')` => ctor gọi 1 lần.

## 7. AC bắt buộc

- **AC1 URL ticket-only (grep + unit):** `rg -n "token=" packages/mobile/src` => 0 hit (trừ comment giải thích nếu có); unit `test_url_is_ticket_only` + `test_url_encodes_special_chars` PASS.
- **AC2 Fail-closed + backoff retry khóa được:** `test_fetch_ws_ticket_fail_closed` (401/network/thiếu field/rỗng) + `test_open_socket_null_never_calls_ctor` + `test_backoff_grows_and_caps` + `test_backoff_reset_semantics` + static test `WhaleScreen.ws.static` (không `new WebSocket` trong screen; onclose/onerror/catch gọi `scheduleReconnect`; mỗi reconnect qua `initSocket` gọi `fetchWsTicket` mới; cleanup `clearTimeout`) PASS.
- **AC3 Happy path + encode:** `test_fetch_ws_ticket_happy_path` (Bearer, endpoint đúng) + `test_url_encodes_special_chars` PASS.
- **AC4 Mọi caller trong mobile đã chuyển:** grep `?token=` / `buildRealtimeWebSocketUrl(` toàn `packages/mobile/src` => chỉ còn caller đã dùng ticket; bảng caller §5 cập nhật.
- **AC5 Test mobile xanh (lệnh chạy nguyên văn):** điều kiện tiên quyết `npm install` tại repo root (cần mạng registry; worktree chưa có `node_modules`) -> `npx vitest run --config packages/mobile/vitest.config.ts` (config có `root: __dirname`) PASS + `npm run check:mobile`. Type-check: `packages/mobile/tsconfig.json` TỒN TẠI (đã tự kiểm) nhưng `typescript` không có ở root/mobile => `npx --no-install tsc -p packages/mobile/tsconfig.json --noEmit` = **CHƯA XÁC MINH**, không tuyên bố xanh. Baseline sha `f537468f0`.
- **AC6 (B9) Build mobile thật:** `CHƯA CHẠY` - môi trường worker không có thiết bị/emulator; lệnh đề xuất khi có môi trường: build Expo/Android theo pipeline mobile hiện hữu (nếu repo có), hoặc kiểm thủ công trên staging sau release. Ghi rõ lý do.

## 8. Test matrix (B6)

- Unit (vitest, mobile package): URL, encode, fail-closed fetch, shouldOpen, no-socket.
- Static: grep token= 0; grep log credential 0.
- BE contract (không sửa): test ticket endpoint hiện hữu nếu regression AC8 của S5b chạy.
- Live/device: AC6 `CHƯA CHẠY`.

## 9. Evidence plan (evidence-verify)

- **Invariants:** (1) không mở socket khi chưa có ticket; (2) token dài hạn không bao giờ nằm trong URL/log; (3) ticket trong URL luôn encode.
- **Planted-bug dự kiến (check phải ĐỎ):** (i) trả lại `?token=` trong `buildRealtimeWebSocketUrl` => AC1 đỏ; (ii) bỏ null-check trong `openRealtimeSocket` hoặc để WhaleScreen tự `new WebSocket` => AC2 đỏ; (iii) bỏ `encodeURIComponent` => AC3 đỏ; (iv) bỏ reset `retryAttemptRef` sau onopen => test backoff reset đỏ; (v) tái dùng ticket cũ khi reconnect => static/unit test đỏ.
- **Mẫu biên:** ticket chứa ký tự cần encode, ticket rỗng/chuỗi trắng, HTTP 200 thiếu field `ticket`, 401, network reject, accessToken null.
- **Refusal semantics:** `fetchWsTicket` fail-closed null (không throw), WhaleScreen không mở socket khi null.
- **Verify-ledger:** `docs/evidence/mobile-ws-ticket-1222/gates.md`.
- **Bảng disposition seed cho B9:**

  | Ask/AC | Disposition dự kiến | Bằng chứng ở B9 |
  |---|---|---|
  | AC1 URL ticket-only | fixed-in-slice | grep 0 + vitest PASS |
  | AC2 fail-closed | fixed-in-slice | vitest PASS |
  | AC3 happy path/encode | fixed-in-slice | vitest PASS |
  | AC4 caller mobile | fixed-in-slice | grep + bảng caller |
  | AC5 type-check/test | measured-with-evidence | exit code vitest; tsc `CHƯA XÁC MINH` |
  | AC6 build mobile thật | deferred-B9 | lệnh build/thiết bị + log |
  | Flip `WS_ALLOW_QUERY_TOKEN_COMPAT=false` | deferred (DEC-02 3 điều kiện) | telemetry 7 ngày token=0 + widget slice |

## 10. Rủi ro & giảm thiểu

1. **Ticket hết hạn 60s trước khi socket mở** -> fetch sát thời điểm `new WebSocket`, không cache ticket; nếu close do 4401, fallback polling như hiện hữu.
2. **Mobile chưa có test runner** -> thêm config vitest tối thiểu dùng devDep root; nếu `npm install` không chạy được offline thì ghi `CHƯA CHẠY` + lệnh.
3. **Type-check không có typescript ở root** -> ghi `CHƯA XÁC MINH` + exit code nếu chạy được, không tuyên bố xanh.
4. **Đổi hành vi polling** -> giữ nguyên fallback hiện hữu, chỉ thay credential trước khi mở socket.
5. **Machine ticket 30s** -> mobile dùng human session (accessToken từ login), không machine; không đổi.
6. **Retry storm / timer leak** -> backoff có trần 30s, reset sau success, `clearTimeout` trong cleanup, dừng khi accessToken null/unmounted; test timers giả lập.

## 11. Deploy & rollback

- Mobile release theo pipeline mobile hiện hữu (CHƯA XÁC MINH trong slice này). BE compat flag giữ `true` (DEC-02) nên app cũ vẫn chạy trong cửa sổ chuyển đổi.
- Rollback: revert commit (mobile quay lại `?token=`); BE không đổi nên không cần rollback BE.

## 12. LIMIT

Tối đa **3 vòng** audit/fix mỗi bước. Lỗi hạ tầng không tính. Quá 3 vòng => blocker + partial state.

## 13. Commit

```
docs(plan): MOBILE-WS-TICKET-1222 - Slice4A mobile WS ticket-only theo audit
```

Chỉ file `docs/PLAN_MOBILE_WS_TICKET_1222.md`. Không push.

## 14. CHƯA XÁC MINH

1. Type-check mobile: `packages/mobile/tsconfig.json` TỒN TẠI (đã tự kiểm) nhưng `typescript` không thấy ở root/mobile => `npx --no-install tsc` CHƯA XÁC MINH.
2. Baseline test mobile: CHƯA ĐO (chưa có test runner trước slice).
3. `npm install` tại root (cần mạng registry; `node_modules` chưa có) và vitest 4.1.9 chạy được: CHƯA CHẠY.`n3b. Hành vi timer/backoff trên thiết bị thật (setTimeout, onclose 4401) - chỉ test bằng timers giả lập ở unit; CHƯA CHẠY device.
4. AC6 build mobile thật/thiết bị: CHƯA CHẠY (worker không có emulator).
5. Ticket TTL 60s có đủ cho handshake mobile trên mạng thật: CHƯA ĐO.
6. Widget host ngoài repo: ngoài slice này.