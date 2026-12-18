# B3 VERDICT — CUT-DUPLICATE-LOAD-0121 (auditor: subq-go)

> Slice `CUT-DUPLICATE-LOAD-0121` · branch `feat/cut-duplicate-load-0121` · worktree `D:\Mujoco Projects\wt\cut-duplicate-load-0121`
> Đối tượng: `docs/PLAN_CUT_DUPLICATE_LOAD_0121.md` @ `ccc29ad5e` (HEAD worktree; `origin/dev` = `a5baffd3d`, plan là 2 commit trên dev)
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

Hướng sửa của plan đúng bản chất (chặn 2 lỗ hổng 24/7, giảm lookback). 4 objection chặn O1–O4 đều sửa được trong 1 vòng, không cần đập lại plan. 8 điểm nhỏ M1–M8 ở §3.

---

## 1. Bảng kiểm citation (plan mục 0 — 14 dòng)

Mỗi dòng dưới đây đã tự mở file:line trong worktree tại `ccc29ad5e`.

| # | Plan claim | Kết quả kiểm |
|---|---|---|
| 1 | `realtime_prefetch.py:68,138-167,366-377` gate đã có | ĐÚNG — `DEFAULT_SESSION_ONLY=True` dòng 68; `_in_trading_session()` 138-166; scheduler skip 366-377 |
| 2 | `realtime_prefetch.py:492-501,599-608` shard gọi `fetch_realtime_price`/symbol | ĐÚNG — shard 492; import 501; vòng 599; call 606-608 |
| 3 | `settings.py:760-765` price board beat | ĐÚNG — interval env default 180s dòng 762 |
| 4 | `tasks.py:1004-1133` price board task, không gate | ĐÚNG — không có `_in_trading_session` trong `data_ingest/tasks.py` |
| 5 | `settings.py:778-783` warm beat | ĐÚNG — interval env default 300s dòng 780 |
| 6 | `tasks.py:1153-1372` warm task, không gate | ĐÚNG — decorator 1152, thân hàm 1153 đến ~1374 |
| 7 | `vnbroker_adapter.py:649-678` lặp lookback | ĐÚNG — hàm 649, loop `(0,3,7,30)` 661-678 |
| 8 | `vnbroker_adapter.py:637-646` `_pick_latest_bar` | ĐÚNG |
| 9 | `provider_metrics.py:19,44-45` key metric | ĐÚNG — `WINDOWS` 1m/1h dòng 19; key 44-45 |
| 10 | `provider_budget.py:123-147` + `vnbroker_provider_health.py:128-149` pattern TESTING | ĐÚNG — `budget_enabled()` 134-146; `circuit_v2_enabled()` 142-149 |
| 11 | `market_serving/tests/test_realtime_prefetch.py:250-274` | ĐÚNG — 4 test session gate |
| 12 | `data_ingest/tests/test_tasks.py:445-582` | ĐÚNG — price board tests bắt đầu 445 |
| 13 | `service_ops/tests/test_soc_tasks.py:1142-1158` | ĐÚNG — `history.assert_called_once()` dòng 1156 |
| 14 | `vnbroker_adapter.py:663-665` budget/lookback | ĐÚNG — 1 acquire mỗi lần lặp |

### Lessons (plan mục 7)

| Ref | Kết quả |
|---|---|
| L-002 `multi-agent.md:19` | ĐÚNG |
| L-M02 `multi-agent.md:19 / migrations.md` | **LỆCH** — dòng 19 là L-002; L-M02 nằm ở `multi-agent.md:94` và `migrations.md:24` (M1) |
| L-005 | TỒN TẠI `multi-agent.md:55` |
| L-B01 / L-B02 | TỒN TẠI `backend.md:6` / `backend.md:20` |
| L-V01 `verification.md:10-21` | ĐÚNG — mục bắt đầu dòng 10 |
| L-V04 `verification.md:73-84` | ĐÚNG |
| L-G02 `build-gates.md:19-33` | ĐÚNG |
| L-M08 `multi-agent-2.md:48-61` | ĐÚNG |

Predecessor tồn tại: `docs/PLAN_PROVIDER_BUDGET_0120.md`, `docs/PLAN_CIRCUIT_V2_0120.md`. Tham chiếu DNSE strategy: F5 dòng 41, S6 dòng 224, O3 dòng 240 đều tồn tại (lưu ý doc nguồn có 2 nhãn "O3" trùng: dòng 240 và 251).

