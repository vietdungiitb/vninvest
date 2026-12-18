# B3 ROUND-2 VERDICT (ghế 2) — CUT-DUPLICATE-LOAD-0121 (S6)

- Ngày: 2026-12-18
- Worktree: `D:\Mujoco Projects\wt\cut-duplicate-load-0121` · branch `feat/cut-duplicate-load-0121`
- HEAD khi audit: `a6f02a951` (plan revision B3 vòng 1, 224 dòng). Chuỗi: `origin/dev` = `a5baffd3d` → `c6a6dfa67` (chỉ `docs/CLAIMS.md`, 1 dòng) → `ccc29ad5e` (chỉ plan) → `a6f02a951` (chỉ plan). Vì vậy `ccc29ad5e` (baseline AC7 trong plan) **code-identical với `origin/dev`** — đã kiểm bằng `git diff --stat origin/dev..ccc29ad5e` = 2 file docs.
- Đối tượng: `docs/PLAN_CUT_DUPLICATE_LOAD_0121.md` @ `a6f02a951`
- Heartbeat claim `CUT-DUPLICATE-LOAD-0121` đầu phiên: OK.
- Đã đọc r1 của cả 2 ghế: tôi `B3-subq-oc.md` (`f00cdbdfd`), ghế 1 `B3-subq-go.md` (`ad6ff49c0`). Tôi KHÔNG đọc verdict r2 của ghế kia trước khi chốt file này.

## Identity

| Vai trò | Model#variant |
|---|---|
| coordinator | `opencode-go/muse-ember-1.1-free` |
| planner | `opencode-go/beam-contributor#max` |
| coder dự kiến | `opencode-go/iceman-contributor-free` (highest-variant: none-available) |
| auditor (tôi, ghế 2) | `opencode/subq-savant-1.4-free#max` |
| auditor còn lại (ghế 1) | `opencode-go/subq-savant-1.4-free#max` |

Ghi chú: cặp auditor cùng model ở 2 provider là hợp lệ theo owner override 2026-12-16 trong AGENTS.md global (độc lập theo model+provider), nhưng độc lập yếu hơn cặp khác family.

## Verdict r2: NEED_REVISION

**5 major mới (O14-O18) + 4 minor (O19-O22).** Không có blocker.

Đánh giá công bằng: revision xử lý đúng hướng phần lớn objection r1 của cả 2 ghế. Nhưng bước refactor helper tự tạo ra mâu thuẫn nội bộ (formula vs rollback) và làm đỏ các test đang ghim; planner pre-check bỏ qua flag; protocol AC5b theo fixed-window không thể cho ra số; lệnh deploy §5 deploy nhầm branch. Đây là lỗi mới do revision tạo, phải sửa trong plan trước khi code.
## Bảng đóng/mở objection r1

