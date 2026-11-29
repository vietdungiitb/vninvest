# RE-AUDIT ĐỘC LẬP VÒNG 2 — C1 (2026-11-29)

- **Auditor:** Staff+ độc lập, không phải tác giả slice. READ-ONLY — **không** chạy pytest/docker/build/deploy.
- **Đối tượng:** `feat/c1-true-coverage` @ `ba357d0d9` (merge-base `origin/dev @ 38fdd2933`, commit sửa `ba357d0d9`).
- **Đối chiếu:** `PLAN_CVD_PHASE2_TV_PARITY_AND_COVERAGE_20261128.md` REV.2 §53/§57-61/§64-71 · `CONSENSUS_CVD_PHASE2_20261128.md` · `git diff origin/dev...HEAD` · code thật · `C1_REAUDIT.md` vòng 1.
- **Mục tiêu:** đóng F-01..F-04 (đều P1) mà không sinh P0/P1 mới.

---

## Verdict

**AGREE (có reservation)** — F-01, F-02, F-03, F-04 **đều đã được sửa thực chất**, khớp plan REV.2 đã duyệt. **Không tìm thấy P0/P1 mới.** Chỉ còn 4 reservation P2 (evidence lỗi thời, ledger chưa có Entry, claim/hygiene, thay đổi hành vi S6 được phép theo plan). Mức này đủ để coi slice sẵn sàng về mặt kỹ thuật; việc merge chỉ nên tiến hành sau khi đóng R-1/R-2/R-3.

---

## Trả lời F-01..F-04

### F-01 (P1) — SR-04 dead code → **ĐÃ ĐÓNG**

`session_facts_engine.py:397-401` giờ nhận `*, daily_volume=None, ref_close=None`. Normalize nằm **trực tiếp trong data path** tại `:424-431`:

```
ref_close >= 5000 and 0 < price < 1000 and ref_close / price >= 100
→ logger.warning(...) ; price = price * 1000
```

Khớp chính xác PLAN §71 (bao gồm dùng `DailyPrice.close` unadjusted, không `adj_close`). Nguồn `ref_close`: `compute_market_cvd_from_ticks:483-489` và materialization `:536-543`/`:581-588` đều query `DailyPrice.close` theo `(symbol, session_date)`.

**Không đụng penny/CW hợp lệ:** điều kiện `ref_close >= 5000` loại control `close=500`; điều kiện `ratio >= 100` loại giá thấp tầm thường so với close. Test `test_true_coverage.py:51-63` assert **giá trị thực**: (a) `close=50000`, `price=50`, `vol=100` → `market_buy_value = 5_000_000` ✅ đúng fail-before 3(a) PLAN §76; (b) `close=500`, `price=500`, `vol=100` → `50_000` ✅ không nhân 1000×. Đây là bước tiến quyết định so với vòng 1 (khi đó chỉ test boolean của hàm chết).

### F-02 (P1) — history `min` trên mọi bucket → **ĐÃ ĐÓNG**

`views.py:107-116` `_c1_tick_days` lọc đúng điều kiện PLAN §66: `trade_count>0 or market_buy_value>0 or market_sell_value>0 or auction_value>0`.

- `:118-125` `_c1_history_source`: `whale_fallback_only` nếu `len(tick_days)==0`; ngược lại `full_tick` **iff** `all(d.cvd_source == 'full_tick' for d in tick_days)`, else `partial_tick` — khớp PLAN §68.
- `:127-132` `_c1_history_coverage`: `round(sum(coverage)/len, 4)` trên `tick_days` — khớp PLAN §68, không còn bị bucket giả `whale_fallback_only cov=0` (`:501-517`) kéo về 0.
- `:596-598` history dùng cả 3 helper; `:602` `trade_count = sum(...)` giữ nguyên.
- `:736-737` single-session quay về `bucket_rows[0]` cho source/coverage đúng PLAN §69; `:744` vẫn `sum(trade_count)`.

Test `test_c1_api.py:58-74` dựng đúng kịch bản fail-before 2 PLAN §75: 3 ngày `[whale cov=0 tc=0, partial cov=0.5 tc=25, full cov=1.0 tc=10]` → assert `coverage_ratio≈0.75`, `cvd_source='partial_tick'`, `trade_count=35`, `data_quality='partial_tick'`. Đây là behavioral fail-before thật, không phải ImportError.

