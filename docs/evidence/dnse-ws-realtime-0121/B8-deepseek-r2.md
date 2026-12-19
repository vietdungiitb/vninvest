# B8 AUDIT VERDICT r2 - DNSE-WS-REALTIME-0121 (deepseek)

- Auditor: `opencode/deepseek-v4.1-flash-free#max` (round 2, independent, first audit of S3 code by this slot).
- Identity: coordinator `opencode-go/muse-ember-1.1-free` | planner `opencode-go/beam-contributor#max` | coder `opencode-go/subq-savant-1.4-free#max` | other auditor `opencode/nemotron-3.5-super-vl-free#xhigh`.
- Object: HEAD `be9dddd3dbf0868391d836b4847f1b54f7ab3a28` (branch `feat/dnse-ws-realtime-0121`); fix commit `be9dddd3d`.
- Claim: `DNSE-WS-REALTIME-0121` `in-progress` on `origin/vnsc-claims`; heartbeat at session start: `node scripts/coord-claim.cjs heartbeat --slice DNSE-WS-REALTIME-0121` -> `[coord] heartbeat ...` RC 0.
- Read: plan @ `ed2b1f1d1`, `B4-consensus.md`, `gates.md` (incl. B8-fix), `B8-subq-go.md`. Did NOT read the other slot r2 verdict before finalizing. Mode: read-only + verification; NO source edited in worktree.
- Date: 2026-12-19 (VPS UTC `Sat Dec 19 04:31:33 UTC 2026` at start).

## Verdict: NEED_REVISION

Blocker: 1 (NEW, production data path) - Major: 1 (NEW, supervision robustness) - Minors: r1 residuals + 1 new.

X1-X3 closure: X1 constructor FIXED and verified with real vnbroker 3.11.0 (DNSEConfig) BUT real-client data frames still never reach the service/writer (R2-B1 below); X2 FIXED and verified via real client offline subscribe; X3 FIXED and verified. Majors X4-X8 closed by own VPS evidence + mutations.

## Findings

### R2-B1 [BLOCKER] Real vnbroker client receives frames but data frames are never delivered to the service/writer

- Code at HEAD:
  - `packages/core/backend/src/market_data/dnse_ws_stream.py:660-710` `_build_vnbroker_client`: wraps `client._handle_message` with `_wrapped` that only calls `on_message({'__frame__': True})` and then `await orig(message)` (`:671-677`); never sets `client._message_handler`.
  - `dnse_ws_stream.py:691-708` probes callbacks `on_tick`, `on_top_price`, `on_board_event`; real `DNSEWebSocketClient` has none of them (verified `dir()` in container).
  - `dnse_ws_stream.py:1022-1023` looks for `run_until_stopped`; real client vnbroker 3.11.0 has only `run(handler)` (which would set `_message_handler`). Therefore `task=None`; `run()` is never called.
  - `dnse_ws_stream.py:898-910` `_drain_client_messages` needs `poll_message()`; real client has none.
  - Real vnbroker `/usr/local/lib/python3.13/site-packages/vnbroker/connector/dnse/websocket.py` `_dispatch_data`: returns early when `self._message_handler is None`; `_reader_loop` calls `self._handle_message(self._decode(raw))` which for non-control frames calls `_dispatch_data` -> dropped.
- Result: on the production path (`tasks.py` -> `DNSEWSService` with default factory), connect+auth+subscribe succeed, watchdog `__frame__` stamps keep alive, but NO `T=trade`/`top_price` payload ever calls `DNSEWSService._on_message` -> `StreamWriter.enqueue_tick` -> zero XADD/HSET. AC3/AC9/AC11 live tick cannot work Monday even with X1/X2 fixed.
- Own runtime proof (container `vninvest-core-api:cutover`, mounted HEAD backend `/tmp/b8-wt-deepseek`, offline, no network):
  - `_build_vnbroker_client(api_key='k', api_secret='s', on_message=cb)` -> `X1_TYPE DNSEWebSocketClient True`; `X1_CONFIG k s`; `X1_HAS_run_until_stopped False`; `X1_HAS_run True`; `X1_HAS_poll_message False`; `X1_HAS_callbacks False False False`; `X1_message_handler_after_build None`.
  - `asyncio.run(c._handle_message({'T':'trade','symbol':'VNM','price':85000,'qtty':100,'side':'B','time':1766123456789,'boardId':'G1'}))` -> `X1_CAPTURED_AFTER_REAL_DATA_FRAME [{'__frame__': True}]` (no payload).
  - After setting `c._message_handler = lambda T, data: ...`: same frame -> `X1_CAPTURED_WITH_HANDLER_SET [('trade', 'VNM')]` (proves only the missing handler wiring).
  - Service with writer stub: direct `svc._on_message(frame)` -> `X1_SERVICE_ON_MESSAGE_DIRECT [('VNM', 'dnse_ws', '85000', False)]`; same frame through `_build_vnbroker_client(..., on_message=svc2._on_message)` -> `X1_SERVICE_WRITER_VIA_REAL_WRAPPED_CLIENT []`.
