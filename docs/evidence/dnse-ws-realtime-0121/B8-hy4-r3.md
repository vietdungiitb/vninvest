# B8 AUDIT VERDICT r3 (thay thế) — DNSE-WS-REALTIME-0121 (S3)

- Auditor: `opencode/hy4-flash-free#high` (round 3; thay thế slot nemotron chết quota trước khi có verdict). Độc lập, CHỈ ĐỌC + chạy kiểm chứng; KHÔNG sửa source trong worktree.
- Identity khai: coordinator `opencode-go/muse-ember-1.1-free` · planner `opencode-go/beam-contributor#max` · coder `opencode-go/subq-savant-1.4-free#max` · slot auditor kia `opencode/deepseek-v4.1-flash-free#max` (r2). KHÔNG đọc verdict r3 của slot kia trước khi chốt file này.
- Object: HEAD `0db2da211841a523a3dfe184afa27e17bbcb9d01` (branch `feat/dnse-ws-realtime-0121`, worktree `D:\Mujoco Projects\wt\dnse-ws-realtime-0121`). Fix commit `0db2da211` (R2-B1 + R2-M1) trên baseline r2 `be9dddd3d`.
- Đọc: plan @ `ed2b1f1d1`, `B4-consensus.md`, `gates.md` (incl. B8-fix / B8-r2-fix), `B8-deepseek-r2.md` (trọng tâm R2-B1/R2-M1), source + test tại HEAD, `STAGING_VPS_RUNBOOK.md` §12.3.
- Ngày: 2026-12-19 (VPS UTC `Sat Dec 19 04:58:56 UTC 2026` lúc vào phiên; probe chạy ~12:00–12:08 UTC trên container).
- Heartbeat đầu phiên: `node scripts/coord-claim.cjs heartbeat --slice DNSE-WS-REALTIME-0121` => RC 0.

## Verdict r3: PASS

0 blocker + 0 major trên phần code. Reservation (đã khai trong plan/gates): live DNSE thứ Hai 2026-12-21 (AC1/AC2/AC3/AC9/AC11/AC12) = CHƯA CHẠY (ngoài phiên, cuối tuần) — không phải lỗi code, không chặn merge; xem mục cuối.

## R2-B1 — tự nạp frame qua client THẬT (DNSEConfig giả, không mạng)

Phương pháp: `git archive --format=tar HEAD packages/core/backend` từ worktree HEAD `0db2da211` => mount `/app` trong `vninvest-core-api:cutover` (vnbroker 3.11.0, redis-py 6.4.0), network `vninvest-staging_vninvest_network`, DB tạm `dnse_ws_b8_hy4_r3`. Không connect/auth/subscribe — chỉ gọi `_handle_message` trực tiếp với DNSEConfig(api_key='k', api_secret='s'). `on_message=svc._on_message`, writer stub capture `enqueue_tick`.

Kết quả (marker tự in):
- `PROBE_VNBROKER_VERSION 3.11.0`
- `PROBE_REAL_CLIENT_TYPE True` (isinstance `DNSEWebSocketClient` thật), `PROBE_HAS_message_handler True True`, `PROBE_CONFIG_CREDS k s`
- Frame control `{'action':'pong'}` => `PROBE_CONTROL_LAST_FRAME_TS 1797656552.8441997` (>0) + `PROBE_CONTROL_CAPTURED 0` — chỉ stamp watchdog, không ghi tick.
- Frame trade thật `{'T':'trade','symbol':'VNM','price':85000,'qtty':100,'side':'B','time':1766123456789,'boardId':'G1'}` => `PROBE_DATA_CAPTURED 1`, `PROBE_DATA_ROW VNM 85000 100 dnse_ws b VNM`, `PROBE_DATA_ASSERT True` (symbol=VNM, price='85000', volume='100', source='dnse_ws' — đúng kỳ vọng).
- Frame `top_price` => `PROBE_TOP_CAPTURED 1`, `PROBE_TOP_ROW VCB dnse_ws depth_source dnse_ws`.

Code evidence: `dnse_ws_stream.py:690-699` gán `client._message_handler = _forward_message` chuyển `{'T': msg_type, 'data': data}` về service; `:844-867` `_on_message` normalize rồi `writer.enqueue_tick`; `:814-823` fields gồm `price`/`volume`/`source='dnse_ws'`.

Mutation chiều ngược (tự làm trên bản copy `/tmp/b8-hy4-r3-mut`, KHÔNG đụng source worktree): thay dòng 699 `setattr(client, '_message_handler', _forward_message)` -> `pass` (`MUT_APPLIED count=1`), chạy lại cùng probe => `PROBE_HAS_message_handler True False`, `PROBE_CONTROL_CAPTURED 0`, `PROBE_DATA_CAPTURED 0`, `PROBE_DATA_ASSERT False`, `PROBE_TOP_CAPTURED 0`. Không có handler => 0 lần ghi. Fix là guard thật, không phải test giả.

## R2-M1 — connect raise 3 lần rồi thành công

Test `ServiceRuntimeTests.test_cycle_errors_do_not_escape_run_forever` (`test_dnse_ws_stream_runtime.py:480-508`): `FlakyClient.connect` raise `OSError('network down')` ở 3 lần đầu rồi `super().connect()` ở lần 4; assert `attempts['n']==4` và `reason=='stopped'`.
- Code thật: `Ran 1 test in 0.502s ... OK`, `M1_TEST_RC=0`.
- Code evidence: `dnse_ws_stream.py:1179-1184` bọc `_run_one_connection_cycle()` trong `try/except Exception` -> `reason='cycle_error'` + log `DNSE_WS_CYCLE_ERROR`, rồi tiếp tục gap-detection + backoff/jitter (`:1185-1209`) thay vì thoát task.

