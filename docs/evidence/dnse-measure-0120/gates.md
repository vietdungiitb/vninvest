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