### F-03 (P1) — `data_quality` hard-code `verified` → **ĐÃ ĐÓNG**

`views.py:134-142` `_c1_data_quality` ánh xạ đúng bảng PLAN §57-61: `whale → derived_from_whale_alerts`; `market+full_tick → verified`; `market+partial_tick → partial_tick`; `market+whale_fallback_only → degraded`; unknown → `degraded` (fail-closed). Dùng ở history `:596` và single-session `:738-741`. Test chạm cả 3 nhánh: `test_c1_api.py:56` (`partial_tick`), `:74` (`partial_tick` history), `:76-81` (`derived_from_whale_alerts`).

Về câu hỏi riêng *"whale luôn `derived_from_whale_alerts` dù S6 degraded có chấp nhận được không"*: **CÓ — đúng PLAN §58** (đây là bảng đã chốt, không phải suy diễn). PLAN §56 chỉ cấm C1 ghi đè `GlobalSymbolCoverage.detail` của S6; C1 không đụng model đó. Tuy nhiên đây là thay đổi hành vi so với S6 (`_reconciliation_quality:97-104` giờ **không còn call site nào** — grep toàn `src` chỉ còn định nghĩa), nên ghi reservation R-4.

### F-04 (P1) — `daily_volume=0` + shares>0 → whale → **ĐÃ ĐÓNG**

`session_facts_engine.py:374-382` thêm nhánh sớm: `if not daily_volume or daily_volume <= 0: return 'partial_tick' if tick_shares>0 else 'whale_fallback_only'` — đúng PLAN §53, Rule 15 không che tín hiệu tick có thật. `compute_coverage_ratio:369-370` vẫn trả `0.0` cho trường hợp thiếu volume đúng PLAN §53. Test `test_true_coverage.py:65-66` assert `classify_cvd_source(100, 0) == 'partial_tick'`.

---

## Findings mới

**Không có P0/P1 mới.** Các điểm dưới đây là reservation P2, không chặn code:

| ID | Mức | file:line | Thực tế | Tác động | Đề xuất |
|---|---|---|---|---|---|
| R-1 | P2 | `docs/evidence/cvd-tv-upgrade/c1-gates.md:20,27,29,42` | Evidence **vẫn cũ**: mô tả SR-03 là `worst-case`/`coverage min`, ghi `12/12`, chưa nhắc normalize SR-04 hay 4 fix | Người đọc evidence tưởng slice vẫn ở trạng thái vòng 1; audit trail không khớp code. Tổng mới 17 test (12 cũ + 2 bổ sung trong `test_true_coverage` + 3 file `test_c1_api`) không được phản ánh | Cập nhật `c1-gates.md`: mô tả avg-on-tick-days + bucket_rows[0], 17 test, fail-before hành vi, F-01..F-04 đóng; ghi rõ test VPS đã chạy lại hay chưa |
| R-2 | P2 | `docs/CODE_CHANGE_AUDIT_LEDGER.md` head; `docs/CLAIMS.md` dòng cuối | Head `origin/dev` và tree đều **Entry 701**; diff không đụng ledger; claim vẫn `in-progress`, note "Entry cập nhật sau rebase" | Thiếu Entry bắt buộc sau thay đổi code (AGENTS.md / documentation-evidence-rule) | Sau rebase, đọc head thực tế rồi prepend **số kế tiếp** (dự kiến 702 nhưng **không hardcode** — có agent khác merge); đổi claim sang `done` |
| R-3 | P2 | `docs/CLAIMS.md` dòng cuối; `views.py:97-104`; `session_facts_engine.py:385-394` vs `:427-430` | Claim scope chỉ liệt kê `test_true_coverage.py`, thiếu `test_c1_api.py` + 2 file re-audit. `_reconciliation_quality` thành dead code. `is_unit_mismatch` (10x/0.1x) là helper test trong khi guard thật dùng 100x | Drift: maintainer có thể wire nhầm `is_unit_mismatch` vào data path với ngưỡng khác; claim không phản ánh file đã đổi | Bổ sung scope claim; ghi chú rõ `is_unit_mismatch` chỉ là test helper, guard thật nằm inline; cân nhắc xóa/unify để có 1 SSOT |
| R-4 | P2 | `views.py:97-104`, `:596`, `:738-741`; PLAN §56-61 | API `data_quality` không còn đọc `GlobalSymbolCoverage.detail` của S6 — kể cả khi S6 `degraded` mà tick `full_tick` thì API vẫn `verified` | Mất tín hiệu reconciliation S6 ở API (không mất ở DB). **Đúng PLAN §57-61** nên không phải bug, nhưng là behavior change cần được owner/S6 biết | Giữ nguyên theo plan; nếu muốn S6 override thì phải sửa PLAN §57-61 + xin chốt, không tự làm ở C1 |

