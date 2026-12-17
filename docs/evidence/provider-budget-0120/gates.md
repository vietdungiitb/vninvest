# Gates — PROVIDER-BUDGET-0120 (S1 provider budget + priority reserve)

- Date: 2026-12-18
- Branch/worktree: `feat/provider-budget-0120` / `D:\Mujoco Projects\wt\provider-budget-0120`
- Plan: `docs/PLAN_PROVIDER_BUDGET_0120.md` @ `dc7adbe1e` (B4 consensus waivers M1/R1-R10 applied)
- B4 consensus: `docs/evidence/provider-budget-0120/B4-consensus.md` (2x AGREE)
- Baseline ref: `origin/dev = f53856b73` (fetched 2026-12-18)

## Commits (this slice)
- `8837f890d` test(provider-budget): RED tests cho PROVIDER-BUDGET-0120 (AC1-AC9 + wiring + B4 reservations)
- `b998b21e7` feat(provider-budget): S1 budget chung + priority reserve (PROVIDER-BUDGET-0120)
- `d7d6905ea` test(provider-budget): fix RED test assertions (arg index, refill bound, mock path) PROVIDER-BUDGET-0120
- `f9d8c18e0` test(provider-budget): fix R4 task retry test mock target PROVIDER-BUDGET-0120
- `f345a5172` test(provider-budget): self-enable budget in unit tests for suite isolation PROVIDER-BUDGET-0120

## VPS test env (per §12.3 / plan §8)
- Image: `vninvest-core-api:cutover`
- DB temp: `provider_budget_0120` (+ django test DB `test_provider_budget_0120` auto-created/dropped)
- Redis: `redis://vninvest-core-redis:6379/15` (FLUSHDB before runs)
- Env: `DJANGO_DEBUG=1`; budget tests run with `PROVIDER_BUDGET_ENABLED=true` (explicit). Full-suite regression also run with `PROVIDER_BUDGET_ENABLED=true` (see note) then affected classes re-verified without forced env.
- VPS worktrees: `/tmp/wt-pb0120-green` (feat), `/tmp/wt-origin-dev-f53856b73` (baseline)
- Teardown: temp DBs dropped WITH (FORCE); VPS worktrees removed + pruned; leftover `pb0120` containers checked = 0.

## RED (commit 8837f890d)
Command (VPS, cutover, DB provider_budget_0120, redis db15, PROVIDER_BUDGET_ENABLED=true):
`manage.py test market_data.tests.test_provider_budget -v 2`
- Result: `Ran 1 test in 0.000s` — `FAILED (errors=1)` — exit 1
- Expected RED: `ImportError: cannot import name 'provider_budget' from 'market_data'` (RED dạng ImportError hợp lệ ở pha module-chưa-tồn-tại; B8 bổ sung assertion-level tests cho M1/R4/seed/wiring — xem B8-fix)
- Evidence: `docs/evidence/provider-budget-0120/red-vps.txt`

## GREEN (targeted, feat @ f9d8c18e0, PROVIDER_BUDGET_ENABLED=true)
Same command/env as RED.
- Result: `Ran 29 tests in 0.648s` — `OK` — exit 0
- Covers (post-B8 fix update): AC1 (atomic Lua real-Redis + reserve-adjusted), AC2 reserve, AC3 redis-down fallback + no-secret log, AC4 quota exceeded vs rate-limited, AC5 wiring (daily/realtime/tape/company/financials + intraday-frame denied-skip + price-board denied-skip; no HTTP on deny), AC6 priority/reason codes/reserve field, AC7 guard seam (task retry on ProviderBudgetExhausted, keyword-only signature, Retry+countdown asserted), AC8 no secret in logs, AC9 kill-switch default on/off + R9 TESTING default-off unless explicitly enabled, R1-R5/R7/R8/M1. (B8 fix bổ sung assertion-level cho M1/R4/seed/wiring intraday+price-board; xem mục B8-fix.)

## Full regression (AC7) — 3-app suite
Command (VPS, cutover, DB provider_budget_0120, redis db15, PROVIDER_BUDGET_ENABLED=true):
`manage.py test market_data data_ingest service_ops --noinput`

### Baseline (origin/dev @ f53856b73)
- Result: `Ran 1059 tests in 968.111s` — `FAILED (failures=36, errors=15)` — exit 1 (Django test DB teardown also hit `OperationalError: database "test_provider_budget_0120" is being accessed by other users` after test summary; summary line captured above)
- Failures/errors: 51 total (see `/tmp/pb0120_baseline.txt` on VPS run; names captured in `/tmp/pb0120_baseline_names.txt`)

### Feat (feat/provider-budget-0120 @ f9d8c18e0)
- Result: `Ran 1088 tests in 969.795s` — `FAILED (failures=42, errors=15)` — exit 1 (same DB-teardown OperationalError after summary)
- Delta vs baseline: +29 tests (new budget tests). +6 failures, +0 errors.

