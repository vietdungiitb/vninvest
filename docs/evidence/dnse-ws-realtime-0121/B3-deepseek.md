# B3 Audit Verdict - DNSE-WS-REALTIME-0121 (seat deepseek)

Date: 2026-12-19 (ICT)
Repo: vninvest | Worktree: D:\Mujoco Projects\wt\dnse-ws-realtime-0121 | Branch: feat/dnse-ws-realtime-0121
Audit target: docs/PLAN_DNSE_WS_REALTIME_0121.md at commit 21dda6eac (claim commit 6e50e489c)
Mode: independent B3 read-only plan audit (no source edits; no other auditor verdict read)
Heartbeat: `npm run claim:heartbeat -- --slice DNSE-WS-REALTIME-0121` executed 2026-12-19 (remote claim heartbeat updated 2026-12-19T01:06:15.095Z).

## Identity header (per Owner directive + plan section 1)

- coordinator: opencode-go/muse-ember-1.1-free
- planner: opencode-go/beam-contributor#max
- coder (planned): opencode-go/iceman-contributor-free (highest-variant: none-available)
- auditor (this seat): opencode/deepseek-v4.1-flash-free#max
- other auditor (seat 1, not read): opencode-go/subq-savant-1.4-free#max

## Verdict

**NEED_REVISION** (objections O1..O13; O1-O6 blockers, O7-O12 major, O13 minor)

The direction (singleton leader + managed WS client + Redis Streams + budget/circuit/routing gates + kill-switch) is sound, and several cited components exist. However the plan cannot be executed as written against the real codebase/runtime, and several ACs are not reproducible or would fail even when correctly implemented. B3 gate not passed; do not open B5/code until blockers O1-O6 (plus majors) are revised and re-attested.

## Comparison table (plan claim vs verified reality)

| Area | Plan claim (`docs/PLAN_DNSE_WS_REALTIME_0121.md`) | Verified evidence | Result |
|---|---|---|---|
| Launch path | L96 compose `command: ["run_dnse_ws_stream"]`; L48 "chi env moi; khong doi image" | `packages/core/backend/Dockerfile:85-86` ENTRYPOINT `/app/entrypoint.sh`; `entrypoint.sh:4,31-81` accepts only api/worker/beat and `*) exit 1` at 78-81; `entrypoint.sh` not in SCOPE L44-50 | FAIL (O1) |
| Compose ownership | L48,60 worker edits `docker-compose.{dev,staging,prod}.yml` in claim | Compose is deny-list: `docs/AGENT_PROTOCOL.md:33`, `AGENTS.md:43`, `.opencode/coord.json:15-17`; `origin/vnsc-claims:DNSE-WS-REALTIME-0121.json` files list has no docker-compose entry | FAIL (O2) |
| Gap catch-up | L142-146 via `fetch_intraday_tape_history` / `_fetch_dnse_realtime_frame`, priority `catchup`, circuit domain `intraday`, routing S4 chain | `vnbroker_adapter.py:1625-1632` no priority arg; hardcodes `priority='backfill'` at 1599,1678; budget domain `intraday_tape_history` (not protected: `provider_budget.py:34,86`); circuit `acquire_probe('DNSE', domain='intraday_history')` at 1663; no routing call; whole-day `get_all=True,page_size=1000` at 1676-1680 raises `ProviderBudgetExhausted` at 1679; presence check cited (tasks.py:2705-2759) is in `backfill_intraday_tick_system`, not in tape function; `_fetch_dnse_realtime_frame` 304-334 has no gates and its caller 349/364 uses domain `realtime`/`intraday` priority normal | FAIL (O3) |
| Tick stream format | L120 "tai dung format `vnbroker_adapter.py:263-283`"; L123-136 payload `{ts, source, raw, ...}` | Existing writer `_publish_intraday_stream` (`vnbroker_adapter.py:263-283`, called at 1525) writes `{symbol,timestamp,time,price,volume,side,match_type}`; live staging sample `vninvest:ticks:SSB` confirms those fields, no `ts`/`source`/`raw` | FAIL (O4) |
| Redis capacity | L122 MAXLEN ~500/200; L268 risk only "MAXLEN approximate + trim; monitor" | Staging Redis db3 (`docker-compose.prod.yml:271`, `settings.py:504-514` shared Celery broker/cache): 186 `vninvest:ticks:*` keys all TTL -1, ~266 entries avg (sample 20: 5321), ~98 B/entry (400 entries=39384 B), db3 73,664 keys, used_memory 340.48M, `maxmemory=0`, container mem limit 1 GiB, `celery` list 169,257; no TTL/maxmemory/cap in plan | FAIL (O5) |
| Leader lock | L97-100 SET NX EX 30s renew 10s; L269 Redis down => idle | No fencing token, no atomic compare-and-expire renew, no "renew fail/lock lost => close WS + stop publish"; compose `container_name: vninvest-core-worker-realtime-stream` (`docker-compose.prod.yml:264`) blocks replica scaling and rolling overlap is unspecified | FAIL (O6) |
| Session/off-hours | L163 only "S6 flags giu nguyen"; no WS session gate | `realtime_prefetch.py:138-198` has window/gate helpers (`_session_window_open`, `_in_trading_session`, `_session_allows`, `PRICE_BOARD_SESSION_ONLY`/`WARM_INTRADAY_SESSION_ONLY`); WS service would hold connections 24/7 nights/weekends; lib reconnect 1,2,4,8,16s (`websocket.py:749-780`) then 60s sleep, no jitter | FAIL (O7) |
| vnbroker 3.11.0 | L82 PONG_DEADLINE 60s as feature; L85 connection_expired => reconnect; L113 lib `_reconnect` replay; L87 len(wire) cap | Installed 3.11.0 (verified on staging container): `PONG_DEADLINE_SECONDS` at line 102 never referenced; `connection_expired` handler 508-513 only logs; `connect()` 382-384 creates new heartbeat/reader tasks without cancelling old heartbeat task => leaked 25s ping loop after each reconnect; `_reconnect` private 743-780, subscribe replay bypasses validation; `len(wire)` at 663-677 is channel-name count (e.g. 2), not symbol x channel; `_dispatch_data` awaits async handler 534-536 on reader loop | FAIL (O8) |
| AC commands | L205-247 AC1..AC11 "moi AC co lenh tai hien" | AC10 uses missing module `market_data.tests.test_realtime_prefetch` (real file `market_serving/tests/test_realtime_prefetch.py`); AC8 grep pattern matches legitimate `api_key/api_secret/nonce/signature` identifiers required by code; AC1/AC11 commands not runnable as written; AC5/AC6 ambiguous (O3); config env names inconsistent (L47 maxlen vs L122 `_TICKS`/`_DEPTH`; missing HOT_SYMBOLS/MAX_SYMBOLS_PER_CONN/BOARDS/GAP_* in SCOPE) | FAIL (O9) |
| Runbook/post-deploy | L276 `deploy/CHARTS-TEST.md`; L277 `health.json` commit = release sha | `deploy/` does not exist in repo; real runbook `docs/STAGING_VPS_RUNBOOK.md:421` section 12; health view `/core/v1/health` returns `{status,package,timestamp,request_id}` with no commit field (`vninvest_core/views_health.py:10-16`, `urls.py:50-54`); staging deploy is `bash scripts/deploy-staging.sh` on `/opt/vninvest` branch dev (`STAGING_VPS_RUNBOOK.md:10-25`, `scripts/deploy-staging.sh:136-153`) | FAIL (O10) |
| Auth resolver | L186 via S5a `resolve_dnse_credentials` purpose realtime | `identity_access/broker_credentials.py:12,27-94` returns `(api_key, api_secret, source_store)` or None, fail-closed, no secret logs; staging `resolve_dnse_credentials('realtime')` returns `has_realtime_creds=True source=system_broker`; lib auth is in-band JSON, URL has no credentials (`websocket.py:194-201,206-239`), logs no key/secret (348,480-488,518-519,688) | PARTIAL (auth source OK; wiring/scrub proof missing: O11) |
| Lessons | L26-35 mapping | L-005 lives `docs/LESSONS/multi-agent.md:55-66` (worktree hook topic), not verification.md; L-B01/L-B02 live `docs/LESSONS/backend.md:6-18,20-30` (Postgres/two dirs), not build-gates.md; L-002 at multi-agent.md:19 is "claim truoc khi sua dong dau tien", not CAS evidence | FAIL minor (O13) |
## Objections

