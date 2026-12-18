# B8 RE-AUDIT (ghế thay thế) — CUT-DUPLICATE-LOAD-0121 (S6)

- Ngày: 2026-12-18
- Worktree: `D:\Mujoco Projects\wt\cut-duplicate-load-0121` · nhánh `feat/cut-duplicate-load-0121`
- HEAD audit: `68ae6387456f5ae03de31adf70423df34350df5d` (code `9ad62a6d3` + fix test M1) · đối chiếu `origin/dev` = `a5baffd3d`
- Heartbeat đầu phiên: OK — `node scripts/coord-claim.cjs heartbeat --slice CUT-DUPLICATE-LOAD-0121` (rc=0)
- Phạm vi: chỉ đọc + tự chạy kiểm chứng trên VPS staging; KHÔNG sửa source. Chỉ đọc `B8-hy4.md` để biết nội dung M1; toàn bộ số liệu dưới đây do tôi tự chạy, không tái dùng số của hy4.

## Identity

| Vai trò | Model#variant |
|---|---|
| coordinator | `opencode-go/muse-ember-1.1-free` |
| planner | `opencode-go/beam-contributor#max` |
| coder | `opencode-go/iceman-contributor-free` (highest-variant: none-available) |
| auditor (tôi, ghế thay thế) | `opencode-go/subq-savant-1.4-free#max` |
| auditor còn lại | `opencode/hy4-flash-free#high` (đã verdict NEED_REVISION trên HEAD cũ `9ad62a6d3`) |
| ghế 1 (hỏng) | `opencode/deepseek-v4.1-flash-free#max` — hết quota giữa chừng, không có verdict |

## VERDICT: AGREE + reservation

M1 của vòng B8 trước đã được đóng thật trên HEAD hiện tại; tôi không tìm thấy blocker/major mới. Reservation (đều minor, không chặn merge): r1–r3 thiếu test lock, r4 rủi ro còn lại của AC9, r5 AC5b chưa chạy (defer B9 theo B4).

## M1 đã đóng (tự xác nhận)

- 3 test được sửa (`test_tasks.py:542,578`, `test_views.py:70-73`) chạy riêng với `-v 2`: cả 3 `... ok`; `Ran 3 tests ... OK`.
- Batch 49 test (4 module, xem bảng dưới): tập FAIL/ERROR của HEAD **giống hệt** baseline `origin/dev` (`diff` rỗng; mỗi bên 8F+1E). Không còn 3 assertion cũ đỏ.
- rc=1 ở lần chạy riêng 3 test là do Django teardown race `database "test_cutdup0121_b8subq" is being accessed by other users` (artifact, summary `OK` đã in trước đó), không phải test fail.

## Số liệu tự chạy (VPS staging, image `vninvest-core-api:cutover`, DB tạm riêng)

Runbook: `docs/STAGING_VPS_RUNBOOK.md:421-475`. Mount `/app` = `packages/core/backend`, `-w /app/src`, `--entrypoint python /app/manage.py test ... --noinput`, network `vninvest-staging_vninvest_network`, DB tạm trên `vninvest-core-db`.

| # | Lệnh / nội dung | Kết quả tự chạy | rc |
|---|---|---|---|
| 1 | Batch 4 module trên HEAD: `data_ingest.tests.test_tasks data_ingest.tests.test_queue_recovery_slice_c data_ingest.tests.test_intraday_bar_no_partial_overwrite data_ingest.tests.test_views` | `Ran 49 tests in 11.970s` · `FAILED (failures=8, errors=1)` | 1 |
| 2 | Cùng lệnh trên baseline `git archive origin/dev` | `Ran 49 tests in 11.751s` · `FAILED (failures=8, errors=1)`; `diff` tập FAIL/ERROR = rỗng | 1 |
| 3 | Targeted 14: `data_ingest.tests.test_cut_duplicate_load_0121` | `Ran 14 tests in 0.280s` · `OK` | 0 |
| 4 | Mutation lookback: copy cây HEAD, đè `vnbroker_adapter.py` bản `origin/dev` (vòng lặp `(0,3,7,30)` — grep xác nhận đã áp), chạy `RealtimePriceLookbackTests` | `Ran 3 tests` · `FAILED (failures=2)` — đỏ đúng `test_no_retry_on_empty`, `test_no_retry_on_exception` | 1 |
| 5 | `market_serving.tests.test_realtime_prefetch market_data.tests.test_global_symbol_planner` | `Ran 25 tests in 10.796s` · `OK` | 0 |
| 6 | `manage.py check` | `System check identified no issues (0 silenced).` | 0 |

Ghi chú trung thực về con số "87": `B8-hy4.md` ghi "87 tests / 9F+1E" nhưng không ghi lệnh. Tập module hy4 nêu trong doc có đúng **49** test ở revision này (đếm `def test_`: test_tasks 32 + test_queue_recovery_slice_c 11 + test_intraday_bar_no_partial_overwrite 4 + test_views 2). Tôi chạy đúng tập đó trên cả baseline và HEAD; kết luận AC7 dựa trên **danh tính test đỏ**, không dựa con số 87.

