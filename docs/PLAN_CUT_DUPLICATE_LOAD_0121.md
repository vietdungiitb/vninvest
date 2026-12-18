# PLAN: CUT-DUPLICATE-LOAD-0121 — S6 Cắt tải REST trùng 24/7 (revision B3 vòng 2)

> Slice ID: `CUT-DUPLICATE-LOAD-0121` · Branch: `feat/cut-duplicate-load-0121` · Claim: `CUT-DUPLICATE-LOAD-0121` (CAS in-progress, heartbeat đầu phiên).
> Tác giả plan: planner Tier-E `opencode-go/beam-contributor#max`. Chỉ planning, **KHÔNG sửa source**.
> Bối cảnh: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` rev2 §2 F5, §8 dòng 224, §9.1 O3; predecessor `docs/PLAN_PROVIDER_BUDGET_0120.md`, `docs/PLAN_CIRCUIT_V2_0120.md`.
> Revision này đóng objection B3 vòng 2 (auditor subq-go @ `a824ae5b6`, auditor subq-oc @ `0763b1391`); plan trước `a6f02a951`.
> Mục tiêu: đóng các lỗ hổng session gate 24/7, triệt tiêu khuếch đại REST trong `fetch_realtime_price`, không đổi budget/circuit/routing/WS/beat interval.

## 0. Bằng chứng đã tự mở đọc (HEAD audit `a6f02a951`; code baseline `c6a6dfa67`, ancestor đã chứng minh)

| # | Claim | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | Session gate prefetch đã có | `market_serving/realtime_prefetch.py:68,138-167,366-377` | `_in_trading_session()` env `TICKER_PREFETCH_SESSION_ONLY`, default `True`; scheduler skip ngoài phiên |
| 2 | Prefetch shard gọi `fetch_realtime_price` | `market_serving/realtime_prefetch.py:492-501,599-608` | mỗi symbol 1 call |
| 3 | Price board beat | `vninvest_core/settings.py:760-765` | interval env `PRICE_BOARD_INTERVAL_SECONDS` default 180s |
| 4 | Price board task | `data_ingest/tasks.py:1004-1133` | không có session gate; gọi provider qua materializer |
| 5 | Warm intraday beat | `vninvest_core/settings.py:778-783` | interval env `WARM_INTRADAY_BEAT_INTERVAL_SECONDS` default 300s |
| 6 | Warm intraday task | `data_ingest/tasks.py:1153-1374` | không có session gate; chunk/continuation `:1268-1295` |
| 7 | Materializer beat thứ ba | `vninvest_core/settings.py:656-661`, `market_serving/materializers.py:25-46`, `market_serving/vnbroker_materializer.py:142,196-197,245-257` | chạy 300s 24/7, gate chỉ live REST, giữ DailyPrice fallback |
| 8 | Lookback khuếch đại | `market_data/vnbroker_adapter.py:649-678` | `_fetch_realtime_price_with_quote_class` lặp `(0,3,7,30)` |
| 9 | Latest-bar selection | `market_data/vnbroker_adapter.py:637-646` | `_pick_latest_bar` max theo cột `time`, fallback `iloc[0]` |
| 10 | Provider metrics key | `market_data/provider_metrics.py:19,44-45,60-67` | `metrics:provider:{provider}:{domain}:{outcome}:{window}`; fixed window từ lần ghi đầu |
| 11 | TESTING flag pattern | `market_data/provider_budget.py:123-147`, `market_data/vnbroker_provider_health.py:128-149` | production default on, TESTING default off trừ env explicit |
| 12 | Existing session gate tests | `market_serving/tests/test_realtime_prefetch.py:250-274` | 4 test session gate |
| 13 | Price board tests | `data_ingest/tests/test_tasks.py:445-581` | 3 test price board |
| 14 | Warm tests | `data_ingest/tests/test_queue_recovery_slice_c.py:17-90`, `data_ingest/tests/test_intraday_bar_no_partial_overwrite.py:146-164` | warm run thật |
| 15 | Materializer tests | `market_serving/tests/test_queue_recovery_snapshot_bulk.py:39-92` | batch fetch trực tiếp |
| 16 | Realtime price tests | `service_ops/tests/test_soc_tasks.py:1142-1158`, `market_data/tests/test_vnbroker_realtime_latest.py:26-32` | history/latest-bar |
| 17 | Provider budget acquire | `market_data/vnbroker_adapter.py:663-665` | mỗi lookback = 1 token `realtime_price` |
| 18 | Global planner queue-tier | `market_data/global_symbol_planner.py:186-195,227-236,385,102`, `service_ops/tasks.py:1082-1204` | child run log `queued`, gọi `.run(...)` trực tiếp |
| 19 | Manual trigger reachable | `data_ingest/views.py:218-234` | tạo run log queued rồi enqueue |
| 20 | Admin ops decommissioned | `vninvest_core/urls.py:75-76` | `/api/admin-ops/*` trả 410 |
| 21 | Staging runbook | `docs/STAGING_VPS_RUNBOOK.md:186-190,223,421-475`, `scripts/deploy-staging.sh:12-13,136-140` | deploy mặc định `dev` |

**Non-goals (KHÔNG làm trong S6):** routing S4, WS S3, đổi chu kỳ beat, đổi budget/circuit, credential, engine/widget. Không sửa `src/lib/drawing`. Không fake data. Không sửa `/api/admin-ops/*`.

## 1. Phạm vi & quyết định thiết kế

### 1.1 Ba đường tải 24/7, chỉ provider REST bị gate

1. `ingest-price-board-60s` (`settings.py:760-765`, task `data_ingest/tasks.py:1004`): gate ngoài phiên.
2. `warm-intraday-realtime-5m` (`settings.py:778-783`, task `data_ingest/tasks.py:1153`): gate ngoài phiên.
3. `materialize-symbol-snapshot-60s` (`settings.py:656-661`, `market_serving/materializers.py:25-46`, `market_serving/vnbroker_materializer.py:142,196-197,245-257`): gate **chỉ phần gọi provider REST** (`fetch_price_board_snapshots_batch`) bằng `PRICE_BOARD_SESSION_ONLY`; phần DailyPrice fallback vẫn chạy ngoài phiên để giữ freshness EOD. Không gate toàn bộ materializer.

### 1.2 Session gate: giữ helper cũ, thêm wrapper flag-aware

- Không đổi `_in_trading_session()` hiện hữu (`realtime_prefetch.py:138-166`). Nó vẫn đọc `TICKER_PREFETCH_SESSION_ONLY`, default `True`, và rollback flag false ⇒ chạy 24/7.
- Thêm wrapper cho các gate mới:
  - `_session_gate_enabled(flag_env)` trả `True` chỉ khi gate bật (env explicit true, hoặc production default on / TESTING default off theo flag).
  - `_session_allows(flag_env, now=None) = (not _session_gate_enabled(flag_env)) or _session_window_open(now)`.
  - `_session_window_open(now=None)` là phần thời gian tách từ helper cũ.
- Mỗi gate mới dùng wrapper riêng theo flag của nó:
  - price board: `_session_allows('PRICE_BOARD_SESSION_ONLY', now)`
  - warm intraday: `_session_allows('WARM_INTRADAY_SESSION_ONLY', now)`
  - materializer live REST: `_session_allows('PRICE_BOARD_SESSION_ONLY', now)`
- Công thức rollback đúng: flag false ⇒ `_session_gate_enabled` false ⇒ `_session_allows` true ⇒ gate tắt ⇒ chạy 24/7. Flag true + ngoài phiên ⇒ skip.
- TESTING default:
  - `TICKER_PREFETCH_SESSION_ONLY`: giữ default hiện tại (không TESTING-aware), để 4 test session gate (`test_realtime_prefetch.py:250-260`) và 5 test shard (`:290,372,396,405,439`) xanh.
  - `PRICE_BOARD_SESSION_ONLY`, `WARM_INTRADAY_SESSION_ONLY`: production default on, TESTING default off trừ env explicit true (pattern S1/S2).
- Truth table tối thiểu: flag off ⇒ allow mọi thời điểm; flag on + ngoài giờ ⇒ skip; flag on + trong giờ ⇒ allow; TESTING default off cho flag mới ⇒ allow (gate tắt) trong unit test trừ khi set env tường minh.

### 1.3 REST lookback khuếch đại

- `_fetch_realtime_price_with_quote_class` hiện lặp `lookback_days in (0,3,7,30)` tối đa 4 REST/mã. Vì `_pick_latest_bar` chọn bar mới nhất theo cột `time`, một range đủ rộng trả cùng latest bar.
- **Chốt:** giảm xuống **1 REST/mã** trong đường bình thường, gọi `history(start=today-30d, end=today, interval='1D')` duy nhất.
- Nếu `history` raise exception: giữ semantics failure (record failure khi `record_outcome=True`, trả `None`), không retry. Nếu frame rỗng: trả `None`, không retry. Rủi ro transient và 30-day range sẽ được staging probe xác minh.
- `_pick_latest_bar` fallback khi không parse được `time`:
  - nếu cột `time` tồn tại và parse được ít nhất 1 giá trị ⇒ chọn `idxmax`.
  - nếu cột `time` tồn tại nhưng không parse được ⇒ so chuỗi thô `str(frame['time'].iloc[0])` với `str(frame['time'].iloc[-1])`; nếu giá trị đầu lớn hơn giá trị cuối ⇒ frame descending ⇒ `iloc[0]`; ngược lại ⇒ `iloc[-1]`.
  - nếu không có cột `time` ⇒ giữ `iloc[0]` như hiện tại (test ghim).
- Budget: 1 token `realtime_price`/mã trong đường bình thường thay vì tối đa 4. Provider metrics ghi 1 call/fetch (không theo lookback).

### 1.4 Shard prefetch

- Giữ `prefetch_realtime_ticker_shard` gọi `fetch_realtime_price` per symbol. Không đổi sang batch trong slice này vì batch price-board chỉ lấy snapshot hôm nay và không có lookback; realtime prefetch cần latest bar và circuit per-symbol. Nếu metrics sau deploy cho thấy per-symbol `realtime_price` vẫn là top consumer, batch migration sẽ là slice riêng có bằng chứng req thực tế.
- Session gate scheduler đã có; shard task thêm fail-fast ngoài phiên ở đầu shard (trả `skipped_offhours`) để tránh shard enqueued trước khi gate scheduler kịp skip hoặc task retry. Đây là phòng thủ thứ hai.

### 1.5 Flags rollback

| Flag | Default production | Default TESTING | Semantics |
|---|---|---|---|
| `TICKER_PREFETCH_SESSION_ONLY` | on (giữ hiện trạng) | on (không đổi behavior cũ) | scheduler/shard gate |
| `PRICE_BOARD_SESSION_ONLY` | on | off unless env explicit true | price board + materializer live REST gate |
| `WARM_INTRADAY_SESSION_ONLY` | on | off unless env explicit true | warm intraday gate |

- Rollback thật: set flag `false` ⇒ `_session_gate_enabled` false ⇒ `_session_allows` true ⇒ gate tắt ⇒ chạy 24/7. Restart worker/beat sau đổi env.
- Materializer live REST quay lại gọi provider ngoài phiên; DailyPrice fallback vẫn có.
- Không thay đổi beat interval 180s/300s.

### 1.6 Gate placement & bookkeeping (beat / planner / manual)

- Gate phải chạy **sau** khi `ServiceRunLog` đã tồn tại nếu caller truyền `service_run_log_id`, và đánh dấu log `status='skipped'`, `output_summary={'reason':'outside_trading_session','gate_flag':...}`, `finished_at=now()` trước khi return. Không để log kẹt `queued`.
- Beat path (không có run log): gate ở đầu task, return `{'status':'skipped','reason':'outside_trading_session'}`.
- Global planner queue-tier (`service_ops/tasks.py:1082-1204`, `global_symbol_planner.py:186-236`): pre-check phải dùng cùng wrapper flag-aware:
  - price board items: `_session_allows('PRICE_BOARD_SESSION_ONLY')`
  - warm/intraday items: `_session_allows('WARM_INTRADAY_SESSION_ONLY')`
  Nếu ngoài phiên và gate bật, không tạo child run log, append `execution_results` với `summary.status='skipped'` (hoặc field top-level nếu schema cho phép, nhưng hiện schema để status trong `summary`), không gọi task. Tránh reconciler gắn `failed` cho log `queued`.
- Parent status: nếu mọi item bị skip do session, parent không được `success`; map `skipped` khi không có item executed, `partial` khi có một phần executed, `success` khi executed và không failed.
- Manual trigger reachable: `data_ingest/views.py:218-234` (price board) là đường thật. Default obey gate. Nếu ngoài phiên và không force, view đánh dấu run log `skipped` và trả response `status='skipped'` mà không enqueue task. `?force=true` (admin only) xuyên `force_session_override=True` qua task kwargs tới gate price board/warm/materializer; phải ghi `input_summary.force_session_override=true` trong run log. Force path không dùng cho beat/planner.
- Materializer beat: gate chỉ live REST; nếu ngoài phiên, trả `status='skipped_live_rest'` nhưng vẫn chạy DailyPrice fallback và upsert snapshot từ DB.

## 2. AC (Given/When/Then)

- **AC1 (ngoài phiên skip):** Given gate bật và `_session_window_open` trả False (mock helper thời gian, không dùng env false), When `fetch_and_upsert_price_board.run()` / `warm_intraday_universe.run()` chạy, Then trả `status='skipped', reason='outside_trading_session'`, mock provider/adapter call count = 0, không enqueue continuation. Test dương tính: gate bật + trong phiên ⇒ task chạy và gọi provider/materializer (L-V04). Patch target: `market_serving.realtime_prefetch._session_window_open` nếu import lazy, hoặc `data_ingest.tasks.*` nếu import top-level.
- **AC2 (trong phiên parity):** Given gate bật, When chạy 2 task với fixture hiện có, Then số `upserted/warmed`, continuation behavior và output shape giống baseline `a6f02a951`. Ghi số vàng trong test (không PASS cảm tính).
- **AC3 (lookback fail-before):** Case A: fixture non-empty ở call đầu ⇒ `history` 1 lần, `acquire_provider_budget` 1 lần, output parity. Case B: `side_effect=[empty, empty, empty, non_empty]` ⇒ code cũ 4 call, code mới 1 call với `start=today-30d`, budget 1. Case C: empty toàn bộ ⇒ `None`, failure recorded khi `record_outcome=True`, `history` 1 lần.
- **AC4 (rollback flags):** Given TESTING hoặc production, set từng flag `false`, Then gate tắt và task chạy provider như cũ kể cả ngoài phiên; set `true` ⇒ gate hoạt động. Test truth table 8 tổ hợp chính.
- **AC5a (lookback đo được bằng test):** Given mock empty 3 lần rồi non-empty, Then assert `history.call_count == 1` và `acquire_provider_budget.call_count == 1`. `provider_metrics` không dùng cho phần này vì chỉ ghi 1 lần/fetch.
- **AC5b (req/h staging):** Protocol §5: delta trong cùng cửa sổ 1h, đọc 2 lần cách ≥300s; assert 	tl2 < ttl1 và count2 >= count1 (nếu không ⇒ bỏ số, chờ window kế). Tính rate theo TỪNG key provider×domain: ate/h = (count2-count1)*3600/(t2-t1). Domain đo: price_board, ealtime_price, intraday. Missing key = 0. Control key raw. Nếu TTL age >3000s thì chờ window kế. AC5b chỉ PASS sau bước (c) §5.
- **AC6 (freshness EOD):** Trong phiên, price board cập nhật `SymbolSnapshot` (test dữ liệu ghi). Ngoài phiên, price board skip và không ghi đè live; materializer vẫn chạy DailyPrice fallback và cập nhật snapshot từ DB. Daily backfill 17:00 không bị ảnh hưởng.
- **AC7 (regression matrix):** Chạy đúng danh sách test §4 trên VPS, baseline pin `a6f02a951` (code-identical `c6a6dfa67`), ghi pass/fail/skip trước thay đổi. Không đỏ mới.
- **AC8 (post-deploy):** Beat schedule không đổi (180s/300s), flags/env hiển thị đúng trên staging qua Django shell/Docker env, backend health endpoint OK, metrics protocol §5 hoặc `CHƯA CHẠY` nếu chưa deploy.
- **AC9 (probe 30-day):** Lệnh probe trên staging:
  ```bash
  python manage.py shell -c "
  from datetime import date, timedelta
  from market_data.vnbroker_adapter import _load_quote_class
  today = date.today()
  start = (today - timedelta(days=30)).isoformat()
  for source in ('VCI', 'KBS'):
      qc = _load_quote_class(source)
      q = qc(symbol='VNM')
      df = q.history(start=start, end=today.isoformat(), interval='1D', show_log=False)
      print(source, 'rows=', len(df) if df is not None else 0)
  "
  ```
  Kỳ vọng: mỗi provider trả frame non-empty cho mã thanh khoản. Nếu provider trả empty/exception, contingency: giữ lookback cũ `(0,3,7,30)` cho provider đó, ghi `CHƯA XÁC MINH` và không bật no-retry production cho provider đó cho đến khi có bằng chứng.

## 3. Thay đổi file dự kiến (SCOPE)

- `packages/core/backend/src/data_ingest/tasks.py` — gate 2 task; helper flag/testing; bookkeeping run log; `force_session_override` kwarg.
- `packages/core/backend/src/market_data/vnbroker_adapter.py` — lookback reduction; `_pick_latest_bar` fallback guard.
- `packages/core/backend/src/market_serving/realtime_prefetch.py` — tách `_session_window_open` + `_session_gate_enabled` + `_session_allows`; shard fail-fast.
- `packages/core/backend/src/market_serving/vnbroker_materializer.py` — gate live REST trong materializer.
- `packages/core/backend/src/market_data/global_symbol_planner.py` — pre-check flag-aware trước child run log; status mapping.
- `packages/core/backend/src/data_ingest/views.py` — manual force bypass cho price board.
- Tests mới: session gate price board/warm/materializer; flag truth table; lookback call count/budget; `_pick_latest_bar` fallback; planner skip; manual force.

**Shared-file DENY LIST:** `AGENTS.md`, `AUDIT_LEDGER.md`, `plans/**`, budget, `package.json`, beat schedule trong `settings.py` không sửa (chỉ đọc). `docs/CODE_CHANGE_AUDIT_LEDGER.md` được claim cho phép ghi.

**Claim status (không cần amend):** claim `CUT-DUPLICATE-LOAD-0121` trên `origin/vnsc-claims` hiện có 9 files, gồm `packages/core/backend/src/market_serving/**` và các path trong SCOPE trừ `admin_ops` (đã loại khỏi SCOPE). Nếu muốn giữ force path ở admin view, phải amend claim thêm `vninvest_core/contracts/admin_ops/**`; plan này chọn không làm.

## 4. Test plan & regression matrix

Unit/contract:
1. `_session_gate_enabled` default production true, TESTING false cho flag mới; legacy prefetch giữ default on.
2. Truth table 8 tổ hợp flag.
3. Price board outside session returns skipped, mocks materializer not called, run log marked skipped.
4. Warm outside session returns skipped, mocks hydrate/apply_async not called, run log marked skipped.
5. Materializer outside session: `fetch_price_board_snapshots_batch` not called; DailyPrice fallback vẫn upsert.
6. In-session parity snapshot với số vàng.
7. `fetch_realtime_price` Case A/B/C theo AC3.
8. `_pick_latest_bar` fallback ascending/descending/no-time.
9. Global planner outside session: no child run log, execution result `summary.status='skipped'`.
10. Manual force outside session without force: run log skipped, no task; with force: task enqueued.
11. Planner parent status mapping skipped/partial/success.

Regression matrix (VPS, baseline `a6f02a951`):
- `market_serving/tests/test_realtime_prefetch.py`
- `market_serving/tests/test_queue_recovery_snapshot_bulk.py`
- `data_ingest/tests/test_tasks.py`
- `data_ingest/tests/test_queue_recovery_slice_c.py`
- `data_ingest/tests/test_intraday_bar_no_partial_overwrite.py`
- `market_data/tests/test_circuit_v2.py`
- `market_data/tests/test_provider_budget.py`
- `market_data/tests/test_provider_metrics.py`
- `market_data/tests/test_global_symbol_planner.py`
- `market_data/tests/test_vnbroker_realtime_latest.py`
- `data_ingest/tests/test_views.py`
- `service_ops/tests/test_scheduler_catalog.py`
- `service_ops/tests/test_soc_tasks.py`
- `market_serving/tests/test_vnbroker_materializer_reference.py`

Danh sách test phải pass theo default mới:
- `test_realtime_prefetch.py:250-252` (in-session true)
- `:254-256` (offhours false)
- `:258-260` (weekend false)
- `:262-274` (flag false true)
- `:290,372,396,405,439` (shard `.run`)

Lệnh VPS theo `docs/STAGING_VPS_RUNBOOK.md:421-475`: push nhánh, worktree tạm `/tmp/wt-cut-duplicate-load-0121`, DB tạm, `docker run ... manage.py test <labels> --noinput`, sau đó `DROP DATABASE`, remove worktree. Ghi pass/fail/skip trước thay đổi làm baseline.

## 5. Protocol deploy & đo staging (AC5b/AC8)

Thứ tự bắt buộc:
1. Baseline ngoài phiên trên staging hiện tại trước merge: đo code `dev` hiện tại bằng protocol bên dưới.
2. Merge PR `feat/cut-duplicate-load-0121` vào `dev`.
3. Deploy staging từ `dev` (lúc này dev chứa slice): `cd /opt/vninvest && REPO_BRANCH=dev bash scripts/deploy-staging.sh` rồi `bash scripts/deploy-staging.sh --verify`. Coordinator giữ resource `staging-deploy` qua coord-claim trước khi deploy.
4. Verify commit đang chạy khớp sha merge trước khi lấy số.
5. Đo lại cùng điều kiện ngoài phiên sau deploy.
6. AC5b/AC8 chỉ PASS sau bước 5; trước đó ghi `CHƯA CHẠY`.

Deploy/verify/teardown:
- Push `feat/cut-duplicate-load-0121`.
- Trên VPS: `cd /opt/vninvest && git fetch origin feat/cut-duplicate-load-0121 && git worktree add /tmp/wt-cut-duplicate-load-0121 origin/feat/cut-duplicate-load-0121`.
- Backend health: `curl -s http://127.0.0.1:8080/api/core/v1/health` (route thật, không dùng `:223`).
- Flags: Django shell đọc env 4 flag (TICKER_PREFETCH_SESSION_ONLY, TICKER_PREFETCH_SHARD_SESSION_ONLY, PRICE_BOARD_SESSION_ONLY, WARM_INTRADAY_SESSION_ONLY).
- Beat schedule: Django settings.
- Teardown sau test: `DROP DATABASE`, remove worktree, prune (L-M08). Không dùng `deploy/CHARTS-TEST.md` (không track git).

Metrics protocol (ngoài phiên, cùng khung giờ):
1. Chọn cửa sổ ngoài phiên, đọc 2 lần cách ≥300s trong cùng cửa sổ 1h. Assert `ttl2 < ttl1` và `count2 >= count1` cho TỪNG key; nếu không ⇒ bỏ số và chờ window kế.
2. rate/h theo từng key = (count2-count1) * 3600 / (t2-t1). Nếu TTL age >3000s, chờ window kế.
3. Missing key = 0.
4. Đọc key raw bằng `redis-cli -n <db>` với DB lấy từ `REDIS_URL`, không hardcode db 1. Key đầy đủ:
   - `core:1:metrics:provider:{provider}:price_board:{outcome}:1h`
   - `core:1:metrics:provider:{provider}:realtime_price:{outcome}:1h`
   - `core:1:metrics:provider:{provider}:intraday:{outcome}:1h`
   outcome ∈ {success, empty, error, rate_limited}.
5. Đọc cả 4 provider (`VCI`, `KBS`, `DNSE`, `SSI`) vì source thật có thể là provider được preferred.
6. Control key L-V01: ghi raw bằng `redis-cli SET core:1:metrics:provider:CONTROL:realtime_price:success:1h 42`, đọc raw bằng `redis-cli GET`, phải = 42; sau đó `DEL`. Không dùng `cache.get/set` cho control để tránh double-prefix.
7. Ghi tuổi cửa sổ: `redis-cli -n <db> TTL <key>` ⇒ age = 3600 - ttl. Ghi sha dev baseline và sha merge vào evidence; verify commit đang chạy bằng `git -C /opt/vninvest rev-parse HEAD` và code-presence check `docker exec vninvest-core-api python -c "import market_serving.realtime_prefetch as m; print(hasattr(m,'_session_allows'))"` (health payload không có commit).

## 6. Rollback

- Set `PRICE_BOARD_SESSION_ONLY=false`, `WARM_INTRADAY_SESSION_ONLY=false`, `TICKER_PREFETCH_SESSION_ONLY=false` ⇒ gate tắt, hành vi 24/7 cũ. Restart worker/beat sau đổi env.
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
- Mức giảm % sau deploy (cần cửa sổ đo ≥1 phiên); không dùng ước lượng parent.
- Whether 30-day single range đủ cho VCI/KBS (AC9 staging probe; nếu empty/exception, giữ `CHƯA XÁC MINH` và không no-retry production).
- Batch prefetch migration chưa làm; cần metrics để quyết định.
- Manual force path chỉ có endpoint reachable cho price board; warm/materializer force contract được định nghĩa ở task/materializer level cho caller tương lai.
- Trading calendar/lễ chưa có trong `_session_window_open`; residual tải trong ngày lễ.
- Trùng hydrate-leg trong phiên chưa xử lý; defer với dedupe cache key hiện có.\n- Parent status mapping đầy đủ: ailed nếu task raise/failed; skipped nếu không item executed; partial nếu một phần executed; success nếu executed và không failed (global_symbol_planner.py:316-323, data_ingest/tasks.py:2435-2445).
- Continuation chunks sau 15:30 bị gate cắt; residual enqueue then skip nhanh, không provider call.

## 10. LIMIT

Tối đa 3 vòng audit B3/B8 cho lỗi plan/code. Lỗi ngoại cảnh (rate-limit/model unavailable) không tính và đổi model theo pool.

## 11. Phản biện B3 (vòng 1, 2 và 3) → xử lý trong plan này

| Objection | Xử lý trong revision |
|---|---|
| subq-go O1 + subq-oc O1: đường thứ ba `materialize-symbol-snapshot-60s` | §1.1 gate live REST bằng `PRICE_BOARD_SESSION_ONLY`, giữ DailyPrice fallback EOD; claim status §3 |
| subq-oc O2 + subq-go O1: flag không độc lập / formula sai | §1.2 wrapper `_session_allows` với công thức đúng; rollback §1.5 |
| subq-go O2 + subq-oc O6: gate sớm làm kẹt `ServiceRunLog` | §1.6 bookkeeping beat/planner/manual; status mapping |
| subq-oc O3: AC3 không fail-before | §2 AC3 Case A/B/C |
| subq-go O3 + subq-oc O4: AC5 không đo được | §2 AC5a/AC5b + §5 protocol |
| subq-oc O5: AC7 thiếu file/lệnh/baseline | §2 AC7 + §4 matrix + VPS runbook |
| subq-oc O7: staging verify/teardown thiếu | §5 deploy/verify/teardown |
| subq-go O4 + subq-oc O9: claim status | §3 claim hiện tại 9 files, không cần amend |
| r2 O14: công thức gate sai | §1.2 `_session_allows = not enabled or window_open` |
| r2 O15: TESTING default đỏ test ghim | §1.2 legacy prefetch giữ default on; flag mới TESTING off; §4 danh sách 9 test |
| r2 O16: planner pre-check bỏ qua flag | §1.6 pre-check flag-aware + status mapping |
| r2 O17: AC5b fixed-window không cho số | §2 AC5b + §5 delta protocol |
| r2 O18: deploy sai branch / claim staging | §5 thứ tự baseline → merge → deploy dev → đo |
| r2 O19: `_pick_latest_bar` guard mơ hồ | §1.3 fallback algorithm |
| r2 O20: claim/matrix thiếu | §3 claim status + §4 matrix thêm 2 file |
| r2 O21: probe 30-day không AC | §2 AC9 |
| r2 O22: wording AC1/AC5b | §2 AC1/AC5b |
| r3 O1-r3/R1: shard gate helper riêng TESTING-aware | §1.2 env TICKER_PREFETCH_SHARD_SESSION_ONLY, §1.4, §1.5, §4 9 test |\n| r3 R2: AC5b assert window + per-key + intraday | §2 AC5b, §5 protocol |\n| r3 R3: force-materializer removed (no caller) | §1.6, §3, §9 |\n| r3 R4: AC9 lệnh probe + verify commit | §2 AC9, §5 |\n| r3 M1-M8: traceability/import/duplicate time/failed mapping | §1.2, §1.6, §2, §11 |\n| Minor r1/r2/r3 còn lại | §1.3, §4, §9, §10 tương ứng |