### O1 [BLOCKER] Service launch path cannot work as specified (entrypoint rejects role; image/scope conflict)

- Plan L96: compose override `command: ["run_dnse_ws_stream"]`; plan L48 says compose change is "chi env moi; khong doi image".
- Reality: `packages/core/backend/Dockerfile:85-86` sets `ENTRYPOINT ["/app/entrypoint.sh"]` and `CMD ["api"]`; compose `command` replaces CMD so `$1="run_dnse_ws_stream"`. `packages/core/backend/entrypoint.sh:31-81` only handles `api|worker|beat`; any other role prints `ERROR: Unknown role ... Must be one of: api | worker | beat` and exits 1 (`entrypoint.sh:78-81`). Container will crash-loop under `restart: unless-stopped` (`docker-compose.prod.yml:265`).
- Changing `entrypoint.sh` is not in SCOPE L44-50, requires image rebuild (contradicts L48 "khong doi image"), and must be reflected in claim.
- Required fix: pick one concrete mechanism and specify it: (a) add a `stream)` role in `entrypoint.sh` + add `packages/core/backend/entrypoint.sh` to SCOPE/claim + rebuild image; or (b) compose override `entrypoint: ["/bin/sh","-c"]` + command that sets `cd /app`, `PYTHONPATH=/app/src` and runs `python src/manage.py run_dnse_ws_stream`; give exact YAML diff and AC2 smoke command (docker compose config/up/exec) with exit codes.

### O2 [BLOCKER] Compose edits are deny-listed and absent from the real CAS claim

- Plan L48/L60 puts `docker-compose.{dev,staging,prod}.yml` in worker SCOPE/claim:new files.
- Reality: compose files are on the shared-file deny list (`AGENTS.md:43`, `docs/AGENT_PROTOCOL.md:33`, `.opencode/coord.json:15-17`), coordinator-only. The remote CAS claim `git show origin/vnsc-claims:DNSE-WS-REALTIME-0121.json` has `files`: `packages/core/backend/src/**`, `docs/PLAN_DNSE_WS_REALTIME_0121.md`, `docs/evidence/dnse-ws-realtime-0121/**`, `docs/CLAIMS.md`, `docs/CODE_CHANGE_AUDIT_LEDGER.md`, `docs/handoffs/**` - no compose paths, `denyExemptions: []`.
- Required fix: assign compose edits to coordinator (with explicit handoff before B5/B6), or add a coordinator-owned claim/handoff artifact; update plan L48/L60 and claim note accordingly. Also plan L48's "chi env moi" conflicts with L96 command change; resolve both.

