# B3 VERDICT (ghế 2) — CUT-DUPLICATE-LOAD-0121 (S6)

- Ngày: 2026-12-18
- Worktree: `D:\Mujoco Projects\wt\cut-duplicate-load-0121` · branch `feat/cut-duplicate-load-0121`
- HEAD khi audit: `ccc29ad5e050661cae91f5677218c6b0314056e6` — `git show --stat ccc29ad5e` = 1 file (`docs/PLAN_CUT_DUPLICATE_LOAD_0121.md`), 140 insertions; `git merge-base --is-ancestor c6a6dfa67 HEAD` exit 0 (code y hệt baseline plan nêu).
- Đối tượng: `docs/PLAN_CUT_DUPLICATE_LOAD_0121.md` (140 dòng) @ `ccc29ad5e`
- Phạm vi: chỉ đọc + ghi đúng file verdict này. Heartbeat claim `CUT-DUPLICATE-LOAD-0121` đầu phiên: OK (`[coord] heartbeat CUT-DUPLICATE-LOAD-0121`).
- Tôi KHÔNG đọc verdict của auditor còn lại trước khi chốt verdict này (thư mục evidence chưa có file verdict nào lúc tôi bắt đầu).

## Identity

| Vai trò | Model#variant |
|---|---|
| coordinator | `opencode-go/muse-ember-1.1-free` |
| planner | `opencode-go/beam-contributor#max` |
| coder dự kiến | `opencode-go/iceman-contributor-free` (highest-variant: none-available) |
| auditor (tôi, ghế 2) | `opencode/subq-savant-1.4-free#max` |
| auditor còn lại (ghế 1) | `opencode-go/subq-savant-1.4-free#max` |

- Ghi chú: 2 auditor là cùng model `subq-savant-1.4-free` ở 2 provider. Theo owner override 2026-12-16 trong AGENTS.md global (independence tính theo model+provider; same family khác provider được chấp nhận), cặp này HỢP LỆ nhưng độc lập yếu hơn cặp khác family. Thông tin, không phải objection.

## Verdict: NEED_REVISION

Tóm tắt: **7 major (O1-O7)** + **6 minor (O8-O13)**.

Khẳng định lõi của plan **ĐÚNG** và tôi đã tự đọc lại toàn bộ citation §0: 2 task thật sự không có session gate; `_in_trading_session()` đã có và đã gate scheduler prefetch; lookback thật sự lặp `(0,3,7,30)`; pattern flag `TESTING`-off có tiền lệ. Nhưng plan chưa đóng được vòng đo/kiểm chứng và còn một đường tải 24/7 thứ ba, chưa định nghĩa ngữ nghĩa 3 flag, AC3 chưa phải fail-before, AC5 không đo được mục tiêu.
## Bảng đối chiếu citation (tôi tự mở đọc từng dòng)

