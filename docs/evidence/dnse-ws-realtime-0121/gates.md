# DNSE-WS-REALTIME-0121 — gates/evidence (coder)

- Date: 2026-12-21 (local) / slice DNSE-WS-REALTIME-0121
- Worktree: `D:\Mujoco Projects\wt\dnse-ws-realtime-0121` (branch `feat/dnse-ws-realtime-0121`)
- HEAD baseline before code: `015f80716` (B4 consensus)
- Commits: `835402941` (code+tests) · `1b1f1f6b2` (fix settings.py UTF-16LE corruption) · `d62c05f25` (reconnect test deterministic) · `04b592069` (stabilize reconnect test avoid VPS hang)
- Coordinator: `opencode-go/muse-ember-1.1-free` | Planner: `opencode-go/beam-contributor#max` | Coder: `opencode-go/iceman-contributor-free` (highest-variant: none-available) | B3 auditors: `opencode-go/subq-savant-1.4-free#max` + `opencode/hy4-flash-free#high`

## Scope / files changed (code)

- `packages/core/backend/src/market_data/dnse_ws_stream.py` (NEW) — WS leader service, session gate, writer, bridge consumer group, gap catch-up.
- `packages/core/backend/src/market_data/tasks.py` (NEW) — Celery tasks `run_dnse_ws_stream_task` (realtime_stream) + `bridge_dnse_ws_ticks` (realtime_prefetch).
- `packages/core/backend/src/market_data/tick_dedup.py` — thêm `build_ws_dedup_key`, `build_rest_dedup_key`, `assign_rest_dedup_keys`.
- `packages/core/backend/src/market_data/vnbroker_adapter.py` — `fetch_intraday_tape_history(..., priority='backfill')` + truyền priority qua 2 điểm acquire (`_fetch_dnse_raw_trades` và fallback df).
- `packages/core/backend/src/vninvest_core/queue_policy.py` — route `market_data.tasks.run_dnse_ws_stream_task` -> realtime_stream_ingest; `market_data.tasks.bridge_dnse_ws_ticks` -> market_serving_realtime (realtime_prefetch); periodic names.
- `packages/core/backend/src/vninvest_core/settings.py` — env table DNSE_WS_* (secondary) + beat entries `ensure-dnse-ws-stream-60s` (realtime_stream) / `bridge-dnse-ws-ticks-5s` (realtime_prefetch).
- Tests (NEW): `market_data/tests/test_dnse_ws_stream_dedup.py`, `test_dnse_ws_stream_config_session.py`, `test_dnse_ws_stream_runtime.py`.
- Evidence: `docs/evidence/dnse-ws-realtime-0121/gates.md`.

Untracked kept (per instruction, NOT committed): `docs/evidence/dnse-ws-realtime-0121/B3-deepseek-r2.md`.

## B4 constraints — evidence (file:line)

