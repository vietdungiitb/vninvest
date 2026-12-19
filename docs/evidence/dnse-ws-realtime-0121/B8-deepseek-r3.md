# B8 AUDIT VERDICT r3 - DNSE-WS-REALTIME-0121 (deepseek)

- Auditor: `opencode/deepseek-v4.1-flash-free#max` (round 3, independent re-audit; read-only on source, no source edits).
- Identity: coordinator `opencode-go/muse-ember-1.1-free` | planner `opencode-go/beam-contributor#max` | coder `opencode-go/subq-savant-1.4-free#max` | other auditor `opencode/nemotron-3.5-super-vl-free#xhigh`.
- Object: HEAD `0db2da211841a523a3dfe184afa27e17bbcb9d01` (branch `feat/dnse-ws-realtime-0121`); fix commit `0db2da211` vs r2-audited `be9dddd3d`.
- Claim: `DNSE-WS-REALTIME-0121` `in-progress` on `origin/vnsc-claims`; heartbeat run at session start: `node scripts/coord-claim.cjs heartbeat --slice DNSE-WS-REALTIME-0121` -> RC 0.
- Read: `dnse_ws_stream.py` @ HEAD (lines 660-721, 1145-1213), `test_dnse_ws_stream_prodpath.py` (:50-90), `test_dnse_ws_stream_runtime.py` (:480-510), `gates.md` B8-r2 fix section; did NOT read the other slot r3 verdict before finalizing.
- Date: 2026-12-19 (VPS UTC 05:02 at gate rerun).

## Verdict r3: AGREE + reservation

- Code gate met: **0 blocker + 0 major**.
- R2-B1 **CLOSED**: real vnbroker client data frames now reach the service and writer/bridge/upsert (own clean probe + handler-detach mutation returning 0 writes).
- R2-M1 **CLOSED**: per-cycle exceptions caught as `cycle_error` and routed to backoff/reconnect; sync test + own async probe survive repeated connect failures and recover.
- Reservations (non-blocking): (1) live DNSE Monday session checks AC2/AC3/AC9/AC11/AC12 remain CHUA CHAY; (2) residual r1/r2 minors (X9-X16 list, including REST `rest_seen` seq per batch and `tick_dedup.py` BOM/U+FFFD) are not changed by `0db2da211` and stay follow-up items.

## R2-B1 closure evidence (independent, own probe)

Code at HEAD:
- `dnse_ws_stream.py:671-688`: `_wrapped` stamps `on_message({'__frame__': True})` on every frame before calling the real `_handle_message`.
- `dnse_ws_stream.py:690-699`: `_forward_message(msg_type, data)` forwards `{'T': msg_type, 'data': data}` to `on_message`; `setattr(client, '_message_handler', _forward_message)` at `:699`.
- vnbroker 3.11.0 `dnse.websocket.DNSEWebSocketClient._dispatch_data` (read in container): returns early if `_message_handler is None`, otherwise calls `self._message_handler(str(T), data)`. The fix matches that signature and pairs with the service `_on_message` payload shape (`:844-867`).

Own clean probe (VPS staging container `vninvest-core-api:cutover`, mounted HEAD backend `/tmp/b8-wt-deepseek-r3`, offline, no real network connect):
- Built real client via `_build_vnbroker_client(api_key='k', api_secret='s', on_message=svc._on_message)` with `StreamWriter` + `FakeRedis`:
  - `PROBE_TYPE DNSEWebSocketClient True`; `PROBE_HANDLER_SET True`.
  - Control frame `{'action': 'pong'}` through real `client._handle_message`: `PROBE_CONTROL_STAMPED True streams_after_control 0` (watchdog stamped, no stream entry).
  - Decoded trade frame `{'T': 'trade', 'symbol': 'VNM', 'price': 85000, 'qtty': 100, 'side': 'B', 'time': now_ms, 'boardId': 'G1'}` through real `client._handle_message`:
    - `PROBE_STREAM_ENTRIES 1`
    - `PROBE_STREAM_FIELDS {"price": "85000", "side": "b", "source": "dnse_ws", "symbol": "VNM", "timestamp": "2026-12-19T11:59:38.629000+07:00", "volume": "100"}`
  - Bridge `bridge_consume_once(r, consumer='probe', block_ms=0, stream_keys=['vninvest:ticks:VNM'])` with `_upsert_tick_rows` captured:
    - `PROBE_BRIDGE_STATS {"acked": 1, "claimed": 0, "read": 1, "skipped": 0, "upserted": 1}`
    - `PROBE_UPSERT_ROWS [{"dedup_key": "ws:VNM:1-1", "price": "85000", "side": "BUY", "source": "dnse_ws", "symbol": "VNM", "volume": 100}]`
  - RC 0.

