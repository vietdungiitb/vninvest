# AUDIT PLAN coord-adopt — vòng 1 (auditor độc lập, read-only)

- Plan: `docs/PLAN_VNSC_COORD_ADOPT_20261202.md` (v1, worktree `wt/coord-adopt` @ `origin/dev 13c7b389d`)
- Auditor: subagent độc lập (`ses_dcb3ec7aeffeaWXgDQa4MEnsjD`), chỉ đọc.

## Verdict vòng 1: NEED_REVISION

- **O1 — C16 PASS giả:** `INSTALL.md:34-36` + `CHECKLIST.md:21` bắt buộc `AGENTS.md` có 4 bước; plan v1 §2 ghi C16 PASS "không cần AGENTS.md" trong khi §5 hoãn đúng (deny-list). → Sửa: C16 = CHƯA ĐẠT, chuyển coordinator (+ 7 nguồn Q-01).
- **O2 — CI-gate vô hiệu:** Actions tắt billing (`.github/workflows-disabled/`, chỉ `secret-scan.yml` active) nên `coord-gates.yml` dormant; plan v1 gọi "CI chặn" (C7) không thi hành được. → Sửa: cổng thật = pre-push + `coord-ci-local`.
- **O3 — coord.json thiếu VPS:** `repo-config/coord.json:26-30` có `vps.host/protectedPaths`; plan v1 §4.1 bỏ trống. → Sửa: `vps.host = 14.225.255.47`, `protectedPaths = ["/opt/vninvest"]`, F-05 tripwire.
- **O4 — Mâu thuẫn branch:** plan v1 §5 "không tạo `vnsc-claims` tới khi B7 xanh" vs §6 B5 `claim:new` tạo CAS ngay. → Sửa: branch tạo ngay ở B5, B7 kiểm chứng.
- **O5 — Merge hooks underspec:** thiếu thứ tự/exit-capture/verify hooksPath (quy tắc `.githooks/pre-commit:63-65` cấm `|sed` nuốt exit). → Sửa: giữ nguyên vninvest + append coord cuối, capture exit tường minh, verify `core.hooksPath`.
- Điểm đạt (giữ nguyên): đủ B2; SCOPE né deny-list (root `package.json:1-8`); C1–C3/C5b/C8 = CHƯA CHẠY trung thực (`global-plugin/vnsc-coord.js:3-4,42-43,47` TODO).

## Khắc phục (v2, cùng phiên)

O1 → §2 C16 viết lại = CHƯA ĐẠT + §5 ghi rõ chuyển coordinator. O2 → §2 C7 + §4.7 ghi dormant + cổng thật. O3 → §4.1 thêm vps staging. O4 → §5 đính chính tạo ở B5. O5 → §4.3 chi tiết merge + verify. `git diff --numstat` sau sửa: chỉ file plan untracked (??), 0 tracked-modified — không rủi ro L-T01.

## Vòng 2 — Verdict: PASS (B4 đồng thuận, đủ điều kiện sang B5)

Re-audit cùng auditor (`ses_dcb3ec7aeffeaWXgDQa4MEnsjD`): O1–O5 fixed hết, không objection mới. Sang B5 (claim `coord-adopt`, commit riêng `bacd2b88b`) → B6.
