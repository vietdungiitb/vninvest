# W-D Coordinator Binding Decisions (post-B3)

- Date: 2026-12-06
- Coordinator: `opencode-go/iceman-contributor-free`
- Worktree: `D:\Mujoco Projects\vninvest-wt-audit-dev` @ `4055fcb5c`

## Binding decisions
- Option A narrow only for migration drift: change `check-system-design.mjs:146` regex to `\d+_*.py`, run `--write`, update `claims.json` C-003 expected/docQuote to 160, update `01.01-tom-tat-dieu-hanh.md :17/:23` only. No djangoApps :121. No other system-design sweep.
- `TARGETS` moves to `["docs/MASTER_TRACKING_2026Q4.md"]` (D-PM-03). AGENTS.md not gated by this script after change.
- `--strict` fails on missing/unreadable target OR unmarked status lines. It MUST NOT fail merely because any `in-progress` exists globally. Open-claims reported with latest-per-(agent,branch) whole-file semantics (later done/released closes).
- W-D DoD: 0 open stale after verified releases (not 0 open globally). No blanket release of 10 open claims.
- CLAIMS.md exception bounded: only 27 control bytes (lines 230-1634 incl NUL 1116) + malformed rows 2071/2072 restored to intended text; per-line before/after evidence required. Grant: D-PM-03 outside worktree.
- Test strategy: `--self-test` (house precedent), not `node:test`.
- pre-push-gate only gets python-stub probe (`Python was not found` / ENOENT / exit 9009 => SKIP "CHƯA CHẠY: thiếu python"; real checker error => FAIL). check-system-design python-stub OUT of scope.
- SSOT: banners in README/PROGRESS_DASHBOARD/docs/ROADMAP_STATUS -> MASTER_TRACKING; MASTER_TRACKING updated 2026-12-06 and contains meaningful `## Progress` with markers; no stale "2026-10-22 @ 91bad0440" as current status.
- No dangling Entry 652 / Entry 655(price) / absent HANDOFF_2026-12-06_OPENAPI_CVD_WHALE_REALTIME_PERF.md links. Entry 654 only where real.
- Global deploy: backup ~/.opencode, deploy, verify (0 DRIFT), evidence in `docs/evidence/baseline-20261206/global-deploy/`.

## Subagent pool (PROBE-OK this run)
- `opencode-go/subq-savant-1.4-free` (OK)
- `opencode/seaglass-alpha-free` (OK)
- `opencode/subq-savant-1.4-free` (OK)
Excluded: coordinator `opencode-go/iceman-contributor-free`, beam (user drop), iceman-free (same family). Other opencode/* hit harness "Free usage limit reached" during probe.