### O3 [BLOCKER] Gap catch-up section 5.6 cites APIs/gates that do not behave as claimed and are partly out of scope

- Plan L142-146: on gap call `fetch_intraday_tape_history` / `_fetch_dnse_realtime_frame` with budget `priority='catchup'` (or realtime), circuit S2 `intraday`, routing S4 chain `intraday_tape_history`; L146 says presence check `tasks.py:2705-2759` prevents duplicates.
- Verified `packages/core/backend/src/market_data/vnbroker_adapter.py`:
  - `fetch_intraday_tape_history` signature 1625-1632 has no `priority` parameter; it hardcodes `acquire_provider_budget('DNSE', domain='intraday_tape_history', priority='backfill')` at 1678 and in `_fetch_dnse_raw_trades` at 1599. `backfill` is NOT in `PROTECTED_PRIORITIES = {'realtime','catchup','catch-up','high'}` (`market_data/provider_budget.py:34,86`). Ignoring plan's explicit claim, catch-up would eat unprotected backfill quota.
  - Circuit gate inside function is `acquire_probe('DNSE', domain='intraday_history')` (1663; release 1826), not domain `intraday`.
  - No routing call inside `fetch_intraday_tape_history`: routing import at line 24 is used elsewhere; the function directly calls `_dnse_quote` (1668). `DOMAIN_PROVIDER_ROUTING['intraday_tape_history'] = ('DNSE',)` exists (`provider_routing.py:22,38`) but is not invoked on this path.
  - Fetch is whole-day full tape: `trade_date` argument, `_fetch_dnse_raw_trades` then `q.intraday(date=trade_date_str, get_all=True, page_size=1000)` (1676-1680). It is not incremental from last stream ID/last timestamp; calling per subscribed symbol after every >60s gap repeats day-wide pagination and burns quota.
  - Error contract: raises `ProviderBudgetExhausted` at 1679 despite docstring "Khong raise exception" (1649); plan L145 says "budget het => ghi DNSE_WS_GAP_CATCHUP_DEFERRED" - caller must catch and map explicitly.
  - Presence check plan cites (`tasks.py:2705-2759`) is inside Celery task `backfill_intraday_tick_system` (around 2700-2769); `fetch_intraday_tape_history` itself has no IntradayTick presence check. Reusing that check requires calling/moving it into stream catch-up path.
  - `_fetch_dnse_realtime_frame` (304-334) is private, takes explicit `api_key, api_secret`, has no budget/circuit/routing; its caller `_fetch_intraday_frame` gates `acquire_probe(source, domain='realtime')` (349) and `acquire_provider_budget('DNSE', domain='intraday', priority='normal')` (364). Using it directly from new module would bypass S1/S2/S4 and violate plan L144 "bat buoc di qua acquire_provider_budget + circuit + routing".
- Required fix: either (a) expand SCOPE+claim to edit `vnbroker_adapter.py` (new/updated function with explicit `priority='catchup'`, since/after timestamp or stream-id parameter, bounded page cap, domain aligned with S2 circuit config or explicit documented mapping, routing enforcement via `provider_routing.get_provider_chain`, typed result/exception contract, tests) or (b) redesign AC6 to use a new wrapper that provably enters S1/S2/S4 once (no double budget accounting) without touching adapter internals. State circuit domain choice and budget domain explicitly in plan and tests; remove "presence check avoids duplicates" claim unless the check is actually in the path.

### O4 [BLOCKER] Shared stream key `vninvest:ticks:{symbol}` gets two incompatible schemas

- Plan L120 says it reuses the format of `vnbroker_adapter.py:263-283`; plan L123-136 defines tick payload with `ts`, `source`, `raw`, preserves raw fields.
- Existing producer `_publish_intraday_stream` at `vnbroker_adapter.py:263-283` (called at 1525 on REST intraday fetch) writes fields: `symbol`, `timestamp` (ISO +07:00), `time` (HH:MM:SS), `price`, `volume`, `side`, `match_type`. No `ts`, no `source`, no `raw`.
- Live staging verification: `redis-cli -n 3 XRANGE vninvest:ticks:SSB - + COUNT 1` returned fields `symbol=SSB, timestamp=2026-12-08T14:28:14+07:00, time=14:28:14, price=14450.0, volume=900, side=sell, match_type=Sell`. 186 `vninvest:ticks:*` streams already exist in db3.
- Result: same stream key will carry two field sets depending on whether tick came from WS or REST warm/catch-up. Any consumer reading `timestamp`/`time` will break or drop WS ticks (only `ts`); consumers reading `ts`/`source`/`raw` will break on REST ticks. Plan L199 says consumers read these streams.
- Required fix: define one canonical schema used by both producers (e.g., include `timestamp` and `time` as required fields; put `source='dnse_ws'|'rest'` consistently; decide whether `raw` is allowed and size impact), or use distinct keys/stream field version; update plan L123-136 and add a test that a shared normalizer parses both producer outputs. If `_publish_intraday_stream` must change, add it to SCOPE/claim and tests.

### O5 [BLOCKER] Redis memory/retention plan is insufficient for shared db3 (OOM risk to Celery broker/cache)

