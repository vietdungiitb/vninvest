# RE-AUDIT ĐỘC LẬP — C3 / Anchor & CVD Analytics (2026-11-29)

- **Auditor:** subagent độc lập, **không phải tác giả slice**; read-only (chỉ ghi file verdict này).
- **Scope:** `feat/c3-anchor-analytics` @ `ef1e6c4b2`, base `origin/dev @ 20360287a`; PLAN §C3 (`PLAN_CVD_PHASE2_TV_PARITY_AND_COVERAGE_20261128.md:105-132`), `c3-gates.md`, `git diff origin/dev...HEAD`.
- **Top findings (tóm tắt 5 dòng):** (1) read-path API **không bao giờ gọi** `compute_cvd_analytics` ⇒ `absorption_signal`/`divergence_signal` luôn `None`, thiếu hoàn toàn OHLC `DailyPrice`/`IntradayBar` + warm-up theo §117-121 — **core deliverable gap**; (2) cache key single-session vẫn `v3` dù §112 và evidence đều ghi `v4`; (3) thiếu control dương tính `bullish_divergence=True` (§132a) — implement no-op vẫn xanh; (4) z-score không sàn phương sai ⇒ `divergence_score` nổ `~1.14e8` khi history slope gần hằng; (5) history dùng `bucket_ts` thô (UTC) trong khi single dùng `localtime()` — segment 1D/1W/1M không thống nhất.

## Verdict

**`NEED_REVISION` — 0 blocker kỹ thuật thuần, 1 blocker phạm vi (F-01), 2 major (F-02, F-03), 4 minor. CHƯA đủ điều kiện B9.**

Nửa anchor-reset của slice **đúng và đã nối read-path** (validation, cache key history, reset cumulative ở cả 2 path — đã tự probe lại). Nửa **Absorption/Divergence Analytics chỉ là pure helper trong file mới; không có caller production nào**. Đây không phải reservation kiểu "chưa deploy staging" — đây là **tính năng không tạo ra tín hiệu nào khi chạy thật**. Theo yêu cầu chấm: core deliverable gap ⇒ `NEED_REVISION`.

## Kiểm chứng §108-132

