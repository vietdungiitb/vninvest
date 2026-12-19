# B8 AUDIT VERDICT - DNSE-WS-REALTIME-0121 (subq-go)

- Auditor nay: `opencode-go/subq-savant-1.4-free#max` (khop system-reported: provider `opencode-go`, model `subq-savant-1.4-free`).
- Identity: coordinator `opencode-go/muse-ember-1.1-free`; planner `opencode-go/beam-contributor#max`; coder `opencode-go/iceman-contributor-free` (highest-variant: none-available); auditor con lai `opencode/hy4-flash-free#high`.
- Doi tuong B8: HEAD `0902fa79a` (code `835402941` + fix settings `1b1f1f6b2` + test stabilize `d62c05f25`/`04b592069`), branch `feat/dnse-ws-realtime-0121`.
- Da doc: plan @ `ed2b1f1d1`, `B4-consensus.md`, `gates.md`, `B3-subq-go-final.md` (minh). KHONG doc verdict B8 cua slot kia truoc khi chot.
- Claim: `DNSE-WS-REALTIME-0121` in-progress; `claim:heartbeat` exit 0 dau phien.
- Ngay: 2026-12-19. Che do: CHI DOC + chay kiem chung; KHONG sua source.

## Verdict: NEED_REVISION

Blocker: 3 - Major: 5 - Minor: 8.

Test suite xanh that tren VPS (37/37, regression 135 OK, `manage.py check` OK) nhung duong that trong production bi hong o 3 cho ma suite khong phu: khoi tao client DNSE sai signature, ten kenh subscribe sai format, va bridge inline trong event loop voi `BLOCK 0` gay treo. Them cac major ve ack-sau-loi-ghi, proactive reconnect bi coi la gap, catch-up thieu credential he thong, mutation diem acquire thu nhat khong bi bat, va REST dedup seq=0.

## So lieu tu chay (VPS staging, DB tam rieng)

- Code: tar worktree HEAD `0902fa79a` -> `/tmp/b8-wt-subq`, mount vao container `vninvest-core-api:cutover` (network `vninvest-staging_vninvest_network`), DB tam `dnse_ws_b8_subq_1221` tren `vninvest-core-db` (runbook §12.3).
- Targeted 3 module moi: `Ran 37 tests in 0.075s` - `OK` - RC 0. (Khop gates: 37.)
- `manage.py check`: `System check identified no issues (0 silenced).` - RC 0.
- Regression 7 module AC10 (test_vnbroker_realtime_latest, test_vnbroker_adapter_circuit_fallback, test_provider_metrics, market_serving.tests.test_realtime_prefetch, test_provider_budget, test_circuit_v2, test_auction_isolation): `Ran 135 tests in 11.328s` - `OK (skipped=39)` - RC 0.
- Settings.py tai HEAD: 54172 bytes, UTF-8 hop le, 0 null byte, khong BOM (`22 22 22` = `"""`), diff vs base = +29/-0. Khong con `ret++`.
- Diff 015f80716..HEAD: 10 file, tat ca trong SCOPE; KHONG co `docker-compose*` hay `entrypoint.sh` (doi chieu ca `origin/dev..HEAD`). Khong match pattern secret hardcode trong diff.
- Teardown: `DROP DATABASE ... WITH (FORCE)` RC 0; `SELECT count(*) ... LIKE 'dnse_ws%'` = 0; da xoa `/tmp/b8-wt-subq`, tar, cac ban copy mutation.

## Mutation results (tang that, khong mock ham ngoai)

| # | Mutation | Test chon | Ky vong | Ket qua that |
|---|---|---|---|---|
| a | `dedup_key = f"ws:{symbol}:{entry_id}"` -> `f"ws:{entry_id}"` (`dnse_ws_stream.py:477`) | `BridgeConsumerGroupTests::test_two_symbols_same_entry_id_both_upserted` | DO | **DO** (`FAILED (failures=1)`, RC 1) |
| b1 | `priority=priority` -> `priority='backfill'` tai diem acquire 1 (`vnbroker_adapter.py:1599`) | `GapCatchupTests::test_fetch_intraday_tape_history_uses_priority_at_both_acquire_points` | DO | **XANH (RC 0) - BLIND SPOT** (test mock `_fetch_dnse_raw_trades` nen khong thay acquire ben trong) |
| b2 | `priority=priority` -> `priority='backfill'` tai diem acquire 2 (`vnbroker_adapter.py:1678`) | `GapCatchupTests::test_fetch_intraday_tape_history_df_fallback_uses_priority` | DO | **DO** (RC 1) |
| c | `LeaderLock.acquire`: `ok = self.redis.set(..., nx=True, ...)` -> `ok = True` (`dnse_ws_stream.py:268`) | `ServiceRuntimeTests::test_leader_lock_prevents_second_instance` | DO | **DO** (RC 1) |