- Plan L122 sets only approximate `MAXLEN` 500 ticks / depth config; L137 depth hash TTL 300s; tick streams have no TTL in plan; L268 risk 5 says only "MAXLEN approximate + trim; monitor".
- Live staging Redis (`vninvest-core-redis`, Redis 7.4.12): db3 is shared by Django cache + Celery broker/result (`settings.py:504-514`, `docker-compose.prod.yml:271`). Measured 2026-12-19: used_memory 340.48M, container memory limit 1 GiB (`docker inspect` HostConfig.Memory=1073741824), `maxmemory=0`, policy noeviction, db3 DBSIZE 73,664 keys, `LLEN celery` = 169,257, `LLEN realtime_stream` = 0, 186 existing `vninvest:ticks:*` keys all `TTL=-1`, average ~266 entries (20-key sample 5321 entries), memory ~98 B/entry (XLEN 400 => 39,384 B; 355 => 34,052 B; max observed XLEN 553).
- Capacity math absent from plan: 1.9k symbols x 550 entries x ~100 B is roughly 100 MB extra for tick streams alone, on top of existing 340 MB, with no maxmemory guard; because Redis runs with maxmemory 0 and cgroup limit 1 GiB, excess memory kills Redis (impacting Celery broker, locks, cache, metrics), not just trims WS streams. Key cardinality 186 -> potentially 1,900+ streams also grows dict overhead.
- Required fix: state workload cap (hot symbols vs full universe), add explicit TTL/retention on tick streams (or bounded stream key set and trim verification), capacity estimate + headroom, configure memory guard (maxmemory/policy or separate Redis db/instance) and alert thresholds; add AC checking memory growth/trim/TTL and non-impact on `celery` queue after soak. Note `MAXLEN ~` is approximate and can exceed target (observed 553 > 500), account for it.

### O6 [BLOCKER] Leader lock lacks fencing and explicit lost-lock self-stop; rolling deploy split-brain undefined

- Plan L97-100: key `dnse:ws:leader`, value `{hostname}:{pid}:{uuid}`, TTL 30s, renew 10s; no mention of atomic compare-and-expire (Lua), fencing token/epoch, or reaction when renew fails/returns 0.
- Plan L269 risk 6 only covers "Redis down => fail-closed: khong acquire => idle" at startup. If the current leader loses Redis (network partition/restart/flush) or stalls > TTL, a second instance can acquire while old leader keeps its WS connection and XADD publishing. No mechanism prevents duplicate connections/subscriptions/writes (violates singleton requirement).
- Deploy context: `docker-compose.prod.yml:264` fixes `container_name: vninvest-core-worker-realtime-stream`, so `docker compose up -d` reconnect/recreate semantics matter; overlapping old/new process during recreate or `restart: unless-stopped` crashloop can briefly run two leaders; plan does not specify rolling policy/drain (e.g., old leader must stop before new starts, or fencing).
- Required fix: specify atomic renew (Lua compare value + PEXPIRE), on renew non-1 or fence mismatch immediately stop WS/connect/XADD and re-enter acquire loop; include monotonic fence token in publishes if consumers care; define deploy/recreate sequence and readiness check; add AC1/AC5 tests for lock expiry, renew failure, and two-instance renew race.

### O7 [MAJOR] No session/off-hours gating and undefined maintenance reconnect behavior

- Plan never schedules WS service by trading session; L163 only says REST prefetch S6 flags stay unchanged. Thus the WS service holds connections/subscriptions 24/7 (nights, weekends, holidays), while plan AC3 L215/L176 itself admits no ticks out of session.
- Existing session-gate utilities already in repo: `market_serving/realtime_prefetch.py:68-71` defaults (T2-T6, 08:30-15:30 ICT), `:138-172` `_session_window_open`/`_in_trading_session`, `:184-198` `_session_gate_enabled`/`_session_allows`; flags `PRICE_BOARD_SESSION_ONLY`, `WARM_INTRADAY_SESSION_ONLY` used around `data_ingest/tasks.py:1037-1210` per strategy plan line 224.
- Reconnect loop: lib attempts 1,2,4,8,16s (max 5, `websocket.py:749-780`) then plan L114 sleeps 60s and creates new client forever; no jitter, no maintenance-window awareness, no cap/backoff on global failure. During DNSE maintenance this loops indefinitely (~90s per exhausted cycle) from every leader and could contribute to connection throttling; weekend/night idle connections also consume connection limits (<=10/user) and unknown idle/server 8h resets.
- Required fix: decide and document explicit behavior: reuse session gate for WS (e.g., `DNSE_WS_SESSION_ONLY=true` default, graceful disconnect after close, connect lazily before open, no reconnect out-of-session), or justify 24/7 with measured connection/quota impact and add jittered exponential backoff with maintenance mode/kill-switch. Cover in AC2/AC5/AC7 and add tests with mocked clock.

### O8 [MAJOR] vnbroker 3.11.0 behavior is misdescribed; supervisor requirements incomplete

Verified file: `vnbroker/connector/dnse/websocket.py` 3.11.0 inside staging container `vninvest-core-api` (same image as workers; `docker exec vninvest-core-api python -c ...` shows 3.11.0; worker container `vninvest-core-worker-realtime-stream` also imports 3.11.0).

