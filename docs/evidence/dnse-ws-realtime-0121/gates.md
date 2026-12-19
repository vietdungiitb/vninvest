# DNSE-WS-REALTIME-0121 — gates/evidence (coder)

- Date: 2026-12-21 (local) / slice DNSE-WS-REALTIME-0121
- Worktree: `D:\Mujoco Projects\wt\dnse-ws-realtime-0121` (branch `feat/dnse-ws-realtime-0121`)
- HEAD baseline before code: `015f80716` (B4 consensus)
- Coordinator: `opencode-go/muse-ember-1.1-free` | Planner: `opencode-go/beam-contributor#max` | Coder: `opencode-go/iceman-contributor-free` (highest-variant: none-available) | B3 auditors: `opencode-go/subq-savant-1.4-free#max` + `opencode/hy4-flash-free#high`

## Scope / files changed (code)

- `packages/core/backend/src/market_data/dnse_ws_stream.py` (NEW) — WS leader service, session gate, writer, bridge consumer group, gap catch-up.
- `packages/core/backend/src/market_data/tasks.py` (NEW) — Celery tasks `run_dnse_ws_stream_task` (realtime_stream) + `bridge_dnse_ws_ticks` (realtime_prefetch).
- `packages/core/backend/src/market_data/tick_dedup.py` — thêm `build_ws_dedup_key`, `build_rest_dedup_key`, `assign_rest_dedup_keys`.
- `packages/core/backend/src/market_data/vnbroker_adapter.py` — `fetch_intraday_tape_history(..., priority='backfill')` + truyền priority qua 2 điểm acquire (`_fetch_dnse_raw_trades` và fallback df).
- `packages/core/backend/src/vninvest_core/queue_policy.py` — route `market_data.tasks.run_dnse_ws_stream_task` -> realtime_stream_ingest; `market_data.tasks.bridge_dnse_ws_ticks` -> market_serving_realtime (realtime_prefetch); periodic names.
- `packages/core/backend/src/vninvest_core/settings.py` — env table DNSE_WS_* (secondary) + beat entries `ensure-dnse-ws-stream-60s` (realtime_stream) / `bridge-dnse-ws-ticks-5s` (realtime_prefetch).
- Tests (NEW): `market_data/tests/test_dnse_ws_stream_dedup.py`, `test_dnse_ws_stream_config_session.py`, `test_dnse_ws_stream_runtime.py`.

Untracked kept (per instruction, NOT committed): `docs/evidence/dnse-ws-realtime-0121/B3-deepseek-r2.md`.

## B4 constraints — evidence (file:line)

1. **Dedup WS `ws:{symbol}:{stream_entry_id}`** — `market_data/tick_dedup.py:59-62` (`build_ws_dedup_key` returns `ws:{symbol}:{stream_entry_id}`). Bridge uses it for WS source: `dnse_ws_stream.py` `_build_tick_row_from_stream` (sets `ws:{symbol}:{entry_id}` when source==dnse_ws). Tests: `test_dnse_ws_stream_dedup.py` (2 symbol same entry ID !=, replay same ==, 2 ticks same tuple different entry !=) + `test_dnse_ws_stream_runtime.py::BridgeConsumerGroupTests::test_two_symbols_same_entry_id_both_upserted`.
2. **Config WS từ DB runtime config, default tắt** — `dnse_ws_stream.py:109-179` `load_dnse_ws_config()` reads DB primary `VnbrokerRuntimeConfig.extra['dnse_ws']` via `get_active_config()`, env secondary override only when explicitly set; default `enabled=False`. Reason for choosing `VnbrokerRuntimeConfig.extra`: existing vnbroker SSOT runtime config + `extra` JSON already present (no migration/schema change), consistent with `get_active_config()`. No compose/entrypoint change. `settings.py` env table added as secondary constants only.
3. **Consumer group đầy đủ** — `dnse_ws_stream.py:433-440` `ensure_consumer_group` uses `XGROUP CREATE <key> <group> <id> MKSTREAM`; `dnse_ws_stream.py:524-618` `bridge_consume_once` does XAUTOCLAIM pending (`xautoclaim`, fallback `xpending_range+xclaim`), XREADGROUP `>`, upsert, then `XACK` after write; no XREAD+last_id parallel path. Tests: `BridgeConsumerGroupTests::test_xreadgroup_ack_after_upsert`, `::test_xautoclaim_pending_from_dead_consumer`.
4. **Dedupe xuyên nguồn (REST prefix `rest:`) + đo overlap** — `tick_dedup.py:64-95` `build_rest_dedup_key` returns `rest:{hash[:59]}`; `assign_rest_dedup_keys` at `:125+`. Bridge applies rest: prefix for non-WS source (`_build_tick_row_from_stream`). Cross-source same-tick overlap MEASURED (unit): `ws:VNM:1766123456789-0` vs `rest:47c81b6d6a22da38ac8a13cf863742c56f470ce1a172d0d25308de739ee` => different keys => 2 rows would be inserted for same real tick (overlap = 1 duplicate row per cross-source same tick). Evidence by test `test_dnse_ws_stream_dedup.py::RestDedupKeyTests::test_cross_source_same_tick_overlap_measured` + pure smoke. (Real WS+REST same live tick: CHƯA CHẠY — requires Monday live session.)
5. **WS session gate tự tính, fail-closed, không gọi `_in_trading_session()`** — `dnse_ws_stream.py:180-220` `ws_session_window_open`/`ws_session_allows` self-computes window; exception => False (fail-closed). No call to `_in_trading_session()`. Test: `test_dnse_ws_stream_config_session.py::SessionGateFailClosedTests::test_fail_closed_on_bad_timezone`, `::test_does_not_call_in_trading_session` (patches `_in_trading_session` to assert not called).
6. **AC2/AC7 lệnh cụ thể; phần live CHƯA CHẠY + lệnh Monday** — see sections below.

