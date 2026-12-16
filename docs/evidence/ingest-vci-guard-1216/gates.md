# Gates — INGEST-VCI-GUARD-1216

- Slice: `INGEST-VCI-GUARD-1216`
- Branch: `feat/ingest-vci-guard-1216`
- Worktree: `D:\Mujoco Projects\wt\ingest-vci-guard-1216`
- Coordinator: `opencode-go/muse-ember-1.1-free`
- Coder: `opencode-go/iceman-contributor-free` (highest-variant: none-available)

## Commits

- `c64297cf6` docs(plan): B4 consensus + errata (base)
- `551891246` test(ingest): INGEST-VCI-GUARD-1216 contract rate-limit/backoff/circuit (RED)
- `af3834a47` test(ingest): fix RED test setup ServiceRunLog no job_key
- `d017a82c6` fix(ingest): INGEST-VCI-GUARD-1216 siết VCI delay/backoff/circuit (GREEN impl)
- `df6795345` test(ingest): fix AC7 top-level test BackfillExecutionRun fields

## Waiver push (đã duyệt cho slice này)

- `SKIP_PRE_PUSH_GATE=1` dùng khi push nhánh (`git push origin feat/ingest-vci-guard-1216`) theo chỉ đạo coordinator/plan §8.2 + L-M07.
- Không dùng `--no-verify`. Không dùng waiver cho merge.

## Baseline RED (VPS staging, bắt buộc)

- Thời điểm: 2026-12-16 (VPS 14.225.255.47)
- Worktree VPS: `/tmp/wt-ingest-vci-guard-1216` @ `551891246` (sau đó update để GREEN)
- DB tạm: `ingest_vci_guard_1216` trên `vninvest-core-db` (teardown DROP ... WITH (FORCE) sau chạy)
- Image: `vninvest-core-api:cutover` (KHÔNG :staging)
- Lệnh:
  - `docker run --rm --network vninvest-staging_vninvest_network -v /tmp/wt-ingest-vci-guard-1216/packages/core/backend:/app -e CORE_DATABASE_URL=postgresql://vninvest:***@vninvest-core-db:5432/ingest_vci_guard_1216 -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:cutover manage.py test data_ingest.tests.test_tasks market_data.tests.test_vnbroker_daily_history_guard market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_vnbroker_provider_health service_ops.tests.test_soc_tasks service_ops.tests.test_dataops_backfill_fixes --noinput`
- Exit code: `1`
- Kết quả: `Ran 82 tests in 9.106s` / `FAILED (failures=15, errors=1)`
- Log: `docs/evidence/ingest-vci-guard-1216/RED-vps.log`

### RED contract failures (thật, assertion/self.fail — không phải collection error)

1. FAIL `data_ingest.tests.test_tasks.DailyHistoryRateLimitGuardTests.test_provider_inter_symbol_delay_vci_is_1_5`
   - AssertionError: `0.5 != 1.5` (VCI delay chưa siết)
2. FAIL `data_ingest.tests.test_tasks.DailyHistoryRateLimitGuardTests.test_fetch_and_upsert_bucket_rate_limit_budget_decrements`
   - Failure: `VnbrokerRateLimitError chưa tồn tại (RED contract)` (self.fail trong test)
3. FAIL `data_ingest.tests.test_tasks.DailyHistoryRateLimitGuardTests.test_fetch_and_upsert_bucket_rate_limit_budget_exhausted`
   - Failure: `VnbrokerRateLimitError chưa tồn tại (RED contract)` (self.fail)
4. FAIL `data_ingest.tests.test_tasks.DailyHistoryRateLimitGuardTests.test_fetch_and_upsert_bucket_rate_limit_uses_long_backoff`
   - Failure: `VnbrokerRateLimitError chưa tồn tại (RED contract)` (self.fail)
5. FAIL `data_ingest.tests.test_tasks.DailyHistoryRateLimitGuardTests.test_fetch_and_upsert_bucket_reraises_soft_time_limit`
   - AssertionError: `SoftTimeLimitExceeded not raised` (bucket nuốt SoftTimeLimitExceeded)
6. FAIL `market_data.tests.test_vnbroker_daily_history_guard.VnbrokerDailyHistoryRateLimitTests.test_fetch_daily_history_rate_limit_no_fallback_to_kbs`
   - Failure: `VnbrokerRateLimitError chưa tồn tại (RED contract)` (self.fail)
7. FAIL `market_data.tests.test_vnbroker_daily_history_guard.VnbrokerDailyHistoryRateLimitTests.test_fetch_daily_history_records_rate_limited_on_418`
   - AssertionError: `record_provider_failure('VCI', ..., rate_limited=True) call not found`
8. FAIL `market_data.tests.test_vnbroker_daily_history_guard.VnbrokerDailyHistoryRateLimitTests.test_fetch_daily_history_records_rate_limited_on_429`
   - AssertionError: `record_provider_failure('VCI', 'HTTP 429 Too Many Requests', rate_limited=True) call not found`
9. FAIL `market_data.tests.test_vnbroker_daily_history_guard.VnbrokerDailyHistoryRateLimitTests.test_fetch_daily_history_records_rate_limited_on_phrase`
   - AssertionError: `record_provider_failure('VCI', 'Too Many Requests from upstream', rate_limited=True) call not found`
