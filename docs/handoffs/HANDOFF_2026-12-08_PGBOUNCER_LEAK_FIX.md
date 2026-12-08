# HANDOFF 2026-12-08 — Fix PgBouncer leak (staging 500s)

- Trạng thái: XONG, đã deploy staging verify xanh. PR evidence: #730
  (`feat/pgbouncer-loop-evidence` → `dev`, chỉ docs).
- Fix code: `dc49db348` đã nằm trên `origin/dev` (merge --ff-only từ
  `feat/pgbouncer-leak-fix`, branch đã xóa local + origin).
- Root cause + bằng chứng: `docs/VPS_STAGING_PGBOUNCER_DIAG_20261208.md`
  (trên PR #730). Vòng loop: `docs/LEDGER_PGBOUNCER_FIX_20261208.md` (trên PR #730).
  Plan: `docs/superpowers/plans/2026-12-08-pgbouncer-connection-leak-fix.md` (trên PR #730).
  Ledger repo: Entry 763 (trên PR #730, chưa merge).
- Số liệu cuối: PgBouncer FD 764 → phẳng ~91-108; `max_client_conn` = 0;
  beat/worker RestartCount = 0; 18/18 test xanh; `deploy-staging.sh --verify` exit 0.
- Việc còn lại (tùy chọn): merge PR #730; soak dài 1-2h nếu muốn chắc;
  `401 /api/v1/entitlement` lành tính (fallback free), không cần fix;
  từ nay mở PR thay vì push thẳng `dev` (deviation vòng này đã ghi ở Entry 763).