- PONG deadline: `PONG_DEADLINE_SECONDS = 60.0` at line 102 is never referenced anywhere (single grep hit is the definition). Server pings are answered inline in `_handle_message` (`action=="ping"` lines 490-497); lib tracks `_pongs_received` but enforces no 60s deadline and has no server-silence timer. Plan L82/L111 present deadline as active lib behavior. Keep supervisor `last_message_at > 180s` watchdog (plan L112), but state explicitly that 180s is the only dead-connection detector and note it exceeds the server 60s pong deadline (relying on reader-loop responsiveness).
- `connection_expired`: L508-513 only logs "session expired after 8h ... reconnecting" and does NOT trigger reconnect or close/alter `_running`; reconnect occurs only when socket raises `ConnectionClosed`/error in `_reader_loop` (443-452) or supervisor acts. Plan L85 "connection_expired sau 8h -> reconnect" is inaccurate; supervisor proactive timer (plan L113) is the actual mechanism - state that dependency.
- Reconnect task leak / private API: `connect()` at 382-384 resets `_reconnect_attempts=0` and creates new `_reader_task` and `_heartbeat_task` without cancelling/replacing the old `_heartbeat_task`. `_reconnect()` at 743-780 calls `connect()` after successful backoff, leaving the previous `_heartbeat_loop` alive (loop runs while `_running` is true, line 423); each reconnect adds another 25s ping sender. `_reconnect()` is private, recurses on failure (780), and replays subscriptions via raw `_send` (767-776) without validation. Also plan L113 "graceful disconnect -> reconnect (lib `_reconnect` replay subs)" is ambiguous/unsafe: supervisor should do `disconnect()` + `connect()` + explicit `subscribe(...)` for desired subs, or construct a fresh client per reconnect, never call private `_reconnect`; add a test asserting no task growth and desired subscription count after reconnect. If lib bug ticket is opened (plan L58), record ticket id and mitigation here.
- Subscription cap: `subscribe()` at 672-677 checks `len(wire) > subscriptions_max`, where `wire` is the list of channel names from `_wire_names` (e.g. `["tick.G1.json","top_price.G1.json"]` => len 2), NOT symbols x channels. Plan L87/L104 wording implies lib raises when total subs exceed limit; lib cannot detect oversubscription by symbols. Define the cap semantics explicitly (streams = channels x symbols; connection count <=10; reject/split server-accepted unit) and test self-enforcement; AC4 L219 wording "tong subs <= min(limit_live,200) x connections" is not yet tied to a defined unit.
- Callback blocking: `_dispatch_data` awaits handler result if coroutine (534-536) in the reader loop; any Redis I/O in async handler blocks pong/data processing. Plan L91 says "enqueue vao queue/Redis" - revise to "in-memory bounded queue (or non-blocking handoff) only; separate writer task/coroutine performs XADD/HSET; backpressure drop policy + metric". Specify bounded queue size and behavior when full.
- Strategy deviation: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md:226` assigns S3 "Sua vnbroker (http_client pooling + header capture; websocket heartbeat deadline + qtty)". Installed 3.11.0 still lacks enforced deadline and `qtty` is raw pass-through (no `qtty` reference in websocket.py). Plan L58 declares vnbroker fixed in S0/S5a and non-goal; no evidence of the fix is cited. Record explicit deviation/ticket + mitigation (supervisor watchdog, raw field preserved) or provide S0/S5a evidence.

### O9 [MAJOR] ACs are not copy-paste reproducible and config contract is inconsistent

- AC10 L241: `market_data.tests.test_realtime_prefetch` does not exist (`packages/core/backend/src/market_data/tests/` has no such file); real module is `market_serving.tests.test_realtime_prefetch` (`packages/core/backend/src/market_serving/tests/test_realtime_prefetch.py`). The other three modules exist under `market_data.tests`. Also specify Postgres env (`CORE_DATABASE_URL`, per `docs/LESSONS/backend.md:6-18`) and VPS staging execution (runbook section 12) instead of bare local command.
- AC8 L234: `git diff --cached -- ... | grep -Ei '(api[_-]?key|api[_-]?secret|secret|token|authorization|bearer|password|nonce|signature)'` will match legitimate code identifiers `api_key`, `api_secret`, `nonce`, `signature` required by auth (`broker_credentials.py:27-28`; `vnbroker_adapter.py:304`, `websocket.py` auth build) and any docs/COMMENT. It cannot pass if auth wiring is added. Replace with value-oriented checks (scan logs/output for actual secret substrings, unit test with caplog/line assertions that `api_key`/`api_secret` values are absent; allow identifier names; exclude generated docs or explicitly allowlist reviewed lines). Keep positive test (L-V04).
- AC1 L206: "tren VPS tam chay 2 process `python manage.py run_dnse_ws_stream`" is not executable: on VPS python/deps live inside image `/app`; staging deploy tracks branch `${REPO_BRANCH}` (`scripts/deploy-staging.sh:136-153`, runbook says `/opt/vninvest` dev) and does not contain feature branch code; compose files are deny-listed. Provide exact container commands (e.g., `docker compose ... run --rm --entrypoint ...` or `docker exec` with env), required env (`REDIS_URL`, DB/PYTHONPATH), expected log keys, cleanup steps, and owner.
- AC5 L222: `DNSE_WS_RECONNECT_BEFORE_HOURS=0.001` does not define whether supervisor calls `disconnect()`+`connect()+subscribe` or lib `_reconnect`; plan L113 unclear (see O8). Specify exact trigger, fake transport/clock, assertions on subscribe count and task set, and expected log `DNSE_WS_RECONNECT_*`.
- AC6 L226: assertions on `acquire_provider_budget` domain `intraday`/`intraday_tape_history`, circuit check, routing chain are contradicted by real `fetch_intraday_tape_history` behavior (O3); rewrite AC after design fix and name mock target (module/function) + exact domain/priority expected.
- Config names inconsistent/missing from SCOPE L47:
  - L47 `DNSE_WS_STREAM_MAXLEN` vs L122 `DNSE_WS_STREAM_MAXLEN_TICKS=500` and `DNSE_WS_STREAM_MAXLEN_DEPTH=1` (L122 text also says depth "200 neu can"); unify.
  - L47 lists only `DNSE_WS_ENABLED`, `DNSE_WS_RECONNECT_BEFORE_HOURS`, `DNSE_WS_STREAM_MAXLEN`, `DNSE_WS_LEADER_LOCK_TTL`, but plan uses `DNSE_WS_HOT_SYMBOLS` (105), `DNSE_WS_MAX_SYMBOLS_PER_CONN` (105), `DNSE_WS_BOARDS` (107), `DNSE_WS_GAP_THRESHOLD_SECONDS` (142), `DNSE_WS_GAP_CATCHUP_MAX_SYMBOLS` (145), `DNSE_WS_CONN_LIMIT_REACHED` log token (105). Provide one settings/env table and include all names used by ACs.
- AC11/Monday 21/12 deferral (L176,L246): no named runner/owner, no copy-paste start time/timezone script, no evidence destination path beyond directory; add owner + commands (including cleanup of temporary second process/containers per L-M08) and pass/fail criteria for AC3/AC11.
- AC9 L237: scanning `core:1:metrics:dnse_ws:*` has no assertion on values/types (e.g. compare GET heartbeat numeric, leader holder, HGETALL depth fields) - add expected key/type/value checks.
- AC4 L218: tests referenced by name only (`test_subscription_cap_splits_connections`, `test_subscription_cap_rejects_over_user_limit`) without file path/module; place under SCOPE `market_data/tests/test_dnse_ws_stream_*.py` and give exact `manage.py test` command.

### O10 [MAJOR] Post-deploy section cites a nonexistent runbook and a nonexistent health contract

- Plan L276 "Deploy staging theo `deploy/CHARTS-TEST.md` runbook (doc section 12 truoc)". In this repo `deploy/` does not exist (`git ls-files | grep ^deploy/` empty; `Test-Path deploy` false). That filename belongs to another repo/context. Actual vninvest runbook is `docs/STAGING_VPS_RUNBOOK.md` (section 11 at line 383, mandatory staging test rule section 12 at line 421: every BE/FE test runs on VPS staging).
- Plan L277 "Xac minh tu ngoai: `health.json` commit = release sha". vninvest staging host is `docker.edusuccess.vn` with repo `/opt/vninvest` branch dev (`AGENTS.md:7-11`, `STAGING_VPS_RUNBOOK.md:10-25`); health view returns only `{status, package, timestamp, request_id}` (`vninvest_core/views_health.py:10-16`; endpoints `/api/health/`, `/core/v1/health` in `urls.py:50-54`) - no `commit` field and no `health.json`. `scripts/deploy-staging.sh --verify` checks API health via its own logic (lines 46, 133-169), not commit hash.
- Deploy mechanism: `bash scripts/deploy-staging.sh` pulls branch `${REPO_BRANCH}` and runs compose up (`scripts/deploy-staging.sh:136-153`); plan must state how feature branch gets to staging (merge to dev first) and what exact verification proves the new WS service (e.g., `docker compose ps core-worker-realtime-stream`, `docker logs`, Redis heartbeat/metrics keys, `/core/v1/health`, leader key) plus cleanup/teardown commands and owner. Update L244-246, L276-279 and AC11.

### O11 [MAJOR] Auth wiring and secret-leak proof incomplete (focus: how WS gets credentials)

- Resolver exists and is safe by design: `resolve_dnse_credentials('realtime')` at `identity_access/broker_credentials.py:27-94` accepts purposes `realtime|backfill|listing` (line 12), returns 3-tuple `(api_key, api_secret, source_store)` or None fail-closed, no cache, never logs secrets; verified on staging `vninvest-core-api` that `resolve_dnse_credentials('realtime')` returns `has_realtime_creds=True source=system_broker` and values are `str`.
- Lib does not put credentials in URL: `_build_ws_url` at `websocket.py:194-201` returns `wss://ws-openapi.dnse.com.vn/v1/stream?encoding=...`; auth is in-band JSON with api_key/signature/timestamp/nonce (206-239); logs URL via `Redactor.redact_url` (348), logs `auth_success rate_limit={...}` (488), channel names/symbols on subscribe (688), server error code/message (519); no api_key/secret/signature/nonce logs in lib. `qtty` not referenced (raw pass-through consistent with plan L92).
- However plan does not specify the concrete wiring: who builds `DNSEConfig` (or equivalent credential object) from the 3-tuple; how `None`/missing credentials is handled (idle + retry/alerts? avoid log spam); whether credentials are re-resolved on each reconnect (rotation per call, no cache - `broker_credentials.py:4-6`); how `raw` payloads are scrubbed for pathological frames; metrics/log fields allowed. Add an explicit auth subsection and unit tests: log capture contains no secret; resolver None => no WS connect and clear log; rotation picked up next connect.
- AC8 grep flaw covered in O9. Positive control needed per L-V04 (provably rejects a seeded secret).

