# B3 r2 verdict — MOBILE-WS-TICKET-1222 (Slice 4A) — auditor slot opencode-go/beam-contributor#max

> Slice: MOBILE-WS-TICKET-1222 · Branch eat/mobile-ws-ticket-1222 · Worktree D:\Mujoco Projects\wt\mobile-ws-ticket-1222
> Plan reviewed: docs/PLAN_MOBILE_WS_TICKET_1222.md @ 72fb77000.
> Verdict r1 của auditor này: docs/evidence/mobile-ws-ticket-1222/B3-beam.md @ af470646 (AGREE).
> Verdict r1 slot auditor1: docs/evidence/mobile-ws-ticket-1222/B3-subq-oc.md @ 11e282d6c (NEED_REVISION O1-O3) (đã đọc trước khi chốt r2).
> Auditor: opencode-go/beam-contributor#max (Tier-E). Coordinator: opencode-go/muse-ember-1.1-free. Planner: opencode-go/subq-savant-1.4-free#max. Coder dự kiến: opencode/muse-ember-1.1-free#max. Auditor1: opencode/subq-savant-1.4-free#max.
> Quy ước: không đọc verdict r2 slot kia trước khi chốt. Không đọc tiếng Việt qua console shell.

## Verdict r2

**AGREE (with reservations N1–N3).** Plan revision B3 vòng 1 đóng O1–O3 của auditor1 và R1–R4 của auditor này. Không có blocker/major mới về thiết kế; các điểm còn lại là nuance triển khai/verify, không chặn plan vào B5.
## 1. Bang dong objections auditor1 (O1-O3)

O1 backoff retry: CLOSED - §6.3 line 97-108: pure helpers openRealtimeSocket, nextReconnectDelayMs, shouldRetryRealtime, scheduleReconnect trong WhaleScreen; initSocket fetchWsTicket moi moi lan; cleanup clearTimeout + closeSocket + clearPolling dong 108.
O2 lenh vitest nguyen van: CLOSED - AC5 dong 137: npx vitest run --config packages/mobile/vitest.config.ts (config co root: __dirname); dieu kien tien quyet npm install root.
O3 openRealtimeSocket la noi duy nhat new WebSocket: CLOSED - §6.3 dong 101: "new WebSocket CHI nam trong helper nay"; static test WhaleScreen.ws.static assert khong co new WebSocket trong screen.

## 2. Bang dong reservations auditor nay (R1-R4)

R1 AC5 type-check command tham chieu tsconfig khong ton tai: CLOSED (mot phan) - AC5 dong 137 ghi packages/mobile/tsconfig.json TON TAI (da tu kiem) nhung typescript khong thay o root/mobile => npx --no-install tsc CHUA XAC MINH. Plan §14 #1 trung thuc. tsconfig da ton tai that (da kiem Test-Path True).
R2 Test runner phu thuoc root node_modules: CLOSED (spec) - AC5 dong 137 ghi dieu kien tien quyet npm install tai repo root (can mang registry; node_modules chua co) -> npx vitest run --config packages/mobile/vitest.config.ts PASS.
R3 fetchWsTicket timeout 15s co comment precedent: CLOSED - §6.1 dong 87 ghi comment "mobile chua co precedent fetch-timeout - da grep http.ts/coreApiClient.ts khong thay; 15s theo pattern ticket fetch cua widget - ghi comment trong code vi mobile chua co precedent".
R4 BE contract regression ghi nhan dung pham vi: CLOSED - §8 va AC5 dong 137 ghi BE contract khong sua; test ticket endpoint hien huu neu regression AC8 cua S5b chay; khong chay BE suite trong slice mobile la chap nhan duoc (slice chi cham mobile).

## 3. Bang so do hien trang (read-only)

- Caller duy nhat new WebSocket: WhaleScreen.tsx:223 (grep toan mobile: chi 1 hit). OK.
- token= trong mobile: chi realtime.ts:19 (URL hien tai). Sau sua phai 0 hit. Plan AC1/AC4 yeu cau grep 0. OK.
- packages/mobile/tsconfig.json: ton tai that (da kiem Test-Path True; noi dung strict true, include src/**/*.ts/tsx). OK.
- typescript installed: khong co o root/mobile (node_modules/.bin/tsc absent). Plan AC5 ghi CHUA XAC MINH. OK.
- BE ticket contract: doc truc tiep identity_access/views_ws_ticket.py (flat {ticket, expiresIn}). OK.

## 4. Kiểm không hồi quy các mục đã đóng

- EVIDENCE-START + Evidence plan đầy đủ theo checklist workflow mới.
- Fail-closed thật: ticket null ⇒ không mở socket, fallback polling.
- Token không trong URL/log (sau sửa).
- Caller duy nhất WhaleScreen; grep caller toàn mobile.
- BE contract không đổi; app cũ vẫn chạy trong cửa sổ chuyển đổi.
- Retry/backoff giữ pattern hiện hữu, không phát minh mới.
- Planted-bug dự kiến rõ (trả lại ?token=, bỏ null-check, bỏ encodeURIComponent, bỏ reset retryAttemptRef, tái dùng ticket cũ khi reconnect).
- Refusal semantics: fail-closed null (không throw).

## 5. Findings mới (N1-N3) - reservations, khong chan plan

- N1 (minor) - Plan §14 #3 co stray text \n3b. (dong 196: "CHUA CHAY.
3b. Hanh vi timer/backoff..."). Can sua typo truoc commit plan. Khong chan plan.
- N2 (minor) - AC5 type-check npx --no-install tsc se fail neu tsc khong cai; plan da ghi CHUA XAC MINH. OK, nhung nen ghi ro trong gates sau khi worker chay (exit code hoac CHUA XAC MINH). Khong chan plan.
- N3 (minor) - WhaleScreen hien tai chua import API_BASE_URL/fetchWsTicket; plan SCOPE dong 43-44 se them. OK.

## 6. Diem dung can giu

1. EVIDENCE-START + Evidence plan day du theo checklist workflow moi.
2. Fail-closed that: ticket null ⇒ khong mo socket, fallback polling.
3. Token khong trong URL/log (sau sua).
4. Caller duy nhat WhaleScreen; grep caller toan mobile.
5. BE contract khong doi; app cu van chay trong cua so chuyen doi.
6. Retry/backoff giu pattern hien huu, khong phat minh moi.
7. Planted-bug du kien ro (tra lai ?token=, bo null-check, bo encodeURIComponent, bo reset retryAttemptRef, tai dung ticket cu khi reconnect).
8. Refusal semantics: fail-closed null (khong throw).
9. openRealtimeSocket la noi duy nhat new WebSocket; static test WhaleScreen.ws.static khoa.

## 7. Ket luan cho coordinator

Plan MOBILE-WS-TICKET-1222 @ 72fb77000 du dieu kien vao B5. Reservations N1-N3 la typo/feasibility type-check va nuance trien khai, co the dong trong coder step/evidence ma khong chan plan. Khong co NEED_REVISION ky thuat; khong co citation sai material; khong co blocker/major.

---
*Auditor: opencode-go/beam-contributor#max · B3 r2 independent · khong doc verdict r2 slot kia truoc khi chot.*
