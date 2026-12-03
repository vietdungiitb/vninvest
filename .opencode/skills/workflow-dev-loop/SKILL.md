---
name: workflow-dev-loop
description: Vong kin mac dinh cho moi nhiem vu code trong vninvest (tinh nang, sua loi, refactor, test, PR, solo hay multi-agent): do luong -> ke hoach -> audit doc lap -> dong thuan -> claim -> code TDD fail-before -> gates -> re-audit -> ban giao. Hoc tu erp-dev-loop cua ERP-Edusuccess, hieu chinh cho tooling vninvest (AGENT_PROTOCOL, CLAIMS, project-lessons, check-multi-agent, VPS staging). Goi skill nay truoc dong code dau tien. Ho tro 2 che do: Solo (tu lam 9 buoc) va Coordinator (dieu phoi subagents: chia task, giam sat, thay the khi rate-limit, quyet dinh van de lon; KHONG truc tiep code/audit/lap plan chi tiet).
---

# Workflow Dev Loop — Vòng Kín Mặc Định (vninvest)

> **Nguyên tắc vàng:** `AGENTS.md`, `docs/AGENT_PROTOCOL.md`, `docs/CLAIMS.md` của repo đang làm việc luôn thắng skill này khi xung đột.

Học từ `erp-dev-loop` (ERP-Edusuccess): giữ khung 9 bước khép kín + 5 luật cứng; thay toàn bộ chi tiết ERP (S1–S7 frappe, `bench`, `gates/run-all.mjs`, `docs/lessons`, site Frappe) bằng tooling vninvest.

## 0. Kích hoạt mặc định + chọn chế độ (trước dòng code đầu tiên)

Mọi nhiệm vụ liên quan mã nguồn (thêm tính năng, sửa lỗi, refactor, test, PR, solo hay song song) **bắt buộc chạy 9 bước dưới đây**. Gọi skill này **trước dòng code đầu tiên**.

**Chọn chế độ:**
- **Solo:** không có subagent rảnh, hoặc fix 1 file <15 phút. Tự chạy đủ 9 bước §1.
- **Coordinator (mặc định khi có subagent rảnh):** chạy §4. Vòng 9 bước §1 vẫn là khung chuẩn, nhưng **mỗi bước do subagent thực thi**, coordinator chỉ điều phối + quyết định. Cấm coordinator dùng `edit`/`write`/`shell` để sửa source thay worker (ngoại lệ: coordination artifacts + đọc/phân tích media input ở §4.1).

> **Nguyên tắc điều phối (Coordinator-first khi có subagent rảnh):** session chính đóng vai **Coordinator — KHÔNG trực tiếp code, KHÔNG audit chi tiết, KHÔNG lập plan chi tiết thay**. Mọi chuyên môn chi tiết giao hết cho subagents. Coordinator chỉ làm 4 việc: (1) chia kế hoạch thành workstreams không overlap, (2) viết brief + dispatch + giám sát, (3) thay thế khi rate-limit/stall/fail, (4) quyết định vấn đề lớn. Chi tiết xem §4.

```mermaid
flowchart TD
  S1["1. Đo lường<br/>(fact-finding + claim + lessons)"] --> S2["2. Kế hoạch<br/>(docs/PLAN_*.md)"]
  S2 --> S3["3. Audit kế hoạch độc lập<br/>(chỉ đọc)"]
  S3 --> S4{"4. Đồng thuận?<br/>(PASS / AGREE)"}
  S4 -->|NEED_REVISION| S2
  S4 -->|PASS / AGREE| S5["5. Claim + cách ly<br/>(docs/CLAIMS.md + feat/*)"]
  S5 --> S6["6. Code TDD<br/>(fail-before → pass-after)"]
  S6 --> S7["7. Gates<br/>(check-multi-agent + VPS staging)"]
  S7 --> S8["8. Re-audit độc lập<br/>(0 blocker + 0 major)"]
  S8 -->|Đạt| S9["9. Bàn giao<br/>(claim done + ledger + PR)"]
```

Khi ≥ 2 agent song song: đọc thêm skill `multi-agent-workflow` + `docs/AGENT_PROTOCOL.md` §10 (worktree, merge queue, DB riêng).