10. FAIL `market_data.tests.test_vnbroker_provider_health.VnbrokerProviderHealthCircuitRefreshTests.test_circuit_opened_at_refreshes_on_half_open_failure`
   - AssertionError: `circuit_opened_at` cũ không được refresh sau failure ở half-open

### RED non-contract (pre-existing / test-setup của tôi, đã xử lý)

- ERROR `service_ops.tests.test_dataops_backfill_fixes.BackfillSoftTimeLimitTestCase.test_soft_time_limit_marks_run_and_log_failed`
  - Nguyên nhân: test setup sai (`job_key` không tồn tại trên ServiceRunLog; sau đó field BackfillExecutionRun sai). Đã fix ở `af3834a47` + `df6795345`. Không phải lỗi impl.
- FAIL (pre-existing, không do slice): `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_backfill_daily_prices_consumes_plan_items_with_detailed_counts` (AssertionError `2 != 1`)
- FAIL (pre-existing, không do slice): `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_applies_intraday_page_size_from_plan_window`
- FAIL (pre-existing, không do slice): `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_consumes_plan_items_and_persists_rows` (`unexpected keyword argument 'bypass_cache'` trong mock path)
- FAIL (pre-existing, không do slice): `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_defaults_to_global_symbol_registry_when_symbols_missing`
- FAIL (pre-existing, không do slice): `service_ops.tests.test_soc_tasks.ServiceOpsTasksTestCase.test_scrape_cell_task_claims_fetches_and_marks_done` (thứ tự args khác)

## GREEN (VPS staging)

- Worktree VPS: `/tmp/wt-ingest-vci-guard-1216` @ `df6795345`
- DB tạm: `ingest_vci_guard_1216` (teardown DROP ... WITH (FORCE) sau chạy)
- Image: `vninvest-core-api:cutover`
- Lệnh: như RED
- Exit code: `1` (chỉ do 5 failure pre-existing dưới; 0 failure/error từ contract slice)
- Kết quả: `Ran 82 tests in 14.286s` / `FAILED (failures=5)`
- Log: `docs/evidence/ingest-vci-guard-1216/GREEN2-vps.log`

### GREEN: contract tests của slice

- 10/10 RED contract tests chuyển xanh (không còn trong danh sách FAIL/ERROR).
- `DailyHistoryRateLimitGuardTests` mới: PASS (delay/backoff/budget decrement/budget exhausted/normal short backoff/soft-time-limit propagate).
- `VnbrokerDailyHistoryRateLimitTests` mới: PASS (429/418/phrase rate-limited; negative bare numbers không match gồm `code 4290`/`error 4290`/`port 4290`/`timeout after 429ms`/`count 418 rows`; no-fallback KBS on rate-limit; fallback on normal error).
- `VnbrokerProviderHealthCircuitRefreshTests` mới: PASS.
- `BackfillSoftTimeLimitTestCase.test_soft_time_limit_marks_run_and_log_failed` (AC7 top-level status): PASS sau fix field.

### Failures còn lại (pre-existing, ngoài scope slice)

1. FAIL `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_backfill_daily_prices_consumes_plan_items_with_detailed_counts`
2. FAIL `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_applies_intraday_page_size_from_plan_window`
3. FAIL `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_consumes_plan_items_and_persists_rows`
4. FAIL `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_defaults_to_global_symbol_registry_when_symbols_missing`
5. FAIL `service_ops.tests.test_soc_tasks.ServiceOpsTasksTestCase.test_scrape_cell_task_claims_fetches_and_marks_done`

So sánh RED->GREEN: cùng 5 failure pre-existing; 10 contract failures + 1 test-setup error đã hết.

## Secondary gates (local wt)

- `node scripts/check-multi-agent.mjs` -> `CHƯA CHẠY` (không có script path này trong worktree; hook pre-commit đã chạy `check:multi-agent` và PASS ở các commit)
- `node scripts/check-experiment-env.mjs` -> exit `0` (PASS)
- `node scripts/normalize-eol.mjs` -> exit `0` (OK, 0 file lệch)

## AC status

- AC1: PASS (test + code: VCI=1.5, KBS/default=0.12).
- AC2: PASS (long backoff {10,20} cho rate-limit; short {0.5,1.0} cho lỗi thường; budget decrement 300->270; budget exhausted sleeps 0).
- AC3: PASS (rate_limited=True cho 429/418/phrase; không rate-limit cho lỗi thường; negative bare numbers không match).
- AC4: PASS (circuit_opened_at refresh khi half-open/open retry fail).
- AC5: PASS có điều kiện — module plan chạy trên VPS; 10 contract tests xanh; 5 failures pre-existing ngoài scope (liệt kê trên), không regression mới.
- AC6: CHƯA CHẠY (ops window sau deploy; cần 418/429 thật + health.json so commit; không có dữ liệu trong phiên này).
- AC7: PASS (SoftTimeLimitExceeded propagate ở bucket; top-level handler đánh failed run/log — test top-level pass).
- AC8: PASS (rate-limit không fallback KBS; lỗi thường vẫn fallback KBS).

## Notes / limits

- Không có số đo circuit-cascade/queue-wait runtime (chưa deploy). Metric vận hành: để cửa sổ AC6 sau merge+deploy.
- Pre-existing 5 failures không thuộc scope slice; không sửa trong slice này.
- VPS cleanup đã thực hiện: DROP DB tạm `ingest_vci_guard_1216` + `test_ingest_vci_guard_1216` WITH (FORCE), remove `/tmp/wt-ingest-vci-guard-1216`, prune worktree.