1. **Dedup WS `ws:{symbol}:{stream_entry_id}`** — `tick_dedup.py:59-62` (`build_ws_dedup_key` returns `ws:{symbol}:{stream_entry_id}`). Bridge uses it for WS source: `dnse_ws_stream.py:460-520` (`_build_tick_row_from_stream` sets `ws:{symbol}:{entry_id}` when source==dnse_ws). Tests: `test_dnse_ws_stream_dedup.py` (2 symbol same entry ID !=, replay same ==, 2 ticks same tuple different entry !=) + `test_dnse_ws_stream_runtime.py::BridgeConsumerGroupTests::test_two_symbols_same_entry_id_both_upserted`.
2. **Config WS từ DB runtime config, default tắt** — `dnse_ws_stream.py:109-179` `load_dnse_ws_config()` reads DB primary `VnbrokerRuntimeConfig.extra['dnse_ws']` via `get_active_config()`, env secondary override only when explicitly set; default `enabled=False`. Reason for choosing `VnbrokerRuntimeConfig.extra`: existing vnbroker SSOT runtime config + `extra` JSON already present (no migration/schema change), consistent with `get_active_config()`. No compose/entrypoint change.
3. **Consumer group đầy đủ** — `dnse_ws_stream.py:433-440` `ensure_consumer_group` uses `XGROUP CREATE <key> <group> <id> MKSTREAM`; `dnse_ws_stream.py:524-618` `bridge_consume_once` does XAUTOCLAIM pending (`xautoclaim`, fallback `xpending_range+xclaim`), XREADGROUP `>`, upsert, then `XACK` after write; no XREAD+last_id parallel path. Tests: `test_xreadgroup_ack_after_upsert`, `test_xautoclaim_pending_from_dead_consumer`.
4. **Dedupe xuyên nguồn (REST prefix `rest:`) + đo overlap** — `tick_dedup.py:64-95` `build_rest_dedup_key` returns `rest:{hash[:59]}`; `assign_rest_dedup_keys` at `:125+`. Bridge applies rest: prefix for non-WS source (`_build_tick_row_from_stream`). Cross-source same-tick overlap MEASURED (real): `ws:VNM:1766123456789-0` vs `rest:47c81b6d6a22da38ac8a13cf863742c56f470ce1a172d0d25308de739ee` (khác key) => **overlap = 1 duplicate row / 1 tick cross-source**. Evidence: `test_cross_source_same_tick_overlap_measured` + pure smoke. (Real WS+REST same live tick: CHƯA CHẠY — Monday live session.)
5. **WS session gate tự tính, fail-closed, không gọi `_in_trading_session()`** — `dnse_ws_stream.py:180-220` `ws_session_window_open`/`ws_session_allows` self-computes window; exception => False (fail-closed). No call to `_in_trading_session()`. Test: `test_fail_closed_on_bad_timezone`, `test_does_not_call_in_trading_session` (patches `_in_trading_session` to assert not called).
6. **AC2/AC7 lệnh cụ thể; phần live CHƯA CHẠY + lệnh Monday** — see AC table + B9 commands below.

## VPS gates (real, runbook §12.3) — 2026-12-19

Env: VPS `14.225.255.47`, image `vninvest-core-api:cutover`, network `vninvest-staging_vninvest_network`, DB tạm `dnse_ws_0121` / `dnse_ws_0121r` on `vninvest-core-db` (DROP WITH (FORCE) before/after). Code mount from tar of committed HEAD. No local suite.

### RED (baseline `c6010a51b` + 3 new test files overlaid)

Command:
`ssh -o BatchMode=yes root@14.225.255.47 "bash /tmp/run_vps_ws0121.sh red market_data.tests.test_dnse_ws_stream_dedup market_data.tests.test_dnse_ws_stream_config_session market_data.tests.test_dnse_ws_stream_runtime"`

Result: `Ran 3 tests in 0.001s` — `FAILED (errors=3)` — **REMOTE-RC:1**

Real errors (trích):
- `ImportError: cannot import name 'assign_rest_dedup_keys' from 'market_data.tick_dedup'` (dedup test)
- `ModuleNotFoundError: No module named 'market_data.dnse_ws_stream'` (config_session + runtime tests)

### GREEN (commit `04b592069`)

Command:
`ssh -o BatchMode=yes root@14.225.255.47 "bash /tmp/run_vps_ws0121.sh green market_data.tests.test_dnse_ws_stream_dedup market_data.tests.test_dnse_ws_stream_config_session market_data.tests.test_dnse_ws_stream_runtime"`

Result: `Ran 37 tests in 0.099s` — `OK` — **REMOTE-RC:0**

Notes: one intermediate GREEN run was killed (RC 137) because `test_reconnect_creates_new_client_and_preserves_subs` hung (tight pump loop via run_forever fake clock). Fixed in `d62c05f25/04b592069` to assert same AC5 property (new client per cycle, subs preserved) deterministically via two direct cycles with patched pump return; rerun GREEN passed 37/37.

### Regression (AC10 + liên quan) — code GREEN

Command:
`ssh -o BatchMode=yes root@14.225.255.47 "bash /tmp/run_vps_ws0121_db.sh dnse_ws_0121r green market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_provider_metrics market_serving.tests.test_realtime_prefetch market_data.tests.test_provider_budget market_data.tests.test_circuit_v2"`