| § | Yêu cầu | Thực tế (file:line) | Kết luận |
|---|---|---|---|
| 109 | Validate `?anchor`, chuẩn hóa case-insensitive, 400 `UNSUPPORTED_ANCHOR` | `views.py:697-704`: `.strip().lower()` → map `{none,1d,1w,1m}`; sai → 400. Test `test_cvd_analytics.py:74-82` | **PASS** (chưa có test positive case-insensitive, xem F-05) |
| 111 | History key `v6` + `{anchor}` | `views.py:478-481` đúng v6 + anchor | **PASS** |
| 112 | Single key **`v4`** + `{anchor}` | `views.py:740-743`: vẫn **`v3`**, có anchor | **FAIL — F-02** |
| 113 | Reset `running=0` đầu segment; key 1D/1W/1M | `cvd_analytics.py:19-45`; history `views.py:579-590`, single `views.py:768-778`. Probe độc lập: 1M `[100,200,150]`, none `[100,300,250]`, 1W `[100,200,150]` | **PASS** (trừ timezone — F-06) |
| 115 | Engine luôn nhận `continuous_cvd`, không đọc chuỗi reset | `cvd_analytics.py:70-78,102` đúng về hợp đồng hàm | **PASS ở cấp pure function**, nhưng **không có caller** — F-01 |
| 116 | Chỉ `full_tick` & coverage≥0.80 mới tính; else `skipped_low_coverage` + None | Engine `cvd_analytics.py:93-100` đúng. Views inline `views.py:646-650,805-809` chỉ check `cvd_source`; tương đương vì `classify_cvd_source` (`session_facts_engine.py:379-387`) đã gắn `full_tick ⇔ ≥0.80` | **PASS** (engine nhận 1 cvd_source toàn cục, không per-bar — hạn chế thiết kế) |
| 117-120 | OHLC: `1D`←`DailyPrice`, `1h`←`IntradayBar(1H)`/fallback `1m`; `<1h` & `4h` → `unsupported_window` | Không có query `DailyPrice`/`IntradayBar` nào trong diff C3 (grep toàn `market_serving`: chỉ có ở C1/khác). `unsupported_window` đúng (`views.py:649,808`; `cvd_analytics.py:93-96`) | **FAIL — F-01** (riêng unsupported window PASS) |
| 121 | Warm-up 45 ngày / ≥20 trading rows trước `start_date` | Không có query warm-up; engine chỉ nhận mảng đã cắt | **FAIL — F-01** |
| 122-125 | `range_pct`, median_20, absorption ±1.5×median & ≤0.7×range & close≥/≤open | `cvd_analytics.py:104-124` khớp công thức. Probe: `bullish_absorption` tái lập được | **PASS** |
| 126 | Divergence `z_cvd_slope − z_price_slope`, lookback 14, LL + HL-CVD & score≥1.5 | `cvd_analytics.py:126-146` khớp cấu trúc; probe tạo được `bullish_divergence=True` | **PASS có điều kiện — F-03, F-04** |
| 127-128 | Fail-before 1 (anchor 1M/none, 2 key không đè, bad anchor 400) | Thứ tự commit: claim `7145906d6` → test `06f52a860` → fix `78aa7cadc` ⇒ fail-before thật (`ModuleNotFoundError`). Test reset + 400 có; **test không-đè-2-cache-key: không có** | **PARTIAL** |
| 129-131 | Fail-before 2 (no false divergence, low-coverage skip) | `test_cvd_analytics.py:29-38,62-72`; probe độc lập tái lập cả 2 | **PASS** |
| 132(a) | Control **dương tính**: LL + CVD HL ⇒ `bullish_divergence=True` | **Không có test nào** trong file | **FAIL — F-03** |
| 132(b) | Control absorption biết trước | `test_cvd_analytics.py:49-60` — genuine, không tautological | **PASS** |
| 132(c) | 25 phiên đồng pha ⇒ **cả 4 cờ** False | `test_cvd_analytics.py:62-72` chỉ assert 2 cờ divergence | **PARTIAL — F-03** |

## Chống xanh giả

- **Tự chạy probe độc lập** (import trực tiếp `cvd_analytics.py`, `PYTHONDONTWRITEBYTECODE=1`, **không ghi repo**): 22/22 assertion tái lập OK — anchor_key (4), running reset (3), absorption control, no-false-divergence (2), 4 tổ hợp coverage/window, None signals. Không chỉ tin evidence.
- **Control absorption không tautological:** 24 phiên nền `delta=+1`, range=3; phiên cuối `delta=-3` (≤ -1.5×median= -1.5), range=0.3 (≤ 0.7×3=2.1), close>open ⇒engine trả `bullish_absorption`. Có thể vi phạm nếu sửa công thức → test bắt được.
- **`test_no_false_divergence_through_anchor` tên quá đà:** test chỉ đưa chuỗi tăng đều vào engine; engine **nhận mỗi `continuous_cvd`** nên về mặt cấu trúc không thể đọc chuỗi đã reset. Test không hề mô phỏng reset anchor, nên không chứng minh được "chống false divergence qua biên anchor" như tên gọi.
- **Thiếu control dương tính là lỗ hổng xanh giả thực sự:** một implementation divergence luôn trả `False` vẫn pass toàn bộ 7 test hiện có. Tôi tự dựng kịch bản (20 phiên giá/CVD giảm đều + 5 phiên giá giảm mạnh/CVD đảo tăng) ⇒ engine trả `bullish_divergence=True`, chứng tỏ engine có thể cháy — nhưng **score = 1.14e8** do `_zscore` (`cvd_analytics.py:62-67`) chia cho `pstdev≈1e-8` ⇒ ngưỡng `≥1.5` bị vô hiệu hóa bởi nhiễu浮点 (F-04).
- **Evidence tự thú nhận** (`c3-gates.md:34`): API trả `None` tín hiệu, "để reservation cho C3b nếu Owner muốn bật" — **trung thực, không che giấu**, nhưng **không có quyết định Owner nào được ghi lại**. Reservation kiểu "chưa probe staging" là chấp nhận được; reservation kiểu "feature chưa nối read-path" thì không.
- **Evidence sai 2 chỗ:** `c3-gates.md:11` ghi single `v4` (code `v3`); commit `78aa7cadc` message ghi "cache v6/v4" nhưng diff chỉ đổi history `v5→v6`.
- **Gate do auditor tự chạy:** `check-multi-agent.mjs` exit 0, in `0 lỗi, 0 trùng số migration — PASS` (các dòng `! file không tồn tại` là stale claim cũ, không liên quan C3). `git status --short` sạch ngoài `c3-gates.md` (untracked). `git diff` **không có migration**. Claim trước code (xem commit order). Không thấy staging write (chỉ là lời khai trong evidence — không tự verify VPS).

