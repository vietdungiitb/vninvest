# HANDOFF — W-D Governance/Gates/SSOT closeout (2026-12-06)

## Scope
- Workstream W-D (P1) from `docs/handoffs/HANDOFF_2026-12-06_PM_EXECUTION_MASTER_PLAN.md` (D-PM-03, Option A narrow). Base `origin/dev@4055fcb5c` in worktree `D:\Mujoco Projects\vninvest-wt-audit-dev`.

## What changed
- `scripts/audit-status-claims.mjs`: TARGETS -> `docs/MASTER_TRACKING_2026Q4.md`; strict fails on missing/unreadable target or unmarked status lines; openClaims() whole-file latest-per-(agent,branch) (trim backticks, branch before ` -> `); open only when latest is in-progress/proposed; later done/released closes. Added `--self-test` (8 checks). Cosmetic count fixed after B8.
- `scripts/pre-push-gate.mjs`: `probePython()` + `classifyPythonProbe()` for admin-ux/envelope-contract/openapi-budget; SKIP `CHUA CHAY: thieu python` only on ENOENT/no exit code/9009/"Python was not found"; real checker errors still FAIL. Added `--self-test`.
- `docs/system-design/_meta/tools/check-system-design.mjs`: migration regex `:146` `/migrations/\d+_[^/]*\.py$/` (Option A narrow; djangoApps `:121` unchanged).
- `docs/system-design/_meta/claims.json` C-003 expected/docQuote 160; regenerated `_meta/inventory.json` + `_meta/freshness-report.md` via `--write`.
- `docs/system-design/01-SYSTEM-OVERVIEW/01.01-tom-tat-dieu-hanh.md`: `:17` 160 migration, `:23` `migrations/\d+_*.py`.
- SSOT: banners in `README.md`, `PROGRESS_DASHBOARD.md`, `docs/ROADMAP_STATUS.md` point to `docs/MASTER_TRACKING_2026Q4.md`; MASTER_TRACKING updated 2026-12-06 @ 4055fcb5c with `## Progress` markers.
- `docs/CLAIMS.md`: removed 1 NUL (line 1116) + fixed malformed backticks rows 2071/2072 + restored 26 control bytes by pattern map (feat/vninvest/viewer/vnbroker/billing/branch/admin/agent-sync/hash parens/flex/fetch_realt). No blanket claim releases.
- Global deploy: backup `C:\Users\vietd\AppData\Local\Temp\opencode\opencode-global-backup-20261206-221733`, `tools/opencode-global/deploy.mjs` SAME, `scripts/verify-global-config.mjs` 0 drift.

## Evidence (ran)
- `node scripts/audit-status-claims.mjs --self-test` PASS (exit 0)
- `node scripts/pre-push-gate.mjs --self-test` PASS (exit 0)
- `node docs/system-design/_meta/tools/check-system-design.mjs --self-test` PASS (exit 0)
- `node docs/system-design/_meta/tools/check-system-design.mjs --check` SACH (exit 0)
- `node scripts/audit-status-claims.mjs --strict` exit 0 (7 open deduped)
- `node packages/web/scripts/check-multi-agent.mjs` PASS
- `node scripts/verify-global-config.mjs` 0 drift
- B3 re-audit: AGREE with reservations (resolved) — `docs/evidence/w-d-20261206/B3_PLAN_AUDIT_VERDICT.md`
- B8 re-audit: AGREE (1 minor cosmetic fixed) — `docs/evidence/w-d-20261206/B8_REAUDIT_VERDICT.md`
- Free-model probe: `docs/evidence/free-model-probe-2026-12-06.md`

## CHƯA CHẠY / blockers (real)
- Full BE `manage.py test` on VPS Postgres temp DB then DROP: **CHƯA CHẠY** (no VPS session/credentials in this session). W-D DoD requires this.
- `scripts/agent-sync.ps1`: **CHƯA CHẠY** (no VPS/remote sync in this session).
- Push/merge/PR: not performed by agent (needs owner/reviewer flow).

## Updated verification (after dep install in worktree)
- `node scripts/pre-push-gate.mjs` full: **36 PASS / 0 SKIP / 0 FAIL**.
- FE: `npm run test:components` (packages/web) **215 files passed, 1391 tests passed**.

## Open items / owner actions
1. Install deps in worktree (or run in prepared env) and rerun full `node scripts/pre-push-gate.mjs`; confirm i18n-strict-selftest/tsc baseline.
2. Run FE full vitest + build; run BE full test on VPS Postgres temp DB then DROP; save outputs to `docs/evidence/baseline-20261206/`.
3. Verify stale claims before appending `released` rows (do not blanket-release). Known deduped open: adminui-w17/w17c/w18, cvd-be-s2-ops, web-s1-intraday-market-cvd, soc-dataops-sse-406-hotfix, codex-wd-gov.
4. Append `docs/CODE_CHANGE_AUDIT_LEDGER.md` entry for W-D and close `codex-wd-gov` claim row as done/released with evidence.
5. Commit on a `feat/` branch, push, PR/review per repo rules. Do not merge with CHƯA CHẠY unresolved without owner waiver.

## Risks
- CLAIMS control-byte restore used pattern mapping (mechanical, reviewed by zero-control-byte scan) not a byte-for-byte copy from D-PM-03 source outside worktree.
- `docs/architecture/tools/measure_repo.py:76` still counts `migrations/0*.py` (out of scope, known).
- check-system-design python-stub handling still out of scope.
