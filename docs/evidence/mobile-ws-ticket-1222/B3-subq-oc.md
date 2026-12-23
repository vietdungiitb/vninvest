# B3 verdict - MOBILE-WS-TICKET-1222 (auditor 1: subq-oc)

- Ngay: 2026-12-23
- Doi tuong: `docs/PLAN_MOBILE_WS_TICKET_1222.md` @ `08c05b59c` (worktree `D:\Mujoco Projects\wt\mobile-ws-ticket-1222`)
- Nguon quyet dinh: `HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md` Slice 4 mục 1 (:235-238), DEC-02 (:54).
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - worker/coder du kien: `opencode/muse-ember-1.1-free#max`
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max`.
- Claim: `origin/vnsc-claims:MOBILE-WS-TICKET-1222.json` in-progress (heartbeat 2026-12-23T01:47Z, files gom `packages/mobile/**` + docs); khong mutate claim.

## Verdict

**NEED_REVISION O1 O2 O3** (O1 major; O2, O3 moderate). Contract ticket, inventory caller va cach giu fallback polling deu dung; nhung plan bo qua yeu cau "backoff retry" cua nguon quyet dinh (O1), cau hinh vitest se khong tim thay test khi chay dung lenh AC5 (O2), va nhanh fail-closed cua WhaleScreen khong co test nao bat (O3).

## Bang kiem contract ticket (BE trong cung repo)

| Hang muc | Plan | Code that | Ket luan |
|---|---|---|---|
| Endpoint | `POST /core/v1/auth/ws-ticket/` (kem khong slash) | `identity_access/urls.py:22-23` co ca hai | DUNG |
| Response | flat `{ticket, expiresIn}` | `views_ws_ticket.py:21-23,55` | DUNG |
| Auth | Bearer PAT/human session | `views_ws_ticket.py:29,37-45` (`IsAuthenticated`, `CorePATAuthentication`, `require_pat_scopes_or_human_session`) | DUNG |
| TTL | 60s human / 30s machine | `identity_access/ws_ticket.py:14-16` (60/30) | DUNG |
| Single-use | ticket opaque trong cache | `ws_ticket.py:42-75` | DUNG |
| Mobile accessToken | `tokenStorage.ts:1-8` (SecureStore `vninvest_access_token`) | token la human-session PAT tu `/auth/token/` | DUNG - Bearer hop le |

## Bang kiem inventory caller

| Item | Ket qua |
|---|---|
| `token=` trong `packages/mobile` | 1 cho: `src/services/realtime.ts:19` |
| `new WebSocket` | 1 cho: `src/screens/WhaleScreen.tsx:223` |
| Caller `buildRealtimeWebSocketUrl` | 1 cho: `WhaleScreen.tsx:15,223` |
| Fallback | `startPolling` interval 10s hien huu, goi khi thieu token (`:219`), onerror/onclose/catch (`:273-286`); khong backoff rieng |
| Effect | `useEffect` deps `[clearPolling, closeSocket, isAppActive, sortMode, startPolling, trackedSymbolCodes]` `:296`; socket dong => chi polling, khong tu mo lai WS |

## Objections

### O1 (major) - Plan bo qua "backoff retry" ma nguon quyet dinh yeu cau

- Nguon: handoff Slice 4A:237: "lay ticket truoc `new WebSocket`; neu khong lay duoc ticket thi khong mo socket (fail-closed, **backoff retry**)".
- Plan:103 (va :158) ghi "Retry: giu pattern hien huu (khong phat minh backoff moi) ... ticket null thi chi polling, lan mount/effect sau moi thu socket lai". Code hien tai cung vay: `onclose/onerror/catch` chi `startPolling` (`WhaleScreen.tsx:273-286`), khong co timer retry WS, va effect chi re-run khi dependencies doi (`:296`).
- He qua: mot lan fetch ticket loi/401/network, hoac socket dong (ke ca 4401 do ticket het han), mobile mat WS realtime vinh vien cho toi khi symbol/sort/app-active doi - nguoc yeu cau DEC-02/Slice 4A va khong duoc ghi la deviation co chu ky.
- De nghi: them retry co backoff (bounded, jitter, reset khi mo duoc), moi lan retry `fetchWsTicket` lai (ticket one-use, khong cache); hoac ghi ro deviation + Owner chap nhan. Test timers/branch retry, khong chi helper.

### O2 (moderate) - Lenh AC5 vitest khong tim thay test do root; node_modules/typescript chua co

- Plan:111 config `include src/**/*.test.ts`; AC5:127 chay `npx vitest run --config packages/mobile/vitest.config.ts` tu repo root. Vitest lay root = `process.cwd()` (repo root), nen glob `src/**/*.test.ts` tro vao `D:\...\mobile-ws-ticket-1222\src`, khong phai `packages/mobile/src` => 0 test, vitest exit 1 (tru khi bat passWithNoTests).
- Worktree khong co `node_modules` (toi kiem `Test-Path` = False), root chi khai `vitest` (`package.json:19-21`), khong co `typescript`; `npx tsc` se phai tai tu mang hoac fail. Plan ghi CHUA XAC MINH - dung muc, nhung AC5 can dinh nghia lai lenh chay duoc: dat `root: __dirname` trong `packages/mobile/vitest.config.ts`, hoac AC5 `cd packages/mobile && npx vitest run`.
- De nghi: sua config/command + ghi `npm install` o root la dieu kien; giu `tsc` la `CHUA XAC MINH` (khong tuyen bo xanh).

### O3 (moderate) - Nhanh fail-closed cua WhaleScreen khong duoc test; planted-bug (ii) chi bat duoc helper

- Plan:118 `test_no_ws_open_when_ticket_null` chi test `shouldOpenRealtimeSocket(null)`, va planted-bug (ii) ghi "bo null-check trong WhaleScreen/`shouldOpenRealtimeSocket` => AC2 do". Neu regression nam o WhaleScreen (bo `if (!shouldOpen...) { startPolling; return; }` truoc `new WebSocket`), test helper van xanh.
- De nghi: them test/AST gate khang dinh thu tu `fetchWsTicket` -> `shouldOpenRealtimeSocket` -> chi khi true moi `new WebSocket` trong `WhaleScreen.tsx`, hoac tach pure function `decideRealtimeTransport(ticket)` va test no.

## Reservations

- **R1 - AC6 khong copy-paste duoc:** `packages/mobile/package.json` khong co build/expo script hay dependency expo; plan AC6:128 chi mo ta. Can ghi ro "repo khong co pipeline build mobile" + lenh thiet bi cu the, hoac giu `CHUA CHAY` co ly do. Day la B9.
- **R2 - Ticket TTL 60s chua do tren mang that:** fetch sat `new WebSocket` (plan:158) la hop ly; ticket het han => 4401 => polling. Da ghi CHUA XAC MINH - dung.
- **R3 - `tsc` se type-check ca file test moi** (`tsconfig.json:17` include `src/**/*.ts`) nhung chua co types vitest/globals; neu chay duoc co the do vi ly do khong lien quan. Can import tuong minh `{describe,it,expect} from 'vitest'` va ghi nhan.
- **R4 - Machine ticket 30s:** mobile dung human session nen khong anh huong - dung.

## Diem dung can giu

- Contract ticket flat, hai URL, Bearer, TTL 60/30, single-use - plan va BE khop.
- Chi 1 `?token=` va 1 `new WebSocket` trong mobile; caller duy nhat WhaleScreen; fallback polling hien huu duoc giu (khong phat minh backoff).
- Fail-closed null cho fetch (401/403/5xx/parse/thieu ticket/rong), khong log credential.
- `buildRealtimeWebSocketUrl(ticket)` encodeURIComponent, bo han token.
- Khong doi BE/contract, khong flip `WS_ALLOW_QUERY_TOKEN_COMPAT` (DEC-02), khong sua widget.
- EVIDENCE-START du 3 dong (baseline + critical property + 6 cau + verify-ledger) va Evidence plan co invariants/refusal/bien/planted-bug/disposition.
- AC6 ngoai pham vi worker - phan loai dung.

## CHUA XAC MINH / CHUA DO

- Type-check mobile va `tsc` exit code - CHUA XAC MINH (khong co typescript o root).
- Test runner mobile: CHUA CO truoc slice; vitest root CHUA INSTALL trong worktree (`node_modules` khong ton tai).
- Ticket TTL 60s tren mang that - CHUA DO.
- AC6 build/device - CHUA CHAY (B9).
- `npm install` co chay duoc trong moi truong worker - CHUA CHAY.

## Phuong phap & gioi han

- Da mo/doc: plan, handoff Slice 4A/DEC-02, `packages/mobile/src/services/realtime.ts`, `tokenStorage.ts`, `runtimeConfig.js`, `WhaleScreen.tsx:178-296`, `packages/mobile/package.json`, `tsconfig.json`, root `package.json`, BE `views_ws_ticket.py`, `urls.py:22-23`, `ws_ticket.py:14-21,42-75`, claim JSON.
- Da grep toan `packages/mobile` cho `token=`, `new WebSocket`, `buildRealtimeWebSocketUrl`; kiem `node_modules`/vitest/typescript.
- Khong doc verdict slot kia truoc khi chot; khong chay test; khong sua worktree.