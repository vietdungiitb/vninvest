# B8 verdict - DNSE-WS-LIVE-FIX-1221 (live-fix-3) (auditor 2: subq-oc)

- Ngay: 2026-12-23
- Doi tuong: code @ `90ff2539c` (HEAD), pham vi hep diff `3858434d4..90ff2539c`, worktree `D:\Mujoco Projects\wt\dnse-ws-live-fix-1221`.
- Da doc: gates.md (muc live-fix-3), diff code/test, `session_phase.py`, `dnse_ws_stream.py`, `queue_policy.py`, `settings.py`, evidence PROBE_REPORT. Khong doc verdict auditor1 truoc khi chot.
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - coder fix: `opencode-go/subq-savant-1.4-free#max`
  - auditor 2 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 1: `opencode-go/beam-contributor#max`
  - highest-variant: `#max` theo dispatch.
- Claim: `origin/vnsc-claims:DNSE-WS-LIVE-FIX-1221.json` in-progress; khong mutate claim.

## Verdict

**NEED_REVISION O1 O2 O3** (O1 major; O2, O3 moderate). Queue routing, bo `trade` khoi subscribe list, mapping tradingSessionId va mutation deu dat; nhung chua co bang chung `trade_extra` bao phu day du `trade` (co the mat tick thuong), side encoding chua chung minh voi gia tri that, va khong co frame `te` that trong evidence de doi chieu.

## So lieu tu chay (VPS staging)

Moi truong: image `vninvest-core-api:cutover`, code mount tu HEAD, DB tam `lf3_*`, Redis db15, network `vninvest-staging_vninvest_network`, teardown DROP ... WITH (FORCE).

| # | Gate | Ket qua |
|---|---|---|
| 1 | Targeted `market_data.tests.test_dnse_ws_stream_bridge_starvation_1223` | Found 7 / **Ran 7 in 0.101s / OK** / exit 0 |
| 2 | Regression S3/S7 subset (runtime, prodpath, dedup, config_session, depth_chart_ws_0122, new) | Found 95 / **Ran 95 in 1.430s / OK (skipped=1)** / exit 0 - khop so worker 95 |
| 3 | Mutation: bo `normalize_tick_side` trong `_build_tick_row_from_stream` (ban copy VPS) | **FAILED (failures=2)**: `test_auction_match_types_force_unknown`, `test_time_fallback_ato_window_unknown`; phan con lai OK |
| 4 | Teardown | Redis db15 = **0 key**; **0 DB `lf3`** con lai |

## Kiem code 3 diem sua

| Diem | Ket qua | Bang chung |
|---|---|---|
| Bridge queue | DUNG | `queue_policy.py`: `bridge_dnse_ws_ticks` + periodic `bridge-dnse-ws-ticks-5s` tu `market_serving_realtime` sang `realtime_stream_ingest`; `settings.py:741` fallback `realtime_stream`; test :36-43 assert route that. `docker-compose.prod.yml:291` core-worker-realtime-stream consume `realtime_stream`. |
| Subscribe | DUNG nhung chua du bang chung phu | `dnse_ws_stream.py:983` `channel_aliases=['trade_extra']` (+quote); test :45-49 assert `['trade_extra','quote']` va khong co `trade`. |
| tradingSessionId | DUNG | `dnse_ws_stream.py:529-537`: 10 ATO/30 ATC/40 NormalMatch/80 HALT/99 CLOSED; side rong khi HALT/CLOSED `:905-908`; test :64-73. |
| Bridge normalize | DUNG | `_build_tick_row_from_stream` `:590-598` goi `normalize_tick_side`; mutation 2 ATO test DO. |

## Objections

### O1 (major) - `trade_extra` thay `trade` chua duoc chung minh la superset; co the mat tick thuong