Ket luan mutation: 3/4 bat duoc; mutation o diem acquire thu nhat KHONG bi bat (X7).

## Bang B4 constraint

| # | Rang buoc B4 | Ket qua | Bang chung |
|---|---|---|---|
| 1 | dedup `ws:{symbol}:{entry}` | DAT | `dnse_ws_stream.py:477`; `tick_dedup.py:59-62`; test dedup + runtime (mutation a DO) |
| 2 | Config qua DB default off, khong sua compose/entrypoint | DAT | `dnse_ws_stream.py:109-176` (`VnbrokerRuntimeConfig.extra`, model `models.py:288`, `get_active_config` `vnbroker_adapter.py:433`); diff khong co compose/entrypoint |
| 3 | Consumer group day du, bo XREAD+last_id song song | DAT-MOT-PHAN | `ensure_consumer_group` :433-440 (XGROUP MKSTREAM id 0), `bridge_consume_once` :524-615 (XAUTOCLAIM, XREADGROUP, XACK); `BRIDGE_LAST_ID_PREFIX` khong dung. Con X4 (ack ca khi ghi DB loi) |
| 4 | REST prefix `rest:` + do overlap | DAT-MOT-PHAN | `tick_dedup.py:64-95`; bridge `:482-491`; gates ghi overlap=1/tick. Con X8 (seq_in_key=0) |
| 5 | Session gate tu tinh fail-closed, khong `_in_trading_session` | DAT | `dnse_ws_stream.py:180-209`; test `test_fail_closed_on_bad_timezone`, `test_does_not_call_in_trading_session` |
| 6 | AC2/AC7 lenh cu the trong evidence | KHONG DAT | gates.md AC2/AC7 chi la mo ta ("run task ... + check heartbeat", "DB config ... => DNSE_WS_DISABLED"); khong co lenh probe don vi tran hay lenh kill-switch copy-paste (X11) |
## Findings

### X1 [BLOCKER] - Khoi tao `DNSEWebSocketClient` sai signature: production path crash ngay

- Code: `dnse_ws_stream.py:635-640` - `DNSEWebSocketClient(api_key=api_key, api_secret=api_secret)`.
- vnbroker 3.11.0 that (container `vninvest-core-api`): `websocket.py:152-158` - `def __init__(self, config: DNSEConfig, *, encoding='json', reconnect=True)`.
- Chay that trong container: `DNSEWebSocketClient(api_key='x', api_secret='y')` => `CTOR-FAIL TypeError DNSEWebSocketClient.__init__() got an unexpected keyword argument 'api_key'`.
- Khong test nao cham `_build_vnbroker_client` (moi test inject `client_factory`; vd runtime test :404-410), nen suite xanh khong chung minh gi cho duong that.
- Fix: `from vnbroker.connector.dnse.core.config import DNSEConfig; client = DNSEWebSocketClient(DNSEConfig(api_key=..., api_secret=...))`; them test khoi tao (mock vnbroker module) de khoa.

### X2 [BLOCKER] - Ten kenh subscribe sai format: `subscribe()` raise ValueError

- Code: `dnse_ws_stream.py:841-845` tao `f"tick:{board}:{sym}"` / `f"top_price:{board}:{sym}"` roi dua vao `subscribe(batch)` (:933-935).
- vnbroker 3.11.0: `_channel_name` (`websocket.py:244-281`) chi nhan alias (`trade`, `quote`, ...) hoac wire name `{prefix}.{board}.{enc}`.
- Chay that trong container: `tick:G1:VNM => FAIL ValueError Unknown channel`, `top_price:G1:VNM => FAIL ValueError`; `trade => tick.G1.json`, `quote => top_price.G1.json`.
- Test `test_subscription_cap_batches_by_channel_count` (:441-450) chi dem so luong, khong kiem ten => khong bat duoc.
- Fix: `subscribe(['trade','quote'], symbols=[...], board_id='G1')` (hoac wire name); batch theo symbol/connection, khong nhung symbol vao ten kenh.

