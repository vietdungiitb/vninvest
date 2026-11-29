# RE-AUDIT ĐỘC LẬP VÒNG 3 (FINAL) — C3 (2026-11-29)

- **Auditor:** subagent độc lập (không phải tác giả slice), read-only — chỉ ghi file verdict này.
- **Trạng thái xét:** `feat/c3-anchor-analytics` @ `3499c9ee5`; base `origin/dev @ 20360287a`. Đối chiếu vòng 2 (`C3_REAUDIT_R2.md`).
- **Ràng buộc:** **không chạy pytest/docker/build**; mọi khẳng định dưới đây dựa trên đọc code thật + probe pure-function, không suy diễn.

## Verdict

**`AGREE` — N-F1..N-F4 đều đã đóng thật; 0 P0, 0 P1 mới. ĐỦ điều kiện B9, kèm 4 reservation không chặn.**

Vòng 3 chuyển từ `NEED_REVISION` sang `AGREE`: gate coverage đã xuống cấp từng bar, delta warm-up đã theo metric, fallback 1m đã rollup đúng, và 1D đã đi qua `pricing.effective_ohlc` theo Owner chốt `adj_close` SSOT. Tôi tự probe engine (không pytest) — 7/7 assertion khớp, kể cả hướng đảo ngược (bar đầu partial, bar cuối full) mà vòng 2 từng bỏ sót. Các vấn đề còn lại là reservation/fail-closed, không làm sai tín hiệu trên dữ liệu đạt chuẩn.

## Trả lời N-F1..N-F4

| Finding v2 | Trạng thái | Bằng chứng auditor kiểm chứng |
|---|---|---|
| **N-F1** (gate lấy `rows[0]` cho cả mảng) | **ĐÓNG** | `cvd_analytics.py:79-104`: chấp nhận `cvd_source`/`coverage_ratio` dạng `str|list`, `list(...)[-n:]` căn đúng **n bar cuối** (in-range); vòng lặp `for item, source, coverage in zip(...)` gán `skipped_low_coverage` **per-bar**, và `if item['analytics_status']=='skipped_low_coverage': continue` (`cvd_analytics.py:111-112`) nên bar kém **không bao giờ bị gán signal**. `views.py:210-213` truyền `sources`/`coverages` lấy từ `all_rows = warm_rows + rows` — độ dài `20+n`, engine cắt `[-n:]` ⇒ khớp in-range. Probe: `[full*24 + partial]` → status[23]=`active`, status[24]=`skipped_low_coverage`, signal[24]=`None`; đảo ngược `[partial + full*24]` → status[0]=skipped, status[24]=active; scalar backward-compat vẫn `active`. **Không có lệch độ dài warm-up.** |
| **N-F2** (warm-up luôn market-based) | **ĐÓNG** | `views.py:199-204`: `.values()` đã thêm `buy_volume`, `sell_volume`. `views.py:206-211` `_delta_of(r)`: có `'delta'` thì dùng (row in-range đã metric-aware), không thì `metric=='market'` → market fields, else → whale fields. Cả 2 call site đều truyền `metric=self._metric` (`views.py:689`, `views.py:916`); default vẫn `'whale'` nhưng giờ warm-up dùng đúng whale. |
| **N-F3** (fallback 1m lấy `.first()`, không rollup) | **ĐÓNG** | `views.py:177-192`: khi không có `1H`, lấy toàn bộ `1m` trong `[hour, hour+1h)` order by `datetime`, rồi `open=minutes[0].open`, `high=max(...)`, `low=min(...)`, `close=minutes[-1].close` — rollup O/H/L/C đúng §119. Không có `minutes` → `_bar` trả `None` → `views.py:203-205` trả stub `skipped_low_coverage` (fail-safe, không crash). |
| **N-F4** (`DailyPrice.close` vi phạm SSOT) | **ĐÓNG** | `views.py:164-175`: `from market_data.pricing import effective_ohlc`; gọi `effective_ohlc(dp)` trên **model instance**. Đã đọc `pricing.py:39-43` — `_field` dùng `getattr` cho model instance ⇒ gọi hợp lệ. `pricing.py:82-113` trả 4-tuple `(o,h,l,close)` với close=`adj_close` (O/H/L nhân `adj_factor`) hoặc `None` khi cả hai thiếu / `unmapped_cafef` khi flag bật. `views.py:168-169` check `ohlc is None or any(x is None for x in ohlc)` → trả `None`, bar bị skip. Không còn đọc `dp.close` trực tiếp. Khớp Owner chốt trong Entry 705 + yêu cầu "all price sources adj_close SSOT". |

## Findings mới

**Không có P0/P1 mới.** Các điểm còn lại là reservation/minor:

