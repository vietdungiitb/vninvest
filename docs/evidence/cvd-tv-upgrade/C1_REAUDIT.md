# RE-AUDIT ĐỘC LẬP — C1 / True Coverage & SR-01..SR-04 (2026-11-29)

- **Vai trò:** Staff+ auditor độc lập, **không phải tác giả slice**. READ-ONLY (không chạy pytest/docker/build/deploy).
- **Đối tượng:** `feat/c1-true-coverage` @ `4e712e179` · merge-base `origin/dev @ 38fdd2933`.
- **Nguồn đối chiếu:** `docs/PLAN_CVD_PHASE2_TV_PARITY_AND_COVERAGE_20261128.md` REV.2 (đã merge vào tree này) · `docs/evidence/cvd-tv-upgrade/CONSENSUS_CVD_PHASE2_20261128.md` · `docs/evidence/cvd-tv-upgrade/c1-gates.md` · `git diff origin/dev...HEAD` · code thật.
- **Tiêu chí:** PLAN §43–§76 (đã qua 2 vòng audit B3, verdict `AGREE`) + consensus §2/§3 (`R-3`, fail-before đỏ thật + control dương tính).

---

## Verdict

**NEED_REVISION** — 4 findings P1 + 4 findings P2.

SR-01 (coverage thật) và SR-02 (timezone) **đúng và có giá trị**. `trade_count` sum ở cả 2 read-path **đúng**. Nhưng **SR-04 về bản chất chưa được thi hành** (hàm guard là dead code, không bao giờ được gọi trong data path), **SR-03 history sai công thức đã chốt** (dùng `min` trên mọi bucket, trong plan là trung bình trên `tick_days`), và **`data_quality` vẫn hard-code `verified`** dù plan yêu cầu ánh xạ 3 trạng thái từ `cvd_source`. Ba trong bốn mục SR bị khiếm khuyết thực chất; 12/12 test xanh không chạm vào các dòng `views.py` đã đổi. Chưa đạt cổng ra để merge.

---

## Kiểm chứng Q-C1 & SR-02/03/04

### 1. Q-C1 — ngưỡng, clamp, chia 0, shares âm

| Kiểm tra | Kết quả | Bằng chứng |
|---|---|---|
| `>=0.80 → full_tick`, `(0,0.80) → partial_tick`, `0 → whale_fallback_only` | **ĐÚNG** (khi `daily_volume > 0`) | `session_facts_engine.py:374-379`; test `test_true_coverage.py:26-31` |
| `full_tick` có yêu cầu `> 0` | **CÓ** — `ratio <= 0` trả `whale_fallback_only` trước nhánh `>=0.80` | `:377-379` |
| Clamp `1.0` | **ĐÚNG** | `:371` `min(...,1.0)`; test `1500/1000 → 1.0` |
| Cảnh báo `raw_ratio > 1.05` | **CÓ** (log) nhưng **thiếu cờ `over_coverage_detected = True`** theo PLAN §52 | `:443-445` |
| Chia cho 0 | **AN TOÀN** — `if not daily_volume or daily_volume <= 0: return 0.0` | `:369-370`:443 |
| `tick_shares < 0` | **KHÔNG có guard**: ratio âm → rơi vào `whale_fallback_only`. `volume` trong schema kỳ vọng ≥ 0 nên không phát sinh thực tế; auditor **CHƯA XÁC MINH** constraint DB | `:371`,`:377` |
| `round(...,4)` theo PLAN §52 | **KHÔNG có**. `651700/3123700` trả `0.2085697…`, không phải `0.2086`. Fail-before §73 ghi `≈0.2086` nên không vi phạm cứng, nhưng lệch contract | `:371` |

**Q-C1 case biên (quan trọng):** PLAN §53 chốt *"daily_volume thiếu hoặc `<=0`: `coverage_ratio = 0.0` **và khi `tick_shares > 0` → `cvd_source = 'partial_tick'`**"*. Implementation gọi `classify_cvd_source(all_shares, daily_volume or 0)` (`:455`) → với `daily_volume=0` luôn trả `whale_fallback_only` dù tick vẫn tồn tại. Gates `:9` ghi nhận Q-C1 dạng rút gọn (`0 → whale_fallback_only`) nên có vẻ "đúng theo owner", nhưng **đã làm mất phân biệt của REV.2 §53**. Theo Rule 15 đây là *under-reporting* (dữ liệu có thật nhưng bị báo là fallback), không phải bịa dữ liệu — an toàn hơn về mặt không lừa người dùng, nhưng **sai hợp đồng đã duyệt** và che mất tín hiệu tick có sẵn. Xem F-04.

