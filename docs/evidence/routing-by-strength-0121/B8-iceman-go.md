# B8 Verdict - ROUTING-BY-STRENGTH-0121 (iceman-go)

## Identity
- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode-go/beam-contributor#max`
- coder: `opencode-go/subq-savant-1.4-free#max`
- auditor (toi): `opencode-go/iceman-contributor-free` (highest-variant: none-available)
- auditor con lai: `opencode/subq-savant-1.4-free#max`
- scope: B8 doc+verify audit slice `ROUTING-BY-STRENGTH-0121` @ HEAD `a4f19a595` (worktree `D:\Mujoco Projects\wt\routing-by-strength-0121`)
- da doc: plan `948d0848a`, `B4-consensus.md`, `gates.md`, `B3-iceman-go-r3.md` (98f74c741), `B3-subq-oc-r3.md` (c0fe6fac1)
- khong doc verdict B8 slot kia truoc khi chot

## Verdict
**PASS** (0 blocker, 0 major). Reservation nho: xem M1.

## So lieu tu chay (VPS staging 14.225.255.47, runbook §12.3, image vninvest-core-api:cutover, DB tam tren vninvest-core-db, teardown DROP WITH (FORCE))

### 1) Targeted routing suite (37 tests: 23 provider_routing + 14 broker_credentials)
| Che do | Lenh (manage.py test) | Ket qua |
|---|---:|---:|
| legacy (TESTING default, khong set flag) | `market_data.tests.test_provider_routing identity_access.tests.test_broker_credentials` | Ran 37 tests in 0.596s, OK, RC=0 |
| v2 explicit (`PROVIDER_ROUTING_V2_ENABLED=true`) | same | Ran 37 tests in 0.659s, OK, RC=0 |

Doi chieu gates.md: khop (37/37 OK ca 2 che do).

### 2) Regression matrix §4.2 (14 module, file that `market_data.tests.test_vnbroker_batch_symbol_filter`)
| Che do | Ket qua | 12 failures |
|---|---:|---|
| legacy | Ran 304 tests in 19.223s, FAILED (failures=12, skipped=39), RC=1 (test fail) | same 12 names |
| v2 explicit | Ran 304 tests in 19.083s, FAILED (failures=12, skipped=39), RC=1 | same 12 names |
| baseline `5b10f733d` (4 module chua 12 fail) | Ran 134 tests in 16.479s, FAILED (failures=12) | same 12 names |

12 failure names (giong nhau o baseline/slice legacy/slice v2):
- `data_ingest.tests.test_tasks.BackfillTasksTests.test_backfill_daily_prices_consumes_plan_items_with_detailed_counts`
- `data_ingest.tests.test_tasks.FetchAndUpsertBucketTests.test_warm_intraday_universe_applies_intraday_page_size_from_plan_window`
- `data_ingest.tests.test_tasks.FetchAndUpsertBucketTests.test_warm_intraday_universe_consumes_plan_items_and_persists_rows`
- `data_ingest.tests.test_tasks.FetchAndUpsertBucketTests.test_warm_intraday_universe_defaults_to_global_symbol_registry_when_symbols_missing`
- `market_data.tests.test_corporate_action_sync_task.CorporateActionSyncTaskTests.test_stats_shape`
- `service_ops.tests.test_soc_api_domain.SocOpenApiContractTests.test_matrix_routes_appear_in_openapi_schema`
- `service_ops.tests.test_soc_api_domain.SocOpenApiContractTests.test_operator_canonical_dataops_routes_appear_in_openapi_schema`
- `service_ops.tests.test_soc_api_domain.SocOpenApiContractTests.test_overview_routes_appear_in_openapi_schema`
- `service_ops.tests.test_soc_api_domain.SocOpenApiContractTests.test_prefetch_routes_appear_in_openapi_schema`
- `service_ops.tests.test_soc_api_domain.SocOpenApiContractTests.test_screener_routes_appear_in_openapi_schema`
- `service_ops.tests.test_soc_api_domain.SocOpenApiContractTests.test_vnbroker_routes_appear_in_openapi_schema`
- `service_ops.tests.test_soc_tasks.SocSourceTasksTests.test_scrape_cell_task_claims_fetches_and_marks_done`

=> 0 regression moi.