---

## Cổng đã chạy / CHƯA CHẠY

**Auditor tự chạy (read-only):**

| Lệnh | Kết quả |
|---|---|
| `git rev-parse --abbrev-ref HEAD` / `HEAD` / `merge-base origin/dev HEAD` | `feat/c1-true-coverage` · `ba357d0d9` · `38fdd2933` — khớp claim |
| `git status --short` | Chỉ 2 file evidence untracked (`C1_REAUDIT.md` vòng 1, `c1-gates.md`). Không có file lạ, migration hay staging config |
| `git log --oneline origin/dev..HEAD` | 5 commit: `claim` → `test` → `code` → `fix tz` → `fix F-01..F-04`. **Claim trước code — đúng protocol** |
| `git diff --numstat origin/dev...HEAD` | 5 file: `CLAIMS.md` + engine + 2 test + `views.py`. **Không migration, không deny-list, không ghi staging** |
| `node packages/web/scripts/check-multi-agent.mjs` | `0 lỗi, 0 trùng số migration — PASS` (exit 0; nhiều warning stale claim cũ, pre-existing) |
| `git show origin/dev:docs/CODE_CHANGE_AUDIT_LEDGER.md` + head tree | Cùng `Entry 701`; **chưa có Entry C1** → R-2 |
| grep `_reconciliation_quality` / helper `_c1_*` / `is_unit_mismatch` toàn `src` | Xác nhận call site mới, dead helper cũ → R-3/R-4 |

**CHƯA CHẠY (auditor không chạy theo scope; con số của tác giả không tự xác minh):**

- `pytest` fail-before (ImportError 4 errors) / pass-after (12 test) — **CHƯA CHẠY**. Sau round 2 cần **chạy lại** để có con số 17 và behavioral fail-before của `test_c1_api.py`; hiện evidence vẫn ghi 12 (R-1).
- Regression `market_serving` 66 test / 1 fail pre-existing — **CHƯA CHẠY** (đã được xác nhận ở S2/S5 theo hồ sơ).
- `py_compile`, `pre-push-gate`, `makemigrations --check` — **CHƯA CHẠY**.
- Deploy staging / probe coverage thật 4 mã `VIC/VCB/TPB/VHM` — **CHƯA CHẠY** (đúng Q2/Q8 khóa, `c1-gates.md:46` ghi minh bạch).

---

## Kết luận (B9 readiness + Entry)

**B9 readiness: SẴN SÀNG VỀ KỸ THUẬT — verdict `AGREE (reservations)`.** F-01..F-04 đã đóng đúng PLAN §53/§57-61/§64-71 bằng code có thể đọc được và test assert số thật (`0.2086`, `0.75`, `35`, `5_000_000` vs `50_000`). Không có P0/P1 mới. Có thể đi tiếp B9/PR **sau khi** đóng R-1 (evidence 17 test + mô tả SR-03 mới), R-2 (Entry + claim `done`) và R-3 (scope claim/unify guard); R-4 chỉ cần báo cho owner/S6, không chặn.

**Entry:** head hiện `701` ở cả `origin/dev` và tree này. Dùng **số kế tiếp đọc được tại lúc merge** (hiện dự kiến `702`) — không hardcode, vì agent khác có thể merge trước. Claim phải chuyển `in-progress → done` cùng lúc.

Nếu R-1/R-2/R-3 không được đóng trước PR, auditor vẫn giữ verdict `AGREE (reservations)` nhưng **không** coi evidence/ledger là hoàn chỉnh.
