# Gates — INTRADAY-DNSE-RT-1217

- Slice: `INTRADAY-DNSE-RT-1217`
- Branch: `feat/intraday-dnse-rt-1217`
- Worktree: `D:\Mujoco Projects\wt\intraday-dnse-rt-1217`
- Coordinator: `opencode-go/muse-ember-1.1-free`
- Coder: `opencode-go/iceman-contributor-free` (highest-variant: none-available)
- Plan: `docs/PLAN_INTRADAY_DNSE_RT_1217.md` @ `f0722317f`
- Consensus: `docs/evidence/intraday-dnse-rt-1217/B4_RT_consensus.md` (D1-D6)

## Commits

- `abc918ff3` `test(ingest): INTRADAY-DNSE-RT-1217 contract DNSE realtime credential/order desc/circuit (RED)`
- `3d24db35e` `fix(ingest): INTRADAY-DNSE-RT-1217 DNSE realtime qua credential he thong + order desc`

## Waiver

- `SKIP_PRE_PUSH_GATE=1` dùng khi push nhánh test/impl/evidence theo chỉ đạo coordinator (waiver đã duyệt). Không dùng `--no-verify`.

## RED (VPS staging) — test commit `abc918ff3`

- Thời điểm: 2026-12-17 (VPS 14.225.255.47)
- Worktree VPS: `/tmp/wt-intraday-dnse-rt-1217` @ `origin/feat/intraday-dnse-rt-1217` (HEAD `abc918ff3`)
- DB tạm: `intraday_dnse_rt_1217` trên `vninvest-core-db` (DROP ... WITH (FORCE) sau chạy; worktree removed + prune)
- Image: `vninvest-core-api:cutover`
- Lệnh:
  - `docker run --rm --network vninvest-staging_vninvest_network -v /tmp/wt-intraday-dnse-rt-1217/packages/core/backend:/app -e CORE_DATABASE_URL=postgresql://vninvest:***@vninvest-core-db:5432/intraday_dnse_rt_1217 -e CORE_DB_CONN_MAX_AGE=0 -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:cutover manage.py test market_data.tests.test_vnbroker_intraday_dnse_rt --noinput`
- Exit code: `1`
- Kết quả: `Ran 8 tests in 0.439s` / `FAILED (failures=7)`

### RED failures (tên test + assertion)

Fail-before hợp lệ (D5) — đỏ do code cũ chưa có nhánh DNSE realtime/credential/order desc:
1. FAIL `DnseRealtimeIntradayTests.test_dnse_realtime_locked_signature_order_desc`
   - `AssertionError: Expected '_dnse_quote' to be called once. Called 0 times.` (code cũ không qua factory DNSE / không gọi intraday DNSE credential path)
2. FAIL `DnseRealtimeIntradayTests.test_dnse_realtime_uses_system_credentials`
   - `AssertionError: Expected 'get_system_broker_secrets' to be called once. Called 0 times.`
3. FAIL `DnseRealtimeIntradayTests.test_dnse_realtime_no_credentials_skip_no_crash`
   - `AssertionError: Expected '_circuit_record_provider' to not have been called. Called 1 times. Calls: [call('VNM', 'DNSE', False)].` (code cũ gọi Vnbroker generic -> fail -> record circuit; không có skip-no-credential)

Guard tests (không claim fail-before per D5; cũng đỏ trên code cũ vì path cũ khác):
4. FAIL `test_dnse_realtime_empty_frame_no_circuit_record` — `AssertionError: Expected '_circuit_record_provider' to not have been called. Called 1 times.`
5. FAIL `test_dnse_realtime_kill_switch_disabled_skips_dnse` — `AssertionError: Expected '_circuit_record_provider' to not have been called. Called 1 times.`
6. FAIL `test_dnse_realtime_max_pages_cap_blocks_call` — `AssertionError: Expected '_circuit_record_provider' to not have been called. Called 1 times.`
7. FAIL `test_dnse_realtime_rate_limit_falls_back_no_retry` — `AssertionError: 0 != 1` (`quote_obj.intraday` không được gọi trên path cũ)

Pass (guard, không claim fail-before): `test_dnse_realtime_no_secret_in_logs` (1/8).

## GREEN (VPS staging) — impl `3d24db35e`

- Worktree VPS: `/tmp/wt-intraday-dnse-rt-1217-green` @ `origin/feat/intraday-dnse-rt-1217` (HEAD `3d24db35e`)
- DB tạm: `intraday_dnse_rt_1217g` (DROP ... WITH (FORCE) sau chạy; worktree removed + prune)
- Image: `vninvest-core-api:cutover`
- Lệnh (đủ module plan AC5 + test mới):
  - `docker run --rm --network vninvest-staging_vninvest_network -v /tmp/wt-intraday-dnse-rt-1217-green/packages/core/backend:/app -e CORE_DATABASE_URL=postgresql://vninvest:***@vninvest-core-db:5432/intraday_dnse_rt_1217g -e CORE_DB_CONN_MAX_AGE=0 -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:cutover manage.py test market_data.tests.test_vnbroker_intraday_dnse_rt market_data.tests.test_vnbroker_daily_history_guard market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback data_ingest.tests.test_tasks data_ingest.tests.test_queue_recovery_slice_c --noinput`
- Exit code: `1` (chỉ do pre-existing failures/errors dưới; không có failure mới từ slice)
- Kết quả: `Ran 71 tests in 11.695s` / `FAILED (failures=6, errors=1)`

