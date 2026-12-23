# HANDOFF 2026-12-23 — MOBILE-WS-TICKET-1222 (Slice 4A)

## (a) Trạng thái đạt được

- PR **#752 merged** vào `dev` = `90ee2c764`; ledger Entry 784.
- Mobile (`packages/mobile`) đã chuyển hẳn sang ws-ticket: không còn `?token=` trong runtime source, ticket được lấy mới ở MỖI lần kết nối/kết nối lại, fail-closed khi không lấy được ticket (rơi về polling sẵn có), backoff có generation guard chống mở 2 socket.
- B8 PASS x2 (subq-oc + beam) với mutation cache-ticket-cũ và bỏ isCurrent đều đỏ đúng.

## (b) Việc dở + lệnh tái hiện

1. **Type-check mobile CHƯA XÁC MINH**: môi trường worker không có typescript (`npx --no-install tsc` exit 1). Khi phát hành app, chạy `npx tsc -p packages/mobile/tsconfig.json --noEmit` sau `npm install` ở máy có typescript rồi ghi kết quả vào ledger bổ sung.
2. **AC6 build thật/thiết bị**: build mobile (expo) và mở WS trên thiết bị/emulator trong phiên giao dịch để xác nhận ticket 60s kịp dùng cho handshake trên mạng thật.
3. **Slice 4B** (`WIDGET-SSE-TICKET-ONLY-1222` ở repo `vninvestcharts-widget`): thu hẹp `alertStreamClient.ts` + test fail-closed — theo văn bản audit Slice 4 mục 2, gate bắt buộc `npm run type-check && npm run test && npm run audit:fat-files` ở repo widget.
4. **Tắt `?token=` toàn hệ thống**: chỉ khi đủ 3 cổng DEC-02 (Slice 4A đã ship ở đây, Slice 4B ship, telemetry 7 ngày token=0 theo ngưỡng DEC-03) — xem handoff S5b.

## (c) Blocker cần Owner

- Không blocker. Lưu ý deploy: bản mobile cũ trong tay người dùng vẫn dùng `?token=` cho tới khi cập nhật app — flag compat phía BE giữ `true` cho giai đoạn này là đúng chủ ý.

## (d) Bài học mới

- Lấy ticket mới ở MỖI lần reconnect là yêu cầu sống còn khi ticket single-use: tái dùng ticket cũ (hoặc ticket đã redeem) làm socket chết ngay lần mở đầu.
- Generation guard là mẫu chuẩn cho mọi reconnect loop bất đồng bộ trong mobile: fetch chậm + unmount giữa chừng là race có thật, không phải lý thuyết.
- Test runner ở repo con phải được khai báo root tường minh trong config, nếu không vitest từ repo root sẽ không tìm thấy test nào và báo xanh giả.

## (e) File/branch/worktree còn lại + claim

- Worktree này → gỡ sau commit closeout; xóa branch local/remote đã merge.
- CAS claim `MOBILE-WS-TICKET-1222` → `claim:close` sau commit này; legacy CLAIMS row → `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED (code cũ + test mới) | 16 failed / 1 passed | exit 1 |
| GREEN vitest (19 tests) | OK | gồm generation-race + ticket-cũ mutation tự kiểm |
| check:mobile | PASS | |
| Mutation cache ticket / bỏ isCurrent | đỏ đúng mục tiêu | cả worker và auditor tự làm |
| tsc type-check | CHƯA XÁC MINH | thiếu typescript trong môi trường |
| B8 | PASS x2 | subq-oc + beam |
| AC6 build thiết bị | CHƯA CHẠY | khi phát hành app |