### O12 [MAJOR] Container resources, health signal, and legacy queue-policy evidence missing

- Current service: `core-worker-realtime-stream` in prod compose (`docker-compose.prod.yml:255-291`) uses `container_name: vninvest-core-worker-realtime-stream`, `command: ["worker"]`, `CELERY_QUEUES: realtime_stream`, `restart: unless-stopped`, `mem_limit: ${CORE_WORKER_MEM_LIMIT:-128m}`, `cpus: ${CORE_WORKER_CPUS:-0.25}`, depends_on `core-api` healthy. Dev compose (`docker-compose.dev.yml:319-346`) similar with pool solo, concurrency 1, mem 512m default. Staging env example sets `CORE_WORKER_MEM_LIMIT=2g` globally (compose.staging.env.example lines with CORE_WORKER_MEM_LIMIT). Plan does not specify resource needs for long-running Python + vnbroker/pandas WS service; prod default 128m/0.25 CPU can OOM/throttle; plan L48 "khong doi image" does not address runtime memory.
- No healthcheck on worker services; deploy script comments note 5 workers have no healthcheck (`scripts/deploy-staging.sh:151-152`), restart policy only reacts to process exit. Handshake/heartbeat in Redis key `core:1:metrics:dnse_ws:heartbeat` is the only liveness signal; plan should add container-level healthcheck/readiness or watchdog (e.g., healthcheck command reading heartbeat/leader or process check) and AC9 alert threshold (stale > N sec) - or explicitly defer to S9 with a named follow-up.
- Queue evidence: `realtime_stream` queue and `queue_policy.py` pseudo-app `realtime_stream_ingest` reference task `run_stream_consumer_batch` (lines 124-130) that does not exist in source; staging `LLEN realtime_stream = 0`; no beat schedule entry; container is currently running idle Celery worker. Plan L96 reuses container; state the current idle status as evidence and decide whether to clean/update `queue_policy.py` (currently dangling config) or leave untouched as non-goal. Note `CELERY_QUEUES` env remains harmless when command is management command.

