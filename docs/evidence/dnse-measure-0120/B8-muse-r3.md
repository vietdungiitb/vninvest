# B8 RE-AUDIT VÒNG 3 — DNSE-MEASURE-0120 (muse)

- Auditor slot: `opencode/muse-ember-1.1-free#max` (quy tắc provider/slot: khác slot coordinator `opencode-go/muse-ember-1.1-free`, khác planner `opencode-go/subq-savant-1.4-free#max`, khác coder `opencode-go/iceman-contributor-free`; auditor không phải planner/coder của slice).
- Audit root: `e2dd8ef58a4c2ed3c7887869515bfe6d4bf505c4` (= HEAD lúc mở phiên và lúc chốt; fix commits `c896f6de0` mixed-completion + AC3(e) test, `7f3c2d7a9` staticmethod, `e2dd8ef58` gates).
- Worktree: `D:\Mujoco Projects\wt\dnse-measure-0120` · branch `feat/dnse-measure-0120` · đầu phiên `claim:heartbeat` exit 0.
- Ngày đo lại: 2026-12-17 ~20:56 ICT trên VPS staging (image `vninvest-core-api:cutover` id `6f2672b90cf5` — trùng r2).
- Phạm vi: chỉ viết verdict này; không sửa source/test/plan/gates; không đọc verdict r3 của slot auditor kia trước khi chốt.

## Verdict: PASS