## Kiểm 5 ràng buộc B4 (code + test)

| Ràng buộc | Bằng chứng | Kết quả |
|---|---|---|
| 1. Shard wrapper TESTING-off riêng | `realtime_prefetch.py:533` dùng `_session_allows('TICKER_PREFETCH_SHARD_SESSION_ONLY')`; `_session_gate_enabled` TESTING default off, test `test_cut_duplicate_load_0121.py:33-43` phủ cả flag shard; legacy `_in_trading_session` vẫn đọc `TICKER_PREFETCH_SESSION_ONLY`; 5 test shard + 4 test session cũ xanh trong batch 25. Probe tay (flag=true, window đóng) trả `{'status': 'skipped_offhours', ...}`. | Đạt về code; **thiếu test lock**: B4 yêu cầu "test gate shard mới explicit bật flag + mock ngoài phiên ⇒ skipped_offhours" — không có trong repo (**r1**) |
| 2. Force views→task→materializer | `views.py:222,229,257` parse `?force`, ghi `input_summary`, truyền kwarg; `tasks.py:1086` truyền xuống; `vnbroker_materializer.py:197-208` bypass gate khi force. `test_materializer_force_bypasses_live_rest_gate` xanh (batch 14). | Đạt về code; thiếu test `?force=true` ở view→task và test task truyền force xuống materializer (**r2**) |
| 3. Công thức gate | `realtime_prefetch.py:194-199`: `allowed = not _session_gate_enabled(flag) or _session_window_open(now)`; 4 test helper xanh (flag off, flag on trong/ngoài, TESTING default off). | Đạt; truth table mới phủ 4/8 tổ hợp mà plan §4 item 2 đòi (**r3**) |
| 4. Legacy prefetch | `_in_trading_session` giữ nguyên semantics (env `TICKER_PREFETCH_SESSION_ONLY` → `DEFAULT_SESSION_ONLY` → window); 4 test session cũ xanh. | Đạt |
| 5. AC9 kết luận probe | `gates.md:16-21`: VCI 30d OK (24 rows); KBS connect-timeout 30s (tầng TCP, không phải range rejection); DNSE adapter unsupported. Code mới: empty/exception → `None` + record failure, không fallback 0/3/7 (`vnbroker_adapter.py:670-695`). | Chấp nhận kết luận giữ 1-call; **reservation**: chỉ VCI xác minh được 30d (**r4**) |
| AC5b | Cần đo trên staging sau deploy | CHƯA CHẠY — đúng thỏa thuận defer B9 (**r5**) |

## Finding còn lại (đều minor/note, không chặn merge)

- **r1 [Minor]** Thiếu test cho nhánh shard gate mới (B4 c1 yêu cầu tường minh). Hành vi đã được kiểm tay, nhưng không có regression lock; nếu ai xoá early-return, 5 test shard hiện hữu vẫn xanh vì TESTING default off.
- **r2 [Minor]** Thiếu test đầu-cuối `?force=true` (view→task→materializer) và test `force_session_override=True` được truyền từ task; `test_views.py` mới chỉ phủ default `False`.
- **r3 [Minor]** Truth table 8 tổ hợp (plan §4 item 2) mới phủ 4 trường hợp; thiếu explicit `true`/`false` dưới TESTING và default production.
- **r4 [Reservation]** AC9 chỉ xác minh được VCI. KBS timeout ở tầng kết nối nên không có bằng chứng về range 30d; DNSE không hỗ trợ ở adapter path. Nếu sau này provider thật sự từ chối range bằng exception, code mới trả `None` và mất fallback `0/3/7` cũ cho provider đó.
- **r5 [Note]** AC5b (req/h staging) CHƯA CHẠY — B4 đã thống nhất defer sang B9; không phải lỗi của slice.
- **r6 [Minor]** `views.py:234-248` nhánh skip set `status='skipped'` trực tiếp, không set `finished_at`/`duration_seconds` như `_mark_run_log_finished`; không gây kẹt `queued` nhưng thiếu số liệu duration/SLO.

## Teardown

- `DROP DATABASE ... WITH (FORCE)`: `cutdup0121_b8subq`, `_base`, `_mut` + 3 `test_*` tương ứng (6 DB) — kiểm tra lại `pg_database LIKE '%cutdup%'` = rỗng.
- `rm -rf /tmp/cutdup-b8subq` → `NO_TMP_REMAIN`.
- Không tạo container/image mới: mọi lần chạy dùng `docker run --rm` với image có sẵn `vninvest-core-api:cutover`.

## Kết luận

M1 đóng; targeted 14 xanh; mutation có sức (2 test đỏ đúng khi revert lookback); batch 49 test không đỏ mới so baseline; `manage.py check` xanh; 5 ràng buộc B4: code đạt, còn thiếu test lock (r1–r3) và reservation AC9 (r4). Không có blocker/major ⇒ **AGREE + reservation**.