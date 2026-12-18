# B3 Verdict VÒNG 2 — CIRCUIT-V2-0120 (subq)

- **Đối tượng:** `docs/PLAN_CIRCUIT_V2_0120.md` @ `c38bf6768` (HEAD worktree `feat/circuit-v2-0120` = `c38bf6768`, khớp; plan gốc `870f33b76` + revision vòng 1).
- **Đã đọc:** verdict vòng 1 của tôi `docs/evidence/circuit-v2-0120/B3-subq.md` (`d7c3d4a80`) và slot kia `B3-iceman.md` (`656690b9e`) trước khi chốt vòng 2.
- **Rule provider/slot:** độc lập auditor theo model+provider slot (owner override 2026-12-16). `coordinator: opencode-go/muse-ember-1.1-free` · `planner: opencode-go/beam-contributor#max` · `coder dự kiến: opencode-go/iceman-contributor-free (highest-variant: none-available)` · `tôi: opencode/subq-savant-1.4-free#max` · `auditor còn lại: opencode/iceman-free (models API trả variants=[] ⇒ highest-variant: none-available)`.

## Verdict vòng 2: NEED_REVISION

Revision đã đóng phần lớn objection vòng 1 (classify bám exception thật, kill-switch legacy, DEL probe/state persistent/flush owner, backfill single-owner cả 2 task, bảng transition đầy đủ, empty 5 site, console aggregate, domain mapping, SCOPE/LIMIT). Nhưng cơ chế probe-token mới tạo một blocker thật và còn 3 lỗ hổng major ở seed/read-through và test-matrix.

## Bảng đóng/mở vòng 1

| Objection vòng 1 | Trạng thái vòng 2 | Bằng chứng trong revision |
|---|---|---|
| subq O1 classify exception thật | **ĐÓNG** (reservation: thứ tự ưu tiên) | §2.3 `:75-102` map đủ `RateLimitError`, `ProviderAuthError(http_status)`, `TimeoutError`, `EmptyProviderResult`, DNSE errors; AC1 `:36` |
| subq O2 kill-switch no-op/compat | **ĐÓNG** | AC9 `:44`, §2.9 `:190-196` OFF = legacy DB path, TESTING legacy; test matrix `:286-291` |
| subq O3 probe TTL/DEL/state TTL/flush owner | **ĐÓNG MỘT PHẦN** | DEL probe `:153`, state persistent AC13 `:48`, flush owner inline `:161`; TTL 90s còn reservation (R2-O5) |
| subq O4 backfill transport/user caller/enforce | **ĐÓNG** | §3.2 `:228-238`: adapter single owner record trước swallow, 2 task check circuit; AC4 `:39` |
| subq O5 transition/race | **ĐÓNG nhưng sinh lỗi mới** | Bảng đầy đủ `:119-135`; nhưng token không được truyền (R2-O1) |
| subq O6 DB mirror flush/race/counters | **ĐÓNG MỘT PHẦN** | Owner `:161`, CAS `:163`, seed counters `:164-165`, fail-open; race transition↔flush còn (R2-O9) |
| subq O7 empty invariant | **ĐÓNG** | AC5 `:40` + §3.4 `:249-257` đủ 5 site thật |
| subq O8 company/financials claim | **ĐÓNG** | §0 row 4 `:17` sửa đúng; §3.3 `:245-246` thêm health |
| subq O9 console aggregate | **ĐÓNG** (reservation) | §2.11 `:204-214`, AC11 `:46`; counters detail còn (R2-O10) |
| subq O10 domain naming/normalize | **ĐÓNG** | §2.2 `:61-73` mapping; AC14 `:49`; key `provider_lower` `:57` |
| subq O11 citations | **ĐÓNG** (còn vài range minor: row 1 `:14` ghi 122-206, thật 122-207; row 7 `:20` ghi 1348-1565 trong khi `def` ở 1389) | §0 `:12-27` |
| subq O12 AC thiếu | **ĐÓNG** | AC10-AC14 `:45-49`; test 9-15 `:278-284`; reservation R2-O3 |
| subq O13 metadata/window | **ĐÓNG MỘT PHẦN** | SCOPE/LIMIT `:29-30`, alias `:192`, identity `:324`; variant iceman sai (R2-O6), window chưa xử lý (R2-O8) |
| iceman O1 seed/migrate DB→Redis | **ĐÓNG** với reservation | §2.6 `:164`, AC10 `:45`, test 9 `:278`; nhưng seed chưa đặc tả ở `is_circuit_open` (R2-O2) |
| iceman O2 prefix helper | **ĐÓNG** | §2.1 `:55-58` dùng `_key_prefix()` |
| iceman O3 probe TTL/flush owner | **ĐÓNG MỘT PHẦN** | Như subq O3; TTL R2-O5 |
| iceman O4 kill-switch/rollback | **ĐÓNG** | AC9 `:44`, §2.9 `:195`, §6 `:313-315` |
| iceman O5 aggregate/company | **ĐÓNG** | §2.11 `:206-214`, §3.3 `:245-246` |
| iceman O6 runbook/cleanup/test matrix | **ĐÓNG** (matrix còn thiếu file — R2-O4) | §5 `:295-309` |