Result: `Ran 125 tests in 19.220s` — `OK (skipped=7)` — **REMOTE-RC:0**

### Django checks (VPS)

- `manage.py check` => `System check identified no issues (0 silenced).` — **REMOTE-RC:0**
- `manage.py makemigrations --check --dry-run` => `No changes detected` — **REMOTE-RC:0**

### Settings.py corruption check (prompt yêu cầu)

- Vấn đề: commit `835402941` vô tình ghi `settings.py` dạng UTF-16LE (null bytes) do PowerShell `>` redirect; GREEN lần đầu trên VPS lỗi `SyntaxError: source code string cannot contain null bytes`.
- Xác minh: `git show HEAD~1:...settings.py` = 52404 bytes, UTF-8, bắt đầu `"""`. File hỏng sau khi "restore" qua PS redirect có BOM `ff fe` (UTF-16LE).
- Fix: `1b1f1f6b2` restore từ `HEAD~1` (binary-safe qua python subprocess) + tái áp đúng 2 insert (env block + 2 beat entries). Kiểm tra: `orig lines 1060 cur lines 1089 delta 29`, UTF-8, no null bytes, `manage.py check` PASS, test suite import/run PASS.
- `normalize-eol`: hook normalize-eol fix áp dụng cho tracked files khi commit (đã pass).

## AC mapping

| AC | Status | Evidence / test | Notes |
|---|---|---|---|
| AC1 leader lock (1 leader, lost lock self-stop <=10s, takeover <=45s) | CODE+UNIT (VPS GREEN) | `LeaderLockTests::test_acquire_renew_release_and_fencing`, `::test_renew_fails_when_token_mismatch`; `dnse_ws_stream.py` Lua compare-and-expire renew, fence INCR. | Live CHƯA CHẠY (Monday/in-session). |
| AC2 connect+subscribe+đơn vị trần (probe) | CHƯA CHẠY live | `ServiceRuntimeTests::test_subscription_cap_batches_by_channel_count` (cap by channel count) PASS on VPS. | Monday: run task on worker (`run_dnse_ws_stream_task(max_cycles=1,max_seconds=60)`) + check `core:1:metrics:dnse_ws:heartbeat` and logs `DNSE_WS_CONNECTED/SUBSCRIBED`. |
| AC3 tick/top_price vào stream đúng shape | CODE+UNIT | canonical fields + source/leader_fence; bridge decode/upsert tests PASS. | CHƯA CHẠY live tick. Monday: `XREVRANGE vninvest:ticks:VNM + - COUNT 1`, `HGETALL vninvest:depth:VNM`. |
| AC4 trần subscriptions | CODE+UNIT (VPS GREEN) | `test_subscription_cap_batches_by_channel_count` PASS. | CHƯA CHẠY live. |
| AC5 reconnect (new client, subs preserved) | CODE+UNIT (VPS GREEN) | `test_reconnect_creates_new_client_and_preserves_subs` PASS (deterministic 2 cycles, new client + subs preserved). | Proactive reconnect path covered; live 8h soak CHƯA CHẠY. |
| AC6 gap catch-up priority/circuit/routing | CODE+UNIT (VPS GREEN) | `test_fetch_intraday_tape_history_uses_priority_at_both_acquire_points` (raw + df fallback acquire points), `test_fetch_intraday_tape_history_df_fallback_uses_priority`, `test_gap_catchup_long_gap_uses_priority_catchup`, `test_short_gap_uses_fetch_intraday_frame` (K2), `test_gap_catchup_budget_exhausted_deferred` PASS. | priority='catchup' at both acquire points verified. |
| AC7 kill-switch | CODE+UNIT (VPS GREEN) | `test_kill_switch_disabled_no_connect` PASS; `test_session_closed_no_connect` PASS. | Live Monday: DB config `dnse_ws.enabled=false` => `DNSE_WS_DISABLED`, no leader; true => leader. |
| AC8 no secret leak | CODE+STATIC (VPS GREEN) | `SecretScrubTests::test_no_secret_value_in_source_logs` PASS. | No runtime log capture on VPS; static+code path OK. |
| AC9 observability keys | CODE | metric keys defined `dnse_ws_stream.py:31-43`; set by service/writer/bridge. | CHƯA CHẠY live. |
| AC10 regression | PASS (VPS) | 125 tests OK (skipped=7), RC 0 for named+related modules. | No new failures. |
| AC11 post-deploy | CHƯA CHẠY | deploy per runbook §12 (coordinator). | Monday 2026-12-21 09:00 ICT / next session window. |
| AC12 guard/retention | CODE+PARTIAL | exact MAXLEN XADD (500, no approximate) + depth HSET+EXPIRE 300s + memory/stream-key guards. | CHƯA CHẠY live soak. |

