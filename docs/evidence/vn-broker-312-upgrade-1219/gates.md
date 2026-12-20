# VN-BROKER-312-UPGRADE-1219 — gates (worker)

- Slice: `VN-BROKER-312-UPGRADE-1219`
- Worktree: `D:\Mujoco Projects\wt\vn-broker-312-upgrade-1219` (branch `feat/vn-broker-312-upgrade-1219`)
- HEAD (base): `168e0662a`
- Worker (slot dự trữ, thay muse-ember chết quota): `opencode-go/iceman-contributor-free` (highest-variant: none-available) — coordinator `opencode-go/muse-ember-1.1-free`, planner `opencode-go/subq-savant-1.4-free#max`
- Ngày: 2026-12-19 (VPS staging `root@14.225.255.47`, BatchMode)

## Env / preflight (B4 #2)

- `docker exec vninvest-core-api env | grep DNSE_WS_WATCHDOG` => `NO_WATCHDOG_ENV` (exit 0 từ grep cho thấy không match; lệnh trả "NO_WATCHDOG_ENV").
- `grep -R "DNSE_WS_WATCHDOG" /opt/vninvest/compose*.env /opt/vninvest/.env*` => no match (không có biến cũ trên staging).
- Image staging đang chạy: `vninvest-core-api:cutover` có `vnbroker==3.11.0`.
- PyPI: `python -m pip index versions vnbroker` (trên image cutover) => `INSTALLED: 3.11.0` / `LATEST: 3.12.0`.
- Image test mới: build `vninvest-core-api:vn312test` = `FROM vninvest-core-api:cutover` + `pip install --no-cache-dir vnbroker==3.12.0` (exit 0). Verify: `docker run --rm --entrypoint python vninvest-core-api:vn312test -c "import vnbroker; print(vnbroker.__version__)"` => `3.12.0`.

## RED baseline (fail-before)

- Lệnh (VPS host, python3): extract source cũ từ image 3.11.0 rồi chạy AST gate (hàm `find_private_api_violations` tương đương gate mới) trên `/app/src/market_data/dnse_ws_stream.py` của image `vninvest-core-api:cutover`.
- Kết quả: `VIOLATIONS 6` (`dynamic:669:_handle_message`, `dynamic:699:_message_handler`, `dynamic:688:_handle_message`, `const:702:on_tick`, `const:702:on_top_price`, `const:702:on_board_event`), `HAS_311 True`. => RED cho AC1/AC2 (source cũ còn private API + literal 3.11.0).

## GREEN (TDD sau sửa, image 3.12.0 + code worktree mount)

Mount: `/tmp/vn312work/backend:/app` (tar từ worktree). DB tạm riêng mỗi lần (`test_vn312_*`), `--keepdb` + CREATE/DROP WITH (FORCE).

1. **S3 targeted (5 module)** — PASS
   - Lệnh: `docker run --rm --network vninvest-staging_vninvest_network -v /tmp/vn312work/backend:/app -e CORE_DATABASE_URL=.../test_vn312_green -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:vn312test manage.py test market_data.tests.test_dnse_ws_stream_dedup market_data.tests.test_dnse_ws_stream_config_session market_data.tests.test_dnse_ws_stream_runtime market_data.tests.test_dnse_ws_stream_prodpath market_data.tests.test_dnse_ws_stream_public_api --noinput --keepdb`
   - Kết quả: `Ran 59 tests in 0.985s` / `OK` / exit 0.

2. **manage.py check** — PASS
   - Lệnh: `docker run --rm -v /tmp/vn312work/backend:/app -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:vn312test manage.py check`
   - Kết quả: `System check identified no issues (0 silenced).` / exit 0.

