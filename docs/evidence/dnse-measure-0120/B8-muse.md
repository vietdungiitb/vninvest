# B8 RE-AUDIT ĐỘC LẬP — DNSE-MEASURE-0120 (muse)

- Auditor slot: `opencode/muse-ember-1.1-free#max` (quy tắc provider/slot: khác slot coordinator `opencode-go/muse-ember-1.1-free`, khác planner `opencode-go/subq-savant-1.4-free#max`, khác coder `opencode-go/iceman-contributor-free`; auditor không phải planner/coder của slice)
- Audit root: `b97eb42645cd966873ec1f7997580ae1e1fd931d` (= HEAD lúc mở phiên và lúc chốt verdict; HEAD không tiến thêm — audit tại đúng gốc này)
- Ngày đo lại: 2026-12-17 ~19:41 ICT trên VPS staging (image `vninvest-core-api:cutover` id `6f2672b90cf5`)
- Phạm vi: chỉ viết verdict này; không sửa source/test/plan/gates; không đọc verdict của slot auditor kia trước khi chốt; không tin `gates.md` — tự chạy lại trên VPS.

## Verdict: NEED_REVISION (0 blocker, 1 major, 5 minor)

Cổng B8 "0 blocker + 0 major" **CHƯA ĐẠT** do finding #1 (major, benchmark double-count ở ca mixed-completion). Phần `provider_metrics` + wiring 7 entrypoint + secret/probe đều đạt; chỉ benchmark timeout-path cần sửa + test mixed-completion, rồi B8 vòng lại phạm vi đó.

## Findings

### #1 MAJOR — Benchmark double-count khi một worker xong trước timeout (phá bất biến AC3b)

- Vị trí: `packages/core/backend/src/market_data/vnbroker_benchmark.py:178-217`. Vòng `as_completed` (:178-193) đã merge + append latency cho future xong nhanh; khi `FuturesTimeoutError` xảy ra, handler (:194-217) lặp **mọi** future trong `futures` và future đã-done ở lần yield trước bị merge/lặp latency **lần hai** (:197-203), future chưa-done mới được tính timeout (:212-217). Không có tập "already seen" để chống đếm trùng.
- Hệ quả: vi phạm bất biến đóng băng "len(request_latencies) == runs * concurrency trong MỌI trường hợp" (`docs/PLAN_DNSE_MEASURE_0120.md:81`); `total_requests`, `success_requests`, `request_latency_samples` và p50 đều sai đúng ở ca benchmark quan trọng nhất (một request treo vượt timeout, các request còn lại xong bình thường).
- Bằng chứng tự repro trên VPS bằng code thật tại `b97eb4264` (mock `fetch_price_board_snapshot`: worker 1 trả ngay, worker 2 block trên `threading.Event`; gọi `_benchmark_single_provider_concurrency(concurrency=2, runs=1, timeout_seconds=1)`):
  `MIXED total_requests=3 success=2 timeout_errors=1 failed=1 samples=3 p50=0.001 p95=1.0` → `INVARIANT_BROKEN` (kỳ vọng total=2, samples=2, success=1).
- Vì sao test hiện có không bắt được: test timeout (`packages/core/backend/src/market_data/tests/test_vnbroker_benchmark.py:67-91`) cho **cả hai** worker block nên không có future nào được yield trước timeout; control test (:37-65) mọi worker xong trước timeout nên không vào handler. Ca mixed-completion không có test.
- Hướng sửa cho coder (không tự sửa trong phiên B8): theo dõi tập future đã xử lý ở vòng `as_completed` và chỉ xử lý future chưa thấy trong timeout-handler (hoặc đổi sang một lần phân hoạch done/not-done duy nhất bằng `concurrent.futures.wait`). Thêm test mixed-completion: 1 worker trả ngay + 1 worker block, assert `total_requests==2`, `request_latency_samples==2`, `success_requests==1`, `timeout_errors==1`. Chạy lại suite VPS + repro kỳ vọng `INVARIANT_OK`.
- Mức độ: major (không phải blocker production — benchmark là đường admin/đo lường, `provider_metrics` không bị ảnh hưởng), nhưng là deliverable đo lường cốt lõi của slice và AC đã đóng băng nên không được PASS kèm reservation.

### #2 MINOR — RED hợp lệ theo plan nhưng dạng yếu (chứng minh thiếu symbol, chưa chứng minh hành vi ở một số test)

