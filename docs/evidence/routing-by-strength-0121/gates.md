# Gates evidence — ROUTING-BY-STRENGTH-0121 (S4)

- **Ngày**: 2026-12-18
- **Worktree**: `D:\Mujoco Projects\wt\routing-by-strength-0121` · branch `feat/routing-by-strength-0121` · HEAD `8a470d57c` (docs-only trên baseline)
- **Baseline pin**: `5b10f733d` (code-identical parent; chỉ docs thay đổi sau đó)
- **Coder**: `opencode-go/subq-savant-1.4-free#max` · **Coordinator**: `opencode-go/muse-ember-1.1-free` · **Planner**: `opencode-go/beam-contributor#max`
- **Kế hoạch**: `docs/PLAN_ROUTING_BY_STRENGTH_0121.md` @ `948d0848a` · **B4**: `docs/evidence/routing-by-strength-0121/B4-consensus.md`
- **Môi trường test (runbook `docs/STAGING_VPS_RUNBOOK.md` §12.3)**: VPS staging `14.225.255.47`, image `vninvest-core-api:cutover`, network `vninvest-staging_vninvest_network`, DB tạm `routing_0121` trên `vninvest-core-db`, teardown `DROP DATABASE ... WITH (FORCE)` sau mỗi lần chạy. **Không chạy suite trên host local.**
- **Code mount**: `/tmp/wt-routing-0121` (backend copy từ worktree) · **RED baseline**: `/tmp/wt-routing-0121-base` = `git archive 5b10f733d packages/core/backend` + hai test file mới.

## 1. Lệnh chạy

```bash
# wrapper /tmp/run-vps-tests.sh (VPS) - tương đương runbook §12.3:
docker exec vninvest-core-db psql -U vninvest -d vninvest_core -c "DROP DATABASE IF EXISTS routing_0121 WITH (FORCE);"
docker exec vninvest-core-db psql -U vninvest -d vninvest_core -c "CREATE DATABASE routing_0121;"
docker run --rm --network vninvest-staging_vninvest_network \
  -v "$WT_DIR":/app \
  -e CORE_DATABASE_URL="postgresql://vninvest:***@vninvest-core-db:5432/routing_0121" \
  -e DJANGO_DEBUG=1 [v2: -e PROVIDER_ROUTING_V2_ENABLED=true] \
  --entrypoint python vninvest-core-api:cutover \
  manage.py test <labels> --noinput -v 2
# ... DROP DATABASE routing_0121 / test_routing_0121 WITH (FORCE)
```

- Legacy mode: không set env (trong TESTING `PROVIDER_ROUTING_V2_ENABLED` mặc định OFF).
- V2 mode: `PROVIDER_ROUTING_V2_ENABLED=true` tường minh.

## 2. RED → GREEN cho test mới

Labels: `market_data.tests.test_provider_routing identity_access.tests.test_broker_credentials`

| Lần chạy | Code | Kết quả | Exit |
|---|---|---|---|
| RED (fail-before) | baseline `5b10f733d` + test mới | `Ran 37 tests` · `FAILED (failures=6, errors=17)` | 1 |
| GREEN | slice code | `Ran 37 tests` · `OK` | 0 (`REMOTE-RC:0`) |
| GREEN v2 explicit (`PROVIDER_ROUTING_V2_ENABLED=true`) | slice code | `Ran 37 tests` · `OK` | 0 |

RED thật (trích):
```text
ERROR: test_domain_provider_routing_has_eight_domains_and_exact_order (...)
    from market_data.provider_routing import DOMAIN_PROVIDER_ROUTING
ModuleNotFoundError: No module named 'market_data.provider_routing'
FAIL: test_intraday_candidates_v2_use_table_order (...)
AssertionError: Lists differ: ['KBS', 'VCI', 'DNSE'] != ['DNSE', 'VCI', 'KBS']
FAIL: test_resolve_listing_purpose_is_valid (...)
AssertionError: ('K-SENTINEL-...', 'S-SENTINEL-...', 'system_broker') != None
FAILED (failures=6, errors=17)
```
GREEN:
```text
Ran 37 tests in 0.515s
OK
REMOTE-RC:0
```

## 3. Regression matrix §4.2 (14 module, 2 chế độ)