## Findings còn mở / mới do revision

### R2-O1 [BLOCKER] Probe token không được truyền từ `is_circuit_open` sang `record_*` ở bất kỳ call site nào ⇒ HALF_OPEN không bao giờ đóng

- §2.4 `:130-132`: chỉ success/failure **có `probe_token` khớp** mới close/reopen; non-probe outcome giữ nguyên `half_open`.
- §2.5 `:139-152`: `is_circuit_open(..., probe_token_out=None)` acquire probe và trả token; `:152` yêu cầu record phải truyền token.
- §2.8 `:179-183`: signature `is_circuit_open` **không có** `probe_token_out` (mâu thuẫn §2.5); và out-param kiểu này không hoạt động với biến local immutable trong Python trừ khi caller truyền mutable holder/dict — contract chưa định nghĩa.
- §3.1 `:222-225` và §3.3 `:242-246`: không call site nào giữ hoặc truyền `probe_token`.
- Hệ quả cụ thể: `_build_intraday_source_candidates` (`vnbroker_adapter.py:190`) acquire probe (state→half_open, key tồn tại); `_fetch_intraday_frame` check lần 2 (§3.1 `:222`) thấy half_open + probe key ⇒ trả True ⇒ skip provider, không có outcome. Daily: `is_circuit_open` `:983` acquire probe, success `:1032` không token ⇒ giữ half_open. Mỗi lần probe TTL hết lại lặp ⇒ provider gần như không bao giờ được gọi lại sau khi half-open.
- `allow_probe` được định nghĩa `:139,145` nhưng không call site nào dùng `allow_probe=False`; bộ lọc candidate đáng lẽ phải dùng để không tiêu probe.

**Fix:** đổi contract trả `(allowed, token)` hoặc context object; thread token xuyên suốt mọi call site; dùng `allow_probe=False` cho check chỉ để lọc candidate; thêm AC integration "half_open → probe success qua adapter → closed".

### R2-O2 [MAJOR] Read-through/seed chưa được đặc tả trong `is_circuit_open` (KBS anti-burst), và seed không atomic

- §2.6 `:164` đặt seed trong mục "Ghi DB" ("trước khi xử lý outcome"); §2.5 `:139-152` không có bước seed khi key miss.
- AC10 `:45` yêu cầu "không burst KBS" nhưng test 9 `:278` chỉ ghi `test_migrate_seed_from_db_row`, không nói test qua `is_circuit_open`.
- Nếu coder bám §2.5, lần check đầu sau deploy gặp key miss ⇒ coi như closed ⇒ burst tại `vnbroker_adapter.py:190,694,811,983` — đúng cái iceman O1 muốn chặn.
- Seed bằng HSET thường có race: worker đọc miss → worker khác seed + record mở circuit → worker cũ HSET đè state mới hơn. Phải HSETNX/atomic trong cùng Lua.

