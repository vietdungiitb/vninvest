# B3 Verdict — CIRCUIT-V2-0120 (subq)

- **Đối tượng:** `docs/PLAN_CIRCUIT_V2_0120.md` @ `870f33b76` (đã tự mở lại tại HEAD; nội dung plan không đổi). Trong lúc audit, HEAD worktree `feat/circuit-v2-0120` tiến từ `870f33b76` lên `656690b9e` do slot auditor còn lại commit evidence riêng của nó; tôi không đọc verdict đó trước khi chốt.
- **Vai trò:** auditor B3 độc lập, chỉ đọc + viết verdict. Không chạy test, không sửa source.
- **Rule provider/slot:** độc lập auditor tính theo model+provider slot (owner override 2026-12-16). `coordinator: opencode-go/muse-ember-1.1-free` · `planner: opencode-go/beam-contributor#max` · `coder dự kiến: opencode-go/iceman-contributor-free (highest-variant: none-available)` · `tôi: opencode/subq-savant-1.4-free#max` · `auditor còn lại theo brief: opencode/iceman-free`. Plan §7 (`docs/PLAN_CIRCUIT_V2_0120.md:240-243`) ghi cặp auditor là 2 slot subq-savant (opencode-go + opencode) — lệch với dispatch thực tế; cặp thực tế vẫn hợp lệ theo rule provider/slot, nhưng identity block phải cập nhật (O13).

## Verdict: NEED_REVISION

Hướng kiến trúc đúng (Redis per `(provider, domain)`, HALF_OPEN `SET NX`, DB mirror). Các objection dưới đây là lỗi spec khiến implementation sẽ sai hoặc đỏ test nếu code đúng nguyên văn plan.

### O1 [BLOCKER] `classify_provider_error` không bám exception thật của vnbroker 3.11.0

Spec §2.3 (`PLAN_CIRCUIT_V2_0120.md:67-77`) chỉ nêu `DnseRateLimitError` (class của widget) + heuristic message. So với `vnbroker==3.11.0` (`packages/core/backend/requirements.txt:40`, checkout `D:\Mujoco Projects\vnbroker` version 3.11.0):

- `vnbroker/core/exceptions.py:292-346` — `RateLimitError(NetworkError, ConnectionError)`, message `"Provider 'x' temporarily throttled requests"` (+ retry_after) **không chứa** `rate limit`/`429` ⇒ rơi xuống step 6 thành `transport`. `_is_rate_limited_exception` hiện tại (`vnbroker_adapter.py:96-119`) bắt được nhờ class-name `ratelimit`, plan thì không.
- `vnbroker/core/exceptions.py:374-394` — `ProviderAuthError` đại diện **cả 401 và 403** qua `http_status` (không phải `status_code`); plan:74 quy ước mọi 403 = `quota_exhausted` ⇒ sai cho 403 auth/permission.
- `vnbroker/core/exceptions.py:349-367` — `TimeoutError` của vnbroker **không phải** builtin `TimeoutError`; nếu implement `isinstance(exc, TimeoutError)` sẽ trượt.
- `vnbroker/common/data.py:433` — `EmptyProviderResult(RuntimeError)` không được map về `empty`.
- `vnbroker/connector/dnse/core/errors.py:57-60` — DNSE map 401 **và** 403 cùng `DNSEAuthError` với `status_code` giữ nguyên ⇒ muốn tách quota (403+OA-401) với auth (401/403 thường) phải dùng `status_code` + marker, plan chưa nói.

**Fix:** classify bằng `isinstance` trên class thật (import lazy), heuristic message chỉ là fallback cuối; định nghĩa rõ 401 vs 403/OA-401 vs `ProviderAuthError.http_status`; map `EmptyProviderResult`; test dương/âm cho từng class thật (L-V04).

### O2 [BLOCKER] Kill-switch mâu thuẫn nội bộ AC8/AC9 và làm đỏ test hiện có

