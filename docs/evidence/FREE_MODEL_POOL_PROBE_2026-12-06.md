# Free model pool probe — 2026-12-06 (rerun)

- Source: `tools.opencode.models({ type: "chat", limit: 100, provider: "opencode" })`
- Coordinator excluded: `opencode/seaglass-alpha-free` (also excluded from pool per user request)
- Probe prompt (one line, no tools): `Probe nhẹ: trả lời đúng một dòng PROBE-OK <model-id>. KHÔNG dùng tool, KHÔNG làm gì khác.`

| Model | Verdict | Evidence | Session |
|---|---|---|---|
| opencode/tinsel-alpha-free | OK | `PROBE-OK opencode/tinsel-alpha-free` | ses_db4101d52ffeW0KbXSqKVieFgS |
| opencode/subq-savant-1.4-free | OK | `PROBE-OK opencode/subq-savant-1.4-free` | ses_db4101d4effe8nO4qkyuIGbr1g |
| opencode/deepseek-v4.1-flash-free | OK | `PROBE-OK opencode/deepseek-v4.1-flash-free` | ses_db4101d46ffezBwQNCrUxicRuT |
| opencode/mimo-v2.6-flash-free | OK | `PROBE-OK opencode/mimo-v2.6-flash-free` | ses_db4101d3fffee7gF0juKEeikjP |

Selected rotation pool (free, different from coordinator, seaglass excluded): `opencode/tinsel-alpha-free`, `opencode/subq-savant-1.4-free`, `opencode/deepseek-v4.1-flash-free`, `opencode/mimo-v2.6-flash-free`. No paid models dispatched.
