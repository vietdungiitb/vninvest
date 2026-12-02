# CHECKLIST nghiệm thu — cài vnsc-coord-template v2 vào vninvest (2026-12-02)

Worktree: `D:/Mujoco Projects/wt/coord-adopt` · branch `feat/coord-adopt` · base `origin/dev = 13c7b389d`
Claim legacy: `docs/CLAIMS.md` dòng coord-adopt (commit `bacd2b88b`) · Claim coord: `origin/vnsc-claims` (`b0f0446`, sync total=1 active=1)
`CHƯA CHẠY` = hợp lệ khi kèm lý do. Cấm suy diễn PASS.

| # | Cổng | Lệnh tái hiện | Kết quả |
|---|---|---|---|
| C1 | Plugin load | (per-machine) `Copy-Item vnsc-coord-template/global-plugin/vnsc-coord.js $env:USERPROFILE/.config/opencode/plugins/vnsc-coord/` rồi kiểm tra log `loading plugin ... vnsc-coord` | CHƯA CHẠY — bước thủ công per-machine, chưa làm trên máy này |
| C2 | Hook V2 chạy thật | probe `VNSC_COORD_PROBE=1` + fixture `.opencode/coord.json` | CHƯA CHẠY — plugin chưa cài (hệ quả C1); hook file `.githooks/*` đã merge + `sh -n` syntax 0 |
| C3 | Không config → im lặng | `git stash` coord.json rồi commit thử ở repo chưa adopt | CHƯA CHẠY — suy ra từ code (`[ -f ...coord.json ] \|\| exit 0` ở cả 3 hooks), chưa chạy probe live |
| C4 | Trùng file xuyên worktree | `node scripts/coord-claim.cjs new --slice probe-overlap --agent probe --files 'scripts/coord-claim.cjs'` | PASS — CHẶN exit 1: `trung claim active: coord-adopt ... scripts/coord-claim.cjs >< scripts/coord-*.cjs` |
| C5a | Write-time logic | `node scripts/coord-guard.cjs` | PASS 8/8 |
| C5b | Write-time adapter live | plugin `execute.before` gọi `coord-guard` | CHƯA CHẠY — TODO trong plugin (`global-plugin/vnsc-coord.js:40-44`), đúng trung thực template |
| C6 | Deny-list | probe `decideWrite` với denyList thật từ `.opencode/coord.json` | PASS logic — `AGENTS.md`→deny, `packages/web/package.json`→deny, root `package.json`→allow; live write-time = CHƯA CHẠY (như C5b); pre-commit legacy DENY vẫn chặn (`.githooks/pre-commit:21-58`) |
| C7 | Merge gate | PR có claim active trùng file | CHƯA CHẠY full — `coord-gates.yml` đã copy nhưng **dormant** (Actions tắt billing, chỉ `secret-scan.yml` active); cổng thật = pre-push merged + `ci:local` (C7 partial PASS ở local) |
| C8 | VPS slot (tripwire) | `ssh` khi không giữ lock | CHƯA CHẠY — chưa nối plugin adapter; lock thật dùng `staging:lock` (C14); bảo vệ thật ở server perms (F-05) |
| C9 | Rollback | gỡ plugin + hooks | PASS logic — chưa cần chạy: rollback = `git worktree remove ... --force` + `git branch -D feat/coord-adopt` (+ `git push origin --delete vnsc-claims` nếu đã push) + xoá `.git/vnsc/claims`; `docs/claims/` local untracked KHÔNG commit vào dev |
| C10 | Fetch + so SHA | `git fetch origin dev` → `git rev-parse HEAD` vs `origin/dev` | PASS — `ci:local --fast` tại `60e188843`: `up-to-date-origin-dev` PASS (HEAD includes `origin/dev a34a870db` sau rebase 7/7 từ `13c7b389d`, PR #710) |
| C11 | Fix trong branch đích | `git merge-base --is-ancestor <SHA> origin/dev` | PASS (phương pháp) — mọi số trong checklist gắn commit `bacd2b88b`/`13c7b389d`; không cherry-pick/merge thừa |
| C12 | Số liệu gắn commit | pass/fail + SHA + timestamp + lệnh | PASS — SUMMARY `ci:local --fast` mới nhất: `timestamp=2026-12-02T03:28:04Z commit=60e188843 origin/dev=a34a870db` (11 PASS / 1 FAIL-false-positive / 3 CHUA-CHAY) |
| C13 | Chống race liên máy CAS | `node scripts/coord-claim.cjs --self-test` | PASS 7/7 (overlap 2 clone, CAS retry, diffFiles sau merge origin/dev) + live: `new`→ CAS tạo `origin/vnsc-claims b0f0446`, `sync` total=1 active=1 |
| C14 | Lock liên máy | clone A `request --resource staging-deploy`, clone B `request` | PASS logic (self-test case 4: lockHolder xuyên clone); LIVE CHƯA CHẠY — tránh làm bẩn registry dùng chung bằng lock thử |
| C15 | Fallback CI hết quota | `node scripts/coord-ci-local.cjs --self-test` + `--fast` | HỖN HỢP (trung thực) — self-test 7/7 PASS; `--fast` 11-12 PASS + 3 CHUA-CHAY, exit 1 do `experiment-env` FALSE POSITIVE trên `.opencode/coord.json:15-17` (deny-list JSON bị đọc nhầm thành lệnh docker — xem PLAN §2; pre-push-gate không chứa gate này nên push không bị chặn; chuyển coordinator miễn `.opencode/coord.json`) |
| C16 | Tự động hoá AGENTS.md | đọc `AGENTS.md` + root `package.json` | CHƯA ĐẠT (chuyển coordinator) — root `package.json` đủ 12 scripts + `.opencode/coord.json` đủ 4 bước; `AGENTS.md` KHÔNG sửa trong slice (deny-list + Q-01 7 nguồn) |

## Self-tests (lệnh + exit)

- `node scripts/coord-registry.cjs --self-test` → PASS 23/23, exit 0
- `node scripts/coord-claim.cjs --self-test` → PASS 7/7, exit 0
- `node scripts/coord-guard.cjs` → PASS 8/8, exit 0
- `node scripts/coord-ci-local.cjs --self-test` → PASS 7/7, exit 0
- `node scripts/coord-claim.cjs count` → `{"total":0,"active":0}` (không có `docs/claims/*.json` legacy — vninvest dùng `docs/CLAIMS.md`)
- `node scripts/coord-claim.cjs migrate` → no-op (không tạo dir shared)
- `node packages/web/scripts/check-multi-agent.mjs` → exit 0 (0 lỗi/migration, warn stale pre-existing)
- `node scripts/check-lessons.mjs` → exit 0 (60/60)
- `node scripts/normalize-eol.mjs` → exit 0 sau `--fix` 3 file (pre-commit +20, pre-push +31, package.json +14 — L-T01, numstat khớp)
- `sh -n` 3 hooks → 0/0/0

## Cổng B7 sau mọi thay đổi (chạy lại trước khi bàn giao)

- `git diff --numstat` khớp số dòng sửa sau mỗi lần ghi (L-T01) — đã kiểm: claim +1/-0; hooks +20/+31; package.json +14.
- `git status --short` không có file ngoài SCOPE; `docs/claims/coord-adopt.json` untracked = live mirror, KHÔNG stage/commit vào dev.

## Vòng 2 (sau B8 NEED_REVISION: O1 blocker + O2 minor)

- O1 (pre-commit `$ROOT` chưa định nghĩa → khối coord chết im): đã sửa ở commit `60e188843` (định nghĩa `ROOT` như pre-merge-commit:7) + probe thật: stage `scripts/probe-outside-scope.tmp` → hook exit 1 (`[coord] CHAN: ... khong thuoc claim nao dang mo`), đã dọn fixture, tree sạch.
- O2 (C10–C12 SHA stale): đã cập nhật về `60e188843`/`a34a870db` (mục C10/C12 phía trên).
- Rebase `origin/dev 13c7b389d → a34a870db` (PR #710) sạch 7/7, không conflict; gates chạy lại sau rebase (L-003): `ci:local --fast` 11 PASS / 1 FAIL (experiment-env false-positive đã ghi nhận) / 3 CHUA-CHAY.

## B9 BLOCKER — push bị chặn bởi pre-push-gate (try 1/3, dừng theo quy tắc 3 lần)

`git push -u origin feat/coord-adopt` → pre-push-gate **8 FAIL / 28 PASS** → CHẶN PUSH. Phân loại đủ 8 (bằng chứng trong `ppg.log`, không FAIL nào chạm 17 file của slice):

- `tsc --noEmit` — "khong tim thay node_modules/typescript/bin/tsc": worktree mới không có junction install; main tree cũng KHÔNG có (`Test-Path .../packages/web/node_modules` = False ×3) nên junction vô ích; tsconfig `packages/web` scope `["src"]`, slice không chạm `.ts/.tsx` nào (numstat). ⇒ môi trường.
- `admin-ux`, `envelope-contract`, `openapi-budget` — "Python was not found" (chỉ có stub WindowsApps). ⇒ môi trường.
- `system-design --check` — 5 sub-check đều PASS (inventory 44, freshness, doc-links 44/34/220, duplicates, claims 6); verdict DRIFT từ bước chạy bằng python (vắng). ⇒ môi trường.
- `i18n-strict-selftest` — "khong tim thay i18next-scanner". ⇒ môi trường (thiếu install).
- `global-config-drift` — DRIFT tại `../tools/opencode-global/*` (ngoài repo, tooling global theo máy). ⇒ ngoài scope (L-M07).
- `check-experiment-env` — FALSE POSITIVE đã chứng minh (PLAN §2): deny-list JSON bị đọc nhầm lệnh docker. Pre-push-gate CÓ chứa gate này nên VPS push cũng chặn y hệt cho tới khi được miễn.

Không dùng `--no-verify` đơn phương: các cổng chưa từng xanh ở đâu cho diff này (không toolchain để chứng minh), và bypass ảnh hưởng `dev` dùng chung — quyết định thuộc coordinator/Owner. Hướng xử lý chuyển coordinator: (1) miễn `.opencode/coord.json` khỏi `check-experiment-env` (config khai báo, như `docs/`); (2) chạy full gates + push từ VPS staging (toolchain đầy đủ, hook chạy thật); (3) sau merge: claim `done`, dọn worktree. Nhánh sẵn sàng: 10 commit trên `a34a870db`, mọi cổng trong scope đều xanh.