---

## 2. Objections (chặn)

### O1 — Shard gate làm đỏ regression hiện hữu vì `TICKER_PREFETCH_SESSION_ONLY` không có nhánh TESTING

- Plan §1.3 (dòng 49) thêm `_in_trading_session()` ở đầu `prefetch_realtime_ticker_shard`; §1.4 (dòng 55) giữ flag này default **on kể cả TESTING**; `_in_trading_session()` (`realtime_prefetch.py:138-166`) không có nhánh `TESTING`, mặc định `DEFAULT_SESSION_ONLY=True` (`:68`).
- Các test hiện hữu gọi shard **trực tiếp**, không patch gate: `market_serving/tests/test_realtime_prefetch.py:290` (`test_shard_slow_symbol_timeout`), `:372` (`test_shard_uses_single_shared_executor`), `:396` (`test_shard_closes_db_connections`), `:405` (`test_shard_empty_no_crash`), `:439` (`test_shard_bounded_queries_per_symbol`).
- Ngoài phiên, shard sẽ trả `skipped_offhours` ⇒ `assertEqual(result['status'], 'ok')` đỏ. CI chạy ngoài 08:30–15:30 ICT T2–T6 là đỏ gần như chắc chắn; không có env override TESTING toàn cục (grep `TICKER_PREFETCH_SESSION_ONLY` chỉ thấy `realtime_prefetch.py:146` + test tự set tạm ở `:266-274`).
- **Sửa:** chọn 1 trong 3 và ghi vào plan/test plan: (a) patch `_in_trading_session` trong các test trên + thêm test dương tính; (b) dùng helper flag TESTING-aware thống nhất cho cả 3 gate; (c) bỏ shard gate (scheduler đã gate ở `:366-377`) và ghi rõ lý do.

### O2 — Gate "trước mọi DB call" làm kẹt `ServiceRunLog` ở path manual/planner

- Plan §1.1 dòng 34: gate ở đầu, trước mọi DB/provider call. Nhưng các path gọi task có kèm run log đã tạo từ trước: `data_ingest/views.py:220-234` (trigger price board), `global_symbol_planner.py:186-195` (price board) và `:227-235` (warm intraday).
- Task hiện chịu trách nhiệm chuyển run log sang running/finished: `data_ingest/tasks.py:1025-1031` + `:1095-1116`, `:1179-1185` + `:1316-1348`.
- Nếu gate return sớm: run log kẹt `queued`; admin sync trả `ok:false` (`admin_ops/views.py:1952-1965`); warm-now (`admin_ops/views.py:2352`) skip im lặng. AC1 hiện không có case `service_run_log_id`.
- **Sửa:** quy định rõ skip path: nếu có `service_run_log_id` thì `_mark_run_log_finished(status='skipped', output_summary={'reason': ...})` trước khi return (hoặc đặt gate sau bookkeeping tối thiểu); chốt manual/admin trigger có bypass hay không (plan §9 dòng 136 đang treo); thêm case test tương ứng.

### O3 — AC5 không đo được hiệu ứng lookback và thiếu control đo

- `record_provider_call` chỉ được gọi **1 lần per `fetch_realtime_price`** (`vnbroker_adapter.py:739-741`, `:748-749`, `:758-759`), **không** per lần `history()` (`:661-678`). Budget day counter cũng dùng chung bucket theo provider (`provider_budget.py:231-241`; `_DNSE_SUB_BUCKET` `:37-53` đẩy `realtime_price` vào `dnse:trades` chung với intraday/tape) ⇒ không tách được domain `realtime_price`.
- Hệ quả: delta AC5 chỉ phản ánh session gate (ít fetch ngoài phiên), **không** phản ánh việc 4→1 REST/mã. Mục tiêu "triệt tiêu khuếch đại" không có phép đo req/h.
- Lệnh đo plan §5 (dòng 97-104) truyền key đã đầy đủ prefix `core:1:...` vào `cache.keys()`: Django áp key function lên pattern tìm kiếm và có thể trả key còn prefix ⇒ `cache.get(k)` có thể sai key. Plan tự trích L-V01 (dòng 116) nhưng lệnh đo chưa có **control key biết trước**. Cửa sổ 1h là fixed window, TTL tính từ lần ghi đầu (`provider_metrics.py:5-6`) ⇒ phải ghi thời điểm + tuổi cửa sổ khi đọc.
- **Sửa:** thêm counter/metric ở tầng attempt `history()` (hoặc nguồn đếm attempt khác), hoặc tách AC5 thành AC5a (session gate qua metrics S0) + AC5b (lookback bằng call-count/attempt metric); thêm control vào lệnh đo và ghi rõ cửa sổ đọc; giữ redis-cli làm đường chuẩn.