Mutation "reopen" (separate copy `/tmp/b8-wt-deepseek-r3-mut`, line 699 replaced by `pass  # MUT: handler detached`; worktree/source untouched):
- `manage.py test market_data.tests.test_dnse_ws_stream_prodpath.RealFrameDispatchTests --noinput` => `FAILED (failures=1)` RC 1, `AssertionError: 0 != 1` at `test_dnse_ws_stream_prodpath.py:86` (`captured` empty).
- Same probe on mutated tree: `PROBE_HANDLER_SET False`, `PROBE_CONTROL_STAMPED True streams_after_control 0`, `PROBE_STREAM_ENTRIES 0`, `PROBE_BRIDGE_STATS {"acked": 0, "claimed": 0, "read": 0, "skipped": 0, "upserted": 0}`, `PROBE_UPSERT_ROWS []`.
- Confirms handler attach is the causal link and the new prodpath test guards the regression.

## R2-M1 closure evidence

Code at HEAD:
- `dnse_ws_stream.py:1178-1184`: `_run_one_connection_cycle()` wrapped in `try/except Exception` -> `reason = 'cycle_error'`, log `DNSE_WS_CYCLE_ERROR type=... err=...`, then flows into gap detection + reconnect backoff (`:1187-1209`) instead of escaping the task (`finally` still stops writer/releases leader).
- Real async connect/subscribe exceptions propagate out of `_run_one_connection_cycle_async` through `asyncio.run` into this catch.

Own runs:
- `ServiceRuntimeTests.test_cycle_errors_do_not_escape_run_forever` (`test_dnse_ws_stream_runtime.py:480-510`) standalone: `Ran 1 test in 0.502s` -> `OK`, RC 0 (FlakyClient raises OSError 3x, 4th connects; asserts attempts == 4, reason `stopped`).
- Own async probe (real async path, `AsyncFlaky.connect` raises `ConnectionError('ws auth timeout')` 3x then succeeds; `run_forever(max_cycles=4)`): `ASYNC_M1_REASON client_stopped attempts 4 sleeps 4`, RC 0.

## Gates (own VPS runs, runbook 12.3, private temp DB `dnse_ws_b8_deepseek_r3`)

- Setup: `git archive --format=tar HEAD packages/core/backend` from `0db2da211` -> `/tmp/b8-wt-deepseek-r3`; fresh DB `dnse_ws_b8_deepseek_r3` on `vninvest-core-db`; image `vninvest-core-api:cutover` (vnbroker 3.11.0, redis-py 6.4.0); network `vninvest-staging_vninvest_network`; SSH `-o BatchMode=yes root@14.225.255.47`.
- Targeted 4 modules (`test_dnse_ws_stream_dedup`, `_config_session`, `_runtime`, `_prodpath`):
  `... manage.py test market_data.tests.test_dnse_ws_stream_dedup market_data.tests.test_dnse_ws_stream_config_session market_data.tests.test_dnse_ws_stream_runtime market_data.tests.test_dnse_ws_stream_prodpath --noinput`
  => `Found 44 test(s)`, `Ran 44 tests in 0.928s`, `OK`, RC 0. Verbose rerun: `Ran 44 tests in 0.962s`, `OK`, RC 0.