| Nguồn r1 | Objection | Trạng thái r2 | Bằng chứng tôi tự đọc trong revision |
|---|---|---|---|
| subq-oc O1 | Đường 24/7 thứ ba `materialize-symbol-snapshot-60s` | **ĐÓNG** | plan:41,43,92 gate CHỈ `fetch_price_board_snapshots_batch` bằng `PRICE_BOARD_SESSION_ONLY`, giữ fallback; plan:127 test #5; `vnbroker_materializer.py:196-197` là điểm gọi batch, fallback `:245-257` + bulk upsert `:313-325` chạy được khi `live_snapshots={}` |
| subq-oc O2 | 3 flag không độc lập; rollback chưa định nghĩa | **ĐÓNG MỘT PHẦN** | plan:48-58 tách `_session_window_open`/`_session_gate_enabled`; feasible với helper hiện hữu `realtime_prefetch.py:138-166`. Nhưng formula plan:48 mâu thuẫn rollback plan:82 → O14; TESTING default làm đỏ test ghim → O15 |
| subq-oc O3 | AC3 không fail-before | **ĐÓNG** | plan:98 dùng `side_effect=[empty, empty, empty, non_empty]`, assert cũ 4/mới 1, `start=today-30d`, budget 1; plan:100 AC5a lặp lại |
| subq-oc O4 | AC5 không đo được, thiếu control | **ĐÓNG MỘT PHẦN** | AC5a plan:100 ĐÓNG (unit, không dùng provider_metrics); AC5b plan:101 + §5 có key literal + control key. Nhưng protocol fixed-window 2 mốc ⇒ O17 |
| subq-oc O5 | AC7 thiếu file/lệnh/baseline | **ĐÓNG** | plan:103 baseline `ccc29ad5e` (code-identical origin/dev đã chứng minh ở header); matrix plan:135-147 đủ 12 file gồm các file tôi nêu; lệnh VPS plan:149. Còn 2 file thiếu → O19/O20 |
| subq-oc O6 | Gate sớm bỏ rơi `ServiceRunLog` | **ĐÓNG MỘT PHẦN** | plan:88-92 quy định mark `skipped`/planner pre-check/manual force; `_mark_run_log_finished` chấp nhận status tự do `service_ops/tasks.py:199-217`, status `skipped` có sẵn `service_ops/models.py:184-200`. Nhưng planner pre-check dùng raw window → O16 |
| subq-oc O7 | Staging verify/teardown thiếu | **ĐÓNG MỘT PHẦN** | plan:151-159 có deploy/verify/health/flags/teardown; nhưng deploy nhầm branch → O18 |
| subq-oc O8 | Trùng hydrate-leg trong phiên | **ĐÓNG (defer có ghi)** | plan:206 §9 ghi defer + dedupe cache key `realtime_prefetch.py:51` |
| subq-oc O9 | Claim thiếu `market_serving/**` | **ĐÓNG MỘT PHẦN** | plan:118 nêu amendment; nhưng SCOPE mới có `vninvest_core/**` chưa nằm trong amendment → O20 |
| subq-oc O10 | AC1 patch target / TESTING | **ĐÓNG MỘT PHẦN** | plan:59 yêu cầu set flag tường minh; AC1 wording còn mơ hồ → O22 |
| subq-oc O11 | 30-day range chưa chứng minh | **CÒN MỞ (minor)** | plan:65 hứa "staging probe" nhưng không có AC/test plan cho probe thật; §9:202 chỉ ghi chưa xác minh → O21 |
| subq-oc O12 | AC2/AC6/AC8 mơ hồ | **ĐÓNG** | AC2 có số vàng plan:97; AC6 plan:102 + test #5 plan:127; AC8 plan:104 có lệnh flags |
| subq-oc O13 | Biên tập | **ĐÓNG** | AC1 hết rác nháp plan:96; L-M02 sửa plan:182; ledger wording rõ plan:116 |
| subq-go O1 | Shard gate làm đỏ test hiện hữu | **ĐÓNG MỘT PHẦN** | plan:59-72 dùng wrapper TESTING-aware cho shard; 5 test shard (`test_realtime_prefetch.py:290,372,396,405,439` — đã đối chiếu đúng là các dòng `.run(...)`) xanh. Nhưng 4 test session-gate `:250-274` không được nhắc → O15 |
| subq-go O2 | Run log kẹt ở manual/planner | **ĐÓNG MỘT PHẦN** | plan:88-92; xem O16 cho nhánh planner |
| subq-go O3 | AC5 lookback + control | **ĐÓNG MỘT PHẦN** | AC5a plan:100; AC5b O17 |
| subq-go O4 | Claim không phủ SCOPE | **ĐÓNG MỘT PHẦN** | plan:118; O20 |
| subq-go M1-M8 | Minor | M1 ĐÓNG (plan:182), M2 ĐÓNG, M3 mở ở dạng mơ hồ (O19), M4 ĐÓNG (plan:205), M5 một phần (plan:202), M6 claim đã xử lý nhưng không ghi (O21), M7 ĐÓNG, M8 ĐÓNG | plan:182-206 |
## Findings mới do revision tạo ra

### O14 [Major] Công thức `_in_trading_session` (plan:48) trái với ngữ nghĩa rollback (plan:82) và code hiện tại

- **Plan:** plan:48 `_in_trading_session(...) = _session_gate_enabled(flag_env) and _session_window_open(now)`.
- **Plan:** plan:82 "set flag false ⇒ `_session_gate_enabled(flag)` false ⇒ helper trả **True** ⇒ hành vi 24/7 cũ" (lặp lại plan:175 rollback).
- **Code hiện tại:** `realtime_prefetch.py:146-152` — khi `TICKER_PREFETCH_SESSION_ONLY` = false thì `return True` (gate tắt = chạy 24/7). Công thức khớp code là `not _session_gate_enabled(flag) or _session_window_open(now)` (hoặc caller chỉ skip khi `_session_gate_enabled(flag) and not _session_window_open()`).
- **Hệ quả nếu giữ `and`:** flag false ⇒ helper False ⇒ task skip ⇒ rollback KHÔNG khôi phục 24/7 (trái plan:82/175); đồng thời TESTING default off (plan:54-58) ⇒ mọi task bị skip trong test ⇒ matrix đỏ.
- **Yêu cầu:** sửa công thức; AC4 phải có case "flag false ⇒ task gọi provider kể cả ngoài phiên"; test truth table phải assert chiều này.

