# B8 verdict — VN-BROKER-312-UPGRADE-1219 (beam, ghế 2)

**Slice:** `VN-BROKER-312-UPGRADE-1219` · **Plan:** `docs/PLAN_VN_BROKER_312_UPGRADE_1219.md` · **Worktree HEAD:** `90ea85822` · **Ngày audit:** 2026-12-19.
**B3 r2 (beam):** `B3-beam-r2.md` @ `4d6761ca8` (AGREE+reservation, 0 blocker/0 major).
**B4 consensus:** `B4-consensus.md` @ `168e0662a` (PASS vào B6, ràng buộc 5 mục).
**Gates worker:** `gates.md` (HEAD base `168e0662a`, worker `opencode-go/iceman-contributor-free`).

## Identity

- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode-go/subq-savant-1.4-free#max`
- coder: `opencode-go/iceman-contributor-free` (highest-variant: none-available)
- auditor 1 (ghế 1): `opencode/subq-savant-1.4-free#max`
- auditor 2 (bản này): `opencode-go/beam-contributor#max`
- Nguồn kiểm: code thật vninvest (worktree) + VPS staging `root@14.225.255.47` (BatchMode) + vnbroker 3.12.0 trong image test. Không đọc verdict B8 slot kia.

## Verdict

**PASS** — 0 blocker, 0 major (live DNSE thứ Hai không tính). 0 đỏ mới so baseline; mutation gate bắt vi phạm; teardown VPS xác nhận.

## Số liệu tự chạy / đối chiếu gates

1. **Verify vnbroker 3.12.0 trong container test**
   - Image: `vninvest-core-api:vn312test` (build từ `cutover` + `pip install --no-cache-dir vnbroker==3.12.0`, exit 0).
   - `docker run --rm --entrypoint python vninvest-core-api:vn312test -c "import vnbroker; print(vnbroker.__version__)"` => `3.12.0` (gates.md:15).
   - PyPI: `python -m pip index versions vnbroker` => LATEST 3.12.0 (gates.md:14).

2. **Targeted 5 module S3 (59 tests)**
   - Lệnh gates.md:27.
   - Kết quả: `Ran 59 tests in 0.985s` / `OK` / exit 0 (gates.md:28).
   - Bao gồm prodpath `test_real_client_data_frame_reaches_service_writer`: control frame (`pong`) => `captured == []`, `_last_data_frame_ts` không đổi; data frame => writer nhận `symbol/price/volume/source` + `_last_data_frame_ts > 0` (prodpath.py:68-92). Khớp hành vi 3.12.0 (`websocket.py:467-474` control tách trước `_dispatch_data` `:542-556`).

