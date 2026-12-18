# B3 r2 VERDICT — CUT-DUPLICATE-LOAD-0121 (auditor: subq-go)

> Slice `CUT-DUPLICATE-LOAD-0121` · branch `feat/cut-duplicate-load-0121` · worktree `D:\Mujoco Projects\wt\cut-duplicate-load-0121`
> Đối tượng: `docs/PLAN_CUT_DUPLICATE_LOAD_0121.md` @ `a6f02a951` (revision B3 vòng 1; plan gốc `ccc29ad5e`)
> Đã đọc verdict vòng 1: của tôi `B3-subq-go.md` (`ad6ff49c0`) + ghế kia `B3-subq-oc.md` (`f00cdbdfd`).
> Ngày: 2026-12-18 · Chế độ: chỉ đọc + viết verdict (không sửa source, không chạy test/gate)

## Identity

| Vai trò | Model |
|---|---|
| coordinator | `opencode-go/muse-ember-1.1-free` |
| planner (tác giả plan) | `opencode-go/beam-contributor#max` |
| coder dự kiến | `opencode-go/iceman-contributor-free` (highest-variant: none-available) |
| auditor này | `opencode-go/subq-savant-1.4-free#max` |
| auditor còn lại | `opencode/subq-savant-1.4-free#max` |

## VERDICT: NEED_REVISION

Revision đóng được phần lớn objection vòng 1 (materializer path, AC3 fail-before, AC5a/AC5b, AC7 matrix, staging protocol) nhưng **mở lại 5 lỗi**, trong đó O1 là lỗi logic trong chính spec flag mới. Không có blocker kiểu REJECT; sửa được trong 1 vòng.

---

## 1. Bảng đóng / mở

| Nguồn | Objection | Trạng thái r2 |
|---|---|---|
| go O1 | shard gate + TESTING default làm đỏ test shard | **MỞ (O1-r2)** — công thức `AND` đảo nghĩa "flag off ⇒ allow", mâu thuẫn plan:82; đổi default TESTING của `TICKER_PREFETCH_SESSION_ONLY` sang off làm đỏ thêm test session cũ |
| go O2 | gate sớm kẹt `ServiceRunLog` | **ĐÓNG một phần** — §1.6 bookkeeping đúng và khả thi (`service_ops/models.py:184-191` có status `skipped`; `service_ops/tasks.py:199-217` set `finished_at`); còn O2-r2 cho force path |
| go O3 | AC5 không đo được lookback | **ĐÓNG** — AC5a assert `history.call_count`/`acquire_provider_budget.call_count`; AC5b key literal + control + tuổi cửa sổ; AC3 fail-before empty×3→non-empty; còn minor đo |
| go O4 | claim thiếu `market_serving/**` | **ĐÓNG một phần** — claim trên `origin/vnsc-claims` đã amend (9 files, có `market_serving/**`, `startedAt 2026-12-18T03:55Z`); còn O4-r2: `admin_ops/**` vẫn thiếu, plan:118 viết trạng thái cũ |
| oc O1 | thiếu đường materializer thứ ba | **ĐÓNG** — §1.1 gate đúng chỗ live REST (`vnbroker_materializer.py:196-197`), giữ DailyPrice fallback (`:245-257`) |
| oc O2 | flag không độc lập | **MỞ một phần (O1-r2)** |
| oc O3 | AC3 không fail-before | **ĐÓNG** |
| oc O4 | AC5 không đo được | **ĐÓNG** (minor: control key còn circular) |
| oc O5 | AC7 thiếu file/lệnh/baseline | **ĐÓNG** — 12 suite, baseline pin `ccc29ad5e`, lệnh VPS §12.3; minor: thiếu `test_queue_recovery_snapshot_bulk.py` |
| oc O6 | run log 24/7 | **ĐÓNG một phần** (như go O2) |
| oc O7 | staging verify/teardown | **ĐÓNG một phần** — §5 có deploy/verify/teardown; còn O5-r2 (deploy sai branch) + minor health URL |
| oc O8 | trùng hydrate trong phiên | **ĐÓNG** — defer ghi §9:206 |
| oc O9 | claim | **ĐÓNG một phần** (O4-r2) |
| oc O10 | patch target / test flag | **ĐÓNG một phần** — plan:59 yêu cầu set flag trước khi patch; còn test cũ 250-260 chưa xử lý (O1-r2) |
| oc O11 | 30 ngày chưa chứng minh | **ĐÓNG** — staging probe §9:202 + §1.3:65 |
| oc O12 | AC2/AC6/AC8 mơ hồ | **ĐÓNG một phần** — AC2 số vàng, AC6 test plan #5, AC8 flags shell; health URL sai (minor) |
| oc O13 | biên tập | **ĐÓNG** — L-M02 sửa đúng, AC1 hết rác, AUDIT_LEDGER wording §3:116 |