- Plan cho phép rõ: "ImportError của module mới là RED hợp lệ nhưng phải ghi từng test fail" (`docs/PLAN_DNSE_MEASURE_0120.md:410`), và gates.md ghi trung thực dạng RED (`docs/evidence/dnse-measure-0120/gates.md:25-32`). Đánh giá drain:
  - 16 test `test_provider_metrics` RED bằng ImportError `provider_metrics` ở setUp/import — chứng minh module chưa tồn tại, **không** chứng minh từng hành vi (counter/TTL/throttle/kill-switch). Một stub no-op sẽ cho vài test qua "vacuously" (kill-switch, empty-provider, queue-full, hot-path).
  - Control/timeout benchmark RED bằng `KeyError: request_latency_samples` — assertion đầu tiên chạm field mới nên RED dừng trước khi chạm assert p50≈0.3/p95≈0.5; chứng minh thiếu field per-request (đúng AC3 một phần) nhưng không chứng minh p50 cũ sai bằng assertion.
  - Test price-board DNSE RED bằng `AttributeError` tại patch target `_load_quote_class` (`test_vnbroker_benchmark.py:118`) — test body chưa chạy, nên RED này không chứng minh được hành vi gán nhãn sai của code cũ.
- Giảm nhẹ đã xác minh: file test tại RED commit `0204bf7a1` **giống hệt** bản GREEN (`git diff 0204bf7a1..6e8d7137b -- tests/` rỗng) và nội dung test là assertion-level thật (store counter=1/2, TTL, warning count=1, p50/p95, label_valid, recommendation exclusion) — GREEN tự chạy lại 41/41 OK là bằng chứng hành vi. Kết luận: RED đạt hình thức plan đã đóng băng ở B3/B4; ghi nhận điểm yếu để các slice sau dùng thêm assertion-level RED cho ca mixed/timeout (finding #1 là hệ quả thực tế của lỗ hổng này). Không chặn riêng finding này.

### #3 MINOR — `gates.md` ghi sai số lượng test cũ theo module (tổng vẫn đúng)

- `docs/evidence/dnse-measure-0120/gates.md:35-39` ghi circuit=4, daily_history_guard=7 (tổng các mục lẻ = 17) nhưng kết luận 21 passed. Đếm `def test_` thật tại `b97eb4264`: circuit_fallback=5, realtime_latest=5, daily_history_guard=10, benchmark cũ=1 → 21. Lệch ghi chú, không lệch kết quả (tổng 20 mới + 21 cũ = 41 khớp lần chạy lại của auditor). Coder sửa số lẻ khi cập nhật evidence ở vòng fix #1.

### #4 MINOR — Test queue-full không có assertion và có race

- `packages/core/backend/src/market_data/tests/test_provider_metrics.py:189-206`: không assert nào; worker (khởi động ngay trong `record_provider_call` đầu tiên) có thể drain item mồi trước `put_nowait` nên đường `queue.Full` có thể không được tập thật. Code đúng (`provider_metrics.py:103-106` `put_nowait` + nuốt `queue.Full`) nên chỉ là yếu test, không phải lỗi code. Nên cố định hoá (deterministic) bằng cách chặn worker (giữ `_worker_started=True` với queue đầy có sẵn + consumer đang block) khi sửa ở vòng sau.

### #5 MINOR — Nhãn aggregated row lấy từ payload đầu tiên (`observed_sources[0]`)

- `vnbroker_benchmark.py:238-246`: cả batch `runs*concurrency` được gán `provider_effective` theo source của response **xong đầu tiên**. Nếu trong một batch có worker được primary phục vụ và worker bị fallback phục vụ lẫn nhau, nhãn row phụ thuộc thứ tự hoàn thành (race). Ca đã test (DNSE request → mọi payload VCI) đúng và row invalid bị loại khỏi recommendation (:280), nên đây là reservation minor cho các ca trộn, không phải lỗi ở ca đồng nhất. Nên cân nhắc: `label_valid=True` chỉ khi **mọi** observed source bằng requested (đã có sẵn danh sách `observed_sources`, chỉ đang dùng phần tử [0]).

### #6 MINOR — Docstring của `record_provider_call` nói tuyệt đối hơn code

- `provider_metrics.py:92` ghi "Không I/O, không raise, không block", nhưng `_ensure_worker()` (:81-88) và thread-start không được try/except trong hàm (chỉ `queue.Full` được nuốt :103-106). Mọi call site trong adapter đều bọc try/except nên đường thực thi thật vẫn fail-open; chỉ là cam kết của API trực tiếp hơi quá. Không cần sửa code trong vòng này.

## Tự đo lại vs gates.md

| Hạng mục | gates.md (coder) | Auditor tự đo lại | Kết luận |
|---|---|---|---|
| GREEN suite | Ran 41 tests OK, 4.186s, EXIT 0 (`gates.md:46`) | **Ran 41 tests in 4.190s — OK, TEST_EXIT=0** trên VPS (xem chi tiết dưới) | Khớp |
| RED 20 errors | 20 errors (Import/Key/Attribute), 21 old pass (`gates.md:19,39`) | Không chạy lại RED trên VPS (ngoài phạm vi tối thiểu được giao); đã verify test files RED→GREEN giống hệt + đếm 20 test mới/21 cũ bằng `def test_` | Dạng RED đúng như ghi; bản chất yếu theo finding #2 |
| Mixed-completion timeout | Không có trong gates (test hiện có đều pass) | `total=3 samples=3 INVARIANT_BROKEN` (kỳ vọng 2/2) | **Lệch — finding #1** |
| Probe AC4 | CHƯA CHẠY 17:40 ICT ngoài giờ (`gates.md:61`) | Đọc trực tiếp PROBE_REPORT: đủ timestamp/lý do/lệnh/owner | Khớp, hợp lệ (mục 4) |
| Secret scan | "CHƯA CHẠY scan vì không có payload" (`PROBE_REPORT.md:58-59`) | Tự grep diff evidence+source: không credential thật (chỉ placeholder `<PW>` tại `gates.md:18`, mock `('k','s')`) | Không rò secret |
| Teardown VPS | DROP WITH (FORCE) + NO_CONTAINERS (`gates.md:64-70`) | Tự chạy teardown: DROP DATABASE x2, `NO_CONTAINERS`, worktree remove+prune, script tạm đã xoá | Khớp |

Chi tiết lần chạy VPS của auditor (container một-lần, image `:cutover`, DB tạm riêng `dnse_measure_0120_b8muse`, worktree tạm `/tmp/wt-dnse-b8-0120-muse` tại `b97eb4264`):

```
docker run --rm --network vninvest-staging_vninvest_network -v /tmp/wt-dnse-b8-0120-muse/packages/core/backend:/app \
  -e CORE_DATABASE_URL=postgresql://vninvest:<PW>@vninvest-core-db:5432/dnse_measure_0120_b8muse -e DJANGO_DEBUG=1 \
  --entrypoint python vninvest-core-api:cutover manage.py test \
  market_data.tests.test_provider_metrics market_data.tests.test_vnbroker_benchmark \
  market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_vnbroker_realtime_latest \
  market_data.tests.test_vnbroker_daily_history_guard --noinput
→ Ran 41 tests in 4.190s — OK (TEST_EXIT=0)
→ repro mixed: MIXED total_requests=3 success=2 timeout_errors=1 failed=1 samples=3 p50=0.001 p95=1.0 / INVARIANT_BROKEN
→ teardown: DROP DATABASE IF EXISTS dnse_measure_0120_b8muse WITH (FORCE); DROP ... test_dnse_measure_0120_b8muse WITH (FORCE); git worktree remove --force + prune; NO_CONTAINERS
```

(Trong log lần chạy có dòng warning thật của module mới: `provider_metrics record failed: provider=VCI domain=daily outcome=error window=1m err=RuntimeError` — đúng thiết kế throttle + chỉ log type.)

## Đối chiếu trọng tâm

### 1. Đọc diff từng hunk (origin/dev...b97eb4264)

`provider_metrics.py` (mới, 114 dòng — khớp thiết kế đóng băng plan §7.1):
- Bounded queue 4096 + 1 daemon consumer: `_QUEUE_MAX` (:25), `queue.Queue(maxsize=...)` (:28), `threading.Thread(daemon=True)` (:87); caller chỉ `put_nowait` (:104), `queue.Full` bị drop im lặng (:105-106) — hot path không block, không I/O Redis.
- TTL không reset khi INCR: `_write` dùng `cache.add(key, 0, timeout=ttl)` rồi `cache.incr(key)` (:64-65) — `add` trên key đã tồn tại là no-op giữ TTL (fixed window từ lần ghi đầu, đúng plan).
- Enum đóng + other: `PROVIDERS/DOMAINS/OUTCOMES` (:19-23); provider lạ → `other` (:98-99), domain/outcome lạ → `other` (:39-41,100-101); provider rỗng → noop không ghi (:96-97).
- Throttle 60s: `_WARN_INTERVAL_SECONDS=60.0` (:26), `_warn_throttled` dùng `time.monotonic` (:48-57), log chỉ provider/domain/outcome/window + **type** lỗi (không secret).
- Kill-switch đọc mỗi call: `_enabled()` đọc `os.getenv('PROVIDER_METRICS_ENABLED')` từng lần gọi (:34-36), kiểm tra đầu `record_provider_call` (:93).
- Fail-open: `_write` try/except từng window (:63-67); consumer `while True` + nuốt exception + `task_done` trong finally (:70-78) nên worker không chết vì một lần ghi lỗi.

Wiring 7 entrypoint trong `vnbroker_adapter.py` (chỉ thêm nhịp ghi metric trong nhánh nghiệp vụ có sẵn, không đổi return/raise — đã đọc từng hunk):
- `_fetch_intraday_frame` intraday success/empty/error|rate_limited (:328-345); `fetch_realtime_price` success/empty/error|rate_limited (:689-711); `fetch_price_board_snapshots_batch` theo **provider của candidate thật** success/empty/error|rate_limited (:834-874); `fetch_daily_history` daily success/empty/error và **rate_limited vẫn raise** `VnbrokerRateLimitError` ngay sau khi ghi (:1030-1035 — thứ tự raise giữ nguyên); `fetch_intraday_tape_history` success/empty, `DnseRateLimitError` ghi rồi **raise tiếp** (:1510-1516), lỗi chung không log message chứa credential (:1517-1529); `fetch_company_info`/`fetch_company_financials` success/error (:1594-1607, :1669-1681).
- Không double-count: `fetch_intraday_tape` không wire riêng (chỉ leaf `_fetch_intraday_frame` ghi) — có test khoá (`test_provider_metrics.py:295-309`).
- Mọi call site bọc `try/except Exception: pass` quanh import-lazy + ghi nên hỏng metrics không đổi hành vi nghiệp vụ.

Benchmark `vnbroker_benchmark.py`:
- Per-request samples bằng `time.monotonic`: `_run_worker_once` trả `(counter, elapsed, effective_source)` kể cả khi fetch raise (:91-116); p50/p95 chỉ từ `request_latencies` (:228-235); `request_latency_samples` trong row (:261). Control case concurrency=5 runs=1 đạt (test :37-65, tự chạy lại pass).
- Timeout sample = timeout budget (:217) — đúng cho ca cả batch cùng treo; **sai ở ca mixed** (finding #1).
- DNSE leg dùng source thật: `_run_dnse_intraday_leg` gọi `_fetch_intraday_frame` và lấy `label_valid = (effective == 'DNSE')`, `source is None` → `CHUA_CHAY/no_source_available` (:129-156). Helper tách riêng khỏi price-board recommendation (đúng reservation R4 ở B4) và không bị gọi nhầm trong `run_price_board_provider_benchmark`.
- `provider_effective`/`label_valid` trên row price-board (:237-246); recommendation loại row `label_valid=False` trước khi kết luận/gán primary/fallback (:280-286) — DNSE bị override VCI không lọt vào recommendation (test :118-140). `DEFAULT_PROVIDERS` giữ `['KBS','VCI']` (:24).

### 2. RED có hợp lệ không

Xem finding #2. Tóm tắt phán quyết auditor: **hợp lệ theo đúng dạng plan đã đóng băng** (plan §8.1 cho phép ImportError + bắt ghi từng test; gates.md ghi đúng dạng thật gồm cả tự nhận điểm yếu KeyError ở :32), test files RED→GREEN không đổi nên GREEN 41/41 có giá trị chứng minh hành vi. Mức chứng minh của RED yếu ở 16 test module-mới (thiếu symbol), control/timeout (KeyError chặn trước assert p50) và đặc biệt price-board DNSE (AttributeError ở patch setup, body không chạy). Không cần làm lại RED cho slice này; lỗ hổng dạng này chính là chỗ finding #1 lọt qua, nên vòng fix phải thêm test mixed-completion dạng assertion-level.

### 3. Tự chạy lại trên VPS

Đã chạy ở trên: đủ 2 module trọng tâm + 3 module guard (circuit_fallback, realtime_latest, daily_history_guard), container một-lần image `:cutover`, DB tạm riêng, teardown `DROP ... WITH (FORCE)` cả DB gốc và DB test của Django, xoá worktree tạm + script. Kết quả 41/41 OK khớp gates.md (4.190s vs 4.186s). Lần chạy đầu của repro trượt do thiếu `PYTHONPATH=/app/src` (lỗi harness của auditor, đã chạy lại đúng) — không phải lỗi code.

### 4. Probe CHƯA CHẠY có hợp lệ không

**Hợp lệ.** Điều kiện đóng AC4 khi CHƯA CHẠY (plan:89-90): timestamp thật + lý do thật + lệnh tái hiện + owner chạy lại phiên kế tiếp. `PROBE_REPORT.md` đủ cả bốn: thời điểm 2026-12-17 17:40:28 +07:00 (sau giờ 09:00-15:00; auditor xác nhận bằng timestamp VPS run 19:41 cùng ngày — ngoài giờ là thật, không phải viện cớ trong giờ), lý do không mở kết nối WS/REST ngoài giờ (:11-14), phần (a) ghi `CHƯA XÁC MINH` kèm phụ thuộc slice vnbroker + follow-up (:16-19, đúng plan cho phép), lệnh tái hiện (:29-47) và owner chạy lại phiên giao dịch kế tiếp 2026-12-18 09:00-15:00 ICT kèm lệnh scan secret (:49-52). Nit: khối script trong lệnh tái hiện còn là pseudo (chỉ in chuỗi `CHUA_CHAY_...`) — owner phiên sau phải thay bằng snippet vnbroker thật; đây là việc của phiên probe, không chặn verdict code.

### 5. Secret scan evidence

Auditor tự grep diff `origin/dev...b97eb4264` trên evidence + 3 file source với pattern credential: **không có secret thật nào trong samples/log/code**. Các match duy nhất là chữ "secret" trong comment/hướng dẫn không-in-secret, placeholder `<PW>` trong lệnh tối nghĩa hoá ở `gates.md:18`, và mock dummy `('k','s')` trong test wiring. Thư mục `samples/` không có file mẫu nào được commit (đúng vì probe CHƯA CHẠY). Log của module mới chỉ chứa loại exception (`provider_metrics.py:54-57`), DNSE leg chỉ chứa `error_type` (:139), nhánh lỗi tape-history không log message (:1517-1528).

### 6. Không regression

Trong lần chạy lại của auditor, 21 test cũ cùng batch xanh: `test_vnbroker_adapter_circuit_fallback` (5), `test_vnbroker_realtime_latest` (5), `test_vnbroker_daily_history_guard` (10) — gồm cả các test daily rate-limit (429/418/cụm từ) và guard DNSE-hard-disable chạy qua đúng đường adapter vừa wire thêm — cộng test benchmark cũ 1 = 21. Tổng 41/41 OK xác nhận không regression; chỉ có số lẻ ghi ở `gates.md:35-38` sai (finding #3).

## Việc cần làm để đạt cổng B8

1. Coder: sửa finding #1 (chống double-count ở timeout-handler) + thêm test mixed-completion, chạy lại trên VPS repro `INVARIANT_OK` và suite 41/41+, cập nhật `gates.md` (số lẻ #3, kết quả vòng fix). Không đổi các phần `provider_metrics`/wiring đã đạt trừ khi test mới phát hiện thêm.
2. B8 vòng lại (phạm vi benchmark + gates cập nhật) bởi auditor độc lập đủ điều kiện; cổng ra: 0 blocker + 0 major.
3. Probe AC4: giữ trạng thái CHƯA CHẠY hợp lệ; owner chạy lại trong phiên 2026-12-18 09:00-15:00 ICT theo `PROBE_REPORT.md` (thay pseudo-script bằng snippet thật, scrub allowlist + scan trước commit) — độc lập với vòng fix code, không chặn merge khi #1 đã đóng và coordinator chấp nhận theo quy tắc plan:90.