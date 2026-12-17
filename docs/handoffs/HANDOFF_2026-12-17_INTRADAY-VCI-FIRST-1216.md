# HANDOFF 2026-12-17 — INTRADAY-VCI-FIRST-1216

## (a) Trạng thái đạt được

- Merge: PR **#733** vào `dev` = `c6ebf3408` (17/12 10:07 ICT), deploy staging exit 0, `--verify` PASS.
- Code: VCI-first candidates (skip provider health-circuit mở), warm circuit per-(symbol,provider) `warm:circuit:{symbol}:{provider}`, empty-frame không poison circuit, giữ compat `_circuit_open(symbol)`/`skipped_circuit`/signature fetch/timeout caller.
- Ops mitigation đã chạy thật 10:08–10:16 ICT 17/12: `VnbrokerRuntimeConfig.data_source` KBS→VCI (row `default`), xóa 24 provider-circuit + 79 warm-circuit keys; warm VNM/VCB → `sources=['VCI']`, inserted 200; **`IntradayTick.max` 03/12 → 17/12 03:09 UTC**; sau chunk 30 mã: 2.378 tick/37 mã hôm nay.
- Evidence: `docs/evidence/intraday-vci-first-1216/` (plan, B3×8 verdicts, B4 waiver, gates, RED/GREEN logs, B8×2). Ledger Entry 766.

## (b) Việc dở + lệnh tái hiện

1. **Verify warm đầy đủ sau vài chu kỳ beat** (300s): `docker exec -w /app/src vninvest-core-api python manage.py shell -c "from service_ops.models import ServiceRunLog; qs=ServiceRunLog.objects.filter(service__service_key='vnbroker_intraday_tape').order_by('-started_at')[:5]; [print(r.started_at, r.status, str(r.output_summary)[:300]) for r in qs]"` — kỳ vọng `warmed_up_count>0, sources` có VCI.
2. **Whale/CVD artifacts**: lúc 10:16 ICT `OrderFlowEvent` hôm nay = 0, `SessionFacts` 17/12 = 0 (materializer chưa chạy chu kỳ mới). Kiểm lại:
   `docker exec -w /app/src vninvest-core-api python manage.py shell -c "from signal_intelligence.models import OrderFlowEvent; from market_serving.models import SessionFacts; print(OrderFlowEvent.objects.filter(created_at__date='2026-12-17').count(), SessionFacts.objects.filter(session_date='2026-12-17').count())"`
3. **Backfill lịch sử tick gap 04/12–16/12 bằng DNSE** (đã chứng minh chạy được): `backfill_intraday_tick_system.run(symbol='VNM', trade_date='2026-12-15')` → `{'status':'ok','ticks':2628}`. Orchestrator `enqueue_dnse_quarterly_backfill.run(days_back=14, symbols_group='vn100_watchlist')` **chưa chạy được** vì broker connection refused trong shell context + queue `manual_on_demand` đã tồn tải 46k message; chạy từng mã/ngày đồng bộ (hoặc qua run_now) khi queue được xử lý.
4. **DNSE realtime tape** vẫn fail "cần api_key" (realtime path không có credential env; backfill path có credential hệ thống qua `SystemBrokerCredential`) → slice riêng `INTRADAY-DNSE-RT` (đã bàn, chưa mở claim).

## (c) Blocker cần Owner

- Không blocker cho phần đã merge. Cần quyết: (i) queue backlog 46k `manual_on_demand`/6k `enrichment_eod`/15k `enrichment_offhours` — slice ops riêng hay purge; (ii) KBS mở chặn IP hay tiếp tục VCI-only; (iii) có duyệt slice DNSE realtime credential không.

## (d) Bài học mới

- Ops mitigation phải xóa **cả** key circuit cũ (`warm:circuit:{symbol}`) lẫn key mới (`warm:circuit:{symbol}:{provider}`) — lần đầu chỉ xóa key provider nên warm vẫn 0; đủ điều kiện ghi lesson ở phiên sau.
- `Vnbroker().stock()` không nhận credential; muốn DNSE ở realtime phải dùng `DNSEQuote(api_key, api_secret)` trực tiếp như history path.

## (e) File/branch/worktree còn lại + claim

- Worktree: `D:\Mujoco Projects\wt\intraday-vci-first-1216` (branch `feat/intraday-vci-first-1216`) — dọn sau commit B9 này (gỡ worktree, xóa branch local + remote).
- CAS claim `INTRADAY-VCI-FIRST-1216`: đóng bằng `npm run claim:close -- --slice INTRADAY-VCI-FIRST-1216` sau commit này; legacy CLAIMS row → `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED VPS | exit 1 (đúng kỳ vọng) | 96 tests / 9F+8E |
| GREEN VPS | exit 1 | 96 / 7F+1E — 8 pre-existing đối chứng base dev |
| check-multi-agent / check-experiment-env / normalize-eol / makemigrations --check | exit 0 | |
| Pre-push gate | SKIP có waiver | `SKIP_PRE_PUSH_GATE=1`, ghi evidence/PR body |
| Deploy + verify staging | exit 0 / PASS | `c6ebf3408` |
| Ops mitigation + warm verify | PASS | VNM/VCB sources=['VCI'], tick max 17/12 |
| Whale/CVD artifacts | CHƯA CHẠY (chờ materializer) | 0 tại thời điểm đo 10:16 ICT |