- AC9 (`:39`) nói off ⇒ no-op **không chạm Redis/DB**, `is_circuit_open` False; §2.6 (`:127`) nói Redis lỗi ⇒ fallback DB legacy; §6 (`:233`) nói no-op và "circuit legacy (DB-only) thực chất tắt". Ba ngữ nghĩa khác nhau cho cùng một cờ.
- Với TESTING default off (`:151`), các test DB hiện có sẽ đỏ vì record/is_circuit_open thành no-op: `service_ops/tests/test_vnbroker_console.py:95-123`, `market_data/tests/test_vnbroker_provider_health.py:30-44`, `market_data/tests/test_vnbroker_adapter_circuit_fallback.py:86-112`.
- Ngược lại, nếu off = legacy DB path thì các test `SimpleTestCase` của intraday sẽ chạm DB khi §3.1 (`:170`) thêm check `is_circuit_open` provider-level vào `_fetch_intraday_frame`: `market_data/tests/test_vnbroker_intraday_dnse_rt.py:35-164` (SimpleTestCase cấm DB access).
- AC8 (`:38`) đòi toàn bộ suite pass nhưng plan không có bảng test phải sửa.

**Fix:** chốt một ngữ nghĩa duy nhất (đề xuất: off ⇒ legacy DB path; TESTING giữ legacy trừ khi set `PROVIDER_CIRCUIT_V2_ENABLED=true`), lập bảng test-matrix (file:line + sửa gì) và đưa vào AC8/AC9.

### O3 [BLOCKER] Probe TTL 30s có thể hết hạn khi provider còn chậm + vòng đời key chưa định

- `vnbroker_provider_health.py:48-49`: read timeout 30s, `max_retries` 3 ⇒ một call có thể vượt 90s. Probe `SET ... EX 30` (`PLAN_CIRCUIT_V2_0120.md:111`) hết hạn khi probe còn chạy ⇒ worker khác acquire probe thứ 2 — vi phạm chính guarantee single-probe của AC2.
- Plan không nói **DEL probe key** khi record outcome. Probe fail ⇒ state OPEN, cooldown nhỏ (test dùng 1s) có thể bị key cũ chặn tới 30s.
- Không nói TTL cho state hash: nếu áp `EXPIRE` theo pattern S1 thì state OPEN có thể biến mất giữa chừng.

**Fix:** TTL ≥ worst-case call hoặc renew/heartbeat probe; DEL probe trong Lua khi record; state hash persistent (hoặc policy rõ ràng).

### O4 [BLOCKER] Backfill wiring không quan sát được lỗi transport; thiếu caller thứ 2; không enforce circuit

- `fetch_intraday_tape_history` nuốt mọi `Exception` rồi trả `[]` (`vnbroker_adapter.py:1553-1565`); task chỉ thấy `DnseRateLimitError`/`ProviderBudgetExhausted` (`data_ingest/tasks.py:2756-2774`) ⇒ nhánh "other exception: classify" (`PLAN_CIRCUIT_V2_0120.md:180`) gần như không bao giờ chạy; transport error bị ghi thành `empty` ⇒ circuit không bao giờ mở vì lỗi mạng.
- Caller thứ 2 `backfill_intraday_tick_user` (`data_ingest/tasks.py:2892`) không được wire.
- Không có `is_circuit_open` check ở backfill ⇒ circuit chỉ ghi mà không chặn.

**Fix:** chọn điểm ghi nơi thấy exception thật (adapter) hoặc cho adapter trả error marker; wire cả 2 task; ghi rõ có enforce hay không.

### O5 [MAJOR] Transition `OPEN + outcome` và race "2 worker cùng mở" chưa được định nghĩa

- §2.4 (`PLAN_CIRCUIT_V2_0120.md:93-100`) chỉ định nghĩa CLOSED+success/failure và HALF_OPEN+probe; **không** định nghĩa OPEN+failure và OPEN+success (request in-flight bắt đầu trước khi mở mạch rồi kết thúc sau).
- Nếu Lua áp vô điều kiện "failures += 1; if failures ≥ threshold ⇒ OPEN, opened_at=now, open_count += 1" thì mọi failure in-flight sau khi đã OPEN sẽ kéo dài cooldown và tăng `open_count` (backoff phình) dù không có probe mới.
- Probe không có ownership token (`SET probe 1`, `:111`): success của một request in-flight có thể đóng mạch thay cho probe, rồi kết quả probe ghi sau lại mở mạch ⇒ flap.
- Race 2 worker cùng thấy CLOSED ⇒ Lua serialize nhưng plan không nói script phải idempotent (chỉ transition 1 lần).