- Existing tests do not cover this: `test_dnse_ws_stream_prodpath.py:18-27` checks constructor/config only; `:29-46` checks `_wire_names` only; all pump tests use `FakeWsClient.poll_message` / fake factory. So prodpath test touches real constructor/wire-name builder, not real frame dispatch.
- Required fix direction: deliver real data frames (e.g. set `client._message_handler = lambda T, data: on_message({'T': T, 'data': data})` or run `client.run(handler)` as an asyncio task in the async cycle, or parse non-control frames inside `_wrapped` and forward with `T`/`data`), then add a prodpath test feeding a decoded real data frame through the real client wrapper and asserting the service writer receives tick/depth fields (no network).

### R2-M1 [MAJOR] Exceptions from real connect()/subscribe() escape run_forever (no per-cycle try/except)

- `dnse_ws_stream.py:1167-1168`: `reason = self._run_one_connection_cycle()` is unguarded inside `run_forever`; only `finally` stops writer/releases lock.
- Real `connect()` (`websocket.py`) raises `DNSEWebSocketError` on auth timeout/failure and `websockets.connect` can raise `OSError`; `subscribe()` raises `DNSEWebSocketError` when not authenticated/subscription rejected. `_run_one_connection_cycle_async` (`:993-1033`) awaits these with no catch; the exception aborts the whole Celery task instead of returning a reason to the backoff/reconnect loop (`:1189-1197`).
- Impact: transient network/auth errors crash the long-running task; recovery relies on the 60s beat enqueue, no supervisor backoff/jitter, task marked failure each time. No data loss (leader released in finally); self-heals at next beat. Fix: catch per-cycle exceptions in run_forever, log reason `connect_error`/`cycle_error`, return to backoff loop.

### Residual r1 minors (still present at HEAD; not blockers for the listed closure)

- X9 timezone: `dnse_ws_stream.py:791,795,827` still `.astimezone()` (process TZ = UTC on VPS) instead of canonical +07:00.
- X10 gates.md:3 date still "2026-12-21 (local)" (run date was 2026-12-19).
- X11 AC2/AC7 copy-paste unit-probe/kill-switch commands still not added (B9 block `gates.md:93-110` lacks them).
- X12 reconnect test still patches `_pump_client` (`test_dnse_ws_stream_runtime.py:413`).
- X13 `LeaderLock.acquire` still does a second `SET` without `NX` (`dnse_ws_stream.py:266-275`).
- X14 consumer group created with `id='0'` (`dnse_ws_stream.py:435`) -> first bridge run reads existing historical stream entries (source missing => treated as `rest`, new `rest:` key) => duplicate rows once at first deploy.
- X15 `_upsert_tick_rows` success return is `len(created)` (objects passed) not actual inserted (`dnse_ws_stream.py:511-512`).
- X16 `tick_dedup.py` still UTF-8 with BOM + 30 U+FFFD mojibake replacement chars (bytes check below); `dnse_ws_stream.py` also has UTF-8 BOM (no mojibake).
- NEW minor: REST occurrence seq is per batch/stream (`dnse_ws_stream.py:605,612-621`) and per symbol/loop (`:1258-1278`, `rest_seen`); if two identical-tuple REST entries are split across cycles (count cap 200 or retry of only the second), both get `seq_in_key=0` and the second collides with the first (existing per-batch design of `assign_rest_dedup_keys`, not stable across batches).