3. **AC4 full suite (290 tests)**
   - Kết quả: `Ran 290 tests in 88.840s` / `FAILED (failures=6, errors=1, skipped=40)` / exit 1 (gates.md:36).
   - 6 FAIL + 1 ERROR giống hệt baseline image cũ 3.11.0 (gates.md:37-38) => **0 đỏ mới**.
   - Baseline module mở rộng (6 module, 72 tests) đo trước khi sửa: `FAILED (failures=6, errors=1)` cùng danh sách (gates.md:68, B4 #5).

4. **manage.py check**
   - `System check identified no issues (0 silenced).` / exit 0 (gates.md:32).

5. **AC5 company/financials guard**
   - `PROVIDER_ROUTING_V2_ENABLED=true ... test_vnbroker_company_source_guard` => `Ran 2 tests in 0.420s` / `OK` / exit 0 (gates.md:42).
   - Guard test patch façade `vnbroker.api.company.Company` / `vnbroker.api.financial.Finance` (call path thật của adapter `vnbroker_adapter.py:1863-1864`/`:1996-1997`), không patch `ProviderRegistry` (kế hoạch ban đầu) vì adapter gọi façade trực tiếp; stub DNSE không bị instantiate, KBS mock trả data; chain `_company_domain_chain(None, 'company'/'financials')` không chứa DNSE (provider_routing.py:25-26 KBS→VCI, DNSE forbidden). Test 2: source='DNSE' tường minh vẫn không instantiate stub.
   - `test_provider_routing` CHƯA CHẠY trọn do network timeout tới `kbbuddywts.kbsec.com.vn` (hạ tầng, không do slice) — ghi nhận, không tính blocker (gates.md:72).

6. **Watchdog theo pha**
   - Helper `ws_continuous_trading_open()` (`dnse_ws_stream.py:223-242`) biên ICT 09:15:00-11:30:00 và 13:00:00-14:30:00 (gồm cả 11:30:00/14:30:00) — khớp `session_phase.py:57-62` (`CONTINUOUS`).
   - Async pump `:1045`, sync pump `:1148`: ngoài Continuous => `_last_data_frame_ts = now` (trượt mốc); trong Continuous mới so watchdog 600s.
   - Tests phase: `test_phase_helper_matches_session_phase_boundaries` (gồm 11:30:00/14:30:00 = Continuous, 11:30:01/14:30:01 = không Continuous), `test_watchdog_skips_preopen`, `test_watchdog_skips_lunch`, `test_watchdog_skips_atc`, `test_watchdog_timeout_on_no_frames` (09:20 Continuous, 601s => fire) — nằm trong 59 tests OK.
   - Env cũ: loader DB fallback `:147-150` (`watchdog_seconds` -> `data_watchdog_seconds`), env fallback `:172-177` (`DNSE_WS_WATCHDOG_SECONDS` chỉ khi env mới không set, log deprecation). Staging thực tế: `NO_WATCHDOG_ENV` và không có trong compose env (gates.md:11-12, 57).

7. **AST-gate**
   - `find_private_api_violations` (`test_dnse_ws_stream_public_api.py:22-65`) bắt: Attribute forbidden, dynamic getattr/setattr/hasattr/delattr với hằng chuỗi (fold Constant/BinOp Add), Subscript vào `__dict__`/`vars()`, Constant/BinOp nối chuỗi.
   - Self-test 10 mẫu gieo vi phạm đều đỏ (`:87-103`), control dương tính 0 (`:78-85`), source thật 0 (`:73-77`); no `3.11.0` literal (`:104-107`).
   - Mutation tự chạy (local, extract hàm gate): clean source => 0 vi phạm; thêm `client._message_handler = x` => 1; thêm `NAME = '_message' + '_handler'; getattr(client, NAME)` => 1. Gate bắt vi phạm. (script `mut_check.py`, không sửa source.)

8. **Rename `_last_frame_ts` → `_last_data_frame_ts`**
   - `rg -n "_last_frame_ts"` trên `dnse_ws_stream.py` => không match (gates.md:60). Field `:734`, metric `:748`, stamp `:842`, connect `:947`, watchdog `:1062-1067/1121-1127`, gap `:1195`.

9. **Diff ngoài SCOPE**
   - `git diff --name-status origin/dev` chỉ gồm: requirements.txt, dnse_ws_stream.py, 4 test file S3, public_api test (MỚI), guard test (MỚI), plan, evidence, claims. Không file lạ trong src. (đã kiểm tra.)

## Teardown VPS (gates.md:74)

- DROP các DB `test_vn312_*` còn sót; xóa `/tmp/vn312work`, `/tmp/vn312build`, script/tar tạm; `docker rmi vninvest-core-api:vn312test`. Xác nhận trong gates.md.

## CHƯA CHẠY / không tính cổng

- `market_data.tests.test_provider_routing` (lệnh AC5 đầy đủ) bị treo do network thật tới `kbbuddywts.kbsec.com.vn` timeout (hạ tầng, không do slice). Guard AC5 (2 tests) PASS. Ghi nhận.
- Live DNSE tick/probe/soak giữ nguyên CHƯA CHẠY, lịch thứ Hai 2026-12-21 (không tính cổng theo owner).
- Không deploy staging, không restart service, không push, không merge (theo lệnh).

## Kết luận

B8: PASS. 0 blocker + 0 major. AC1-AC4/AC6/AC7 đạt; AC5 guard đạt (provider_routing CHƯA CHẠY do hạ tầng, ghi nhận). Mutation gate bắt vi phạm. Teardown VPS xác nhận. Live thứ Hai giữ nguyên như S3/S7.

---

*Auditor ghế 2 — `opencode-go/beam-contributor#max` — chỉ đọc + chạy kiểm chứng, không sửa source.*