**Fix:** bảng transition đầy đủ cho mọi (state × outcome), Lua idempotent, probe token trong key/value để chỉ probe-owner được đóng/mở.

### O6 [MAJOR] DB mirror: ai chạy flush, race ghi đè, counters lùi

- `:124` "Flush định kỳ ≥60s" nhưng không nói **ai** chạy (Celery beat? inline trong record?). Nếu là beat task thì cần sửa `settings.py`/beat schedule — không nằm trong claim files (`git show origin/vnsc-claims:CIRCUIT-V2-0120.json`).
- Hai process flush đồng thời: read Redis → save DB không có CAS ⇒ snapshot cũ có thể ghi đè snapshot mới.
- `:125` "flush copy giá trị hiện tại sang DB row" ⇒ ghi đè counters lịch sử DB (`total_requests`/`failed_requests`/`rate_limited_requests`) bằng counters Redis bắt đầu từ 0 ⇒ số liệu lùi.
- Không nói hành vi khi `save` DB lỗi (phải fail-open, không làm chết call provider).

**Fix:** định nghĩa driver flush (hoặc inline + điều kiện), CAS bằng `last_db_flush_at` trong Lua, seed/max counters, fail-open khi DB lỗi.

### O7 [MAJOR] Bất biến `empty` chưa được wire vào các chỗ đang tính failure; `record_provider_outcome` không có trong contract

- Các chỗ đang ghi failure khi frame rỗng: `vnbroker_adapter.py:661` (realtime_price), `:891` (price board), `:1005` (daily), `vnbroker_provider_health.py:369` (probe). §3.3 (`:185`) chỉ nói truyền domain "minimal edits", không đổi class sang `empty`.
- Yêu cầu đến từ strategy §7.3 (`docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md:158`) và dòng hiện trạng `:150` nêu đích danh "frame rỗng tính failure ở daily-history".
- `record_provider_outcome` được dùng ở `:168` và AC4 (`:34`) nhưng không được định nghĩa trong §2 API contract.

**Fix:** định nghĩa API outcome; route `empty` tại tất cả call site trên; test dương/âm (L-V04) cho từng site.

### O8 [MAJOR] Company/financials: bằng chứng sai và mâu thuẫn non-goals

- Row 4 bảng bằng chứng (`:17`) nói company/financials có `record_provider_*`; thực tế `vnbroker_adapter.py:1579-1731` chỉ có `record_provider_call` (metrics), **không** có health.
- §3.3 (`:185`) yêu cầu "cập nhật call site" không tồn tại; `:27` lại đưa company/financials vào non-goals.
- Strategy `:157` yêu cầu áp dụng cho "mọi provider path (intraday, daily, price board, company)".

**Fix:** hoặc thêm health call cho company (và ghi scope), hoặc sửa bằng chứng + ghi lý do hoãn có tham chiếu quyết định.

### O9 [MAJOR] Console snapshot khi state per-domain chưa có quy tắc aggregate

- `get_circuit_snapshot()` hiện trả 1 dòng/provider và có side effect DB OPEN→HALF_OPEN (`vnbroker_provider_health.py:210-258`, đặc biệt `:233-238`); `build_provider_health_payload()` (`:261-288`) cũng 1 row/provider. Redis v2 là per `(provider, domain)`.
- `:145` chỉ nói "đọc Redis state nếu có, fallback DB" mà không nói domain nào thắng (`open` nếu bất kỳ domain open?), `failures`, `open_providers`, và có giữ side effect DB không.
- AC10 (`:40`) đòi payload "vẫn đúng shape" nhưng không có test aggregate.

**Fix:** định nghĩa rule aggregate (ví dụ: open nếu bất kỳ domain open; failures = max; kèm danh sách domain) + test shape.

