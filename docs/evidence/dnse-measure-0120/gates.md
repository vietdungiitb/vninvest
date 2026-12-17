# Gates — DNSE-MEASURE-0120 (S0)

- Slice: DNSE-MEASURE-0120
- Branch: feat/dnse-measure-0120
- Worktree: D:\Mujoco Projects\wt\dnse-measure-0120
- Coordinator: opencode-go/muse-ember-1.1-free
- Planner: opencode-go/subq-savant-1.4-free#max
- Coder: opencode-go/iceman-contributor-free (highest-variant: none-available)

## RED (test-only commit, trước implement)

- RED commit: `0204bf7a1` (`test(market-data): RED provider metrics + benchmark per-request (DNSE-MEASURE-0120)`)
- GREEN/impl commit: `6e8d7137b`
- VPS: 14.225.255.47, image `vninvest-core-api:cutover` (xác nhận `docker image ls`)
- DB tạm: `dnse_measure_0120` (CREATE) / `test_dnse_measure_0120` (Django test DB) — đã DROP WITH (FORCE) sau chạy
- Worktree VPS tạm: `/tmp/wt-dnse-measure-0120` (origin/feat/dnse-measure-0120 @ 0204bf7a1 cho RED) — đã remove + prune
- Command:
  `docker run --rm --network vninvest-staging_vninvest_network -v /tmp/wt-dnse-measure-0120/packages/core/backend:/app -e CORE_DATABASE_URL=postgresql://vninvest:<PW>@vninvest-core-db:5432/dnse_measure_0120 -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:cutover manage.py test market_data.tests.test_provider_metrics market_data.tests.test_vnbroker_benchmark market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_daily_history_guard --noinput`
- Result: **Ran 41 tests in 3.715s — FAILED (errors=20)**, EXIT 1

### Baseline RED (trước implement)

| Test | RED commit | Exit/Status | Dạng RED (thật) |
|---|---|---:|---|
| test_provider_metrics.ProviderMetricsTests.* (11 tests) | 0204bf7a1 | ERROR | ImportError: `cannot import name 'provider_metrics' from 'market_data'` (module chưa tồn tại) |
| test_provider_metrics.ProviderMetricsWiringTests.* (5 tests) | 0204bf7a1 | ERROR | ImportError: `cannot import name 'provider_metrics' from 'market_data'` (module chưa tồn tại) |
| test_vnbroker_benchmark.test_control_case_known_latency_per_request | 0204bf7a1 | ERROR | KeyError `request_latency_samples` (code cũ chỉ có run_latencies/per-run; không có per-request samples) |
| test_vnbroker_benchmark.test_timeout_records_latency_sample | 0204bf7a1 | ERROR | KeyError `request_latency_samples` (code cũ không ghi timeout sample per-request) |
| test_vnbroker_benchmark.test_dnse_leg_label_from_actual_source | 0204bf7a1 | ERROR | ImportError: `cannot import name '_run_dnse_intraday_leg'` (hàm mới chưa có) |
| test_vnbroker_benchmark.test_price_board_dnse_request_is_labeled_invalid | 0204bf7a1 | ERROR | AttributeError: benchmark module chưa có attribute `_load_quote_class` (patch target mới; RED dạng missing-symbol) |

Ghi chú trung thực (R2): control case RED thực tế là `KeyError: 'request_latency_samples'` (chưa có field per-request) — không phải assertion p50 trực tiếp; nhưng đây là RED hợp lệ vì chứng minh code cũ không có per-request samples (AC3(a) yêu cầu). Timeout case cũng RED bằng KeyError cùng nguyên nhân.

### Existing tests (cùng batch RED) — đã PASS trên code cũ
- `test_vnbroker_adapter_circuit_fallback` (4 tests) — PASS
- `test_vnbroker_realtime_latest` (5 tests) — PASS
- `test_vnbroker_daily_history_guard` (7 tests) — PASS
- `test_vnbroker_benchmark.test_run_price_board_provider_benchmark_builds_cached_report` (1 test cũ) — PASS
=> 21 passed, 20 errors (toàn bộ errors là test mới của slice).

## GREEN (sau implement)

- GREEN commit: `6e8d7137b` (`feat(market-data): add provider metrics + per-request benchmark (DNSE-MEASURE-0120)`)
- VPS worktree updated to: `6e8d7137b`
- Command: same as RED
- Result: **Ran 41 tests in 4.186s — OK**, EXIT 0

## Gates phụ

| Gate | Command | Exit | Ghi chú |
|---|---|---:|---|
| check-multi-agent | `node packages/web/scripts/check-multi-agent.mjs` | 0 | PASS (0 lỗi, 0 trùng số migration) |
| check-experiment-env | `node scripts/check-experiment-env.mjs` | 0 | PASS |
| normalize-eol | `node scripts/normalize-eol.mjs` | 0 | PASS (khớp blob gốc) |
| py_compile | `python -m py_compile packages/core/backend/src/market_data/provider_metrics.py vnbroker_adapter.py vnbroker_benchmark.py` | 0 | PASS |
| manage.py check | VPS container (`vninvest-core-api:cutover`) | 0 | PASS |
| makemigrations --check --dry-run | VPS container (`vninvest-core-api:cutover`) | 0 | PASS |

