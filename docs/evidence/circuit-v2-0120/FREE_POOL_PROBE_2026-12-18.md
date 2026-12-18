# Free pool probe — 2026-12-18 (sau refresh ~8h)

- **Coordinator:** `opencode-go/muse-ember-1.1-free`
- **Nguồn sự thật:** live `tools.opencode.models` (type chat, paging offset) + probe thật 1 dòng từng model trong phiên này.
- **Tổng chat models:** 36 — **free:** 13 (`opencode-go`: 3, `opencode`: 10). Free = mọi tier cost input/output/cache.read/cache.write = 0.

## Probe table (phiên probe 2026-12-18)

| Model | Verdict | Evidence | Session |
|---|---|---|---|
| `opencode-go/subq-savant-1.4-free` | CHƯA PROBE (coder S2 đang chạy trên slot) | concurrency/slot=1 — kết quả dispatch thật của coder sẽ là bằng chứng sống | `ses_d7996206bffe27WZEeMp3JPFYS` |
| `opencode-go/beam-contributor` | OK | `PROBE-OK opencode-go/beam-contributor` | `ses_d79544360ffe33FZGQ9XedsE3B` |
| `opencode-go/iceman-contributor-free` | OK | `PROBE-OK opencode-go/iceman-contributor-free` | `ses_d79544366ffejCbg1d5peoUzil` |
| `opencode/subq-savant-1.4-free` | OK | `PROBE-OK opencode/subq-savant-1.4-free` | `ses_d7954437bffez0UtTsuCH9kFHx` |
| `opencode/iceman-free` | OK (quota đã reset sau refresh; trước đó "Free usage limit reached") | `PROBE-OK opencode/iceman-free` | `ses_d7954436effeXgUVfejnhR1SRe` |
| `opencode/deepseek-v4.1-flash-free` | OK | `PROBE-OK opencode/deepseek-v4.1-flash-free` | `ses_d79544357ffeU4o86S992JyByY` |
| `opencode/hy4-flash-free` | OK | `PROBE-OK opencode/hy4-flash-free` | `ses_d795442ffffe3nYXCO2rUBOoQt` |
| `opencode/nemotron-3.5-super-vl-free` | OK | `PROBE-OK opencode/nemotron-3.5-super-vl-free` | `ses_d795442bfffenEtrAgqrIKvHO1` |
| `opencode/big-pickle` | OK | `PROBE-OK opencode/big-pickle` | `ses_d795442a2ffevcCvwXp6cd0K48` |
| `opencode/mimo-v2.6-flash-free` | NON-COMPLIANT (probe sống nhưng trả sai id) | `PROBE-OK opencode/mimo-v2.6-pro-free` (khác id được probe) | `ses_d795442adffedCJvmdgx2Q9Ndz` |
| `opencode/flint-v1.1-free` | UNAVAILABLE | upstream 400 token count (266004) vượt context 262144 | `ses_d79544308ffehYjtLAulHjFpWv` |
| `opencode/muse-ember-1.1-free` | LOẠI (family coordinator) | — | — |
| `opencode/nemotron-3.5-lightning-free` | LOẠI khỏi pool giai đoạn này theo lệnh Owner 2026-12-18 | không probe | — |

## Rotation pool đã verify (worker/auditor, khác coordinator)

Thứ tự theo lệnh Owner giai đoạn này (2 subq, beam, 2 iceman trước), variant cao nhất theo live API:

1. `opencode-go/subq-savant-1.4-free#max` (beta) — đang chạy coder S2, chờ verdict dispatch thật
2. `opencode/subq-savant-1.4-free#max` (beta) — probe OK
3. `opencode-go/beam-contributor#max` — probe OK (lưu ý: planner của S2, bị loại ở ghế auditor S2)
4. `opencode-go/iceman-contributor-free` (highest-variant: none-available) — probe OK
5. `opencode/iceman-free` (highest-variant: none-available) — probe OK sau refresh

Extended (đã verify, dùng khi pool trên bận/hết quota):

6. `opencode/deepseek-v4.1-flash-free#max` — probe OK
7. `opencode/hy4-flash-free#high` — probe OK
8. `opencode/nemotron-3.5-super-vl-free#xhigh` — probe OK
9. `opencode/big-pickle` (highest-variant: none-available) — probe OK

Ngoài pool: `mimo-v2.6-flash-free` (non-compliant output), `flint-v1.1-free` (unavailable), `nemotron-3.5-lightning-free` (Owner loại giai đoạn này), mọi `muse-ember-*` (coordinator family).

## Contradictions vs snapshot cũ

| Snapshot | Thực tế live | Impact |
|---|---|---|
| Skill §8 queue 2026-12-10 coi `iceman-free` strike/quota | Probe OK 2026-12-18 sau refresh 8h | iceman@opencode dùng lại được, strike reset |
| `mimo-v2.6-flash-free` trong queue cũ | Trả sai id `mimo-v2.6-pro-free` | Giữ ngoài rotation chặt đến khi probe compliant |
| `flint-v1.1-free` từng OK | Upstream lỗi token/context | Loại khỏi pool phiên này |

## Ghi chú vận hành

- Probe OK chỉ chứng minh model sống ở thời điểm probe; LIMITED trên dispatch thật vẫn tính strike +1 và chuyển cuối queue theo luật round-robin.
- `subq@opencode-go` chưa có probe 1-dòng phiên này (đang chạy coder) — dispatch thật thành công sẽ thay thế probe theo ngoại lệ §8.
- Reproduction: `tools.opencode.models({type:"chat",limit:100})` paging theo `next`; probe = 1 subagent explore/model, prompt đúng 1 dòng PROBE-OK.