### O10 [MAJOR] Domain naming và provider normalization không nhất quán với S1

- §2.2 (`:53-61`) dùng `realtime` / `intraday_history`, trong khi cùng luồng traffic ở budget/metrics dùng `intraday` / `intraday_tape_history` (`market_data/provider_budget.py:37-53`, `market_data/provider_metrics.py:21-22`, `vnbroker_adapter.py:326,1433`).
- Provider key: adapter truyền `'DNSE'` hoa, budget normalize lowercase (`provider_budget.py:222-223,348`). Plan không quy định normalize ⇒ có thể tồn tại đồng thời `circuit:DNSE:x` và `circuit:dnse:x`.
- `_normalize` trong provider_health hiện lowercase cho DB (`vnbroker_provider_health.py:94-95`) nhưng key Redis là chuỗi mới.

**Fix:** dùng lại tên domain canonical của S1 hoặc ghi mapping rõ; normalize provider (lower) trước khi tạo key.

### O11 [MINOR] Citation lệch (không đổi kết luận nhưng phải sửa)

- `_fetch_intraday_frame` ghi `304-360` (`:16`) → thực tế `vnbroker_adapter.py:304-364`.
- `backfill_intraday_tick_system` ghi `2666-2805` (`:18`) → thực tế `data_ingest/tasks.py:2666-2827` (còn enrichment chain + return).
- Budget tape ghi `1389,1433` (`:19`) → vòng page chính là `_fetch_dnse_raw_trades` `vnbroker_adapter.py:1363`; `1433` chỉ là fallback khi `_market.get_trades` không có; `1389` là dòng `def`.
- `_cache_key_prefix()` (`:23,46`) không tồn tại; tên thật là `_key_prefix()` (`market_data/provider_budget.py:149`, dùng tại `:302`).
- `is_circuit_open` side effect ghi `203-207` (`:24`) → thực tế `:203-206`.
- §2.1 (`:46`) trộn `PROVIDER_BUDGET_KEY_PREFIX` và `CIRCUIT_REDIS_KEY_PREFIX` cho cùng một prefix — cần chốt một nguồn.

### O12 [MINOR] AC còn thiếu so với chính spec

- Domain isolation: fail ở domain A không mở domain B (không có test).
- Probe reap: probe crash/TTL hết hạn rồi acquire lại (§2.5 `:115-116` có spec, không có AC).
- OPEN+failure (O5).
- Redis lỗi giữa Lua: Redis Lua không rollback hiệu ứng đã chạy; AC7 chỉ nói "client raise", không nói script lỗi giữa chừng.
- Redis hồi phục sau fallback: state Redis cũ/stale được reconcile với DB thế nào.
- Normalize provider (`DNSE`/`dnse`) (O10).
- Cooldown cap trong test: AC6 có công thức `min(..., MAX)` nhưng test list (`:203`) chỉ "increases_and_resets".
- Test v2 phải set `PROVIDER_CIRCUIT_V2_ENABLED=true` dưới TESTING (nếu không mọi test v2 là no-op theo AC9) + cách giả lập flush ≥60s (mock time/set `last_db_flush_at`).

### O13 [MINOR] Scope/identity/rollback metadata

- Plan thiếu danh sách SCOPE file và LIMIT (số vòng chạy) theo mẫu plan 14 mục.
- Non-goal company/financials (`:27`) mâu thuẫn §3.3 (`:185`) và O8.
- Tên cờ rollback lệch strategy: `PROVIDER_CIRCUIT_V2_ENABLED` (`:150`) vs `CIRCUIT_V2_REDIS_ENABLED` (`DNSE_PRIMARY_STRATEGY_PLAN.md:223`).
- Identity block (`:240-243`) ghi 2 auditor subq-savant; dispatch thực tế là subq + iceman.
- `circuit_breaker_window_seconds` vẫn không có consumer (strategy `:150` nêu "consecutive_failures không window") — plan không nói vì sao giữ consecutive-only.

## Bảng kiểm citation (§0 của plan)