## Own measurements (VPS staging, runbook 12.3, private temp DB)

- Code: `git archive --format=tar HEAD packages/core/backend` from worktree HEAD `be9dddd3d` -> `/tmp/b8-wt-deepseek` (mount `/app`); image `vninvest-core-api:cutover` (vnbroker 3.11.0, redis-py 6.4.0); network `vninvest-staging_vninvest_network`; temp DB `dnse_ws_b8_deepseek_r2` on `vninvest-core-db`; SSH `-o BatchMode=yes root@14.225.255.47`.
- Targeted 4 modules (dedup, config_session, runtime, prodpath):
  `docker run --rm --network vninvest-staging_vninvest_network -v /tmp/b8-wt-deepseek/packages/core/backend:/app -e CORE_DATABASE_URL=...dnse_ws_b8_deepseek_r2 -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:cutover manage.py test market_data.tests.test_dnse_ws_stream_dedup market_data.tests.test_dnse_ws_stream_config_session market_data.tests.test_dnse_ws_stream_runtime market_data.tests.test_dnse_ws_stream_prodpath --noinput`
  => `Found 42 test(s)`, `Ran 42 tests in 0.439s`, `OK`, RC 0. (Matches gates 42.)
- `manage.py check` (same mount/env) => `System check identified no issues (0 silenced).` RC 0.
- Regression AC10 7 modules (`test_vnbroker_realtime_latest`, `test_vnbroker_adapter_circuit_fallback`, `test_provider_metrics`, `market_serving.tests.test_realtime_prefetch`, `test_provider_budget`, `test_circuit_v2`, `test_auction_isolation`):
  => `Found 135 test(s)`, `Ran 135 tests in 11.702s`, `OK (skipped=39)`, RC 0.
- X3 single test run: `ServiceRuntimeTests.test_quiet_period_renew_and_heartbeat_keep_running` => `Ran 1 test in 0.001s`, `OK`, RC 0. Code: bridge removed from both pumps (`_run_bridge_once_safe` absent; grep `_run_bridge_once_safe|bridge_consume_once` shows only definition/call in tasks/tests); `bridge_consume_once` maps `block_ms` 0/None -> `xread_block=None` (`dnse_ws_stream.py:581`), redis-py 6.4.0 `CoreCommands.xreadgroup` emits `BLOCK` only when `block is not None` (verified source in container); tasks bridge uses `block_ms=1000` in Celery sync task. `_pump_client`/`_pump_client_async` renew leader each `leader_renew_seconds` and heartbeat each 30s; test asserts >=2 renews + HEARTBEAT_KEY set across 30s silent ticks.
- X1/X2 own probe (script inside container with mounted HEAD + django.setup, offline):
  - X1: `DNSEWebSocketClient` real class; `_config.api_key='k'`, `_config.api_secret='s'`; `run_until_stopped` absent, `run` present, callbacks absent, `_message_handler` None -> data frame delivered to wrapper yields only `[{'__frame__': True}]` (R2-B1).
  - X2: `_subscription_batches()` => `[{'channels': ['trade', 'quote'], 'symbols': ['VNM', 'VCB'], 'board_id': 'G1'}]`; real client `subscribe(channels, symbols, board_id='G1')` with patched `_send`/`_ws` and authenticated event => `{"action": "subscribe", "channels": [{"name": "tick.G1.json", "symbols": ["VNM", "VCB"]}, {"name": "top_price.G1.json", "symbols": ["VNM", "VCB"]}]}`; `get_subscriptions()` keys `tick.G1.json`, `top_price.G1.json`; old format `tick:G1:VNM` still rejected `ValueError Unknown channel`.