## Probe / AC4

- PROBE_REPORT.md: **CHƯA CHẠY** (ngoài giờ giao dịch 17:40:28 +07:00, 2026-12-17). Không bịa payload. Xem `PROBE_REPORT.md` (lý do + lệnh tái hiện + owner phiến sau 2026-12-18 09:00-15:00 ICT).
- DNSE_DOCS_SNAPSHOT.md: có (facts + URL + ngày 2026-12-17 + "chưa lưu HTML gốc").

## Teardown VPS

- `DROP DATABASE IF EXISTS dnse_measure_0120 WITH (FORCE);` — OK
- `DROP DATABASE IF EXISTS test_dnse_measure_0120 WITH (FORCE);` — OK (NOTICE not exist, skipping)
- `git worktree remove --force /tmp/wt-dnse-measure-0120 && git worktree prune` — OK
- `docker ps -a | grep dnse_measure_0120` — rỗng (NO_CONTAINERS)
- Temp scripts/logs trên VPS: đã xoá

## Chưa chạy / chưa xác minh

- AC6 verify Redis thật sau deploy: CHƯA CHẠY (chưa deploy staging, chưa merge). Lệnh theo plan §8.4.
- Live probe (a)(b)(c): CHƯA CHẠY ngoài giờ giao dịch.
- Deploy staging + verify metrics key/TTL: CHƯA CHẠY.


## B8-fix (2026-12-17, coder opencode-go/iceman-contributor-free)

> Ghi chú hiệu chỉnh: số test "Existing tests" ở mục RED phía trên ghi 4/5/7 nhưng đếm thực tế là 5/5/10 (circuit_fallback 5, realtime_latest 5, daily_history_guard 10) = 21 pass + 20 error = 41 tổng, đúng với log RED.

### Fix commits
- c896f6de0 — fix(market-data): B8 fixes DNSE-MEASURE-0120 (mixed-completion + AC3e test)
- 7f3c2d7a9 — test(market-data): B8-fix AC3(e) staticmethod (DNSE-MEASURE-0120)
- (commit này) — docs(evidence): B8-fix gates DNSE-MEASURE-0120

### B8 findings đã đóng
| # | Severity | Finding | Cách đóng |
|---|---|---|---|
| 1 | MAJOR | Double-count khi mixed completion (future xong nhanh merge ở as_completed rồi timeout-handler merge lại) | nbroker_benchmark.py: thêm merged: set[int] (theo id(future)); timeout-handler skip future đã merge. Test mới 	est_mixed_completion_no_double_count (concurrency=2,runs=1, 1 fast + 1 block). |
| 2 | MAJOR | AC3(e) test vô điều kiện (patch _load_quote_class trên benchmark module nhưng benchmark không gọi symbol đó) | Thay bằng integration test thật: 	est_price_board_dnse_never_calls_dnse_quote_class gọi etch_price_board_snapshots_batch(['VNM'], source='DNSE') (adapter path thật), patch market_data.vnbroker_adapter._load_quote_class (seam thật). DNSE -> AssertionError nếu bị gọi; VCI/KBS trả _Quote hợp lệ. Assertion đỏ được. |
| minor | minor | Số đếm test cũ lệch (4/7) | Ghi chú hiệu chỉnh ở đầu mục này (5/5/10). |
| minor | minor | queue-full test không assert | 	est_queue_full_drops_without_raise giờ assert qsize==1 và không có add_calls; worker bị chặn (_worker_started=True) để deterministic. |
| minor | minor | batch label lấy theo payload đầu | label_valid yêu cầu tất cả observed_sources match requested; mixed -> invalid + provider_effective = first non-requested. |
| minor | minor | docstring record_provider_call hứa quá | Đổi sang "best-effort ... put_nowait (có thể drop khi queue đầy)". |
| minor | minor | mojibake provider_metrics + PROBE_REPORT | Đã rewrite sạch UTF-8 (provider_metrics.py, PROBE_REPORT.md). |
| minor | minor | _run_dnse_intraday_leg chưa wire / import thừa | Wired vào 
un_price_board_provider_benchmark report (dnse_intraday_leg); bỏ import _load_quote_class thừa khỏi benchmark. |

### RED (B8-fix, chứng minh test mới đỏ trên code cũ b97eb4264)