## 1. Chi tiết 9 bước (profile vninvest)

### B1. Đo lường (fact-finding, cấm đoán)
- Mở phiên: `pwsh -File scripts/agent-sync.ps1` (rebase → check migration → gate) rồi mới `git status` — gate/status trước rebase đọc code cũ (L-003).
- `git status --short` (main tree) + đọc `docs/CLAIMS.md`: file định chạm có ai giữ `in-progress` không. Có → **DỪNG**.
- Nạp skill `project-lessons` (`taskDescription` + `filePaths` + `actions`) → ghi nhận `LESSONS APPLICABLE` + `MANDATORY CHECKLIST` (`docs/AGENT_PROTOCOL.md` §11). Chỉ đọc 1–2 file lesson theo tag.
- Mọi số liệu đo bằng lệnh thật trên repo. Cấm suy ra từ `grep` rỗng, cấm tin comment/`file:line` người khác ghi khi chưa mở file đọc.
- `node packages/web/scripts/check-multi-agent.mjs` phải PASS trước khi sửa.

### B2. Kế hoạch (`docs/PLAN_*.md`)
- Mục tiêu + bằng chứng `file:line` đã tự mở đọc. Tiêu chí nghiệm thu `Given/When/Then`.
- Bảng baseline exit-code các cổng hiện tại. `SCOPE` (file chạm) + `LIMIT` (số vòng) + non-goals + rollback.
- Plan ghi `Lessons áp dụng: [...]` (hoặc `NONE – <lý do>`). Viết check tái hiện **trước** dòng code đầu tiên.

### B3. Audit độc lập + B4. Đồng thuận
- Auditor khác (người/model khác), **chỉ đọc**. Không tự audit việc của chính mình. Verdict: `PASS` | `AGREE` (+reservation: ai đóng, ở bước nào) | `NEED_REVISION` (objection đánh số) | `REJECT`. Verdict PHẢI ghi thành file văn bản (quy tắc 6) mới được chuyển B5.
- Gate B4→B5: `PASS`/`AGREE`. `NEED_REVISION` → sửa plan → audit lại, tối đa 3 vòng; quá thì ghi `blocker`, trả partial state, dừng.

### B5. Claim + cách ly (`docs/CLAIMS.md`)
- Append 1 dòng cuối bảng **trước dòng code đầu tiên**, commit riêng. Tên branch = `feat/<tên-agent>` đúng ký tự (L-M02).
- File agent khác giữ `in-progress` → DỪNG, không sửa. Không commit thẳng `dev`/`main`.
- Song song: mỗi agent 1 worktree (`scripts/new-agent.ps1`, `scripts/agent-install-hooks.sh`) + DB riêng; đụng staging/DB dùng chung → xin coordinator + ghi rõ phạm vi trong claim, không tự ý (thử nghiệm chạy trên VPS staging theo RUNBOOK, cấm local Docker).
- 5 nhóm deny-list §2 không claim/sửa; `docs/CLAIMS.md` chỉ append cuối file; ledger được append Entry của mình (ngoại lệ Owner 2026-10-03) — cần sửa nhóm deny-list thì ghi vào claim + báo coordinator.

### B6. Code (fail-before → pass-after) + bất biến vninvest
- Chứng minh đỏ trước (test mới fail trên code cũ), rồi mới xanh. Tối đa 3 vòng sửa/bước, sau đó ghi `blocker`.
- Không tự đặt số migration (để `makemigrations` sinh). Không `npm/pip install` khi chưa hỏi.
- Sau mỗi lần ghi file: `git diff --numstat` — đổi hàng loạt dòng khi chỉ sửa ít là hỏng line-ending, dừng lại.
- Không đọc nội dung tiếng Việt qua output console của shell (mojibake) — đọc bằng công cụ đọc file. Không `print()` tiếng Việt trong mã chạy thật.