Citation mới đã mở lại trong r2: `settings.py:656-661` (materializer beat 300s) ĐÚNG; `materializers.py:25-46` ĐÚNG; `vnbroker_materializer.py:142,196-197,245-257` ĐÚNG; `service_ops/tasks.py:1082-1204,350-361` ĐÚNG; `test_queue_recovery_slice_c.py:17-90`, `test_intraday_bar_no_partial_overwrite.py:146-164` ĐÚNG; `STAGING_VPS_RUNBOOK.md:186-190,223,421-475` ĐÚNG.

---

## 2. Objections còn mở

### O1-r2 [Major] Công thức `_in_trading_session = _session_gate_enabled(flag) AND _session_window_open(now)` đảo nghĩa rollback và làm đỏ test hiện hữu

- Plan:48 định nghĩa `_in_trading_session(...) = _session_gate_enabled(flag_env) and _session_window_open(now)`. Plan:57 nói env None ⇒ TESTING off. Plan:82 lại nói "set flag false ⇒ `_session_gate_enabled(flag)` false ⇒ helper trả `True`" — **mâu thuẫn trực tiếp với `AND`**.
- Hành vi hiện tại là chuẩn rollback: `realtime_prefetch.py:151-152` `if not session_only: return True` (gate tắt ⇒ cho chạy). Công thức `AND` biến "tắt gate" thành "chặn" — rollback production (flag false) sẽ dừng tải thay vì khôi phục 24/7.
- Đổi default TESTING của `TICKER_PREFETCH_SESSION_ONLY` từ on sang off cũng đổi hành vi test hiện hữu:
  - Với `AND`: 5 test shard (`test_realtime_prefetch.py:290,372,396,405,439`) đỏ vì shard skip; warm tests (`test_queue_recovery_slice_c.py:36,64,80,90`), materializer bulk tests (`test_queue_recovery_snapshot_bulk.py:44-91`) cũng đỏ vì task skip.
  - Với nghĩa đúng (`OR not-enabled`): shard/warm/materializer xanh, nhưng `test_session_gate_offhours` (`:254-256`) và `test_session_gate_weekend` (`:258-260`) đỏ vì gate tắt ⇒ helper trả True; trong khi `test_session_gate_in_session` (`:250-252`) đỏ nếu giữ `AND`.
  - Không tồn tại lựa chọn nào giữ nguyên cả 2 nhóm test mà không sửa test cũ. Plan:59 khẳng định "5 test shard vẫn xanh" chỉ đúng với nghĩa OR, và không nhắc 3 test session cũ.
- **Sửa tối thiểu:** giữ `_in_trading_session` nguyên hành vi cũ (không rewire), thêm `_session_allows(flag_env, now=None) = (not _session_gate_enabled(flag_env)) or _session_window_open(now)` cho các gate MỚI; hoặc nếu rewire thì dùng đúng OR và cập nhật `test_session_gate_*` set flag tường minh. Truth table phải phủ: flag off ⇒ allow (mọi thời điểm), flag on + ngoài giờ ⇒ skip, flag on + trong giờ ⇒ allow, TESTING default off.

### O2-r2 [Major] Manual force đặt lên view đã bị decommission (410) và không xuyên xuống task/materializer

- Plan:91 và SCOPE plan:113 sửa `vninvest_core/contracts/admin_ops/views.py:1935-1972,2349-2352` cho `?force=true`. Nhưng toàn bộ `/api/admin-ops/*` trả **410 GONE**: `vninvest_core/urls.py:75-76` (`re_path(r'^api/admin-ops/.*$', admin_ops_gone)`), và `admin_ops.urls` không được include ở đâu (grep toàn repo: 0 match). View này không reachable ⇒ force path là dead code.
- Manual trigger thật đang reachable là `data_ingest/views.py:231` (`trigger/price-board` dưới `/core/v1/`, tạo `ServiceRunLog` queued rồi enqueue) — plan không định nghĩa force/skip cho path này.
- Kể cả nếu view reachable: force chỉ bypass gate ở view. Task `fetch_and_upsert_price_board` (AC1 gate ở task) và materializer live-REST gate vẫn skip vì không có tham số force nào được truyền xuống (`data_ingest/tasks.py:1069` gọi `materialize_symbol_snapshot_from_vnbroker(symbols=symbols)` không có force). Force sẽ bị vô hiệu.
- **Sửa:** bỏ admin_ops khỏi SCOPE (dead), định nghĩa manual behavior ở `data_ingest/views.py`; nếu muốn force thật thì phải có kwarg `force_session_override` xuyên task → materializer và test cho cả 2 tầng; ghi audit trail trong run log.

