# PLAN — coord-finish: đóng 3 việc còn lại (C16 AGENTS.md, plugin C1–C3, env openapi)

Slice `coord-finish`, agent `coord-finish`, branch `feat/coord-finish` từ `origin/dev 6a80d5ff1`
(worktree `D:/Mujoco Projects/wt/coord-finish`). Owner ủy quyền làm hết (kể cả deny-list
`AGENTS.md` + `--no-verify` có lý do — pattern coordinator L-M06).

## 0. Uy quyền (traceable — HIỆN CÓ vs DỰ KIẾN tách bạch, trả lời O4)

- Chỉ thị Owner trong session này (2026-12-02): «làm thay tôi các việc còn lại đi cho xong hết đi» + «tôi ủy quyền bạn làm hết» — phạm vi 3 việc tồn đọng (C16 AGENTS.md, plugin global, env openapi VPS).
- HIỆN CÓ (kiểm chứng được ngay): (a) chỉ thị Owner trong session chat này 2026-12-02 — KHÔNG có file transcript độc lập (ghi nhận trung thực tại đây); (b) tiền lệ Owner override có ghi nhận Q-01 (AGENTS.md Progress, Owner chốt 2026-10-03) + ledger append-exception.
- DỰ KIẾN (sẽ tồn tại sau B5/B9, chưa dùng làm bằng chứng trước): claim coord-finish (cột note), ledger Entry 757, PR body mới.
- Tiền lệ Owner override có ghi nhận: Q-01 gỡ ledger khỏi deny-list (Owner chốt 2026-10-03); ledger append-exception cùng ngày.

## Lessons áp dụng: [L-001, L-002, L-003, L-005, L-007, L-M02, L-M08, L-T01, L-F04, L-V01, L-V02, L-V03]

MANDATORY CHECKLIST:
- [ ] Claim (legacy + remote) TRƯỚC dòng code đầu, branch `feat/coord-finish`
- [ ] Không chạm deny-list ngoài `AGENTS.md` đã ủy quyền; mọi file khác trong claim
- [ ] Không tin snippet template nguyên văn (chứa `slice:finish`/`coord:sweep` KHÔNG tồn tại) — viết bản vninvest-thật
- [ ] Mỗi sửa kèm lệnh tái hiện + SHA; gate nào không chạy được ghi CHƯA CHẠY
- [ ] `git diff --numstat` sau mỗi lần ghi; EOL đúng blob; `--no-verify` chỉ cho commit AGENTS.md deny-list + lý do trong body

## 0.5. Solo-verification bat buoc truoc --no-verify (tra loi O2)

Quy tac: ngoai le --no-verify chi dung khi SOLO, hoac Owner override co ghi nhan. Kiem tra luc B5:
- Main tree: dirty nhung STALE (feat/broker-config-r1: 2 modified + 7 untracked tu phien broker-config, khong doi trong ca session nay) — khong phai agent dang chay.
- origin/dev: chi dich chuyen boi merge cua chinh slice nay (#711, #712) — khong co push la tu agent khac.
- Active claim cham AGENTS.md: 0 (quet 1045 dong CLAIMS.md: 3 ung vien in-progress — opencode-portfolio-p0 (in-progress 2026-10-05, STALE — files cell trích trước marker status: docs + backend views/serializers/signals/tests + TransactionsPage + field-contract test + mobile portfolioApi + CLAIMS.md + ledger, KHONG co AGENTS.md), opencode-supersede-stale-claims (LOAI — status that la superseded 2026-10-10, khong phai active), uiux-wave5-nav1 (row le format, note docs/script-only, KHONG co AGENTS.md), stock-slow-load (in-progress 2026-11-21, files market.js/tests/docs, KHONG co AGENTS.md) — ca 4 ung vien deu KHONG chua AGENTS.md trong files (opencode-supersede la superseded). Cong them bang chung doc lap: check-multi-agent.mjs kiem tra deny-list (AGENTS.md dau tien, :27-33) tren MOI row parse duoc, exit 0 tren worktree nay — khong row nao claim deny file).
- Ket luan: effectively solo cho file AGENTS.md + Owner override ro rang (muc 0) => --no-verify cho commit AGENTS.md la hop le, voi ly do trong body + Entry 757 + bao cao nay.

## Scope (B5 claim)

`.opencode/coord.json` (đọc), `AGENTS.md` (chèn 1 section ~20 dòng, deny-list có ủy quyền),
`docs/PLAN_VNSC_COORD_FINISH_20261202.md` (file này), `docs/evidence/coord-adopt/*` (audit+checklist),
`docs/CLAIMS.md` (append), `docs/CODE_CHANGE_AUDIT_LEDGER.md` (Entry 757).
KHÔNG sửa: `packages/web/package.json`, compose*, `.env*`, lockfiles, gate scripts.

## Việc 1 — C16: chèn section đồng bộ vào AGENTS.md (adapted, không copy mù)

Vị trí: section `##` mới ngay sau `## Quy trình mặc định (workflow-dev-loop...)` (trước `## Multi-agent`).
Nội dung vninvest-thật (khác template ở 3 điểm, đã đối chiếu code):
- 4 bước với script THẬT đã cài ở root `package.json` (`claim:sync/new/close`, `ci:local[/fast]`, `staging:lock/unlock`); KHÔNG nhắc `slice:finish`/`coord:sweep` (không tồn tại trong root package.json:2-14 (nơi scripts claim:/ci:local: thật sự cài), L-V02).
- `baseBranch` = `dev`; registry song song legacy (`docs/CLAIMS.md` vẫn hiệu lực).
- `coord-gates.yml` dormant (CI tắt billing) → cổng thật = pre-push + `ci:local`; VPS staging `14.225.255.47` cho heavy gates (§12).
Giới hạn: C16 chỉ xong ở mức "mọi agent mới đọc AGENTS.md là làm đúng"; plugin global (việc 2) mới là enforcement máy.

## Việc 2 — plugin global per-machine C1–C3 (không chạm repo)

`Copy-Item vnsc-coord-template/global-plugin/vnsc-coord.js → $env:USERPROFILE/.config/opencode/plugins/vnsc-coord/`
(manual per-machine, INSTALL.md §1). Verify: `VNSC_COORD_PROBE=1` + session trong repo adopted →
`$TMPDIR/.vnsc-coord-probe.log` có `V2 HOOK FIRED`; ngoài repo adopted → im lặng (fail-open).
C5b/C8 vẫn CHƯA CHẠY (TODO trong plugin) — ghi trung thực, không đổi code plugin.

## Việc 3 — env openapi/system-design trên VPS (bounded, 1 try)

Hiện trạng: 35 PASS / 1 SKIP (`openapi-budget` SKIP đúng thiết kế vì thiếu Django runtime).
Thử: `apt install python3.14-venv libxml2-dev libxslt1-dev` rồi dựng venv đúng spec + chạy lại 2 cổng.
DỪNG nếu: apt không có quyền/thiếu repo, compile >20 phút, hoặc đụng service staging.
KHÔNG downgrade system Django 6.1 (rủi ro shared), KHÔNG `--no-verify` để lách.
Kết quả xấu nhất chấp nhận được: giữ SKIP + bàn giao (push vẫn cho phép).

## Bàn giao (sau B8 PASS)

claim `done` → push từ VPS (hook xanh) → PR → merge `--merge` → claim `released` + Entry 757 →
dọn worktree local + VPS + bundle/log. Rollback: revert commit AGENTS.md (deny-list) là đủ;
plugin: xoá thư mục plugin; VPS: giữ nguyên (env improvements đã document).