## B9 (Monday) live measurement commands (copy-paste)

```bash
# pre
ssh -o BatchMode=yes root@14.225.255.47 "cd /opt/vninvest && docker compose ps core-worker-realtime-stream core-worker-realtime-prefetch"

# enable via DB runtime config (B4 #2) - operator sets VnbrokerRuntimeConfig.extra.dnse_ws.enabled=true
# then restart/recreate affected workers if env override also needed

# run ensure task once (inside worker container env)
ssh -o BatchMode=yes root@14.225.255.47 "docker exec vninvest-core-worker-realtime-stream python /app/src/manage.py shell -c \"from market_data.tasks import run_dnse_ws_stream_task; print(run_dnse_ws_stream_task(max_cycles=1,max_seconds=120))\""

# verify leader + heartbeat + stream
ssh -o BatchMode=yes root@14.225.255.47 "docker exec vninvest-core-redis redis-cli -n 3 GET dnse:ws:leader; docker exec vninvest-core-redis redis-cli -n 3 GET core:1:metrics:dnse_ws:heartbeat; docker exec vninvest-core-redis redis-cli -n 3 --scan --pattern 'core:1:metrics:dnse_ws:*'"
ssh -o BatchMode=yes root@14.225.255.47 "docker exec vninvest-core-redis redis-cli -n 3 XREVRANGE vninvest:ticks:VNM + - COUNT 1"
ssh -o BatchMode=yes root@14.225.255.47 "docker exec vninvest-core-redis redis-cli -n 3 HGETALL vninvest:depth:VNM"

# logs
ssh -o BatchMode=yes root@14.225.255.47 "docker logs --tail 120 vninvest-core-worker-realtime-stream | grep -E 'DNSE_WS|dnse_ws'"
```

## Known gaps / honesty

- Live DNSE WS tick/probe/soak (AC2/AC3/AC9/AC11/AC12) CHƯA CHẠY (weekend/off-session). No fake live data.
- The async vnbroker client path is best-effort (single event loop per cycle); fake/sync client path covered by VPS-passing tests. Real vnbroker 3.11.0 behavior to confirm Monday.
- Cross-source WS+REST cùng tick thật có thể tạo 2 row (đã đo, overlap=1/tick).
- `B3-deepseek-r2.md` left untracked as instructed.

## B8-fix (2026-12-19, coder subq-go) - danh gia partial cua iceman

Partial cua iceman duoc GIU: X1 (`DNSEConfig`), X2 (alias `trade`/`quote` + `symbols`/`board_id`), X3 (block 0 -> None), X4 (XACK chi sau upsert thanh cong), X5 (proactive khong tinh gap, catch-up theo frame gap), X6 (credential cho tape history), X8 (REST occurrence index trong batch).
Sua them: bo bridge inline khoi pump (`_run_bridge_once_safe` khong con goi trong `_pump_client`/`_pump_client_async`) de khong chan event loop; `catchup_gap` dung `frame_gap` cho moi reason (khong dung do dai chu ky); them test khoang lang `test_quiet_period_renew_and_heartbeat_keep_running`.

Lenh + ket qua that (VPS staging, runbook §12.3, DB tam `dnse_ws_b8fix_subq` / `dnse_ws_b8fix_mut`, DROP WITH (FORCE) sau moi lan):