### O4 — Claim không phủ hết file trong SCOPE

- Claim `CUT-DUPLICATE-LOAD-0121` trên `origin/vnsc-claims` khai files: `config/**`, `data_ingest/**`, `market_data/**`, `docs/...` — **không có** `packages/core/backend/src/market_serving/**`.
- Plan §3 dòng 78 lại gồm `market_serving/realtime_prefetch.py`; test cho shard gate nằm ở `market_serving/tests/`.
- `worktree-check`/pre-commit kiểm file ⊆ claim ⇒ worker sẽ bị chặn khi commit phần shard.
- **Sửa:** mở rộng claim trước khi code (amend claim qua `npm run claim:new`/tool tương ứng) hoặc bỏ shard gate khỏi SCOPE.

---

## 3. Điểm nhỏ (không chặn)

- **M1** — Plan dòng 114 gán `L-M02` cho `multi-agent.md:19`; dòng 19 là L-002. L-M02 đúng là `multi-agent.md:94` hoặc `migrations.md:24`.
- **M2** — AC1 (dòng 65) còn chữ nháp "(hoặc env flag false? no—mock gate)". Viết lại thành câu hoàn chỉnh.
- **M3** — Plan §1.2 (dòng 42) hứa parity tuyệt đối, nhưng `_pick_latest_bar` fallback `frame.iloc[0]` (`vnbroker_adapter.py:637-646`) khi thiếu/không parse được cột `time`: VCI trả ascending ⇒ với cửa sổ 30d `iloc[0]` là nến CŨ NHẤT, khác cửa sổ ngắn cũ. Thêm guard (sort theo index thời gian hoặc `iloc[-1]` khi ascending) hoặc ràng lại câu parity.
- **M4** — `_in_trading_session()` không có trading calendar (`:138-166`): ngày lễ trùng T2–T6 vẫn mở gate ⇒ tải 24/7 còn nguyên trong ngày lễ. Không chặn (giữ semantics hiện có là quyết định hợp lý), nhưng nên ghi vào §9 là residual + hướng dùng `holiday_dates` (`vninvest_core/contracts/admin_ops/views.py:136`) sau này.
- **M5** — Bỏ retry: loop cũ thử 4 cửa sổ, lỗi transient ở cửa sổ ngắn có thể thành công ở cửa sổ khác; plan chốt 1 call, không retry (dòng 43). Nên cân nhắc 1 fallback ngắn khi empty/exception, hoặc ghi rõ rủi ro chấp nhận vào §9.
- **M6** — Chuỗi continuation của warm tự enqueue countdown 30s (`data_ingest/tasks.py:1277-1293`); gate ở đầu task sẽ cắt phần còn lại nếu chunk rơi sau 15:30. Chưa được thảo luận trong plan.
- **M7** — §1.4 dòng 60 viết "set flag false ⇒ ... `_in_trading_session()` trả True" là chưa chính xác: helper chỉ đọc `TICKER_PREFETCH_SESSION_ONLY` (`:146-152`), không đọc `PRICE_BOARD_SESSION_ONLY`/`WARM_INTRADAY_SESSION_ONLY`.
- **M8** — Test plan #2/#3 (dòng 86-87) phải ghi rõ test bật flag tường minh (vì TESTING default off) và có test dương tính gate-on; nếu không dễ viết test xanh vì gate tắt (L-V04).

## 4. Điểm đúng cần giữ