### 2. SR-02 — `make_aware` / Asia/Ho_Chi_Minh

`session_facts_engine.py:358` dùng `dj_timezone.make_aware(datetime.combine(session_date, time.min))`. Django `make_aware(value, timezone=None)` mặc định `get_current_timezone()`; với `USE_TZ=True`, `TIME_ZONE='Asia/Ho_Chi_Minh'` (`settings.py:354,356`) → biên `[00:00 ICT, 00:00 ICT ngày sau)` khớp `IntradayTick.timestamp` (aware UTC, Django tự convert khi query tại `:362`). `end = start + 1 day` đúng vì ICT không DST. **ĐÚNG**, tương đương PLAN §63 (chỉ khác việc không truyền explicit `get_current_timezone()`). Lưu ý nhỏ: nếu chỗ nào đó `timezone.activate()` tz khác trước khi gọi hàm này thì biên sẽ đổi — auditor **CHƯA XÁC MINH** toàn repo về `timezone.activate()`; rủi ro thấp.

### 3. SR-03 — tổng hợp top-level

**Đúng:** `trade_count = sum(...)` ở cả history (`views.py:568`) và single-session (`views.py:713`); không còn `buckets[0]` / `bucket_rows[0]` nào sót lại (grep toàn `views.py` — sạch).

**Sai (P1):** PLAN §68 chốt công thức history = **trung bình `coverage_ratio` trên `tick_days`**, `cvd_source = full_tick` **iff mọi `tick_days` đều `full_tick`**, ngược lại `partial_tick`; riêng `len(tick_days)==0` → `whale_fallback_only`. Implementation thay bằng `min` trên **toàn bộ** `buckets` (`views.py:560-565`) và `min` theo priority map (`whale=0 < partial=1 < full=2`).

Hệ quả cụ thể, có bằng chứng trong chính code:
- `views.py:501-517` **chèn bucket giả** cho các ngày có `DailyPrice` nhưng không có `SessionFactsBucket`, với `cvd_source='whale_fallback_only'`, `coverage_ratio=0.0`. Các dòng giả này nằm trong `buckets` (`:519-521`) → `min` kéo top-level xuống `0.0` / `whale_fallback_only` **ngay cả khi mọi ngày có tick thật đều `full_tick`**. Đây là regression do chính SR-03 gây ra.
- Fail-before 2 của PLAN §75: 3 ngày `[whale cov=0, partial cov=0.5, full cov=1.0]` → kỳ vọng `coverage_ratio == 0.75`, `cvd_source == 'partial_tick'`. Với `min`: `0.0` + `whale_fallback_only` → **không đạt AC đã duyệt**.
- Ở single-session (`:705-709`), mọi bucket trong cùng `SessionFacts` đều nhận chung giá trị phiên từ `(market or {})` (`session_facts_engine.py:304-305`) nên `min` ≡ `bucket_rows[0]` — **vô hại về kết quả**, nhưng vẫn lệch PLAN §69 (vốn chốt lấy `bucket_rows[0]`). Đây là điểm khác với history: không phải bug, chỉ là sai thiết kế đã chốt.

### 4. SR-04 — guard đơn vị

`is_unit_mismatch` (`session_facts_engine.py:382-391`) trả đúng cho 2 case test: `300 vs 500 → False`, `300000 vs 500 → True` (ratio 600x), không dùng ngưỡng cứng `<1000`. **Nhưng hàm này chỉ được gọi từ test** — grep toàn repo cho thấy 5 match: 1 định nghĩa, 2 assert trong `test_true_coverage.py:56,58`, 1 import, 1 dòng evidence. **Zero call site trong data path.**

