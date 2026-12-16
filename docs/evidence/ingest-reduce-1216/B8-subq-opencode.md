# B8 RE-AUDIT (độc lập) — INGEST-REDUCE-1216

> **Quy tắc độc lập (Owner chốt 16/12/2026):** độc lập tính theo **provider/slot**, không cần khác family. Auditor này chạy ở slot `opencode/subq-savant-1.4-free` nên được tính là auditor độc lập với slot `opencode-go/subq-savant-1.4-free` dù cùng family.
> **Độc lập thực tế:** tôi KHÔNG đọc verdict B8 của slot kia trước khi chốt verdict này (chỉ biết tên file `B8-subq.md` khi kiểm tra tránh trùng tên).
> Date: 2026-12-16 (ICT) · Worktree: `D:\Mujoco Projects\wt\ingest-reduce-1216` · Branch: `feat/ingest-reduce-1216`
> Gốc audit code: `ce8a51921` (HEAD worktree = `e6f0b35b4` do commit B8 của slot kia; code nguồn không đổi giữa 2 commit)
> Identity: coordinator=`opencode-go/muse-ember-1.1-free` · planner=`opencode-go/beam-contributor#max` · coder=`opencode/big-pickle` · coder-evidence=`opencode-go/iceman-contributor-free` · auditor1=`opencode-go/subq-savant-1.4-free#max` · auditor2 (này)=`opencode/subq-savant-1.4-free#max`

## Verdict B8: AGREE + reservation

- **R1 (bắt buộc theo plan):** AC4/AC5 (PT kwargs trong DB, run bù days=14, đếm DailyPrice ≥1349/ngày, duration <10800s) là điều kiện để slice **có hiệu lực thật**. Đang `CHƯA CHẠY` đúng như evidence ghi (`gates.md:89,101`) — phải đóng ở cửa sổ deploy/ops sau merge (plan §7.2–7.4) và ghi evidence sau đó. Không được tuyên bố AC4/AC5 hoàn thành trước bước này.
- **R2:** 4 test fail còn lại trên suite GREEN là pre-existing theo evidence (có cross-check base `origin/dev` `da6e7218c`). Tôi tự chạy lại suite trên slice (khớp đúng 4 signature) nhưng **không tự chạy lại base-dev cross-check** (ngoài mức tối thiểu của brief) → không đủ căn cứ tự kết luận pre-existing nếu chỉ từ phía tôi; kết hợp evidence base thật thì không thấy dấu hiệu regression.

Cổng ra: **0 blocker, 0 major**.
## Bảng đối chiếu evidence vs thực tế tôi tự đo