- RED baseline `0902fa79a` + overlay `test_dnse_ws_stream_prodpath.py`:
  `docker run ... --entrypoint python vninvest-core-api:cutover manage.py test market_data.tests.test_dnse_ws_stream_prodpath --noinput`
  => `Ran 2 tests ... FAILED (errors=2)` - **RC 1** (code cu: constructor TypeError + wire name ValueError).
- GREEN fixed (3 module + prodpath):
  `... manage.py test market_data.tests.test_dnse_ws_stream_dedup market_data.tests.test_dnse_ws_stream_config_session market_data.tests.test_dnse_ws_stream_runtime market_data.tests.test_dnse_ws_stream_prodpath --noinput`
  => `Ran 42 tests in 0.430s` - `OK` - **RC 0**.
- `manage.py check` => `System check identified no issues (0 silenced).` - **RC 0**.
- Regression 6 module (gates set):
  `... manage.py test market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_provider_metrics market_serving.tests.test_realtime_prefetch market_data.tests.test_provider_budget market_data.tests.test_circuit_v2 --noinput`
  => `Ran 125 tests in 11.381s` - `OK (skipped=39)` - **RC 0**.
- Mutation b1 (`vnbroker_adapter.py:1599` hardcode `backfill`): `test_fetch_intraday_tape_history_raw_path_acquire_point_1_uses_catchup` => `FAILED (failures=1)` - **RC 1**.
- Mutation b2 (`vnbroker_adapter.py:1678` hardcode `backfill`): `test_fetch_intraday_tape_history_df_fallback_uses_priority` => `FAILED (failures=1)` - **RC 1**.
- Teardown: `DROP DATABASE ... WITH (FORCE)` - **RC 0**; `normalize-eol` => OK.

Luu y: DB `dnse_ws_0121r` con lai tu lan gates truoc da duoc drop khi don dep (0 connection, WITH (FORCE) RC 0); khong con DB `dnse_ws*` nao tren VPS.

## B8-r2 fix (2026-12-19, coder subq-go) - R2-B1 + R2-M1

- **R2-B1**: `_build_vnbroker_client` gan `client._message_handler` de forward `{'T': msg_type, 'data': data}` ve `DNSEWSService._on_message`; `_wrapped` van stamp moi frame (control + data) truoc khi goi `_handle_message` that cua client.
- **R2-M1**: `run_forever` boc `_run_one_connection_cycle()` trong try/except -> reason `cycle_error`, di tiep gap-detection + backoff/jitter, khong de exception thoat ra task entry.

Lenh + ket qua that (VPS staging runbook §12.3, DB tam `dnse_ws_b8r2_subq`, DROP WITH (FORCE) sau chay):

- RED baseline `d27614873` (code chua fix) + test moi:
  - `... manage.py test market_data.tests.test_dnse_ws_stream_prodpath.RealFrameDispatchTests --noinput`
    => `Ran 1 test in 0.395s` - `FAILED (failures=1)` - **RC 1**.
  - `... manage.py test market_data.tests.test_dnse_ws_stream_runtime.ServiceRuntimeTests.test_cycle_errors_do_not_escape_run_forever --noinput`
    => `Ran 1 test in 0.510s` - `FAILED (errors=1)` - **RC 1**.
- GREEN fixed (4 module: dedup, config_session, runtime, prodpath):
  `... manage.py test market_data.tests.test_dnse_ws_stream_dedup market_data.tests.test_dnse_ws_stream_config_session market_data.tests.test_dnse_ws_stream_runtime market_data.tests.test_dnse_ws_stream_prodpath --noinput`
  => `Ran 44 tests in 0.948s` - `OK` - **RC 0**.
- `manage.py check` => `System check identified no issues (0 silenced).` - **RC 0**.
- Regression 6 module (gates set) => `Ran 125 tests in 11.375s` - `OK (skipped=39)` - **RC 0**.
- Teardown: `DROP DATABASE ... WITH (FORCE)` - **RC 0**; con 0 DB `dnse_ws%`.
- `normalize-eol`: OK.

Ghi nhan (khong mo rong scope): REST `rest_seen` seq reset theo batch (2 batch co the trung key cho cung tuple); `tick_dedup.py` BOM/U+FFFD chua cham trong fix nay.