Data path vẫn `value = int(Decimal(str(row['price'])) * shares)` tại `:418` — **không có normalize ×1000, không có `logger.warning`, không có `ref_close`** trong signature `_aggregate_market_from_rows` (`:394-396`) dù PLAN §47/§48/§71 yêu cầu `ref_close` truyền từ `DailyPrice.close` (unadjusted). Hệ quả: **15 tick lỗi đơn vị/5 mã** từ probe staging (ledger Entry 701) vẫn tạo `price*volume` sai **1000×** — đúng thứ mà SR-04 được giao sửa. Fail-before 3(a) PLAN §76 (`close=50000`, `price=50`, `vol=100` → `value=5_000_000`) **không được implement cũng không được test**; test chỉ check boolean. Xem F-01.

Ngoài ra, nếu sau này wire hàm này vào, ngưỡng `ratio < 0.1` **rộng hơn** PLAN §71 (vốn yêu cầu đồng thời `ref_close>=5000`, `0<price<1000`, `ref_close/price>=100`) → có thể flag cả cặp giá thấp hợp lệ (vd `3000 vs 50000` = 0.06). Cần chốt lại trước khi wire.

---

## Chống xanh giả

| Cơ chế | Đánh giá |
|---|---|
| Fail-before = `ImportError: cannot import name 'compute_coverage_ratio'` → `FAILED (errors=4)` (`c1-gates.md:26`) | **Hợp lệ nhưng yếu.** Chứng minh helper chưa tồn tại, **không** chứng minh hành vi cũ sai. PLAN §73–§76 yêu cầu fail-before *hành vi* (`cov≈0.2086`/`partial_tick`/`data_quality=partial_tick`; `trade_count==35`; `value==5_000_000`). Tác giả thay bằng test tồn tại helper → không đạt tiêu chí "đỏ thật" của consensus §37/L-V04. |
| Pass-after `Ran 12 tests ... OK` (3 file) | **Không đủ phủ.** `test_true_coverage.py` chỉ 4 test, **0 test chạm `views.py`** — tức là 0 test cho `min`/`sum`/`data_quality` ở `:560-568,705-713`, dù đó là phần SR-03 vừa đổi. Cũng 0 test cho SR-04 data path, 0 test cho history 3 ngày, 0 test cho case `daily_volume=0` + shares>0. Xanh 12/12 không loại trừ F-02/F-03. |
| Assert số cụ thể (`800/1000=0.8`, shares=80, aware timestamp, `300 vs 500`) | **Tốt** — đúng là assert giá trị, không phải tautology. Nhưng chỉ phủ engine, không phủ view. |
| Tuyên bố regression `test_min_value_floor_and_empty_state` (`200 != 400`) là pre-existing | **Chấp nhận theo hồ sơ** (gates `:33`; đã tái hiện ở S2/S5 trên base). Auditor **CHƯA CHẠY** nên không tự xác minh; không quy lỗi cho C1. |
| `c1-gates.md:19` mô tả `is_unit_mismatch` như một phần của "thay đổi" | **Gây hiểu nhầm**: liệt kê hàm được định nghĩa, không nói rõ hàm không được gọi. Đọc evidence dễ kết luận SR-04 đã xong. |
| `data_quality` (`views.py:556-558`, `:700-702`) | Vẫn `fallback='verified'` khi `metric='market'`; `_reconciliation_quality` (`:97-104`) chỉ đọc `GlobalSymbolCoverage.detail.data_quality` của S6. Không có nhánh `partial_tick`/`degraded` theo PLAN §57-61. |

---

## Findings (ID | mức | file:line | thực tế | tác động | đề xuất)