Labels: `market_data.tests.test_circuit_v2 market_data.tests.test_provider_budget market_data.tests.test_provider_metrics market_data.tests.test_vnbroker_daily_history_guard market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_vnbroker_intraday_dnse_rt market_data.tests.test_corporate_action_ingest market_data.tests.test_corporate_action_sync_task data_ingest.tests.test_tasks service_ops.tests.test_soc_tasks service_ops.tests.test_vnbroker_console service_ops.tests.test_soc_api_domain service_ops.tests.test_soc_api_integration market_data.tests.test_vnbroker_batch_symbol_filter`

| Chế độ | Kết quả | Exit | So với baseline |
|---|---|---|---|
| Legacy (mặc định TESTING) | `Ran 304 tests` · `FAILED (failures=12, skipped=39)` | 1 | 12 failure y tên baseline |
| V2 (`PROVIDER_ROUTING_V2_ENABLED=true`) | `Ran 304 tests` · `FAILED (failures=12, skipped=39)` | 1 | 12 failure y tên baseline |

> Exit 1 của matrix là do 12 failure **pre-existing** (không phải regression). Không có failure/error mới ở chế độ nào.

## 4. Pre-existing failures (đối chứng trên baseline `5b10f733d`)

Chạy 5 module chứa toàn bộ failure trên baseline: `Ran 137 tests` · `FAILED (failures=12)` — **cùng 12 tên, cùng assertion** với slice code:

| # | Test | Assertion trên baseline | Lý do |
|---|---|---|---|
| 1-6 | `test_{overview,matrix,operator_canonical_dataops,vnbroker,screener,prefetch}_routes_appear_in_openapi_schema` (`service_ops.tests.test_soc_api_domain`) | `AssertionError: 404 != 200` | Route chưa có trong schema OpenAPI ở baseline |
| 7 | `test_scrape_cell_task_claims_fetches_and_marks_done` (`service_ops.tests.test_soc_tasks`) | `AssertionError: expected call not found` | Task/call-site drift baseline |
| 8 | `test_backfill_daily_prices_consumes_plan_items_with_detailed_counts` (`data_ingest.tests.test_tasks`) | `AssertionError: 2 != 1` | Baseline test/code drift |
| 9-11 | `test_warm_intraday_universe_{applies_intraday_page_size_from_plan_window,consumes_plan_items_and_persists_rows,defaults_to_global_symbol_registry_when_symbols_missing}` (`data_ingest.tests.test_tasks`) | `call not found` / `0 != 1` | Baseline test/code drift |
| 12 | `test_stats_shape` (`market_data.tests.test_corporate_action_sync_task`) | `'factors' not found in {...}` | Task return thiếu key `factors` ở baseline |

## 5. Gates phụ (local, runbook §12.2 cho phép)

| Gate | Lệnh | Kết quả | Exit |
|---|---|---|---|
| Django check | `python manage.py check` (`DJANGO_DEBUG=1`) | `System check identified no issues (0 silenced).` | 0 |
| Migrations | `python manage.py makemigrations --check --dry-run` | `No changes detected` | 0 |
| EOL | `node scripts/normalize-eol.mjs --fix` rồi kiểm lại | `normalize-eol — OK (8 file thay doi, tat ca khop dang blob goc)` | 0 |

## 6. AC1–AC12 → test đóng