### O13 [MINOR] Lessons section mis-citations

- Plan L28: "**L-005** (`docs/LESSONS/verification.md`): test DB that tren Docker/VPS cho path moi". L-005 actually lives in `docs/LESSONS/multi-agent.md:55-66` and is "Khong tao worktree moi khi hook chua commit thay doi"; the DB/VPS test rule is L-M05 (`docs/LESSONS/multi-agent-2.md:6-19`) already cited at L33. Fix or drop L-005.
- Plan L29: "**L-B01 / L-B02** (`docs/LESSONS/build-gates.md`): gate drift phai do lai 3 lan + ghi nguyen nhan truoc bypass". L-B01/L-B02 live in `docs/LESSONS/backend.md:6-18` (BE tests require Postgres, not SQLite) and `:20-30` (tests of one slice in two dirs); the gate-drift-3-times rule is L-M07 (`docs/LESSONS/multi-agent-2.md:34-46`) already cited at L34. Fix file/topic mapping.
- Plan L26: "**L-002** (`docs/LESSONS/multi-agent.md:19`): claim phai dan chung bang output CAS that (`claim:sync` / `claim show`), khong trich nham commit closeout slice cu". Actual L-002 (line 19-40) is "Khai claim TRUOC khi sua dong dau tien"; align wording or cite correct rule.
## Verified accurate / usable parts (no objection)

- S5a resolver `identity_access/broker_credentials.py:27-94` exists, supports purpose `realtime`, fail-closed, no secret logging; live staging container confirms credentials resolve (`system_broker`).
- vnbroker 3.11.0 is installed in worker image; URL has no credential query; lib auth JSON/HMAC; lib logs do not contain api_key/secret/signature/nonce.
- `vninvest:ticks:{symbol}` producer exists (`vnbroker_adapter.py:263-283`) and format is inherited; stream keys exist in staging db3.
- Budget S1 has protected priority `catchup` supported (`provider_budget.py:34,86`); routing table has `intraday_tape_history: ('DNSE',)` (`provider_routing.py:22,38`); circuit S2 gate helper exists. Problem is only the actual tape function wiring (O3).
- S6 session gate helpers/flags exist (`realtime_prefetch.py:68-71,138-198`; `tasks.py:1037-1210` references per strategy row 224); plan correctly does not alter S6 flags.
- Regression test files for baseline exist: `market_data/tests/test_vnbroker_realtime_latest.py`, `test_vnbroker_adapter_circuit_fallback.py`, `test_provider_metrics.py`; `market_serving/tests/test_realtime_prefetch.py` exists under market_serving (not market_data).
- Claim/branch compliance (L-M02): claim agent `dnse-ws-realtime-0121`, branch `feat/dnse-ws-realtime-0121` match strict short-name rule; claim status in-progress on `origin/vnsc-claims`.
- Plan is read-only here: no source/test writes made by this auditor; B3 is plan audit only (no AC runtime checks executed - all marked CHUA CHAY below).

## Evidence commands (read-only, 2026-12-19)