Mutation (bản copy): thay `reason = 'cycle_error'` -> `raise` (`M1_MUT_APPLIED count=1`) => `ERROR: ... test_cycle_errors_do_not_escape_run_forever ... OSError: network down ... FAILED (errors=1)`, `M1_MUT_TEST_RC=1`. Guard thật: bỏ except là exception thoát ngay.

## Gates tự chạy lại (độc lập)

- Targeted 4 module (`dedup`, `config_session`, `runtime`, `prodpath`): `Found 44 test(s)` ... `Ran 44 tests in 0.941s` ... `OK`, `TARGETED_RC=0`.
- `manage.py check`: `System check identified no issues (0 silenced).`, `CHECK_RC=0`.
- Regression AC10 — PHẠM VI 7 module: `test_vnbroker_realtime_latest`, `test_vnbroker_adapter_circuit_fallback`, `test_provider_metrics`, `market_serving.tests.test_realtime_prefetch`, `test_provider_budget`, `test_circuit_v2`, `test_auction_isolation` => `Ran 135 tests in 11.322s` ... `OK (skipped=39)`, `REGRESSION_RC=0`. Đây là subset, KHÔNG phải full BE suite (full suite CHƯA CHẠY theo §12.3, ngoài scope B8 r3).

## Spot-check không hồi quy

- X1: `DNSEWebSocketClient` thật + `DNSEConfig(api_key/secret)` — `PROBE_REAL_CLIENT_TYPE True`, `PROBE_CONFIG_CREDS k s`.
- X2: `_subscription_batches()` -> wire `['tick.G1.json','top_price.G1.json']`, symbols `['VNM','VCB']` qua real `_wire_names` — `SPOT_X2_WIRE`.
- X3: `_run_bridge_once_safe` KHÔNG còn trong source (grep chỉ còn định nghĩa `bridge_consume_once` tại `:527`); test `test_quiet_period_renew_and_heartbeat_keep_running` nằm trong 44 GREEN.
- Dedup symbol: `build_ws_dedup_key(VNM, 1766123456789-0)` != `(VCB, ...)` — `SPOT_DEDUP_DISTINCT True ws:VNM:1766123456789-0 ws:VCB:1766123456789-0`.
- Config DB default off: patch `market_data.vnbroker_adapter.get_active_config` raise => `SPOT_CONFIG_DEFAULT False` (fail-closed).
- Consumer group: `BridgeConsumerGroupTests` (XREADGROUP / ack-sau-upsert / xautoclaim) nằm trong 44 GREEN.
- Session fail-closed: `ws_session_allows(session_tz='Not/AZone')` => `SPOT_SESSION_FAILCLOSED False`.

## Scope / diff / encoding

- `git diff --name-only be9dddd3d..HEAD`: `B8-deepseek-r2.md`, `B8-nemotron-r2.md`, `gates.md`, `dnse_ws_stream.py`, `test_dnse_ws_stream_prodpath.py`, `test_dnse_ws_stream_runtime.py` — đều trong SCOPE; KHÔNG compose/entrypoint.
- `git diff --numstat be9dddd3d..HEAD`: source `16/1`, prodpath test `46/1`, runtime test `30/0` — đúng nội dung fix R2-B1/R2-M1; không đổi dòng hàng loạt (không hỏng line-ending).
- Worktree: sạch trừ untracked `B3-deepseek-r2.md` (giữ nguyên, không đụng) + file verdict này.

## Teardown (xác nhận)

- `DROP DATABASE IF EXISTS dnse_ws_b8_hy4_r3 WITH (FORCE)` => `DROP DATABASE`, `DROP_RC=0`.
- `SELECT datname FROM pg_database WHERE datname LIKE 'dnse_ws%'` => 0 row.
- Xóa `/tmp/b8-hy4-r3`, `/tmp/b8-hy4-r3-mut`, tar, probe/spot/script => `NO_HY4_TMP_LEFT`; `NO_B8_CONTAINERS` (mọi container dùng `docker run --rm`). Không chạm stack `/opt/vninvest` đang chạy.

## CHƯA CHẠY / minors (không chặn)

- Live DNSE 2026-12-21 09:00 ICT: AC1/AC2/AC3/AC9/AC11/AC12 = CHƯA CHẠY (ngoài phiên) — đã khai trong plan/gates.
- Không connect/auth/subscribe thật tới DNSE (offline, DNSEConfig giả); real-frame dispatch được chứng minh ở tầng `_handle_message`/`_message_handler` trên client thật.
- Full BE suite + E2E staging = CHƯA CHẠY (ngoài scope B8 r3).
- Minors kế thừa từ r2 (X9 timezone, X10 date gates, X11 AC2/AC7 commands, X13 LeaderLock second SET, X14 consumer group id='0', X15 upsert return, X16 BOM/U+FFFD, REST seq per batch): KHÔNG re-verify trong vòng này (ngoài trọng tâm R2-B1/R2-M1); không phải blocker/major.
- Reservation: khi chạy live thứ Hai phải confirm writer thực sự XADD/HSET (không chỉ watchdog stamp), theo lệnh B9 trong `gates.md:91-110`.