### X3 [BLOCKER] - Bridge inline trong pump voi `BLOCK 0` => treo event loop; tai Redis rat lon

- Code: `dnse_ws_stream.py:852-857` `_run_bridge_once_safe` goi `bridge_consume_once(..., block_ms=0)`; duoc goi moi vong lap 0.2s o ca hai pump (`:1012-1013`, `:1074-1077`).
- `bridge_consume_once` :577 `r.xreadgroup(..., block=block_ms)`; redis-py 6.4.0 (container) khi `block=0` van gui `BLOCK 0` (doc source `CoreCommands.xreadgroup`: `if block is not None: ... BLOCK`), va Redis `BLOCK 0` = block vo han.
- Client Redis la sync, chay trong event loop async => khi khong con entry moi, event loop bi chan vinh vien: khong renew lock (TTL 30s het), khong heartbeat, khong xu ly ping/pong, watchdog khong chay. Chi thoat khi container/task bi kill.
- Tai: moi call `ensure_consumer_group` cho tung stream (:541-545), XAUTOCLAIM tung stream (:549-558), XREADGROUP tung stream - ~200 stream x 3 lenh x 5 lan/s.
- Them: `_run_one_connection_cycle_async` (:974-975) tim `run_until_stopped` - client 3.11.0 khong co (chi `run(handler)` :727), nen `runner_task=None`; client chet chi duoc phat hien qua watchdog.
- Fix: bo bridge khoi pump (chi chay trong task `bridge_dnse_ws_ticks`); neu can drain trong service thi `block_ms` > 0 (vd 100) va chay o thread rieng / nhip rieng, khong trong event loop.

### X4 [MAJOR] - Bridge XACK ca khi ghi DB that bai => mat tick

- Code: `dnse_ws_stream.py:607-614` - `stats['upserted'] += _upsert_tick_rows(rows)` roi `r.xack(sk, group, *ack_ids)` khong dieu kien.
- `_upsert_tick_rows` (:504-522) nuot moi exception (bulk_create loi -> fallback tung row, row loi cung nuot) va tra ve so row (co the 0).
- B4 #3 yeu cau "XACK sau ghi DB thanh cong". DB loi tam thoi (deadlock, timeout) => message bi ack, khong bao gio replay.
- Fix: chi ack cac entry da ghi thanh cong; giu pending khi that bai; test DB loi gia lap.

### X5 [MAJOR] - Proactive reconnect bi coi la gap => full-day catch-up moi 7.5h

- Code: `dnse_ws_stream.py:1128-1136`: `disconnected_for = now - before` (ca chu ky, ~7.5h khi proactive), va `reason in {..., 'proactive_reconnect'}` dua vao gap set (:1130) => `_run_gap_catchup(disconnected_for=27000)` => nhanh gap >=15 phut, full-day tape cho toi 20 symbol.
- Proactive reconnect la hanh vi lanh manh de tranh 8h, khong phai mat du lieu.
- Fix: loai `proactive_reconnect` khoi gap set (hoac dung last_frame age that thay vi do dai chu ky).

### X6 [MAJOR] - Catch-up gap dai khong dung credential he thong

- Code: `dnse_ws_stream.py:1187` `fetch_intraday_tape_history(symbol, today, source='dnse_rest_catchup', priority='catchup')` - khong truyen `api_key/api_secret`; service da resolve credential o :903 nhung khong dung lai.
- Adapter `fetch_intraday_tape_history` (`vnbroker_adapter.py:1625-1632`) default `api_key=None, api_secret=None`; docstring :1642 "None -> public endpoint, du lieu co the gioi han".
- Duong gap ngan (:1181 `_fetch_intraday_frame`) thi tu resolve credential ben trong (`vnbroker_adapter.py:360`) - dung.
- Fix: truyen credential da resolve (hoac de adapter tu resolve nhu `_fetch_intraday_frame`).

### X7 [MAJOR] - Mutation diem acquire thu nhat KHONG bi test bat

