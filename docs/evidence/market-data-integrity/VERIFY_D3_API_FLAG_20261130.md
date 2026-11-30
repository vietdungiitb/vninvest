# VERIFY D3 API FLAG — S1 (2026-11-30)

> Phạm vi: slice **S1 / D-3** theo `docs/PLAN_FOLLOWUP_EXECUTION_20261130.md` §2.
> Worktree `D:/Mujoco Projects/wt/s1-d3-api-flag` · branch `feat/s1-d3-api-flag`.
> Mốc: base `8a78c001e` (`origin/dev`) · HEAD `3ad694914` (claim `in-progress`, commit riêng).
> **Lessons áp dụng:** `[L-V02, L-V04, L-T01, L-V03]` — fail-before tái hiện thật, assert giá trị thật,
> so `git diff --numstat` sau mỗi lần ghi, kiểm soát side effect của lệnh chạy test.
> Không commit, không merge, không đụng file của slice/worktree khác.

---

## 1. Phạm vi & AC

| AC | Yêu cầu | Kết quả |
|---|---|---|
| AC-S1.1 | `.values()` của `_get_materialized_session_fact_buckets` có `over_coverage_detected` | `views.py:262` |
| AC-S1.2 | payload top-level + từng bucket trả giá trị thật | `views.py:954`, `views.py:919` |
| AC-S1.3 | `compute_cvd_analytics` nhận flag (scalar/list), chỉ block bar được gắn | `cvd_analytics.py:80,108-116,127` |
| AC-S1.4 | caller đưa cờ vào rows và vào engine | `views.py:208,232,234,925` |
| AC-S1.5 | `_c1_data_quality` giữ nguyên `verified/partial_tick/degraded` | `views.py:135-143` — KHÔNG đổi (diff không chạm) |

Nguyên nhân gốc đã tái hiện: `.values()` đóng tại `coverage_ratio` ⇒ key `over_coverage_detected`
không bao giờ có trong `bucket_rows` ⇒ mọi `.get('over_coverage_detected', False)` ở `views.py`
(chủ yếu `:916`/`:950` cũ) trả `False` dù DB `True`. `over_coverages` tại `:232` được tính rồi bỏ rơi.

---

## 2. Fail-before (chạy trên code CHƯA sửa)

Lệnh (từ `packages/core/backend`, env tối thiểu để import Django, **không cần DB**):

```
$env:PYTHONPATH="src"
$env:DJANGO_SETTINGS_MODULE="vninvest_core.settings"
$env:DJANGO_DEBUG="1"
$env:DJANGO_ALLOWED_HOSTS="localhost,127.0.0.1,testserver"
python -m pytest src/market_serving/tests/test_d3_api_flag.py -v --no-header
```

Output thật (đỏ) — `EXITCODE=1`, `3 failed in 1.39s`:

```
collected 3 items

src\market_serving\tests\test_d3_api_flag.py::D3ApiFlagTests::test_payload_returns_real_flag_from_db FAILED [ 33%]
src\market_serving\tests\test_d3_api_flag.py::D3AnalyticsFlagTests::test_list_flag_blocks_only_flagged_bar FAILED [ 66%]
src\market_serving\tests\test_d3_api_flag.py::D3AnalyticsFlagTests::test_scalar_flag_blocks_every_bar FAILED [100%]

================================== FAILURES ===================================
____________ D3ApiFlagTests.test_payload_returns_real_flag_from_db ____________
src\market_serving\tests\test_d3_api_flag.py:112: in test_payload_returns_real_flag_from_db
    self.assertIn('over_coverage_detected', manager.values_calls[0],
E   AssertionError: 'over_coverage_detected' not found in ('bucket_ts', 'cumulative_cvd',
    'buy_strength', 'institutional_strength', 'buy_volume', 'sell_volume',
    'market_buy_value', 'market_sell_value', 'market_buy_shares', 'market_sell_shares',
    'market_delta_high', 'market_delta_low', 'has_intrabar_excursion', 'auction_value',
    'trade_count', 'cvd_source', 'coverage_ratio') : .values() phai chon field over_coverage_detected
___________ D3AnalyticsFlagTests.test_list_flag_blocks_only_flagged_bar ___________
src\market_serving\tests\test_d3_api_flag.py:130: in test_list_flag_blocks_only_flagged_bar
E   TypeError: compute_cvd_analytics() got an unexpected keyword argument 'over_coverage_detected'
___________ D3AnalyticsFlagTests.test_scalar_flag_blocks_every_bar ____________
src\market_serving\tests\test_d3_api_flag.py:139: in test_scalar_flag_blocks_every_bar
E   TypeError: compute_cvd_analytics() got an unexpected keyword argument 'over_coverage_detected'
=========================== short test summary info ===========================
FAILED ...test_payload_returns_real_flag_from_db - AssertionError: 'over_coverage_detected' not found ...
FAILED ...test_list_flag_blocks_only_flagged_bar - TypeError: unexpected keyword ...
FAILED ...test_scalar_flag_blocks_every_bar - TypeError: unexpected keyword ...
============================== 3 failed in 1.39s ==============================
```

