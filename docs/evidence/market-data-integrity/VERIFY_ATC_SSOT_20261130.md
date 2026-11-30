# VERIFY ATC SSOT — S6 / 2026-11-30

**Phạm vi:** đưa khung ATC về một nguồn duy nhất (`market_serving.reconciliation._atc_window`),
recovery command không còn định nghĩa ngưỡng thời gian riêng. Giữ nguyên ngưỡng hành vi:
ATC bắt đầu `14:30:01`, kết thúc **exclusive `15:00:00` ICT** (tương đương `<= 14:59:59`
ở độ phân giải giây). Không đụng predicate xoá, không migration, không shared file.

**Branch/worktree:** `feat/s6-atc-ssot` @ `028b69652` (claim `in-progress`),
`D:\Mujoco Projects\wt\s6-atc-ssot`. `docs/PLAN_FOLLOWUP_EXECUTION_20261130.md` **KHÔNG TỒN TẠI**
trong worktree → dùng spec trong lệnh giao việc làm tài liệu dẫn chiếu.

**Tóm tắt:** (1) recovery command có 2 hằng giờ riêng → nay bỏ hẳn, uỷ quyền cho helper dùng
chung; (2) helper dùng chung có `<= 14:59:59` → loại `14:59:59.5`, mâu thuẫn với test A9 cũ
nên đổi sang `< 15:00:00` để **giữ nguyên** hành vi recovery; (3) fail-before chứng minh patch
vào helper thay đổi predicate recovery (đỏ trước, xanh sau); (4) boundary `14:30:00` /
`14:59:59` / `14:59:59.5` / `15:00:00` assert giá trị thật; (5) DB-backed suite **CHƯA CHẠY**
(SQLite thiếu `array_agg`), ghi rõ ở cuối.

---

## 1. Thay đổi (file:line @ sau sửa)

| File | Dòng | Thay đổi |
|---|---|---|
| `packages/core/backend/src/market_serving/reconciliation.py` | `13-20` | `_atc_window`: thêm docstring SSOT; biên trên `<= time(14,59,59)` → `< time(15,0,0)` (giữ nguyên exclusive 15:00:00, bao gồm sub-second). Biên dưới `time(14,30,1)` giữ nguyên. |
| `packages/core/backend/src/signal_intelligence/management/commands/recover_whale_auction_canonical.py` | `25-31` | Bỏ `time` khỏi import datetime, bỏ `import pytz` và `_VN`; thêm `from market_serving import reconciliation as _reconciliation`; bỏ 2 hằng `_ATC_START_ICT` / `_ATC_UPPER_ICT`. |
| cùng file | `126-133` | `_atc_window` giữ lại làm **alias uỷ quyền**: `return _reconciliation._atc_window(executed_at)`. Không còn giá trị thời gian thứ 2. |
| `packages/core/backend/src/market_serving/tests/test_atc_window_ssot.py` | `1-72` (mới) | 5 test: SSOT patch + 4 boundary. |

**Không đụng:** `handle()` (predicate xoá ở `recover_whale_auction_canonical.py:68-69` giữ nguyên
`matched = [r for r in rows if _atc_window(r[1])]`), `check_invariants()` I-3 (`reconciliation.py:41`),
`reconciliation_tasks.py:33,91`, `market_data/session_phase.py`, migration, CLAIMS.md, ledger.

**Quyết định alias:** giữ hàm `_atc_window` trong recovery command dưới dạng alias uỷ quyền
(để không phá caller/import cũ), nhưng **không giữ alias hằng số** — cả 2 hằng giờ bị xoá.
Ghi rõ: truy cập qua `_reconciliation._atc_window(...)` thay vì `from ... import _atc_window`
là cố ý, để `unittest.mock.patch('market_serving.reconciliation._atc_window', ...)` có hiệu lực
tại lần gọi — nếu import trực tiếp tên hàm, binding tĩnh sẽ làm patch vô hiệu và test SSOT
không bao giờ xanh được.

**Lưu ý biên (đã cân nhắc, không phải drift):** `<= 14:59:59` và `< 15:00:00` chỉ tương đương
ở độ phân giải giây. Ở mức microsecond chúng khác nhau. Test có sẵn
`signal_intelligence/tests/test_recovery_auction_canonical.py:120-126` (A9) khẳng định
`14:59:59.5` ICT **phải bị xoá**, tức biên đúng là exclusive `15:00:00`. Vì yêu cầu giữ nguyên
hành vi recovery, SSOT helper được chỉnh theo biên exclusive `15:00:00`. Hệ quả: I-3 trong
`check_invariants` giờ cũng coi `14:59:59.x` là ATC — cùng nghĩa với khung ATC đã khai báo.
`market_data/session_phase.py:59` vẫn dùng `<= 14:59:59`; file này **ngoài scope**, không sửa.

**Naive datetime:** helper dùng chung hiểu naive là UTC (`reconciliation.py:15-16`), còn bản
cũ của recovery localize naive theo VN. `vninvest_core/settings.py:356` `USE_TZ = True` ⇒
`executed_at` đọc từ DB luôn aware, nên không đổi hành vi trên dữ liệu thật. Ghi nhận để
minh bạch, không suy ra "không ảnh hưởng" tuyệt đối cho input naive gọi trực tiếp.

---

## 2. Fail-before → pass-after (chạy thật)

Env tối thiểu (cùng S1), đặt trong `packages/core/backend`:

```
$env:PYTHONPATH='src'
$env:DJANGO_SETTINGS_MODULE='vninvest_core.settings'
$env:DJANGO_DEBUG='1'
$env:DJANGO_ALLOWED_HOSTS='localhost,127.0.0.1,testserver'
python manage.py test market_serving.tests.test_atc_window_ssot --verbosity 2
```

### ĐỎ — trước khi sửa 2 file nguồn (chỉ mới có test)

```
Ran 5 tests in 0.013s
FAILED (failures=2)
Found 5 test(s).
Skipping setup of unused database(s): default.
System check identified no issues (0 silenced).

FAIL: test_boundary_145959_500000_is_atc
  AssertionError: False is not true        # test_atc_window_ssot.py:57 — helper cũ <=14:59:59
FAIL: test_recovery_predicate_follows_shared_helper
  AssertionError: True is not false        # test_atc_window_ssot.py:46 — patch helper không lan sang command
exit 1
```

### XANH — sau khi sửa

```
Ran 5 tests in 0.003s
OK
Found 5 test(s).
System check identified no issues (0 silenced).
exit 0
```

Chạy lại sau khi chuẩn hoá EOL (để bảo đảm `--fix` không làm hỏng file):

```
Ran 5 tests in 0.003s
OK ... System check identified no issues (0 silenced).
exit 0
```

Test SSOT (`test_recovery_predicate_follows_shared_helper`, `test_atc_window_ssot.py:40-49`)
patch `market_serving.reconciliation._atc_window` → `return_value=False`, rồi gọi predicate
của recovery command; assert `False` + `assert_called_once_with(ts)`. Đỏ trước/xanh sau đúng
nguyên nhân: command còn dùng hằng riêng.

Boundary (`test_atc_window_ssot.py:51-72`, assert giá trị thật — L-V04, không assert rỗng):

| Thời điểm ICT | Kỳ vọng | Cơ sở |
|---|---|---|
| `14:30:00` | không ATC; `resolve_session_phase(..., None) == CONTINUOUS` | `market_data/session_phase.py:61-62` |
| `14:45:00` | ATC | giữa khung |
| `14:59:59` | ATC | biên dưới của biên trên |
| `14:59:59.500000` | ATC | A9, exclusive 15:00:00 |
| `15:00:00` | không ATC | biên trên exclusive |

---

## 3. Gates

| Lệnh | Kết quả | Exit |
|---|---|---|
| `node packages/web/scripts/check-multi-agent.mjs` (từ root worktree) | `0 lỗi, 0 trùng số migration — PASS` (các dòng `!` là cảnh báo claim stale có sẵn, không phải lỗi mới) | `0` |
| `node scripts/normalize-eol.mjs` (lần đầu) | 2 file `HEAD=lf worktree=crlf` → yêu cầu `--fix` | `1` |
| `node scripts/normalize-eol.mjs --fix` | đã sửa 2 file về LF | `0` |
| `node scripts/normalize-eol.mjs` (kiểm lại) | `OK (2 file thay đổi, tat ca khop dang blob goc)` | `0` |
| `python manage.py makemigrations --check --dry-run` (env ở mục 2) | `No changes detected` | `0` |
| `python manage.py test market_serving.tests.test_atc_window_ssot` | `Ran 5 tests ... OK` | `0` |

`git diff --numstat` sau `--fix` (không phình so với trước fix):

```
4   1   packages/core/backend/src/market_serving/reconciliation.py
10  10   packages/core/backend/src/signal_intelligence/management/commands/recover_whale_auction_canonical.py
??      packages/core/backend/src/market_serving/tests/test_atc_window_ssot.py  (72 dòng, chưa track)
```

---

## 4. CHƯA CHẠY

- **DB-backed BE suite** (`signal_intelligence/tests/test_recovery_auction_canonical.py`,
  `market_serving/tests/test_reconciliation_invariants.py`): **CHƯA CHẠY**. Lý do thật: chạy
  `python manage.py test market_serving.tests.test_reconciliation_invariants` với env tối thiểu
  dùng SQLite, Django dựng test DB rồi migration `identity_access/9000_auth_user_email_ci_unique.py:60`
  gọi `array_agg` → `sqlite3.OperationalError: no such function: array_agg`, exit 1. Cần Postgres
  riêng (theo runbook) mới chạy được. Không suy ra PASS.
  Bù trừ một phần: giá trị `14:59:59.5` được assert trực tiếp qua predicate trong test S6 mới
  (`test_boundary_145959_500000_is_atc`), nhưng **không thay thế** việc chạy DB test.
- VPS staging / deploy / E2E: **CHƯA CHẠY** (ngoài scope slice, lệnh giao việc cấm local Docker).
- Full BE suite / lint Python (ruff): **CHƯA CHẠY** (không xin phép cài dependency).

## 5. Next steps / owner

- Coordinator chạy BE suite trên Postgres riêng để xác nhận 0 hồi quy (đặc biệt A9).
- Không tự commit (theo lệnh giao việc); owner/coordinator quyết merge + đóng claim
  `s6-atc-ssot` (`docs/CLAIMS.md:2171`) + ledger Entry theo quy ước repo.
- Nếu sau này muốn gộp cả `market_data/session_phase.py:59` vào SSOT: tách slice riêng,
  vì file đó nằm ngoài scope S6 và đổi biên ở đó có thể ảnh hưởng write-path khác.