### O15 [Major] TESTING default off cho `TICKER_PREFETCH_SESSION_ONLY` (plan:78) làm đỏ các test đang ghim session gate

- **Plan:** plan:54-58 + plan:78 (TICKER: TESTING off unless env explicit true) + plan:59 (chỉ nhắc 5 test shard).
- **Test ghim hiện hữu** (`market_serving/tests/test_realtime_prefetch.py`):
  - `:250-252` kỳ vọng `_in_trading_session(now=Mon 10:00)` = **True**.
  - `:254-256` kỳ vọng 20:00 = **False**; `:258-260` cuối tuần = **False**; `:262-274` flag false = **True**.
- Với TESTING default off: nếu công thức là `and` (plan:48) → `:252` đỏ. Nếu sửa theo rollback đúng (`not enabled or window`, O14) → `:256` và `:260` đỏ. Không có công thức nào giữ cả 3 xanh khi TESTING default off cho flag legacy.
- AC7 matrix có `test_realtime_prefetch.py` ⇒ "không đỏ mới" không đạt. Đây là suy ra từ source, `CHƯA CHẠY` trong phiên audit.
- **Fix gợi ý:** giữ default TESTING **ON** cho `TICKER_PREFETCH_SESSION_ONLY` (đúng bảng r1 "không đổi behavior cũ"), chỉ 2 flag mới TESTING off; hoặc sửa 4 test với env tường minh + control dương tính và ghi lý do (L-V04).

### O16 [Major] Planner pre-check dùng `_session_window_open()` trần (plan:90) — bỏ qua flag và làm test planner phụ thuộc giờ chạy

- **Plan:** plan:90 "pre-check `_session_window_open()` trước khi tạo child run log cho price board/warm".
- **Rollback:** với flag false (gate tắt), planner vẫn skip ngoài phiên ⇒ rollback không toàn phần, trái plan:82/175. `_session_window_open` chỉ là cửa sổ thời gian, không đọc flag nào.
- **Test hiện hữu:** `market_data/tests/test_global_symbol_planner.py:161-201` (price board), `:203-255` (intraday), `:258-295` (warm depth) gọi `create_global_planner_run(..., execution_mode='sync')` → `execute_global_planner_run` (`global_symbol_planner.py:385,102`) rồi assert `.run` được gọi (`:191-195`, `:232-236`). Chạy ngoài 08:30-15:30 ICT ⇒ pre-check trần sẽ skip child log ⇒ test đỏ/flaky theo giờ.
- **Fix:** planner dùng gate flag-aware theo dataset (`PRICE_BOARD_SESSION_ONLY` cho price board items, `WARM_INTRADAY_SESSION_ONLY` cho intraday items); trong TESTING mặc định off ⇒ không skip ⇒ test giữ nguyên. Ghi rõ trong plan.

### O17 [Major] AC5b: protocol fixed-window 1h "đọc 2 mốc trước/sau deploy" chắc chắn rơi vào `CHƯA CHẠY`, không chuẩn hoá tuổi cửa sổ

- **Plan:** plan:101, plan:162 ("đọc trước deploy + sau deploy"), plan:171 ("nếu cửa sổ đã reset giữa 2 mốc ⇒ CHƯA CHẠY").
- **Code:** `provider_metrics.py:5-6` (fixed window từ lần ghi đầu, key mới có TTL), `:19` (`1h` = 3600s), `:60-67` (`cache.add(key,0,ttl)` rồi `incr`). Counter trong window phụ thuộc tuổi window; 2 mốc cách nhau bởi deploy (hàng chục phút → giờ) ⇒ chắc chắn window reset ⇒ luôn `CHƯA CHẠY` theo plan:171.
- **Hệ quả:** AC req/h duy nhất ở staging không bao giờ cho ra số; không phân biệt được "gate chạy đúng" với "0 vì không đo".
- **Fix cụ thể:** tại mỗi mốc đọc `count` + `ttl`, tính `rate = count / (3600 - ttl) * 3600` (hoặc sampler 60s trong 2h ngoài phiên rồi tích phân qua các reset 1m window); đọc trong cùng khung giờ, ghi expected = 0 ngoài phiên sau gate; quy định `missing key = 0` (sau gate có thể không còn ghi key).

### O18 [Major] Lệnh §5 không deploy bản slice; thiếu claim resource `staging-deploy`

