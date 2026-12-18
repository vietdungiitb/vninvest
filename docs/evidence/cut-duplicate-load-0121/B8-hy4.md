# B8 RE-AUDIT VERDICT (ghế 2) — CUT-DUPLICATE-LOAD-0121 (S6)

- Ngày: 2026-12-18
- Worktree: `D:\Mujoco Projects\wt\cut-duplicate-load-0121` · branch `feat/cut-duplicate-load-0121`
- HEAD audit: `9ad62a6d349d3ac84047cb1f09e709c692f9f8a1` · đối chiếu `git diff origin/dev`
- Heartbeat đầu phiên: OK (`node scripts/coord-claim.cjs heartbeat --slice CUT-DUPLICATE-LOAD-0121`)
- Phạm vi: chỉ đọc + tự chạy lại trên VPS. KHÔNG sửa source. Không đọc B8 của slot kia trước khi chốt.
- Đã đọc: `docs/PLAN_CUT_DUPLICATE_LOAD_0121.md`, `B4-consensus.md`, `gates.md`, B3 final verdicts (cả 2 ghế), toàn bộ `git diff origin/dev`.

## Identity

| Vai trò | Model#variant |
|---|---|
| coordinator | `opencode-go/muse-ember-1.1-free` |
| planner | `opencode-go/beam-contributor#max` |
| coder | `opencode-go/iceman-contributor-free` (highest-variant: none-available) |
| auditor (tôi, ghế 2) | `opencode/hy4-flash-free#high` |
| auditor còn lại (ghế 1) | `opencode/deepseek-v4.1-flash-free#max` |

## VERDICT: NEED_REVISION — 1 major (M1), 5 minor

**Cổng B8: KHÔNG đạt** (1 major mới). Không phải lỗi runtime/product; lỗi nằm ở 3 assertion test cũ chưa cập nhật theo kwarg bổ sung, vi phạm AC7 "không đỏ mới" trong regression matrix. Fix là 3 dòng test, không đổi source. Sau khi fix + chạy lại matrix, B8 có thể chuyển `AGREE`.

---

## M1 [MAJOR — gate-blocking] 3 test mới đỏ trong regression matrix do kwarg `force_session_override` bổ sung

So sánh cùng 1 lệnh, cùng image, cùng env, DB tạm riêng, chạy tuần tự (không synced cache giữa 2 lần):

| Bộ | Kết quả |
|---|---|
| Baseline `origin/dev` (`git archive origin/dev packages/core/backend`) | `Ran 87 tests ... FAILED (failures=9, errors=1)` |
| Green HEAD `9ad62a6d3` | `Ran 87 tests ... FAILED (failures=12, errors=1)` |

Hiệu = **+3 failure mới**, tất cả là mock assertion cũ chưa chấp nhận kwarg mới:

1. `packages/core/backend/src/data_ingest/tests/test_tasks.py:542` — `test_fetch_and_upsert_price_board_consumes_plan_items`: `Expected: materialize_symbol_snapshot_from_vnbroker(symbols=['ACB','FPT'])` / `Actual: ...(symbols=['ACB','FPT'], force_session_override=False)`. Nguồn: `data_ingest/tasks.py:1086`.
2. `packages/core/backend/src/data_ingest/tests/test_tasks.py:578` — `test_fetch_and_upsert_price_board_defaults_to_global_symbol_registry_when_symbols_missing`: cùng lỗi (`out_green3.log:154`).
3. `packages/core/backend/src/data_ingest/tests/test_views.py:70` — `test_trigger_price_board_creates_service_run_log`: `Expected: apply_async(kwargs={'service_run_log_id': 10}, countdown=0)` / `Actual: apply_async(kwargs={'service_run_log_id': 10, 'force_session_override': False}, countdown=0)` (`out_green3.log:264`). Nguồn: `data_ingest/views.py:257`.

Coder đã sửa đúng mẫu này ở `market_data/tests/test_global_symbol_planner.py:200` (`assert_called_once_with(symbols=['MWG'], force_session_override=False)`) nhưng **sót 3 chỗ trên**. `gates.md:49` đã ghi batch này `CHƯA XÁC NHẬN fully green` rồi vẫn đi tiếp — B8 bắt đúng điểm đó.

- **Impact:** AC7 (`PLAN:112,158-172`) yêu cầu regression matrix "không đỏ mới"; 3 test trong matrix (`test_tasks.py`, `test_views.py`) đỏ. Chặn merge theo cổng "TEST pass + 0 major".
- **Root cause:** kwarg bổ sung thêm vào call site nhưng mock assertion ở 3 test cũ không được cập nhật đồng bộ. Runtime đúng; chỉ sai kỳ vọng test.
- **Fix tối thiểu:** thêm `force_session_override=False` vào 3 `assert_called_once_with` ở `test_tasks.py:542,578`, và `'force_session_override': False` vào kwargs expected ở `test_views.py:70-73`. Không đổi source. Chạy lại đúng lệnh so sánh ở trên, kỳ vọng green3 chỉ còn 9 fail + 1 error (= baseline).
- **Priority:** P0 trước merge.