| # | Claim của plan | File:line tôi tự mở | Kết quả |
|---|---|---|---|
| 1 | record/is_circuit_open | `vnbroker_provider_health.py:122-208` | ✓ khớp |
| 2 | warm per-(symbol,provider) | `vnbroker_provider_health.py:291-331` | ✓ (helpers 307-330) |
| 3 | `_fetch_intraday_frame`, empty không failure | `vnbroker_adapter.py:304-360` | ~ range sai (thật 304-364); nội dung empty 344-349 ✓ |
| 4 | adapter call sites | `vnbroker_adapter.py:190,633,661,664,694,806-894,983-1062,1579-1731` | ✗ phần 1579-1731 chỉ có `record_provider_call`, không có `record_provider_*` (O8) |
| 5 | backfill task | `data_ingest/tasks.py:2666-2805` | ~ range sai (thật 2666-2827); claim "chưa ghi health provider-level" ✓ |
| 6 | tape budget | `vnbroker_adapter.py:1389,1433` | ~ vòng page chính ở `:1363`; 1433 là fallback |
| 7 | model health | `market_data/models.py:592-646` | ✓ khớp |
| 8 | CACHES Redis/KEY_PREFIX | `vninvest_core/settings.py:483,504-511` | ✓ khớp |
| 9 | TESTING → LocMem | `vninvest_core/settings.py:22-28,523-535` | ✓ khớp |
| 10 | prefix helper S1 | `market_data/provider_budget.py:150-175` | ~ thật là `_key_prefix()` 149-164; `_cache_key_prefix` không tồn tại |
| 11 | side effect OPEN→HALF_OPEN | `vnbroker_provider_health.py:203-207` | ~ thật 203-206 |
| 12 | SOC config | `vnbroker_provider_health.py:63-86` | ✓ (63-85) |

Lessons (`:246`): L-002 `multi-agent.md:19`, L-M02 `:94`, L-005 `:55`, L-B01 `backend.md:6`, L-B02 `:20`, L-V01 `verification.md:10`, L-V04 `:73`, L-G02 `build-gates.md:19`, L-M08 `multi-agent-2.md:48` — **tất cả khớp đúng file:line thật**.

## Điểm đúng cần giữ

1. State Redis theo `(provider, domain)` + prefix/version tái dùng S1 (`core:1`) là đúng hướng strategy §7.3.
2. HALF_OPEN single-probe bằng `SET NX` là cơ chế đúng; giữ nguyên ý tưởng, chỉ cần sửa TTL/vòng đời key (O3).
3. Giữ nguyên warm per-(symbol,provider) helpers (`_circuit_key_provider`/`_circuit_open_provider`/`_circuit_record_provider`) — đúng compat, không phá warm circuit.
4. Bất biến `empty` không poison (AC5) + N8 đã có trong intraday (`vnbroker_adapter.py:344-349`) là mục tiêu đúng; cần wire rộng hơn (O7).
5. DB chỉ là durable mirror, ghi khi transition/flush ≥60s — đúng mục tiêu hiệu năng; cần làm rõ cơ chế (O6).
6. Backoff `base * 2^n` có cap + reset khi success (AC6) đúng ngữ nghĩa circuit breaker.
7. Signature mở rộng bằng keyword-only + `domain=None → default` là backward compatible.
8. Kill-switch env + TESTING override cùng pattern S1 (`provider_budget.py:134-146`) là đúng; chỉ cần chốt ngữ nghĩa off (O2).
9. Non-goals đúng: không WS (S3), không routing (S4), không budget (S1).
10. §5 baseline tham chiếu file tồn tại thật trên origin/dev: `docs/evidence/credential-ssot-0121/gates.md:23-33`.

## CHƯA CHẠY

- Không chạy test suite, Redis thật, Postgres hay staging (B3 read-only theo brief): atomicity Lua, race đa tiến trình, regression market_data/data_ingest/service_ops, AC10 post-deploy đều **CHƯA CHẠY**.
- Không kiểm tra hành vi runtime của vnbroker ngoài việc đọc source 3.11.0 tại `D:\Mujoco Projects\vnbroker`.
