# Gates — MOBILE-WS-TICKET-1222 (Slice 4A mobile WS ticket-only)

- Ngày: 2026-12-23 · Worker: `opencode/muse-ember-1.1-free#max` · Worktree: `D:\Mujoco Projects\wt\mobile-ws-ticket-1222` (branch `feat/mobile-ws-ticket-1222`, base HEAD `4b256c0d5`)
- Môi trường: Windows, Node/npm local của worker; `npm install` tại repo root thành công (exit 0, 82 packages) trước khi chạy test. `package-lock.json` bị npm chạm 1 dòng đã khôi phục (`git checkout`), không nằm trong commit slice.


## Takeover iceman (2026-12-23)
- Đánh giá diff dở dang: GIỮ (logic ticket-only/guard/backoff/test/config đúng hướng). SỬA nhỏ: WhaleScreen.tsx onopen stale-generation -> ws.close() trước return (chống leak).
- RED tái lập: stash source, vitest trên code cũ => 16 failed / 1 passed (17), exit 1. Pop stash => GREEN 17/17 exit 0.
- Mutation tự kiểm: cache ticket cũ trong attemptRealtimeConnection => 2 failed (gồm test_reconnect_fetches_fresh_ticket_each_attempt) exit 1; đổi ?ticket= thành ?token= => 6 failed / 11 passed exit 1; restore => 17/17.
- check:mobile --prefix packages/mobile => exit 0. npx --no-install tsc -p packages/mobile/tsconfig.json --noEmit => exit 1 (typescript chưa cài, placeholder npx) = CHƯA XÁC MINH.
- node scripts/normalize-eol.mjs --fix => 3 file tracked CRLF->LF.
## B6 — TDD fail-before → pass-after (đo thật, lệnh nguyên văn)

| Lệnh | Kết quả |
|---|---|
| `npm install` (repo root) | exit 0 |
| `npx vitest run --config packages/mobile/vitest.config.ts` trên code CŨ (test mới, chưa sửa source) | **RED: 16 failed / 1 passed (17), exit 1** |
| Cùng lệnh sau khi sửa `realtime.ts` + `WhaleScreen.tsx` | **GREEN: 17 passed / 0 failed (2 files), exit 0** |
| `npm run check:mobile --prefix packages/mobile` | exit 0 ("mobile package config smoke passed.") |
| `npx --no-install tsc -p packages/mobile/tsconfig.json --noEmit` | **exit 1 — CHƯA XÁC MINH**: `typescript` chưa cài trong môi trường (`tsc` là placeholder "This is not the tsc command you are looking for..."). Không tuyên bố type-check xanh. |

Số test: `realtime.test.ts` 12 test + `WhaleScreen.ws.static.test.ts` 5 test = 17, skipped 0.

## Planted-bug tự kiểm (worker tự làm trước báo cáo, đã khôi phục)

| Mutation | Kết quả |
|---|---|
| Cache ticket module-level trong `attemptRealtimeConnection` (dùng lại ticket cũ qua reconnect) | **ĐỎ: 3 failed / 14 passed, exit 1** (gồm `test_reconnect_fetches_fresh_ticket_each_attempt`), đã khôi phục |
| `buildRealtimeWebSocketUrl` trả `?token=` thay vì `?ticket=` | **ĐỎ: 6 failed / 11 passed, exit 1**, đã khôi phục |

## 6 ràng buộc B4