- X4/X8 single module: `BridgeAckAndRestDedupTests` => `Ran 2 tests in 0.005s`, `OK`, RC 0; code `dnse_ws_stream.py:624-639` (ack only if upsert_ok) and `:612-621` (rest seq); `test_no_ack_when_upsert_fails` leaves entry pending; `test_rest_same_tuple_same_batch_gets_distinct_seq_keys` gets 2 distinct `rest:` keys (upsert mocked).
- X5 probe (same container, real service class + FakeRedis, patched cycle reason): `proactive_reconnect` with last frame 10s ago => `gap_calls []`; `proactive_reconnect` with last frame 200s ago => `gap_calls [{'disconnected_for': 200.0}]`; `client_error` with last frame 10s ago => `gap_calls [{'disconnected_for': 10.0}]`. Confirms `dnse_ws_stream.py:1173-1185` uses `frame_gap` for every reason and excludes healthy proactive rollover.
- X6 probe: `_run_gap_catchup(disconnected_for=1200)` with `_resolve_credentials` -> `('K_TEST','S_TEST')` => `fetch_intraday_tape_history('VNM', '2026-12-19', api_key='K_TEST', api_secret='S_TEST', source='dnse_rest_catchup', priority='catchup')` (captured kwargs). Matches `dnse_ws_stream.py:1227,1239`.

## Mutations (own, on VPS copy `/tmp/b8-wt-deepseek-mut`, no local source touched)

| # | Mutation | Test | Result |
|---|---|---|---|
| A | `vnbroker_adapter.py:1599` first acquire point `priority=priority` -> `priority='backfill'` | `GapCatchupTests.test_fetch_intraday_tape_history_raw_path_acquire_point_1_uses_catchup` | FAILED (failures=1) RC 1 (`expected catchup acquire at point 1, got [{'provider': 'DNSE', 'domain': 'intraday_tape_history', 'priority': 'backfill'}]`) |
| B | `dnse_ws_stream.py:477` `dedup_key = f"ws:{symbol}:{entry_id}"` -> `f"ws:{entry_id}"` | `BridgeConsumerGroupTests.test_two_symbols_same_entry_id_both_upserted` | FAILED (failures=1) RC 1 (keys `ws:1766123456789-0` instead of `ws:VNM:...` + `ws:VCB:...`) |

Both mutations RED => X7 acquire-point-1 test and B4 #1 symbol dedup test are real guards now.

## Diff / SCOPE / encoding

- `git diff --name-only 0902fa79a..be9dddd3d`: `B8-nemotron.md`, `B8-subq-go.md`, `gates.md`, `dnse_ws_stream.py`, `test_dnse_ws_stream_prodpath.py`, `test_dnse_ws_stream_runtime.py` (all in SCOPE; no compose/entrypoint).
- `git diff --name-only 015f80716..HEAD`: 13 files: evidence docs + `market_data/{dnse_ws_stream.py,tasks.py,tick_dedup.py,vnbroker_adapter.py,tests/test_dnse_ws_stream_*.py}` + `vninvest_core/{queue_policy.py,settings.py}`. No `docker-compose*`, no `entrypoint.sh` (checked both ranges).
- `settings.py` at HEAD: 54172 bytes, UTF-8 OK, BOM False, null bytes 0, U+FFFD 0, lines 1089 vs baseline 1060 (+29, delta matches gates).
- `tick_dedup.py`: UTF-8 valid but BOM True, 30 U+FFFD (X16 residual). `dnse_ws_stream.py`: UTF-8 valid, BOM True, 0 U+FFFD.
- Worktree clean except untracked `B3-deepseek-r2.md` (kept, untouched) + this verdict file.

## Teardown (own)

- `DROP DATABASE IF EXISTS dnse_ws_b8_deepseek_r2 WITH (FORCE)` => `DROP DATABASE`, RC 0; after: `SELECT datname FROM pg_database WHERE datname LIKE 'dnse_ws%'` empty (0 rows).
- Removed own `/tmp/b8-wt-deepseek`, `/tmp/b8-wt-deepseek-mut`, `/tmp/b8ds_probe*.py`, `/tmp/b8ds-r2-backend.tar`; containers untouched (no new container left; only `docker run --rm` used).

## CHUA CHAY / CHUA XAC MINH

- Live DNSE Monday 2026-12-21 09:00 ICT: AC1/AC2/AC3/AC9/AC11/AC12 live probe/soak => CHUA CHAY (weekend/off-session). Note: R2-B1 proves live tick delivery cannot work on real client until fixed; R2-M1 affects real connect/subscribe error path (not live-tested).
- Real network connect/auth handshake was not attempted (offline only, no credentials/network call); real client constructor + wire-name builder + offline subscribe payload verified inside container image.
- Real-DB insertion for REST duplicate tuple not exercised (test mocks `_upsert_tick_rows`; keys distinctness verified).