# VERIFY BEAT CRONTAB SYNC — S9 / QĐ-5 (2026-11-30)

## 0. Phạm vi & trạng thái

- **Branch/worktree:** `feat/s9-beat-crontab-sync` @ `D:\Mujoco Projects\wt\s9-beat-crontab-sync` (claim `in-progress`, commit claim `bc6bf5e6e` ở main tree). **Không commit**, không đụng staging/main tree.
- **Vấn đề (QĐ-5):** `entrypoint.sh:69` dùng `DatabaseScheduler` ⇒ runtime đọc lịch từ DB. Nhưng `service_ops/beat_reconcile.py` nhánh `exists` (trước sửa `:124-144`) chỉ đồng bộ interval số, comment *"crontab giữ nguyên"*. Hệ quả: S4 (PR #694) đổi lịch `reconcile-market-data-invariants-1515` sang 17:30 trong `settings.py` **không lan xuống row DB cũ 15:15**.
- **Lessons áp dụng:** [L-V02, L-V04, L-V03, L-007, L-T01, L-M02]. Tick: fail-before tái hiện thật (§2) · assert giá trị thật + test dương tính (§2) · `git status` sau mỗi lệnh (§5) · ghi `CHƯA CHẠY` (§4) · numstat/EOL (§3, §5) · tên branch khớp claim (`s9-beat-crontab-sync`).

## 1. Thay đổi (file:line)

| File | Dòng | Thay đổi |
|---|---|---|
| `packages/core/backend/src/service_ops/beat_reconcile.py` | `:124-126` | Sửa comment "crontab giữ nguyên" thành "Crontab được đồng bộ ở đoạn ngay sau đây (S9)" — **không đổi logic interval**. |
| `packages/core/backend/src/service_ops/beat_reconcile.py` | `:146-207` | Thêm đoạn sync crontab trong nhánh `exists`: `isinstance(desired_schedule, celery.schedules.crontab)` → `CrontabSchedule.from_schedule()` (`:162`, cùng nhánh create `:66-85`), ép timezone `Asia/Ho_Chi_Minh` (`:163-164`), so sánh `minute/hour/day_of_week/day_of_month/month_of_year` + timezone (`:166-176`), `get_or_create` + gán `pt.crontab` + `pt.save(update_fields=['crontab'])` (`:190-205`), ghi `queue_fixed` (`:188, :205`), log warning khi lỗi (`:206-207`). `dry_run` chỉ ghi log, không ghi DB (`:187-188`). |
| `packages/core/backend/src/market_serving/reconciliation_tasks.py` | `:1`, `:48`, `:140` | Chỉ comment `15:15` → `17:30`. **Không đổi logic.** |
| `packages/core/backend/src/service_ops/tests/test_beat_crontab_sync.py` | `:1-97` (mới) | 2 test mock (`SimpleTestCase`, không cần DB): stale 15:15 → 17:30 (`:69-83`); idempotent khi đã đúng (`:88-97`). |

**Giữ nguyên:** nhánh create (`:55-113`), `CRITICAL_JOBS` (`:21-27`), logic enabled (`:116-122`), queue (`:209-222`), expire_seconds, interval (`:128-144`).

## 2. FAIL-BEFORE → GREEN (lệnh thật)

Env: `DJANGO_DEBUG=1`, `PYTHONPATH=src`, cwd `packages/core/backend`.

```powershell
python manage.py test service_ops.tests.test_beat_crontab_sync --noinput -v 2
```

**ĐỎ (trước khi sửa `beat_reconcile.py`):**
```
test_reconcile_leaves_matching_crontab_unchanged ... ok
test_reconcile_updates_stale_crontab_15_15_to_17_30 ... FAIL
AssertionError: Expected 'from_schedule' to be called once. Called 0 times.
Ran 2 tests in 0.004s
FAILED (failures=1)
Skipping setup of unused database(s): default.
EXIT=1
```
⇒ Bằng chứng trực tiếp: nhánh `exists` **không bao giờ** gọi `from_schedule`, crontab DB giữ nguyên 15:15.

**XANH (sau sửa):**
```
test_reconcile_leaves_matching_crontab_unchanged ... ok
test_reconcile_updates_stale_crontab_15_15_to_17_30 ... ok
Ran 2 tests in 0.005s
OK
Skipping setup of unused database(s): default.
EXIT=0
```
Chạy lại sau normalize EOL: `Ran 2 tests in 0.002s / OK / EXIT=0`.

Assertion là giá trị thật, không assert rỗng: `pt.crontab.hour == '17'`, `pt.crontab.minute == '30'`, `pt.crontab.timezone == 'Asia/Ho_Chi_Minh'`, `pt.save` được gọi với `update_fields=['crontab']`, `from_schedule.assert_called_once_with(desired)`, và row cũ vẫn `'15'`. Test dương tính (`:88-97`) khẳng định `pt.crontab is current` + `save.assert_not_called()` + không có dòng `crontab` trong `queue_fixed`.

## 3. Gate

| Gate | Lệnh | Kết quả | Exit |
|---|---|---|---|
| Multi-agent | `node packages/web/scripts/check-multi-agent.mjs` (từ root worktree) | `0 lỗi, 0 trùng số migration — PASS` (có cảnh báo claim cũ trỏ file không tồn tại trong worktree, trong đó có evidence file này — tạo ở §5) | `0` |
| Migration | `DJANGO_DEBUG=1 PYTHONPATH=src python manage.py makemigrations --check --dry-run` | `No changes detected` | `0` |
| EOL (trước fix) | `node scripts/normalize-eol.mjs` | 2 file lệch: `HEAD=lf worktree=crlf` (`reconciliation_tasks.py`, `beat_reconcile.py`) | `1` |
| EOL (sau fix) | `node scripts/normalize-eol.mjs --fix` rồi `node scripts/normalize-eol.mjs` | `OK (2 file thay đổi, tất cả khớp dạng blob gốc)` | `0` / `0` |
| Numstat | `git diff --numstat` | `3 3 reconciliation_tasks.py` · `65 2 beat_reconcile.py` — **không đổi** trước/sau normalize (không drift nội dung) | — |
| File test mới | `python -c ...` đếm byte | `crlf=0 lf=97` (LF, khớp blob gốc) | — |

## 4. CHƯA CHẠY / giới hạn verify

- **CHƯA CHẠY — regression suite dùng DB thật:** `python manage.py test service_ops.tests.test_repair_beat_schedule service_ops.tests.test_queue_recovery_slice_b --noinput -v 1` → `Found 14 test(s)` rồi dừng lúc tạo test DB: `sqlite3.OperationalError: no such function: array_agg` tại `identity_access/migrations/9000_auth_user_email_ci_unique.py:60`. Không có `CORE_DATABASE_URL`/Postgres riêng ⇒ **không suy ra PASS** cho 14 test đó.
- **CHƯA CHẠY — verify trên DB staging thật:** chưa đổng bộ/kiểm `django_celery_beat_periodictask` + `django_celery_beat_crontabschedule` trên VPS `14.225.255.47`; chưa xác nhận runtime beat chạy 17:30 ICT sau deploy. Theo lệnh giao việc: KHÔNG đụng staging.
- **CHƯA đụng** `vninvest_core/settings.py:667-670` (vẫn comment/schedule 15:15 trong worktree này) — thuộc phạm vi S4/PR #694, nằm ngoài danh sách file được phép sửa của slice này. Không đổi comment tại đó.
- **CHƯA chạy** full BE suite / FE gates — ngoài phạm vi slice.

## 5. Trạng thái cuối

`git status --short` (sau mọi lệnh, L-V03):
```
 M packages/core/backend/src/market_serving/reconciliation_tasks.py
 M packages/core/backend/src/service_ops/beat_reconcile.py
?? packages/core/backend/src/service_ops/tests/test_beat_crontab_sync.py
?? docs/evidence/market-data-integrity/VERIFY_BEAT_CRONTAB_SYNC_20261130.md
```
Không commit. Không đụng `docs/CLAIMS.md`, ledger, `AGENTS.md`, `package.json`, `.env*`, migration, worktree khác, main tree, Docker, staging.

**Owner/coordinator:** merge slice này rồi mới chạy `repair_beat_schedule` trên staging để đẩy row 15:15 → 17:30; sau đó verify runtime beat. Chưa verify staging ⇒ không đóng vai trò bằng chứng deploy.
