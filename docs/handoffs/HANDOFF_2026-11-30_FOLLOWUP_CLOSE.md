# HANDOFF — Chốt phiên follow-up 2026-11-30 (chuyên gia thay Owner)

- **Phạm vi:** thực thi kế hoạch `docs/PLAN_FOLLOWUP_EXECUTION_20261130.md` theo vòng kín `workflow-dev-loop` (9 bước), từ audit phát hiện 2 P0 bị bỏ rơi đến merge/deploy/probe/chốt phiên.
- **Branch/trạng thái:** `origin/dev @ 48e63509e` (sau merge 8 PR #692–699) · `done` với bảo lưu (xem mục 5).
- **Người viết:** chuyên gia kỹ thuật được Owner ủy quyền ra quyết định; **không trực tiếp code runtime**, giám sát + re-audit.

## 1. Kết quả (có bằng chứng `file:line` / lệnh tái tạo)

| Việc | Bằng chứng |
|---|---|
| 8 PR merge vào `dev`, merge-commit, rebase + gate 36 PASS sau mỗi rebase | `git log --oneline origin/dev` (Xem #692–699) · `gh pr view <n> --json state` → `MERGED` |
| 8 claim `in-progress → done`; 38 stale `superseded`; chỉ 1 claim live | `git show origin/dev:docs/CLAIMS.md` + Node cell[5] → `in-progress=1` · Entry 749/750 |
| Deploy staging xanh | VPS `bash scripts/deploy-staging.sh` → `core-api healthy`, workers/beat 0 restart |
| S4/S9 lịch beat lan xuống DB | `psql ... django_celery_beat_periodictask` → `1515|30|17|1-5` (`STAGING_PROBE_20261130.md:2`) |
| S2 D-5 nguyên nhân | 52 ngày / 5.44M tick; VIC 10-05 = 348 aggressor; volume>0; materialize 11-29 > tick 10-05; coverage 0.0784–1.0, có bucket 1.0 (`STAGING_PROBE_20261130.md:3`) |
| Full BE trên code **đã merge** | Xem mục 5 — kết quả thật, không báo PASS giả |

## 2. Quyết định đã chốt (QĐ-1..11)
`docs/DECISION_HANDOFF_20261130.md`: bỏ gate full-BE nhị phân (QĐ-1) · D-5 tách verified/unverified (QĐ-2) · backfill khóa (QĐ-3/11) · Q-4 đi trước (QĐ-4/5/6) · tách E2E 2 request (QĐ-7) · merge rồi deploy (QĐ-8/9) · probe gộp ticket (QĐ-10).

## 3. Bài học đã ghi trong phiên
- L-003 (gate **sau** rebase): 7 PR conflict → phải rebase từng branch, chạy gate, force-push, rồi merge. Không báo gate cũ sau rebase.
- L-V04 (assert giá trị thật): 6 slice đều có fail-before đỏ + test dương tính.
- L-T01 (EOL): mọi commit đều `normalize-eol --fix` + kiểm `git diff --numstat`; không `--no-verify`.
- L-V02 (root cause kế thừa cần phản chứng): phản biện 2 P0 (D-3 flag, D-5 retention) bằng code/DB thật, không tin tóm tắt.
- L-V01 (control): full BE lần 1 sai env Redis → 1237 retry; **loại bỏ**, chạy lại lần 2 với env đúng.

## 4. Next steps + owner

| # | Việc | Owner | Trạng thái |
|---|---|---|---|
| 1 | Full BE trên code đã merge | tôi/automation | **ĐÃ CHẠY** — 3904/62/235, C'=0 (xem mục 5) |
| 2 | 1 chu kỳ beat 17:30 thật + log I-2 evaluated | coordinator/VPS | `CHƯA CHẠY` |
| 3 | HTTP E2E S1/S5 với PAT/tenant thật | tôi (đã tự tạo PAT test, revoke sau chạy) | **ĐÃ CHẠY** — 5/5 + E4b PASS (`E2E_AND_DB_SUITE_20261130.md`) |
| 4 | DB-backed suite S6 trên Postgres | tôi (DB tạm, đã dọn) | **ĐÃ CHẠY** — 20/20 OK |
| 5 | Backfill IntradayTick canary VIC/FPT/VNM | Owner quota + snapshot riêng | **KHÓA** (QĐ-11) |
| 6 | Push nhánh plan (`docs/independent-audit-followup-1130`) + PR vào `dev` để đưa audit/plan/decision/probe/handoff vào nhánh chính; sau đó cherry-pick sang `main` | coordinator | đang làm |

## 4b. Chốt QĐ-10 — tất cả probe đã chạy ✅
E2E `/bars/` 5/5 + E4b (401/403/403/200/200/404) với PAT thật tạo tạm; S6 DB suite 20/20 OK trên Postgres; S4/S9 DB 17:30; S2 3 nhánh loại. Chi tiết: `docs/evidence/market-data-integrity/E2E_AND_DB_SUITE_20261130.md`. Credential test đã revoke, SA xóa, container/DB tạm dọn.

## 5. CHƯA CHẠY / bảo lưu (không báo PASS thay)
- **Full BE sau merge ĐÃ CHẠY XONG (QĐ-9 thỏa mãn):** `Ran 3904 tests in 459.822s — FAILED (failures=62, errors=235, skipped=7)`, exit 1. So với baseline trước merge `3888/62/235` ⇒ **+16 test mới, không tăng fail/err**. `grep -E '^(FAIL|ERROR):' | grep -iE 'cvd|coverage|reconcil|session_fact|ohlcv|bars|pat_tenant|beat|crontab|atc'` → chỉ có `tests.test_cafef_coverage_guard` (loader error có sẵn ở baseline, **không phải** `over_coverage_detected` của slice) ⇒ **C' = 0**. Lệnh tái tạo: `docker run ... vninvest-core-api:cutover -c 'python manage.py test --noinput --keepdb -v 1'`, env `REDIS_URL=redis://vninvest-core-redis:6379/3`, DB tạm `final_full_be_merged_1130`. Container + DB đã dọn. **Không báo "full suite xanh"** — vẫn 62/235 pre-existing; nhưng **không có regression từ 8 PR**, redeploy được coi là thành công theo QĐ-1/QĐ-9.
- Không tự trigger beat 17:30, không tự backfill, không tự merge sang `main` khi chưa có lệnh Owner.
- `pre-push-gate` 2 FAIL lần đầu là do worktree thiếu `node_modules` (đã chứng minh baseline `SESSION_HANDOFF_20261109.md:13`); tạo junction → 36 PASS. Không dùng `--no-verify`.

## 6. Liên kết evidence
`docs/AUDIT_INDEPENDENT_FOLLOWUP_20261130.md` (Entry 748) · `docs/PLAN_FOLLOWUP_EXECUTION_20261130.md` · `docs/PROGRESS_FOLLOWUP_20261130.md` · `docs/DECISION_HANDOFF_20261130.md` · `docs/evidence/market-data-integrity/{FULL_BE_GATE,STAGING_PROBE,VERIFY_D3_API_FLAG,VERIFY_Q4_BEAT_1730,VERIFY_ATC_SSOT,PLAN_E2E_BARS,VERIFY_BEAT_CRONTAB_SYNC,VERIFY_S7_REGISTRY}_20261130.md`.

---
*Chốt bởi chuyên gia thay Owner · 2026-11-30 · không sửa runtime, không redeploy ngoài dev đã merge, không backfill.*