| ID | Mức | file:line | Thực tế | Tác động | Đề xuất |
|---|---|---|---|---|---|
| F-01 | **P1** | `session_facts_engine.py:382-391`, `:394-396`, `:418`; `test_true_coverage.py:53-58` | `is_unit_mismatch` là dead code; `_aggregate_market_from_rows` không có `ref_close`, không normalize | 15 tick lỗi đơn vị tiếp tục sai **1000×** trong `market_buy_value` / `market_sell_value` / whale threshold (`>=500_000_000` tại `:431`) → CVD sai độ lớn. SR-04 chưa sửa được cái nó được giao sửa | Thêm `ref_close` vào signature + wire guard ngay trước `:418`: nếu mismatch → `effective_price = price*1000` + `logger.warning`, hoặc ít nhất loại tick khỏi aggregate; dùng điều kiện PLAN §71 (`close>=5000`, `0<price<1000`, `close/price>=100`) thay vì `ratio<0.1`; thêm test assert **value** `5_000_000` (fail-before 3a) |
| F-02 | **P1** | `views.py:501-521`, `:560-565`; PLAN `:66-68`,`:75` | History lấy `min` trên **mọi** bucket, gồm bucket giả `whale_fallback_only cov=0`; plan chốt trung bình trên `tick_days` | Bucket giả kéo top-level về `0.0`/`whale_fallback_only` ngay cả khi mọi ngày thật `full_tick`; fail-before 2 kỳ vọng `0.75`/`partial_tick` → **fail**. Sai lệch báo cáo coverage toàn phiên | Implement đúng §66-68: lọc `tick_days`, `coverage_ratio = round(avg,4)`, `cvd_source = full_tick iff all(full_tick) else partial_tick`, `len==0 → whale_fallback_only`. Thêm test history 3 ngày (plan §75) trước khi merge |
| F-03 | **P1** | `views.py:556-558`, `:700-702`, `:97-104`; PLAN `:57-61`,`:73` | `data_quality` không ánh xạ từ `cvd_source`; fallback vẫn `'verified'` cho `metric='market'` | Trường hợp VHM 20,86% vẫn có thể trả `data_quality='verified'` khi S6 không có detail → đúng bug SR-01 ban đầu mà C1 phải đóng; fail-before 1 (`data_quality=='partial_tick'`) không đạt | Tính `data_quality` từ `cvd_source` theo bảng 3 trạng thái PLAN §59-61 làm fallback cho `_reconciliation_quality`; ưu tiên S6 detail nếu có nhưng **không** để `verified` đè `partial_tick`/`degraded`. Thêm assert vào fail-before 1 |
| F-04 | **P1** | `session_facts_engine.py:455`; PLAN `:53`; consensus `:36` (Rule 15) | `daily_volume=0` + `tick_shares>0` → `whale_fallback_only` thay vì `partial_tick` như REV.2 §53 | Dữ liệu tick có thật bị báo là fallback; mất tín hiệu phân loại dù Rule 15 không bị vi phạm theo nghĩa bịa dữ liệu. Contract plan vs code lệch | Tách riêng: `if not daily_volume: return 'partial_tick' if tick_shares>0 else 'whale_fallback_only'`. Nếu owner muốn giữ Q-C1 rút gọn thì **sửa lại PLAN §53 + xin owner chốt lại**, không được giữ 2 nguồn mâu thuẫn |
| F-05 | P2 | `session_facts_engine.py:443-445`; PLAN `:52` | Mới chỉ `logger.warning`; không set `over_coverage_detected`; format `%.3f` thay `%.4f` | Duplicate tick trước/ngoài S3 vẫn bị `min(...,1.0)` che ở output; mất tín hiệu cảnh báo có cấu trúc | Thêm key `over_coverage_detected` vào dict trả về + format `%.4f`; đưa vào test |
| F-06 | P2 | `session_facts_engine.py:371` | Thiếu `round(...,4)` | Giá trị trả `0.2085697…` không khớp `0.2086` mà plan dùng làm ví dụ; dễ gây lệch assertion FE | `return round(min(...),4)` |
| F-07 | P2 | `session_facts_engine.py:261`,`:265`,`:518-525`,`:560-566`; PLAN `:49` | `_build_bucket_rows` tự gọi lại `_aggregate_market_from_rows` **không truyền `daily_volume`**; `compute_session_facts_for_all_active` gọi aggregate 2 lần (dòng gọi thừa `:507` của S5 vẫn còn) | Top-level bucket lấy `cvd_source`/`coverage_ratio` từ `market` (đúng) nhưng bucket values từ aggregate khác → dễ drift nếu sửa `market` sau này; thêm 1 query `DailyPrice` mỗi symbol mỗi lần materialize | Truyền `daily_volume` xuyên qua `_build_bucket_rows`; bỏ dòng gọi thừa theo PLAN §49 |
| F-08 | P2 | `docs/CLAIMS.md` dòng cuối; `docs/CODE_CHANGE_AUDIT_LEDGER.md` head `Entry 701`; `c1-gates.md:19` | Claim ghi "Entry cập nhật sau rebase" nhưng **diff không đụng ledger**; head `dev` vẫn `Entry 701` | Thiếu vết kiểm toán bắt buộc (AGENTS.md / documentation-evidence-rule). Merge lúc này sẽ không có Entry cho code change | Sau rebase lên `dev`, prepend **Entry 702** (số phải đọc lại head thực tế lúc merge, không hardcode) + cập nhật claim sang `done` |

