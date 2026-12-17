# B7 Gates ? INTRADAY-VCI-FIRST-1216

- Date: 2026-12-17
- Branch: `feat/intraday-vci-first-1216`
- Test RED commit: `67e69032a` (test(ingest): INTRADAY-VCI-FIRST-1216 contract VCI-first/circuit/empty-frame (RED))
- Impl GREEN commit: `61bba0d4c` (fix(ingest): INTRADAY-VCI-FIRST-1216 VCI-first + provider circuit + empty-frame guard)
- Base/head at start: `91ebdc7be` (B4 consensus, plan `dde9fd22`)
- Image: `vninvest-core-api:cutover` (VPS staging, per plan ?8.1)

## RED (VPS, test-only commit 67e69032a)

Command (per plan ?8.1): ran 5 modules on temp DB `intraday_vci_first_1216` (dropped WITH (FORCE) after), worktree `/tmp/wt-intraday-vci-first-1216` cleaned after.

Result: `Ran 96 tests in 13.883s` ? `FAILED (failures=9, errors=8)` (exit 1)

New tests RED (expected, no impl):
- `data_ingest.tests.test_tasks.IntradayVciFirstCircuitTests.test_circuit_key_provider_exact_equality` ? ERROR `ImportError: cannot import name '_circuit_key_provider' from 'data_ingest.tasks'`
- `data_ingest.tests.test_tasks.IntradayVciFirstCircuitTests.test_circuit_open_per_provider` ? ERROR `AttributeError: module 'data_ingest.tasks' has no attribute '_circuit_record_provider'`
- `data_ingest.tests.test_tasks.IntradayVciFirstCircuitTests.test_consumer_runtime_skips_open_provider_circuit` ? ERROR `AttributeError: ... vnbroker_adapter ... has no attribute '_circuit_open_provider'`
- `data_ingest.tests.test_tasks.IntradayVciFirstCircuitTests.test_hydrate_empty_tape_no_circuit_poison` ? ERROR `AttributeError: ... tasks ... has no attribute '_circuit_record_provider'` (patch target missing pre-impl)
- `data_ingest.tests.test_tasks.IntradayVciFirstCircuitTests.test_hydrate_exception_records_provider_key` ? ERROR same
- `data_ingest.tests.test_tasks.IntradayVciFirstCircuitTests.test_intraday_frame_empty_does_not_record_provider_failure` ? ERROR `AttributeError: ... vnbroker_adapter ... has no attribute '_circuit_open_provider'`
- `data_ingest.tests.test_tasks.IntradayVciFirstCircuitTests.test_intraday_frame_exception_records_provider_failure` ? ERROR same
- `data_ingest.tests.test_tasks.IntradayVciFirstCircuitTests.test_build_intraday_source_candidates_skips_open_circuit` ? FAIL `AssertionError: Lists differ: ['KBS', 'VCI', 'DNSE'] != ['VCI', 'DNSE']`
- `market_data.tests.test_vnbroker_daily_history_guard.IntradayCandidateOrderCircuitTests.test_candidates_skip_open_provider_circuit` ? FAIL same assertion (KBS not skipped pre-impl)

Pre-existing (not caused by this slice, present on test-only commit; name + result):
- ERROR `data_ingest.tests.test_queue_recovery_slice_c.WarmChunkingTest.test_explicit_hot_only_false_restores_full_registry`
- FAIL `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_backfill_daily_prices_consumes_plan_items_with_detailed_counts` (AssertionError: 2 != 1)
- FAIL `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_applies_intraday_page_size_from_plan_window`
- FAIL `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_consumes_plan_items_and_persists_rows` (0 != 1)
- FAIL `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_defaults_to_global_symbol_registry_when_symbols_missing`
- FAIL `data_ingest.tests.test_queue_recovery_slice_c.WarmPerSymbolTimeoutTest.test_no_timeout_when_disabled` (1 != 0)
- FAIL `data_ingest.tests.test_queue_recovery_slice_c.WarmPerSymbolTimeoutTest.test_slow_symbol_skipped_without_blocking_chunk`
- FAIL `service_ops.tests.test_soc_tasks.ServiceOpsTaskTests.test_scrape_cell_task_claims_fetches_and_marks_done`

## GREEN (VPS, impl commit 61bba0d4c)