### O3-r2 [Major] Planner pre-check chỉ dùng `_session_window_open()` nên bỏ qua flag ⇒ rollback không khôi phục path planner

- Plan:90 pre-check `_session_window_open()` trước child log. Đây là check **thời gian thuần**, không đọc flag. §6 plan:175 hứa flag false ⇒ hành vi 24/7 cũ. Với planner 30s (`service_ops/tasks.py:1082-1204` → `global_symbol_planner.py:186-236`), dù set cả 3 flag false, ngoài phiên planner vẫn skip ⇒ rollback không thật.
- Thêm nữa plan:90 chỉ nói append `execution_results` status skipped; status tổng của parent vẫn được tính `success` nếu `summary['failed']==0` và `plan_items` non-empty (`global_symbol_planner.py:316-323`) ⇒ báo xanh cho run không làm gì.
- **Sửa:** pre-check phải dùng cùng helper flag-aware (`_session_allows('PRICE_BOARD_SESSION_ONLY')`/`WARM_...`), và định nghĩa status parent là `skipped` khi mọi item bị skip.

### O4-r2 [Major] Claim đã amend `market_serving/**` nhưng chưa có `admin_ops/**`; plan:118 còn ghi trạng thái cũ

- Claim `origin/vnsc-claims:CUT-DUPLICATE-LOAD-0121` hiện có 9 files gồm `packages/core/backend/src/market_serving/**` (đã verify JSON, `startedAt 2026-12-18T03:55:21Z`) ⇒ phần O4 vòng 1 cho market_serving ĐÃ ĐÓNG.
- Nhưng SCOPE plan:113 chạm `vninvest_core/contracts/admin_ops/views.py` — không nằm trong claim ⇒ pre-commit vẫn chặn.
- Plan:118 viết "Claim amendment (coordinator, trước B6)... hiện claim chỉ có config/**, data_ingest/**, market_data/**" — stale: amendment đã xảy ra, và danh sách cũ thiếu market_serving.
- **Sửa:** thêm `vninvest_core/contracts/admin_ops/**` vào claim (nếu giữ path này), hoặc bỏ path khỏi SCOPE (xem O2-r2); cập nhật plan:118 theo trạng thái thật.

### O5-r2 [Major] Protocol staging deploy sai branch: mặc định deploy `dev`, không phải `feat/cut-duplicate-load-0121`

- Plan §5:155-156 push branch, tạo worktree `/tmp/...`, rồi `bash /opt/vninvest/scripts/deploy-staging.sh`. Script: `APP_DIR=/opt/vninvest` (`:12`), `REPO_BRANCH=${REPO_BRANCH:-dev}` (`:13`), `cd "$APP_DIR"` (`:27`), `git fetch/checkout/pull "$REPO_BRANCH"` (`:136-139`). Không set `REPO_BRANCH` ⇒ staging chạy `dev`, không chứa slice ⇒ AC5b/AC8 đo trước/sau trên cùng code ⇒ bằng 0 giả hoặc kết luận sai.
- Worktree `/tmp/wt-...` chỉ phục vụ BE test suite (§12.3), không phải nguồn deploy.
- **Sửa:** `REPO_BRANCH=feat/cut-duplicate-load-0121 bash scripts/deploy-staging.sh` (hoặc merge vào dev trước khi đo), ghi rõ thời điểm restore `dev` sau đo; thêm bước verify commit đang chạy khớp sha trước khi lấy số.

---

## 3. Điểm nhỏ mới / còn lại