- `dnse_ws_stream.py:983` doi subscribe sang `trade_extra`; test :45-49 chi kiem danh sach channel, KHONG kiem te bao phu du trade.
- vnbroker 3.12.0 trong container: `connector/dnse/ws_channels.py:13-16` map `trade -> tick`, `trade_extra -> tick_extra` - hai kenh rieng. Tai lieu strategy trong repo liet ke ca `tick.{board_id}` + `tick_extra` (side/avg) (`docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md:76,124`), tuc te la kenh bo sung.
- Payload that: `docs/evidence/dnse-measure-0120/PROBE_REPORT.md:25-27` CHUA CHAY - khong co frame `te` that trong evidence.
- Neu `tick_extra` khong phat lai toan bo trade cua `tick`, doi subscribe se lam mat tick continuous. Can bang chung truoc khi merge: dem frame/volume `t` vs `te` trong 1 phien; hoac subscribe ca hai + dedup theo (symbol,timestamp,price,volume,match_type,side); hoac giu `trade` cho tick thuong va `te` cho side ATO/ATC.

### O2 (moderate) - Side encoding chua chung minh; `normalize_tick_side` chi nhan BUY/SELL

- `_build_stream_fields` `:905` lower raw side (`'B'` -> `'b'`). `_build_tick_row_from_stream` `:590-598` dung `normalize_tick_side`; `session_phase.py:81-90` chi chap nhan raw `BUY`/`SELL` (uppercase) hoac match_type bat dau buy/sell; `'b'/'s'` => `UNKNOWN`.
- Test :69-73 chi dung `'SELL'`. Neu DNSE `te` tra `'B'/'S'` (pho bien), moi tick continuous thanh UNKNOWN - mat side that.
- De nghi: chuan hoa qua `_normalize_side` truoc, hoac mo rong `normalize_tick_side`; them test `'B','S','BUY','SELL',''`.

### O3 (moderate) - Chua co fixture `te` that; mapping chi test session id dang string

- Test :65-67 chi `'10'..'99'` string; code `str()` nen int cung chay, nhung chua test int/None/la.
- Khong co frame `te` that da scrub de nap handler (PROBE_REPORT chua chay), va vnbroker khong parse `tradingSessionId` nen khong doi chieu duoc tu client.
- De nghi: luu 1 frame te that (da scrub secret) vao evidence + test int/str session id, side rong/la.

## Diem dung can giu

- Bridge route/periodic/settings fallback -> `realtime_stream`; worker consume queue that.
- Chi subscribe `trade_extra` (+quote), khong con `trade` trong danh sach (tranh 2 kenh cung tick neu te la superset).
- Map 10/30/40/80/99; side rong cho HALT/CLOSED; bridge normalize ATO/ATC -> UNKNOWN.
- Mutation normalize lam ATO test DO.
- Targeted 7 OK, regression 95 OK (skip depth chart ngoai pham vi).
- Khong doi BE contract hay compose trong B6.

## CHUA XAC MINH / CHUA CHAY

- `te` frame that: field type/value (tradingSessionId so hay chuoi, side `B/S` hay `BUY/SELL`), te co phu du trade khong - CHUA XAC MINH (khong co payload mau trong evidence).
- Deploy + beat reconcile (`PeriodicTask.queue`) + live verify (`LLEN realtime_stream`, `frames_trade`, `IntradayTick source=dnse_ws` tang) - CHUA CHAY (worker khong deploy), gates:80-81.

## Phuong phap & gioi han

- Da doc: diff `3858434d4..90ff2539c` (dnse_ws_stream, queue_policy, settings, test moi + 2 test cu), `session_phase.py`, gates live-fix-3, PROBE_REPORT, DNSE_PRIMARY_STRATEGY_PLAN, test file moi.
- Da kiem trong container vninvest-core-api: `vnbroker/connector/dnse/ws_channels.py` CHANNEL_ALIASES (trade->tick, trade_extra->tick_extra); grep `tradingSessionId` trong vnbroker = 0 (khong parse).
- Da chay VPS: targeted 7, regression 95, mutation normalize, teardown verify.
- Khong doc verdict auditor1; khong sua source trong worktree (mutation tren ban copy /tmp).