### B7. Gates (chạy lại sau mọi rebase/sửa)
- `node packages/web/scripts/check-multi-agent.mjs` · `node scripts/check-experiment-env.mjs` · `node scripts/normalize-eol.mjs` · `node scripts/check-lessons.mjs` (khi đụng `docs/LESSONS/`) · `node scripts/pre-push-gate.mjs` · `npx tsc --noEmit`. Gate chỉ đáng tin sau rebase: kết phiên chạy lại `agent-sync.ps1` (rebase → check migration → gate, L-003).
- BE test / FE test / build **chỉ trên VPS staging** (`14.225.255.47`, xem `docs/STAGING_VPS_RUNBOOK.md`). **CẤM local Docker** — kể cả `docker ps`, kể cả container tạm 1 lần.
- Cổng nào không chạy được → ghi `CHƯA CHẠY` + lý do. Cấm báo `PASS` cho thứ chưa chạy.

### B8. Re-audit độc lập
- Auditor khác kiểm trên revision mới nhất, tự suy ra lại mọi số liệu. Cổng ra: test toàn Pass (+`CHƯA CHẠY` được chấp nhận) và audit 0 blocker + 0 major, kết quả ghi thành file văn bản (quy tắc 6). Chưa đạt → về B6, tối đa 3 vòng.

### B9. Bàn giao
- Claim → `done`. Prepend 1 `## Entry N` vào `docs/CODE_CHANGE_AUDIT_LEDGER.md` + commit riêng.
- Commit message ghi rõ đã chạy gì + `CHƯA CHẠY` gì. Push → `pwsh -File scripts/agent-pr.ps1` → PR merge-commit (không squash).
- Viết handoff cho phiên sau: `docs/handoffs/HANDOFF_<YYYY-MM-DD>_<SLUG>.md` (trạng thái, việc dở, next step, ai giữ) — slice nhỏ được ghi mục Next trong Entry thay cho file riêng.
- Sau merge: `pwsh -File scripts/agent-cleanup.ps1 -Branch <b> -Execute`, xóa junction trước khi xóa cây.

## 2. Sáu luật cứng (5 giữ từ erp-dev-loop + 1 vninvest, Owner chốt 2026-10-24)

1. **Auditor luôn độc lập, chỉ đọc.** Không audit việc của chính mình.
2. **Quy tắc 3 lần thử.** Một bước hỏng sửa tối đa 3 lần; quá thì `blocker` + dừng, không thử sai làm nát code.
3. **Bảo toàn encoding & line-ending.** Sau mỗi lần ghi file: `git diff --numstat` khớp dự kiến; file LF; dính mojibake/EOL là dừng (L-T01).
4. **Không đọc tiếng Việt qua console shell Windows.** Console render sai (mojibake); đọc file trực tiếp UTF-8; console chỉ xem exit code/số lượng.
5. **Trung thực số liệu tuyệt đối.** Mọi con số kèm lệnh tái hiện; không tái hiện được → ghi `ƯỚC LƯỢNG` hoặc bỏ. Không `PASS` giả.
6. **Mọi audit / đề xuất / review PHẢI thành văn bản — không ngoại lệ.** Verdict audit (B3), đồng thuận (B4), re-audit (B8), báo cáo bàn giao (B9) và mọi kết luận điều tra phải được ghi thành file trong repo (`docs/evidence/<slice>/` hoặc `docs/<TÊN>_*.md`) TRƯỚC khi coi bước đó xong. Báo cáo miệng/chat-only = bước chưa hoàn thành, auditor sau từ chối nghiệm thu. Không có ngoại lệ kể cả "việc nhỏ".

## 3. Bản đồ skill hỗ trợ — gọi đúng bước loop