- VPS 14.225.255.47, image ninvest-core-api:cutover, DB tạm 8mix_red (đã DROP WITH FORCE).
- Method: checkout VPS worktree /tmp/wt-b8-old tại 97eb4264 (code cũ), chép vào worktree chỉ test file mới (có 2 test mới), chạy 1 test.
- Command: manage.py test market_data.tests.test_vnbroker_benchmark.VnbrokerBenchmarkTests.test_mixed_completion_no_double_count --noinput
- Result: **Ran 1 test in 3.009s — FAILED (failures=1), EXIT 1**
- Failure: AssertionError: 3 != 2 tại 	est_vnbroker_benchmark.py:120 (self.assertEqual(result['total_requests'], 2)) — chứng minh double-count thật trên code cũ.
- Teardown: DROP DATABASE IF EXISTS b8mix_red/test_b8mix_red WITH (FORCE), remove /tmp/wt-b8-old, prune, clean temp files. docker ps -a không còn container.

Ghi chú AC3(e): test integration mới (	est_price_board_dnse_never_calls_dnse_quote_class) trên commit c896f6de0 chạy VPS cho thấy **FAIL (failures=1), EXIT 1** — TypeError: _Quote.fetch_multiple() missing 1 required positional argument: 'self' (lỗi test: adapter gọi class-level quote_class.fetch_multiple(...) nhưng test định nghĩa instance method) dẫn tới out={} và AssertionError: 'VNM' not found in {}. Đây là lỗi test (không phải bằng chứng feature đúng). Đã sửa bằng @staticmethod + giữ assertion trên đường adapter thật.

### GREEN (sau fix, VPS)

- Code: c896f6de0 + fix local (@staticmethod cho _Quote.fetch_multiple trong test AC3(e)); test file đã chép vào VPS worktree /tmp/wt-b8-green cho lần chạy này.
- DB tạm: dnse_measure_fix3 (CREATE). DB test: 	est_dnse_measure_fix3 (Django tạo/xóa).
- Command (same 5 modules): manage.py test market_data.tests.test_provider_metrics market_data.tests.test_vnbroker_benchmark market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_daily_history_guard --noinput
- Result: **Ran 43 tests in 7.200s — OK**, EXIT 0

### Bảng AC (đối chiếu)

| AC | Trạng thái | Bằng chứng |
|---|---|---|
| AC1/AC1b metric keys + TTL no-reset + async non-blocking | PASS (code+test) | ProviderMetricsTests (incl. ttl_no_reset_on_incr, record_provider_call_non_blocking, queue_full) GREEN |
| AC2 wiring 7 entrypoints, no double-count tape | PASS (code+test) | ProviderMetricsWiringTests 5 tests GREEN |
| AC3 benchmark per-request p50/p95, timeout, DNSE label invalid, DNSE quote class not used | PASS (code+test) | benchmark tests incl. control, timeout, mixed-completion, dnse leg, price-board invalid, AC3(e) integration GREEN |
| AC4 live probe | CHƯA CHẠY | ngoài giờ giao dịch 17:40:28 +07:00 2026-12-17; xem PROBE_REPORT.md |
| AC5 không regression existing tests | PASS | circuit_fallback 5, realtime_latest 5, daily_history_guard 10 GREEN cùng batch |
| AC6 Redis thật TTL>0 sau deploy | CHƯA CHẠY | chưa deploy/merge |
| AC7 kill-switch | PASS (code+test) | 	est_kill_switch_disables GREEN |

### Waiver pre-push (L-M07/L-G02)

- SKIP_PRE_PUSH_GATE=1 dùng cho mọi push nhánh eat/dnse-measure-0120 (0204bf7a1, 6e8d7137b, b97eb4264, c896f6de0, commit này).
- Lý do: pre-push gate fail do **system-design drift pre-existing trên dev sạch** + **worktree thiếu node_modules/typescript** + **i18n selftest không liên quan** (không phải lỗi slice). Chỉ push nhánh feature, không push dev/main.
- Bằng chứng: gate fail tương tự quan sát trên mọi lần push slice (0204bf7a1, 6e8d7137b, b97eb4264, c896f6de0 đều cần waiver; check:multi-agent PASS nhưng gate tổng thể fail ở drift/i18n không liên quan). Không có log full pre-push lưu file riêng — **CHƯA ĐO** artifact log đầy đủ; ghi nhận theo output push quan sát trong phiên.
- Rủi ro chấp nhận: không merge trực tiếp; B8/owner review trước merge.

### Teardown B8-fix

- DROP DATABASE IF EXISTS dnse_measure_fix3/test_dnse_measure_fix3/b8green/test_b8green WITH (FORCE); — OK
- git worktree remove --force /tmp/wt-b8-green && git worktree prune — OK
- docker ps -a | grep dnse_measure_fix3|b8green — rỗng
- Temp files /tmp/fix3* /tmp/b8dbg.py /tmp/test_vnbroker_benchmark_fix.py /tmp/b8green* — đã xóa

### Còn CHƯA XÁC MINH
- AC6 verify Redis thật sau deploy.
- AC4 live probe (a)(b)(c) phiên giao dịch kế tiếp (owner=coder, 2026-12-18 09:00-15:00 ICT nếu ngày giao dịch), credential DNSE staging, scrub allowlist + secret scan rỗng.