---

## Cổng đã chạy / CHƯA CHẠY

**Auditor tự chạy (read-only):**

| Lệnh | Kết quả |
|---|---|
| `git rev-parse --abbrev-ref HEAD` | `feat/c1-true-coverage` — **khớp** tên agent trong claim `c1-true-coverage` |
| `git merge-base origin/dev HEAD` | `38fdd2933` — khớp base đã khai |
| `git status --short` | 1 file untracked `c1-gates.md`; **không** có file lạ / migration / staging config |
| `git diff --numstat origin/dev...HEAD` | 4 file tracked + 1 claim; **không migration**, **không deny-list**, **không ghi staging** |
| `git log --oneline origin/dev..HEAD` | 4 commit: `claim` → `test` → `code` → `fix tz`. **Claim trước code — đúng protocol** |
| `node packages/web/scripts/check-multi-agent.mjs` | `0 lỗi, 0 trùng số migration — PASS` (nhiều warning stale claim cũ, pre-existing) |
| `git log -3 -- docs/CODE_CHANGE_AUDIT_LEDGER.md` + head tree vs `origin/dev` | Head = `Entry 701` ở cả hai; **chưa có Entry của C1** → F-08 |

**CHƯA CHẠY (auditor không chạy theo scope; số liệu của tác giả chỉ ghi nhận, không tự xác minh):**

- `pytest` fail-before/pass-after trên VPS DB `c1_coverage` (`c1-gates.md:26-27`) — **CHƯA CHẠY**. Không tin `errors=4` / `12/12` thay cho tự chạy.
- Regression 66 test `market_serving` (1 fail pre-existing) — **CHƯA CHẠY**.
- `py_compile` 3 file, `pre-push-gate` 36 PASS — **CHƯA CHẠY**.
- `makemigrations --check --dry-run` — **CHƯA CHẠY** (không có migration trong diff nên rủi ro thấp, nhưng vẫn là gate chưa chạy).
- Deploy staging / probe coverage thật 4 mã `VIC/VCB/TPB/VHM` — **CHƯA CHẠY** (đúng Q2/Q8 khóa; `c1-gates.md:46` ghi nhận minh bạch).

---

## Kết luận (B9 readiness + Entry)

**B9 readiness: CHƯA SẴN SÀNG MERGE.** Không phải vì code sai toàn bộ — nền SR-01/SR-02/trade_count đã đúng và nên giữ — mà vì 4 P1 ở trên làm cho slice **không đạt AC đã được Owner duyệt** (fail-before 1, 2, 3 của PLAN §73-76) và để SR-04 ở trạng thái "có hàm nhưng không có tác dụng". Gate xanh 12/12 không cứu được các lỗi này vì test không chạm `views.py` và không assert value sau normalize.

Điều kiện để nâng verdict lên `AGREE`:
1. Đóng F-01 (wire SR-04 + test value 5_000_000 + control penny).
2. Đóng F-02 (history = avg trên `tick_days` + test 3 ngày → `0.75`/`partial_tick`).
3. Đóng F-03 (ánh xạ `data_quality` 3 trạng thái + assert fail-before 1).
4. Đóng F-04 (chọn một trong hai: sửa code theo PLAN §53 **hoặc** sửa PLAN §53 theo Q-C1 rút gọn và xin Owner chốt lại — không được giữ mâu thuẫn).
5. Re-run fail-before **hành vi** (không chỉ ImportError) + pass-after có ít nhất 1 test chạm `views.py`; re-run `check-multi-agent` sau rebase.
6. Prepend Entry mới tại head ledger thực tế lúc merge (hiện `701` → dự kiến `702`; **đọc lại head khi merge**, không hardcode) và ghi rõ CHƯA CHẠY staging.

Sau khi đủ 6 mục, re-audit vòng 2 mới được phép báo `AGREE`. Hiện tại: **NEED_REVISION**.