- **Plan:** plan:155-156 worktree add branch slice rồi `bash /opt/vninvest/scripts/deploy-staging.sh`.
- **Code:** `scripts/deploy-staging.sh:12-13` `APP_DIR=/opt/vninvest`, `REPO_BRANCH=${REPO_BRANCH:-dev}`; `:136-140` fetch/checkout/pull `dev`. Worktree `/tmp` KHÔNG được script dùng để deploy ⇒ AC5b/AC8 sẽ đo code `dev`, không phải slice.
- **Fix:** `cd /opt/vninvest && REPO_BRANCH=feat/cut-duplicate-load-0121 bash scripts/deploy-staging.sh` (env override có sẵn `:13`) rồi `--verify`; teardown deploy lại `dev`. Vì staging dùng chung, phải giữ resource `staging-deploy` (`.opencode/coord.json:26-28`, Rule 21) trước khi deploy.
- **Phụ:** plan:31 trích `STAGING_VPS_RUNBOOK.md:223` cho health, nhưng health nằm ở `:25` (`curl -s http://127.0.0.1:8080/api/core/v1/health`); `:223` là bảng truy cập.
### O19 [Minor] `_pick_latest_bar` guard (plan:66) mơ hồ; matrix thiếu test hiện hữu của hàm

- `vnbroker_adapter.py:637-646` là hàm duy nhất, chỉ dùng ở `:698`. Test hiện hữu `market_data/tests/test_vnbroker_realtime_latest.py:26-32` ghim "no time column ⇒ iloc[0]" và "time không parse ⇒ iloc[0]".
- Plan:66 nói "nếu không [parse được], xác định thứ tự frame (timestamp đầu > timestamp cuối ⇒ descending ⇒ iloc[0], ngược lại ⇒ iloc[-1])" nhưng không nói dựa vào giá trị nào khi `time` không parse được (index? chuỗi thô?). Với frame descending mà implementation lấy `iloc[-1]` sẽ chọn nến CŨ NHẤT → giá stale trong phiên. Test #9 (plan:131) phải có fixture ascending/descending cụ thể và giữ 5 test hiện hữu xanh.
- Matrix plan:135-147 thiếu `market_data/tests/test_vnbroker_realtime_latest.py` dù đây là file test trực tiếp của hàm bị đổi.

### O20 [Minor] Claim amendment thiếu `vninvest_core/**`; matrix thiếu test materializer

- Plan:113 đổi `packages/core/backend/src/vninvest_core/contracts/admin_ops/views.py`, nhưng plan:118 chỉ xin thêm `market_serving/**`. Claim `origin/vnsc-claims:CUT-DUPLICATE-LOAD-0121.json` files[] không có `vninvest_core/**` ⇒ pre-commit "file ⊆ claim" sẽ chặn phần force-bypass. Amendment phải thêm `vninvest_core/contracts/admin_ops/**` (hoặc bỏ phần admin view khỏi SCOPE).
- Plan:135-147 thiếu `market_serving/tests/test_queue_recovery_snapshot_bulk.py:39-92` — test trực tiếp `materialize_symbol_snapshot_from_vnbroker` (hàm bị thêm gate live REST).

### O21 [Minor] Probe 30-day thật không có AC; M6 continuation được cho là đã xử lý nhưng không ghi

- Plan:65: "staging probe sẽ xác minh 30-day range cho VCI/KBS" — nhưng AC plan:96-104 và test plan plan:122-133 không có mục probe provider thật; §9:202 chỉ ghi chưa xác minh. Cần AC probe (VCI + KBS) hoặc ghi `CHƯA CHẠY` tường minh.
- Plan:224 xếp M6 (continuation) vào nhóm "đã xử lý tương ứng", nhưng §9 không nhắc continuation. Gate mới sẽ cắt chuỗi continuation sau 15:30 (`data_ingest/tasks.py:1271-1295`). Cần 1 dòng residual hoặc test.

### O22 [Minor] Wording AC1/AC5b còn mơ hồ về điều kiện và đường đọc

- AC1 plan:96: "(mock `_session_window_open` hoặc env flag false với TESTING override)" — **env flag false = gate tắt = task CHẠY**, không phải skip; chỉ mock window false + flag enabled mới skip. Cần viết lại và nêu patch target (`market_serving.realtime_prefetch._session_window_open` nếu lazy import, hoặc `data_ingest.tasks.*` nếu top-level).
- AC5b plan:169: "control key ghi bằng đúng đường đọc" — nếu đọc bằng `cache.get('core:1:...')` thì Django áp `KEY_PREFIX='core'` + VERSION 1 lần nữa (double prefix) ⇒ control fail; chốt dùng `redis-cli` raw với key đầy đủ, hoặc `cache.get('metrics:provider:...')` không prefix. Ghi rõ missing key = 0.