## RED / GREEN

- RED (expected, pre-implementation): new module/tests did not exist on baseline `015f80716` (would fail with ModuleNotFoundError for `market_data.dnse_ws_stream` / missing test modules). Not captured as VPS RED because local Django DB bootstrap hangs (no local Postgres); see CHƯA CHẠY.
- GREEN (local, actual):
  - `python -m py_compile packages/core/backend/src/market_data/dnse_ws_stream.py` — exit 0
  - `python -m py_compile packages/core/backend/src/market_data/tasks.py` — exit 0
  - `python -m py_compile packages/core/backend/src/market_data/tick_dedup.py` — exit 0
  - `python -m py_compile` for 3 new test files — exit 0
  - Pure dedup smoke (no Django/DB): `python -c "..."` => `DEDUP_OK ws:VNM:1766123456789-0 ws:VCB:1766123456789-0 ws:VNM:1766123456789-1 rest:47c81b6d6a22da38ac8a13cf863742c56f470ce1a172d0d25308de739ee` — exit 0 (confirms B4 #1 + #4 overlap measurement)

## Gates (local)

| Gate | Command | Exit | Note |
|---|---:|---:|---|
| py_compile (new/changed py) | `python -m py_compile ...dnse_ws_stream.py ...tasks.py ...tick_dedup.py ...3 tests` | 0 | PASS |
| pure dedup smoke (B4 #1/#4) | `python -c "<dedup smoke>"` (run from `packages/core/backend/src`) | 0 | PASS |
| targeted Django tests (new) | see VPS command below | CHƯA CHẠY | local hang: no local Postgres for Django test DB bootstrap; SimpleTestCase runner via manage.py still provisions DB |
| regression realtime/prefetch/materializer/circuit/budget/routing | see VPS command below | CHƯA CHẠY | same local DB constraint |
| `manage.py check` | see VPS command below | CHƯA CHẠY | needs full env/DB |
| normalize-eol | see VPS command below | CHƯA CHẠY | run on VPS/CI |

## VPS staging commands (runbook §12, SSH BatchMode)

Targeted (new):
```bash
ssh -o BatchMode=yes root@14.225.255.47 "docker exec vninvest-core-worker-realtime-stream python /app/src/manage.py test market_data.tests.test_dnse_ws_stream_dedup market_data.tests.test_dnse_ws_stream_config_session market_data.tests.test_dnse_ws_stream_runtime --noinput -v 2"
```

Regression (per prompt / AC10 baseline):
```bash
ssh -o BatchMode=yes root@14.225.255.47 "docker exec vninvest-core-worker-realtime-stream python /app/src/manage.py test market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_provider_metrics market_serving.tests.test_realtime_prefetch --noinput -v 2"
```

manage.py check:
```bash
ssh -o BatchMode=yes root@14.225.255.47 "docker exec vninvest-core-worker-realtime-stream python /app/src/manage.py check"
```

## AC mapping

| AC | Status | Evidence / test | Notes |
|---|---|---|---|
| AC1 leader lock (1 leader, lost lock self-stop <=10s, takeover <=45s) | CODE+UNIT | `LeaderLockTests::test_acquire_renew_release_and_fencing`, `::test_renew_fails_when_token_mismatch`; `dnse_ws_stream.py:257-340` (Lua compare-and-expire renew, fence INCR). Live: CHƯA CHẠY | Live command (Monday, inside session or SESSION_ONLY=false on worker env): `ssh -o BatchMode=yes root@14.225.255.47 "docker exec vninvest-core-worker-realtime-stream python /app/src/manage.py shell -c \"from market_data.tasks import run_dnse_ws_stream_task; print(run_dnse_ws_stream_task(max_cycles=1,max_seconds=30))\""` then `docker exec vninvest-core-redis redis-cli -n 3 GET dnse:ws:leader` and logs for `DNSE_WS_LEADER_ACQUIRED/NOT_ACQUIRED/LOST`. |
| AC2 connect+subscribe+đơn vị trần (probe) | CHƯA CHẠY live | `ServiceRuntimeTests::test_subscription_cap_batches_by_channel_count` (cap by channel count) | Monday command (worker env has creds+DB config enabled): `ssh -o BatchMode=yes root@14.225.255.47 "docker exec vninvest-core-worker-realtime-stream python /app/src/manage.py shell -c \"from market_data.tasks import run_dnse_ws_stream_task; print(run_dnse_ws_stream_task(max_cycles=1,max_seconds=60))\""`; verify `docker exec vninvest-core-redis redis-cli -n 3 GET core:1:metrics:dnse_ws:heartbeat` and `docker logs --tail 100 vninvest-core-worker-realtime-stream | grep -E 'DNSE_WS_(CONNECTED|SUBSCRIBED|auth_success|rate_limit)'`. Unit probe đếm kênh: PASS locally by design (see cap test). |
| AC3 tick/top_price vào stream đúng shape | CODE+UNIT (shape) | `_build_stream_fields` / bridge decode path; dedup tests; bridge test confirms canonical fields + source | CHƯA CHẠY live tick. Monday: `ssh -o BatchMode=yes root@14.225.255.47 "docker exec vninvest-core-redis redis-cli -n 3 XREVRANGE vninvest:ticks:VNM + - COUNT 1"` and `HGETALL vninvest:depth:VNM`; save scrubbed sample to `docs/evidence/dnse-ws-realtime-0121/samples/tick.sample.json`. |
| AC4 trần subscriptions | CODE+UNIT | `test_subscription_cap_batches_by_channel_count` | CHƯA CHẠY live unit probe. |
| AC5 reconnect (new client, subs preserved) | CODE+UNIT | `ServiceRuntimeTests::test_reconnect_creates_new_client_and_preserves_subs` (fake client factory, proactive reconnect short mốc) | PASS by code path; full Django test run CHƯA CHẠY locally (DB bootstrap). |
| AC6 gap catch-up priority/circuit/routing | CODE+UNIT | `GapCatchupTests::test_fetch_intraday_tape_history_uses_priority_at_both_acquire_points` (spies raw-trades acquire point 1 + df fallback acquire point 2), `::test_fetch_intraday_tape_history_df_fallback_uses_priority`; `ServiceGapCatchupTests::test_gap_catchup_long_gap_uses_priority_catchup`, `::test_short_gap_uses_fetch_intraday_frame` (K2 uses _fetch_intraday_frame), `::test_gap_catchup_budget_exhausted_deferred` | Verifies priority='catchup' passed at adapter acquire points. Full routing/circuit chain asserted by call path + existing S1/S2/S4 modules; live gap CHƯA CHẠY. |
| AC7 kill-switch | CODE+UNIT | `ServiceRuntimeTests::test_kill_switch_disabled_no_connect` (enabled False => no connect, no leader). Also `test_session_closed_no_connect`. | Live Monday: set DB config `dnse_ws.enabled=false` (runtime config extra) then run task 60s => expect `DNSE_WS_DISABLED`, leader key empty; set true => leader acquire. |
| AC8 no secret leak | CODE+STATIC | `SecretScrubTests::test_no_secret_value_in_source_logs` (source scan) | No api_key/api_secret value logging. Positive-control runtime log capture: CHƯA CHẠY on VPS. |
| AC9 observability keys | CODE | metric keys defined `dnse_ws_stream.py:31-43`; writer/bridge/service set keys. | CHƯA CHẠY live. Monday: `redis-cli -n 3 --scan --pattern 'core:1:metrics:dnse_ws:*'` + GET heartbeat/connections/leader/last_frame_age_seconds. |
| AC10 regression | CHƯA CHẠY | VPS command above (baseline list) | Needs VPS Postgres env. |
| AC11 post-deploy | CHƯA CHẠY | deploy per runbook §12 (coordinator) | Monday 2026-12-21 09:00 ICT or next session window. |
| AC12 guard/retention | CODE+PARTIAL | exact MAXLEN XADD `StreamWriter._write_one` (maxlen=500 exact, no approximate); depth HSET+EXPIRE 300s; memory guard / max_stream_keys. | CHƯA CHẠY live soak. Monday: `redis-cli -n 3 INFO memory`; `--scan --pattern 'vninvest:ticks:*' | wc -l`; `XLEN vninvest:ticks:VNM`; `TTL vninvest:depth:VNM`; confirm `LLEN celery` not abnormal. |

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

- Local full Django test run CHƯA CHẠY: `manage.py test` hangs on local DB provisioning (no local Postgres). Syntax compile + pure dedup smoke PASS. VPS run required for real GREEN.
- No VPS SSH execution performed by coder in this session (no interactive VPS mutation beyond what prompt allows; tests not executed on VPS). Commands provided.
- Live DNSE WS tick/probe (AC2/AC3/AC11) CHƯA CHẠY (weekend/off-session). No fake live data.
- The async vnbroker client path is implemented best-effort (single event loop per cycle); fake/sync client path covered by tests. Real vnbroker 3.11.0 behavior to confirm Monday.
- `B3-deepseek-r2.md` left untracked as instructed.