**Fix:** thêm bước seed khi key miss trong `is_circuit_open` (ưu tiên state OPEN/HALF_OPEN còn cooldown), seed atomic (SETNX/HSETNX trong Lua), test read-path với DB row OPEN cooldown chưa hết ⇒ `is_circuit_open` True.

### R2-O3 [MAJOR] Regression command của AC8 chạy test v2 dưới legacy mode

- AC9 `:44` + §2.9 `:193`: TESTING default legacy trừ khi env `true`.
- Test mới `test_circuit_v2.py` nằm trong `market_data`; regression command `python manage.py test market_data data_ingest service_ops` (`:304`) không set `PROVIDER_CIRCUIT_V2_ENABLED=true`.
- §4 `:259-291` không yêu cầu mỗi test v2 tự set env/`mock.patch.dict`. ⇒ Toàn bộ test v2 sẽ chạy legacy (đỏ hoặc xanh giả) trong cổng AC8.

**Fix:** quy định decorator/`mock.patch.dict` cho mọi test v2 (hoặc env trong regression command) và ghi rõ trong §4.

### R2-O4 [MAJOR] Bảng test cũ bị ảnh hưởng vẫn thiếu file đỏ chắc chắn

- `market_data/tests/test_vnbroker_adapter_circuit_fallback.py:65` `self.success.assert_called_with('VCI')` — nếu success price board `:884` nhận `domain` (đúng theo §2.2 `:68`), call thành `('VCI', domain='price_board')` ⇒ assert đỏ. Matrix `:288` chỉ nêu `:86-124`, không nêu `:21-84`.
- `market_data/tests/test_vnbroker_daily_history_guard.py:111,138,164` `assert_any_call('VCI', str(exc), rate_limited=True)` — §3.3 `:242` thêm `domain`/`error_class` cho daily failure `:1051` ⇒ đỏ. File này không có trong matrix.
- Matrix `:286-291` còn thiếu các mock đếm call ở `test_provider_metrics.py` / `test_vnbroker_benchmark.py` (`:191-194`) cần rà.

**Fix:** thêm 2 file trên (+ rà các mock `record_provider_*`) vào matrix với cách sửa cụ thể.

### R2-O5 [MINOR] Probe TTL 90s chưa thực sự lớn hơn worst case

`vnbroker_provider_health.py:48-49`: read timeout 30s, `max_retries` 3. 30×3 = 90 ⇒ không còn buffer; chưa kể connect timeout 10s/attempt và overhead nếu retries = 3 lần thử lại. §2.5 `:153` khẳng định "90s (> worst-case read timeout 30s × retries + buffer)" là sai số học. **Fix:** 120-180s hoặc renew TTL trong lúc probe; ghi rõ semantics `max_retries`.

### R2-O6 [MINOR] Identity sai variant: `opencode/iceman-free#max`

Plan `:324` ghi `opencode/iceman-free#max`, nhưng models API (`tools.opencode.models`) trả `opencode/iceman-free` với `variants: []` ⇒ theo HARD RULE phải là `opencode/iceman-free` + `highest-variant: none-available`. (`opencode/subq-savant-1.4-free` và `opencode-go/beam-contributor` có `#max` hợp lệ.)

### R2-O7 [MINOR] SCOPE `market_data/models.py` nằm ngoài claim

Plan `:29` liệt kê `market_data/models.py` trong SCOPE, nhưng claim `CIRCUIT-V2-0120` (origin/vnsc-claims) không có file này ⇒ pre-commit claim check sẽ chặn nếu coder chạm. Reconcile state chạy qua ORM, không cần sửa models.py. **Fix:** bỏ khỏi SCOPE hoặc cập nhật claim.

### R2-O8 [MINOR] `circuit_breaker_window_seconds` vẫn chưa được xử lý

Bảng ánh xạ `:357` ghi "§2.7 note" cho window, nhưng §2.7 `:169-175` không nhắc `circuit_breaker_window_seconds`; state machine vẫn consecutive-only trong khi strategy `:150` nêu "consecutive_failures không window". **Fix:** ghi rõ giữ consecutive-only (và vì sao) hoặc thêm window semantics.

### R2-O9 [MINOR] DB mirror: race transition↔flush và mixed-mode