| Bước loop | Skill (id, đã xác minh tồn tại) | Khi nào gọi |
|---|---|---|
| B1 đọc codebase lớn | `lean-ctx` | Đọc file, AST, nén context |
| B2 yêu cầu mơ hồ | `ba-requirements` | BRD/user story/AC `Given/When/Then` — chạy trước `brainstorming` |
| B2 làm rõ phương án | `brainstorming` | Đối thoại → 2–3 phương án → spec có gate duyệt |
| B2 kế hoạch thực thi | `writing-plans` | Spec → plan chi tiết cho implementer |
| B2 giao diện mới | `theme-factory` + `brand-guidelines` | Bảng màu/typography; `artifacts-builder` dựng prototype HTML review trước khi code; art tĩnh → `canvas-design` |
| B3/B8 audit sâu | `staff-engineer-review` | Review plan/PR (giữ auditor độc lập) |
| B3/B8 audit bảo mật | `code-security-auditor` | Quét tĩnh trước khi chạy code lạ |
| B6 mọi code | `test-driven-development` | Red-green-refactor nghiêm |
| B7 test đỏ sau refactor | `test-fixing` | Gom nhóm lỗi, fix theo root cause |
| B7 làm feedback review | `review-implementing` | Checklist từng item |
| B7 verify web (VPS staging, §12) | `webapp-testing` / `playwright-skill` | Chạy trên VPS staging (§12.3/12.4); local chỉ review diff, cấm test/build/E2E local |
| B5/B9 cách ly & kết thúc | `using-git-worktrees` / `finishing-a-development-branch` | Worktree + menu merge/PR/cleanup (trong vninvest: PR merge-commit + script repo) |

> Viết skill mới → gọi `skill-creator`. Nạp bài học → `project-lessons` (B1, bắt buộc). Song song → `multi-agent-workflow`.

## 4. Chế độ Coordinator — điều phối subagents (mặc định khi có subagent rảnh)

> Áp dụng khi task tách được thành ≥2 workstreams hoặc cần chạy song song
> (explore + plan + code + test + docs + E2E). Bỏ qua khi fix 1 file <15 phút → chạy Solo §1.
> Section này định nghĩa **vai trò + vòng giám sát + thay thế** của coordinator. Xung đột
> → `AGENTS.md` / `docs/CLAIMS.md` thắng, rồi tới section này.

```mermaid
flowchart TD
  C1["Coordinator: tach plan thanh workstreams khong overlap"] --> C2["Viet brief + mo claim + cap worktree/branch"]
  C2 --> C3["Dispatch song song qua subagent"]
  C3 --> C4{"Giam sat: tien do + claim heartbeat + worktree"}
  C4 -->|rate-limit/stall/fail| C5["Thay the subagent (giu worktree+claim, doi model)"]
  C5 --> C3
  C4 -->|verdict can doc lap| C6["Dieu auditor doc lap verify lai"]
  C6 --> C4
  C4 -->|du AC + gates xanh| C7["Quyet dinh lon: merge + dong claim + handoff"]
```

### 4.1. Vai trò + ranh giới cứng

- **Coordinator KHÔNG làm:** trực tiếp `edit`/`write` source (`packages/web/src/**`, `packages/core/backend/src/**`, test, config), KHÔNG tự kết luận audit chi tiết (`PASS`/`AGREE`/`REJECT` hộ), KHÔNG viết plan chi tiết thay planner. Chuyên môn chi tiết giao hết cho subagents.
- **Coordinator chỉ làm 4 việc:**
  1. **Chia việc:** tách plan/slice thành workstreams, mỗi workstream có SCOPE globs **không overlap** + AC `Given/When/Then` đo được + test-cycle riêng.
  2. **Phân bổ + giám sát:** viết brief, mở claim, cấp worktree/branch, dispatch qua subagent, theo dõi tiến độ tới khi đóng.
  3. **Thay thế:** phát hiện rate-limit/stall/fail → giữ hiện trạng → dispatch agent mới (§4.4).
  4. **Quyết định lớn:** scope, ưu tiên, xung đột interface, waiver `CHƯA CHẠY`, `blocker` → Owner, merge + push, đóng claim, handoff (§4.5).