Ghi chú trung thực: 2 lần chạy đầu tiên của tôi đỏ do **stub test sai chữ ký**
(`_analytics_stub()` nhận `metric=` sai), không phải do bug. Đã sửa stub **trước khi sửa code**
(`test_d3_api_flag.py:96` nhận `(symbol, window, rows, metric='whale')`) rồi chạy lại — output đỏ ở trên
là output đỏ **thật của bug**, không phải lỗi harness.

Kỹ thuật fail-before: test patch `SessionFactsBucket.objects` bằng fake trả **chỉ các field mà
`.values()` yêu cầu**; DB flag được inject `True`. Trước sửa, `.values()` thiếu field ⇒ view trả `False`.
Không patch `_get_materialized_session_fact_buckets` (patch đó sẽ làm test xanh giả — L-V04).

---

## 3. Pass-after (sau sửa)

Cùng lệnh như mục 2. Output thật — `EXITCODE=0`, `3 passed in 0.51s`:

```
collected 3 items

src\market_serving\tests\test_d3_api_flag.py::D3ApiFlagTests::test_payload_returns_real_flag_from_db PASSED [ 33%]
src\market_serving\tests\test_d3_api_flag.py::D3AnalyticsFlagTests::test_list_flag_blocks_only_flagged_bar PASSED [ 66%]
src\market_serving\tests\test_d3_api_flag.py::D3AnalyticsFlagTests::test_scalar_flag_blocks_every_bar PASSED [100%]

============================== 3 passed in 0.51s ==============================
```

Regression engine (chạy cùng env, `--no-migrations`, chỉ phần pure không đụng DB/Redis):

```
python -m pytest src/market_serving/tests/test_cvd_analytics.py --no-migrations -q -k "not api"
collected 10 items / 2 deselected / 8 selected
src\market_serving\tests\test_cvd_analytics.py ........                  [100%]
8 passed, 2 deselected in 1.31s
EXITCODE=0
```

---

## 4. File:line đã đổi (số dòng sau sửa)

| File | Dòng | Thay đổi |
|---|---|---|
| `packages/core/backend/src/market_serving/views.py` | `239-263` (`262`) | helper query `.values()` thêm `over_coverage_detected` (AC-S1.1) |
| `…/views.py` | `208` | warm-up `.values()` thêm flag để căn chỉnh list theo bar (AC-S1.4) |
| `…/views.py` | `232-234` | `over_coverages` được truyền làm đối số thứ 7 cho `compute_cvd_analytics` (AC-S1.4) |
| `…/views.py` | `925` | rows đưa vào `_analytics_for_rows` mang `over_coverage_detected` (AC-S1.4) |
| `…/views.py` | `919`, `954` | payload bucket + top-level đọc flag thật (AC-S1.2; code đã có sẵn, nay có giá trị thật) |
| `…/views.py` | `164` (cũ) | xoá biến `over_coverage` tính rồi bỏ rơi (chuyển sang xử lý per-bar ở engine) |
| `…/cvd_analytics.py` | `80` | thêm tham số optional `over_coverage_detected=None` (giữ tương thích 6 caller cũ) |
| `…/cvd_analytics.py` | `107-116` | chuẩn hoá scalar/list → `over_coverages`; bar có flag ⇒ `over_coverage_blocked` |
| `…/cvd_analytics.py` | `127` | bar bị block không tính tín hiệu; **không** ảnh hưởng bar khác |
| `…/tests/test_d3_api_flag.py` | mới, 151 dòng | 3 test fail-before (DB→API, list-flag, scalar-flag) |
| `docs/evidence/.../VERIFY_D3_API_FLAG_20261130.md` | mới | file này |