3. **AC4 full suite** — 0 đỏ mới (so baseline)
   - Lệnh: như plan AC4 (5 module S3 + `market_serving.tests.test_depth_chart_ws_0122 market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_provider_metrics market_serving.tests.test_realtime_prefetch market_data.tests.test_provider_budget market_data.tests.test_circuit_v2 data_ingest.tests.test_tasks data_ingest.tests.test_backfill_tasks market_data.tests.test_cafef_contract market_data.tests.test_cafef_fallback market_data.tests.test_cafef_importer market_data.tests.test_corporate_action_ingest`) trên image mới + code mới.
   - Kết quả: `Ran 290 tests in 88.840s` / `FAILED (failures=6, errors=1, skipped=40)` / exit 1 (do lỗi cũ).
   - Đỏ (giống hệt baseline): `FAIL test_backfill_daily_prices_consumes_plan_items_with_detailed_counts (data_ingest.tests.test_tasks)`; `FAIL test_warm_intraday_universe_applies_intraday_page_size_from_plan_window (data_ingest.tests.test_tasks)`; `FAIL test_warm_intraday_universe_consumes_plan_items_and_persists_rows (data_ingest.tests.test_tasks)`; `FAIL test_warm_intraday_universe_defaults_to_global_symbol_registry_when_symbols_missing (data_ingest.tests.test_tasks)`; `FAIL test_skip_when_data_already_exists (data_ingest.tests.test_backfill_tasks)`; `FAIL test_preview_reports_row_count_without_writing (market_data.tests.test_cafef_importer)`; `ERROR test_apply_then_rerun_is_idempotent (market_data.tests.test_cafef_importer)`.
   - Baseline đối chiếu (constraint #5, ĐO TRƯỚC khi dùng code mới cho module mở rộng): image cũ `vninvest-core-api:cutover` (3.11.0) + code baked, chỉ 6 module mở rộng: `Ran 72 tests in 76.149s` / `FAILED (failures=6, errors=1)` — cùng 6 FAIL + 1 ERROR. => **0 đỏ mới**.

4. **AC5 (company/financials, V2 ON tường minh)** — PASS (phần guard) / CHƯA XÁC MINH đầy đủ provider_routing
   - Lệnh guard (chạy được): `PROVIDER_ROUTING_V2_ENABLED=true docker run ... vninvest-core-api:vn312test manage.py test market_data.tests.test_vnbroker_company_source_guard --noinput --keepdb`
   - Kết quả: `Ran 2 tests in 0.420s` / `OK` / exit 0.
   - Lệnh plan đầy đủ: `PROVIDER_ROUTING_V2_ENABLED=true manage.py test market_data.tests.test_provider_routing market_data.tests.test_vnbroker_company_source_guard --noinput` — `test_provider_routing` bị treo do gọi mạng thật tới `kbbuddywts.kbsec.com.vn` (ConnectTimeout) trong môi trường VPS này (lỗi hạ tầng mạng, không phải do thay đổi slice); không hoàn thành nên CHƯA CHẠY hết module `provider_routing`. Guard AC5 (mục tiêu của AC5) xanh.

## 5 ràng buộc B4 — đóng bằng file:line

1. **Watchdog pre-open/lunch chỉ assert trong pha lặng / reset mốc tại biên (11:30:00/14:30:00 thuộc Continuous):**
   - `packages/core/backend/src/market_data/dnse_ws_stream.py:223` `ws_continuous_trading_open()` (biên 09:15:00-11:30:00, 13:00:00-14:30:00, ICT; lỗi => False).
   - `packages/core/backend/src/market_data/dnse_ws_stream.py:1045` (async pump) / `1148` (sync pump): ngoài Continuous => `_last_data_frame_ts = now` (trượt mốc); trong Continuous mới so watchdog.
   - Tests: `test_dnse_ws_stream_runtime.py:454` boundary (gồm 11:30:00, 14:30:00 = Continuous, 11:30:01/14:30:01 = không Continuous) `test_phase_helper_matches_session_phase_boundaries`; `495` `test_watchdog_skips_preopen` (08:45, bước 60s, 10 vòng = đến 08:55, trong pre-open); `500` `test_watchdog_skips_lunch` (11:45, 60s*30 = 30 phút, đến 12:15, trong lunch); `505` `test_watchdog_skips_atc` (14:35, 60s*20 = 20 phút, đến 14:55, trong ATC); `438` `test_watchdog_timeout_on_no_frames` (09:20, Continuous, 601s => fire).

2. **Env cũ `DNSE_WS_WATCHDOG_SECONDS` map sang key mới + kiểm tra env thật trên staging:**
   - Loader DB fallback: `dnse_ws_stream.py:147-150` (map `watchdog_seconds` -> `data_watchdog_seconds` khi key mới vắng).
   - Loader env fallback: `dnse_ws_stream.py:172-177` (đọc `DNSE_WS_WATCHDOG_SECONDS` chỉ khi env mới không set; log deprecation; map sang key mới).
   - Default/sanitize: `dnse_ws_stream.py:56,165,185`.
   - Test: `test_dnse_ws_stream_config_session.py:55-78` (`default 600`, `db legacy fallback`, `db new wins`, `env new`, `env legacy fallback`, `env new wins over legacy`).
   - Staging thực tế: `NO_WATCHDOG_ENV` (container env) và không có trong `/opt/vninvest/compose*.env`/`.env*`.

3. **Đổi tên `_last_frame_ts` → `_last_data_frame_ts` toàn bộ usage:**
   - `dnse_ws_stream.py:734` (field), `748` (metric heartbeat), `842` (`_on_message` stamp), `947` (set on connect), `1062-1067/1121-1127` (watchdog + slide), `1195` (gap calc). `rg -n "_last_frame_ts" packages/core/backend/src/market_data/dnse_ws_stream.py` => không match.

4. **AST-gate bắt getattr/setattr literal/__dict__/vars/BinOp nối chuỗi + self-test 5 mẫu gieo vi phạm đỏ:**
   - Gate: `test_dnse_ws_stream_public_api.py:22-65` (`_fold_const_str` fold Constant/BinOp Add; `_is_dict_subscript_target` bắt `__dict__`/`vars()`; `find_private_api_violations` bắt attr, dynamic getattr/setattr/hasattr/delattr, dict-subscript, const/binop).
   - Self-test đỏ: `test_dnse_ws_stream_public_api.py:87-103` gồm `getattr-const`, `setattr-const`, `hasattr-const`, `dict-subscript`, `vars-subscript`, `string-concat` (`'_message' + '_handler'`), `getattr-concat`, `direct-attr`, `direct-on-tick`, `bare-const` (>= 5 mẫu yêu cầu, đều đỏ).
   - Control dương tính: `test_dnse_ws_stream_public_api.py:78-85`.
   - Gate chạy trên source thật + check no `3.11.0`: `test_dnse_ws_stream_public_api.py:73-107` => PASS.

5. **Baseline AC4 module mở rộng đo trước khi sửa:** đo trên VPS, image cũ `vninvest-core-api:cutover` (3.11.0), code baked, 6 module mở rộng (`data_ingest.tests.test_tasks data_ingest.tests.test_backfill_tasks market_data.tests.test_cafef_contract market_data.tests.test_cafef_fallback market_data.tests.test_cafef_importer market_data.tests.test_corporate_action_ingest`) => `Ran 72 tests in 76.149s`, `FAILED (failures=6, errors=1)` (cùng danh sách lỗi như GREEN AC4). Ghi nhận: đo trước khi chạy GREEN bằng code mới; code worktree đã có sửa nhưng baseline này dùng image/code baked cũ nên phản ánh baseline thật.

## Ghi chú / CHƯA CHẠY

- `market_data.tests.test_provider_routing` (nằm trong lệnh AC5 của plan) **CHƯA CHẠY trọn**: bị treo do network thật tới `kbbuddywts.kbsec.com.vn` timeout từ VPS (hạ tầng, không do slice). Guard AC5 (`test_vnbroker_company_source_guard`, 2 tests) PASS.
- Không deploy staging / không restart service / không push / không merge (theo lệnh).
- Dọn tạm VPS: đã DROP các DB `test_vn312_*` còn sót, xóa `/tmp/vn312work`, `/tmp/vn312build`, `/tmp/run_vn312*.sh`, `/tmp/vn312_*.txt`, tar, script tạm; đã `docker rmi vninvest-core-api:vn312test`.