## Rà trọng tâm theo brief

| # | Trọng tâm | Tôi tự kiểm bằng file:line | Kết quả |
|---|---|---|---|
| 1 | Materializer: gate chỉ live REST, giữ DailyPrice fallback EOD; flag nào | plan:41,43,92,127; `vnbroker_materializer.py:142,196-197,245-257,313-325`; `settings.py:656-661` | **ĐÚNG thiết kế**: nếu chỉ bỏ `fetch_price_board_snapshots_batch` thì `live_snapshots={}` → fallback `today_db_price` vẫn upsert (bulk_create `:313-325`). Flag `PRICE_BOARD_SESSION_ONLY` (plan:53,79). **Rủi ro implement**: nếu coder dùng `if _in_trading_session(): fetch` với formula plan:48 thì TESTING cũng cắt (test materializer đỏ); nếu `if not ...: return` toàn hàm thì mất fallback — trái plan. Phải là "skip live REST khi gate enabled VÀ window closed". |
| 2 | Flags độc lập, rollback từng flag | plan:48-58,76-84; `realtime_prefetch.py:138-166` | Wrapper **khả thi**, nhưng formula mâu thuẫn (O14) và TESTING default đỏ test (O15). |
| 3 | AC3 fail-before empty 0/3/7 → non-empty 30; assert history/budget = 1 | plan:98,100 | **ĐÓNG** — đúng fail-before, có budget assert. |
| 4 | AC5a/AC5b protocol | plan:100-101,161-171; `provider_metrics.py:5-6,19,60-67` | AC5a ĐÓNG; AC5b còn lỗi protocol (O17). |
| 5 | Regression matrix + lệnh VPS + baseline | plan:103,135-149; `origin/dev` = `a5baffd3d`, `git diff --stat origin/dev..ccc29ad5e` | Baseline `ccc29ad5e` **CHẤP NHẬN ĐƯỢC** (code-identical origin/dev, đã chứng minh). Matrix/lệnh tốt; thiếu 2 file (O19, O20). |
| 6 | Bookkeeping planner/manual/beat | plan:86-92; `service_ops/tasks.py:190-217,253-347,350-361`; `admin_ops/views.py:1935-1972,2337-2361` | **ĐÚNG hướng**; planner pre-check lỗi flag/test (O16). `data_ingest/views.py:218-234` (run log + enqueue) không được liệt kê nhưng nằm trong rule chung plan:88. |
| 7 | §5 deploy/verify/teardown | plan:151-171; `deploy-staging.sh:12-13,136-140`; `STAGING_VPS_RUNBOOK.md:421-475` | Có đủ khung (deploy/verify/health/flags/teardown) nhưng deploy **sai branch** + thiếu claim staging (O18). |

## Lessons

- **L-V01:** Có control key (plan:169) — đạt hình thức; đường đọc/prefix còn mơ hồ (O22).
- **L-V04:** AC1 có test dương tính gate-on (plan:96) — đạt; wording điều kiện sai (O22) và TESTING default làm đỏ test ghim (O15).
- **L-G02:** AC5b/AC8 có nhãn `CHƯA CHẠY` khi chưa có cửa sổ đo (plan:101,104) — đạt; nhưng protocol hiện tại khiến nhãn đó thành mặc định (O17).
- **L-M08:** Teardown đã có trong §5 (plan:159) — đạt.

## CHƯA XÁC MINH / CHƯA CHẠY trong phiên audit này

- `CHƯA CHẠY`: toàn bộ test/gate runtime (chưa có code thay đổi trong revision này).
- `CHƯA ĐO`: req/h staging, tuổi cửa sổ metrics, tỉ lệ lookback thực tế trên VCI/KBS (không có provider access).
- Các kết luận "test sẽ đỏ" ở O15/O16 là suy ra từ source + hành vi TESTING (`settings.py:22-28`), không phải kết quả chạy.

## Kết luận

Revision tốt hơn rõ rệt: 6/13 objection r1 của tôi đóng hẳn, phần lớn còn lại đóng về cơ chế. Nhưng gate B3 (0 blocker + 0 major) chưa đạt vì O14-O18 là lỗi mới của chính revision, trong đó O14/O15 liên quan trực tiếp tới refactor trung tâm. Cần revise và audit lại vòng 3. Tôi không đọc verdict r2 của ghế 1 để giữ độc lập.