| ID | Mức | file:line | Thực tế | Đề xuất |
|---|---|---|---|---|
| N3-F1 | minor | `views.py:157-165` | Early-return `rows[0]` vẫn còn: nếu **bar đầu**partial/whale-fallback thì toàn mảng bị `skipped_low_coverage` dù engine đã hỗ trợ per-bar. Fail-closed (không tạo tín hiệu sai), nhưng gây false-negative ở history bắt đầu bằng ngày coverage thấp | Bỏ early-return, để engine per-bar quyết định; hoặc ghi rõ đây là hành vi cố ý fail-closed |
| N3-F2 | minor | `views.py:168-169` | `effective_ohlc` có thể trả tuple có O/H/L=`None` (adj_close có nhưng raw O/H/L thiếu, `pricing.py:103-105`). Code bắt đúng → **toàn bộ array** bị skip do 1 bar hỏng | Chấp nhận được (an toàn); có thể thu hẹp thành skip riêng bar đó nếu cần |
| N3-F3 | reservation | `views.py:193-197`; `CODE_CHANGE_AUDIT_LEDGER.md:83` | Khung `1h` vẫn đọc OHLC thô từ `IntradayBar` — model **không có `adj_close`** (Entry 705 đã ghi "cần slice riêng"). Owner chốt "mọi price source dùng adj_close SSOT" chưa thể áp dụng trọn vẹn cho intraday | Coordinator ghi reservation vào Entry: `1h` analytics dùng raw IntradayBar cho tới khi có slice adjusted-intraday; không sửa trong C3 |
| N3-F4 | minor | `views.py:174-192` | Mỗi bucket vẫn 1 query OHLC (N+1) ở history — đã nêu ở N-F6 vòng 2, chưa tối ưu | Batch query `__in`; không chặn B9 |

## Cổng đã chạy / CHƯA CHẠY

**Đã chạy bởi auditor (read-only, không pytest/docker/build):**
- `git status --short`: 3 file evidence untracked; **không có file code/migration/shared ngoài scope**.
- `git log --oneline -10`: claim `7145906d6` → fix v1 → fix v2 → fix v3 `3499c9ee5`; thứ tự claim-trước-code đúng.
- `git diff origin/dev...HEAD` (4 file, +468/-12) — đọc toàn bộ hunks `views.py`, `cvd_analytics.py`, test.
- `node packages/web/scripts/check-multi-agent.mjs` → **exit 0**, `0 lỗi, 0 trùng số migration — PASS`.
- Probe Python trực tiếp `cvd_analytics.py` (`PYTHONDONTWRITEBYTECODE=1`, không ghi repo): **7/7 OK** — per-bar gate 2 hướng + scalar compat + positive divergence `True` (`score=5.1429`).
- Đọc `market_data/pricing.py:1-113` xác nhận return shape & model-instance support; `market_data/models.py` xác nhận `IntradayBar` không có field `adj_close`.
- Head ledger = `## Entry 707` (C2, line 1).

**CHƯA CHẠY (ghi rõ, không suy ra):**
- **32/32 BE test** — chỉ có lời báo của tác giả; auditor **không chạy pytest** theo lệnh.
- `py_compile`, `tsc`/build, Docker, **deploy staging / probe 4 CSV TV** — **CHƯA CHẠY**.
- Query thực tế `DailyPrice.adj_close`/`IntradayBar` trên staging để đo N3-F3 — **CHƯA CHẠY**.

## Kết luận (B9 readiness + Entry)

**B9 readiness: SẴN SÀNG — verdict `AGREE`.** 0 blocker / 0 P1 mới; 3 vòng re-audit đã đạt cổng ra (v1 blocker → v2 4×P1 → v3 đóng hết). Coordinator được phép cho B9 với các reservation đã liệt kê.

**Reservation chuyển coordinator/Owner lúc bàn giao:**
1. N3-F1 — early-return `rows[0]` fail-closed: giữ nguyên có ghi chú, hoặc bỏ để engine per-bar quyết định.
2. N3-F3 — `1h` dùng raw `IntradayBar` (không có `adj_close`): ghi reservation vào Entry; không sửa trong C3.
3. 32/32 pytest + staging probe **CHƯA CHẠY** bởi auditor — chỉ có evidence của tác giả; nếu policy yêu cầu tự chạy, đây là điều kiện bổ sung do coordinator quyết.
4. N3-F2/N3-F4 — minor, có thể đóng ở slice tối ưu read-path.

**Entry:** head ledger hiện tại `## Entry 707` (C2). C3 **chưa append Entry**, claim vẫn `in-progress`. **Phải đọc lại head lúc merge để lấy số kế tiếp (dự kiến 708 nhưng KHÔNG hardcode)**. Evidence `c3-gates.md` + 3 file `C3_REAUDIT*.md` đang untracked — cần commit cùng slice. Sau merge: rebase → chạy lại gate sau rebase → append 1 Entry riêng → claim `done` → PR; không commit file shared, không tạo migration, không deploy khi chưa có lệnh.
