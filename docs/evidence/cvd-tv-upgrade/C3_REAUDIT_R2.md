# RE-AUDIT ĐỘC LẬP VÒNG 2 — C3 (2026-11-29)

- **Auditor:** subagent độc lập (không phải tác giả), read-only — chỉ ghi file verdict này.
- **Trạng thái xét:** `feat/c3-anchor-analytics` @ `377f925d7`; base `origin/dev @ 20360287a`. So sánh với vòng 1 (`C3_REAUDIT.md`).
- **Phạm vi verify:** F-01..F-04, call sites `_analytics_for_rows`, cache key, control test, zscore floor, gate read-only. **Không chạy pytest/docker/build** theo yêu cầu.

## Verdict

**`NEED_REVISION` (vòng 2) — F-01/F-02/F-03/F-04 ĐỀU ĐÃ ĐÓNG, nhưng wiring phát sinh 4 finding P1 mới. CHƯA đủ điều kiện B9.**

Kết luận công bằng trước: blocker vòng 1 (analytics không có caller) **đã được sửa thật** — engine được gọi ở cả 2 read-path, có OHLC thật + warm-up, field tín hiệu được attach thay vì hardcode `None`. Cache key đúng `v6`/`v4`, control dương tính và zscore floor đều chạy thật (tôi tự probe lại). Tuy nhiên cách wire hiện tại có 3 lỗi correctness trên chính đường dẫn vừa mở (gate coverage chỉ đọc row đầu, warm-up sai đơn vị với `metric=whale` mặc định, fallback 1m không rollup) + 1 mâu thuẫn governance `DailyPrice.close` với Entry 705. Đây là **P1 mới**, không phải reservation kiểu "chưa deploy".

## Trả lời F-01..F-04

| Finding v1 | Trạng thái | Bằng chứng auditor tự kiểm chứng |
|---|---|---|
| **F-01** (blocker: engine không có caller, API trả `None`) | **ĐÓNG** | `views.py:661-667` (history) và `views.py:889-896` (single) đều gọi `_analytics_for_rows(...)`; `views.py:154-212` định nghĩa hàm: query `DailyPrice` cho `1D`, `IntradayBar(timeframe='1H')` + fallback `1m` cho `1h`, warm-up 20 bucket `SessionFactsBucket` (`views.py:185-193`), `running_by_anchor(..., 'none')` (`views.py:194-198`) đúng §115, gọi `compute_cvd_analytics` (`views.py:206`). Kết quả được attach ở `views.py:726-731` và `views.py:898-903`. Grep `absorption_signal` toàn `views.py` chỉ còn 4 stub hợp lệ (unsupported window / low coverage / thiếu OHLC) + engine result — **không còn hardcode `None` trên path dữ liệu thật**. Empty payload (`views.py:238-261`) có `cvd_series=[]` nên không có field để attach — hợp lệ. |
| **F-02** (single key `v3` ≠ plan `v4`) | **ĐÓNG** | `views.py:541-543`: history `core:cvd_series:v6:{symbol}:{window}:{period}:{metric}:{anchor}:...`; `views.py:817-820`: single `core:cvd_series:v4:{symbol}:{date}:{bucket}:{metric}:{anchor}:{revision}`. Cả 2 có `{self._anchor}`. Khớp PLAN §111-112. |
| **F-03** (thiếu control dương tính + cache-key test) | **ĐÓNG (có reservation nhỏ)** | `test_cvd_analytics.py:74-87`: `assertTrue(bullish_divergence)` + `assertEqual(divergence_signal, 'bullish_divergence')`. Tôi chạy probe trực tiếp fixture này → **True**, `score=5.1429` (không tautological; đổi công thức là test đỏ). `test_cvd_analytics.py:89-137` seed `SessionFacts`+1 bucket, patch `market_serving.views.cache.set`; `views.py:933` gọi `cache.set(cache_key, data, ...)` theo positional arg ⇒ `call[0][0]` bắt đúng key. Reservation: assert case-insensitive còn yếu (xem N-F5). |
| **F-04** (zscore nổ ~1e8) | **ĐÓNG** | `cvd_analytics.py:62-71`: `scale = max(std, abs(mean)*0.05, _EPS)`. Probe: history gần hằng cho `z=2.0` (cũ `1.734e8`); kịch bản nổ vòng 1 giờ `score=2.0`. Absorption control vẫn `bullish_absorption`. |

