# Ledger — vòng workflow-dev-loop fix PgBouncer leak (2026-12-08)

- Coordinator model: Muse Spark 1.3 Contributor (session chính; không free) | Worker/Auditor model: `opencode-go/beam-contributor` (free, khác coordinator)
- Plan: `docs/superpowers/plans/2026-12-08-pgbouncer-connection-leak-fix.md`
- Spec: `docs/VPS_STAGING_PGBOUNCER_DIAG_20261208.md`

## Thích ứng skill với repo vninvest (ghi nhận 1 lần)

- Repo local `D:\Mujoco Projects\vninvest` **không có .git, không có AGENTS.md/CLAIMS.md/lessons, không có npm slice/claim tooling** → các bước claim CAS/worktree/merge của skill được thay bằng: claim ghi trong file này; worker sửa trực tiếp cây local; test runtime chạy trên VPS staging qua SSH (theo quy ước repo).
- `docker-compose.{prod,staging}.yml` + `compose.staging.env` **chỉ tồn tại trên VPS** `/opt/vninvest` → Task 4 đụng file VPS-only, worker phải nêu rõ file + giá trị, không đoán.
- Tri thức nền đã có từ chẩn đoán: PgBouncer 1018 FD/trần 1000, holder duy nhất `core-worker-realtime-prefetch` (172.19.0.14), Postgres gốc 16 conn, beat RestartCount=144.

## Bảng task sống

| Task | Agent + model | Claim | Vòng (x/3) | Trạng thái | Evidence |
|---|---|---|---|---|---|
| B3 audit plan | auditor + beam-contributor | claim-audit-plan | 1/3 | NEED_REVISION (6 objections) | xem dưới |
| B2 revise plan | planner + iceman-contributor-free | claim-revise-plan | 1/3 | done | 6 fixes applied, self-review PASS |
| B3 re-audit plan | auditor2 + iceman-free | claim-reaudit-plan | 1/3 | done | AGREE — code được, reservation R1 |
| WS-A Task 0 ops | ops-worker + iceman-free | claim-t0-relief | 0/3 | done | FD 1018→23, verify exit 0, hết max_client_conn |
| WS-B Task 1+2 code | code-worker + beam-contributor | claim-t12-shard-fix | 1/3 | done | đỏ 2/3 → fix → 17/17 xanh trên VPS |
| B8 re-audit | auditor3 + hy4-flash-free | claim-reaudit-code | 0/3 | done | PASS — 0 blocker + 0 major |

## Git (cập nhật 2026-12-08, theo yêu cầu user)

- Đã copy `.git` từ `D:\Mujoco Projects\vninvest-latest` sang `vninvest` (robocopy exit 1 = ok, ~339MB).
- `git fetch origin dev` OK; branch `dev`, HEAD = origin/dev = `735ca433b` (khớp VPS).
- 3 file vòng fix hiện `M` đúng phạm vi: `realtime_prefetch.py` (+135/-116), `test_realtime_prefetch.py` (+67/-0), `deploy-staging.sh` (+12/-0) — không phình line-ending.
- CẢNH BÁO cho Task 5: working tree thiếu hàng nghìn file so với git (`D` hàng loạt, có từ trước) → CẤM `git add -A`; chỉ được `git add` đúng 3 file + docs mới khi commit.
- WS-C (Task 3) vẫn đang chạy trên cây này — không checkout/reset gì thêm.
| WS-C Task 3 code | code-worker + beam-contributor | claim-t3-query-diet | 1/3 | stopped by coordinator | partial: preload nửa vời, test 17 bị ghi đè (đã khôi phục 407 dòng từ container) |
| RECOVERY | coordinator | — | — | done | VPS /opt/vninvest sạch (restore .bak); test 17 về local; SYNC LÙI sau Task 3 theo ý user |
| WS-C2 Task 3 retry | code-worker2 + beam-contributor | claim-t3-retry | 1/3 | done | đỏ trước → 18/18 xanh trên VPS |
| B8-2 re-audit T3 | auditor4 + subq-savant-free | claim-reaudit-t3 | 0/3 | done | PASS — 0 blocker + 0 major |
| WS-E commit | commit-worker + beam-contributor | claim-commit-feat | 0/3 | done | dc49db348, 4 files, push feat OK |
| Merge dev | coordinator | — | — | done | --ff-only dc49db348, push dev OK |
| WS-F deploy | ops-worker2 + iceman-free | claim-deploy-staging | 1/3 | blocked → retry | untracked backups/, secrets/ (không chặn pull) — whitelist, deploy tiếp |
| WS-F2 deploy retry | ops-worker3 + iceman-free | claim-deploy-retry | 1/3 | done | HEAD dc49db348, verify xanh, FD 764→28, MAX_TASKS=50 wired |
| WS-G soak | monitor + iceman-free | claim-soak-fd | 0/3 | done | FD phẳng 91, max_client_conn=0, RestartCount=0 — leak hết |
| WS-H sync tree | sync-worker + beam-contributor | claim-sync-tree | 0/3 | done | cây sạch = origin/dev dc49db348 |
| B9 close | coordinator | — | — | done | Entry 763 + diag Đã fix; deviation direct-to-dev ghi nhận |
| WS-H sync tree | sync-worker + beam-contributor | claim-sync-tree | 0/3 | done | cây sạch = origin/dev dc49db348; 18 test đủ (354 dòng do line-ending, đủ 4 test mới) |

