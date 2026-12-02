# HANDOFF — price-adj-simplify: chot phien 2026-12-02 (PM thay Owner)

## 1. Trang thai luc viet handoff (truoc push/PR)

- Branch: `feat/price-adj-simplify`, base `origin/dev @ 13c7b389d` (base == origin/dev moi nhat, khong can rebase).
- Commits: `b7dc16ef2` (claim in-progress + S0-S5 code/data) → `4dd6ceef5` (contract test S4 + reanchor command)
  → `5c18aa971` (shard song song) → `0353f48a` (docs UAT + PLAN §2b) → `7bea3088` (ledger 753)
  → +2 commit tiep theo: claim done + ledger 754 + handoff nay.
- Claim `price-adj-simplify`: `done`. Khong cham 10 file shared (xac minh: 18 file deu thuoc market_data/chartAdapter/docs).
- Chua push/PR/merge/deploy luc viet — PM thuc hien ngay trong phien nay theo §4.

## 2. Viec da xong + minh chung (causal chain day du)

1. **Root cause** (`docs/AUDIT_ADJ_CLOSE_SIMPLIFY_20261201.md`): `cafef|anchor_provider` 519.979 dong O/H/L raw + close adjusted (sai −49,56%, VD VIC 2025-11-06);
   `vnbroker_fallback|anchor_provider` 1.423.281 dong lech +5–27% (anchor CafeF cu). Khong phai double-adjust (median adj/provider = 1.0000).
2. **Fix cuoi**: `reanchor_all_to_provider.py` — ghi truc tiep O/H/L/C tu VCI/KBS (`adj_factor=1`), `raw_close` giu tham chieu.
   4 shard × ~313 ma: planned 418.238/118.394/403.964/105.421 = **1.045.017 dong**; uncovered am (provider tra thua, khong thieu).
3. **Verify**: 20 ma thanh khoan 75.204 dong dry-run `planned=0` (khop 100%); VIC bar hop le, payload het `adj_factor`/`raw_close`.
4. **Test**: targeted 11/11 OK; vitest 9/9 OK; full BE patch `3910/59F/235E/7skip` vs baseline `3904/59F/235E/7skip`,
   tap FAIL/ERROR sort-diff **rong ca 2 chieu** ⇒ 0 regression. FE jest `7F/289P` pre-existing (`authLoginSchema.js` khong ton tai tai base).
5. **Backup/rollback**: `market_data_cafef_ohlc_backup_20261201` (519.979), `market_data_provider_anchor_backup_20261202` (4.610.293);
   rollback: `manage.py reanchor_all_to_provider --rollback-sql`. Chi tiet: `docs/evidence/price-adj-simplify/UAT_STAGING_20261202.md`.

## 3. Ton tai da biet (khong chan merge)

- 5.024/4.610.294 dong (0,11%) con vi pham bat bien: du lieu goc provider (ma kem thanh khoan, O=H=L nhung close lech)
  hoac dong khong provider phu (giu nguyen, khong bia gia). `factor_close_mismatch` da bien mat.
- `unmapped_cafef` giu `adj_close=NULL` theo thiet ke. 13 dong provider tu tra O/H/L khong bao close (COM/SSC/TRA/DC4/VIC 2006–2011).

## 4. Runbook push → merge → deploy (PM chay trong phien nay)

1. Bundle branch → VPS → fresh worktree + node_modules → chay that: `check-multi-agent.mjs`, `pre-push-gate.mjs`,
   `manage.py check` (container), targeted BE tests.
2. Push tu VPS (hook chay that) → `gh pr create` (Windows) → `gh pr merge --merge` (Owner uy quyen dua code len dev).
3. Tren VPS: `bash scripts/deploy-staging.sh` (rebuild ca BE+FE) → smoke: VIC 2025-11-06 bar + targeted tests + `check_price_integrity`.
4. Don: `git worktree remove` local, `git branch -D` local, `gh` xoa remote branch (merge --delete-branch),
   xoa `/opt/wt-price-adj` + worktree tam + container scratch (mat khi redeploy).
5. Tuyen bo chot phien trong chat (ket qua deploy/smoke). Neu smoke do: mo branch fix-forward, khong sua dev truc tiep.

## 5. Phien sau can biet

- Code tren `dev` sau merge: `_display_ohlc` + `_serialize_price_point` (khong `adj_factor`/`raw_close`),
  4 command (`rescale_cafef_ohlc`, `reanchor_provider_cohort`, `reanchor_all_to_provider`, `fill_missing_adj_close`),
  `chartAdapter.js` khong scale, 3 test files cap nhat + 1 file moi.
- DB staging da re-anchor (persist qua redeploy). De chay lai: backup tables con nguyen.
- Bai hoc cong cu: PowerShell .NET doc file CRLF lech 51.030 byte vs git (strip CR) — sua file lon/mixed-encoding
  bang Git-Bash `sed` theo so dong + `git grep` kiem chung, khong dung .NET IO.
- Pre-push gate local FAIL la do thieu toolchain (moi truong), khong phai loi code — da doi chieu that tren VPS.