- **M1-r2** — Plan §5:157 dùng `http://127.0.0.1:8080/api/core/v1/health`; route thật là `core/v1/health` ở root (`vninvest_core/urls.py:53-54`), hoặc dùng `/api/health/` như `scripts/deploy-staging.sh:46-51`. URL hiện tại 404.
- **M2-r2** — Control key AC5b (§5:169) chưa thật sự độc lập: ghi và đọc cùng một đường `cache.*` thì cả hai cùng double-prefix và control vẫn PASS trong khi key metric thật đọc ra `None`. Control đúng: ghi key thô bằng redis-cli, đọc bằng đường script; hoặc so 1 key metric thật qua cả 2 đường (redis-cli vs script) phải bằng nhau.
- **M3-r2** — §5:164-168 liệt kê key `VCI`/`KBS`, nhưng source thật trên staging lấy theo preferred provider (`realtime_prefetch.py:560-581`), có thể là DNSE/SSI ⇒ đọc phải dùng đúng provider đang chạy (hoặc liệt kê cả 4).
- **M4-r2** — `_pick_latest_bar` guard (plan:66) mô tả "nếu timestamp đầu > timestamp cuối" nhưng nhánh đó chỉ xảy ra khi `time` KHÔNG parse được — khi đó không có timestamp để so. Cần chốt thuật toán cụ thể (so raw string của `frame['time'].iloc[0]` vs `.iloc[-1]`, hoặc bỏ guard và giữ `iloc[0]`).
- **M5-r2** — Claim note ghi "MATERIALIZER_SESSION_ONLY" nhưng plan §1.2/§1.5 chỉ có 3 flag, materializer dùng chung `PRICE_BOARD_SESSION_ONLY` (plan:53,79). Đồng bộ note hoặc tách flag.
- **M6-r2** — AC7 matrix (plan §4:135-147) thiếu `market_serving/tests/test_queue_recovery_snapshot_bulk.py` — đây là test chính của hàm materializer bị sửa (6 lời gọi trực tiếp, patch batch fetch).
- **M7-r2** — Plan:90 nói append `execution_results` "status='skipped'" nhưng schema hiện tại để status trong `summary` cho session facts (`global_symbol_planner.py:288-314`), không có field top-level `status`; cần chốt schema để consumer không vỡ.
- **M8-r2** — §9:204 ghi "Admin manual force path và audit trail chưa implement; plan chỉ định nghĩa contract" trong khi §1.6:91 mô tả như sẽ implement và SCOPE:113 đã có file. Chốt in-scope hay defer.
- **M9-r2** — §11:216-217 gán objection của tôi sai nhãn: "subq-go O1" vòng 1 là shard gate TESTING, không phải đường materializer/flag independence. Đúng là §11:217 mới xử lý phần flag, còn phần test shard vẫn mở ở O1-r2.
- **M10-r2** — AC3 (plan:98): case `side_effect=[empty,empty,empty,non_empty]` với code mới sẽ trả `None` (1 call = empty đầu), nên không thể đồng thời assert "output dict parity"; parity phải là fixture riêng có frame non-empty. Ghi rõ 2 case.

## 4. Điểm đúng cần giữ (revision làm tốt)

- Materializer path: xác định đúng lỗ hổng thứ ba và gate chỉ live REST, giữ DailyPrice fallback EOD đúng theo code (`vnbroker_materializer.py:196-197` vs `:245-257`); không gate toàn task.
- AC3 fail-before đúng bản chất: empty×3 rồi non-empty tách được cũ (4 call) vs mới (1 call); assert cả `history` lẫn `acquire_provider_budget` (budget thật nằm trong loop `vnbroker_adapter.py:661-678`).
- AC5a/AC5b tách đúng: lookback đo bằng test call-count; staging đo bằng key literal + TTL age thay vì `cache.keys()`.
- AC7: baseline pin `ccc29ad5e` hợp lệ (đã tự kiểm `git diff c6a6dfa67 ccc29ad5e` chỉ có plan docs, 140 dòng; `merge-base --is-ancestor` exit 0) và đúng quy trình VPS §12.3.
- Runbook §5 (deploy/verify/teardown, DROP DATABASE, worktree prune, L-M08) bám `STAGING_VPS_RUNBOOK.md:421-475`.
- Giữ helper cũ + không đổi beat interval + rollback bằng env flag + non-goals rõ.

## 5. Giới hạn của audit này

- B3 chỉ đọc: KHÔNG chạy test/gate, KHÔNG gọi provider live, KHÔNG SSH staging.
- Claim JSON đọc từ `origin/vnsc-claims` tại thời điểm audit; claim có thể đổi tiếp.
- Không đọc verdict r2 của ghế còn lại trước khi chốt verdict này.

## 6. Kết luận

**NEED_REVISION** với O1-r2…O5-r2. Điều kiện cho vòng sau: (a) chốt đúng nghĩa flag "off ⇒ allow" + danh sách test cũ phải sửa; (b) bỏ/đổi manual force khỏi view 410 và định nghĩa force xuyên tầng nếu giữ; (c) planner pre-check flag-aware; (d) claim phủ `admin_ops/**` hoặc bỏ khỏi SCOPE; (e) protocol deploy đúng branch. M1-r2…M10-r2 gộp cùng vòng sửa.
