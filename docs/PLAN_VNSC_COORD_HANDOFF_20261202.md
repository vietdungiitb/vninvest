# PLAN — coord-handoff: bổ sung HANDOFF vào checklist kết thúc phiên (2026-12-02)

Slice `coord-handoff`, agent `coord-handoff`, branch `feat/coord-handoff` từ `origin/dev 8ba35901d`
(worktree `D:/Mujoco Projects/wt/coord-handoff`). Owner ủy quyền (session 2026-12-02, tiếp nối
"làm hết cho xong"): checklist kết thúc phiên thiếu mục HANDOFF nên agent bỏ qua journal/handoff/dọn dẹp.

## Vấn đề (đã kiểm chứng, file:line thật)

- `docs/AGENT_PROTOCOL.md:239-247` (§9 "Danh sách tự kiểm trước khi kết thúc phiên", 7 mục):
  KHÔNG có journal (Entry), KHÔNG có handoff file, KHÔNG có dọn worktree/DB, KHÔNG có PR.
- `docs/AGENT_PROTOCOL.md:365-386` (§10.8) ĐỊNH NGHĨA 4 việc bắt buộc (journal/handoff/claim-close/dọn)
  nhưng nằm trong prose SOP — agent tick §9 thì không thấy.
- `.opencode/skills/workflow-dev-loop/SKILL.md` B9 (`git diff` + `grep B9`): có Entry + PR +
  cleanup script, KHÔNG có handoff file.
- Quy ước handoff có thật: `docs/handoffs/HANDOFF_<YYYY-MM-DD>_<SLUG>.md` (vd 2026-11-25).
- Không doc nào khác phụ thuộc vào số mục §9 (`grep` §9 chỉ ra self-ref + các §9 của doc khác).

## Lessons áp dụng: [L-001, L-002, L-003, L-005, L-T01, L-F04, L-V01, L-V02]

MANDATORY CHECKLIST:
- [ ] Claim (legacy + remote) TRƯỚC dòng code đầu, branch `feat/coord-handoff`
- [ ] Không chạm deny-list (AGENT_PROTOCOL.md + skill KHÔNG nằm trong deny §2 — verify bằng gate)
- [ ] §9: append 4 mục (Entry + handoff + dọn worktree/DB + PR), KHÔNG sửa 7 mục cũ
- [ ] Skill B9: thêm 1 dòng handoff file, giữ nguyên còn lại
- [ ] EOL đúng blob; numstat khớp; commit message ghi CHƯA CHẠY
- [ ] `--no-verify` chỉ khi gate chặn vì row cũ (deny uy quyền) — lần này KHÔNG cần nếu gate sạch

## Scope (B5 claim)

`docs/AGENT_PROTOCOL.md` (§9 append), `.opencode/skills/workflow-dev-loop/SKILL.md` (B9 +1 dòng),
`docs/PLAN_VNSC_COORD_HANDOFF_20261202.md` (file này), `docs/evidence/coord-handoff/AUDIT_PLAN_20261202.md`,
`docs/CLAIMS.md` (append), `docs/CODE_CHANGE_AUDIT_LEDGER.md` (Entry 760).

## Bàn giao (sau B8 PASS)

claim `done` → push từ VPS (hook xanh) → PR → merge → claim `released` + dọn worktree.
Rollback: revert 1-2 commit docs (không runtime).