## Findings mới

| ID | Mức | file:line | Thực tế | Tác động | Đề xuất |
|---|---|---|---|---|---|
| **N-F1** | **P1** | `views.py:160-165`, `views.py:651-658` | Gate `source`/`coverage` lấy **`rows[0]`** cho toàn bộ mảng. History path (`by_date` tại `views.py:518-519`) lưu `cvd_source`/`coverage_ratio` **per-day** → chuỗi nhiều ngày có ngày `full_tick` + ngày `partial_tick` vẫn chạy analytics cho cả ngày partial | Phá gate tin cậy §116 — mục đích là chặn nhiễu coverage 5%→60%. FE badge `skipped_low_coverage` nhưng engine vẫn gán signal cho barpartial | Chia mảng thành segment theo `(cvd_source, coverage>=0.8)` rồi gọi engine từng segment; hoặc cho `compute_cvd_analytics` nhận source/coverage **per-bar** |
| **N-F2** | **P1** | `views.py:185-198` vs `views.py:647-656`, `views.py:871-887` | Warm-up `.values(...)` (`views.py:188-192`) **không lấy `buy_volume`/`sell_volume`** ⇒ `deltas` warm rows luôn dùng `market_buy_value - market_sell_value`; trong khi row trong range dùng `delta` **metric-aware** (`buy_volume - sell_volume` khi `metric=whale`). `metric=whale` là **mặc định** (`views.py:771`) | Hai đơn vị khác nhau nối nhau ngay tại biên warm-up ⇒ `median_abs_delta` và slope baseline sai scale → false absorption/divergence trên **path mặc định** | Thêm `buy_volume`,`sell_volume` vào `.values()` và chọn field theo `metric` (truyền `metric` vào `_analytics_for_rows`), hoặc luôn tính cả 2 delta và dùng đúng cái tương ứng |
| **N-F3** | **P1 (điều kiện: thiếu 1H)** | `views.py:174-181`; PLAN `:119` | Fallback `1m` lấy `.order_by('datetime').first()` — **1 nến 1 phút**, không phải rollup lên 1H như §119 ("fallback rollup từ `IntradayBar(timeframe='1m')`") | `range_pct` dùng high-low của 1 phút ⇒ nhỏ hơn nhiều so với 1 giờ ⇒ điều kiện `range <= 0.7*median_range` dễ thỏa ⇒ **false bullish/bearish absorption** khi 1H khuyết (dữ liệu cũ) | Rollup O/H/L/C đúng trong `[hour, hour+1h)` (open=first, close=last, high=max, low=min) hoặc trả `skipped_low_coverage` nếu không đủ 1m |
| **N-F4** | **P1 (governance)** | `views.py:169-171`; `CODE_CHANGE_AUDIT_LEDGER.md:75-83` (Entry 705); PLAN `:118` | Đọc trực tiếp `dp.close`/`dp.open/high/low`. Entry 705 (Owner chốt): `adj_close` SSOT, `close` **chỉ fallback trong `pricing.py`**, mọi consumer khác phải qua `effective_close`/`effective_ohlc`. PLAN §118 lại yêu cầu **unadjusted OHLC** | Mâu thuẫn plan ↔ quyết định Owner sau đó. Với 53 mã `adj_close=NULL` và mã đã adjust, analytics tính trên giá thô trong khi UI hiển thị giá adjusted → lệch ngữ nghĩa "giá tạo Lower Low" | Owner/coordinator chốt: coi analytics là exception có chủ đích (ghi rõ vào PLAN + Entry) hay đổi sang `pricing.effective_ohlc`. Không tự sửa — cần quyết định |
| **N-F5** | minor | `test_cvd_analytics.py:129-137` | Test gọi `anchor=1M` rồi `anchor=1m` nhưng chỉ assert `any(':1M:' in k)`. Nếu code trả key `:1m:` ở request 2 thì **vẫn pass** | Chưa chứng minh case-insensitive normalization (§109), dù implementation đúng (`views.py:773-776`) | Assert 2 key canonical bằng nhau + `assertFalse(any(':1m:' in k))` |
| **N-F6** | minor | `views.py:202-206`, `views.py:174-183` | Thiếu OHLC ⇒ gán `analytics_status='skipped_low_coverage'` (sai ngữ nghĩa: thiếu giá, không phải thiếu tick); mỗi bucket 1 query ⇒ N+1 trên history | Badge FE hiểu nhầm; read-path có thể chậm khi history nhiều bucket (PLAN §120 vốn tránh rollup nặng lúc đọc) | Thêm status `missing_ohlc` (hoặc documented mapping); batch query `DailyPrice`/`IntradayBar` bằng `__in` |

