# Gates ? CREDENTIAL-SSOT-0121 (S5a)

- Date: 2026-12-17
- Branch/worktree: `feat/credential-ssot-0121` / `D:\Mujoco Projects\wt\credential-ssot-0121`
- Coordinator: `opencode-go/muse-ember-1.1-free`
- Coder: `opencode-go/iceman-contributor-free` (highest-variant: none-available)
- Plan: `docs/PLAN_CREDENTIAL_SSOT_0121.md` @ `e4462f93c`
- B4 consensus: `docs/evidence/credential-ssot-0121/B4-consensus.md` (2x AGREE)
- Baseline ref (per B4 R2): `origin/dev = 92d3126a5` (merge-base; NOT 38f0e429a)

## Commits (this slice)
- `c585aed50` test(identity_access): CREDENTIAL-SSOT-0121 RED resolver+get_secrets+wiring
- `3d10b3c19` fix(identity_access): CREDENTIAL-SSOT-0121 resolver SSOT + decrypt log + wiring
- `76b2d8026` chore(identity_access): CREDENTIAL-SSOT-0121 fix stale comment (resolver) (docstring-only)

## VPS test env (per ?12.3 / plan ?8.1)
- Image: `vninvest-core-api:cutover` (image id `f3d63644aed6`, 904MB)
- DB temp: `credential_ssot_0121` (created) / `test_credential_ssot_0121` (django test DB)
- FERNET key passed as env for test run (dummy test key; not a real secret)
- VPS worktrees: `/tmp/wt-credential-ssot-0121` (feat branch), `/tmp/wt-origin-dev-92d3126a5` (origin/dev baseline)
- Teardown: `DROP DATABASE IF EXISTS credential_ssot_0121 WITH (FORCE);` + `DROP DATABASE IF EXISTS test_credential_ssot_0121 WITH (FORCE);` done; worktrees removed + pruned; `docker ps --filter name=credential-ssot-0121` => 0 rows.

## Baseline (origin/dev @ 92d3126a5, 12 existing labels only)
Command (VPS, image cutover, DB credential_ssot_0121):
`manage.py test identity_access.tests.test_system_broker_credential identity_access.tests.test_dnse_credential identity_access.tests.test_dnse_credential_integration market_data.tests.test_vnbroker_intraday_dnse_rt market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_vnbroker_daily_history_guard data_ingest.tests.test_tasks data_ingest.tests.test_backfill_tasks data_ingest.tests.test_backfill_integration data_ingest.tests.test_backfill_partial_tick_unlock service_ops.tests.test_broker_config_r1 --noinput`
- Result: `Ran 113 tests in 12.806s` ? `FAILED (failures=6)` ? exit 1
- Pre-existing failures (6, all data_ingest):
  - `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_backfill_daily_prices_consumes_plan_items_with_detailed_counts`
  - `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_applies_intraday_page_size_from_plan_window`
  - `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_consumes_plan_items_and_persists_rows`
  - `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_defaults_to_global_symbol_registry_when_symbols_missing`
  - `data_ingest.tests.test_backfill_tasks.SystemBackfillTaskTests.test_skip_when_data_already_exists`
  - `data_ingest.tests.test_backfill_integration.BackfillSystemIntegrationTest.test_system_backfill_idempotent`

## RED (commit c585aed50, 13 labels incl. new test_broker_credentials)
Same command + `identity_access.tests.test_broker_credentials` label (13 labels). Image/DB same.
- Result (clean RED2 with FERNET key): `Ran 130 tests in 13.216s` ? `FAILED (failures=9, errors=14)` ? exit 1
- Real RED (expected by plan):
  - `identity_access.tests.test_broker_credentials.GetSecretsStateTests.test_get_secrets_decrypt_failed_logs_code_no_ciphertext` ? FAIL `AssertionError: no logs of level ERROR or higher triggered on identity_access.models` (old code swallows decrypt error) ? AC3
  - `market_data.tests.test_vnbroker_intraday_dnse_rt.DnseRealtimeIntradayTests.test_dnse_realtime_uses_system_credentials` ? FAIL (expected purpose `realtime`, old code used `backfill`) ? R4/B4
  - `market_data.tests.test_vnbroker_intraday_dnse_rt.DnseRealtimeIntradayTests.test_dnse_realtime_legacy_fallback_credentials` ? FAIL (same) ? R4/B4
  - 10x `ERROR ModuleNotFoundError: No module named 'identity_access.broker_credentials'` for resolver tests (module not yet created) ?
  - 4x `ERROR ModuleNotFoundError` for wiring tests (DnseRealtimeResolverWiringTests/DnseBackfillResolverWiringTests) ?
