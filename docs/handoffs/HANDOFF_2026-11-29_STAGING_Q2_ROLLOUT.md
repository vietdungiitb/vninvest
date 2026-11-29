# HANDOFF — Deploy staging + Q2 recovery toàn sàn (2026-11-29)

- **Phạm vi:** sau `HANDOFF_2026-11-29_MASTER_PLAN_CODE_COMPLETE.md`. Phiên này đưa code Master Plan lên staging thật và thực hiện recovery dữ liệu ATC theo ủy quyền kỹ thuật toàn quyền của Owner.
- **Branch/commit:** `dev` @ `168bb9d0e` (sau PR #646, #647, #648, #649, #652). `main` @ `35a588e66` (chỉ nhận file handoff này).
- **Trạng thái:** `done` cho deploy + recovery; `blocker/ticket riêng` cho backfill tick; `CHƯA ĐẠT` cho full BE suite.
- **VPS:** `14.225.255.47` · `https://docker.edusuccess.vn` · repo `/opt/vninvest` (branch `dev`).

## 1. Kết quả deploy staging (Q8)

- Baseline trước deploy: API `metric=market` trả `cvd_source='whale_fallback_only'`, `coverage_ratio=0`, `data_quality='degraded'`; 88.620 bucket giữ default sau migration C1/C2 — `docs/evidence/market-data-integrity/STAGING_POST_DEPLOY_VERIFY_20261129.md:7-10`.
- `bash scripts/deploy-staging.sh` (không `--verify`, vì flag đó chỉ kiểm tra): core-api/beat/worker rebuild image `vninvest-core-api:cutover`, healthy, không crash-loop. Bằng chứng: `STAGING_POST_DEPLOY_VERIFY_20261129.md:12-16` · Entry 718.
- Materialize lại 4 mã canary → API trung thực: VIC 0,4633 · FPT 0,1153 · VNM 0,2965 · VHM 0,3647, đều `partial_tick` — `STAGING_POST_DEPLOY_VERIFY_20261129.md:22-30`.

## 2. Hotfix pgbouncer (PR #648)

- `recover_whale_auction_canonical --dry-run` v1 lỗi `psycopg2.errors.InvalidCursorName`: `.iterator()` dùng server-side cursor, pgbouncer transaction pooling không giữ. Sửa sang `list(candidates)` + regression test patch `QuerySet.iterator` — `Q2_CANARY_RECOVERY_20261129.md:14-17`.

## 3. Recovery ATC (Q2) — canary rồi toàn sàn

- Snapshot rollback 4 bảng `*_bk_q2_20261129` + `*_bk_q2full_20261129` (50.984 whale rows) trước mọi ghi/xóa — `Q2_FULL_ROLLOUT_20261129.md:6-9`.
- Canary: dry-run 73/63/57 → execute đúng số, chạy lại xóa 0 (idempotent), skew khung 14:00 từ 93–95% xuống 44–60% — `docs/evidence/market-data-integrity/Q2_CANARY_RECOVERY_20261129.md:19-32` · Entry 720.
- Toàn sàn: dry-run **4.846/50.984 (9,5%)** → execute khớp 100% — `Q2_FULL_ROLLOUT_20261129.md:10`.
- `I-3` toàn cục (khung nghiêm `14:30:01–14:59:59 ICT`) = **0 row**; 24 row biên `14:30:00` thuộc `CONTINUOUS` theo `session_phase.py` → không vi phạm — `Q2_FULL_ROLLOUT_20261129.md:12-15`.
- Materialize lại 46 ngày / 3.609 cặp `(symbol,date)` / 240 mã. Bộ đếm báo `fail=35` là lỗi grep (stderr log JSON), chẩn đoán trực tiếp `2026-10-05` (100 mã) và `2026-11-23` (144 mã) đều `errors=0` — `Q2_FULL_ROLLOUT_20261129.md:17-23`.
- Không dùng `--chain`, không backfill DNSE, không đụng repo widget.

## 4. Gate & bằng chứng

- `pre-push-gate`: **36 PASS / 0 SKIP / 0 FAIL** ở mỗi PR (#646, #647, #648, #649, #652); `check-multi-agent` 0 lỗi.
- Bằng chứng repo: `docs/evidence/market-data-integrity/{STAGING_POST_DEPLOY_VERIFY,Q2_CANARY_RECOVERY,Q2_FULL_ROLLOUT,FULL_BE_BASELINE}_20261129.md` · ledger Entry 718–723.
- Xung đột số Entry khi rebase PR #652: `dev` có sẵn Entry 721 (drop close-key) + 722 (probe payload) → Entry của phiên này renumber thành **723**, giữ nguyên Entry của agent khác, không sửa/xóa Entry cũ.

## 5. CHƯA ĐẠT / ticket riêng

| Việc | Trạng thái | Lý do / chủ sở hữu |
|---|---|---|
| Backfill `IntradayTick` để nâng coverage 11–46% → ≥0,80 (`full_tick`/`verified`) | 🔒 Không tự chạy | Quota DNSE + ghi DB lớn — `Q2_FULL_ROLLOUT_20261129.md:30`. Owner/PO quyết định. |
| Full BE suite | ⚠️ `CHƯA ĐẠT` | `3865 test — 60 fail / 234 err / 7 skip` trên `origin/dev`; phần lớn env staging thiếu `CORE_AD_SIGNING_SECRET` + nợ pre-existing — `docs/evidence/market-data-integrity/FULL_BE_BASELINE_20261129.md:5-14` · Entry 719. Dọn env là ticket riêng. |
| Beat reconciliation 15:15 ICT thật | ⏸ Chưa chạy | Cần phiên chạy đúng khung giờ. |
| Probe endpoint HTTP trực tiếp (`/bars/`, `/session-facts/cvd/`, `/realtime/whale-feed/`) | ⏸ Một phần | Đã probe qua nginx với demo token; cần tenant/PAT scope cho endpoint nội bộ — xem Entry 722 của agent khác. |

## 6. Next steps / owner

1. Owner quyết định backfill `IntradayTick` (canary VIC/FPT/VNM trước, snapshot sẵn) — đây là điều kiện duy nhất để đạt `full_tick`.
2. Coordinator dọn env staging (`CORE_AD_SIGNING_SECRET`, ...) rồi chạy lại full BE suite; không báo PASS khi chưa chạy.
3. Không tự rollout thêm; mọi thao tác ghi staging trong phiên này đều có snapshot rollback.

**Rollback:** khôi phục 4 bảng từ `*_bk_q2full_20261129` / `*_bk_q2_20261129` nếu cần.
