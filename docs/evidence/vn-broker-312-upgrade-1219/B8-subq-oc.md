# B8 verdict - VN-BROKER-312-UPGRADE-1219 (auditor 1: subq-oc)

- Ngay: 2026-12-19/20 (B8 chay qua nua dem; timestamp container ghi 2026-12-19 23:xx)
- Doi tuong: implementation @ `90ea85822` (worktree `D:\Mujoco Projects\wt\vn-broker-312-upgrade-1219`, branch `feat/vn-broker-312-upgrade-1219`)
- Plan: `docs/PLAN_VN_BROKER_312_UPGRADE_1219.md` @ `61ac37509`
- Da doc: plan, `B4-consensus.md`, `gates.md` (worker), B3 r2 cua toi (`B3-subq-oc-r2.md`, 12cb2cc0c). KHONG doc verdict slot kia.
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - worker/coder: `opencode-go/iceman-contributor-free` (highest-variant: `none-available` - du tru thay muse-ember-oc chet quota)
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: `#max` cho cac slot co variant; rieng coder `none-available` (theo gates.md:6).

## Verdict

**AGREE + reservation** - 0 blocker, 0 major. Implementation dat AC1-AC7 (offline), self-run doc lap tren VPS; AC5 lech patch-point so plan duoc CHAP NHAN co bang chung call-path. Live tick/soak thu Hai giu CHUA CHAY nhu plan.

## So lieu toi tu chay (VPS root@14.225.255.47, image `vninvest-core-api:vn312b8` tu `cutover` + `pip install vnbroker==3.12.0`)

Truoc khi tin bat ky ket qua nao: `docker run --rm --entrypoint python vninvest-core-api:vn312b8 -c "import vnbroker; print(vnbroker.__version__)"` => `VN_VERSION 3.12.0`; metadata path `/usr/local/lib/python3.13/site-packages/vnbroker-3.12.0.dist-info` (importlib.metadata version 3.12.0).

| # | Gate | Lenh (rut gon) | Ket qua | Exit |
|---|---|---|---|---|
| 1 | S3 targeted 5 module | `manage.py test --noinput market_data.tests.test_dnse_ws_stream_{dedup,config_session,runtime,prodpath,public_api}` | **Ran 59 tests / OK** | 0 |
| 2 | manage.py check | `manage.py check` | **System check identified no issues (0 silenced)** | 0 |
| 3 | AC5 guard (V2 ON) | `-e PROVIDER_ROUTING_V2_ENABLED=true manage.py test --noinput market_data.tests.test_vnbroker_company_source_guard` | **Ran 2 tests / OK**; log `PROVIDER_ROUTING_DNSE_FORBIDDEN domain=company/financials origin=soc.fallback_providers/preferred` | 0 |
| 4 | test_provider_routing (V2 ON) | nhu tren, bounded `timeout 180` | **Ran 31 tests / OK** trong 0.555s - worker ghi CHUA CHAY (treo mang), B8 chay duoc => KHONG treo lai | 0 |
| 5 | AC4 phan con lai 7 module | `manage.py test --noinput market_serving.tests.test_depth_chart_ws_0122 market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_provider_metrics market_serving.tests.test_realtime_prefetch market_data.tests.test_provider_budget market_data.tests.test_circuit_v2` | **Ran 159 tests / OK (skipped=40)** | 0 |
| 6 | Baseline 6 module mo rong, image CU `cutover` (vnbroker 3.11.0) + code MOI mount | `manage.py test --noinput data_ingest.tests.test_tasks data_ingest.tests.test_backfill_tasks market_data.tests.test_cafef_{contract,fallback,importer} market_data.tests.test_corporate_action_ingest` | **Ran 72 / FAILED (failures=6, errors=1)** - danh sach duoi | 1 |
| 7 | Cung 6 module, image MOI 3.12.0 + cung code | nhu tren | **Ran 72 / FAILED (failures=6, errors=1)** - DUNG danh sach nhu #6 => **0 do moi** | 1 |

