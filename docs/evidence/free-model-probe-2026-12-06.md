# Free Model Probe — 2026-12-06 (vninvest W-D coordination)

- Date: 2026-12-06
- Coordinator model (excluded from worker/auditor pool): `opencode-go/iceman-contributor-free`
- Method: `tools.opencode.models({type:"chat",limit:100})` + real `subagent` probes (`explore`, prompt `PROBE-OK <model-id>`, no tools). Skill: `free-model-probe`.
- Worktree context: `D:\Mujoco Projects\vninvest-wt-audit-dev` @ `4055fcb5c` (origin/dev).

## API counts
- Total chat models (API): 37 across 2 providers (`opencode-go`, `opencode`). `next=null`.
- Free (all cost fields 0): 15 models.

## Probe results (this run)

| Model | Verdict | Evidence | Session |
|---|---|---|---|
| opencode-go/subq-savant-1.4-free | OK | `PROBE-OK opencode-go/subq-savant-1.4-free` | ses_db44690d8 |
| opencode/subq-savant-1.4-free | OK | `PROBE-OK opencode/subq-savant-1.4-free` | ses_db44690cf |
| opencode/seaglass-alpha-free | OK | `PROBE-OK` (missing model-id suffix) | ses_db44690da |
| opencode/deepseek-v4.1-flash-free | LIMITED/UNAVAILABLE (harness) | `Free usage limit reached...` | ses_db44690c2 |
| opencode/mimo-v2.6-flash-free | LIMITED/UNAVAILABLE (harness) | `Free usage limit reached...` | ses_db44690bb |
| opencode/flint-40b-free | LIMITED/UNAVAILABLE (harness) | `Free usage limit reached...` | ses_db44690b6 |

## Not probed / excluded
- `opencode-go/beam-contributor` — EXCLUDED (user-marked rate-limited/drop for this session).
- `opencode-go/iceman-contributor-free` — EXCLUDED (coordinator).
- `opencode/iceman-free` — EXCLUDED (same family as coordinator; not probed).
- `opencode/tinsel-alpha-free` — NOT PROBED (snapshot 2026-12-05: country-blocked).
- `opencode/tidepool-alpha-free`, `opencode/hy4-flash-free`, `opencode/nemotron-3.5-lightning-free` — NOT PROBED (snapshot marked dropped/banned in another project; not user-requested here).
- `opencode/big-pickle`, `opencode/nemotron-3.5-super-vl-free`, `opencode/deepseek-v4.1-flash-free` etc. — NOT PROBED / harness limit observed.

## Final rotation pool (worker/auditor, different from coordinator) — this run
1. `opencode-go/subq-savant-1.4-free` (OK)
2. `opencode/seaglass-alpha-free` (OK)
3. `opencode/subq-savant-1.4-free` (OK, same model different provider)

## Contradictions / notes
- Snapshot `C:\Users\vietd\.config\opencode\skills\free-model-probe\references\model-catalog.md` (2026-12-05) said coordinator observed `opencode/seaglass-alpha-free`; actual coordinator this session is `opencode-go/iceman-contributor-free`.
- Snapshot total was 36; live API total is 37.
- Harness returned `Free usage limit reached` for several `opencode/*` models during probe; this is a harness/provider limit signal, not a model-quality verdict. Re-probe before next dispatch.
- User instruction this session: exclude beam; prefer seaglass/subq.

## Risk / limits
- Only 3 models PROBE-OK this run; pool is thin. If one rate-limits, fallback is limited.
- No evidence written to ledger (coordination-only probe). No code changed.
- Previous W-D B2v2 subagent (ses_db447ef6dffe9GP5qSWxwxUBex) dispatched before restart: outcome unconfirmed.
