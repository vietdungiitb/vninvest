# Free pool probe lần 2 — 2026-12-18 (sau khi đổi account)

- **Coordinator:** `opencode-go/muse-ember-1.1-free`
- **Live API:** 36 chat models, **13 free** (`opencode-go`: 3, `opencode`: 10) — Owner nói 14: **contradiction**, API chỉ trả 13 (có thể đếm cả coordinator).
- **Không probe đợt này:** `opencode/muse-ember-1.1-free` (family coordinator), `opencode-go/iceman-contributor-free` + `opencode/subq-savant-1.4-free` (2 auditor B8 S4 đang chạy — concurrency/slot=1; verdict B8 sẽ là bằng chứng sống).

| Model | Verdict | Evidence |
|---|---|---|
| `opencode-go/subq-savant-1.4-free` | OK | `PROBE-OK opencode-go/subq-savant-1.4-free` (ses_d7703c668ffeePJrQl81Z8uVhd) |
| `opencode-go/beam-contributor` | OK | `PROBE-OK opencode-go/beam-contributor` (ses_d7703c660ffeRTMUve7uJNLdZz) |
| `opencode/deepseek-v4.1-flash-free` | OK (hồi quota sau account mới; đợt trước chết giữa B8 S6) | `PROBE-OK opencode/deepseek-v4.1-flash-free` (ses_d7703c620ffekfsBNKBybKZqiy) |
| `opencode/hy4-flash-free` | OK | `PROBE-OK opencode/hy4-flash-free` (ses_d7703c5c9ffeBsGCdrGSOimt87) |
| `opencode/iceman-free` | OK | `PROBE-OK opencode/iceman-free` (ses_d7703c5c1ffeVgneo6wdO1s122) |
| `opencode/nemotron-3.5-super-vl-free` | OK | `PROBE-OK opencode/nemotron-3.5-super-vl-free` (ses_d7703c5b7ffeB9rpq28d9LbssS) |
| `opencode/mimo-v2.6-flash-free` | OK — nay trả ĐÚNG id (đợt 1 trả sai `mimo-v2.6-pro-free` → non-compliant) | `PROBE-OK opencode/mimo-v2.6-flash-free` (ses_d7703c572ffeUuCR6ssdzo4Bdo) |
| `opencode/big-pickle` | OK | `PROBE-OK opencode/big-pickle` (ses_d7703c563ffeGCIo7ChlLSV2VO) |
| `opencode/nemotron-3.5-lightning-free` | OK (probe sống) — vẫn NGOÀI rotation theo lệnh Owner trước đó (bỏ giai đoạn này) | `PROBE-OK opencode/nemotron-3.5-lightning-free` (ses_d7703c56affe20vgzshQyYtvMB) |
| `opencode/flint-v1.1-free` | UNAVAILABLE (lặp lại: upstream 400 token count 265870 > context 262144) — cửa sổ hiệu dụng nhỏ hơn 262k model công bố (harness xin completion 232624 + input ~33k là vượt trần) | ses_d7703c618ffeKxalBj7jqBRgUN |

## Rotation pool sau probe 2 (khác coordinator)

1. `opencode-go/subq-savant-1.4-free#max` (beta)
2. `opencode/subq-savant-1.4-free#max` (beta) — B8 đang chạy, chờ verdict làm bằng chứng
3. `opencode-go/beam-contributor#max`
4. `opencode-go/iceman-contributor-free` (none-available) — B8 đang chạy
5. `opencode/iceman-free` (none-available)
6. `opencode/deepseek-v4.1-flash-free#max`
7. `opencode/hy4-flash-free#high`
8. `opencode/nemotron-3.5-super-vl-free#xhigh`
9. `opencode/mimo-v2.6-flash-free` (none-available) — trở lại eligible sau probe compliant
10. `opencode/big-pickle` (none-available)

Ngoài pool: `flint-v1.1-free` (unavailable), `nemotron-3.5-lightning-free` (Owner loại giai đoạn này dù probe OK), họ `muse-ember-*` (coordinator).

## Contradictions vs probe lần 1

| Mục | Lần 1 (trước đổi account) | Lần 2 (account mới) |
|---|---|---|
| `deepseek-v4.1-flash-free` | OK đầu phiên, chết quota giữa B8 S6 | OK — quota hồi |
| `mimo-v2.6-flash-free` | NON-COMPLIANT (trả sai id) | OK compliant |
| `flint-v1.1-free` | UNAVAILABLE token/context | UNAVAILABLE y hệt — lỗi phía model/harness, không phải quota |
| Tổng free | 13 | 13 (Owner ước tính 14) |
