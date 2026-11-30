# TIẾN ĐỘ THỰC THI KẾ HOẠCH SAU CHỐT PHIÊN — 2026-11-30 (Rev.1)

> Người cập nhật: chuyên gia kỹ thuật thay Owner (giám sát, không tự code runtime).
> Mốc audit: `docs/AUDIT_INDEPENDENT_FOLLOWUP_20261130.md` (Entry 748) · kế hoạch: `docs/PLAN_FOLLOWUP_EXECUTION_20261130.md`.
> Mọi số liệu kèm lệnh tái tạo; `CHƯA CHẠY` được giữ nguyên, không báo PASS giả.

## 1. Trạng thái slice (tính tới 2026-11-30)

| Slice | Branch / PR | Commit | Re-audit (B8) | Claim | Gate |
|---|---|---|---|---|---|
| S1 D-3 API flag | `feat/s1-d3-api-flag` · **PR #692** | `e3fa4a3ef` | AGREE có bảo lưu | `in-progress` | pre-push 36 PASS |
| S2 SSOT D-5 | `feat/s2-d5-ssot` · **PR #693** | `84ba8b2f1` | AGREE có bảo lưu | `in-progress` | pre-push 36 PASS |
| S4 Q-4 beat 17:30 | `feat/s4-q4-beat-1730` · **PR #694** | `2d71b14f2` | AGREE có bảo lưu (QĐ-5) | `in-progress` | pre-push 36 PASS |
| S6 `_atc_window` SSOT | `feat/s6-atc-ssot` · **PR #695** | `e3649763a` | AGREE có bảo lưu (QĐ-6) | `in-progress` | pre-push 36 PASS |
| S5 E2E `/bars/` | `feat/s5-bars-e2e` · **PR #696** | `49a732f88` | AGREE có bảo lưu (QĐ-7) | `in-progress` | pre-push 36 PASS |
| S9 crontab sync (QĐ-5) | `feat/s9-beat-crontab-sync` · **PR #697** | (xem git log) | AGREE có bảo lưu | `in-progress` | pre-push 36 PASS |
| S3 full BE / waiver | `feat/s3-full-be` claim `b74b8e9d1` | `5ba50215b` | C=0, waiver có điều kiện | `in-progress` | 3888/62/235, xem mục 1c/6 |
| S7 registry hygiene | `feat/s7-registry` · PR (đang tạo) | `2955662b7` | **AGREE** (không bảo lưu) | `in-progress` | multi 0, ledger 0, eol 0, diff 0, lessons 0 |
| S8 canary backfill | 🔒 khóa | — | — | — | cần Owner quota |
| S10 baseline gate (mới) | xong một phần | — | 36 PASS baseline | — | — |

Lệnh kiểm chứng: `gh pr view 692..697 --json number,state,mergeable`; `git log --oneline -1 <branch>`.

## 1b. QĐ-7 (quyết định mới)
`/bars/` **không trả** `over_coverage_detected` (`stock_mgmt_native_views.py:4702` chỉ có `price_basis`); flag nằm ở `/core/v1/session-facts/<symbol>/cvd/` (`market_serving/views.py:916,950`). Không sửa runtime để thêm field — tách E2E happy path thành 2 request. Yêu cầu giao ban đầu sai contract, đã phản biện có `file:line`.

## 1c. Full BE — kết quả lần 1 (PHƯƠNG PHÁP SAI, không dùng để kết luận)
Lần 1: container thiếu `REDIS_URL` ⇒ 1237 dòng retry, `Ran 3888 tests ... FAILED (failures=63, errors=234)`, exit 1. Đây là **lỗi env của lần chạy**, không phải baseline repo và không phải regression. Không dùng số này để phân loại A/B/C. Lần 2 **kết thúc**: `Ran 3888 tests in 450.607s — FAILED (failures=62, errors=235, skipped=7)`, exit 1, chỉ 1 dòng Redis (mock warning). **QUAN TRỌNG:** chạy trên code VPS `1efaa7e00`, **không chứa 6 slice** (PR chưa merge) ⇒ đây là baseline trước deploy, **không phải** validation code mới. Phân loại: A=env đã xử lý (`CORE_AD_SIGNING_SECRET` 0 lỗi, Redis 1237→1) · B=pre-existing 62/235 (grep không có hit nào thuộc `cvd|coverage|reconcil|session_fact|ohlcv|bars|pat_tenant|beat|crontab|atc`) · **C=0** (không thể có regression từ slice chưa deploy). Baseline `f5b466ac1` 3865/60/234 → drift +23 test/+2 fail/+1 err giữa 2 commit, **không** do slice. QĐ-1: C=0 ⇒ cấp waiver **có điều kiện** — vẫn phải merge + deploy + chạy lại full BE trước khi coi redeploy xong. Evidence `FULL_BE_GATE_20261130.md` (commit `5ba50215b`). Container/DB tạm đã dọn.

