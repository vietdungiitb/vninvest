# PLAN — Cài vnsc-coord-template (v2) vào vninvest (adopt song song, không phá legacy)

> B2 plan theo workflow-dev-loop. Base: `origin/dev = 13c7b389d` (fetch 2026-12-02).
> Worktree cách ly: `D:/Mujoco Projects/wt/coord-adopt`, branch `feat/coord-adopt` (từ `origin/dev`, sạch).
> Main tree `D:/Mujoco Projects/vninvest` đang bẩn trên `feat/broker-config-r1` (2 modified + 7 untracked) — KHÔNG chạm, mọi việc làm trong worktree mới.

## Lessons áp dụng: [L-001, L-002, L-003, L-005, L-007, L-008, L-M02, L-M05, L-M08, L-T01, L-F04, L-V01, L-V02, L-V03]

```
LESSONS APPLICABLE (13):
- [L-001 | KHÔNG commit file shared] — QUY TẮC: AGENTS.md / packages/web/package.json / compose* / .env* ghi vào claim + báo coordinator, hook chặn.
- [L-002 | Claim TRƯỚC dòng code đầu] — QUY TẮC: append docs/CLAIMS.md + commit riêng TRƯỚC khi sửa file đầu tiên, kể cả solo.
- [L-003 | Gate sau rebase] — QUY TẮC: rebase → check migration → gate; gate trước rebase vô giá trị.
- [L-005 | Worktree sạch + hook] — QUY TẮC: worktree từ origin/dev, verify hooksPath.
- [L-007 | Không môi trường ⇒ CHƯA CHẠY] — QUY TẮC: thiếu env thì ghi CHƯA CHẠY, cấm PASS giả.
- [L-008/L-M08 | Mọi thử nghiệm nặng lên VPS] — QUY TẮC: đọc STAGING_RUNBOOK §12 trước test; build/test RAM-nặng cấm local Docker.
- [L-M02 | Tên branch = feat/<agent>] — QUY TẮC: branch `feat/coord-adopt` khớp agent `coord-adopt`.
- [L-M05 | Docker chết ⇒ làm tay] — QUY TẮC: không dùng new-agent.ps1 khi Docker hỏng; worktree tay + ghi rõ BE=CHƯA CHẠY nếu slice không sửa BE.
- [L-T01/L-F04 | Line-ending + Edit tool] — QUY TẮC: Edit tool cho sửa nhỏ; `git diff --numstat` sau mỗi ghi file; cấm Get-Content|Set-Content.
- [L-V01/L-V02 | Số liệu + gốc rễ kế thừa] — QUY TẮC: mọi số kèm SHA + lệnh tái tạo; root cause kế thừa cần fail-before/phản chứng; CODEBASE-VERIFY B0–B6 trước khi tin handoff.
- [L-V03 | Side-effect] — QUY TẮC: sau mỗi lệnh ghi file (test/self-test/probe) chạy `git status --short`.

MANDATORY CHECKLIST:
- [ ] `git status --short` trong worktree sạch trước khi sửa (main tree bẩn được để yên, không gộp)
- [ ] Claim append cuối docs/CLAIMS.md + commit riêng TRƯỚC file code đầu tiên
- [ ] Branch `feat/coord-adopt` đúng ký tự agent `coord-adopt`
- [ ] Không commit AGENTS.md / packages/web/package.json / compose* / .env* trong slice này
- [ ] Mỗi file sửa/kế hoạch đều mở đọc thật, citation kèm file:line
- [ ] `git diff --numstat` khớp số dòng sửa sau mỗi lần ghi (L-T01)
- [ ] Cổng nào không chạy được ghi CHƯA CHẠY + lý do, cấm PASS giả
- [ ] Heavy gates (build/test BE-FE) chỉ kết luận sau khi chạy trên VPS staging (§12); local chỉ static gates
```

## 0. Bằng chứng đã tự mở đọc (fact-finding B1)