**Không có P0 mới:** không migration, không file shared/deny-list, không staging write trong diff, không thay đổi API contract ngoài việc thêm field additive.

## Cổng đã chạy / CHƯA CHẠY

**Đã chạy bởi auditor (read-only, không pytest/docker/build):**
- `git status --short`: chỉ 2 file evidence untracked (`C3_REAUDIT.md`, `c3-gates.md`) + `C3_REAUDIT_R2.md` sẽ tạo; **không có file code ngoài scope**.
- `git log --oneline -8`: claim `7145906d6` → fix v1 → fix v2 `bfc2d0339` → 3 commit test — thứ tự đúng.
- `git diff origin/dev...HEAD` (4 file, +426/-12) — đọc toàn bộ hunks `views.py`, `cvd_analytics.py`, test.
- `node packages/web/scripts/check-multi-agent.mjs` → **exit 0**, `0 lỗi, 0 trùng số migration — PASS` (các dòng `! file không tồn tại` là stale claim cũ, không phải C3).
- Probe Python trực tiếp `cvd_analytics.py` (`PYTHONDONTWRITEBYTECODE=1`, PYTHONDONTWRITEBYTECODE, không ghi repo): positive control True/score 5.1429, zscore floor 2.0 vs 1.73e8, absorption control OK.
- Đối chiếu model thật: `market_data/models.py:63-74` (`DailyPrice.symbol/date/open/high/low/close`), `:283-295` (`IntradayBar.symbol/datetime/timeframe='1H'`), `market_serving/models.py:115-144` (`SessionFactsBucket.symbol/window/bucket_ts/market_*/buy_volume/sell_volume/coverage_ratio`) — **không có FieldError**.
- Grep xác nhận `cache.set(cache_key, ...)` tại `views.py:933` và timeframe writer dùng `'1H'` (`data_ingest/tasks.py:93`).

**CHƯA CHẠY (ghi rõ):**
- 31/31 BE test — **chỉ có lời báo của tác giả**, auditor không connect DB và **không chạy pytest** theo lệnh.
- `py_compile`, `tsc`/build, Docker, staging deploy/probe 4 CSV TV — **CHƯA CHẠY**.
- Truy vấn thực tế `DailyPrice`/`IntradayBar` trên staging để xác nhận N-F3 có xảy ra không — **CHƯA CHẠY**.

**Entry:** head ledger tại thời điểm audit vẫn `## Entry 707` (C2, line 1) — C3 **chưa append Entry**, claim vẫn `in-progress`. Phải đọc lại head lúc merge để lấy số kế tiếp (dự kiến 708 nhưng **không hardcode**). Evidence `c3-gates.md` vẫn untracked.

## Kết luận (B9 readiness + Entry)

**B9 readiness: CHƯA SẴN SÀNG (`NEED_REVISION` vòng 2).**

- **Đã xong:** toàn bộ 4 finding vòng 1. Không còn blocker "feature chết" — `absorption_signal`/`divergence_signal` giờ có nguồn thật.
- **Cần sửa trước B9 (bắt buộc, 0 P1 mới mới được bàn giao):** N-F1 (gate per-bar), N-F2 (warm-up đúng metric — **path mặc định `whale`**), N-F3 (rollup 1m thật). Đây là 3 lỗi correctness trên chính path vừa wire, không phải note.
- **Cần Owner/coordinator chốt:** N-F4 — analytics có được phép đọc raw `close` như PLAN §118 hay phải đi `pricing.effective_ohlc` theo Entry 705. Ghi quyết định vào PLAN + Entry, không tự ý sửa code.
- **Reservations không chặn (để coordinator đóng lúc merge):** N-F5 (test case-insensitive yếu), N-F6 (status `missing_ohlc` + batch query), 31 test / staging probe **CHƯA CHẠY** bởi auditor.
- **B9 khi merge:** rebase → chạy lại mọi gate **sau** rebase → đọc head ledger lấy số Entry kế tiếp → append 1 Entry riêng → claim `done` → PR. Không commit file shared, không tạo migration, không deploy khi chưa có lệnh.