## Findings

| ID | Mức | file:line | Thực tế | Tác động | Đề xuất |
|---|---|---|---|---|---|
| **F-01** | **BLOCKER (phạm vi)** | `views.py:646-651,805-811`; `cvd_analytics.py:70-147`; PLAN `:117-121`; `c3-gates.md:34` | `compute_cvd_analytics` chỉ tồn tại trong module mới + test; **0 caller production**. API luôn trả `absorption_signal=None`, `divergence_signal=None`. Không có query `DailyPrice`/`IntradayBar`, không có warm-up 45d/20 rows | Nửa thứ 2 của slice ("Absorption / CVD Divergence Analytics") **không hiện diện trong sản phẩm**; C4/C5 sau này không có tín hiệu để forward; B9 giao hàng một tính năng chết | Hoặc (a) nối engine vào cả 2 read path với OHLC thật (`1D`←DailyPrice, `1h`←IntradayBar 1H, fallback rollup 1m), thêm warm-up + test API assert signal **không None**; hoặc (b) xin Owner **chốt bằng văn bản** descope analytics sang C3b, rồi sửa PLAN/tên slice/evidence cho khớp. Chưa có (a) hoặc (b) ⇒ không B9 |
| **F-02** | MAJOR | `views.py:740-743`; PLAN `:112`; `c3-gates.md:11`; commit `78aa7cadc` | Single-session cache key vẫn `v3:{symbol}:{date}:{bucket}:{metric}:{anchor}:{revision}`; plan+evidence+commit message ghi `v4` | Sai đặc tả và **evidence báo sai** cho coordinator/auditor. Tác động runtime thấp (thêm segment anchor đã tách key cũ), nhưng làm sai lệch hồ sơ invalidation | Đổi `v3→v4`, sửa `c3-gates.md:11` + ghi rõ trong Entry; **không hardcode** số Entry |
| **F-03** | MAJOR | `test_cvd_analytics.py:62-72`; PLAN `:132a,132c` | Thiếu test `bullish_divergence=True`; test đồng pha chỉ assert 2/4 cờ; không có test 2 cache key không đè, không có test `anchor=1m/1D/1W` positive | Divergence có thể là no-op mà vẫn xanh; không chứng minh được các control L-V01 bắt buộc | Thêm control 132(a) (LL + CVD HL + score≥1.5), assert đủ 4 cờ ở 132(c), test key history/single khác nhau theo anchor, test normalize hoa/thường |
| **F-04** | minor (latent → major khi nối read-path) | `cvd_analytics.py:62-67,130-141` | `_zscore` chỉ thay `std==0` bằng `_EPS=1e-9`; `std` rất nhỏ nhưng ≠0 → z-score nhân lên. Probe đo `divergence_score≈1.14e8` | Ngưỡng `≥1.5` bị kích hoạt bởi nhiễu, false-divergence khi có OHLC thật | Đặt sàn `std = max(pstdev, 0.05×|mean|)` hoặc dùng chênh slope thô; kèm test biên "history gần hằng không được fire" |
| **F-05** | minor | `test_cvd_analytics.py:74-82` | Chỉ test `anchor=bad` → 400; không test `1m/1W/1D` normalize | Case-insensitive (§109) chỉ đượcverify bằng đọc code | Thêm 3 assert positive cho canonical output |
| **F-06** | minor | `views.py:582-590` vs `views.py:772-776`; `cvd_analytics.py:23-29` | History truyền `b['bucket_ts']` thô (DB UTC-aware) vào `anchor_key`; single truyền `dj_timezone.localtime(...)`. §113 yêu cầu `local_dt` | Segment 1D/1W/1M có thể lệch ở ranh giới giờ nếu bucket_ts UTC (VN 02:00-08:00 UTC cùng ngày nên tác động thực tế thấp) | Dùng `dj_timezone.localtime()` ở cả 2 path; thêm test bucket 23:xx UTC |
| **F-07** | minor | `views.py:646-650,805-809` | `analytics_status` được tính inline, nhân bản logic gate của engine thay vì gọi engine | Khi engine đổi ngưỡng, status API và engine lệch nhau; lại càng khó nối F-01 | Sau khi nối F-01, lấy `analytics_status` từ kết quả `compute_cvd_analytics`, xóa logic nhân bản |