## Quyết định coordinator (deploy blocker)

- `backups/cvd-be-s2-20261202/` và `secrets/` là untracked (`??`), KHÔNG chặn `git pull --ff-only` (chỉ tracked-M hoặc conflict path mới chặn). Worker cũ dừng đúng theo brief thận trọng — ghi nhận, không tính vòng lỗi.
- Whitelist: giữ nguyên 2 thư mục, cấm xóa/di chuyển/đọc nội dung `secrets/`.
- FD PgBouncer đã leo 421 → 764 trên code cũ — deploy fix là ưu tiên cao.
| WS-D Task 4 ops | ops-worker2 + iceman-free | claim-t4-ops | 0/3 | running | verify cmd + MAX_TASKS + FD check |

## Đồng thuận (Bước 4)

- Auditor vòng 2: AGREE. Cổng Bước 3→5 đạt (AGREE + model free khác coordinator đã verify).
- Quyết định coordinator cho reservation R1: worker giữ `**kwargs` forwarding xuyên suốt
  `_fetch_with_timeout(fetch_fn, symbol, timeout, executor, **kwargs)` →
  `executor.submit(_run_fetch_with_db_cleanup, fetch_fn, symbol, **kwargs)` để Task 3
  truyền `source=` không vỡ chữ ký. Ghi vào brief WS-B, không sửa plan (tương thích).
- Vòng audit đã dùng: 1 NEED_REVISION + 1 AGREE (còn 1 vòng dự phòng nếu B8 trả NEED_REVISION).

## Claim mở

- `claim-audit-plan`: SCOPE plan file (read-only) — status: done (verdict NEED_REVISION, vòng 1/3)
- `claim-revise-plan`: SCOPE `docs/superpowers/plans/2026-12-08-pgbouncer-connection-leak-fix.md` (sửa plan theo 6 objections) — status: in-progress

## Auditor verdict vòng 1 (nguyên văn, rút gọn)

1. Task 2: `shutdown(wait=True)` treo shard vì orphan thread (fetch sleep 30s) → dùng `wait=False, cancel_futures=True`; timeout không shutdown executor chung; orphan tự đóng conn trong finally riêng.
2. Task 2: submit wrapper `_run_fetch_with_db_cleanup` (close_old_connections trước, close_all trong finally), không submit raw fetch_fn.
3. Test cũ là 14 (không phải 12) → gate = 14 + test mới.
4. Thêm test đỏ thứ 3: `shard_empty` (cache miss → status ok/reason shard_empty, không crash).
5. Task 4: SSH VPS verify command thực tế của prefetch worker trước khi đặt MAX_TASKS_PER_CHILD (direct command thì sửa command, không chỉ env).
6. Task 3: chỉ preload config/source, bỏ preload circuit (circuit đổi mỗi symbol).
| T0 giảm đau VPS | (chờ B3 PASS) | — | 0/3 | queued | — |
| T1 test đỏ | (chờ B3 PASS) | claim-t1-leak-tests | 0/3 | queued | — |
| T2 fix leak | (chờ T1) | claim-t2-shard-fix | 0/3 | queued | — |
| T3 giảm query | optional, sau T2 | claim-t3-query-diet | 0/3 | queued | — |
| T4 hardening | sau T2 | claim-t4-ops | 0/3 | queued | — |
| T5 soak-test | sau deploy | — | — | queued | — |
| B8 re-audit | auditor khác worker | — | 0/3 | queued | — |

## Claim mở

- `claim-audit-plan`: SCOPE `docs/superpowers/plans/2026-12-08-pgbouncer-connection-leak-fix.md` (read-only) — status: in-progress