1. **Generation guard**: `RealtimeGenerationGuard` (`realtime.ts:90`), mỗi `initSocket` lấy `guard.next()` (`WhaleScreen.tsx:249` — allocation trong `initSocket`), cleanup `guard.invalidate()` (`WhaleScreen.tsx:351`); `attemptRealtimeConnection` (`realtime.ts:117-127`) bỏ kết quả fetch của generation cũ trước khi gọi ctor. Test race: `test_generation_race_late_fetch_opens_no_socket` + `test_generation_race_superseded_attempt_opens_no_socket` (fetch chậm + invalidate/supersede giữa chừng ⇒ 0 `new WebSocket` từ generation cũ) PASS.
2. **Planted-bug ticket cũ**: `test_reconnect_fetches_fresh_ticket_each_attempt` đếm fetch qua `fetchWsTicket` thật — 2 attempt = 2 lệnh fetch, ticket `T1`/`T2` khác nhau; mutation cache-ticket ở trên làm ĐỎ.
3. **Lệnh test thật**: thêm `packages/mobile/vitest.config.ts` (`root: __dirname`, `include: ['src/**/*.test.ts']`); chạy `npm install` root (exit 0) rồi `npx vitest run --config packages/mobile/vitest.config.ts` (exit 0, 17/17); `check:mobile` qua `--prefix packages/mobile` (exit 0). Script `"test": "vitest run"` thêm vào `packages/mobile/package.json`.
4. **Type-check**: đã thử `npx --no-install tsc -p packages/mobile/tsconfig.json --noEmit` → exit 1 (typescript chưa cài) — **CHƯA XÁC MINH**, không tuyên bố pass.
5. **Timeout 15s**: `AbortController` + `setTimeout 15000` trong `fetchWsTicket` (`realtime.ts:31-34`) kèm comment dẫn precedent widget `VNInvestClient.fetchWsTicket`.
6. **Không sửa BE/compose**: diff slice chỉ `packages/mobile/**` + bằng chứng này; regression BE `ws_ticket` **CHƯA CHẠY** — lý do: BE không bị chạm và phiên worker này không có Postgres/VPS trong môi trường; chỉ đối chiếu contract bằng đọc code ở B1 (plan §5).

## Cốt lõi (file:line)

- `realtime.ts:17-20` `buildRealtimeWebSocketUrl(ticket)` — `?ticket=` + `encodeURIComponent`, không còn `?token=`.
- `realtime.ts:24-55` `fetchWsTicket` — POST `/core/v1/auth/ws-ticket/` Bearer, flat `{ticket, expiresIn}`, fail-closed `null`, không log secret (test `test_fetch_ws_ticket_does_not_log_secrets` PASS).
- `realtime.ts:62-74` `openRealtimeSocket(ticket, ctor?)` — nơi **duy nhất** `new WebSocket` (`realtime.ts:73`); ticket null/rỗng ⇒ `null`, không gọi ctor.
- `WhaleScreen.tsx:262-265` chỉ gọi qua `attemptRealtimeConnection` + `fetchWsTicket(token, API_BASE_URL)`; static test khóa không còn `new WebSocket` trực tiếp trong screen.
- Backoff: `nextReconnectDelayMs` 1s→30s trần (`realtime.ts:76`), `scheduleReconnect` (`WhaleScreen.tsx:227-245`) — polling chỉ trong cửa sổ backoff, `retryAttemptRef.current = 0` khi `onopen` (`WhaleScreen.tsx:283`), cleanup `clearTimeout` (`WhaleScreen.tsx:352-354`); `shouldRetryRealtime` (`realtime.ts:79-87`) dừng khi unmounted/accessToken null.

## Grep sau sửa

- `rg -n "token=" packages/mobile/src` → chỉ còn 3 hit trong **test** (assert phủ định), 0 hit trong source runtime.
- `rg -n "new WebSocket" packages/mobile/src` → 1 hit runtime duy nhất `realtime.ts:73` (+ 2 hit trong static test).

## CHƯA CHẠY / CHƯA XÁC MINH

- Type-check mobile: CHƯA XÁC MINH (exit 1, typescript chưa cài) — xem trên.
- BE regression `ws_ticket`: CHƯA CHẠY (ghi rõ theo B4 #6) — BE không đổi.
- AC6 build mobile thật trên thiết bị/emulator: CHƯA CHẠY — môi trường worker không có thiết bị; để B9 theo plan.
- EOL: file chạm đã normalize CRLF (khớp convention repo); `git diff --numstat`: WhaleScreen 73/10, realtime 110/2, mobile package.json 2/1 (không tràn toàn file).