Danh sach 6F+1E (giong het #6 va #7): `FAIL test_backfill_daily_prices_consumes_plan_items_with_detailed_counts` · `FAIL test_warm_intraday_universe_applies_intraday_page_size_from_plan_window` · `FAIL test_warm_intraday_universe_consumes_plan_items_and_persists_rows` · `FAIL test_warm_intraday_universe_defaults_to_global_symbol_registry_when_symbols_missing` (deu `data_ingest.tests.test_tasks`) · `FAIL test_skip_when_data_already_exists` (`data_ingest.tests.test_backfill_tasks`) · `FAIL test_preview_reports_row_count_without_writing` + `ERROR test_apply_then_rerun_is_idempotent` (`market_data.tests.test_cafef_importer`).

Tong hop AC4: 59 + 159 + 72 = 290 test = khop bao cao worker (gates.md:36). Baseline cua toi manh hon baseline worker: cung code moi, chi doi image 3.11.0 vs 3.12.0 => khoa dinh pin khong tao do moi.

Ghi chu: image test duoc dung tang (`FROM cutover` + `pip install vnbroker==3.12.0`) thay vi full `docker build` tu requirements; hop le vi diff requirements cua slice chi 1 dong pin (`git diff 12cb2cc0c..90ea85822 -- requirements.txt` = -3.11.0 +3.12.0), cac dependency khac khong doi.

## Mutation (tren ban COPY o /tmp, source that khong bi ghi)

| Mutation | Cach lam | Ket qua ky vong | Ket qua that |
|---|---|---|---|
| A. Them lai `setattr(client, '_message_handler', None)` | copy backend -> mut-ast, append 1 dong vao `src/market_data/dnse_ws_stream.py`, chay `test_dnse_ws_stream_public_api` | AST-gate DO | **DO dung**: `FAIL test_gate_clean_on_real_source`; violation `dynamic:1329:_message_handler`; `Ran 5 / FAILED (failures=1)` |
| B. Pha watchdog pha (luon bat) | copy backend -> mut-wd, doi `return (dt_time(9,15,0)...` thanh `return True or (...)`, chay 3 test pha lang | test pha lang DO | **DO 2/3**: `FAIL test_watchdog_skips_lunch`, `FAIL test_watchdog_skips_atc`; `test_watchdog_skips_preopen` VAN XANH vi khoang chay 10 vong x 60s = 600s = dung nguong (dieu kien `>` strict) => ghi nhan test preopen chua du manh de bat mutation nay |

Ca hai ban copy da xoa sau mutation; `git status` worktree local sach truoc va sau (khong ghi source that).

## AC5 - ket luan lech patch-point

- Plan r2 (`:204`) chi dinh patch `ProviderRegistry._registry[('company','dnse')]` / `[('financial','dnse')]`. Worker patch facade `vnbroker.api.company.Company` / `vnbroker.api.financial.Finance` (`test_vnbroker_company_source_guard.py:132-133`, ly do trong docstring `:89-93`).
- Bang chung call-path: adapter import facade TRUC TIEP trong ham - `vnbroker_adapter.py:1863-1864` (`from vnbroker.api.company import Company; Company(...)`), `:1996-1997` (`Finance`). Registry nam BEN TRONG facade (`vnbroker/base.py:109-129` goi `ProviderRegistry.get`), khong phai diem adapter goi. => Mo ta cua worker dung.
- Facade that co the tu nhay sang DNSE tu KBS/VCI khong? `common/data.py:308-348` (`_call_with_fallback`) chi fallback theo `FALLBACK_MAP`; moi entry la `{"DNSE": [...], "SSI": [...]}` (`common/data.py:498,865,954,1016,1310`) => tu KBS/VCI KHONG co target DNSE. `base.py:183-215` chi auto-source khi requested source la AUTO.
- Ket qua guard test that: 2/2 OK duoi V2 ON; log cho thay DNSE bi loai khoi chain company/financials.
- **Ket luan: CHAP NHAN.** Patch facade la dung diem adapter goi va kiem duoc dung tinh chat "adapter khong bao gio truyen DNSE cho facade". Reservation: ban patch registry (kem fake cho KBS/VCI) se manh hon - no bat duoc ca truong hop facade noi bo doi route sang DNSE (vi du neu sau nay FALLBACK_MAP them DNSE lam target); de xuat B8 khong chan nhung ghi nhu no ky thuat.

## 5 rang buoc B4 - tu kiem

1. **Watchdog theo pha:** `dnse_ws_stream.py:223-244` (`ws_continuous_trading_open`, bien 09:15:00-11:30:00 / 13:00:00-14:30:00, loi => False); pump async `:1061-1067`, sync `:1121-1127` (ngoai Continuous truot moc, khong catchup). Control test `test_dnse_ws_stream_runtime.py:456-472` doi chieu `session_phase.py:57-62` tai 12 bien (gom 11:30:00 va 14:30:00 = Continuous). Quiet tests nam trong pha (`:495-508`). DAT (kem mutation B note).
2. **Env cu:** loader DB legacy `:147-149`, env legacy `:172-177` (kem log deprecation), default/sanitize `:56,165,185`; test `test_dnse_ws_stream_config_session.py:55-78` (6 ca). Staging that: `docker exec vninvest-core-api env` grep DNSE_WS_WATCHDOG = 0 match; `/opt/vninvest/compose*.env`/`.env*` = khong co. DAT.
3. **Doi ten `_last_data_frame_ts`:** grep toan `packages/core/backend/src` cho `_last_frame_ts` = 0 match; 7 usage cu da doi (field `:733`, metric `:747-748`, stamp `:842,947`, watchdog/slide `:1062-1067,1123-1127`, gap `:1192`) + 3 usage trong test prodpath. DAT.
4. **AST gate + self-test:** gate `test_dnse_ws_stream_public_api.py:22-65`; self-test 10 mau gieo (>=5, gom `string-concat` va `getattr-concat`) `:87-103`; control sach `:78-85`; chay tren source that `:73-76`. Toi gieo them 6 bien the: `getattr` voi bien da fold -> BAT (`const:1:_message_handler`); `getattr` voi bien thuong -> BAT; `getattr(client,'_handle_'+'message')` -> BAT; `d=client.__dict__; d['_message_handler']` -> BAT (`const:2`); class-level `w.DNSEWebSocketClient._handle_message` -> BAT (`attr`); **`getattr(client, f"{'_message'}{'_handler'}")` -> LOT (khong fold JoinedStr)** - ghi nhan la gioi han nho, cung khong bi rg AC2 bat; khong chan. DAT.
5. **Baseline AC4 do truoc khi sua:** worker do bang image cu + code baked (gates.md:38, 72 tests 6F+1E); toi do lai doc lap bang image cu + code MOI (manh hon) ra DUNG 6F+1E nhu tren. DAT.

## Ghi chu them

- `pip show vnbroker` (AC6) trong image test tra `Package(s) not found` du `importlib.metadata` thay 3.12.0 (`/usr/local/lib/python3.13/site-packages/vnbroker-3.12.0.dist-info`). Lenh version dang tin la `python -c "import vnbroker; print(vnbroker.__version__)"`; `pip show` nen duoc hieu la co the lech moi truong pip trong image.
- `test_watchdog_skips_preopen` chua du manh (mutation B) - de xuat tang so vong hoac giam step de khoang > 600s.
- Worker CHUA CHAY `test_provider_routing` (treo mang); toi chay duoc: 31 OK => khong con CHUA CHAY nay.

## CHUA DO / CHUA CHAY

- Live DNSE tick/soak, AC2 tran subscription live: giu CHUA CHAY, lich thu Hai 2026-12-21 nhu plan (khong tinh vao B8).
- Full `docker build` tu Dockerfile/requirements: khong chay (image tang duong chung minh pin; diff requirements chi 1 dong).
- Post-deploy AC6 tren service that: khong deploy trong B8.

## Teardown confirm

`DROP DATABASE test_vn312_b8 WITH (FORCE)` => `SELECT datname ... LIKE 'test_vn312%'` = 0 rows; `rm -rf /tmp/vn312b8` => TMP_CLEANED; `docker rmi vninvest-core-api:vn312b8` => Untagged/Deleted; khong con container `vn312`. Source worktree khong bi ghi (`git status` sach).