| # | Hạng mục | Evidence ghi | Tôi tự đo (lệnh + exit) | Kết luận |
|---|---|---|---|---|
| 1 | Scope vs claim | claim CAS `INGEST-REDUCE-1216` + plan §4 | `git diff origin/dev...ce8a51921 --stat` = 12 file; đối chiếu claim files: 12/12 khớp glob; `... --name-only | grep service_ops|vnbroker_adapter|beat_reconcile` = 0 dòng. Không đổi delay/retry/soft_time_limit (diff tasks.py chỉ chạm khối `_HISTORY_PROVIDERS`) | KHỚP |
| 2 | Branch/commit hygiene | — | `git log --oneline origin/dev..ce8a51921` = 10 commit, 0 merge; `git branch -a --contains ce8a51921` chỉ `feat/ingest-reduce-1216` + origin; `git merge-base --is-ancestor origin/dev ce8a51921` exit 0 | KHÔNG có commit ngoài branch |
| 3 | Claim CAS | in-progress | `git show origin/vnsc-claims:INGEST-REDUCE-1216.json` = `"status": "in-progress"`, heartbeat 2026-12-16T03:57Z; `npm run claim:heartbeat -- --slice INGEST-REDUCE-1216` exit 0 đầu phiên B8 | KHỚP |
| 4 | GREEN suite | `gates.md:48` — `Ran 58 tests in 4.462s` / `FAILED (failures=4)`, exit 1 | VPS one-shot container, code `ce8a51921`, DB tạm `ingest_reduce_b8`, 4 label §7.1: `Ran 58 tests in 4.728s` / `FAILED (failures=4)`; đúng 4 tên + AssertionError như `gates.md:50-54`; process exit 1 do teardown race (đã ghi `gates.md:25`) | KHỚP |
| 5 | RED suite (fail-before) | `gates.md:29` — `Ran 58 tests in 4.131s` / `FAILED (failures=6)`, exit 1 | Cùng phương pháp, code `432abe644`: `Ran 58 tests in 4.198s` / `FAILED (failures=6)`, gồm `test_history_provider_contract_vci_only` + `test_daily_backfill_days_contract` | KHỚP — fail-before là thật |
| 6 | 2 label bắt buộc | không tách riêng trong gates.md | `vninvest_core.tests.test_price_migration_pause` + `service_ops.tests.test_scheduler_catalog` tại `ce8a51921`: `Ran 39 tests in 0.811s` / `OK` (0 fail); exit 1 chỉ do teardown race | KHỚP (39/39 pass) |
| 7 | Số test | 58 | 39 (2 label) + 19 test method đếm trong `test_tasks.py` + `test_reconcile_beat_1730.py` = 58 | KHỚP |
| 8 | Image deviation | `gates.md:28,61` — `:staging` không có trên VPS, dùng `:cutover` | `docker images | grep vninvest-core-api` trên VPS → chỉ `vninvest-core-api:cutover` | TRUNG THỰC |
| 9 | Push waiver | `gates.md:12-13` — kill-switch chính thức `SKIP_PRE_PUSH_GATE=1` (`scripts/pre-push-gate.mjs:12,30`), coordinator approve, không dùng `--no-verify`, không dùng cho merge | Tự đọc `scripts/pre-push-gate.mjs`: dòng 12 comment `Kill: SKIP_PRE_PUSH_GATE=1`; dòng 30 `if (process.env.SKIP_PRE_PUSH_GATE === "1") { ... exit(0) }` in cảnh báo "KHONG phai PASS" | KHỚP |
| 10 | Push waiver — lý do gate đỏ | system-design drift đo lại trên main checkout `da6e7218c` exit 1; tsc thiếu `node_modules` trong worktree nhưng có ở main checkout; i18n selftest 1 FAIL | 2/3 lý do có phép đo trên máy chính; i18n selftest KHÔNG có phép đo lại trên main (xem F1) | ĐẠT một phần (minor) |
| 11 | AC4 ops | `gates.md:89,101` CHƯA CHẠY | Đọc trực tiếp: không claim PASS ở bất kỳ đâu; `## CHUA CHAY / not PASS` liệt kê đủ PT kwargs/run bù/DailyPrice/duration | TRUNG THỰC |
| 12 | Pre-existing check | `gates.md:57-73` | Có base sha `da6e7218c` (khớp `git rev-parse origin/dev` hôm nay), phương pháp §7.1, image, DB tạm, 4 label, exit 1, `Ran 4 tests` / `FAILED (failures=4)`, từng assertion + `test_tasks.py:line` | ĐỦ CHI TIẾT |
| 13 | Rollback | plan §4: `tasks.py:78-81`, `settings.py:790` | Code thật: `_HISTORY_PROVIDERS = ['VCI']` tại `tasks.py:80`; `'days': 10` tại `settings.py:791`; deep weekly `'days': 1825` tại `settings.py:855`. Nội dung rollback (2 dòng + PT kwargs 365 + restart beat) vẫn đúng | ĐÚNG NỘI DUNG, lệch số dòng (F2) |
| 14 | Nợ trước merge (plan §10 + B4) | ledger entry / CLAIMS done / HANDOFF thuộc B9 | Diff KHÔNG chạm `docs/CODE_CHANGE_AUDIT_LEDGER.md` hay `docs/handoffs/**`; `docs/CLAIMS.md` chỉ +1 dòng `in-progress`. Plan §10 dòng 219-220 để items này cho bước merge/đóng | ĐÚNG KỲ VỌNG |

## Findings

- **F1 [MINOR — docs]:** Push waiver ghi i18n-strict-selftest "unrelated to this BE-only slice diff" nhưng không kèm phép đo lại trên main/base như 2 gate còn lại. Gate là self-test `verify-i18n-strict.mjs` (`scripts/pre-push-gate.mjs:284`), không phụ thuộc diff BE-only → không chặn merge, nhưng lần sau nên ghi lệnh + exit cho cả 3 gate khi xin waiver.
- **F2 [MINOR — docs]:** Số dòng rollback trong plan §4 lệch sau khi sửa: `tasks.py:80` (plan ghi 78-81), `settings.py:791` (plan ghi 790). Nội dung rollback vẫn đúng; chỉ cần dùng số dòng thực tế khi rollback.
- **F3 [INFO]:** `gates.md` mục "Changed files" chỉ liệt kê 5 file (4 source/test + gates.md), không liệt kê file docs của slice (plan, CLAIMS, B3/B4). Không sai số liệu, nhưng danh sách chưa đầy đủ so với diff.
- Không phát hiện blocker/major: không có file ngoài scope, không sửa `service_ops/**`/`vnbroker_adapter.py`/delay/retry/soft-time-limit, mọi con số evidence tái lập được đều khớp, không có PASS giả cho AC4/AC5.

## Phạm vi đã kiểm / chưa kiểm

- Đã kiểm: claim scope + CAS, commit branch hygiene, RED/GREEN/2-label trên VPS (tự chạy, DB tạm, container một-lần, đã dọn), image deviation, push-waiver kill-switch, AC4/AC5 honesty, pre-existing check format, rollback, nợ B9.
- Không kiểm: base-dev cross-check 4 failures (dựa evidence + signature khớp); AC4/AC5 runtime (thuộc cửa sổ ops sau merge — R1); không đọc verdict B8 của slot kia để giữ độc lập.