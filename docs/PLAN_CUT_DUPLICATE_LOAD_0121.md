# PLAN: CUT-DUPLICATE-LOAD-0121 — S6 Cắt tải REST trùng 24/7

> Slice ID: `CUT-DUPLICATE-LOAD-0121` · Branch: `feat/cut-duplicate-load-0121` · Claim: `CUT-DUPLICATE-LOAD-0121` (CAS in-progress, heartbeat đầu phiên).
> Tác giả plan: planner Tier-E `opencode-go/beam-contributor#max`. Chỉ planning, **KHÔNG sửa source**.
> Bối cảnh: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` rev2 §2 F5, §8 dòng 224, §9.1 O3; predecessor `docs/PLAN_PROVIDER_BUDGET_0120.md`, `docs/PLAN_CIRCUIT_V2_0120.md`.
> Mục tiêu: đóng 2 lỗ hổng session gate 24/7 (`ingest-price-board-60s`, `warm-intraday-realtime-5m`) và triệt tiêu khuếch đại REST trong `fetch_realtime_price`, không đổi budget/circuit/routing/WS.

## 0. Bằng chứng đã tự mở đọc (HEAD `c6a6dfa67`)

| # | Claim | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | Session gate prefetch đã có | `market_serving/realtime_prefetch.py:68,138-167,366-377` | `_in_trading_session()` env `TICKER_PREFETCH_SESSION_ONLY`, default `True`; scheduler skip ngoài phiên |
| 2 | Prefetch shard gọi `fetch_realtime_price` | `market_serving/realtime_prefetch.py:492-501,599-608` | mỗi symbol 1 call |
| 3 | Price board beat | `vninvest_core/settings.py:760-765` | interval env `PRICE_BOARD_INTERVAL_SECONDS` default 180s |
| 4 | Price board task | `data_ingest/tasks.py:1004-1133` | không có session gate; gọi provider qua materializer |
| 5 | Warm intraday beat | `vninvest_core/settings.py:778-783` | interval env `WARM_INTRADAY_BEAT_INTERVAL_SECONDS` default 300s |
| 6 | Warm intraday task | `data_ingest/tasks.py:1153-1372` | không có session gate; hydrate-leg trùng với prefetch |
| 7 | Lookback khuếch đại | `market_data/vnbroker_adapter.py:649-678` | `_fetch_realtime_price_with_quote_class` lặp `(0,3,7,30)` |
| 8 | Latest-bar selection | `market_data/vnbroker_adapter.py:637-646` | `_pick_latest_bar` chọn max theo cột `time` |
| 9 | Provider metrics key | `market_data/provider_metrics.py:19,44-45` | `metrics:provider:{provider}:{domain}:{outcome}:{window}` (Django cache prefix `core:1`) |
| 10 | TESTING flag pattern | `market_data/provider_budget.py:123-147`, `market_data/vnbroker_provider_health.py:128-149` | default on production, default off trong TESTING trừ khi env explicit |
| 11 | Existing session gate tests | `market_serving/tests/test_realtime_prefetch.py:250-274` | patch `_in_trading_session`; disabled flag env |
| 12 | Price board tests | `data_ingest/tests/test_tasks.py:445-582` | baseline regression phải giữ xanh |
| 13 | Realtime price test | `service_ops/tests/test_soc_tasks.py:1142-1158` | `history` gọi 1 lần trên fixture |
| 14 | Provider budget acquire | `market_data/vnbroker_adapter.py:663-665` | mỗi lookback = 1 token `realtime_price` |

**Non-goals (KHÔNG làm trong S6):** routing S4, WS S3, đổi chu kỳ beat (trừ khi có bằng chứng), đổi budget/circuit, credential, engine/widget. Không sửa `src/lib/drawing`. Không fake data.

## 1. Phạm vi & quyết định thiết kế

### 1.1 Session gate 2 lỗ hổng 24/7

- Giữ nguyên helper `_in_trading_session()` và semantics hiện có (`Asia/Ho_Chi_Minh`, T2–T6, 08:30–15:30, env-tunable). Không phát minh cơ chế mới.
- Thêm gate ở **đầu** `fetch_and_upsert_price_board` và `warm_intraday_universe`, trước mọi DB/provider call. Ngoài phiên: trả `{'status':'skipped','reason':'outside_trading_session'}` và không enqueue continuation, không provider call.
- Trong phiên: hành vi cũ nguyên vẹn, kể cả coverage rotation và continuation chunk.
- EOD/daily ingestion không đổi: gate chỉ chặn 2 task này; `daily-backfill-prices-1700` và backfill task không bị ảnh hưởng.
- Freshness trong phiên giữ nguyên: price board vẫn cập nhật `SymbolSnapshot`; warm vẫn hydrate `IntradayTick`.

### 1.2 REST lookback khuếch đại

- `_fetch_realtime_price_with_quote_class` hiện lặp `lookback_days in (0,3,7,30)` tối đa 4 REST/mã. Vì `_pick_latest_bar` đã chọn bar mới nhất theo cột `time`, một range đủ rộng trả cùng kết quả latest.
- **Chốt:** giảm xuống **1 REST/mã**, gọi `history(start=today-30d, end=today, interval='1D')` duy nhất. Giữ output parity cho fixture và mọi case có dữ liệu trong 30 ngày gần nhất (bao gồm cuối tuần/lễ Tet trong 30 ngày).
- Nếu frame rỗng/exception: giữ semantics cũ (None + failure recording khi `record_outcome=True`), không retry lookback.
- Budget: 1 token `realtime_price`/mã thay vì tối đa 4. Provider metrics ghi 1 call.

### 1.3 Shard prefetch

- Giữ `prefetch_realtime_ticker_shard` gọi `fetch_realtime_price` per symbol (không đổi sang batch trong slice này). Lý do: batch price-board chỉ lấy snapshot hôm nay và không có lookback; realtime prefetch cần latest bar và circuit per-symbol. Nếu metrics S0 sau deploy cho thấy per-symbol `realtime_price` vẫn là top consumer, batch migration sẽ là slice riêng có bằng chứng req thực tế.
- Session gate scheduler đã có; shard task nên fail-fast ngoài phiên: thêm check `_in_trading_session()` ở đầu shard (trả `skipped_offhours`) để tránh shard enqueued trước khi gate scheduler kịp skip hoặc task retry. Đây là phòng thủ thứ hai, không thay gate scheduler.

### 1.4 Flags rollback

| Flag | Default production | Default TESTING | Semantics |
|---|---|---|---|
| `TICKER_PREFETCH_SESSION_ONLY` | on (giữ hiện trạng) | on (không đổi behavior cũ) | scheduler/shard gate |
| `PRICE_BOARD_SESSION_ONLY` | on | off unless env explicit true | gate price board |
| `WARM_INTRADAY_SESSION_ONLY` | on | off unless env explicit true | gate warm intraday |

- Pattern theo S1/S2: `_is_testing()` default false trong TESTING, env explicit `true/1/yes/on` bật. Production default true nếu env None.
- Rollback thật: set flag `false` ⇒ gate disabled ⇒ `_in_trading_session()` trả `True` ⇒ hành vi 24/7 cũ.
- Không đổi `DEFAULT_SESSION_ONLY` hiện có để không phá test cũ của realtime prefetch.

## 2. AC (Given/When/Then)

- **AC1 (ngoài phiên skip):** Given mock time/helper `_in_trading_session=False` (hoặc env flag false? no—mock gate), When `fetch_and_upsert_price_board.run()` / `warm_intraday_universe.run()` chạy, Then trả `status='skipped', reason='outside_trading_session'`, mock provider/adapter call count = 0, không enqueue continuation. Test dương tính: gate True ⇒ task chạy và gọi provider/materializer.
- **AC2 (trong phiên parity):** Given gate True, When chạy 2 task với fixture hiện có, Then kết quả/output giống baseline pre-change (rows upserted/warmed, continuation behavior).
- **AC3 (lookback):** Given mock `quote_client.history` trả frame non-empty ở call đầu, When `fetch_realtime_price('VNM', source='VCI')`, Then `history` được gọi đúng **1 lần** với `start=today-30d`, và output dict không đổi. Given empty frame, Then trả `None` và record failure khi `record_outcome=True`.
- **AC4 (rollback flags):** Given TESTING hoặc production, set từng flag `false`, Then gate disabled và task chạy provider như cũ; set `true` ⇒ gate hoạt động.
- **AC5 (req/h đo):** Dùng metrics S0. Trước deploy: đọc `core:1:metrics:provider:*:1h` cho `price_board`, `realtime_price`. Sau deploy + ít nhất 1 phiên giao dịch: đọc lại và ghi delta. Nếu chưa có cửa sổ đo ⇒ `CHƯA CHẠY` + lệnh tái hiện, không suy diễn %.
- **AC6 (freshness EOD):** Trong phiên, price board cập nhật `SymbolSnapshot` (test dữ liệu ghi). Ngoài phiên, price board skip và không ghi đè dữ liệu trong phiên. Daily backfill 17:00 không bị ảnh hưởng.
- **AC7 (regression):** Chạy test cũ liên quan (`test_tasks`, `test_realtime_prefetch`, `test_provider_budget`, `test_soc_tasks`, `test_vnbroker_materializer_reference`) trên commit baseline `c6a6dfa67`; không đỏ mới. Ghi sha + tên test.
- **AC8 (post-deploy):** Beat schedule không đổi (180s/300s), flags hiển thị đúng trên staging, metrics giảm hoặc `CHƯA CHẠY` nếu chưa deploy. Xác minh từ ngoài qua `health.json`.

## 3. Thay đổi file dự kiến (SCOPE)

- `packages/core/backend/src/data_ingest/tasks.py` — thêm session gate vào 2 task; helper flag/testing.
- `packages/core/backend/src/market_data/vnbroker_adapter.py` — lookback reduction.
- `packages/core/backend/src/market_serving/realtime_prefetch.py` — fail-fast shard gate (optional defense) + helper nếu cần.
- Tests mới: session gate price board/warm; lookback call count; flag rollback.

**Shared-file DENY LIST:** `AGENTS.md`, `AUDIT_LEDGER.md`, `plans/**`, budget, `package.json`, `settings.py` beat schedule không sửa (chỉ đọc). Nếu cần env default trong settings, cân nhắc thêm env doc, không đổi interval.

## 4. Test plan

1. Unit: `_session_gate_enabled('PRICE_BOARD_SESSION_ONLY')` default production true, TESTING false, explicit override.
2. Unit: price board outside session returns skipped and mocks materializer not called.
3. Unit: warm outside session returns skipped, mocks `_hydrate...`/apply_async not called.
4. Unit: in-session parity snapshot.
5. Unit: `fetch_realtime_price` calls `history` once with start=today-30d; output same.
6. Regression: suites listed AC7.
7. Staging: metrics before/after.

## 5. Lệnh đo staging (AC5/AC8)

```bash
# Trước/sau deploy, trong Django shell trên VPS staging
python manage.py shell -c "
from django.core.cache import cache
keys = [k for k in cache.keys('core:1:metrics:provider:*:1h') if ':price_board:' in k or ':realtime_price:' in k]
print({k: cache.get(k) for k in keys})
"
```

Nếu cache backend không hỗ trợ `keys`, dùng `redis-cli -n 1 --scan --pattern 'core:1:metrics:provider:*:1h'`.

## 6. Rollback

- Set `PRICE_BOARD_SESSION_ONLY=false`, `WARM_INTRADAY_SESSION_ONLY=false`, `TICKER_PREFETCH_SESSION_ONLY=false` ⇒ gate disabled, hành vi 24/7 cũ.
- Lookback: revert `_fetch_realtime_price_with_quote_class` về tuple `(0,3,7,30)`; không ảnh hưởng data correctness.
- Flags không thay đổi budget/circuit.

## 7. Lessons áp dụng

`[L-002 (multi-agent.md:19), L-M02 (multi-agent.md:19 / migrations.md), L-005, L-B01, L-B02, L-V01 (verification.md:10-21), L-V04 (verification.md:73-84), L-G02 (build-gates.md:19-33), L-M08 (multi-agent-2.md:48-61)]`

- L-V01: mọi script đo metrics phải có control case biết trước đáp án; nếu tool đo lỗi ⇒ loại toàn bộ bảng.
- L-V04: gate off claim phải có test dương tính (gate on chạy provider).
- L-G02: ghi `CHƯA ĐO`/`CHƯA CHẠY` thay vì suy diễn.
- L-M08: dọn container/worktree tạm sau test staging.

## 8. Identity

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode-go/subq-savant-1.4-free#max, opencode/subq-savant-1.4-free#max
```

## 9. CHƯA XÁC MINH

- Baseline req/h thực tế theo provider/domain (S0 chưa có trong evidence này).
- Mức giảm % sau deploy (cần cửa sổ đo ≥1 phiên).
- Whether 30-day single range đủ cho mọi provider history (cần verify trên VCI/KBS; nếu provider trả empty cho range dài, fallback có thể cần 2-step).
- Batch prefetch migration chưa làm; cần metrics để quyết định.
- Admin manual trigger behavior outside session (có thể cần override) chưa chốt; mặc định skip để bảo vệ provider.

## 10. LIMIT

Tối đa 3 vòng audit B3/B8 cho lỗi plan/code. Lỗi ngoại cảnh (rate-limit/model unavailable) không tính và đổi model theo pool.