- Test `test_fetch_intraday_tape_history_uses_priority_at_both_acquire_points` (`test_dnse_ws_stream_runtime.py:454-482`) mock `_fetch_dnse_raw_trades` (:472-474) nen chi assert helper duoc goi voi `priority='catchup'` (:480-482), khong assert `acquire_provider_budget`.
- Mutation b1 (hardcode 'backfill' tai `vnbroker_adapter.py:1599`) => test XANH (RC 0). Ten test va AC6 evidence gay hieu nham la ca 2 diem duoc guard (L-V01).
- Fix: khong mock helper; cho helper chay voi fake `q` va patch `acquire_provider_budget`, assert ca 2 lan goi `priority='catchup'`.

### X8 [MAJOR] - REST dedup key luon `seq_in_key=0` => nuot lenh that cung tuple

- Code: `dnse_ws_stream.py:490` (`_build_tick_row_from_stream`) va `:1218` (`_run_gap_catchup`) goi `build_rest_dedup_key(..., seq_in_key=0)`.
- `assign_rest_dedup_keys` (`tick_dedup.py:125-152`) co dem `seq_in_key` nhung khong duoc dung trong bridge.
- 2 lenh that cung `(symbol,timestamp,price,volume,side,match_type,source)` => cung dedup_key => 1 row bi bo qua (hut volume) - dung lop loi ma `seq_in_key` sinh ra de chong (`tick_dedup.py:1-9`, `models.py:356`).
- Fix: dung `assign_rest_dedup_keys` theo batch (on dinh qua replay bang entry ID hoac thu tu stream) truoc khi upsert.

### X9 [MINOR] - `time`/`timestamp` cua WS theo timezone process (VPS = UTC), khac canonical +07:00

- Code: `dnse_ws_stream.py:759-775`; epoch/datetime => `.astimezone()` (local process) => tren VPS UTC se ra `+00:00` va `time` la gio UTC, trong khi writer REST ghi +07:00 (`vnbroker_adapter.py:251-252`).
- Fix: `astimezone(ZoneInfo('Asia/Ho_Chi_Minh'))` truoc khi format.

### X10 [MINOR] - gates.md ghi sai ngay

- `gates.md:3` "Date: 2026-12-21 (local)"; VPS `date -u` = `2026-12-19 03:51 UTC`. Ghi dung ngay chay.

### X11 [MINOR] - AC2/AC7 live command trong gates chua copy-paste

- `gates.md:79` AC2: "run task ... + check heartbeat"; `gates.md:84` AC7: "DB config ... => DNSE_WS_DISABLED" - khong co lenh. Probe don vi tran (1 kenh x N, 2 kenh x N) khong co script/lenh. B9 section (:93-110) co lenh chung nhung thieu probe don vi + kill-switch. B4 #6 chua dat tron.
- Fix: them lenh day du + expected output/exit code vao gates.

### X12 [MINOR] - Reconnect test khoa property nhung mock pump

- `test_dnse_ws_stream_runtime.py:399-422` patch `_pump_client` (:413) tra `proactive_reconnect` 2 lan; assert >=2 client va subs count bang nhau. Property AC5 (client moi/cycle, subs preserved) van duoc khoa, khong bi noi long thanh assert rong. Nhung pump that (renew/watchdog/proactive) khong con duoc test - pham vi ghi ro la du de chap nhan.

### X13 [MINOR] - `LeaderLock.acquire`: SET lan 2 khong NX co the de len lock nguoi khac

- Code: `dnse_ws_stream.py:266-275`: `SET key NX EX` -> `INCR fence` -> `SET key payload EX` (khong NX). Neu process treo > TTL giua 2 lenh, instance khac da acquire roi bi lenh 2 ghi de.
- Fix: `INCR fence` truoc, payload fence san, chi 1 lan `SET NX EX`; hoac dung Lua.

### X14 [MINOR] - Consumer group khoi tao `id='0'` => lan dau backfill ca tick REST cu

- `dnse_ws_stream.py:435` `xgroup_create(..., id='0', mkstream=True)`. 186 stream cu (avg ~266 entry) chua tick REST (khong co `source`) => bridge coi la 'rest' (:465) va insert key `rest:` khac key sha da co trong DB => hang chuc nghin row trung lap o lan chay dau.
- Fix: stream da ton tai => `'$'`; hoac chi xu ly entry `source == 'dnse_ws'`; ghi ro quyet dinh.

