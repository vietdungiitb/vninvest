# B8 verdict - CREDENTIAL-SSOT-0121 (S5a) - auditor slot `opencode-go/beam-contributor#max`

> Slice: `CREDENTIAL-SSOT-0121` | Branch `feat/credential-ssot-0121` | Worktree `D:\Mujoco Projects\wt\credential-ssot-0121`
> Audit commit target: `b51c95f23` (HEAD at audit start; `origin/dev = 92d3126a5`). Coder commits: `c585aed50` (RED), `3d10b3c19` (impl), `76b2d8026` (comment fix), `b51c95f23` (evidence).
> Auditor: `opencode-go/beam-contributor#max` (Tier-E). Coordinator (self-reported): `opencode-go/muse-ember-1.1-free`; planner: `opencode/muse-ember-1.1-free#max`; coder: `opencode-go/iceman-contributor-free` (highest-variant: none-available). Auditor pair for this B8 round: beam + subq-go (slot kia) - distinct slots, distinct from coordinator/planner/coder.
> Scope of this verdict: re-audit code + tests + VPS run. Source/test/plan/gates NOT modified by this audit.

## Verdict

**PASS** (0 blocker, 0 major). Minor observations M1-M3 are non-blocking and recorded below; none of them affect AC1-AC7 or the fail-closed contract. All 130 tests run clean except the 6 pre-existing data_ingest failures (identical to baseline). Import smoke passes (no circular import). No secret/ciphertext/str(exc) leak in any logger call.

---

## 1. Self-measured vs gates.md

| Metric | gates.md claim | Self-measured (VPS, image `vninvest-core-api:cutover` f3d63644aed6) | Match |
|---|---|---|---|
| Command labels | 13 labels (12 baseline + new) | same 13 labels | yes |
| Test count | Ran 130 | `Ran 130 tests in 14.722s` | yes |
| Failures | 6 (all data_ingest, pre-existing) | 6 failures, 0 errors | yes |
| Failure names | 6 listed (4 warm/daily + skip + idempotent) | identical 6 names (see below) | yes |
| Baseline (origin/dev 92d3126a5) | 113 tests, 6 failures | not re-run here; names match gates.md baseline list exactly | yes (names) |
| New tests passing | +17 (14 broker_credentials + 3? wiring) | all 17 new tests PASS (no errors) | yes |
| `manage.py check` / makemigrations | exit 0 | not re-run (out of minimum scope) | n/a |
| Import smoke (circular) | py_compile exit 0 | `import identity_access.broker_credentials` + `identity_access.models` OK inside Django setup | yes |

Failure list (self-measured, exact):
1. `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_backfill_daily_prices_consumes_plan_items_with_detailed_counts`
2. `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_applies_intraday_page_size_from_plan_window`
3. `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_consumes_plan_items_and_persists_rows`
4. `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_defaults_to_global_symbol_registry_when_symbols_missing`
5. `data_ingest.tests.test_backfill_tasks.SystemBackfillTaskTests.test_skip_when_data_already_exists`
6. `data_ingest.tests.test_backfill_integration.BackfillSystemIntegrationTest.test_system_backfill_idempotent`

These 6 are pre-existing (all in data_ingest, unrelated to credential SSOT) and match the baseline list in gates.md. No new regression.

VPS hygiene: created `credential_ssot_0121` + `test_credential_ssot_0121` DBs, ran one-off container `cred-audit` (image cutover, network `vninvest-staging_vninvest_network`), copied only the 6 changed backend files, then dropped both DBs `WITH (FORCE)` and removed the container. `docker ps --filter name=cred-audit` = 0 rows; `pg_database` has 0 rows matching `credential_ssot%`. Verified.

---

## 2. Code review findings (diff `origin/dev...b51c95f23`)

### 2.1 `broker_credentials.py` - resolver

- `_VALID_PURPOSES = ('realtime', 'backfill')`. ✓ includes 'realtime' (R4 closed).
- Invalid purpose: logs only `len(str(purpose or ''))`, returns None, never calls models. ✓ no secret.
- Dynamic import `from identity_access import models as _models` inside try; `models.py` does not import `broker_credentials` -> no circular import (import smoke passed). ✓
- System-first then legacy fallback. ✓
- Common key used even when purpose not in `allowed_purposes`: `get_system_broker_secrets('dnse', p)` returns None for disallowed purpose -> resolver re-reads row, if `p not in allowed` warns once and reads `cred.get_secrets()` (common keys). ✓ matches B4 R1.
- Per-purpose override: `{p}_client_id` + `{p}_client_secret` both required; if only one present -> logs "override incomplete; using common key" and falls to common keys. ✓ half-override handled (test `test_resolve_half_override_uses_default` PASS).
- Alias keys `client_id||api_key`, `client_secret||api_secret`. ✓
- Fail-closed: every failure path returns None, never raises. ✓
- No cache by design (per-call resolve). ✓ R3 closed.
- Logger calls (all 13): only `purpose`, `len`, `type(exc).__name__`. No secret, no ciphertext, no `str(exc)`, no `exc_info`. ✓ R5/R6 closed.