- `manage.py check` => `System check identified no issues (0 silenced).`, RC 0. (First SSH attempt dropped connection mid-check; rerun completed RC 0.)
- Regression AC10 7 modules (`test_vnbroker_realtime_latest`, `test_vnbroker_adapter_circuit_fallback`, `test_provider_metrics`, `market_serving.tests.test_realtime_prefetch`, `test_provider_budget`, `test_circuit_v2`, `test_auction_isolation`):
  => `Found 135 test(s)`, `Ran 135 tests in 11.435s`, `OK (skipped=39)`, RC 0.
- Spot-check from verbose 44 all `ok`: X1 `RealVnbrokerClientPathTests.test_build_vnbroker_client_constructs_real_client`; X2 `test_subscription_builder_matches_real_wire_names`; X3 `ServiceRuntimeTests.test_quiet_period_renew_and_heartbeat_keep_running`; dedup 8 tests (`WsDedupKeyTests` 4, `RestDedupKeyTests` 4); config DB/session 8 tests (`ConfigDbFirstTests` 3, `SessionGateFailClosedTests` 5); consumer group 5 tests (`ensure_group`, `xreadgroup_ack_after_upsert`, `xautoclaim_pending`, `rest_source`, `two_symbols_same_entry_id`); ack-after-write + REST same-batch seq 2 tests; gap acquire priority tests 2.

## Scope / diff / encoding

- `git diff --name-only be9dddd3d..HEAD`: `docs/evidence/dnse-ws-realtime-0121/{B8-deepseek-r2.md,B8-nemotron-r2.md,gates.md}`, `packages/core/backend/src/market_data/{dnse_ws_stream.py,tests/test_dnse_ws_stream_prodpath.py,tests/test_dnse_ws_stream_runtime.py}` (no compose/entrypoint).
- Commit `0db2da211` stat: `gates.md` (+26 area), `dnse_ws_stream.py` (17 lines), `test_dnse_ws_stream_prodpath.py` (+47), `test_dnse_ws_stream_runtime.py` (+30). No docker-compose/entrypoint/package config touched in `git diff --name-only origin/dev..HEAD` either (no hits for compose/entrypoint).
- Code file at HEAD: 54177 bytes, UTF-8 valid, BOM True (pre-existing), 0 null, 0 U+FFFD, 1324 lines. `gates.md`: UTF-8 valid, BOM False now, 0 U+FFFD. `tick_dedup.py` (untouched by fix): UTF-8 valid, BOM True, 30 U+FFFD (residual X16).
- Worktree: only untracked `docs/evidence/dnse-ws-realtime-0121/B3-deepseek-r2.md` (left untouched) before this evidence file.

## Teardown (own)

- `DROP DATABASE IF EXISTS dnse_ws_b8_deepseek_r3 WITH (FORCE)` => `DROP DATABASE`, RC 0.
- `SELECT count(*) FROM pg_database WHERE datname LIKE 'dnse_ws%'` after own drop = 1 row named `dnse_ws_b8_hy4_r3` (another auditor's temp DB, NOT mine, left untouched). Own DB is absent.
- Removed own `/tmp/b8-wt-deepseek-r3`, `/tmp/b8-wt-deepseek-r3-mut`, `/tmp/b8ds3*`; no own containers left (only the 7 pre-existing staging containers running).

## CHUA CHAY / reservations

- Live DNSE session Monday 2026-12-21 09:00 ICT (AC2/AC3/AC9/AC11/AC12; real network connect/auth/stream soak) => CHUA CHAY (weekend/off-session).
- Real network connect/auth handshake still not exercised by this audit (offline client + real local `_handle_message` dispatch probe).
- Reservation: residual minors X9-X16 from r2 and REST `rest_seen` per-batch seq reset remain open follow-ups; they were not changed by this fix and do not block the code gate.