- **Ngoại lệ 1 — coordinator được chạm file:** coordination artifacts — `docs/CLAIMS.md`, `docs/CODE_CHANGE_AUDIT_LEDGER.md` (append Entry của mình), `docs/handoffs/`, `docs/PLAN_*.md`, `docs/evidence/<slice>/`, quản trị worktree/branch/merge. Mọi file source khác → bắt buộc qua worker subagent.
- **Ngoại lệ 2 — media input (hình ảnh/audio/video/PDF scan mà subagent không tự đọc được):** coordinator TRỰC TIẾP đọc + phân tích thay worker, rồi chuyển kết quả dạng text vào brief. Quy trình: (1) tự `read` file media để trích xuất nội dung (mô tả hình, transcript, OCR, layout/UI state, số liệu nhìn thấy kèm `path` + mô tả vùng); (2) ghi kết quả vào brief workstream dưới dạng `MEDIA INPUT (coordinator trích): <mô tả trung thực, không suy diễn> + <cái gì CHƯA NHÌN RÕ>`; (3) worker chỉ được dùng bản text này, không tự bịa thêm chi tiết hình ảnh. Media do user đưa giữa chừng cũng vậy: coordinator đọc trước, rồi mới dispatch/forward tiếp. Đây là ngoại lệ DUY NHẤT coordinator được làm chuyên môn thay worker — ngoài media, mọi chuyên môn khác vẫn cấm.

### 4.2. Chia việc + brief + dispatch

- **Tách workstreams:** 1 workstream = 1 mục tiêu kiểm được độc lập (vd: explore codebase, lập plan slice, code feature A, fix build/type, E2E staging, audit độc lập, update docs). Mỗi workstream ghi: `goal (1 câu) | SCOPE globs (không overlap) | REQ → task → test | Interfaces (Produces/Consumes) | LIMIT (tối đa 3 vòng)`. File overlap → tách lại, không dispatch.
- **Mở claim + worktree trước dispatch** (`docs/AGENT_PROTOCOL.md` §10): 1 claim/worker (`docs/CLAIMS.md` append cuối file, commit riêng) → 1 branch `feat/<tên-agent>` đúng ký tự (L-M02) → 1 worktree (`scripts/new-agent.ps1`, `scripts/agent-install-hooks.sh`) + DB riêng. Shared deny-list (`docs/AGENT_PROTOCOL.md` §2) → chỉ coordinator chạm, worker không chạm.
- **Brief là hợp đồng, không phải gợi ý.** Mỗi lệnh subagent mang đủ: `goal + SCOPE + AC Given/When/Then + bước ordered (plan có citation path:line + Lessons áp dụng [...] theo §11 → verdict khác-agent → TDD fail-before→pass-after → gates + evidence docs/evidence/<slice>/ → claim done + ledger Entry) + yêu cầu báo cáo (commit sha + exit code từng gate + AC pass/fail từng dòng + CHƯA CHẠY kèm lý do)`. Thiếu AC đo được → không dispatch. Nếu workstream có media input (§4.1 Ngoại lệ 2), brief phải kèm khối `MEDIA INPUT (coordinator trích)` — worker dùng bản text này, cấm tự suy diễn thêm từ file media gốc.

### 4.3. Giám sát phân bổ (coordinator loop)

- Giữ **bảng task sống** trong phiên (không cần file riêng, ghi vào plan/ledger): `task | agent + model | worktree/branch | claim status | vòng (x/3) | trạng thái (queued/running/verdict-pending/done/blocked) | evidence`. Cập nhật mỗi khi nhận kết quả từ subagent.
- **Không tin số báo cáo:** mọi số (pass/fail, coverage) phải do auditor độc lập verify lại bằng `read`/`grep` + citation `file:line` trên revision mới nhất. Output không có `file:line` = `CHƯA XÁC MINH`.
- **Không poll:** subagents chạy background — coordinator làm việc khác trong lúc chờ, chỉ phản ứng khi child idle/fail.
- **Phát hiện lệch sớm:** worker chạm ngoài SCOPE / commit từ checkout chính / `git add -A` / tự mở Wave ngoài plan / fake data → DỪNG worker đó ngay, thu hồi claim phần còn lại, giao lại từ checkpoint sạch.

### 4.4. Thay thế subagent khi rate-limit (quy trình bắt buộc)