- Plan read: `docs/PLAN_DNSE_WS_REALTIME_0121.md` (297 lines, commit 21dda6eac).
- Source checks (worktree):
  - `git show`/`read` on `packages/core/backend/entrypoint.sh:4,31-81`, `packages/core/backend/Dockerfile:85-86`.
  - `git grep -n "acquire_provider_budget\\|acquire_probe\\|release_probe\\|routing" -- packages/core/backend/src/market_data/vnbroker_adapter.py`; read lines 304-412, 1491-1530, 1625-1690, 1820-1832.
  - `git grep -n "vninvest:ticks" -- packages/core/backend/src` -> only `vnbroker_adapter.py:271` writer; `test_provider_metrics.py:319` mocks `_publish_intraday_stream`.
  - `read packages/core/backend/src/identity_access/broker_credentials.py` (94 lines).
  - `read packages/core/backend/src/market_serving/realtime_prefetch.py:68-71,95-198`.
  - `read packages/core/backend/src/vninvest_core/queue_policy.py:11,118-140`; settings.py:483,504-514; views_health.py:1-36; urls.py:50-54.
  - `git grep -n "run_stream_consumer_batch\\|realtime_stream" -- packages/core/backend/src`.
  - compose reads: `docker-compose.prod.yml:255-291`, `docker-compose.dev.yml:315-350`, `docker-compose.staging.yml:75-103`.
  - lessons: `docs/LESSONS/multi-agent.md:19-40,55-66,94-116`; `multi-agent-2.md` headings 6,34,48; `backend.md:6-30`; `verification.md` headings L-V01..V06; `build-gates.md` headings L-G01..G08.
  - runbook: `docs/STAGING_VPS_RUNBOOK.md:10-25,421`; `scripts/deploy-staging.sh:133-169`; `deploy/` absent.
  - strategy: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md:40,224,226`.
- Remote staging VPS (`ssh -o BatchMode=yes root@14.225.255.47`, read-only docker exec/inspect):
  - `docker ps`: `vninvest-core-worker-realtime-stream`, `vninvest-core-worker`, `vninvest-core-worker-realtime-prefetch`, `vninvest-core-beat`, `vninvest-core-api` up; `vninvest-core-redis` up 3 weeks healthy.
  - `docker inspect vninvest-core-worker-realtime-stream`: cmd `["worker"]`, `CELERY_QUEUES=realtime_stream`, `CELERY_CONCURRENCY=4`, image `vninvest-core-api:cutover`, HostConfig.Memory=2147483648 (2 GiB staging), NanoCpus=250000000, RestartPolicy=unless-stopped; python `vnbroker.__version__` = 3.11.0; redis service `vninvest-core-redis` HostConfig.Memory = 1073741824.
  - `docker exec vninvest-core-api python -c "... resolve_dnse_credentials('realtime') ..."`: `has_realtime_creds= True source= system_broker types= ('str', 'str')`.
  - `docker exec vninvest-core-redis redis-cli`: `INFO memory` used_memory_human=340.48M maxmemory_human=0B policy=noeviction; `DBSIZE -n 3`=73664; `--scan --pattern vninvest:ticks:*` = 186 keys, sample TTL=-1; `--scan --pattern core:1:metrics:provider:*` = 5 keys; `LLEN realtime_stream=0 realtime_prefetch=0 realtime_scheduler=0 celery=169257`; sample `XLEN` 400/355/26/176/147, `MEMORY USAGE` 39384/34052/4744/20008/14920; 20-key sample total xlen 5321; max xlen 553; Redis 7.4.12.
  - `docker exec vninvest-core-api cat /usr/local/lib/python3.13/site-packages/vnbroker/connector/dnse/websocket.py` -> copied locally to temp for line-accurate read (811 lines): verified 102, 194-201, 206-239, 333-405, 415-432, 443-452, 480-519, 526-536, 623-688, 743-780, 785-796.
  - `docker exec vninvest-core-redis redis-cli -n 3 XRANGE vninvest:ticks:SSB - + COUNT 1`: fields `symbol, timestamp, time, price, volume, side, match_type`.
  - `docker inspect` env flags on staging containers grep `INTRADAY_DNSE_RT_ENABLED|*_SESSION_ONLY`: none set explicitly (defaults in code apply).
- Claim: `git show origin/vnsc-claims:DNSE-WS-REALTIME-0121.json` (files list, denyExemptions empty, in-progress); `npm run claim:heartbeat -- --slice DNSE-WS-REALTIME-0121` executed successfully.

## CHUA CHAY / CHUA DO (out of B3 scope, explicitly not PASS)

- No code exists for `dnse_ws_stream.py` / management command (Test-Path false for both paths); no unit/integration tests run; no AC1..AC11 executed. All AC results are `CHUA CHAY`.
- Live DNSE WS probe (auth, subscriptions_max, schema tick/top_price, quota) not run in this B3 session (plan defers to Monday 2026-12-21 in-session probe; not re-verified here).
- Monday 21/12 AC3/AC11 soak/gap checks not run; no runner assigned in plan (O9).
- Resource usage/memory growth for new WS service not measured (service not implemented).

## Required planner revision checklist before B3 re-audit / B5

1. Decide launch mechanism (O1) and align SCOPE + claim + compose ownership (O2); resolve `entrypoint.sh` role or compose entrypoint override with exact YAML.
2. Redesign gap catch-up with exact functions/domains/priority/routing and add adapter file to SCOPE/claim if needed (O3); update AC6 tests accordingly.
3. Unify tick stream schema with existing producer and live sample; add normalizer test (O4).
4. Add Redis capacity/TTL/maxmemory/alert plan + AC (O5).
5. Add fencing/atomic renew/renew-failure self-stop + deploy sequence + tests (O6).
6. Add session/off-hours policy and jittered maintenance backoff (O7).
7. Correct vnbroker 3.11.0 behavior statements and supervisor mechanics (deadline, connection_expired, reconnect task leak, cap semantics, non-blocking callback, strategy deviation/ticket) (O8).
8. Rewrite AC commands to be copy-paste reproducible on VPS staging (AC1, AC4, AC5, AC6, AC8, AC9, AC10, AC11), fix config env names and module path, name owner/runner for Monday checks (O9).
9. Replace `deploy/CHARTS-TEST.md` / `health.json` with real `docs/STAGING_VPS_RUNBOOK.md` and real health/log/Redis verification + cleanup owner (O10).
10. Add concrete auth wiring + secret scrub positive/negative tests (O11), resource/healthcheck/legacy queue notes (O12), fix lesson citations (O13).

Auditor: deepseek seat 2 (opencode/deepseek-v4.1-flash-free#max). Verdict written independently; other seat verdict not read. No push.