---

## Các finding nhỏ (không chặn merge, nhưng nên đóng)

- **m1 [Minor] Test plan §4 item 10 & 11 không có test:** 14 test mới (`test_cut_duplicate_load_0121.py`) gồm 4 helper gate + 2 price-board + 1 warm + 2 materializer + 3 lookback + 2 pick-latest. Không có test cho (10) manual force view→task và (11) planner parent status skipped/partial. Runtime đúng khi đọc code (xem mục Kiểm trọng tâm), nhưng thiếu regression lock. Đề xuất thêm 2 test.
- **m2 [Minor] AC9 thu hẹp "exception" thành "range rejection" không được ghi rõ trong evidence:** `PLAN:127` viết contingency cho "empty/exception"; `B4-consensus.md:16` thu hẹp thành "provider từ chối range". Probe (`gates.md:17-21`): VCI 24 rows OK; KBS `ConnectionError ... connect timeout=30` (timeout ở tầng kết nối, trước khi gửi range ⇒ không phải bằng chứng từ chối 30d); DNSE `Unsupported realtime source`. Vì vậy giữ 1-call 30d toàn cục là **chấp nhận được**, không cần contingency code lúc này. Rủi ro còn lại: nếu sau này provider thật sự từ chối range 30d bằng exception, code mới trả `None` cho mọi mã của provider đó và **mất** fallback `0/3/7` của code cũ (`vnbroker_adapter.py:670-695`). Đề xuất ghi rõ ghi rõ ngụ ý này này vào evidence + cân nhắc guard theo loại lỗi range khi có bằng chứng thật. Không phải blocker vì không có bằng chứng range-reject.
- **m3 [Minor] Bookkeeping skip ở views không dùng helper chuẩn:** `data_ingest/views.py:236-248` set `status='skipped'` trực tiếp, không set `finished_at`/`duration_seconds` như `_mark_run_log_finished` (`service_ops/tasks.py:199-217`). Không gây kẹt `queued` (status đã terminal), nhưng số liệu duration/SLO của run log skip thiếu. Đề xuất dùng helper cho nhất quán.
- **m4 [Minor — audit protocol] Selector trong brief sai:** `test_tasks.PriceBoardTaskTests` không tồn tại ở revision này; các class thật là `DataIngestBackfillTaskTests` (`test_tasks.py:30`), `IntradayVciFirstCircuitTests` (`:759`), `DailyHistoryRateLimitGuardTests` (`:981`). Đã chạy toàn module thay thế. Không phải lỗi code.
- **m5 [Note] Baseline regression matrix vốn đã đỏ 10 test** (9 fail + 1 error) — các lỗi có sẵn: `symbols_count` KeyError, page-size/row-count mismatch, per-symbol timeout flake, intraday accumulation, và set-order `fetch_price_board_snapshot(['SSI','VCI','VNM'])` vs expected `['VCI','VNM','SSI']` (`test_soc_tasks.py:256`, `out_green3.log:282`). Không quy cho slice này. Sau khi fix M1,AC7 "không đỏ mới" đạt; không đòi toàn matrix xanh.

---

## Số liệu tự chạy (VPS staging, DB tạm riêng, image `vninvest-core-api:cutover`)

Runbook: `docs/STAGING_VPS_RUNBOOK.md:421-475` (repo vninvest). Mount code tại `/app`, `-w /app/src`, `--entrypoint python /app/manage.py test ... --noinput`, network `vninvest-staging_vninvest_network`.

| # | Lệnh / nội dung | Kết quả tự chạy |
|---|---|---|
| 1 | Targeted 14 `data_ingest.tests.test_cut_duplicate_load_0121` | `Ran 14 tests in 0.257s / OK` (rc=0) |
| 2 | Regression A: `market_serving.tests.test_realtime_prefetch`, `test_vnbroker_materializer_reference`, `market_data.tests.test_circuit_v2`, `test_provider_budget`, `test_provider_metrics`, `test_global_symbol_planner`, `test_vnbroker_realtime_latest` | `Ran 127 tests in 11.845s / OK (skipped=39)` (rc=0). Coder ghi 141/1 fail ở `gates.md:43-47` vì gồm cả 14 test mới; tách riêng thì 127 OK — failure signature planner đã được sửa. |
| 3 | Regression B: `data_ingest.tests.test_tasks` (full module), `test_queue_recovery_slice_c`, `test_intraday_bar_no_partial_overwrite`, `data_ingest.tests.test_views` | Xem bảng so sánh M1: baseline 9F+1E, green 12F+1E ⇒ +3 mới. |
| 4 | Regression C: `service_ops.tests.test_scheduler_catalog` | `Ran 35 tests / OK` (rc nội tại test = 0; rc=1 của docker chỉ do teardown DB dính connect từ batch trước). |
| 5 | Regression D: `service_ops.tests.test_soc_tasks` | `Ran 38 tests / FAILED (failures=1)` — set-order, có sẵn ở baseline. |
| 6 | `manage.py check` | rc=0 · `System check identified no issues (0 silenced).` |
| 7 | Mutation (xóa gate): copy code → đổi `_session_allows()` thành `return True` → chạy lại 14 test | `Ran 14 ... FAILED (failures=3, errors=1)` (rc=1). Chết đúng 4 test: `test_price_board_skips...`, `test_warm_skips...`, `test_session_allows_flag_on_outside_window`, `test_materializer_skips_live_rest...`. Chứng minh gate test có ý nghĩa, không phải test rỗng. Mutation chạy DB riêng `cutdup0121_b8hy4_mut`, không ảnh hưởng batch chính. |