### 3) Mutation (bat buoc >=2)
| Mutation | Test | Ket qua |
|---|---|---:|
| Bo `company` khoi `DNSE_FORBIDDEN_DOMAINS` (`provider_routing.py`) | `test_dnse_forbidden_in_daily_company_financials` (+ `test_explicit_source_sanitizer_company_dnse_forbidden`) | FAILED (failures=1, 2 tests). Test cho log `PROVIDER_ROUTING_DNSE_FORBIDDEN` do that dung. (Test adapter van PASS vi DNSE van bi chan boi "not in table" => CONFIG_IGNORED - defense in depth, khong phai lo hong.) |
| Bypass bang: prepend `preferred` vao chain bat ke table | `test_dnse_forbidden_in_daily_company_financials`, `test_explicit_source_sanitizer_company_dnse_forbidden`, `test_config_wrong_dnse_fail_closed_and_log` | FAILED (failures=5, 3 tests). Bang chung ro: `Company(symbol='TPB', source='DNSE')` duoc goi thay vi KBS. |

Restore file goc sau moi mutation.

## 4) 6 rang buoc B4 (code:line)
1. **realtime_price route bang price_board, giu key realtime_price**: resolve `vnbroker_adapter.py:750` (`_resolve_realtime_source(source, domain='price_board')`); budget/circuit/metrics giu `realtime_price` (`699` budget, `754` acquire_probe domain realtime_price, `765/776/786/800` record/release/metrics realtime_price). OK.
2. **corporate record-xong-van-raise**: `corporate_actions/ingest.py:186-193` record failure + metric roi `raise` (giu contract normalize+raise); success/empty record roi return (`194-200`). OK.
3. **domain=None legacy**: signatures default None `vnbroker_adapter.py:463,509,529`; test cu goi khong domain van xanh (`service_ops/tests/test_vnbroker_console.py:82` trong matrix). OK.
4. **AC8 lenh HGET/prefix**: gates.md §8 dung `HGET ... tokens` / `GET ...:day` va prefix `core:1:metrics:...` (dung kieu hash/prefix). Khong deploy nen CHUA CHAY runtime. OK ve evidence.
5. **priority khong doi**: intraday `priority='normal'` (`vnbroker_adapter.py:347,352`), tape history `priority='backfill'` (`1589` context). OK.
6. **purpose listing + resolver fallback**: `_VALID_PURPOSES` co `listing` (`identity_access/broker_credentials.py:12`); DNSE listing leg resolve + truyen credential (`vnbroker_adapter.py:1173-1187`), skip+log khi missing. Resolver fallback common key khi purpose chua nam allowed_purposes (hien co R1 behavior) - can ops them `listing` vao allowed_purposes khi B9, da ghi ro trong gates/B4. OK.

## 5) Diff / scope / ledger
- Diff `5b10f733d..HEAD` chi gom file trong scope S4: `provider_routing.py` (new), `vnbroker_adapter.py`, `corporate_actions/ingest.py`, `provider_metrics.py`, `identity_access/broker_credentials.py`, test tuong ung, docs evidence/plan, `docs/CODE_CHANGE_AUDIT_LEDGER.md`. Khong co secret/.env.
- Entry 773 do coder them (`docs/CODE_CHANGE_AUDIT_LEDGER.md:1-18`, HEAD a4f19a595): dung convention (Slice/Branch/identity, Thay doi, Tests & Gates co so lieu, Chua lam, Next). Ghi nhan, khong sua.

## 6) CHUA CHAY / han che
- AC8/AC11: CHUA CHAY (chua deploy) - dung nhu gates/B4.
- AC12 ops `allowed_purposes` them `listing`: CHUA CHAY (ops/deploy).
- Teardown noise: Django test teardown gap loi `ObjectInUse` khi destroy test DB sau khi test da xong (ket noi con sot); ket qua test da duoc capture truoc teardown. Toan bo test DB tam (`test_routing_b8*`, `routing_b8*`) va thu muc `/tmp/b8-*` tren VPS da duoc don (TEARDOWN_OK).

## Minor
- **M1 (minor, observation):** DNSE tren domain cam bi chan boi 2 lop (log FORBIDDEN + "not in table" => CONFIG_IGNORED). Mutation 1 cho thay log FORBIDDEN co gia tri nhung blocking thuc su con lop table. Khong phai defect; defense-in-depth dang dung.

Ket luan B8: **PASS** (0 blocker, 0 major).
