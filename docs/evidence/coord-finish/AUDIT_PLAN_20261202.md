# AUDIT plan coord-finish — 3 vòng (auditor độc lập, read-only)

Plan: `docs/PLAN_VNSC_COORD_FINISH_20261202.md` — đóng 3 việc tồn đọng (C16 AGENTS.md,
plugin global per-machine, env openapi VPS). Base `origin/dev 6a80d5ff1`.

## Vòng 1 — NEED_REVISION (3 objection, auditor độc lập)

- **O1**: plan viện dẫn "Owner ủy quyền + `--no-verify`" nhưng thiếu file:line bằng chứng (chat
  không phải tài liệu); `AGENT_PROTOCOL.md:29,35` chỉ cho coordinator sửa khi merge.
- **O2**: `--no-verify` chỉ hợp lệ khi solo — plan thiếu yêu cầu verify solo
  (`git status` main tree + grep CLAIMS) trước khi dùng.
- **O3**: dẫn sai chỗ scripts (`repo-scripts/` thay vì root `package.json:2-14`).

## Vòng 2 — NEED_REVISION (3 objection mới)

- **O1 (vòng 1)**: vẫn viện dẫn bằng chứng "đã ghi nhận" chưa tồn tại (claim note, Entry 757,
  PR body mới) — phải tách HIỆN CÓ vs DỰ KIẾN. O2/O3 vòng 1 đã sửa (solo check + citation).
- **O2 (mới)**: đếm thiếu active claim (bỏ sót safe04-pav, adminui-w17, staging-vps-proxy).
- **O3 (vòng 1)**: vẫn còn chữ `repo-scripts` (fix bằng inline node bị PowerShell ăn backtick).

## Vòng 3 — PASS (0 blocker + 0 major)

- O4 fixed: §0 tách HIỆN CÓ (chat directive, thừa nhận KHÔNG có transcript + tiền lệ Q-01 thật)
  khỏi DỰ KIẾN (claim/Entry 757/PR body ghi rõ chưa tồn tại).
- O5 fixed: §0.5 liệt kê đủ 4 ứng viên + trích files cell portfolio-p0 + viện dẫn gate deny-check exit 0.
- O3 fixed: không còn chữ `repo-scripts` (fix bằng file script, tránh quoting trap).
- Không phát sinh objection mới.

## Khắc phục đã áp dụng vào plan (v2 → v3)

Claim `coord-finish` + branch `feat/coord-finish`; solo-verification trước `--no-verify`;
AGENTS.md insert adapt từ snippet (bỏ `slice:finish`/`coord:sweep` không tồn tại);
plugin cài máy này + verify load; env VPS: symlink python, pip packages, deploy tools,
venv đúng spec (kẹt lxml/xmlsec — chấp nhận SKIP theo thiết kế gate).

## Vòng 4 — NEED_REVISION (3 objection, auditor độc lập; đã sửa hết trước push)

- **O1**: Entry 757 hứa ở plan nhưng chưa tồn tại trong diff (diff mới 4 file) — deny-list change không ledger = thiếu traceability. → ĐÃ SỬA: Entry 757 đã prepend vào ledger (commit riêng, trong diff push).
- **O2**: plan mâu thuẫn 3-vs-4 ứng viên; bỏ sót safe04-pav/adminui-w17/staging-vps-proxy; thiếu log gate. → ĐÃ SỬA: §0.5 viết lại bằng parser y hệt gate (2 active: stock-slow-load sạch + coord-finish tự thân uy quyền) + trích files cell portfolio-p0 + fate từng legacy row + log gate thật (`check-multi-agent.mjs` exit 1 với ĐÚNG 1 lỗi deny là claim uy quyền của slice; 0 lỗi deny thứ hai).
- **O3**: `docs/claims/coord-finish.json` untracked phải giữ nguyên khi push. → ĐÃ SỬA: guard `KHÔNG git add -A` ghi rõ trong B9 plan; VPS worktree không hề có docs/claims/ (bundle chỉ gồm tracked).
- Verdict vòng 5 (final, sau sửa): CHỜ — xem mục Verdict vòng 5 bên dưới.