## 2. Quyết định ban hành thêm

| # | Quyết định | Căn cứ |
|---|---|---|
| **QĐ-5** | S4 chưa xong với diff `settings.py`: `entrypoint.sh:69` dùng `DatabaseScheduler`, `beat_reconcile.py:124-144` chỉ sync interval; deploy **không tự đổi crontab**. Điều kiện đóng: DB query `hour=17, minute=30` + 1 chu kỳ beat thật log I-2 evaluated. Mở S9 sửa crontab sync cho row cũ (không gộp PR S4). | tự đọc code trong B8 |
| **QĐ-6** | Chấp nhận implementer đổi biên trên `<=14:59:59` → `<15:00:00` tại `reconciliation.py:18`: fix đúng finding A9 (`docs/AUDIT_INDEPENDENT_20261129.md:77`), giữ nguyên hành vi recovery vốn exclusive 15:00:00, không đụng cutoff/predicate xoá. | re-audit S6 |

## 3. Gate & môi trường (số thật)

- `pre-push-gate`: **36 PASS / 0 SKIP / 0 FAIL** trên 4 worktree slice + baseline `origin/dev` sạch.
- 2 FAIL ban đầu (`i18n-strict-selftest`, `tsc --noEmit`) là **do worktree thiếu `node_modules`** — chứng minh bằng `SESSION_HANDOFF_20261109.md:13` + `SESSION_HANDOFF_20260928.md:73`; đã tạo junction `node_modules` (không `npm install`) → hết FAIL.
- `tsc --noEmit` chạy đúng lệnh của gate: `node node_modules/typescript/bin/tsc --noEmit -p tsconfig.json` trong `packages/web` → exit **0**.
- `check-multi-agent.mjs`: 0 lỗi, 0 trùng số migration ở mọi slice.
- `makemigrations --check --dry-run`: `No changes detected` ở S1/S4/S6.
- `agent-sync.ps1`: chạy **sau** khi commit trên cả 4 slice (rebase → check migration → gate), exit 0 — đúng L-003.

## 4. CHƯA CHẠY / BLOCKER (không suy ra PASS)

1. Full BE suite (baseline 3865/60/234) — cần env + DB tạm trên VPS (S3).
2. Beat reconciliation 1 chu kỳ thật + DB query `DatabaseScheduler` (S4/QĐ-5).
3. Probe staging ngày `raw_ratio>1.05`: payload `over_coverage_detected=true` + `analytics_status='over_coverage_blocked'` (S1/QĐ-2).
4. 3 SQL đối chứng cơ chế stale materialization (S2).
5. E2E `/bars/` tenant/PAT thật (S5).
6. DB-backed suite S6 (SQLite dựng DB rồi `array_agg` lỗi — cần Postgres).
7. Backfill IntradayTick (S8) — khóa Owner + quota.
8. Redeploy staging — không trước S3.

## 4b. S7 xong (2026-11-30)
`docs/CLAIMS.md`: 39 → 38 stale `superseded` (12 branch mất + 26 đã merge), **1 claim live `docs/allsymbols-close-claims` giữ nguyên**. Byte-level: 2172→2172 dòng, 38 đổi, 38/38 đúng cell status, 0 bad. Entry ledger **749** (748 nhường cho audit ban hành trước — tránh trùng khi merge 2 nhánh). `D4_D5_VERIFICATION` mojibake → em-dash, 0 U+FFFD. Re-audit AGREE, commit `2955662b7`. ⚠ Phát hiện brief của tôi sai đường dẫn gate ledger (`packages/web/scripts/check-ledger-entry.mjs` không tồn tại) — dùng `docs/audit-uiux/scripts/check-ledger-entry.mjs`.

## 5. Kế hoạch ngay tiếp theo

1. Chờ S5 implementer báo → B7/B8 → commit + push + PR.
2. Mở S3: chuẩn bị env + chạy full BE trên VPS staging, phân loại A/B/C, C=0 mới ký waiver kỹ thuật.
3. Sau khi 4 PR merge: mở S7 (registry) với hunk tách riêng; Entry ledger lấy `--next-entry`.
4. Giữ khóa S8; chỉ xem xét khi S1+S2+S3+S7 xong + Owner quota.

*Không tự merge PR, không redeploy, không backfill, không `--no-verify`.*
