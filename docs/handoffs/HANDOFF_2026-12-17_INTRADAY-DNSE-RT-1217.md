# HANDOFF 2026-12-17 — INTRADAY-DNSE-RT-1217 (+ DNSE-primary strategy)

## (a) Trạng thái đạt được

- PR **#734 merged** vào `dev` = `ba73e3416`, deploy staging exit 0 verify PASS.
- Fix: `_dnse_quote` factory (1 điểm import DNSEQuote), DNSE realtime dùng credential hệ thống, `order='desc'` + sort asc, `_RateLimitWatcher`, empty frame không record circuit, kill-switch `INTRADAY_DNSE_RT_ENABLED` (default true), `MAX_PAGES` parse an toàn, không log secret/last_error.
- **AC7 verify trong phiên** (14:25 ICT 17/12): `_fetch_dnse_realtime_frame('VNM',100,creds)` → 100 dòng (time/price/volume/side), bản ghi mới nhất 14:25:26 = hiện tại ⇒ order desc + credential + watcher chạy thật.
- Kế hoạch chiến lược DNSE-primary rev2 (F1-F6, Q1-Q8, 10 slice) tại `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` @ `dcdc7ede4`, đã qua 2 audit (NEED_REVISION vòng 1 → rev2 đóng).
- Backfill gap tick DNSE 04/12-16/12 hoàn tất trên staging: 535 cặp OK, 1 skipped, 175 empty (không có dữ liệu), 0 lỗi, 0 rate-limit.

## (b) Việc dở + lệnh tái hiện

1. **S0 đo lường** (slice đầu của chiến lược `DNSE-MEASURE-0120`): baseline req/h theo provider/domain, live probe WS schema, quota theo api_key vs account. Chưa mở claim.
2. **Queue backlog** (`manual_on_demand` ~46k, `enrichment_eod` ~6k, `enrichment_offhours` ~15k): chưa xả theo Ops Guardrails (phải đo lại số thật + có budget S1). Kiểm:
   `ssh root@14.225.255.47 'for q in manual_on_demand enrichment_eod enrichment_offhours; do echo -n "$q="; docker exec vninvest-core-redis redis-cli -n 3 LLEN $q; done'`
3. **AC5 job sâu Chủ nhật** của slice VCI-GUARD: theo dõi CN 20/12 (1825 ngày, VCI-only serial) — escalate nếu ≥9000s.
4. **Depth chart thật**: cần S3 (DNSE WS `top_price`) trước; hiện `RealtimeDepthChartView` trả rỗng trung thực.
5. **KBS**: vẫn DROP IP từ VPS (curl exit 28) — chỉ dùng lại khi KBS mở chặn hoặc đổi egress.

## (c) Blocker cần Owner

- Không blocker cho phần đã merge. Chờ quyết định vận hành: có xử lý backlog queue ngay không (cần slice ops), có mua gói DNSE trả phí không (directive Q3: defer), và có mở S0 ngay không.

## (d) Bài học mới

- Audit thật bắt được rò secret qua log `last_error` mà test cũ bỏ sót (sentinel proof) — củng cố L-V04 (mọi khẳng định phủ định cần test dương tính + sentinel đủ dài).
- `order='asc'` mặc định của vnbroker là bẫy im lặng: dữ liệu "có" nhưng là 50 lệnh đầu phiên.
- Đếm "418/429" bằng grep log thô có false-positive mili-giây (đã ghi ở Entry 765/766).

## (e) File/branch/worktree còn lại + claim

- Worktree: `D:\Mujoco Projects\wt\intraday-dnse-rt-1217` (branch `feat/intraday-dnse-rt-1217`) — dọn sau commit B9 này.
- CAS claim `INTRADAY-DNSE-RT-1217`: đóng bằng `npm run claim:close -- --slice INTRADAY-DNSE-RT-1217` sau commit này; legacy CLAIMS row chuyển `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED VPS (§8.1) | exit 1 (đúng kỳ vọng) | 3 fail-before đỏ thật + guard |
| GREEN VPS | exit 1 | 75 tests / 6F+1E pre-existing, module mới 12/12 PASS |
| B3 audit | AGREE x2 vòng 2 | `B3_RT_*_r2.md` |
| B8 audit | NEED_REVISION (N1) → fix → AGREE x2 | `B8_RT_*_r2.md` |
| check-multi-agent / check-experiment-env / normalize-eol / makemigrations --check | exit 0 | |
| Pre-push gate | SKIP có waiver | `SKIP_PRE_PUSH_GATE=1` |
| Deploy + verify staging | exit 0 / PASS | `ba73e3416` |
| AC7 E2E trong phiên | PASS | 100 dòng DNSE realtime, newest = now |