Ghi chú: các `OperationalError: database "test_cutdup0121_b8hy4" is being accessed by other users` ở `gates.md:49` và lần chạy đầu của tôi làartifact teardown của batch regression A (executor thread để lại 2 connection), không phải failure của test. Đã chạy lại sạch bằng DB tạm mới cho so sánh baseline/green.

## Kiểm trọng tâm vận hành (đọc code thật + test)

| # | Trọng tâm | Bằng chứng | Kết quả |
|---|---|---|---|
| 4a | Gate ngoài phiên có chặn nhầm EOD/fallback DB? | `vnbroker_materializer.py:196-209` chỉ nhánh `live_snapshots`/`live_rest_skipped`; `:212-223` vẫn query DailyPrice; `:257-266` fallback DB; `:301-306` `market_status=CLOSED`, `stale=True` khi không có live. Test `test_materializer_skips_live_rest_outside_session_but_keeps_fallback` (`:143-161`) xanh, snapshot price=101 từ DailyPrice. | **Đạt** — chỉ chặn live REST, EOD/fallback nguyên vẹn, S2 không bịa dữ liệu live. |
| 4b | Parent ServiceRunLog skip hết → skipped/partial, không success/kẹt queued | `global_symbol_planner.py:348-366`: `session_skipped_count`, `executed_count`; all-skip → `skipped`, mixed → `partial`. `data_ingest/tasks.py:2469-2479` map qua `_mark_run_log_finished` (`service_ops/tasks.py:199-217`), luôn ghi terminal status. | **Đạt** (thiếu test lock — xem m1). |
| 4c | Manual force xuyên tới materializer | `views.py:223,229,257` → `tasks.py:1034,1086` → `vnbroker_materializer.py:198-200`. Test `test_materializer_force_bypasses_live_rest_gate` (`:163-184`) xanh: `batch_mock.assert_called_once()`, price=105. Beat không truyền force. | **Đạt** (thiếu test view→task — xem m1). |
| 4d | Lookback 1-call `today-30d`, empty invariant S2 | `vnbroker_adapter.py:670-695`: 1 `acquire_provider_budget`, 1 `history(start=today-30d, end=today)`, empty/exception → `None` + `record_provider_failure`. 3 test `:188-238` xanh (call_count=1, budget=1, fail recorded). | **Đạt** — fixture parity đúng, provider trả rỗng không tạo dữ liệu giả. |
| 4e | Tắt từng flag khôi phục 24/7 đúng gate | `realtime_prefetch.py:169-195`: `_session_gate_enabled` (explicit false → False), `_session_allows = not enabled OR window_open`; 4 flag độc lập. `settings.py:24-28` đặt `TESTING` theo `sys.argv` ⇒ gate default off trong test, không phụ thuộc wall-clock. Test `:27-56` xanh. | **Đạt**. |

## AC9 — đánh giá kết luận probe

Đồng ý với kết luận của coder (`gates.md:16-21`): VCI chấp nhận 30d (24 rows); KBS là connect-timeout tầng TCP (không phải range rejection); DNSE không được adapter path hỗ trợ. **Không có bằng chứng provider từ chối range 30d** ⇒ giữ 1-call 30d toàn cục, **không cần contingency code ngay**. Rủi ro còn lại và đề xuất ghi rõ: xem m2. Không chặn merge.

## Teardown

- 8 DB tạm đã DROP WITH (FORCE): `cutdup0121_b8hy4`, `_mut`, `_base`, `_g2` và 4 `test_*` tương ứng.
- Kiểm tra sau dọn: `NO_CUTDUP_DB_REMAIN`, `NO_TMP_DIR_REMAIN` (`/tmp/cutdup-b8hy4`, tar.gz đã xóa; script dọn cũng tự xóa).
- Không container/image nào được tạo mới; chỉ dùng image có sẵn `vninvest-core-api:cutover` qua `docker run --rm`.

## Kết luận

Runtime/product đúng trên cả 5 trọng tâm vận hành; targeted 14 xanh; mutation có sức; `manage.py check` xanh. **NEED_REVISION** chỉ vì M1: 3 assertion test cũ chưa theo kịp kwarg `force_session_override=False` (`test_tasks.py:542,578`, `test_views.py:70`) làm regression matrix có 3 failure mới so với baseline. Fix 3 dòng test + chạy lại lệnh so sánh; không cần đổi source. Sau đó B8 chuyển `AGREE`.
