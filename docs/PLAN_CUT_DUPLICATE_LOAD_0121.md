# PLAN: CUT-DUPLICATE-LOAD-0121 — S6 Cắt tải REST trùng 24/7 (revision B3 vòng 1)

> Slice ID: `CUT-DUPLICATE-LOAD-0121` · Branch: `feat/cut-duplicate-load-0121` · Claim: `CUT-DUPLICATE-LOAD-0121` (CAS in-progress, heartbeat đầu phiên).
> Tác giả plan: planner Tier-E `opencode-go/beam-contributor#max`. Chỉ planning, **KHÔNG sửa source**.
> Bối cảnh: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` rev2 §2 F5, §8 dòng 224, §9.1 O3; predecessor `docs/PLAN_PROVIDER_BUDGET_0120.md`, `docs/PLAN_CIRCUIT_V2_0120.md`.
> Revision này đóng toàn bộ objection B3 vòng 1 (auditor subq-go @ `ad6ff49c0`, auditor subq-oc @ `f00cdbdfd`); plan trước `ccc29ad5e`.
> Mục tiêu: đóng các lỗ hổng session gate 24/7, triệt tiêu khuếch đại REST trong `fetch_realtime_price`, không đổi budget/circuit/routing/WS/beat interval.

## 0. Bằng chứng đã tự mở đọc (HEAD audit `ccc29ad5e`; code baseline `c6a6dfa67`, ancestor đã chứng minh)

| # | Claim | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | Session gate prefetch đã có | `market_serving/realtime_prefetch.py:68,138-167,366-377` | `_in_trading_session()` env `TICKER_PREFETCH_SESSION_ONLY`, default `True`; scheduler skip ngoài phiên |
| 2 | Prefetch shard gọi `fetch_realtime_price` | `market_serving/realtime_prefetch.py:492-501,599-608` | mỗi symbol 1 call |
| 3 | Price board beat | `vninvest_core/settings.py:760-765` | interval env `PRICE_BOARD_INTERVAL_SECONDS` default 180s |
| 4 | Price board task | `data_ingest/tasks.py:1004-1133` | không có session gate; gọi provider qua materializer |
| 5 | Warm intraday beat | `vninvest_core/settings.py:778-783` | interval env `WARM_INTRADAY_BEAT_INTERVAL_SECONDS` default 300s |
| 6 | Warm intraday task | `data_ingest/tasks.py:1153-1374` | không có session gate; chunk/continuation `:1268-1295` |
| 7 | Materializer beat thứ ba | `vninvest_core/settings.py:656-661`, `market_serving/materializers.py:25-46`, `market_serving/vnbroker_materializer.py:142,196-197` | chạy 300s 24/7, gọi `fetch_price_board_snapshots_batch` |
| 8 | Lookback khuếch đại | `market_data/vnbroker_adapter.py:649-678` | `_fetch_realtime_price_with_quote_class` lặp `(0,3,7,30)` |
| 9 | Latest-bar selection | `market_data/vnbroker_adapter.py:637-646` | `_pick_latest_bar` max theo cột `time`, fallback `iloc[0]` |
| 10 | Provider metrics key | `market_data/provider_metrics.py:19,44-45` | `metrics:provider:{provider}:{domain}:{outcome}:{window}`; Django cache prefix `core:1` |
| 11 | TESTING flag pattern | `market_data/provider_budget.py:123-147`, `market_data/vnbroker_provider_health.py:128-149` | production default on, TESTING default off trừ env explicit |
| 12 | Existing session gate tests | `market_serving/tests/test_realtime_prefetch.py:250-274` | 4 test session gate |
| 13 | Price board tests | `data_ingest/tests/test_tasks.py:445-581` | 3 test price board |
| 14 | Warm tests | `data_ingest/tests/test_queue_recovery_slice_c.py:17-90`, `data_ingest/tests/test_intraday_bar_no_partial_overwrite.py:146-164` | warm run thật |
| 15 | Realtime price test | `service_ops/tests/test_soc_tasks.py:1142-1158` | `history` gọi 1 lần trên fixture |
| 16 | Provider budget acquire | `market_data/vnbroker_adapter.py:663-665` | mỗi lookback = 1 token `realtime_price` |
| 17 | Global planner queue-tier | `market_data/global_symbol_planner.py:186-195,227-236`, `service_ops/tasks.py:1082-1204` | child run log `queued`, gọi `.run(...)` trực tiếp |
| 18 | Admin manual trigger | `vninvest_core/contracts/admin_ops/views.py:1935-1972,2349-2352` | tạo run log `queued` rồi enqueue |
| 19 | Staging runbook | `docs/STAGING_VPS_RUNBOOK.md:186-190,223,421-475` | deploy/verify + BE suite trên VPS |

**Non-goals (KHÔNG làm trong S6):** routing S4, WS S3, đổi chu kỳ beat (trừ khi có bằng chứng), đổi budget/circuit, credential, engine/widget. Không sửa `src/lib/drawing`. Không fake data. Không tự amend claim (coordinator thực hiện).

## 1. Phạm vi & quyết định thiết kế

### 1.1 Ba đường tải 24/7, chỉ provider REST bị gate

1. `ingest-price-board-60s` (`settings.py:760-765`, task `data_ingest/tasks.py:1004`): gate ngoài phiên.
2. `warm-intraday-realtime-5m` (`settings.py:778-783`, task `data_ingest/tasks.py:1153`): gate ngoài phiên.
3. `materialize-symbol-snapshot-60s` (`settings.py:656-661`, `market_serving/materializers.py:25-46`, `market_serving/vnbroker_materializer.py:142,196-197`): gate **chỉ phần gọi provider REST** (`fetch_price_board_snapshots_batch`) bằng cùng `PRICE_BOARD_SESSION_ONLY`; phần DailyPrice fallback (`vnbroker_materializer.py:245-257`) vẫn chạy ngoài phiên để giữ freshness EOD. Không gate toàn bộ materializer.

Lý do: snapshot ngoài phiên vẫn cần cập nhật từ `DailyPrice` sau backfill 17:05; chỉ live REST là tải thừa 24/7. Nếu gate toàn bộ materializer sẽ mất phần EOD.

### 1.2 Session gate dùng lại helper cũ, nhưng flag độc lập

- Giữ helper `_in_trading_session()` và semantics hiện có (`Asia/Ho_Chi_Minh`, T2–T6, 08:30–15:30, env-tunable, fail-open). Không phát minh cơ chế thời gian mới.
- Refactor nhỏ trong `realtime_prefetch.py`: tách `_session_window_open(now=None)` (chỉ thời gian) khỏi `_session_gate_enabled(flag_env)` (chỉ flag/testing). `_in_trading_session(now=None, *, flag_env='TICKER_PREFETCH_SESSION_ONLY')` = `_session_gate_enabled(flag_env) and _session_window_open(now)`.
- Mỗi gate gọi helper với flag riêng:
  - shard prefetch: `TICKER_PREFETCH_SESSION_ONLY`
  - price board: `PRICE_BOARD_SESSION_ONLY`
  - warm intraday: `WARM_INTRADAY_SESSION_ONLY`
  - materializer live REST: `PRICE_BOARD_SESSION_ONLY` (cùng nguồn provider)
- `_session_gate_enabled(flag_env)`:
  - env explicit `true/1/yes/on` ⇒ on
  - env explicit false ⇒ off
  - env None ⇒ production on, TESTING off (pattern S1/S2)
- Truth table tối thiểu phải có test: cả 3 flag on/off, tổ hợp `TICKER_PREFETCH_SESSION_ONLY=false` không được làm 2 flag kia true mất bảo vệ, và TESTING default off không gọi helper thời gian.
- Không đổi `DEFAULT_SESSION_ONLY` hiện có; shard gate mới dùng TESTING-aware wrapper nên 5 test shard hiện hữu (`test_realtime_prefetch.py:290,372,396,405,439`) vẫn xanh khi TESTING default off. Test gate mới phải set flag tường minh trước khi patch helper (L-V04).

### 1.3 REST lookback khuếch đại

- `_fetch_realtime_price_with_quote_class` hiện lặp `lookback_days in (0,3,7,30)` tối đa 4 REST/mã. Vì `_pick_latest_bar` chọn bar mới nhất theo cột `time`, một range đủ rộng trả cùng latest bar.
- **Chốt:** giảm xuống **1 REST/mã** trong đường bình thường, gọi `history(start=today-30d, end=today, interval='1D')` duy nhất.
- Nếu `history` raise exception: giữ semantics failure (record failure khi `record_outcome=True`, trả `None`), không retry. Nếu frame rỗng: trả `None`, không retry. Rủi ro transient được ghi trong §9; staging probe sẽ xác minh 30-day range cho VCI/KBS.
- `_pick_latest_bar` fallback khi không parse được `time`: nếu cột `time` có giá trị, chọn max; nếu không, xác định thứ tự frame (nếu timestamp đầu > timestamp cuối ⇒ descending ⇒ `iloc[0]`, ngược lại ⇒ `iloc[-1]`); nếu không có cột `time`, giữ `iloc[0]` như cũ. Mục đích tránh chọn nến cũ nhất trên frame ascending.
- Budget: 1 token `realtime_price`/mã trong đường bình thường thay vì tối đa 4. Provider metrics ghi 1 call/fetch (không theo lookback).

### 1.4 Shard prefetch

- Giữ `prefetch_realtime_ticker_shard` gọi `fetch_realtime_price` per symbol. Không đổi sang batch trong slice này vì batch price-board chỉ lấy snapshot hôm nay và không có lookback; realtime prefetch cần latest bar và circuit per-symbol. Nếu metrics sau deploy cho thấy per-symbol `realtime_price` vẫn là top consumer, batch migration sẽ là slice riêng có bằng chứng req thực tế.
- Session gate scheduler đã có; shard task thêm fail-fast ngoài phiên ở đầu shard (trả `skipped_offhours`) để tránh shard enqueued trước khi gate scheduler kịp skip hoặc task retry. Đây là phòng thủ thứ hai.

### 1.5 Flags rollback

| Flag | Default production | Default TESTING | Semantics |
|---|---|---|---|
| `TICKER_PREFETCH_SESSION_ONLY` | on (giữ hiện trạng) | off unless env explicit true | scheduler/shard gate |
| `PRICE_BOARD_SESSION_ONLY` | on | off unless env explicit true | price board + materializer live REST gate |
| `WARM_INTRADAY_SESSION_ONLY` | on | off unless env explicit true | warm intraday gate |

- Rollback thật: set flag `false` ⇒ `_session_gate_enabled(flag)` false ⇒ helper trả `True` ⇒ hành vi 24/7 cũ.
- Env chỉ đọc lúc process chạy; đổi flag cần restart worker/beat. Ghi rõ trong runbook deploy.
- Không thay đổi beat interval 180s/300s.

### 1.6 Gate placement & bookkeeping (beat / planner / manual)

- Gate phải chạy **sau** khi `ServiceRunLog` đã tồn tại nếu caller truyền `service_run_log_id`, và đánh dấu log `status='skipped'`, `output_summary={'reason':'outside_trading_session','gate_flag':...}`, `finished_at=now()` trước khi return. Không để log kẹt `queued`.
- Beat path (không có run log): gate ở đầu task, return `{'status':'skipped','reason':'outside_trading_session'}`.
- Global planner queue-tier (`service_ops/tasks.py:1082-1204`, `global_symbol_planner.py:186-236`): pre-check `_session_window_open()` trước khi tạo child run log cho price board/warm; nếu ngoài phiên, append `execution_results` với `status='skipped'` và không tạo child log, không gọi task. Tránh reconciler gắn `failed` cho log `queued`.
- Admin manual trigger (`admin_ops/views.py:1935-1972`, `:2349-2352`): default obey gate. Nếu ngoài phiên và không force, view đánh dấu run log `skipped` và trả response `status='skipped'` mà không enqueue task. `?force=true` (admin only) bypass gate; phải ghi `input_summary.force_session_override=true` trong run log. Force path không được dùng cho beat/planner.
- Materializer beat: gate chỉ live REST; nếu ngoài phiên, log/return `status='skipped_live_rest'` nhưng vẫn chạy DailyPrice fallback và upsert snapshot từ DB.

## 2. AC (Given/When/Then)

- **AC1 (ngoài phiên skip):** Given helper gate trả False (mock `_session_window_open` hoặc env flag false với TESTING override), When `fetch_and_upsert_price_board.run()` / `warm_intraday_universe.run()` chạy, Then trả `status='skipped', reason='outside_trading_session'`, mock provider/adapter call count = 0, không enqueue continuation. Test dương tính: gate True ⇒ task chạy và gọi provider/materializer (L-V04).
- **AC2 (trong phiên parity):** Given gate True, When chạy 2 task với fixture hiện có, Then số `upserted/warmed`, continuation behavior và output shape giống baseline `ccc29ad5e`. Ghi số vàng trong test (không PASS cảm tính).
- **AC3 (lookback fail-before):** Given mock `quote_client.history.side_effect = [empty, empty, empty, non_empty]` (lookback 0/3/7 rỗng, 30 có data), When `fetch_realtime_price('VNM', source='VCI')`, Then code cũ gọi `history` 4 lần, code mới gọi đúng 1 lần với `start=today-30d`; patch `acquire_provider_budget` và assert 1 call (cũ 4). Output dict parity trên fixture non-empty. Given empty toàn bộ, Then trả `None`, record failure khi `record_outcome=True`, `history` 1 lần.
- **AC4 (rollback flags):** Given TESTING hoặc production, set từng flag `false`, Then gate disabled và task chạy provider như cũ; set `true` ⇒ gate hoạt động. Test truth table 8 tổ hợp chính.
- **AC5a (lookback đo được bằng test):** Given mock empty 3 lần rồi non-empty, Then assert `history.call_count == 1` và `acquire_provider_budget.call_count == 1`. `provider_metrics` không dùng cho phần này vì chỉ ghi 1 lần/fetch.
- **AC5b (req/h staging):** Protocol §5: sample 2 cửa sổ ngoài phiên cùng khung giờ trước/sau deploy, đọc key literal từ `provider_metrics`, control key biết trước, ghi tuổi cửa sổ. Nếu chưa có cửa sổ đo ⇒ `CHƯA CHẠY`, không suy diễn %.
- **AC6 (freshness EOD):** Trong phiên, price board cập nhật `SymbolSnapshot` (test dữ liệu ghi). Ngoài phiên, price board skip và không ghi đè live; materializer vẫn chạy DailyPrice fallback và cập nhật snapshot từ DB. Daily backfill 17:00 không bị ảnh hưởng.
- **AC7 (regression matrix):** Chạy đúng danh sách test §4 trên VPS, baseline pin `ccc29ad5e` (code y hệt `c6a6dfa67`), ghi pass/fail/skip trước thay đổi. Không đỏ mới.
- **AC8 (post-deploy):** Beat schedule không đổi (180s/300s), flags/env hiển thị đúng trên staging qua Django shell/Docker env, backend health endpoint OK, metrics protocol §5 hoặc `CHƯA CHẠY` nếu chưa deploy.

## 3. Thay đổi file dự kiến (SCOPE)

- `packages/core/backend/src/data_ingest/tasks.py` — gate 2 task; helper flag/testing; bookkeeping run log.
- `packages/core/backend/src/market_data/vnbroker_adapter.py` — lookback reduction; `_pick_latest_bar` fallback guard.
- `packages/core/backend/src/market_serving/realtime_prefetch.py` — refactor `_session_window_open` + `_session_gate_enabled`; shard fail-fast.
- `packages/core/backend/src/market_serving/vnbroker_materializer.py` — gate live REST trong materializer.
- `packages/core/backend/src/market_data/global_symbol_planner.py` — pre-check session trước child run log.
- `packages/core/backend/src/vninvest_core/contracts/admin_ops/views.py` — manual force bypass.
- Tests mới: session gate price board/warm/materializer; flag truth table; lookback call count/budget; `_pick_latest_bar` fallback; planner skip.

**Shared-file DENY LIST:** `AGENTS.md`, `AUDIT_LEDGER.md`, `plans/**`, budget, `package.json`, beat schedule trong `settings.py` không sửa (chỉ đọc). `docs/CODE_CHANGE_AUDIT_LEDGER.md` được claim cho phép ghi.

**Claim amendment (coordinator, trước B6):** thêm `packages/core/backend/src/market_serving/**` vào claim `CUT-DUPLICATE-LOAD-0121`; hiện claim chỉ có `config/**`, `data_ingest/**`, `market_data/**`. Nếu không amend, bỏ shard/materializer change khỏi SCOPE.

## 4. Test plan & regression matrix

Unit/contract:
1. `_session_gate_enabled` default production true, TESTING false, explicit override.
2. Truth table 8 tổ hợp flag.
3. Price board outside session returns skipped, mocks materializer not called, run log marked skipped.
4. Warm outside session returns skipped, mocks hydrate/apply_async not called, run log marked skipped.
5. Materializer outside session: `fetch_price_board_snapshots_batch` not called; DailyPrice fallback vẫn upsert.
6. In-session parity snapshot với số vàng.
7. `fetch_realtime_price` empty×3 then non-empty: old 4/new 1, `history` + budget assert.
8. Empty toàn bộ: `None`, failure recorded, 1 call.
9. `_pick_latest_bar` fallback ascending/descending.
10. Global planner outside session: no child run log, execution result skipped.
11. Admin manual outside session without force: run log skipped, no task; with force: task enqueued.

Regression matrix (VPS, baseline `ccc29ad5e`):
- `market_serving/tests/test_realtime_prefetch.py`
- `data_ingest/tests/test_tasks.py`
- `data_ingest/tests/test_queue_recovery_slice_c.py`
- `data_ingest/tests/test_intraday_bar_no_partial_overwrite.py`
- `market_data/tests/test_circuit_v2.py`
- `market_data/tests/test_provider_budget.py`
- `market_data/tests/test_provider_metrics.py`
- `market_data/tests/test_global_symbol_planner.py`
- `data_ingest/tests/test_views.py`
- `service_ops/tests/test_scheduler_catalog.py`
- `service_ops/tests/test_soc_tasks.py`
- `market_serving/tests/test_vnbroker_materializer_reference.py`

Lệnh VPS theo `docs/STAGING_VPS_RUNBOOK.md:421-475`: push nhánh, worktree tạm `/tmp/wt-cut-duplicate-load-0121`, DB tạm, `docker run ... manage.py test <labels> --noinput`, sau đó `DROP DATABASE`, remove worktree. Ghi pass/fail/skip trước thay đổi làm baseline.

## 5. Protocol đo staging (AC5b/AC8)

Deploy/verify:
- Push `feat/cut-duplicate-load-0121`.
- Trên VPS: `cd /opt/vninvest && git fetch origin feat/cut-duplicate-load-0121 && git worktree add /tmp/wt-cut-duplicate-load-0121 origin/feat/cut-duplicate-load-0121`.
- `bash /opt/vninvest/scripts/deploy-staging.sh` rồi `bash /opt/vninvest/scripts/deploy-staging.sh --verify`.
- Backend health: `curl -s http://127.0.0.1:8080/api/core/v1/health`.
- Flags: `docker exec vninvest-core-api python manage.py shell -c "import os; print({k: os.getenv(k) for k in ['TICKER_PREFETCH_SESSION_ONLY','PRICE_BOARD_SESSION_ONLY','WARM_INTRADAY_SESSION_ONLY']})"` và beat schedule qua Django settings.
- Teardown sau test: `DROP DATABASE`, remove worktree, prune (L-M08). Không dùng `deploy/CHARTS-TEST.md` (không track git).

Metrics protocol (ngoài phiên, cùng khung giờ):
1. Chọn cửa sổ ngoài phiên (ví dụ 22:00–23:59 ICT) và đọc trước deploy + sau deploy.
2. Đọc key literal, không `cache.keys()`:
   - `core:1:metrics:provider:VCI:price_board:success:1h`
   - `core:1:metrics:provider:KBS:price_board:success:1h`
   - `core:1:metrics:provider:VCI:realtime_price:success:1h`
   - `core:1:metrics:provider:KBS:realtime_price:success:1h`
   - các outcome `empty/error/rate_limited` tương ứng.
3. Control key L-V01: ghi `core:1:metrics:provider:CONTROL:realtime_price:success:1h = 42` bằng đúng đường đọc, đọc lại phải = 42, sau đó xóa key control.
4. Ghi tuổi cửa sổ: `redis-cli -n <db> ttl <key>` ⇒ age = 3600 - ttl. DB lấy từ `REDIS_URL`, không hardcode db 1.
5. Nếu cửa sổ đã reset giữa 2 mốc, ghi `CHƯA CHẠY` và không suy diễn %.

## 6. Rollback

- Set `PRICE_BOARD_SESSION_ONLY=false`, `WARM_INTRADAY_SESSION_ONLY=false`, `TICKER_PREFETCH_SESSION_ONLY=false` ⇒ gate disabled, hành vi 24/7 cũ. Restart worker/beat sau đổi env.
- Materializer live REST quay lại gọi provider ngoài phiên; DailyPrice fallback vẫn có.
- Lookback: revert `_fetch_realtime_price_with_quote_class` về tuple `(0,3,7,30)`; không ảnh hưởng data correctness.
- Flags không thay đổi budget/circuit.

## 7. Lessons áp dụng

`[L-002 (multi-agent.md:19), L-M02 (multi-agent.md:94 hoặc migrations.md:24), L-005, L-B01, L-B02, L-V01 (verification.md:10-21), L-V04 (verification.md:73-84), L-G02 (build-gates.md:19-33), L-M08 (multi-agent-2.md:48-61)]`

- L-V01: script đo phải có control key biết trước đáp án; nếu tool đo lỗi ⇒ loại toàn bộ bảng.
- L-V04: gate off claim phải có test dương tính gate on.
- L-G02: ghi `CHƯA ĐO`/`CHƯA CHẠY` thay vì suy diễn.
- L-M08: dọn container/worktree/DB tạm sau test staging.

## 8. Identity

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode-go/subq-savant-1.4-free#max, opencode/subq-savant-1.4-free#max
```

## 9. CHƯA XÁC MINH

- Baseline req/h thực tế theo provider/domain (S0 chưa có trong evidence này).
- Mức giảm % sau deploy (cần cửa sổ đo ≥1 phiên); không dùng ước lượng parent "60-80%".
- Whether 30-day single range đủ cho VCI/KBS (staging probe; nếu empty, cân nhắc fallback exception-only).
- Batch prefetch migration chưa làm; cần metrics để quyết định.
- Admin manual force path và audit trail chưa implement; plan chỉ định nghĩa contract.
- Trading calendar/lễ chưa có trong `_session_window_open`; residual tải trong ngày lễ (M4).
- Trùng hydrate-leg trong phiên chưa xử lý; defer theo O8 với dedupe cache key hiện có.

## 10. LIMIT

Tối đa 3 vòng audit B3/B8 cho lỗi plan/code. Lỗi ngoại cảnh (rate-limit/model unavailable) không tính và đổi model theo pool.

## 11. Phản biện B3 (vòng 1) → xử lý trong plan này

| Objection | Xử lý trong revision |
|---|---|
| subq-go O1 + subq-oc O1: đường thứ ba `materialize-symbol-snapshot-60s` | §1.1 gate live REST bằng `PRICE_BOARD_SESSION_ONLY`, giữ DailyPrice fallback EOD; claim amendment §3 |
| subq-oc O2 + subq-go O1: flag không độc lập | §1.2 refactor `_session_window_open` + `_session_gate_enabled(flag_env)`; truth table §4 |
| subq-go O2 + subq-oc O6: gate sớm làm kẹt `ServiceRunLog` | §1.6 bookkeeping beat/planner/manual; gate sau run log nếu có |
| subq-oc O3: AC3 không fail-before | §2 AC3 empty×3 rồi non-empty + budget assert |
| subq-go O3 + subq-oc O4: AC5 không đo được | §2 AC5a/AC5b + §5 protocol key literal + control |
| subq-oc O5: AC7 thiếu file/lệnh/baseline | §2 AC7 + §4 matrix + VPS runbook |
| subq-oc O7: staging verify/teardown thiếu | §5 deploy/verify/teardown |
| subq-go O4 + subq-oc O9: claim thiếu `market_serving/**` | §3 claim amendment |
| Minor (M1/L-M02, M2 wording, M3 `_pick_latest_bar`, M4 calendar, M5 retry, M6 continuation, M7 flag wording, M8 test dương tính, O8 in-session duplicate, O10 patch target, O11 30-day probe, O12 AC wording, O13 percentages) | §1.2, §1.3, §2, §9, §4 tương ứng |