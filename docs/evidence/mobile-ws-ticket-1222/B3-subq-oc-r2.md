# B3 r2 verdict - MOBILE-WS-TICKET-1222 (Slice 4A) - auditor slot `opencode/subq-savant-1.4-free#max`

- Ngay: 2026-12-23
- Doi tuong: `docs/PLAN_MOBILE_WS_TICKET_1222.md` @ `72fb77000` (revision B3 vong 1; plan v0 `08c05b59c`), worktree `D:\Mujoco Projects\wt\mobile-ws-ticket-1222`
- Da doc: verdict r1 cua toi `B3-subq-oc.md` (`11e282d6c`) va slot kia `B3-beam.md` (`aaf470646`). KHONG doc verdict r2 slot kia truoc khi chot.
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - worker/coder du kien: `opencode/muse-ember-1.1-free#max`
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max`.
- Claim: `origin/vnsc-claims:MOBILE-WS-TICKET-1222.json` in-progress; khong mutate claim.

## Verdict r2

**AGREE + reservation R1-R5** - 0 blocker, 0 major. O1-O3 da duoc revision xu ly dung huong; con race async khi reconnect (R1), lenh `check:mobile` sai cwd (R2), va planted-bug "ticket cu" chua duoc test khoa (R3) - deu moderate/minor, dong duoc trong B6/evidence.

## Bang dong / mo O1-O3

| # | r1 | Noi dung | r2 | Bang chung |
|---|---|---|---|---|
| 1 | subq O1 (major) | Thieu backoff retry theo handoff | **DONG MOT PHAN** | §6.3:97-109: `nextReconnectDelayMs` 1s->30s tran, moi reconnect `initSocket` goi `fetchWsTicket` moi, `onclose` moi code (ke ca 4401)/`onerror`/`catch` -> `scheduleReconnect`, polling trong cua so backoff, reset attempt khi `onopen`, cleanup `clearTimeout`, `shouldRetryRealtime` dung khi unmounted/accessToken null; AC2:134 khoa. Con R1 (race) + R3 (ticket reuse static). |
| 2 | subq O2 | Vitest config/lenh AC5 | **DONG MOT PHAN** | §6.5:117 them `root: __dirname`, `include: ['src/**/*.test.ts']`; AC5:137 lenh `npx vitest run --config packages/mobile/vitest.config.ts` tu root se khop; dieu kien `npm install` root ghi ro; tsc giu `CHUA XAC MINH` dung (typescript absent, §14:194). Con R2 (`npm run check:mobile` tu root khong ton tai). |
| 3 | subq O3 | WhaleScreen branch khong test | **DONG** | §6.3:101 `openRealtimeSocket(ticket, ctor = globalThis.WebSocket)` la noi DUY NHAT `new WebSocket`; §6.5:120-121 test fake ctor 2 nhanh; §6.5:126-128 static test WhaleScreen khong `new WebSocket` + co `fetchWsTicket`/`scheduleReconnect`/`clearTimeout`. |

## Beam R1-R4

| # | r1 beam | r2 | Bang chung |
|---|---|---|---|
| R1 | tsconfig mobile khong ton tai | **DONG (tien de cua beam sai)** | `packages/mobile/tsconfig.json` TON TAI that (toi kiem `Test-Path` = True; plan §14:194 ghi dung). Chi con `typescript` absent - `CHUA XAC MINH` dung muc. |
| R2 | Test runner phu thuoc root node_modules | **DONG** | Plan §6.5:117 + AC5:137 ghi `npm install` tai root la dieu kien; §10 #2 ghi neu offline thi `CHUA CHAY` + lenh. |
| R3 | 15s timeout khong precedent | **DONG** | Plan §6.1:87 yeu cau comment trong code; precedent widget co that: `VNInvestClient.ts:795-796` `AbortController` + `setTimeout(..., 15000)` (da tu mo o widget repo). |
| R4 | BE regression AC8 cua S5b | **CON MO NH** | §8:144 van "neu regression AC8 cua S5b chay" - khong phai lenh exact. Khong sua BE nen co the ghi `n/a`; neu chay thi can lenh cu the (R5). |

## Findings moi

### R1 (moderate) - Thieu guard chong chong cheo initSocket khi reconnect

- `initSocket` la async. Neu socket dong trong khi `fetchWsTicket` dang cho, `onclose` goi `scheduleReconnect` -> timer khac; fetch cu resolve xong van co the `openRealtimeSocket` va ghi de `wsRef`, mo 2 socket / leak socket cu.
- `onerror` va `onclose` thuong cung phat; `scheduleReconnect` khong clear timer truoc -> 2 timeout, `retryTimerRef` chi giu cai sau, cai truoc leak (cleanup chi clear cai sau).
- Plan chi co `cancelled` cho unmount (§6.3:108), khong co generation/connecting flag. De nghi: `connectGenRef` tang moi lan init, check sau moi `await`; `connectingRef` chan init trung; clear `retryTimerRef` truoc khi set; dong socket cu neu bi thay.

### R2 (moderate) - `npm run check:mobile` tu repo root se fail

- Root `package.json:2-15` KHONG co script `check:mobile`; script nam o `packages/mobile/package.json:8`. AC5:137 ghi `npm run check:mobile` khong kem cwd, ma lenh vitest chay tu root.
- De nghi: `npm --prefix packages/mobile run check:mobile` (hoac `cd packages/mobile && npm run check:mobile`), ghi ro trong AC5.

### R3 (moderate) - Planted-bug "tai dung ticket cu khi reconnect" chua duoc khoa

- §9:150 ghi (v) tai dung ticket cu => static/unit test do. Nhung static test §6.5:126-128 chi assert chuoi `fetchWsTicket` xuat hien trong `initSocket`; neu coder cache ticket trong ref thi chuoi van co va test van xanh.
- De nghi: unit test voi timer gia + mock `fetchWsTicket` dem so lan gọi qua 2 chu ky reconnect (close -> timer -> init) => 2 lan fetch, 2 ticket khac nhau.

### R4 (minor) - Reset attempt moi onopen co the tao flap loop 1s

- §6.3:106 reset `retryAttemptRef=0` moi `onopen`. Socket mo duoc roi close ngay (server tu choi sau accept, 4401, mang chap chon) => delay luon 1s -> reconnect storm nhe. De nghi: chi reset sau khi onopen on dinh (vd giu ket noi > N giay) hoac delay toi thieu cho lan close dau.

### R5 (minor) - BE regression chua co lenh exact

- §8:144 dieu kien "neu ... chay". Neu worker chay duoc Postgres, ghi exact module (vd `identity_access.tests.test_ws_ticket...` + `tests.test_ws_ticket_machine_scope`); neu khong, ghi `n/a - khong sua BE`.

## Diem dung can giu

- Fail-closed `fetchWsTicket` (401/403/5xx/parse/thieu ticket/rong => null), khong log credential.
- URL chi `?ticket=` da encode; backoff tran 30s, reset sau onopen, cleanup timeout, `shouldRetryRealtime` dunng khi unmounted/token null.
- `openRealtimeSocket` la noi duy nhat `new WebSocket`; static test khoa WhaleScreen.
- Vitest `root: __dirname`; dieu kien `npm install` root; tsc trung thuc `CHUA XAC MINH`.
- Khong doi BE contract/compat flag; app cu van chay trong cua so chuyen doi.
- EVIDENCE-START du 3 dong + Evidence plan day du (invariants, refusal, bien, planted-bug, disposition).

## CHUA XAC MINH / CHUA CHAY

- Type-check mobile (`typescript` khong co o root/mobile) - CHUA XAC MINH.
- `npm install` root + vitest 4.1.9 chay that (`node_modules` chua co trong worktree) - CHUA CHAY.
- Hanh vi timer/backoff tren thiet bi that, onclose 4401 - CHUA CHAY.
- Ticket TTL 60s tren mang that - CHUA DO.
- AC6 build mobile/emulator - CHUA CHAY (B9).

## Phuong phap & gioi han

- Da mo/doc: plan @72fb77000, root/mobile `package.json`, `packages/mobile/tsconfig.json`, `realtime.ts`, `WhaleScreen.tsx:178-296`, `runtimeConfig.js`, `tokenStorage.ts`, BE `views_ws_ticket.py`, `urls.py:22-23`, `ws_ticket.py:14-21`, widget `VNInvestClient.ts:795-796`, handoff Slice 4A.
- Da grep `token=`, `new WebSocket`, `buildRealtimeWebSocketUrl` toan `packages/mobile`; kiem `node_modules`/`tsconfig` ton tai.
- Khong doc verdict r2 slot kia; khong chay test; khong sua worktree.