| Khẳng định | Bằng chứng file:line đã đọc |
|---|---|
| Template gồm 5 scripts + 3 hooks + coord.json + gates + 3 docs | `D:/Mujoco Projects/vnsc-coord-template` listing (11 entries) + `INSTALL.md:1-59`, `CHECKLIST.md:1-23`, `README.md:1-30`, `AGENT-PROMPT.md:1-14` |
| coord.json mặc định 3 deny, baseBranch dev, ciLocal build/type-check/test | `repo-config/coord.json:1-31` |
| AGENTS-SNIPPET yêu cầu 4 bước + scripts package.json | `repo-docs/AGENTS-SNIPPET.md:1-38` |
| CODEBASE-VERIFY 7 bước B0–B7, Rule 20 | `repo-docs/CODEBASE-VERIFY.md:1-113` |
| Claim schema 1 JSON/slice, stale/active, atomic+lock | `repo-docs/CLAIM-SCHEMA.md:1-32` + `repo-scripts/coord-claim.cjs:1-80` (new strict, check staged/all/history/remote, diffFiles loại trừ merge origin/dev `:191-198`) |
| CI `coord-gates.yml` fetch vnsc-claims + self-tests + check --all/--history --remote | `repo-config/coord-gates.yml:1-44` |
| Hooks template fail-open khi chưa adopt, fail-closed thiếu script khi đã adopt; bỏ qua `refs/heads/vnsc-claims` | `repo-hooks/pre-commit:1-12`, `pre-push:1-25`, `pre-merge-commit:1-14` |
| Plugin global fail-open + TODO write-time/VPS (C5b/C8 = CHƯA CHẠY) | `global-plugin/vnsc-coord.js:1-51` |
| vninvest deny-list 10 file + protocol worktree/claim/migration/gate + VPS cấm local Docker | `docs/AGENT_PROTOCOL.md:23-34` (§2), `:45-71` (§3–4), `:459-491` (§12), `.githooks/pre-commit:21-58`, `.githooks/pre-push:1-60` |
| Root package.json nhẹ (jsdom+vitest), scripts web nằm ở packages/web (deny-list) | `package.json:1-8` (cả main tree lẫn worktree `wt/coord-adopt`) |
| Baseline worktree mới sạch, MA PASS | `wt/coord-adopt`: `git status` sạch; `node packages/web/scripts/check-multi-agent.mjs` → `0 lỗi, 0 trùng migration — PASS` (MA_EXIT 0, kèm ~200 cảnh báo stale pre-existing) |
| Remote `vnsc-claims` chưa tồn tại | `git ls-remote origin vnsc-claims` rỗng (exit 1) → slice này sẽ tạo orphan branch đầu tiên |

## 1. Mục tiêu

Cài cơ chế điều phối liên máy/liên tài khoản (claim + lock qua `origin/vnsc-claims`, worktree bắt buộc, `ci:local`, CODEBASE-VERIFY) vào vninvest theo INSTALL.md, với 4 quyết định Owner/agent đã chốt (2026-12-02):

1. Worktree mới từ `origin/dev` (`feat/coord-adopt`) — không làm trên tree bẩn.
2. `denyList` mở rộng đủ 10 file vninvest (§2 + pre-commit), không giữ 3 file mẫu.
3. Scripts chỉ vào **root** `package.json` (không chạm `packages/web/package.json` deny-list).
4. Song song legacy: giữ `docs/CLAIMS.md` + `check-multi-agent`; registry mới đi riêng; migrate legacy theo slice mới, không bulk.

## 2. Tiêu chí nghiệm thu (Given/When/Then) — ánh xạ CHECKLIST C1–C16

