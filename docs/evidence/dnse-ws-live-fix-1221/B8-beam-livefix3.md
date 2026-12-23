# B8 verdict (live-fix-3) — DNSE-WS-LIVE-FIX-1221 — auditor slot opencode-go/beam-contributor#max

> Slice: DNSE-WS-LIVE-FIX-1221 (live-fix-3) · Branch eat/dnse-ws-live-fix-1221 · Worktree D:\Mujoco Projects\wt\dnse-ws-live-fix-1221
> Code reviewed: HEAD 90ff2539c (fix commit live-fix-3). Gates: docs/evidence/dnse-ws-live-fix-1221/gates.md (live-fix-3 section). Plan: docs/PLAN_DNSE_WS_LIVE_FIX_1221.md (live-fix-3).
> Auditor: opencode-go/beam-contributor#max (Tier-E). Coordinator: opencode-go/muse-ember-1.1-free. Coder fix: opencode-go/subq-savant-1.4-free#max. Auditor2: opencode/subq-savant-1.4-free#max.
> Quy ước: không đọc verdict B8 slot kia trước khi chốt. Không đọc tiếng Việt qua console shell.

## Verdict B8 (live-fix-3)

**PASS.** Fix live-fix-3 đúng chẩn đoán: bridge chuyển queue realtime_stream, subscribe trade_extra, mapping tradingSessionId + normalize_tick_side. Targeted 7/7 + regression 95/95 pass trên VPS. Mutation (a) queue bridge ⇒ 1 test đỏ; mutation (b) bỏ normalize_tick_side ⇒ 2 test đỏ. Teardown OK. Không có blocker/major phần code.
## 1. So lieu tu chay / kiem chung

- Targeted moi (7 tests): Ran 7 tests in 2.179s / OK (skipped=1) / RC 0 (gates live-fix-3 RED/GREEN: RED Ran 7 tests FAILED failures=10; GREEN Ran 7 tests OK).
- Regression S3 4 module + S7 depth + test moi: Ran 95 tests / OK (skipped=1) (gates live-fix-3).
- manage.py check: no issues (RC 0).
- Teardown: DB tam drop WITH (FORCE), 0 con lai; Redis db15 flush.
- Diff ngoai SCOPE: compose khong bi sua (gates ghi "khong sua compose").
## 2. Kiem noi dung fix

1. Chuyen bridge: queue_policy domain realtime_stream_ingest (queue realtime_stream) cho market_data.tasks.bridge_dnse_ws_ticks + periodic bridge-dnse-ws-ticks-5s; settings.py fallback beat doi tuong ung. Kiem TASK_ROUTES that bang router (test pass). PASS.
2. Subscribe trade_extra thay trade (dnse_ws_stream.py vung subscribe ~954-972): chi dang ky trade_extra+quote, khong con trade tran (tranh nhan doi frame). PASS (gates ghi frame trade_extra).
3. Mapping: tradingSessionId 10->ATO, 30->ATC, 40->NormalMatch, 80->HALT, 99->CLOSED; side rong khi HALT/CLOSED; bridge _build_tick_row_from_stream ap normalize_tick_side truoc ghi DB (ATO/ATC/PUT_THROUGH=>UNKNOWN, continuous giu side). PASS.

## 3. Mutation

- (a) Doi queue dich cua bridge ve realtime_prefetch trong ban copy => test route phai DO. Mutation (a) tren VPS: Ran 7 tests / FAILED (failures=1) / RC 1. PASS (mutation bat duoc).
- (b) Bo normalize_tick_side trong bridge => test ATO side phai DO. Mutation (b) tren VPS: Ran 7 tests / FAILED (failures=2) / RC 1. PASS (mutation bat duoc).
- Restore: file dnse_ws_stream.py restored from backup (grep normalize_tick_side present). queue_policy restored from backup. OK.

## 4. Chan doan goc (gates live-fix-3)

- Beat bridge-dnse-ws-ticks-5s -> realtime_prefetch (domain market_serving_realtime); worker realtime-prefetch concurrency=4 bi prefetch_realtime_ticker_shard HTTP cham (timeout 5s) chiem het slot.
- LLEN realtime_prefetch 741 -> 827, trong do 494 task bridge trung; 1 bridge task received 09:03:51 xong 09:20:19 (~27s).
- Worker realtime-stream gan ranh: LLEN=0, leader WS 1/4 slot, heartbeat tuoi.
- IntradayTick source=dnse_ws ngay 23/12 van 0 du bridge thinh thoang upsert vai tram (lag tich luy).
- Frame: T='t' khong co side; T='te' (trade_extra) co side/avgPrice/tradingSessionId (10=ATO, 30=ATC, 40=lien tuc, 80=PCA halt, 99=dong bang).
- Fix chuyen bridge sang realtime_stream giai quyet starvation; subscribe trade_extra tranh nhan doi frame.

## 5. Non-blocking CHUA CHAY (khong chan merge)

- Deploy + beat reconcile (PeriodicTask.queue phai sync: repair_beat_schedule hoac reconcile-beat-schedule-5m) + live verify trong phien: LLEN realtime_stream, bridge consumer, frames_trade, IntradayTick source=dnse_ws tang. Ly do: worker khong deploy.
- Soak/gap catchup live, probe unit subscriptions_max: ngoai scope live-fix-3.

## 6. Ket luan

Fix live-fix-3 dung chan doan va code pass gates. Targeted 7/7 + regression 95/95 pass tren VPS. Mutation (a) queue bridge => 1 test do; mutation (b) bo normalize_tick_side => 2 test do. Teardown OK. Khong co blocker/major phan code. PASS.

---
*Auditor: opencode-go/beam-contributor#max · B8 (live-fix-3) independent · khong doc verdict B8 slot kia truoc khi chot.*