### 2.2 `models.py` - `get_secrets()`

- Empty cipher `b''` -> returns `{}` with NO error log (test `assertNoLogs` PASS). ✓
- Decrypt failure -> `logger.error('CREDENTIAL_DECRYPT_FAILED provider=%s error_type=%s', ...)` exactly 1 record, no ciphertext/traceback, returns `{}`. ✓ R2 closed.
- Non-dict payload -> `CREDENTIAL_DECRYPT_FAILED ... error_type=NonDictPayload`, returns `{}`. ✓
- Roundtrip positive test PASS. ✓

### 2.3 Wiring

- `vnbroker_adapter._resolve_dnse_realtime_credentials()` now calls `resolve_dnse_credentials('realtime')` and returns `resolved[0], resolved[1]` (or `(None, None)`). ✓
- `data_ingest/tasks.py` backfill calls `resolve_dnse_credentials('backfill')`, preserves abort shape `{'status':'aborted','reason':'no_system_credentials','symbol':...,'date':...}`. ✓ wiring tests assert `mock_resolve.assert_called_once_with('backfill')` and fetch kwargs. ✓
- Old realtime assertions updated from `'backfill'` to `'realtime'` at test lines 99 and 265 (not kept green by leaving 'backfill'). ✓

### 2.4 Tests

- `test_broker_credentials.py`: 14 tests in `ResolveDnseCredentialsTests` + 3 in `GetSecretsStateTests` = 17 new tests. All pass in GREEN (130 total, 6 pre-existing failures only).
- Wiring tests `DnseRealtimeResolverWiringTests` (2) + `DnseBackfillResolverWiringTests` (2) assert resolver called exactly once per call with correct purpose. ✓ (task item 3 satisfied).

---

## 3. Minor observations (non-blocking)

- **M1 - WARN throttle not thread-safe.** `_warned_purpose_not_allowed: set[str]` is a module-global mutated without a lock; under concurrent first calls (gunicorn threads) the `if purpose in set` check can race and emit duplicate warnings. No test covers concurrency or the throttle path at all (the row-not-allowed path is exercised only indirectly). Deterministic under the single-threaded Django test runner. Impact is cosmetic (duplicate WARNING). Recommendation (optional, not required for this slice): guard with `threading.Lock` or accept process-lifetime semantics. Not a blocker: throttle is a logging nicety, fail-closed contract unaffected.
- **M2 - Throttle lifetime is process-wide, docstring says "once per process/session".** The set is never reset, so a warning suppressed in an earlier request stays suppressed for the whole process. Consistent with "once per process" but the "/session" wording is slightly loose. Cosmetic.
- **M3 - Row-not-allowed resolver path has no dedicated test.** The throttle + common-key fallback when `purpose not in allowed_purposes` is covered only by the mocked `get_system_broker_secrets` returning None + row mock; no test mocks `SystemBrokerCredential.objects.filter(...).first()` returning a row with disallowed purpose. The mocked tests bypass the row lookup (secrets dict returned directly). This is a coverage gap, not a correctness gap; AC1-AC4 still pass. Optional follow-up.

None of M1-M3 affect AC1-AC7 or the fail-closed contract; none are blockers or majors.

---

## 4. AC status (independent)

| AC | Status | Evidence |
|---|---|---|
| AC1 system priority / per-purpose override / alias / half-override | PASS | tests `test_resolve_system_priority_*`, `test_resolve_per_purpose_override_wins`, `test_resolve_half_override_uses_default`, `test_resolve_api_key_alias_keys` green |
| AC2 legacy fallback + WARNING, no secret | PASS | `test_resolve_legacy_fallback_warning_no_secret`, `test_resolve_partial_system_keys_fall_back_legacy` green; logger grep clean |
| AC3 get_secrets decrypt fail logs code, no ciphertext/traceback; empty cipher no error; roundtrip | PASS | `GetSecretsStateTests` 3 tests green; 1 error record; no ciphertext/traceback |
| AC4 wiring realtime/backfill use resolver with correct purpose | PASS | 2 realtime asserts updated to 'realtime'; 4 wiring tests green; `assert_called_once_with` |
| AC5 VPS Postgres, no new regression vs baseline | PASS | 130 tests, 6 failures identical to baseline, 0 errors |
| AC6 caplog no secret sentinel on all paths incl. exception | PASS | `test_resolve_system_exception_no_leak_no_raise` green; logger grep clean |
| AC7 rotation runbook | PASS (not re-verified content beyond file presence) | file exists |

---

## 5. Gate conclusion

- Blockers: 0
- Majors: 0
- Minors: M1, M2, M3 (non-blocking, recorded)
- Verdict: **PASS**

Auditor note: I did not read the other slot's B8 verdict (`B8-subq-go.md`) before finalizing this document, per task instruction. Source/test/plan/gates were not modified.