### X15 [MINOR] - `_upsert_tick_rows` tra so object dua vao, khong phai so row insert

- `dnse_ws_stream.py:509-512`: `bulk_create(ignore_conflicts=True)` tra list object; row bi ignore van nam trong list (pk None) => `len(created)` thong ke phong. Anh huong stats/evidence, khong anh huong du lieu.
- Fix: dem `sum(1 for o in created if o.pk is not None)` hoac RETURNING.

### X16 [MINOR] - Comment/docstring `tick_dedup.py` bi mojibake + BOM

- `git diff 015f80716..HEAD -- tick_dedup.py` cho thay BOM o dau file va nhieu chuoi hong (`lA' l��� kh��>p`, `GA�n`, `m��-i`) - cung lop loi encoding voi settings.py truoc khi fix. Code chay (test xanh) nhung source comment hong; can restore UTF-8 sach.

## Diem dung can giu

1. Dedup WS da co symbol: `dnse_ws_stream.py:477` + `tick_dedup.py:59-62`; test khoa dung 3 ca (2 symbol cung entry ID, replay cung entry, 2 tick cung tuple khac entry) - mutation a DO.
2. `priority` da xuyen ca 2 diem acquire that trong adapter (`vnbroker_adapter.py:1599`, `:1678`) - mutation b2 DO; day la fix dung B1.
3. Consumer group day du khung: XGROUP MKSTREAM, XAUTOCLAIM (fallback XCLAIM), XREADGROUP, XACK; khong con nhanh XREAD+last_id song song (`BRIDGE_LAST_ID_PREFIX` khong dung).
4. Config DB-first qua `VnbrokerRuntimeConfig.extra` (model that `models.py:288`, `get_active_config` `vnbroker_adapter.py:433`), default TAT, env chi override thu cap.
5. Session gate tu tinh, fail-closed, khong goi `_in_trading_session` - co test am tinh.
6. Khong sua compose/entrypoint; settings +29 dong, UTF-8 hop le, khong BOM/null; khong secret trong diff.
7. Test suite tren VPS xanh that: 37/37 targeted, 135 regression OK (39 skip), check OK - deterministic, khong hang sau stabilize.

## CHUA CHAY / CHUA XAC MINH

- Live DNSE: probe don vi `subscriptions_max`, schema tick/top_price, AC3 tick that, AC9, AC11, AC12 soak: `CHUA CHAY` - thu Bay, se do thu Hai 2026-12-21 09:00 ICT theo `gates.md:91-110`.
- Duong real vnbroker client end-to-end: `CHUA CHAY` - va theo X1/X2 se FAIL ngay khi connect/subscribe neu khong sua.
- Soak 8h / reconnect live / gap that: `CHUA CHAY`.
- Da chay trong phien nay: targeted 37, regression 135, check, 4 mutation, kiem tra constructor/ten kenh bang chinh vnbroker 3.11.0 trong container.

## Nguon da doc

- `docs/PLAN_DNSE_WS_REALTIME_0121.md` @ `ed2b1f1d1` (305 dong); `docs/evidence/dnse-ws-realtime-0121/B4-consensus.md`; `gates.md`; `B3-subq-go-final.md`.
- Code: `market_data/dnse_ws_stream.py` (toan bo 1250 dong), `market_data/tasks.py`, `market_data/tick_dedup.py`, `market_data/vnbroker_adapter.py:1583-1682`, `vninvest_core/queue_policy.py`, `vninvest_core/settings.py` (diff + kiem encoding), `market_data/tests/test_dnse_ws_stream_{dedup,config_session,runtime}.py`.
- vnbroker 3.11.0 trong container `vninvest-core-api` (`connector/dnse/websocket.py:152-158,244-281,727,749-780,793-796`).
- VPS staging (SSH read-only): container `vninvest-core-api:cutover`, `vninvest-core-db`, network `vninvest-staging_vninvest_network`; DB tam `dnse_ws_b8_subq_1221` va `dnse_ws_b8_subq_mut` (da drop WITH (FORCE)), code mount tu tar HEAD trong `/tmp/b8-wt-subq` (da xoa).
- `origin/vnsc-claims:DNSE-WS-REALTIME-0121.json` (claim in-progress).