- Chẩn đoán hiện trạng đúng: prefetch scheduler đã gate (`:68`, `:138-166`, `:366-377`); price board và warm thật sự không gate (`tasks.py:1004`, `:1153`); lặp lookback thật (`vnbroker_adapter.py:661-678`); `_pick_latest_bar` chọn theo `time` (`:637-646`); 1 budget token mỗi lần lặp (`:663-665`).
- Giữ helper cũ thay vì phát minh cơ chế mới; không đổi beat interval (180s/300s đã xác minh); rollback bằng env flag; non-goals tách đúng budget/circuit/routing/WS.
- Nhận diện đúng warm hydrate-leg trùng beat (`realtime_prefetch.py:454` vs `settings.py:780`) và shard per-symbol chưa batch (`:599-608`).
- Có mục "CHƯA XÁC MINH" trung thực (§9) và LIMIT 3 vòng.
- Bảng citation §0: 14/14 đúng file:line.

## 5. Đối chiếu trọng tâm kỹ thuật

1. **`_in_trading_session()` + beat + lookback + shard:** đã mở đủ. Helper hard-code T2–T6 08:30–15:30 ICT (inclusive 15:30), fail-open khi lỗi, không calendar/lễ. Beat 180s/300s đúng. Lookback gọi `history(interval='1D')` tối đa 4 lần theo `(0,3,7,30)` và dừng ở frame non-empty đầu tiên; caller chỉ dùng bar mới nhất. Shard gọi 1 lần/mã.
2. **Lookback → 1 call `today-30d`:** tương đương ngữ nghĩa cho latest bar **khi** frame có cột `time` hợp lệ. Đọc source vnbroker (`D:\Mujoco Projects\vnbroker`): VCI dùng `countBack` tính từ `end` (`vnbroker/explorer/vci/quote.py:222-256`) nên luôn lấy nến gần nhất; KBS truyền `sdate/edate` (`vnbroker/explorer/kbs/quote.py:424-439`); DNSE truyền `from/to` (`vnbroker/explorer/dnse/quote.py:344-360`). Không thấy giới hạn range 30 ngày cho daily OHLCV; `fetch_daily_history` trong chính adapter đã xin tới 365 ngày một lần (`vnbroker_adapter.py:1011-1045`). Rủi ro còn lại: frame thiếu `time` (M3), lỗi transient (M5). CHƯA ĐO bằng call live.
3. **Tầng áp gate:** hiện không có gate nào ở task; gate scheduler nằm trong prefetch. Đặt ở task entry sẽ chặn cả manual/admin (O2). Beat vẫn enqueue ngoài phiên rồi task skip nhanh — không tốn provider, chỉ tốn queue; chấp nhận được nhưng nên ghi rõ.
4. **Flags default:** pattern TESTING default-off khớp S1/S2 (`provider_budget.py:134-146`, `vnbroker_provider_health.py:142-149`). Test cũ không đỏ nhờ default đó là chủ ý, không phải xanh giả miễn test gate mới bật tường minh + có test dương tính (L-V04). Riêng shard dùng flag không TESTING-aware ⇒ O1.
5. **AC1–AC8:** AC1–AC4, AC6–AC8 đo được bằng unit test; AC5 bị giới hạn như O3. AC6 nên nói rõ "freshness EOD" kiểm bằng gì ngoài unit test (ví dụ freshness của `GlobalSymbolCoverage` sau daily backfill) nếu muốn xác minh thật. AC8 phụ thuộc staging.
6. **SCOPE/non-goals/lessons:** non-goals tốt; SCOPE lệch claim (O4); lessons 1 lỗi (M1); citation chính đúng.

## 6. Giới hạn của audit này

- B3 chỉ đọc: KHÔNG chạy test, KHÔNG chạy gate, KHÔNG gọi provider live. Mọi kết luận runtime là suy từ source, không phải số đo.
- Source `vnbroker` đọc từ checkout sibling `D:\Mujoco Projects\vnbroker`, không phải dependency pinned trong worktree ⇒ chỉ là supporting evidence, có thể lệch version publish.
- Không đọc verdict của auditor còn lại trước khi chốt verdict này.

## 7. Kết luận

**NEED_REVISION** với O1–O4. Điều kiện để vòng sau PASS/AGREE: O1 có cách xử lý test rõ ràng; O2 quy định skip-path cho `ServiceRunLog` + chốt manual bypass; O3 tách/đo được hiệu ứng lookback với control; O4 claim phủ đủ SCOPE. M1–M8 gộp vào cùng vòng sửa plan.