CAS `:163` chỉ giữa các flush. Một flush đọc snapshot trước transition rồi save sau transition-save có thể ghi đè state mới. Kill-switch theo process: trong rollout có thể tồn tại đồng thời writer legacy (DB mỗi call) và writer v2 (mirror) trên cùng row. **Fix:** CAS/version trên DB row (hoặc `last_check_at` compare), ghi rõ chấp nhận stale ≤60s + runbook, tránh chạy mixed-mode quá lâu.

### R2-O10 [MINOR] Console payload và probe metadata còn treo

- §2.11 `:204-214` aggregate `state/failures/domains` nhưng không nói `total_requests`, `success_rate`, `latency_ms`, `last_success_at`, `last_check_at`, `last_error` lấy từ đâu khi đọc Redis per-domain (sum/max/latest?) trong `build_provider_health_payload()` `:214`.
- §3.3 `:247`: domain probe "default **hoặc** realtime" chưa chốt.
- AC5 `:40` đòi metric empty tại probe site, nhưng `probe_provider` (`vnbroker_provider_health.py:333-382`) hiện không gọi `record_provider_call`; cần nói rõ thêm metric mới hay miễn.

### R2-O11 [MINOR] Classify: thứ tự ưu tiên và nguồn marker chưa tường minh

Bảng §2.3 `:79-102` không nói thứ tự dòng là thứ tự ưu tiên, trong khi `RateLimitError` cũng là `ConnectionError` (`vnbroker/core/exceptions.py:292`) và `DNSEAuthError` cũng là `DNSEBaseError`. Marker quota nên đọc cả `error_code`/`payload` của `DNSEAuthError` (`vnbroker/connector/dnse/core/errors.py:6-20`), không chỉ message. Test dương/âm của AC1 có thể bắt được precedence nếu viết đủ.

## Điểm đúng cần giữ ở revision này

1. §2.3 giờ bám đúng exception thật của vnbroker 3.11.0 và tách 401/403/OA-401 có lý; giữ hướng "isinstance primary, message fallback".
2. §2.9/AC9 OFF = legacy DB path là ngữ nghĩa rollback đúng; alias `CIRCUIT_V2_REDIS_ENABLED` khớp strategy.
3. §2.4 có bảng transition đầy đủ, kể cả OPEN+outcome và non-probe; Lua idempotent là đúng hướng.
4. Probe key có token, DEL khi record, TTL reap, state hash persistent (AC13) — đúng khung.
5. §3.2 chọn adapter là single owner health cho DNSE tape, cả 2 task check circuit và không double-record.
6. Empty invariant được liệt kê đủ 5 site thật (`vnbroker_adapter.py:344-349,661,891,1005`, `vnbroker_provider_health.py:369`).
7. §2.11 định nghĩa aggregate rule rõ (open thắng, failures=max, domains additive) và AC11 giữ shape FE.
8. §2.2 giữ domain circuit riêng nhưng có bảng mapping sang budget/metrics + provider lowercase.
9. §0 citation đã sửa phần lớn; SCOPE/LIMIT và lessons mới (L-M07 `multi-agent-2.md:34`, L-T01 `tooling-traps.md:44`) đều khớp file:line thật.
10. Non-goals vẫn đúng (không WS/routing/budget/beat task).

## Điều kiện tối thiểu để vòng 3 PASS/AGREE

1. R2-O1: contract token khả thi + thread qua mọi call site (hoặc bỏ ràng buộc token-only cho half_open success) + AC integration.
2. R2-O2: seed read-through trong `is_circuit_open`, atomic, có test read-path KBS.
3. R2-O3/R2-O4: chốt cách bật v2 trong test + bổ sung matrix.

## CHƯA CHẠY

- Không chạy test suite, Redis thật, Postgres hay staging (B3 read-only theo brief): atomicity Lua, race đa tiến trình, regression, AC12 post-deploy đều **CHƯA CHẠY**.
- Không chạy code; mọi kết luận dựa trên đọc source tại `c38bf6768` + vnbroker 3.11.0 tại `D:\Mujoco Projects\vnbroker`.