| # | Plan nói | Thực tế tôi đọc | Kết quả |
|---|---|---|---|
| 1 | `realtime_prefetch.py:68,138-167,366-377` prefetch đã gate | `:68` `DEFAULT_SESSION_ONLY = True`; `:138-166` helper đọc `TICKER_PREFETCH_SESSION_ONLY`; `:366` scheduler return `skipped_offhours` trước shard/hydrate | KHỚP |
| 2 | `realtime_prefetch.py:492-501,599-608` shard gọi `fetch_realtime_price` từng symbol | `:501` import trong hàm; `:599-608` vòng lặp symbol gọi `fetch_realtime_price` qua executor | KHỚP |
| 3 | `settings.py:760-765` price board 180s | `:760-765` entry `ingest-price-board-60s`, `PRICE_BOARD_INTERVAL_SECONDS` default 180, `expire_seconds` 300 | KHỚP |
| 4 | `settings.py:778-783` warm 300s | `:778-783` entry `warm-intraday-realtime-5m`, `WARM_INTRADAY_BEAT_INTERVAL_SECONDS` default 300, expire 600 | KHỚP |
| 5 | `tasks.py:1004-1133` price board không gate | `:1004` task; không có session check trước `materialize_symbol_snapshot_from_vnbroker` `:1069` | KHỚP |
| 6 | `tasks.py:1153-1372` warm không gate | `:1153` task; gate không có; chunk + continuation `:1268-1295`; hot-only default `:1201-1207` | KHỚP |
| 7 | `vnbroker_adapter.py:649-678` lookback 4 lần | `:661` `for lookback_days in (0, 3, 7, 30)`; `:663-665` acquire budget TRONG vòng lặp; `:677-678` break khi non-empty | KHỚP |
| 8 | `vnbroker_adapter.py:637-646` `_pick_latest_bar` | Đúng: max theo cột `time`, fallback `iloc[0]` | KHỚP |
| 9 | `provider_metrics.py:19,44-45` key format | `:19` `WINDOWS = (('1m',60),('1h',3600))`; `:44-45` `metrics:provider:{p}:{domain}:{outcome}:{window}`; prefix `core:1` từ settings `KEY_PREFIX='core'` + VERSION 1 | KHỚP |
| 10 | `provider_budget.py:123-147` pattern TESTING | `:123-124` `_is_testing`; `:134-146` production default ON, TESTING OFF trừ env explicit | KHỚP |
| 11 | `vnbroker_provider_health.py:128-149` pattern TESTING | `:128-131` `_is_testing`; `:142-149` `circuit_v2_enabled` cùng pattern | KHỚP |
| 12 | `test_realtime_prefetch.py:250-274` test session gate cũ | `:250-274` 4 test (in-session, offhours, weekend, flag disabled) | KHỚP |
| 13 | `test_tasks.py:445-582` price board tests | `:445-581` 3 test price board (service log, plan_items, registry default) | KHỚP |
| 14 | `test_soc_tasks.py:1142-1158` realtime price test | `:1142-1158` `VnbrokerAdapterTaskBridgeTestCase`, assert `history.assert_called_once()` | KHỚP |
| 15 | `vnbroker_adapter.py:663-665` budget mỗi lookback | Đúng (xem #7) | KHỚP |
| 16 | Baseline "~1.942 mã/180s" (từ `DNSE_PRIMARY_STRATEGY_PLAN.md:41`, plan này không lặp lại số) | Registry active 1942 là số TRƯỚC S1. Sau S1, `_get_default_global_registry_symbols` lọc `filter_fetchable_symbols` (`tasks.py:176-187`) và materializer cũng lọc (`vnbroker_materializer.py:33-45`) ⇒ universe fetchable ~1.498 (`HANDOFF_2026-11-30_SSOT_REALTIME_S1S3.md:15`, `CODE_CHANGE_AUDIT_LEDGER.md:208`). Ngoài ra price board là 1 `fetch_multiple` HTTP/lần chạy chứ không phải 1 HTTP/mã (`vnbroker_adapter.py:859-882`), nên "1.942 mã/180s" là số SYMBOL, không phải số REST request. | LỆCH/STALE — plan không nên kế thừa con số này khi tính req/h hay token |
| 17 | "2 lỗ hổng 24/7" | Còn đường thứ ba `materialize-symbol-snapshot-60s` (xem O1) | THIẾU |
| 18 | "trùng hydrate-leg" (parent plan `:224`) | Trùng trong phiên giữa beat warm và hydrate leg (xem O8); gate mới chỉ cắt ngoài phiên | MỘT PHẦN |

## Findings

### O1 [Major] Phạm vi "2 lỗ hổng 24/7" thiếu đường thứ ba: `materialize-symbol-snapshot-60s`

- **Plan:** plan:6, plan:14-17, plan:36 chỉ đóng `ingest-price-board-60s` + `warm-intraday-realtime-5m`; SCOPE plan:74-81 không có `market_serving/materializers.py` hay gate tương đương.
- **Thực tế:** `materialize-symbol-snapshot-60s` chạy 300s 24/7 (`vninvest_core/settings.py:656-661`) → `market_serving.materializers.materialize_symbol_snapshot` (`materializers.py:26-45`) → `materialize_symbol_snapshot_from_vnbroker()` (`vnbroker_materializer.py:142`) → `fetch_price_board_snapshots_batch(target_symbols)` (`vnbroker_materializer.py:196-197`) = CÙNG REST batch với price board. Entry này nằm trong `CRITICAL_JOBS` (`service_ops/beat_reconcile.py:21-27`) nên không thể tắt lặng lẽ.
- **Hệ quả:** sau gate, ngoài phiên còn 12 batch fetch/h từ task này (300s). Price board 180s = 20 run/h + materialize 12 run/h = 32 run/h trước; sau còn 12 run/h ⇒ chỉ giảm 62,5%, KHÔNG phải "đóng lỗ hổng 24/7". AC5 đọc metric `price_board` sẽ thấy giảm một phần và rất dễ kết luận sai.
- **Thêm:** ngoài phiên task này còn cập nhật `SymbolSnapshot` từ `DailyPrice` của ngày (sau backfill 17:05) (`vnbroker_materializer.py:234-257`) — nếu gate mù quáng sẽ mất phần EOD này.
- **Yêu cầu:** hoặc (a) gate RIÊNG phần gọi provider trong materializer, giữ nhánh DailyPrice; hoặc (b) tuyên bố rõ ngoài phạm vi + lý do và AC5 phải quy đổi đúng phần giảm dự kiến. Người đóng: planner/coordinator B3-B4 (revise) hoặc coder B6 theo chỉ đạo.

### O2 [Major] 3 flag tuyên bố "độc lập" nhưng helper duy nhất khóa vào `TICKER_PREFETCH_SESSION_ONLY`; rollback chưa định nghĩa được

- **Plan:** bảng plan:53-58; plan:60 "set flag false ⇒ gate disabled ⇒ _in_trading_session() trả True"; plan:108.
- **Thực tế:** `_in_trading_session()` chỉ đọc `TICKER_PREFETCH_SESSION_ONLY` (`realtime_prefetch.py:146-152`) và không nhận tham số flag. Không có cơ chế nào để `PRICE_BOARD_SESSION_ONLY=false` làm helper trả True, trừ khi coder viết wrapper short-circuit TRƯỚC khi gọi helper.
- **Tổ hợp nguy hiểm:** (a) `TICKER_PREFETCH_SESSION_ONLY=false` mở CẢ 3 gate dù 2 flag kia true (mất bảo vệ 24/7 ngoài ý muốn); (b) nếu helper được gọi trước khi xét flag riêng thì `PRICE_BOARD_SESSION_ONLY=false` KHÔNG rollback được (mâu thuẫn plan:60/108); (c) env chỉ đọc lúc process chạy — đổi flag phải restart worker/beat, plan không nói.
- **Yêu cầu:** chốt pseudocode, ví dụ `def _session_gate_enabled(flag_env): return _flag_enabled(flag_env) and _in_trading_session()` với `_flag_enabled` áp default TESTING-off; bảng chân trị 8 tổ hợp (ít nhất 4 tổ hợp chính) thành unit test; ghi rõ flag nào là master. Import helper nên lazy trong hàm (pattern hiện hữu của `data_ingest/tasks.py`).
- **Người đóng:** planner B3-B4; coder B6 viết test.
### O3 [Major] AC3 không phải fail-before và không kiểm claim "1 token/mã"

- **Plan:** plan:67 — "Given mock quote_client.history trả frame non-empty ở call đầu ... Then history được gọi đúng 1 lần".
- **Thực tế:** code cũ `vnbroker_adapter.py:661-678` thoát vòng lặp ngay khi frame non-empty. Với fixture non-empty ở call đầu, code CŨ cũng gọi `history` đúng 1 lần ⇒ test này XANH trước khi sửa, không chứng minh gì (đúng bẫy L-V04).
- **Fail-before đúng:** mock `history.side_effect = [empty, empty, empty, non_empty]` (lookback 0/3/7 rỗng, 30 có data) ⇒ cũ = 4 call, mới = 1 call. Hoặc empty toàn bộ ⇒ cũ 4, mới 1, assert `None` + `record_provider_failure`.
- **Budget:** plan:44 hứa "1 token realtime_price/mã thay vì tối đa 4" nhưng AC3 không assert `acquire_provider_budget` call_count. Cần patch `market_data.vnbroker_adapter.acquire_provider_budget` và assert 1 (cũ 4 ở kịch bản empty).
- Mock tầng `quote_client.history` là ĐÚNG biên provider REST (adapter), giữ; thêm assert `start == today-30d` (plan đã nêu) và budget.

### O4 [Major] AC5 không đo được mục tiêu và thiếu control case (L-V01)

- **Plan:** plan:69 + snippet plan:95-104.
- **Sự thật đo đạc:**
  1. `provider_metrics` ghi MỘT lần cho mỗi `fetch_realtime_price(...)` (`vnbroker_adapter.py:739-740`), KHÔNG ghi theo từng lookback HTTP (`:663-678`). Giảm lookback 4→1 KHÔNG đổi counter `realtime_price` ⇒ AC5 không kiểm chứng được AC3/triệt tiêu khuếch đại.
  2. Cửa sổ `1h` là fixed window tạo lúc ghi đầu, TTL 3600 (`provider_metrics.py:19,60-67`) — không phải "1 giờ gần nhất"; đọc 1 lần trước/sau deploy không cho "delta" vì cửa sổ đã reset.
  3. Phần giảm tải là NGOÀI PHIÊN (đêm/cuối tuần), nhưng AC5 lại nói "Sau deploy + ít nhất 1 phiên giao dịch: đọc lại" — đúng ngược: trong phiên hành vi không đổi.
  4. `core:1:budget:<provider>:day` dùng chung mọi domain của provider (`provider_budget.py:231-241,301-307`); price board vẫn tiêu 1 token/SYMBOL (`vnbroker_adapter.py:859-865`) nên counter bị nhiễu, không quy được phần giảm do lookback.
  5. Snippet plan:97-101: `cache.keys()` trả key ĐÃ có prefix `core:1`; `cache.get(k)` lại áp prefix lần nữa ⇒ `None` (nếu backend có `keys()`). Django 5.2 `RedisCache` không chắc có `keys()`; `redis-cli -n 1` hardcode DB trong khi `REDIS_URL` có thể khác (`settings.py:483` default db 1 nhưng compose override được). Không có control ⇒ script hỏng vẫn in bảng rỗng trông "hợp lý" (đúng L-V01).
- **Yêu cầu:** protocol cụ thể: sampler 1 phút ghi file trong 2h ngoài phiên TRƯỚC deploy và 2h ngoài phiên SAU deploy (cùng khung giờ), sum theo outcome; sentinel control (set/get một key biết trước qua đúng đường đọc); đọc thêm budget day counter; phần lookback ghi `CHƯA CHẠY` nếu không thêm counter. Người đóng: planner/coder.

### O5 [Major] AC7 thiếu test file, thiếu lệnh, thiếu baseline số, và môi trường chạy chưa đúng

- **Plan:** plan:71 chỉ liệt kê 5 suite và "chạy trên commit baseline c6a6dfa67".
- **Thực tế các test chạm 2 task/hàm đổi lookback nhiều hơn:** `market_serving/tests/test_realtime_prefetch.py` (đã có); `market_data/tests/test_circuit_v2.py:601` (patch `_fetch_realtime_price_with_quote_class`); `data_ingest/tests/test_queue_recovery_slice_c.py:17,30-90` (warm run thật); `data_ingest/tests/test_intraday_bar_no_partial_overwrite.py:146,164` (warm run thật); `market_data/tests/test_global_symbol_planner.py:257` (patch warm.run); `data_ingest/tests/test_views.py:56` (price board enqueue); `service_ops/tests/test_scheduler_catalog.py:35` (beat entry); `market_data/tests/test_provider_metrics.py`.
- Không có lệnh tái hiện, không có bảng baseline (pass/fail/skip) trước thay đổi ⇒ "không đỏ mới" không kiểm được. Không nói chạy ở đâu: Rule 17 + `docs/STAGING_VPS_RUNBOOK.md:421-475` (§12.3) bắt buộc BE suite chạy trên VPS staging với DB tạm + `DROP DATABASE` sau chạy; chạy local bị cấm vì RAM host.
- Baseline nên pin `ccc29ad5e` (HEAD audit; code y hệt `c6a6dfa67`, đã chứng minh ancestor) để verdict và test cùng revision.

### O6 [Major] Gate sớm sẽ bỏ rơi `ServiceRunLog` của các đường 24/7 (planner queue-tier, admin trigger)

- **Plan:** plan:34 "trước mọi DB/provider call" — nhưng không nói xử lý `service_run_log_id` truyền vào.
- **Thực tế:** `run_market_data_queue_tier_scheduler` chạy 30s 24/7 không session check (`service_ops/tasks.py:1082-1204`; beat `settings.py:701-705`) → `execute_global_planner_run` gọi trực tiếp `fetch_and_upsert_price_board.run(..., service_run_log_id=child.id)` và `warm_intraday_universe.run(...)` (`market_data/global_symbol_planner.py:191-195,232-236`). Child log tạo `status='queued'`, không có celery_task_id (`service_ops/tasks.py:350-361`). Gate return trước khi mark log ⇒ mỗi dispatch ngoài phiên để lại 1 log queued; `reconcile_stale_running_service_run_logs` (5 phút) gắn `failed` sau max_expected+grace (`service_ops/tasks.py:253-347`) ⇒ báo động giả hàng loạt cuối tuần.
- **Cộng thêm:** admin manual trigger `contracts/admin_ops/views.py:1935-1972` (price board) và `:2349-2352` (warm) — plan §9 (plan:136) để mở; cần chốt override hay skip ngay trong plan.
- **Yêu cầu:** gate mark `service_run_log` = `skipped` (status có sẵn, `service_ops/models.py:184-200`) trước khi return, hoặc planner pre-check session trước khi tạo child log; có test cho nhánh này.

### O7 [Major] Quy trình staging/AC8 không đủ để chạy (Rule 17) và không có teardown dù plan tự nêu L-M08

- **Plan:** plan:93-104 chỉ có snippet đọc metrics; plan:72 AC8 "Xác minh từ ngoài qua health.json" nhưng không có lệnh.
- **Thiếu:** deploy + verify backend staging (`docs/STAGING_VPS_RUNBOOK.md:21,186-189` — `bash scripts/deploy-staging.sh` / `--verify`); health (`:25` — `curl -s http://127.0.0.1:8080/api/core/v1/health`); quy trình test BE §12.3 (`:421-475` — worktree tạm, DB tạm, `manage.py test`, `DROP DATABASE` + `git worktree remove`); dọn container/image (L-M08, plan:119 chỉ khai lesson, không có lệnh). Không có runbook §12 nào được trích trong plan.
- **Ghi chú:** `deploy/CHARTS-TEST.md` được AGENTS.md Rule 17 trích nhưng KHÔNG được track trong git (không tồn tại trong worktree; chỉ có bản local untracked ở main checkout) — plan không nên dựa vào nó; dùng `docs/STAGING_VPS_RUNBOOK.md` (đã track).
### O8 [Minor] Trùng lặp TRONG phiên giữa beat warm và hydrate-leg chưa được xử lý/documented

- **Plan:** plan:35 "trong phiên hành vi cũ nguyên vẹn"; parent `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md:224` lại ghi S6 gồm "warm intraday 300s + trùng hydrate-leg".
- **Trùng thật:** beat `warm-intraday-realtime-5m` (300s, hot-only, chunk 30 + continuation) VÀ hydrate leg `realtime_prefetch.py:416-465` (hot mỗi 300s, warm mỗi 900s cap 90) cùng enqueue `warm_intraday_universe` cho cùng tier hot. Gate mới chỉ cắt ngoài phiên, KHÔNG cắt trùng trong phiên.
- **Yêu cầu:** không bắt buộc fix trong S6, nhưng plan phải ghi rõ defer + ticket theo dõi (hoặc dedupe bằng cache key `REALTIME_HYDRATE_LAST_ENQUEUE_PREFIX` `:51` đã có). Trạng thái hiện tại: requirement cha nói có, plan im lặng.

### O9 [Minor] Claim CAS thiếu `market_serving/**` trong khi SCOPE có `realtime_prefetch.py`

- **Plan:** plan:78 đổi `packages/core/backend/src/market_serving/realtime_prefetch.py`.
- **Thực tế:** claim `origin/vnsc-claims:CUT-DUPLICATE-LOAD-0121.json` files[] = `packages/core/backend/src/config/**`, `data_ingest/**`, `market_data/**`, `docs/PLAN_CUT_DUPLICATE_LOAD_0121.md`, `docs/evidence/cut-duplicate-load-0121/**`, `docs/CLAIMS.md`, `docs/CODE_CHANGE_AUDIT_LEDGER.md`, `docs/handoffs/**` — KHÔNG có `market_serving/**`. Pre-commit kiểm file ⊆ claim ⇒ nếu coder làm shard fail-fast sẽ bị chặn commit.
- **Yêu cầu:** cập nhật claim trước khi code, hoặc bỏ shard change khỏi SCOPE.

### O10 [Minor] AC1 mâu thuẫn với default TESTING-off; chưa chốt patch target

- **Plan:** plan:56-59 default TESTING off vs plan:65 mock `_in_trading_session=False` kỳ vọng skip. Khi flag off, helper KHÔNG được gọi ⇒ test không skip nếu chỉ patch helper. Test phải set env flag = true tường minh (hoặc override settings) TRƯỚC khi patch helper.
- Chưa chốt patch target: nếu import top-level thì `data_ingest.tasks._in_trading_session`; nếu lazy thì `market_serving.realtime_prefetch._in_trading_session`. Ưu tiên truyền `now` (helper đã nhận `now=`) hơn patch đồng hồ; không phụ thuộc giờ chạy thật của test (flaky ngoài 08:30-15:30).

### O11 [Minor] 30 ngày một range chưa được chứng minh cho VCI/KBS — chưa có AC

- **Plan:** plan:42, plan:134 tự ghi "cần verify trên VCI/KBS; nếu provider trả empty cho range dài, fallback có thể cần 2-step". Nhưng AC3 chỉ mock, không có probe thật hay fallback trong code. Rủi ro: provider từ chối/lọc range 30 ngày ⇒ `fetch_realtime_price` luôn `None` ⇒ mất broadcast/giá realtime (mất dữ liệu, không chỉ mất tải).
- **Yêu cầu:** thêm AC probe staging thật cho cả VCI + KBS (`history(start=today-30d)` non-empty với mã thanh khoản), hoặc giữ fallback có giới hạn (chỉ khi exception, tối đa 2 call) kèm test budget call_count.

### O12 [Minor] AC2/AC6/AC8 mơ hồ

- AC2 (plan:66) "giống baseline pre-change" không có số vàng (rows upserted/warmed, continuation) — dễ PASS cảm tính.
- AC6 (plan:70) không có test cụ thể trong §4 (plan:83-91).
- AC8 (plan:72) "flags hiển thị đúng trên staging" không có cơ chế nào (shell env? admin?) và trộn `health.json` của FE chart với backend staging.

### O13 [Minor] Lỗi biên tập

- Plan:65 còn rác nháp "(hoặc env flag false? no—mock gate)".
- Plan:81 ghi `AUDIT_LEDGER.md` là deny trong khi `docs/CODE_CHANGE_AUDIT_LEDGER.md` nằm trong claim (được phép ghi) — nhập nhằng tên file.
- Plan:13 "mỗi symbol 1 call" đúng cho shard; nhưng §1.2 nên ghi rõ 1 call là kỳ vọng TRUNG BÌNH chỉ khi frame hôm nay non-empty; amplification thật xảy ra khi frame ngắn rỗng (trước giờ mở cửa, mã không khớp). Con số "60-80%" của parent doc là ước lượng CHƯA ĐO (L-G02).

## Những gì đã kiểm và ĐÚNG (ghi nhận công bằng)

- Toàn bộ 14 citation trong §0 (plan:10-25) tồn tại và trỏ đúng hành vi mô tả; không có citation "ma" theo bước kiểm tra thực tế ở bảng trên.
- Chẩn đoán gốc đúng: `ingest-price-board-60s` và `warm-intraday-realtime-5m` thật sự chạy 24/7 không gate; `schedule_realtime_prefetch_shards` đã gate từ trước; shard task chưa gate.
- Lập luận parity của lookback reduction đúng về cơ chế: `_pick_latest_bar` chọn max theo `time`, nên một range rộng hơn trả cùng bar mới nhất nếu provider trả đủ range.
- Giữ nguyên `_in_trading_session` và semantics thời gian là quyết định đúng (không phát minh cơ chế mới); pattern flag TESTING-off bám đúng tiền lệ S1/S2.
- Identity block §8 (plan:123-128) có đủ coordinator/planner/coder/auditors theo yêu cầu khai báo trước vòng audit.

## CHƯA XÁC MINH / CHƯA CHẠY trong phiên audit này

- `CHƯA CHẠY`: mọi test/gate runtime của slice (chưa có code) — không kết luận PASS.
- `CHƯA ĐO`: số symbol registry hiện tại (không có DB truy cập trong phiên); số ~1.498 lấy từ evidence S1 đã dẫn.
- `CHƯA ĐO`: tỉ lệ trung bình lookback/call trên provider thật (VCI/KBS) trước/sau; không có provider access trong phiên.
- `CHƯA ĐO`: req/h thực tế từng domain trên staging trước deploy.
- Ngoài phạm vi: không đánh giá chất lượng code (chưa có code); verdict này chỉ về plan.

## Lessons

- **L-V01:** VI PHẠM tiềm ẩn ở AC5 (O4) — script đo không có control case.
- **L-V04:** VI PHẠM ở AC3 (O3) — test không fail-before; AC1 có test dương tính (đạt yêu cầu này).
- **L-G02:** plan có nhãn `CHƯA XÁC MINH` ở §9 (tốt), nhưng AC5 vẫn trình bày như đo được ⇒ O4.
- **L-M08:** lesson được khai (plan:119) nhưng không có teardown lệnh nào trong plan ⇒ O7.
- **L-M02/L-B01/L-B02:** chưa thấy vi phạm trong phần plan (không có migration, không đổi schema).

## Kết luận

Plan có chẩn đoán đúng và hướng đi đúng, nhưng chưa đủ điều kiện để code: cần revise O1-O7 (tối thiểu O1, O3, O4, O5, O6, O7) rồi audit lại. Tôi không đọc verdict của ghế 1 để giữ độc lập.