- **C4/C6/C7 (overlap + deny + merge):** Given worktree A giữ `scripts/coord-adopt-probe/**`, When worktree B claim trùng glob, Then B bị CHẶN (exit ≠ 0); Given sửa file denyList không exemption, When commit, Then bị từ chối. **C7 CI-giới hạn:** GitHub Actions repo đã tắt billing (`.github/workflows-disabled/`, chỉ `secret-scan.yml` active) nên `coord-gates.yml` copy vào là **dormant** cho tới khi bật lại CI — cổng thật trong slice này là **pre-push hook + `coord-ci-local`** (ghi rõ trong CHECKLIST B7).
- **C5a/C13/C15 (self-tests):** Given repo đã adopt, When chạy 4 self-test + `ci:local --fast`, Then `coord-registry --self-test` PASS, `coord-claim --self-test` PASS 7/7, `coord-guard` PASS 8/8, `coord-ci-local --self-test` PASS 7/7, `--fast` exit 0 (heavy gates ghi CHUA-CHAY trung thực).
- **C10–C12 (CODEBASE-VERIFY):** Given local behind `origin/dev`, When đọc handoff cũ, Then mọi kết luận ghi CHƯA CHẠY cho tới khi fetch + `merge-base --is-ancestor` + đọc source thật.
- **experiment-env FALSE POSITIVE (ghi nhận trung thực, không bypass):** `node scripts/coord-ci-local.cjs --fast` exit 1 do 1 cổng duy nhất `experiment-env` FAIL trên 3 dòng `.opencode/coord.json:15-17` (`"docker-compose.yml"`…). Bằng chứng phản chứng: (1) các dòng bị gắn cờ là **phần tử JSON deny-list** (tên file), không phải lệnh docker — gate so khớp chuỗi `/\bdocker-compose\b/` theo dòng (`scripts/check-experiment-env.mjs:35-42`) mà không phân biệt JSON config vs lệnh chạy (`:132-148`); (2) `VPS_MARKERS` chỉ xét **cùng dòng** (`:144`) nên `vps.host 14.225.255.47` ở dòng khác trong cùng file không cứu được; (3) `ALLOWED_SCRIPT_PATHS` (`:80-130`) đã miễn cả thư mục `docs/`, `.githooks/`, `.github/workflows/` nhưng chưa có `.opencode/coord.json` — thiếu sót của gate, không phải của slice. (4) `scripts/pre-push-gate.mjs` **không** chứa experiment-env (grep `experiment` = 0 hit) nên push/PR không bị chặn oan. Hướng xử lý: giữ nguyên gate (không `--no-verify`, không tự sửa gate ngoài scope) → chuyển coordinator bổ sung `.opencode/coord.json` vào diện miễn (config khai báo, như `docs/`), xem claim note.
- **C14 (lock liên máy):** Given clone A `request --resource staging-deploy`, When clone B request cùng lock, Then B nhận QUEUED + thấy holder từ `origin/vnsc-claims` (ghi CHƯA CHẠY nếu không có 2 clone/credential).
- **C1–C3/C5b/C8/C9 (plugin/hooks/rollback):** plugin global là bước **thủ công per-machine** (copy file) → C1–C3 ghi CHƯA CHẠY ở máy này + lệnh tái tạo; C5b/C8 ghi CHƯA CHẠY (TODO trong plugin, đúng trung thực template); C9 rollback = xoá `.git/vnsc/claims` / unset remote / `git config --unset core.hooksPath` (không đụng legacy).
- **C16:** slice này GHI NHẬN **CHƯA ĐẠT** — `INSTALL.md:34-36` + `CHECKLIST.md:21` bắt buộc 4 bước hiện diện trong `AGENTS.md`, nhưng `AGENTS.md` là deny-list §2 (+ Q-01 nhân bản 7 nguồn) nên slice này KHÔNG sửa. Root `package.json` + `.opencode/coord.json` đủ 4 bước về mặt kỹ thuật; việc chèn snippet vào `AGENTS.md` (kèm update 6 nguồn còn lại + giữ ngân sách dòng) chuyển cho **coordinator ở PR riêng**.

## 3. Baseline cổng hiện tại (worktree `wt/coord-adopt` @ `13c7b389d`)

| Cổng | Lệnh tái tạo | Kết quả B1 |
|---|---|---|
| `git status` worktree | `git status --short --branch` | SẠCH (main tree bẩn được để yên) |
| `check-multi-agent` | `node packages/web/scripts/check-multi-agent.mjs` | exit 0 PASS (0 lỗi/migration; ~200 warn stale pre-existing) |
| `origin/vnsc-claims` | `git ls-remote origin vnsc-claims` | RỖNG (chưa tồn tại) |
| `coord self-tests` | 4 lệnh self-test + `ci:local --fast/--self-test` | CHƯA CHẠY (sẽ chạy sau khi copy scripts vào worktree) |
| BE/FE build/test | VPS staging §12 | CHƯA CHẠY (slice này chỉ thêm scripts/docs, không sửa BE/FE; heavy gates chạy ở `--fast` dạng skip + ghi rõ) |

## 4. SCOPE (file chạm trong `feat/coord-adopt`)

