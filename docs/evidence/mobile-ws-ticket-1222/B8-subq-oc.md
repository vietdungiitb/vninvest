# B8 verdict - MOBILE-WS-TICKET-1222 (Slice 4A) (auditor 1: subq-oc)

- Ngay: 2026-12-23
- Doi tuong: code @ `152810987` (HEAD), plan @ `72fb77000`, B4 consensus @ `685feb868` (file `B4-consensus.md`), gates @ `gates.md`, B3 r2 cua toi @ `5c877f60f`.
- Da doc: plan, B4-consensus, gates.md, B3 r2 cua toi, diff source/test. Khong doc verdict B8 slot kia truoc khi chot.
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - coder: `opencode-go/iceman-contributor-free` (none-available; worker chinh muse-ember-oc loi tuyen)
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max`.
- Claim: `origin/vnsc-claims:MOBILE-WS-TICKET-1222.json` in-progress; khong mutate claim.

## Verdict B8

**PASS** - 0 blocker, 0 major. Vitest 17/17 (0 skipped), `check:mobile` exit 0, generation-guard mutation lam 2 race test DO, cache-ticket mutation lam 3 test DO (gom fresh-ticket), `new WebSocket` chi con 1 diem runtime, khong log secret. N1-N3 la ghi chu nho.

## So lieu tu chay (worktree, node_modules root co san)

| # | Gate | Ket qua |
|---|---|---|
| 1 | `npx vitest run --config packages/mobile/vitest.config.ts` | RUN root `packages/mobile`; **2 files / 17 tests passed (17)**, 0 skipped, exit 0 (475ms) |
| 2 | `npm run check:mobile --prefix packages/mobile` | "mobile package config smoke passed." / exit 0 |
| 3 | `npx --no-install tsc -p packages/mobile/tsconfig.json --noEmit` | **exit 1** - `typescript` chua cai (npx placeholder); gates ghi `CHUA XAC MINH` trung thuc, khong tinh blocker |
| 4 | Grep `?token=` trong `packages/mobile/src` | 0 hit runtime; 3 hit chi trong test assert phu dinh (`WhaleScreen.ws.static.test.ts:10,15`, `realtime.test.ts:34`) |
| 5 | Grep `new WebSocket` trong `packages/mobile/src` | 1 hit runtime `realtime.ts:73`; 2 hit assertion trong static test; `WhaleScreen.tsx` khong con |
| 6 | Teardown | `.b8mut_mobile` (ban copy mutation) da xoa; `git status` khong con file cua toi |

## Mutation (tren ban copy `.b8mut_mobile`, khong sua worktree)

| # | Mutation | File | Ket qua |
|---|---|---|---|
| 1 | Bo check `guard.isCurrent(generation)` truoc `openRealtimeSocket` | `realtime.ts:124-126` | **DO: 2 failed / 15 passed, exit 1** - `test_generation_race_late_fetch_opens_no_socket`, `test_generation_race_superseded_attempt_opens_no_socket` (FakeWebSocket duoc tao thay vi null) |
| 2 | Cache ticket module-level `_cachedTicket ??= await fetchTicket()` | `realtime.ts:125` | **DO: 3 failed / 14 passed, exit 1** - gom `test_reconnect_fetches_fresh_ticket_each_attempt` (`expected "vi.fn()" to be called 2 times, but got 0 times`) |

Ca hai mutation deu bi bat; da restore bang cach copy lai file goc va xoa ban copy.

## Kiem 6 rang buoc B4

| # | Rang buoc | Ket qua | Bang chung |
|---|---|---|---|
| 1 | Generation guard chong race | **PASS** | `RealtimeGenerationGuard` `realtime.ts:90-105`; `attemptRealtimeConnection` check isCurrent sau fetch `:117-128`; WhaleScreen `guard.next()` `:248`, `isCurrent` `:225`, `guard.invalidate()` cleanup `:352`; mutation 1 DO |
| 2 | Planted-bug ticket cu | **PASS** | `test_reconnect_fetches_fresh_ticket_each_attempt` (`realtime.test.ts:183-205`) dem fetch 2 lan T1/T2; mutation 2 DO |
| 3 | `new WebSocket` duy nhat + static test | **PASS** | `realtime.ts:73`; static test `WhaleScreen.ws.static.test.ts:8-16` |
| 4 | Backoff 1s->30s, fetch moi, polling trong backoff, reset onopen, cleanup | **PASS** | `nextReconnectDelayMs` `realtime.ts:76-77`; `scheduleReconnect` `WhaleScreen:227-245` (guard timer, startPolling, set timeout); reset `:284`; cleanup `:350-359`; test `test_backoff_grows_and_caps`, `test_backoff_reset_semantics`, static `:27-31` |
| 5 | Timeout 15s comment precedent; fail-closed | **PASS** | `realtime.ts:31-34` comment widget precedent (da kiem `VNInvestClient.ts:795-796` o widget repo); fail-closed `:28-30,45-52`; test `test_fetch_ws_ticket_fail_closed` |
| 6 | Khong sua BE/compose | **PASS** | diff `4b256c0d5..HEAD` chi `packages/mobile/**` + docs; BE regression `CHUA CHAY` duoc ghi trong gates - ly do: khong cham BE |

## Ghi chu nho (khong chan)

- **N1 - `AbortController` ngoai try:** `realtime.ts:33` `new AbortController()` nam truoc `try`, nen tren runtime RN cu khong co AbortController se THROW thay vi fail-closed `null` nhu invariant. Nen check `typeof AbortController` hoac dat construction vao trong try.
- **N2 - `retryAttemptRef` khong reset khi effect re-run:** `WhaleScreen.tsx:360` effect doi theo `sortMode/trackedSymbolCodes`; ref giu attempt cu nen stream moi co the thua huong backoff dai (toi 30s) du chua co loi moi.
- **N3 - Static test la string-match:** no khoa wiring (fetchWsTicket/scheduleReconnect/clearTimeout) nhung khong khoa logic; phan logic da duoc unit test + mutation o tren.

## Diem dung can giu

- `fetchWsTicket` fail-closed (thieu credential/HTTP loi/parse/thieu field/rong => null), khong log token/ticket, timeout 15s co comment precedent.
- URL chi `?ticket=` + `encodeURIComponent`; `openRealtimeSocket` la noi duy nhat tao socket va khong goi ctor khi ticket null/blank.
- Generation guard + fresh ticket moi attempt + backoff tran 30s + reset onopen + polling chi trong backoff + cleanup.
- Vitest `root: __dirname`; `check:mobile` qua `--prefix`; tsc trung thuc `CHUA XAC MINH`.
- Khong doi BE contract/compat flag; app cu van chay trong cua so chuyen doi.

## CHUA DO / CHUA CHAY

- Type-check mobile: CHUA XAC MINH (typescript chua cai).
- Hanh vi timer/backoff/socket tren thiet bi that: CHUA CHAY (unit fake timers/fake ctor).
- Ticket TTL 60s tren mang that: CHUA DO.
- AC6 build mobile/emulator: CHUA CHAY (B9).
- BE regression `ws_ticket`: CHUA CHAY (khong sua BE).

## Phuong phap & gioi han

- Da mo/doc: `realtime.ts` (128 dong), `vitest.config.ts`, `WhaleScreen.tsx:215-364`, test `realtime.test.ts` 12 ten, `WhaleScreen.ws.static.test.ts`, gates.md, B4-consensus, plan, diff.
- Da tu chay vitest 17, check:mobile, tsc, 2 mutation tren ban copy, grep token=/new WebSocket/log, teardown ban copy.
- Khong doc verdict B8 slot kia; khong sua source trong worktree.