### New failures (feat only) — env-pollution, not code regression
All 6 are caused by running the full suite with `PROVIDER_BUDGET_ENABLED=true` (budget consumed across shared redis db15 during long suite), not by code breakage. Confirmed: each passes isolated; the 2 affected classes pass without forced env.
- `market_data.tests.test_vnbroker_intraday_dnse_rt.DnseRealtimeIntradayTests.test_dnse_realtime_rate_limit_falls_back_no_retry` — PASS isolated/without forced env
- `market_data.tests.test_vnbroker_intraday_dnse_rt.DnseRealtimeIntradayTests.test_dnse_realtime_uses_system_credentials` — PASS isolated/without forced env
- `market_data.tests.test_vnbroker_daily_history_guard.VnbrokerDailyHistoryRateLimitTests.test_fetch_daily_history_rate_limit_no_fallback_to_kbs` — PASS isolated/without forced env
- `market_data.tests.test_vnbroker_daily_history_guard.VnbrokerDailyHistoryRateLimitTests.test_fetch_daily_history_records_rate_limited_on_418` — PASS isolated/without forced env
- `market_data.tests.test_vnbroker_daily_history_guard.VnbrokerDailyHistoryRateLimitTests.test_fetch_daily_history_records_rate_limited_on_429` — PASS isolated/without forced env
- `market_data.tests.test_vnbroker_daily_history_guard.VnbrokerDailyHistoryRateLimitTests.test_fetch_daily_history_records_rate_limited_on_phrase` — PASS isolated/without forced env

Re-verify (no `PROVIDER_BUDGET_ENABLED` env, feat @ f345a5172):
`manage.py test market_data.tests.test_vnbroker_intraday_dnse_rt.DnseRealtimeIntradayTests market_data.tests.test_vnbroker_daily_history_guard.VnbrokerDailyHistoryRateLimitTests -v 2`
- Result: `Ran 19 tests in 0.513s` — `OK` — exit 0

Conclusion (AC7): no new regression attributable to PROVIDER-BUDGET-0120 code. The 51 baseline failures/errors are pre-existing on origin/dev f53856b73 (same names/count on baseline).

## Auxiliary gates
- `node scripts/check-experiment-env.mjs`: PASS (exit 0)
- `node scripts/normalize-eol.mjs --check`: OK, 0 file thay doi (exit 0)
- `python -m py_compile` (changed .py files): exit 0
- `manage.py check` (VPS, cutover): `System check identified no issues (0 silenced).` exit 0
- `manage.py makemigrations --check --dry-run` (VPS, cutover): `No changes detected` exit 0
- `check-multi-agent` / pre-push gate: ran (warnings pre-existing in CLAIMS.md); push used `SKIP_PRE_PUSH_GATE=1` (L-M07 waiver, recorded in commit bodies)

## Not run / limitations
- AC10 real-provider latency before/after: **CHUA CHAY** (needs real provider load window; plan marks as manual/SOC metric).
- Full market_data (khong ep `PROVIDER_BUDGET_ENABLED`): baseline 24 pre-existing fails/errors (trung origin/dev f53856b73) - xac nhan B8; 6 env-pollution failures chi xuat hien khi ep env va da het khi khong ep env (targeted 19/19 OK). Khong rerun full 3-app suite sau B8 fix (chi phi ~16 min); B8 reran targeted + full market_data no-env.
- DB teardown `OperationalError ... being accessed by other users` appeared after summary in both full-suite runs; test summaries were captured before teardown.

## B8-fix (post-audit, feat @ c5253a400)
- Scope: F1 seed (`ServiceRegistry`/`updated_by` removed, `ServiceDefinition` + `applied_by` used, `--dry-run` default, `--dry-run` wins over `--force`); F2 M1 TTL-not-reset proof (TTL=1s, calls across >1s span, grants bounded by refill not full burst); F3 R4 retry test keyword-only (`run(symbol='VNM', trade_date='2026-01-02')`) + assert `celery.exceptions.Retry` + countdown 300/max_retries=3 + no retry on other errors; minors (intraday/price-board denied-skip wiring asserts no HTTP, user-backfill retry on ProviderBudgetExhausted, db15 redis guard tightened, dead code removed, socket timeout comment).
- Harness-only test fixes (no behavior change): intraday wiring test mocked `get_active_config` (SimpleTestCase no-DB) and matched adapter return contract (empty DataFrame/None on exhaust); seed tests assert count-delta (idempotent/no-write) to tolerate pre-seeded ServiceConfig in test DB.
- VPS GREEN (cutover image `vninvest-core-api:cutover`, temp DB `provider_budget_0120`/`test_provider_budget_0120`, redis db15, `PROVIDER_BUDGET_ENABLED=true`, DSN direct `vninvest-core-db:5432`): `python manage.py test market_data.tests.test_provider_budget -v 2` @ `c5253a400` = `Ran 37 tests in 2.136s` ? `OK` ? exit 0. Log: `/tmp/pb0120_b8fix_green2.txt` (VPS).
- Commits: `65c5dda62` (F1-F3+minors), `f65f81267` (db15 guard), `ac56880ce` (test harness fixes), `c5253a400` (intraday assertion contract).
- Push: `origin/feat/provider-budget-0120` (SKIP_PRE_PUSH_GATE=1, L-M07 waiver in commit bodies).
- VPS cleanup: temp DB dropped (`DROP DATABASE IF EXISTS test_provider_budget_0120 WITH (FORCE)`), worktree `/tmp/wt-pb0120-b8fix` removed, temp env/script/log files removed.