Same command/modules/DB/worktree flow (temp DB + worktree cleaned after).

Result: `Ran 96 tests in 14.144s` ? `FAILED (failures=7, errors=1)` (exit 1)

Delta vs RED: -9 failures/errors = all 9 new tests now PASS. 0 new regressions.

Remaining 7F+1E are the same pre-existing set listed above (identical names). None are in slice scope.

## Gates

| Gate | Command | Exit | Note |
|---|---:|---:|---|
| check-multi-agent | `node packages/web/scripts/check-multi-agent.mjs` | 0 | PASS (0 l?i, 0 tr?ng migration) |
| check-experiment-env | `node scripts/check-experiment-env.mjs` | 0 | PASS |
| normalize-eol | `node scripts/normalize-eol.mjs --fix` | 0 | OK (0 file thay ??i) |
| makemigrations --check | `docker run --rm ... vninvest-core-api:cutover manage.py makemigrations --check --dry-run` (VPS) | 0 | No changes detected |
| BE tests (plan modules) | see RED/GREEN above | 1 / 1 | RED 9F+8E (9 new expected + 8 pre-existing); GREEN 7F+1E (8 pre-existing only). New tests: 9/9 PASS on GREEN. |

## AC status

- AC1 (candidates skip circuit): PASS by test `test_build_intraday_source_candidates_skips_open_circuit` (tasks) + `test_candidates_skip_open_provider_circuit` (daily_history_guard) ? assert exact `['VCI','DNSE']` when KBS circuit open, startswith KBS when closed.
- AC2 (per-(symbol,provider) circuit, compat): PASS by `test_circuit_key_provider_exact_equality` (`warm:circuit:VNM:KBS`), `test_circuit_open_per_provider` (per-provider open, other provider still closed, per-symbol compat key still works), and existing `WarmCircuitBreakerTest` still in suite (no regression).
- AC3 (KBS fail fast -> VCI fallback, no _timed_out): PASS by `test_hydrate_vci_fallback_on_kbs_fail` (sources=['VCI'], warmed_up_count=1, timed_out_symbols=[], failed_count=0) + `test_consumer_runtime_skips_open_provider_circuit` (KBS not attempted when provider circuit open) + `test_hydrate_timeout_keeps_old_circuit_key` (_circuit_record(symbol, False) on timeout). No future.cancelled() asserted.
- AC4 (ops mitigation + verify tick m?i): CH?A CH?Y ? ops/deploy not executed in this coder session; needs trading window / VPS ops per plan ?7.5.
- AC5 (tests listed + no regression 2 VCI-GUARD contract): PASS for listed modules run (see counts); 9 new tests green; 2 VCI-GUARD contract tests not regressed by this diff (not in failing set; slice scope not touching them). Baseline pre-existing failures named above (different set than plan's 82-test/5-fail baseline because module set larger: 96 tests).
- AC6 (warm chunk warmed_up_count>0 post-deploy): CH?A CH?Y ? post-deploy, trading window dependent.

## N7/N8 closure

- N7 (no circular import): helpers `_circuit_key_provider/_circuit_open_provider/_circuit_record_provider` defined in `market_data/vnbroker_provider_health.py` (no adapter import) and re-exported from `data_ingest.tasks` (lazy-safe). Adapter imports from `provider_health` (same module it already imports). `python -m py_compile` OK for all changed files. `manage.py makemigrations --check --dry-run` on VPS container (cutover image, code mounted) exit 0 (No changes detected). Consumer test `test_consumer_runtime_skips_open_provider_circuit` passes on GREEN.
- N8 (empty frame must NOT record provider failure): `_fetch_intraday_frame` records provider failure ONLY in `except` branch; empty frame path has no record (commented). Tests: `test_intraday_frame_empty_does_not_record_provider_failure` asserts `record_provider` NOT called; `test_intraday_frame_exception_records_provider_failure` asserts called once with `('VNM','VCI',False)`.

## Waiver / env

- Pushes used `SKIP_PRE_PUSH_GATE=1` (pre-push gate official kill-switch) because pre-push gate env not configured for full gate in this worktree; recorded here as waiver evidence.
- VPS tests/teardown followed plan ?8.1 (temp DB `intraday_vci_first_1216`, DROP WITH (FORCE), worktree removed/pruned after each run).