| AC | Test đóng | Trạng thái |
|---|---|---|
| AC1 | `RoutingTableTests.test_domain_provider_routing_has_eight_domains_and_exact_order`, `test_intraday_tape_history_single_dnse`, `test_listing_chain_order_vci_kbs_dnse` | PASS |
| AC2 | `AdapterRoutingWiringTests.test_price_board_batch_falls_through_chain_on_provider_failure` (đếm 2 provider: VCI fail → KBS chạy); `test_vnbroker_adapter_circuit_fallback` (regression) | PASS |
| AC3 | `GetProviderChainSanitizeTests.test_dnse_forbidden_in_daily_company_financials`; `AdapterRoutingWiringTests.test_daily_explicit_dnse_never_reaches_dnse_provider` (âm tính: không có `vnbroker.explorer.dnse.quote`; dương tính: VCI chạy), `test_explicit_source_sanitizer_company_dnse_forbidden` (`Company(source='KBS')`) | PASS |
| AC4 | `RoutingTableTests.test_corporate_actions_chain_only_vci`; `CorporateActionsRoutingTests.test_corporate_actions_v2_records_failure_and_reraises`, `test_corporate_actions_v2_empty_records_empty_outcome` | PASS |
| AC5 | `ListingChainTests.test_listing_chain_order_vci_kbs_dnse_with_dnse_credentials` (thứ tự dựng client VCI→KBS→DNSE, DNSE nhận `api_key/api_secret`) | PASS |
| AC6 | `DomainIsolationTests.test_circuit_and_budget_keys_are_domain_scoped`; `AdapterRoutingWiringTests.test_realtime_price_routes_price_board_but_keeps_realtime_price_telemetry` (routing `price_board`, telemetry `realtime_price`) | PASS |
| AC7 | §3 matrix 2 chế độ, 304 test/chế độ, 12 failure pre-existing y baseline | PASS (không regression) |
| AC8 | §8 — chưa deploy | **CHƯA CHẠY** |
| AC9 | `GetProviderChainSanitizeTests.test_config_wrong_dnse_fail_closed_and_log`, `test_get_provider_chain_filters_unknown_and_unavailable`, `test_unknown_domain_returns_empty_and_logs`, `test_preferred_provider_legacy_compat_is_filter_not_reorder` | PASS |
| AC10 | `RoutingFlagTests.test_flag_kill_switch_legacy_path`, `test_testing_default_flag_is_off`; probe mặc định TESTING: flag OFF → `_normalize_supported_source(None)` = `'KBS'` theo SOC preferred (`service_ops.tests.test_vnbroker_console` trong matrix) | PASS |
| AC11 | p95 company endpoint cần deploy | **CHƯA CHẠY** |
| AC12 | `ListingChainTests.test_listing_dnse_missing_credential_skips_leg_and_logs` + `identity_access.tests.test_broker_credentials.test_resolve_listing_purpose_is_valid`; hành vi fallback thật: xem ràng buộc 6 | PASS (phần code); ops `allowed_purposes` ở B9 |

## 7. 6 ràng buộc B4 → file:line

1. **realtime_price routing = `price_board`, giữ telemetry/circuit/budget key `realtime_price`**: `vnbroker_adapter.py:750` (`_resolve_realtime_source(source, domain='price_board')`); telemetry giữ domain `realtime_price` ở `:699` (budget), `:754` (acquire_probe), `:765/:776/:786/:800` (record/release).
2. **corporate_actions record xong vẫn normalize + raise**: `corporate_actions/ingest.py:185-192` (record failure → `raise`, không nuốt lỗi); wrapper `:160` gọi `_fetch_corporate_actions_vci` (`:204`) giữ nguyên contract normalize + raise.
3. **`domain` default `None`**: `vnbroker_adapter.py:463` (`_normalize_supported_source`), `:509` (`_resolve_realtime_source`), `:529` (`_resolve_daily_history_source`) — domain `None` ⇒ nhánh legacy y nguyên; `service_ops/tests/test_vnbroker_console.py:82` xanh trong matrix.
4. **AC8 đo đúng kiểu dữ liệu**: §8 dùng `HGET {prefix}:budget:{bucket} tokens` (hash; hoặc `GET ...:day`) và prefix `core:1:` cho metrics.
5. **Không đổi priority budget**: intraday realtime `priority='normal'` (`vnbroker_adapter.py:364,369`), tape history `priority='backfill'` (`:1589,:1668`) — không có diff nào chạm priority.
6. **Resolver purpose `listing` + truyền credential**: `identity_access/broker_credentials.py:12` (`_VALID_PURPOSES = ('realtime','backfill','listing')`); `vnbroker_adapter.py:1164-1190` (`_build_listing_client`: DNSE leg gọi `resolve_dnse_credentials('listing')` `:1173-1174` rồi truyền `api_key/api_secret` vào `Listing(...)`). **Hành vi fallback thật**: nếu `'listing'` chưa nằm trong `allowed_purposes`, `get_system_broker_secrets` trả `None` (`identity_access/models.py:1030-1048`) và resolver đọc **common key** kèm warning một lần (`broker_credentials.py:51-69`, `_warn_purpose_not_allowed`); chỉ khi không có cả common/legacy key mới trả `None` → adapter log `DNSE_LISTING_CREDENTIAL_UNAVAILABLE` và skip leg. Ops thêm `'listing'` vào `allowed_purposes` ở B9.

## 8. AC8 post-deploy verify (CHƯA CHẠY — chưa deploy)

Không suy diễn PASS. Khi B7/B9 deploy, dùng bảng §4.3 plan với 2 hiệu chỉnh B4 #4:

```bash
redis-cli -n <db> HGET core:1:budget:dnse:trades tokens      # NOT GET (hash)
redis-cli -n <db> GET  core:1:budget:dnse:trades:day         # số grant trong ngày
redis-cli -n <db> EXISTS core:1:budget:dnse:meta             # DNSE cấm company/financials
redis-cli -n <db> GET  core:1:metrics:provider:DNSE:intraday:success:1h
redis-cli -n <db> GET  core:1:metrics:provider:DNSE:intraday_tape_history:success:1h
redis-cli -n <db> --scan --pattern 'core:1:metrics:provider:DNSE:company:*'
redis-cli -n <db> HGET core:1:circuit:kbs:company state
```

## 9. CHƯA CHẠY (kèm lý do)

- **AC8 deploy verify** và **AC11 p95 company**: chưa deploy (B6 cấm deploy; thuộc B7/B9).
- **AC12 ops cập nhật `allowed_purposes`**: việc deploy B9, ngoài quyền coder.
- **KBS IP-block từ VPS / circuit KBS mở thật**: cần runtime staging với traffic thật (B7).
- **Full suite `run_tests.py`**: không chạy toàn bộ 2104+ test; đã chạy 14 module matrix + 2 module test mới (đúng phạm vi slice).
- **`check-multi-agent` / `check-experiment-env` / pre-push gates**: chỉ chạy khi mở PR/push; slice này không push/merge.
- **`service_ops.tests.test_vnbroker_batch_symbol_filter`**: label trong plan §4.2 **không tồn tại** — file thật là `market_data/tests/test_vnbroker_batch_symbol_filter.py`; đã chạy file thật thay thế.

## 10. B8-fix vòng 1 (F1 major + F6 minor)

- **Bối cảnh**: B8 ghế `opencode/subq-savant-1.4-free#max` (`B8-subq-oc.md`, `88604c233`) NEED_REVISION 0 blocker · 1 major (F1) · 6 minor. Ghế `opencode-go/iceman-contributor-free` PASS (`f8c7c10e9`).
- **F1 fix**: `fetch_company_info`/`fetch_company_financials` lặp chain SSOT qua `_company_domain_chain` (`vnbroker_adapter.py:1829`; dùng chung cho `company`/`financials`), mỗi provider 1 helper (`:1851`, `:1984`) trả `None` khi fail/rỗng để thử provider kế; hết chain trả contract cũ (dict rỗng, **không raise**). Sanitize explicit source giữ nguyên qua `get_provider_chain` (DNSE ở domain cấm luôn bị loại → chain `KBS,VCI`).
- **F6 fix**: `_acquire_listing_gate` (`:1217`) kiểm credential DNSE (`_resolve_dnse_listing_credentials`, `:1164`) **trước** `acquire_probe`/budget → thiếu credential thì 0 token bị tiêu.
- **RED** (code cũ `a4f19a595` + test mới, VPS): `Ran 31 tests` · `FAILED (failures=4, errors=2)` · exit 1:
  - FAIL `test_company_falls_back_to_vci_when_kbs_fails`, `test_company_explicit_dnse_falls_back_to_vci_never_dnse`, `test_financials_falls_back_to_vci_when_kbs_fails`, `test_financials_explicit_dnse_never_reaches_dnse` (`test_provider_routing.py:430,446,487,503`)
  - ERROR `test_listing_gate_checks_dnse_credential_before_budget`, `test_listing_gate_proceeds_when_dnse_credential_available` (`:537,548` — thuộc tính mới chưa tồn tại)
- **GREEN** (slice code): `test_provider_routing` `Ran 31 tests` · `OK` · exit 0; routing suite 2 file (`test_provider_routing identity_access.tests.test_broker_credentials`) `Ran 45 tests` · `OK` · exit 0 ở **cả** legacy mặc định và v2 explicit. Guard `test_company_all_providers_fail_returns_empty_contract`/`test_financials_all_providers_fail_returns_empty_contract` xanh (contract cũ giữ nguyên).
- **Regression matrix 14 module** (cùng labels §3): legacy `304 tests / 12F / 39 skip`, v2 `304 / 12F / 39 skip` — **cùng 12 tên pre-existing**, 0 regression. `manage.py check` exit 0; `normalize-eol` OK.
- **CHƯA CHẠY**: AC8/AC11 (deploy), AC12 ops `allowed_purposes` (B9), F2/F3/F5/F7 minor còn lại của B8 (ngoài brief F1+F6).


