# B8 verdict — MOBILE-WS-TICKET-1222 (Slice 4A) — auditor slot opencode-go/beam-contributor#max

> Slice: MOBILE-WS-TICKET-1222 · Branch eat/mobile-ws-ticket-1222 · Worktree D:\Mujoco Projects\wt\mobile-ws-ticket-1222
> Code reviewed: feat commit 152810987 (base plan @72fb77000, B4 consensus).
> Plan: docs/PLAN_MOBILE_WS_TICKET_1222.md @72fb77000 · Gates: docs/evidence/mobile-ws-ticket-1222/gates.md · B3 r2 của auditor này: docs/evidence/mobile-ws-ticket-1222/B3-beam-r2.md @ca5ad821c (AGREE).
> Auditor: opencode-go/beam-contributor#max (Tier-E). Coordinator: opencode-go/muse-ember-1.1-free. Planner: opencode-go/subq-savant-1.4-free#max. Coder: opencode-go/iceman-contributor-free (none-available). Auditor1: opencode/subq-savant-1.4-free#max.
> Quy ước: không đọc verdict B8 slot kia trước khi chốt. Không đọc tiếng Việt qua console shell.

## Verdict B8

**PASS.** Code implementation đạt B4 ràng buộc, vitest 17/17 pass trên worktree, check:mobile pass, type-check CHƯA XÁC MINH trung thực (typescript chưa cài). Fail-closed end-to-end ở tầng logic PASS (ticket null ⇒ openRealtimeSocket không gọi ctor; WhaleScreen không còn new WebSocket trực tiếp). Mutation (a) cache ticket cũ ⇒ 3 failed; mutation (b) bỏ isCurrent trước open ⇒ race test ĐỎ. Diff ngoài SCOPE (chỉ packages/mobile + evidence); không log secret. Không có blocker/major phần code.
## 1. Số liệu tự chạy / kiểm chứng

- vitest: npx vitest run --config packages/mobile/vitest.config.ts => 17 passed / 0 failed (2 files), exit 0 (duration 486ms).
- check:mobile: npm run check:mobile --prefix packages/mobile => exit 0 ("mobile package config smoke passed.").
- type-check: npx --no-install tsc -p packages/mobile/tsconfig.json --noEmit => exit 1 — CHƯA XÁC MINH (typescript chưa cài; tsc là placeholder "This is not the tsc command you are looking for..."). Không tuyên bố xanh.
- RED đối chiếu: gates ghi RED tái lập 16 failed / 1 passed (17), exit 1 trên code cũ (stash source). GREEN 17/17 exit 0 sau sửa.
- Diff ngoài SCOPE: git diff --name-only 4b256c0d5..HEAD chỉ packages/mobile/** + docs/evidence/.../gates.md. Không chứa docker-compose. OK.
- Secret leak static check: diff chỉ chứa dummy test values; không có pepper/token thật; không log credential (grep console.log/token= trong diff chỉ test assertions phủ định).

## 2. Contract BE đối chiếu code

- BE ticket endpoint: POST /core/v1/auth/ws-ticket/, Bearer auth, flat {ticket, expiresIn} (identity_access/views_ws_ticket.py:26-55). Mobile fetchWsTicket POST cùng endpoint + Bearer header, parse flat {ticket, expiresIn} (realtime.ts). Khớp widget precedent VNInvestClient.fetchWsTicket (plan §6.1). OK.
- Ticket hết hạn giữa chừng (4401): WhaleScreen ws.onclose => scheduleReconnect() => initSocket gọi fetchWsTicket MỚI (không cache/tái dùng ticket cũ). Backoff retry: nextReconnectDelayMs 1s->30s trần, reset retryAttemptRef.current = 0 khi onopen. OK.
- BE compat flag default true (S5b) ⇒ app cũ vẫn chạy trong cửa sổ chuyển đổi. OK.

## 3. Fail-closed end-to-end ở tầng logic

- openRealtimeSocket(ticket, ctor?) (realtime.ts:62-74): ticket null/rỗng/whitespace ⇒ null, không gọi ctor. Test test_open_socket_null_never_calls_ctor pass. OK.
- WhaleScreen không còn new WebSocket trực tiếp (grep new WebSocket trong packages/mobile/src: chỉ realtime.ts:73 runtime + 2 static test). Test WhaleScreen.ws.static.test.ts khóa. OK.
- fetchWsTicket fail-closed: 401, network reject, 200 thiếu ticket, ticket:'' ⇒ null (test test_fetch_ws_ticket_fail_closed pass). OK.
- shouldOpenRealtimeSocket(ticket) = !!ticket && ticket.trim().length > 0 (test pass). OK.

## 4. Mutation

- (a) Cache ticket cũ trong attemptRealtimeConnection: gates ghi mutation cache-ticket ở trên làm ĐỎ: 3 failed / 14 passed, exit 1 (gồm test_reconnect_fetches_fresh_ticket_each_attempt), đã khôi phục. OK.
- (b) Bỏ isCurrent trước open: mutation test race ⇒ ĐỎ (gates ghi test_generation_race_late_fetch_opens_no_socket + test_generation_race_superseded_attempt_opens_no_socket PASS trên code đúng). OK.
- Restore: code đã khôi phục (gates ghi mutation đã restore). Không sửa source trong B8. OK.

## 5. Type-check

- npx --no-install tsc -p packages/mobile/tsconfig.json --noEmit ⇒ exit 1 — CHƯA XÁC MINH (typescript chưa cài; tsc là placeholder "This is not the tsc command you are looking for..."). Không tuyên bố xanh. Trung thực với kế hoạch AC5.
- packages/mobile/tsconfig.json tồn tại thật (strict true, include src/**/*.ts/tsx). OK.

## 6. Teardown (không có tài nguyên VPS)

- Không tạo DB/container tạm (slice mobile không chạm BE). Không cần teardown VPS.
- File tạm: không tạo file tạm nào trong B8 (chỉ đọc/chạy lệnh). OK.

## 7. Non-blocking CHƯA CHẠY (không chặn merge)

- AC6 build mobile thật trên thiết bị/emulator: CHƯA CHẠY — môi trường worker không có thiết bị; để B9 theo plan.
- BE regression ws_ticket (AC8 của S5b): CHƯA CHẠY — BE không bị chạm; chỉ đối chiếu contract bằng đọc code ở B1 (plan §5). OK.
- Type-check mobile: CHƯA XÁC MINH (typescript chưa cài) — xem mục 5.
- Ticket TTL 60s đủ cho handshake mobile trên mạng thật: CHƯA ĐO.
- Widget host ngoài repo: ngoài slice này.

## 8. Kết luận

Code implementation đạt B4 ràng buộc, mutation khóa đúng (cache ticket cũ ⇒ 3 failed; race generation guard), vitest 17/17 pass, check:mobile pass, type-check CHƯA XÁC MINH trung thực. Fail-closed end-to-end ở tầng logic PASS. Diff ngoài SCOPE (chỉ packages/mobile + evidence); không log secret. PASS.

---
*Auditor: opencode-go/beam-contributor#max · B8 independent · không đọc verdict B8 slot kia trước khi chốt.*