`_c1_data_quality` (`views.py:135-143`) và `chartAdapter` **không bị đụng**.

---

## 5. Gates — output & exit code thật

| Gate | Lệnh | Exit | Output |
|---|---|---|---|
| Multi-agent | `node packages/web/scripts/check-multi-agent.mjs` | **0** | `0 lỗi, 0 trùng số migration — PASS` |
| EOL | `node scripts/normalize-eol.mjs` | **1** | `2 file lech dang: cvd_analytics.py / views.py — HEAD=lf worktree=crlf` |
| Migration | `python manage.py makemigrations --check --dry-run` | **0** | `No changes detected` |
| Test mới | pytest 3 test | **0** | `3 passed in 0.51s` |
| Regression analytics | pytest `test_cvd_analytics.py -k "not api"` | **0** | `8 passed, 2 deselected in 1.31s` |

Giải thích gate EOL exit 1 (không tự sửa, không chạy `--fix`): đây là **drift có sẵn của worktree**,
không phải do lần edit này. Bằng chứng: `git config core.autocrlf = true`; file **không bị đụng**
`packages/core/backend/src/market_serving/models.py` cũng có `i/lf w/crlf` y hệt 2 file đã sửa.
`git diff --numstat` vẫn nhỏ (`12/1`, `6/2`) nên nội dung diff sạch. Để coordinator quyết định
việc normalize riêng (nếu chạy `--fix` sẽ đổi toàn bộ file, nằm ngoài phạm vi S1).

Gate multi-agent exit 0 nhưng in nhiều dòng `! CLAIMS.md dòng N: file ... không tồn tại trong worktree này`
— là cảnh báo stale claim của **slice khác**, không phải lỗi của S1; không sửa `CLAIMS.md` theo đúng phạm vi.

Sau mỗi lần ghi: `git diff --numstat` kiểm tra — cuối cùng:

```
12	1	packages/core/backend/src/market_serving/cvd_analytics.py
6	2	packages/core/backend/src/market_serving/views.py
```

File test mới (untracked) = 151 dòng LF, 0 CRLF, 0 U+FFFD. 3 file đã đổi đều 0 U+FFFD.

---

## 6. CHƯA CHẠY / CHƯA XÁC MINH (trung thực)

- **Full BE pytest scope `market_serving`**: **CHƯA CHẠY**. Không có `CORE_DATABASE_URL`, không có
  Postgres (`Test-NetConnection 127.0.0.1:5432` và `:5433` đều `False`), không có Redis
  (`localhost:6379` ConnectionError). Chỉ chạy được các test pure ở mục 2–3 với env tối thiểu.
- **2 test API trong `test_cvd_analytics.py`** (`test_api_anchor_case_insensitive_and_cache_key`,
  `test_api_rejects_bad_anchor`): **CHƯA XÁC MINH với env hợp lệ**. Lần thử `--no-migrations` cho
  `2 failed, 8 passed`; lỗi là `redis.exceptions.ConnectionError: Error 10061 connecting to
  localhost:6379` + `OperationalError('database table is locked')`, không phải assertion của S1.
- **`pre-push-gate` 36 PASS** (gate plan §2 liệt kê): **CHƯA CHẠY** — không đẩy/commit trong slice này.
- **E2E HTTP `/bars/` / staging VPS**: **CHƯA CHẠY** — thuộc S5, không phải phạm vi S1.
- **Re-audit của coordinator**: **CHƯA CHẠY** — chờ PR.

---

## 7. Next steps / owner

1. Coordinator re-audit `views.py:239-263,919,925,954` + `cvd_analytics.py:80,107-116,127` (cổng ra plan §3).
2. Commit/PR do coordinator thực hiện sau re-audit; không commit trong slice này.
3. Chạy full `market_serving` + full BE trên DB/Redis hợp lệ (S3) để đóng mục CHƯA CHẠY ở trên.