## Cổng đã chạy / CHƯA CHẠY

**Đã chạy bởi auditor (read-only):**
- `git status --short`, `git log --oneline -5`, `git diff --stat/--full origin/dev...HEAD` — xác nhận branch, claim-before-code, không migration, không file shared/deny-list bị sửa.
- `node packages/web/scripts/check-multi-agent.mjs` → **exit 0**, `0 lỗi, 0 trùng số migration — PASS`.
- Probe Python trực tiếp pure engine → 22/22 assertion khớp; probe dương tính divergence → phát hiện F-04.
- Grep toàn `market_serving/**/*.py` cho `DailyPrice|IntradayBar|compute_cvd_analytics|cvd_series:v` — cơ sở F-01/F-02.

**CHƯA CHẠY (ghi rõ, không suy ra):**
- BE test full suite "29/29 OK" — **chỉ có lời báo trong `c3-gates.md:19`**; auditor không connect DB/VPS, không tự re-run.
- `py_compile` 3 file, deploy staging, probe 4 CSV TV (`c3-gates.md:27-33`) — **CHƯA CHẠY**.
- FE `tsc`/`build`/`vitest`/i18n — không thuộc scope slice này, **CHƯA CHẠY**.
- Staging write/rollback — **CHƯA CHẠY** (không được thực hiện bởi auditor).

**Entry / protocol:** head ledger tại thời điểm audit = **`## Entry 707` (C2, line 1)**. Claim C3 (`docs/CLAIMS.md` cuối file, `7145906d6`) vẫn `in-progress`; chưa append Entry, chưa đóng claim. **Entry phải đọc lại head lúc merge (dự kiến 708) — KHÔNG hardcode 708 ở đây.** Evidence `c3-gates.md` đang **untracked**, cần commit cùng slice.

## Kết luận (B9 readiness + Entry)

**B9 readiness: CHƯA SẴN SÀNG (`NEED_REVISION`).** Nửa anchor-reset có thể giữ nguyên; nửa analytics phải xử lý F-01 trước khi bàn giao. Điều kiện tối thiểu để chuyển `PASS`:

1. **F-01:** nối engine into read-path + OHLC thật + warm-up + test API signal không-None, **hoặc** Owner ký descope sang C3b (ghi vào PLAN/evidence/claim). Đây là điều kiện tiên quyết.
2. **F-02:** `v3→v4` + sửa evidence/commit narrative.
3. **F-03:** bổ sung control 132(a), assert 4 cờ ở 132(c), test cache-key/normalize.
4. **F-04:** sàn phương sai cho z-score kèm test biên.
5. **B9 khi merge:** rebase → chạy lại toàn bộ gate sau rebase → đọc head ledger lấy số Entry mới → append Entry riêng → claim `done` → PR. Không commit file shared, không migrate, không deploy khi chưa có lệnh.

**Khuyến nghị cho coordinator:** giữ slice `in-progress`; gửi F-01 cho Owner quyết định `(a) wire now` hay `(b) descope C3b`. Nếu chọn (b), verdict có thể nâng lên `PASS` sau khi sửa PLAN/evidence — nhưng **không được gọi là "C3 anchor + analytics hoàn thành"** khi analytics vẫn trả `None`.