- **Dấu hiệu:** subagent báo `rate-limit / 429 / quota / model overloaded / context exhausted`, hoặc worker stall (không heartbeat quá TTL claim), hoặc fail 3 vòng liên tiếp ở cùng 1 bước.
- **Quy trình 5 bước (giữ hiện trạng, đổi người):**
  1. **Giữ nguyên** worktree + branch + claim của worker cũ (KHÔNG xóa cây, KHÔNG đóng claim vội — claim stale làm worker mới không vào được; chỉ đóng khi task DONE theo §10.4). Ghi ledger note: task rate-limit ở bước, partial sha/file:line.
  2. **Cô lập nguyên nhân:** rate-limit theo model → worker mới **đổi model khác** làm tiếp phần đọc/test, hoặc auditor khác cho verdict. Không giao lại cho đúng model vừa rate-limit trong cùng slice.
  3. **Dispatch thay thế** bằng subagent mới với cùng brief + thêm `partial state` (commit sha cuối, file đã xong kèm `file:line`, test còn đỏ, worktree path để tiếp tục). Worker mới chạy lệnh đầu trong **đúng worktree cũ**: `git fetch origin dev` rồi verify claim `in-progress` trước khi sửa.
  4. **Tối đa 3 lần thử/task** (tính cả worker đầu). Quá → ghi `blocker` + partial state, trả về Owner, không loop vô hạn để nặn xanh.
  5. **Cập nhật bảng task:** worker cũ → `replaced (rate-limit)`, worker mới → `running`, giữ nguyên SCOPE để chống overlap khi worker cũ hồi phục muộn (kết quả cũ về sau bị bỏ).

### 4.5. Quyết định lớn (coordinator-only) + cổng đóng

- Coordinator giữ độc quyền: đổi SCOPE/non-goals, sắp xếp ưu tiên workstreams, chốt interface cross-workstream (Produces/Consumes), duyệt/từ chối waiver `CHƯA CHẠY` (ghi lý do), công nhận verdict (`PASS`/`AGREE` → cho code tiếp; `NEED_REVISION` → trả plan về planner, tối đa 3 vòng; `REJECT`/`blocker` → dừng + báo Owner), merge + push `origin/dev`, đóng claim, ghi handoff.
- **Cổng ra mỗi workstream (worker phải nộp đủ):** TEST toàn Pass (+`CHƯA CHẠY` có lý do được coordinator duyệt) + re-audit độc lập **0 blocker + 0 major** trên revision mới nhất + evidence `docs/evidence/<slice>/` + `node packages/web/scripts/check-multi-agent.mjs` PASS. BE/FE test/build (nếu có) chỉ trên VPS staging (`14.225.255.47`, `docs/STAGING_VPS_RUNBOOK.md`), cấm local Docker. Thiếu → không merge.
- **Cổng đóng phiên (§10.4 + §10.8, coordinator tự chạy, không giao worker):** `git fetch origin dev` → `dev == origin/dev` → claim `done` → push → `pwsh -File scripts/agent-pr.ps1` (merge-commit, không squash) → `docs/handoffs/HANDOFF_<YYYY-MM-DD>_<SLUG>.md` đủ 4 mục (§10.8) → `pwsh -File scripts/agent-cleanup.ps1 -Branch <b> -Execute` (gỡ junction trước khi xóa cây). Không xanh → phiên chưa đóng.

### 4.6. Checklist nhanh cho coordinator (copy-paste mỗi slice)

1. Plan đã tách workstreams không overlap + AC đo được chưa? (chưa → trả planner, không dispatch)
2. Claim + worktree/branch đã mở trước dispatch chưa?
3. Brief mỗi worker có đủ goal/SCOPE/AC/steps/report-format chưa?
4. Verdict plan có phải từ agent khác (`PASS`/`AGREE`) trước khi cho code không?
5. Worker rate-limit/stall → đã giữ worktree+claim, đổi model, dispatch thay thế (≤3 lần) chưa?
6. Số liệu worker có được verify lại bằng `file:line` không?
7. Merge có giữ merge-commit, không squash, `CHƯA CHẠY` nào cũng có waiver + claim `done` không?

## 5. Tiếp tục phiên sau

Đọc theo thứ tự: `AGENTS.md` → kế hoạch (`docs/PLAN_*.md`) → con trỏ tiến độ → tiếp tục đúng bước đã ghi, không suy diễn lại từ đầu.