1. `.opencode/coord.json` (mới — baseBranch `dev`, remoteBranch `vnsc-claims`, denyList 10 file vninvest, resources `["staging-deploy"]`, `vps.host = 14.225.255.47` + `protectedPaths = ["/opt/vninvest"]` (staging runbook; guard client chỉ là tripwire F-05, bảo vệ thật ở server/quyền), ciLocal staticGates = gates nhẹ repo [multi-agent, lessons, eol, experiment-env], installGates để trống ở `--fast` + ghi rõ VPS cho full).
2. `scripts/coord-registry.cjs`, `coord-remote.cjs`, `coord-claim.cjs`, `coord-guard.cjs`, `coord-ci-local.cjs` (copy nguyên từ template; chỉnh duy nhất baseBranch fallback `origin/dev` đã đúng).
3. `.githooks/pre-commit`, `.githooks/pre-push` (MERGE: giữ NGUYÊN toàn bộ gate vninvest + append khối coord ở CUỐI; khối coord gán `coord_st=$?` / `coord_fail` rồi `exit` tường minh — CẤM `node ... | sed` nuốt exit như `.githooks/pre-commit:63-65` đã cấm; sau merge verify `git config --get core.hooksPath` = `.githooks` trong worktree + test staged-fixture), `.githooks/pre-merge-commit` (mới từ template).
4. `docs/CODEBASE-VERIFY.md` (copy nguyên template).
5. `docs/PLAN_VNSC_COORD_ADOPT_20261202.md` (file này) + `docs/evidence/coord-adopt/AUDIT_PLAN_20261202.md` (B3) + `.../CHECKLIST_20261202.md` (B7).
6. `package.json` (root — thêm đúng 12 scripts `claim:*`/`staging:*`/`ci:local*` theo AGENTS-SNIPPET; không chạm `packages/web/package.json`).
7. `.github/workflows/coord-gates.yml` (copy nguyên template — GHI RÕ dormant: Actions tắt billing nên không thi hành được cho tới khi bật lại; cổng thật là pre-push + ci:local, xem C7).
8. `docs/CLAIMS.md` (append 1 dòng claim `coord-adopt`, commit riêng) + `docs/CODE_CHANGE_AUDIT_LEDGER.md` (append 1 Entry, commit riêng).

## 5. LIMIT / non-goals / rollback

- **KHÔNG sửa `AGENTS.md`** trong slice này (deny-list §2 + Q-01 nhân bản 7 nguồn; chèn snippet mà không update 6 nguồn còn lại là fix vô hiệu + phình file) ⇒ **C16 = CHƯA ĐẠT**, chuyển coordinator ở PR riêng (ghi vào claim note).
- **KHÔNG sửa `packages/web/package.json`**, `compose*`, `.env*`, `pyproject/requirements/package-lock` (deny-list).
- **KHÔNG bulk-migrate legacy claims** sang `.git/vnsc/claims`; chỉ `count` + `migrate --slice` thử cho slice này.
- **KHÔNG publish package, KHÔNG đụng VPS production/staging.** Nhánh `origin/vnsc-claims` (orphan, CAS) được **tạo ngay ở B5** bởi `claim:new` đầu tiên (có retry khi xung đột) — đính chính mâu thuẫn bản v1 (không phải "đợi B7 xanh"); B7 kiểm chứng C13/C14 trên chính branch đó.
- **KHÔNG cài plugin global hộ máy khác** (per-machine manual; slice này chỉ verify file nguồn + document lệnh copy).
- Rollback: `git worktree remove D:/Mujoco Projects/wt/coord-adopt --force` + `git branch -D feat/coord-adopt` (chưa push thì remote sạch); nếu đã push claims branch: `git push origin --delete vnsc-claims` hoặc `VNSC_REMOTE_CLAIMS=0`; local: xoá `.git/vnsc/claims`.
- Tối đa 3 vòng sửa/bước (quy tắc 3 lần); vượt → ghi blocker, dừng.

## 6. Thứ tự thực hiện (sau khi B3/B4 PASS)

B5 claim (append CLAIMS.md + commit riêng) → copy 5 scripts + coord.json + CODEBASE-VERIFY + gates → merge hooks (giữ nguyên vninvest, append coord) → root package.json scripts → 4 self-tests → `ci:local --fast` + `--self-test` → C4/C6 overlap/deny probe trên fixture trong worktree (không đụng main tree) → B7 gates (`check-multi-agent`, `check-lessons` nếu đụng, `normalize-eol`, `pre-push-gate` liên quan) → B8 re-audit → B9 claim done + ledger Entry + PR (merge-commit, không squash).