### GREEN — contract tests slice

- `market_data.tests.test_vnbroker_intraday_dnse_rt`: 8/8 PASS (signature/order desc/get_all/date VN; credential seam + legacy fallback qua helper; skip-no-credential no-crash/no-circuit/log; no-secret-in-logs; watcher-triggered rate-limit -> circuit fail once + no retry + fallback empty; empty frame no circuit; kill-switch false skips; MAX_PAGES cap skips).
- `market_data.tests.test_vnbroker_daily_history_guard`: PASS (module included; no new failure).
- `market_data.tests.test_vnbroker_realtime_latest`: PASS.
- `market_data.tests.test_vnbroker_adapter_circuit_fallback`: PASS.
- No regression attributed to slice diff (only `vnbroker_adapter.py` + new test + this evidence).

### Pre-existing (ngoài scope, không do slice)

Khớp baseline vci-guard (4 tests, tên trùng `docs/evidence/ingest-vci-guard-1216/gates.md:61-65,85-93`):
1. FAIL `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_backfill_daily_prices_consumes_plan_items_with_detailed_counts` (AssertionError `2 != 1`)
2. FAIL `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_applies_intraday_page_size_from_plan_window` (AssertionError `fetch_intraday_tape('ACB', page_size=120) call not found`)
3. FAIL `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_consumes_plan_items_and_persists_rows` (AssertionError `0 != 1`)
4. FAIL `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.test_warm_intraday_universe_defaults_to_global_symbol_registry_when_symbols_missing` (AssertionError `fetch_intraday_tape('ACB', page_size=50) call not found`)

Ngoài baseline vci-guard (không có trong danh sách đó; không do slice này, module queue_recovery chưa bị sửa):
5. ERROR `data_ingest.tests.test_queue_recovery_slice_c.WarmChunkingTest.test_explicit_hot_only_false_restores_full_registry` (KeyError: `symbols_count`)
6. FAIL `data_ingest.tests.test_queue_recovery_slice_c.WarmPerSymbolTimeoutTest.test_no_timeout_when_disabled` (AssertionError `1 != 0`)
7. FAIL `data_ingest.tests.test_queue_recovery_slice_c.WarmPerSymbolTimeoutTest.test_slow_symbol_skipped_without_blocking_chunk` (AssertionError `'SLOW01' not found in []`)

## Secondary gates

- `node packages/web/scripts/check-multi-agent.mjs` -> exit `0` (PASS; warnings CLAIMS.md cũ không chặn)
- `node scripts/check-experiment-env.mjs` -> exit `0` (PASS)
- `node scripts/normalize-eol.mjs` -> exit `0` (PASS)
- `python manage.py makemigrations --check --dry-run` (VPS, image cutover, DB vninvest_core read-only check) -> exit `0` (`No changes detected`)

## D1-D6 evidence

- D1 factory single import point: `rg -n "DNSEQuote" packages/core/backend/src --glob "*.py"` => chỉ 1 import thực tại `packages/core/backend/src/market_data/vnbroker_adapter.py:234` (`from vnbroker.explorer.dnse.quote import DNSEQuote`) trong `_dnse_quote`; các dòng còn lại là comment/docstring hoặc test cũ ngoài scope. `fetch_intraday_tape_history` và realtime đều gọi `_dnse_quote`.
- D2 watcher: `_fetch_dnse_realtime_frame` gắn `_RateLimitWatcher` vào logger `vnbroker`; watcher triggered => raise `DnseRateLimitError` (no secret) => `_fetch_intraday_frame` catch, `_circuit_record_provider(symbol, 'DNSE', False)`, log type only, fallback (no retry). Test `test_dnse_realtime_rate_limit_falls_back_no_retry` PASS.
- D3 seam: tests patch `market_data.vnbroker_adapter._dnse_quote` (seam duy nhất). Intraday assertions kiểm `quote_obj.intraday` kwargs `order='desc'`, `get_all=False`, `date='2026-12-17'`.
- D4 today_str + kill-switch: `today_str = timezone.localdate().isoformat()`; `INTRADAY_DNSE_RT_ENABLED` default `true`, `false/0/no/off` => skip + log + no circuit + no DNSE call (test PASS).
- D5 fail-before hợp lệ: 3 tests đỏ thật trên code cũ (locked signature, credential seam, skip-no-credential) với assertion thật; empty-frame/rate-limit/kill-switch/max-pages ghi là guard.
- D6 MAX_PAGES: `INTRADAY_DNSE_RT_MAX_PAGES` default `20`; `<1` => skip + log "MAX_PAGES..." + no DNSE call/no circuit (test PASS). get_all=False nên không pagination loop.

## Notes / limits

- AC7 E2E staging (trong giờ giao dịch DNSE source thực): CHƯA CHẠY trong phiên này (không có cửa sổ verify realtime in-market). Cần verify sau deploy theo plan §8.4.
- Không sửa VCI/KBS path, không đổi budget/threshold/PT kwargs/realtime intervals, không sửa backfill slice.
- VPS cleanup đã thực hiện cho RED/GREEN/makemigrations: DROP DB tạm (`intraday_dnse_rt_1217`, `intraday_dnse_rt_1217g`) WITH (FORCE), remove worktrees `/tmp/wt-intraday-dnse-rt-1217*`, prune.