**0 blocker · 0 major.** Cổng B8 "0 blocker + 0 major" **ĐẠT**: major của tôi (r2 #1, benchmark double-count mixed-completion) và major của slot kia (AC3(e) false-green) đều đóng thật, có RED-before độc lập cho ca mixed và integration test AC3(e) cắn được đường adapter thật. Còn 4 residual minor/nit không chặn merge (mục 6), ghi nợ B9.

## Bảng đóng/mở

| # | Finding vòng 2 | Trạng thái r3 | Bằng chứng chính |
|---|---|---|---|
| MINE-1 | MAJOR benchmark double-count mixed-completion | **ĐÃ ĐÓNG** | `vnbroker_benchmark.py:176,179,197-201` merged-set; test `test_vnbroker_benchmark.py:95-125`; auditor tự swap code cũ `b97eb4264` → `AssertionError: 3 != 2` exit 1; GREEN 43/43 exit 0 (mục 1) |
| SUBQ-1 | MAJOR AC3(e) integration test false-green (patch symbol benchmark không bao giờ gọi) | **ĐÃ ĐÓNG THẬT** | Test mới `test_vnbroker_benchmark.py:173-199` gọi adapter thật `fetch_price_board_snapshots_batch(['VNM'], source='DNSE')` (`vnbroker_adapter.py:740`), patch đúng seam `vnbroker_adapter._load_quote_class`; import thừa đã bỏ (`vnbroker_benchmark.py:13-18`); log GREEN có warning override DNSE→VCI (mục 2) |
| MINE-2 | MINOR RED dạng ImportError/KeyError chứng minh yếu | **ĐÓNG theo phán quyết r2 + đã cải thiện ở vòng fix** | RED lịch sử không viết lại (trung thực, plan cho phép — tôi đã chấp nhận ở r2 không chặn riêng); test mixed mới có RED assertion-level thật (`3 != 2` tại `test_vnbroker_benchmark.py:120`), auditor tái lập độc lập (mục 1) |
| MINE-3 | MINOR `gates.md` số lẻ test sai (4/5/7, tổng 17≠21) | **ĐÃ ĐÓNG** | Correction note `gates.md:81` đếm thật 5/5/10; tôi đếm lại `def test_`: circuit_fallback=5, realtime_latest=5, daily_history_guard=10, provider_metrics=16, benchmark=7 → 43 khớp GREEN. (Section RED cũ `gates.md:35-39` vẫn giữ số cũ, đã có note hiệu chỉnh ở đầu mục B8-fix — nit trình bày, không sai kết quả.) |
| MINE-4 | MINOR queue-full test không assert + có race | **ĐÃ ĐÓNG (phần cốt lõi)** | `test_provider_metrics.py:197-206`: `_worker_started=True` chặn worker mới cho queue test, assert `qsize()==1` và `fake.add_calls==[]`. Residual: thread consumer cũ từ test trước vẫn sống (subq MINOR-4) nhưng bị block trên queue object cũ; nếu có thread nào thoát ra queue mới thì test FAIL (flake) chứ không false-green — test nay cắn được. Thread leak là nợ test-isolation cũ, không phải regression vòng này. |
| MINE-5 | MINOR batch label theo `observed_sources[0]` (race trộn source) | **ĐÃ ĐÓNG** | `vnbroker_benchmark.py:242-252`: gom unique sources; `label_valid=True` chỉ khi duy nhất và `== requested`; mixed → invalid + `provider_effective` = first non-requested; recommendation loại row invalid (`vnbroker_benchmark.py:292`) nên nhãn đại diện không lọt vào kết luận. |
| MINE-6 | MINOR docstring `record_provider_call` over-promise ("không raise") | **CẢI THIỆN MỘT PHẦN — còn nit mở, không chặn** | `provider_metrics.py:92` nay ghi "best-effort … Không I/O Redis trên caller; put_nowait (có thể drop…)". Nhưng chữ "không raise" vẫn tuyệt đối trong khi `_ensure_worker()` (`provider_metrics.py:102`, thread-start :87) nằm ngoài try — chỉ `queue.Full` được nuốt (:103-106). Mọi call site adapter vẫn bọc try/except (đã verify ở r2) nên runtime fail-open không đổi. Ghi nợ B9: hạ chữ "không raise" xuống "không raise do queue/Redis" hoặc bọc `_ensure_worker`. |
| SUBQ minors | MINOR-1 waiver pre-push thiếu log; MINOR-2 mojibake; MINOR-3 leg dead-code/import thừa; MINOR-4 isolation; MINOR-5 thiếu bảng AC; MINOR-6 plan auditors `CHỜ CHỐT` | **ĐÓNG phần lớn; residual ghi mục 6** | Bảng AC đã có (`gates.md:119-129`); plan auditors đã điền (`docs/PLAN_DNSE_MEASURE_0120.md:155`); mojibake `provider_metrics.py` + `PROBE_REPORT.md` đã sạch (đọc trực tiếp); `_run_dnse_intraday_leg` đã wire vào report (`vnbroker_benchmark.py:400`) + import thừa bỏ; waiver liệt kê đủ commit (`gates.md:131-136`) nhưng tự nhận không có log artifact riêng (CHƯA ĐO) — residual minor chứng cứ. |

## 1. Major của tôi (mixed-completion double-count): đóng thật

- **Fix đúng cơ chế:** mỗi run tạo `merged: set[int]` riêng (`vnbroker_benchmark.py:176`); vòng `as_completed` cộng `id(future)` vào `merged` **trước** khi xử lý (:179); timeout-handler bỏ qua future đã merged (:198-199), future done-chưa-merged thì merge + đánh dấu (:200-201), future chưa-done mới tính timeout sample = budget (:216-221). Mỗi future được đếm đúng 1 lần ở mọi nhánh (kể cả nhánh `result()` raise, vốn append đúng 1 latency ở except :186-194/:208-215). `futures` list giữ reference suốt run nên `id()` không tái sử dụng trong run; `merged` reset mỗi run nên không rò qua run sau.
- **Test mixed-completion có thật sự đỏ-trước/xanh-sau — tôi tự tái lập trên VPS hôm nay:** chép nguyên `vnbroker_benchmark.py` của `b97eb4264` (code cũ) vào worktree VPS tại `e2dd8ef58` (test file mới giữ nguyên), chạy đúng 1 test:
  `FAIL: test_mixed_completion_no_double_count … AssertionError: 3 != 2 tại test_vnbroker_benchmark.py:120 — Ran 1 test in 3.009s — FAILED (failures=1), TEST_EXIT=1`.
  Khớp độc lập với repro của tôi ở r2 (`total=3 samples=3 INVARIANT_BROKEN`) và với gates.md của coder (`gates.md:101-108`). Khôi phục file → GREEN 43/43 (mục 4). Vậy test là assertion-level RED→GREEN thật, không phải RED hình thức.
- **Ca biên:**
  - *Tất cả timeout:* `merged` rỗng → handler đếm mỗi future 1 timeout sample; test có sẵn `test_vnbroker_benchmark.py:69-93` (2 worker block) pass trong GREEN.
  - *0 sample:* `runs=0` (gọi thẳng hàm private) → `request_latency_samples=0 == runs*concurrency`, `p50` fallback về run-latency/elapsed (`vnbroker_benchmark.py:232`) — không crash, bất biến giữ. `concurrency=0` gọi thẳng thì `ThreadPoolExecutor(max_workers=0)` raise `ValueError` như trước fix — đường production không tới được vì `_normalize_concurrency_levels` lọc `<1` (`vnbroker_benchmark.py:62-74`) và mặc định `[2,4,8,16]`. Không phải lỗi mới.
  - *1 future vừa xong đúng lúc timeout:* đếm vẫn đúng 1 lần bất kể thời điểm — nếu `as_completed` yield trước thì merged; nếu timeout bắn trước, handler kiểm `future.done()` tại thời điểm đó: done → tính kết quả thật, chưa done → tính timeout sample và kết quả đến muộn bị bỏ (executor shutdown `cancel_futures=True` :223). Chỉ **phân loại** success-vs-timeout của future sát ngưỡng là phụ thuộc timing (censoring vốn có; cộng thêm grace `timeout+2`s của `as_completed` :178 là ngữ nghĩa cũ, không đổi ở vòng này) — không còn đường đếm trùng.
- Kết luận: bất biến đóng băng `len(request_latencies) == runs * concurrency` nay giữ ở cả ca mixed.

## 2. Major của slot kia (AC3(e) false-green): đóng thật

- Test cũ patch `market_data.vnbroker_benchmark._load_quote_class` — symbol benchmark không còn dùng sau khi bỏ import thừa (`vnbroker_benchmark.py:13-18` hiện không có `_load_quote_class`), và test cũ không gọi adapter path. Đã thay bằng `test_price_board_dnse_never_calls_dnse_quote_class` (`test_vnbroker_benchmark.py:173-199`):
  - Gọi hàm adapter thật `fetch_price_board_snapshots_batch(['VNM'], source='DNSE')` (:196).
  - Patch đúng seam thật `market_data.vnbroker_adapter._load_quote_class` với `side_effect` raise `AssertionError` nếu source là DNSE (:185-190).
  - Đường adapter: `primary` DNSE không nằm trong `_DAILY_HISTORY_ALLOWED_SOURCES = ('VCI','KBS')` (`vnbroker_adapter.py:36`) nên bị override VCI (:776-782); `candidates` chỉ từ tuple allowed (:783-787) nên DNSE không bao giờ vào vòng lặp; `_load_quote_class(provider)` ở `:810` nằm **ngoài** try của `fetch_multiple` (:814-839) — nếu DNSE lọt vào candidates, `AssertionError` lan ra ngoài chứ không bị nuốt thành fallback-im-lặng. Test do đó cắn được regression thật.
  - Chuỗi bằng chứng tự củng cố: lần chạy đầu (ghi ở `gates.md:110`) test FAIL vì `_Quote.fetch_multiple` định nghĩa instance-method trong khi adapter gọi class-level — tức `fetch_multiple` thật đã được gọi qua adapter; sửa `@staticmethod` (`test_vnbroker_benchmark.py:178-179`, commit `7f3c2d7a9`) thì xanh. Trong lần GREEN tôi tự chạy, log có dòng thật `fetch_price_board_snapshots_batch: realtime source DNSE unsupported — override VCI` đúng lúc test này chạy, và assert `out['VNM']['source'] == 'VCI'` (:199).
- Kết luận: major đóng thật; không còn test xanh-vô-điều-kiện nào cho AC3(e).

## 3. Minors của tôi — chi tiết còn lại

- **#2 RED yếu:** xem bảng. Điểm cải thiện thật của vòng fix: ca mixed (chỗ lọt lưới ở r2) nay có RED assertion-level được auditor tái lập; các RED lịch sử giữ nguyên dạng Import/Key/Attribute đã ghi trung thực ở `gates.md:23-32` và tôi đã chấp nhận ở r2 theo plan đóng băng. Không yêu cầu làm lại.
- **#3 số lẻ:** đã hiệu chỉnh bằng note (`gates.md:81`) và đếm độc lập của tôi khớp 5/5/10 (mục 4). Đóng.
- **#4 queue-full:** đã có assert + khóa deterministic như bảng. Đóng.
- **#5 batch label:** đã chuyển sang unique-source + `label_valid` toàn-batch như bảng. Đóng.
- **#6 docstring:** cải thiện, còn nit "không raise" tuyệt đối (`provider_metrics.py:92` vs :102). Mở mức nit, không chặn (mọi call site đã bọc try/except ở tầng adapter).

## 4. Tự chạy lại trên VPS (auditor, tại `e2dd8ef58`)

Container một-lần image `vninvest-core-api:cutover` (`6f2672b90cf5`), network `vninvest-staging_vninvest_network`, DB tạm riêng `dnse_b8r3_muse`, worktree VPS `/tmp/wt-dnse-b8r3-muse` detach tại `e2dd8ef58a4c2ed3c7887869515bfe6d4bf505c4`:

```
# RED-before (swap vnbroker_benchmark.py @ b97eb4264, test mới giữ nguyên):
manage.py test market_data.tests.test_vnbroker_benchmark.VnbrokerBenchmarkTests.test_mixed_completion_no_double_count --noinput
→ Ran 1 test in 3.009s — FAILED (failures=1) AssertionError: 3 != 2 (test_vnbroker_benchmark.py:120), TEST_EXIT=1

# GREEN (khôi phục file, đủ 5 module — bao gồm tối thiểu 2 module yêu cầu):
manage.py test market_data.tests.test_provider_metrics market_data.tests.test_vnbroker_benchmark \
  market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_vnbroker_realtime_latest \
  market_data.tests.test_vnbroker_daily_history_guard --noinput
→ Ran 43 tests in 7.300s — OK, TEST_EXIT=0
```

Đếm độc lập: provider_metrics=16, benchmark=7, circuit_fallback=5, realtime_latest=5, daily_history_guard=10 → **43**, khớp GREEN và khớp gates.md của coder (7.200s). Teardown đã làm: `DROP DATABASE IF EXISTS dnse_b8r3_muse WITH (FORCE)` (+ `test_dnse_b8r3_muse` không còn tồn tại), xoá DB khỏi `pg_database`, `git worktree remove --force` + `prune` (chỉ còn `/opt/vninvest`), `NO_DNSE_CONTAINERS`, không còn `/tmp/wt-dnse-b8r3-muse`.

## 5. Regression, probe, secret

- **Không regression mới:** 43/43 xanh gồm 21 test cũ/guard (circuit fallback, realtime latest, daily-history guard — nơi adapter vừa được wire metrics và benchmark vừa đổi) + 22 test của slice. Hai module tối thiểu được giao (`test_provider_metrics`, `test_vnbroker_benchmark`) đều nằm trong lần chạy này và pass.
- **Probe CHƯA CHẠY vẫn trung thực:** `PROBE_REPORT.md:5` timestamp thật `2026-12-17 17:40:28 +07:00` (đã sửa placeholder `17:46:xx` của r2), lý do ngoài giờ 09:00-15:00 (:11-14), owner chạy lại phiên 2026-12-18 09:00-15:00 ICT kèm lệnh scan (:49-52) — hôm nay 2026-12-17 tối, lịch chạy lại còn ở tương lai nên trạng thái hợp lệ; `gates.md:126,145-147` ghi AC4/AC6 CHƯA CHẠY đúng sự thật. Nit cũ còn nguyên: script trong lệnh tái hiện vẫn là pseudo (`PROBE_REPORT.md:40-43`) — việc của phiên probe 12-18, không chặn verdict code.
- **Secret:** tự grep diff `b97eb4264..e2dd8ef58` (source + evidence) không thấy credential thật; placeholder `<PW>` và mock dummy như r2. Không có payload mẫu mới nào được commit (probe chưa chạy).

## 6. Residual minors/nits (không chặn cổng 0 blocker + 0 major — ghi nợ B9)

1. **Docstring over-promise thu hẹp (từ MINE-6):** `provider_metrics.py:92` vẫn khẳng định "không raise" tuyệt đối dù `_ensure_worker()` thread-start (`:81-88,102`) nằm ngoài try. Sửa chữ hoặc bọc try khi có dịp chạm file.
2. **Evidence cosmetics trong `gates.md` mục B8-fix:** 2 byte điều khiển `0x08` tại `gates.md:103-104` (word `b8mix_red` render hỏng) và trailing whitespace tại `gates.md:98` (`git diff --check b97eb4264..HEAD` exit 2 chỉ vì dòng này); một số ký tự đầu từ bị nuốt khi render bảng (`gates.md:91-99`). Chỉ ảnh hưởng đọc evidence, không ảnh hưởng kết quả test.
3. **Side-effect mới của việc wire DNSE leg:** `run_price_board_provider_benchmark` nay luôn gọi thêm `_run_dnse_intraday_leg(symbol)` (`vnbroker_benchmark.py:400`) → thêm 1 intraday fetch (và 1 metric intraday) mỗi lần chạy benchmark ở cả 3 caller (admin views + celery task). Fail-open (leg bắt exception, trả row ERROR/CHUA_CHAY :132-147), nhỏ so với tải benchmark sẵn có, và test cached-report đã patch seam này (`test_vnbroker_benchmark.py:14-16`). Ghi nhận để coordinator biết hợp đồng report đã rộng hơn; nếu muốn benchmark price-board thuần-zero-side-effect thì gate leg sau flag ở slice sau. Không tính regression.
4. **Waiver pre-push (subq MINOR-1):** đã liệt kê waiver cho từng commit (`gates.md:131-136`) nhưng tự nhận chưa có log artifact riêng (CHƯA ĐO). Chấp nhận theo tiền lệ các vòng (drift pre-existing trên dev sạch), không chặn.

## Kết luận

Hai major của vòng 2 (một của mỗi slot) đã đóng bằng fix đúng cơ chế + test cắn được, được tôi tái lập độc lập cả hai phía RED→GREEN trên VPS tại `e2dd8ef58` (RED mixed: `3 != 2` exit 1; GREEN: 43/43 OK exit 0). Minors của tôi: #2 đóng theo phán quyết r2 và đã cải thiện, #3 #4 #5 đóng, #6 còn nit chữ. Probe AC4/AC6 CHƯA CHẠY trung thực đúng lịch 2026-12-18.

**Verdict B8 vòng 3 (muse): PASS — 0 blocker, 0 major.** Residual minors ở mục 6 chuyển B9, không chặn merge theo cổng đã chốt.