- Pre-existing (same as baseline): 6 data_ingest failures listed above.
- Note: first RED attempt missed DNSE_CREDENTIAL_FERNET_KEY env -> 3 extra env errors in SystemBrokerCredentialTests; reran with key (RED2) to isolate.

## GREEN (commit 3d10b3c19, 13 labels)
Same command/labels/env as RED2.
- Result: `Ran 130 tests in 13.171s` ? `FAILED (failures=6, errors=0)` ? exit 1
- Failures: exactly the 6 pre-existing data_ingest failures (same names as baseline). No new failures, no errors.
- Delta vs baseline: +17 tests (14 new in test_broker_credentials + 4 wiring in test_vnbroker_intraday_dnse_rt - 1? = net +17 => 130 vs 113), all passing except pre-existing 6.

## Auxiliary gates
- `manage.py check` (VPS, cutover): exit 0
- `manage.py makemigrations --check --dry-run` (VPS, cutover): exit 0
- `normalize-eol --fix`: ran (files normalized) ? OK
- `python -m py_compile` on changed .py files: exit 0 (local)
- `node packages/web/scripts/check-multi-agent.mjs` (actual path): ran by pre-commit hook ? exit 0 (296 warnings pre-existing in CLAIMS.md; 0 errors)
- `check-experiment-env`: CH?A CH?Y (not invoked explicitly; no docker/local-experiment commands added)

## Grep gates (post-fix)
- `get_system_broker_secrets|get_system_provider_credentials` outside models.py def + tests + broker_credentials.py: NONE (1 stale docstring comment in tasks.py fixed in 76b2d8026) ? PASS
- `logger.*` in broker_credentials.py: only purpose/len/type(exc).__name__ (no secret/ciphertext/str(exc)/exc_info) ? PASS

## R assignments (B4) closure
- R1/R5 (VALID_PURPOSES missing 'realtime'): CLOSED in code by B4 decision ? resolver treats purpose as preference; uses common SystemBrokerCredential key even if purpose not in allowed_purposes; logs WARNING throttled once/session (no secret). Ops follow-up: add `realtime` to row `allowed_purposes` on staging via django shell (metadata only) ? CH?A CH?Y (ops).
- R4 (subq-go): CLOSED ? 2 realtime assertions updated to `('dnse','realtime')` (`test_vnbroker_intraday_dnse_rt.py:99,265`); wiring tests assert resolver called with `('realtime',)`.
- R2 (beam): CLOSED ? `get_secrets()` logs `CREDENTIAL_DECRYPT_FAILED provider=... error_type=...` (ERROR, 1 record) and returns {}; test asserts log record present + no ciphertext/traceback; roundtrip positive test present.
- R3 (beam): CLOSED ? resolver has no cache by design (1 query/call); noted in module docstring and report.
- R5 (beam) / caplog clean / 1 call: CLOSED ? resolver tests assert no sentinel leak on exception path; wiring tests assert called once.
- R7 (subq-go): CLOSED ? rotation-runbook includes quiesce step + partial re-encrypt rollback matrix.
- R9 (subq-go): CLOSED ? rollback = revert code (no migration); no feature flag.
- R1 (subq-go, directive citation): NOTED ? directive not in repo; strategy plan used as in-repo reference (per B4 R1).
- R2 (subq-go, baseline sha): CLOSED ? used origin/dev 92d3126a5.
- R3 (subq-go, labels): CLOSED ? baseline used 12 existing labels; new label is from this slice.
- R8 (subq-go, lessons): NOTED ? L-M05/L-M07/L-T01 not added to plan header but L-M07/L-T01 behaviors followed (waiver reason, numstat/EOL).

## AC status
- AC1 (system priority/per-purpose override/alias/half-override): PASS (tests green)
- AC2 (legacy fallback + WARNING, no secret): PASS
- AC3 (get_secrets decrypt fail logs code, no ciphertext/traceback; empty cipher no error; roundtrip): PASS
- AC4 (wiring realtime/backfill use resolver with correct purpose): PASS (2 realtime assertion updates + 4 wiring tests)
- AC5 (VPS Postgres, no new regression vs baseline): PASS (6 failures identical to baseline; 0 new)
- AC6 (caplog no secret sentinel on all paths incl exception): PASS
- AC7 (rotation runbook): PASS (file created)

## Not run / remaining
- Ops: update staging row `allowed_purposes` to include `realtime` (django shell, metadata only) ? CH?A CH?Y.
- Post-merge deploy/verify (?7 step 7) ? CH?A CH?Y (coordinator).
- `check-experiment-env` not invoked explicitly ? CH?A CH?Y (no docker/local experiment commands added).
- `npm run audit:fat-files` ? script not present in this repo (per B3 note).
