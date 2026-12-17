# B3 Verdict VÒNG 3 — CIRCUIT-V2-0120 (subq)

- **Đối tượng:** `docs/PLAN_CIRCUIT_V2_0120.md` @ `2d813b929` (revision B3 vòng 2; HEAD worktree `feat/circuit-v2-0120` = `2d813b929`, worktree sạch). Không đọc verdict r3 của slot còn lại trước khi chốt.
- **Đã đọc verdict của chính tôi:** `docs/evidence/circuit-v2-0120/B3-subq.md` (`d7c3d4a80`, r1) + `B3-subq-r2.md` (`553389f2c`, r2).
- **Vai trò:** auditor B3 độc lập, chỉ đọc + viết verdict. Không chạy test, không sửa plan/source. Claim heartbeat đầu phiên: OK.
- **Identity:** coordinator `opencode-go/muse-ember-1.1-free` · planner `opencode-go/beam-contributor#max` · coder dự kiến `opencode-go/iceman-contributor-free` (highest-variant: none-available) · tôi `opencode/subq-savant-1.4-free#max` · auditor còn lại `opencode/iceman-free` (highest-variant: none-available). Pool tạm thời theo Owner: 2 subq, beam, 2 iceman; lightning đã loại. Plan §7 `:296-303` khớp identity này.

## Verdict vòng 3: NEED_REVISION

Revision vòng 2 đóng được R2-O2…R2-O11 ở mức plan, nhưng **R2-O1 mới đóng một phần** và revision sinh **2 lỗ hổng major mới**. Cổng chưa đạt: còn ≥1 blocker + ≥2 major mở.

## Bảng đóng/mở

### Objection vòng 1 — không có cái nào mở lại

| Objection r1 | Trạng thái r3 |
|---|---|
| subq O1 classify exception thật | ĐÓNG (giữ từ r2) |
| subq O2 kill-switch no-op/compat | ĐÓNG (giữ từ r2) |
| subq O3 probe TTL/DEL/state TTL/flush owner | ĐÓNG — TTL nay 180s (§2.5:119), xem R2-O5 |
| subq O4 backfill transport/user caller/enforce | ĐÓNG (giữ từ r2) |
| subq O5 transition/race | ĐÓNG bảng đầy đủ (§2.4:92-107) — token handoff còn ở R2-O1 |
| subq O6 DB mirror flush/race/counters | ĐÓNG MỘT PHẦN — race transition↔flush còn ở R2-O9 |
| subq O7 empty invariant | ĐÓNG (giữ từ r2) |
| subq O8 company/financials claim | ĐÓNG (giữ từ r2) |
| subq O9 console aggregate | ĐÓNG (giữ từ r2) |
| subq O10 domain naming/normalize | ĐÓNG (giữ từ r2) |
| subq O11 citations | ĐÓNG — còn range minor N6 |
| subq O12 AC thiếu | ĐÓNG (giữ từ r2) |
| subq O13 metadata/identity/window | ĐÓNG — identity iceman variant đã sửa (R2-O6), window ở R2-O8 |
| iceman r1 O1–O6 (seed/migrate, prefix helper, probe TTL/flush owner, kill-switch/rollback, aggregate/company, runbook/test matrix) | ĐÓNG cả 6, giữ từ r2 (`B3-subq-r2.md:28-33`) |

### Objection vòng 2 (r2) — đối tượng của vòng này

| Objection r2 | Trạng thái r3 | Bằng chứng |
|---|---|---|
| **R2-O1 [BLOCKER]** probe token không được truyền ⇒ HALF_OPEN không bao giờ đóng | **CÒN MỞ (đã thu hẹp)** | Đóng được: API tách `is_circuit_open`/`acquire_probe` (§2.5:111-116), `probe_owned` trong signature (§2.8:147-151), AC13:48, DEL probe khi owner outcome (§2.4:103-104, §2.5:118), non-probe success KHÔNG đóng mạch (§2.4:99,105). Còn mở: (1) chỉ `_fetch_intraday_frame` dùng `acquire_probe` (§3.1:197); daily/price board/realtime price/company/financials/backfill chỉ record (§3.3:215-220, §3.2:209-211) ⇒ ở half_open mọi outcome là non-owner (§2.4:105) ⇒ không bao giờ close/reopen. Nếu `is_circuit_open` trả False cho half_open (điều §3.1:197 buộc phải có) thì provider bị gọi mãi mà mạch không đóng; nếu trả True thì provider bị chặn vĩnh viễn vì không ai acquire probe. (2) Return của `is_circuit_open` khi half_open KHÔNG được định nghĩa (§2.5:111 chỉ "read-only filter"), mâu thuẫn: §3.1:197 cần False để `acquire_probe` chạy; AC10:45 lại đòi seed HALF_OPEN ⇒ True. (3) §2.5:113 nói CLOSED ⇒ True nhưng "probe_owned context false", trong khi §3.1:198-200 truyền `probe_owned=probe_acquired` (True ở CLOSED) — contract phải là `probe_owned = token is not None`. (4) Bảng §2.4:103-105 không có dòng half_open + empty + owner ⇒ probe key không được DEL ngay, chờ hết TTL 180s. (5) "process-local context" (§2.5:117) chưa nói thread-local. (6) AC13 chỉ test state machine, thiếu AC integration "half_open → acquire → gọi provider → record owner → closed". |
| R2-O2 [MAJOR] seed/read-through trong read path + atomic | **ĐÓNG** (reservation) | §2.5:111 seed khi key miss trong `is_circuit_open`; §2.6:129-132 Lua `if not EXISTS ... end` atomic, counters chỉ domain `default`, GREATEST monotonic; AC10:45; test 9 §4:251 có read-path. Reservation: `acquire_probe` không seed khi key miss (§2.5:112-116); AC10 half_open→True mâu thuẫn probe flow (đã gộp vào R2-O1). |
| R2-O3 [MAJOR] regression command chạy test v2 dưới legacy | **ĐÓNG** phần nêu | §4:266 "Mọi test v2 phải tự set `PROVIDER_CIRCUIT_V2_ENABLED=true` qua decorator/env"; AC8:43 + §5:281 command có env. Nhưng env toàn cục sinh lỗi mới N1. |
| R2-O4 [MAJOR] matrix thiếu file đỏ chắc chắn | **ĐÓNG** (reservation) | §4:262 thêm `test_vnbroker_adapter_circuit_fallback.py:21-84` (`assert_called_with('VCI')` tại :65); §4:263 thêm `test_vnbroker_daily_history_guard.py:111,138,164`. Compat signature keyword-only (§2.8:147-151) giữ caller cũ, nhưng assert chặt sẽ đỏ khi call site thêm domain/error_class — plan đã ghi "cập nhật mock/compat signature". Reservation: nên ghi cụm kwarg mới để sửa assert chính xác. |
| R2-O5 [MINOR] probe TTL 90s chưa lớn hơn worst case | **ĐÓNG** (reservation) | §2.5:119 TTL 180s. Worst case 3 attempt × (10 connect + 30 read) = 120s; nếu `max_retries=3` nghĩa là 3 retry sau attempt đầu (4 attempt): 160s + 6s delay = 166s ⇒ còn 14s. SOC config override timeout được (`vnbroker_provider_health.py:48-49` chỉ là default) ⇒ nên ghi rõ semantics `max_retries` hoặc renew TTL. |
| R2-O6 [MINOR] identity sai variant iceman | **ĐÓNG** | §7:302 `opencode/iceman-free (highest-variant: none-available)` đúng brief. |
| R2-O7 [MINOR] SCOPE `models.py` ngoài claim | **ĐÓNG** | §0 SCOPE:29 chỉ còn 3 file (`vnbroker_provider_health.py`, `vnbroker_adapter.py`, `data_ingest/tasks.py`). Vấn đề tương tự với `service_ops/tests/**` ở N3. |
| R2-O8 [MINOR] `circuit_breaker_window_seconds` | **ĐÓNG** | §2.6:134 giữ consecutive-only + rationale. |
| R2-O9 [MINOR] DB mirror race transition↔flush + mixed-mode | **ĐÓNG MỘT PHẦN** | CAS flush §2.6:127, GREATEST counters :132, mixed-mode :133 + §6:294, stale ≤60s chấp nhận. Còn: transition save chưa có CAS/version; flush phải `update_fields` để không đè state mới — plan chưa nói. |
| R2-O10 [MINOR] console counters/probe domain/metric | **ĐÓNG** | §2.11:183-188 định nghĩa sum/max/latest/last_error; §3.3:220 chốt probe → `default` + thêm metric empty. |
| R2-O11 [MINOR] classify precedence/marker | **ĐÓNG** | §2.3:73-86 ghi rõ thứ tự là precedence + nguồn marker `http_status/status_code, error_code, payload, message`. |

## Findings mới do revision vòng 2 tạo ra

### N1 [MAJOR] AC8 bật v2 toàn cục nhưng matrix không reconcile hết test cũ

- AC8:43 chạy `PROVIDER_CIRCUIT_V2_ENABLED=true python manage.py test market_data data_ingest service_ops -v 2`; §2.9:161 nói TESTING default legacy "trừ env true tường minh" ⇒ env toàn cục biến **mọi** test sang v2, không chỉ test v2.
- `market_data/tests/test_vnbroker_provider_health.py:13-45`: sau khi `is_circuit_open` chuyển HALF_OPEN, test gọi `record_provider_failure` non-probe và đòi row OPEN ở `:39`; bảng §2.4:105 giữ half_open cho non-owner ⇒ đỏ. Matrix :261 chỉ ghi "set env v2 hoặc test legacy path" — dưới env toàn cục không thể legacy trừ khi test tự patch env false.
- `market_data/tests/test_vnbroker_intraday_dnse_rt.py:35` là `SimpleTestCase`; v2 record path cần `get_soc_vnbroker_config()` (đọc DB) và có thể flush DB mirror; test chỉ patch `_circuit_open_provider`/`_circuit_record_provider` (`:40-41`) ⇒ `SimpleTestCase` cấm DB ⇒ đỏ. Matrix :264 chỉ nói mock `is_circuit_open`/`acquire_probe`.
- `service_ops/tests/test_vnbroker_console.py:84-134` đọc DB row ngay sau mỗi `record_provider_*` (vd `:85-93`); v2 chỉ mirror DB khi transition/flush (§2.6:124-127) ⇒ row không tồn tại/không cập nhật ⇒ đỏ. Matrix :265 chỉ nói "aggregate/domain detail".
- Fix đề xuất: chạy AC8 thành 2 lượt (suite cũ legacy mặc định + `test_circuit_v2` với env true), hoặc ép legacy trong từng test cũ bằng `mock.patch.dict(os.environ, ...)`, hoặc ghi rõ test nào viết lại theo v2; matrix phải liệt kê đủ.

### N2 [MAJOR] Check circuit ở các path cũ không truyền domain, trong khi record ghi domain khác

- `vnbroker_adapter.py:983` gọi `is_circuit_open(current_source)` (daily) nhưng §3.3:215 record domain `daily`.
- `vnbroker_adapter.py:811` (price board) vs §3.3:217 domain `price_board`.
- `vnbroker_adapter.py:694` (realtime price) vs §3.3:216 domain `realtime_price`.
- Company/financials không có check nào (§3.3:218-219 chỉ thêm record).
- `is_circuit_open(provider, domain=None)` default `default` (§2.8:152) ⇒ check đọc key `default`, record ghi key domain ⇒ circuit mở ở domain KHÔNG BAO GIỜ chặn. §3.1:196 đã ghi rõ domain cho intraday; các path khác plan im lặng.
- Fix: ghi rõ mọi check dùng cùng domain với record (hoặc chốt tất cả dùng `default`).

### N3 [MINOR] Matrix yêu cầu sửa file `service_ops` ngoài claim

- §4:265 yêu cầu `service_ops/tests/test_vnbroker_console.py:95-123`; claim `CIRCUIT-V2-0120` (origin/vnsc-claims) chỉ có `market_data/tests/**` + `data_ingest/tests/**`, không có `service_ops/**` ⇒ pre-commit claim check chặn nếu coder sửa. Cần mở rộng claim hoặc chứng minh test giữ nguyên (liên quan N1).

### N4 [MINOR] Seed `open_count`/`cooldown` từ DB row là bất khả thi với schema hiện tại

- §2.6:130 seed `state/opened_at/cooldown/open_count` từ DB row, nhưng §2.7:142 nói "open_count source of truth Redis; DB không lưu", và `market_data/models.py:618-641` không có field `open_count`/`cooldown_until` (chỉ `circuit_opened_at`). Seed cooldown phải derive từ `circuit_opened_at` + SOC config; ghi rõ.

### N5 [MINOR] `outcome='error'` không có trong contract

- §2.5:118 gọi `record_provider_outcome(..., outcome='error')` nhưng bảng §2.4:94-105 chỉ có `success/failure/empty`; §2.8:149 cũng không định nghĩa `'error'`.

### N6 [MINOR] Citation range lệch

- §0 row 6 (:19) ghi `backfill_intraday_tick_user` `data_ingest/tasks.py:2848-2900` nhưng `def` thật ở `:2838`.
- Matrix :261 ghi `test_vnbroker_provider_health.py:8-47` trong khi file chỉ 45 dòng; :262 ghi `test_vnbroker_adapter_circuit_fallback.py:86-124` trong khi file 112 dòng. Chỉ citation, không đổi kết luận.

### N7 [MINOR] Company/financials health wiring chưa định nghĩa outcome aggregate

- §3.3:218-219 "thêm record success/failure/empty → company/financials" nhưng `fetch_company_info` (`vnbroker_adapter.py:1573-1660`) và `fetch_company_financials` (`:1669-1739`) nuốt exception từng sub-call và hiện chỉ ghi metrics success (`:1637-1641`, `:1718-1722`). Cần định nghĩa outcome khi một phần sub-call fail (và không ghi success khi mọi sub-call fail).

## Điểm đúng cần giữ ở revision này

1. Tách `is_circuit_open` (bool, không cấp probe) khỏi `acquire_probe` + `probe_owned` là hướng đúng; chỉ cần thread đủ ở mọi call site và định nghĩa return khi half_open.
2. Seed read-through bằng Lua `if not EXISTS` + counters chỉ domain `default` + GREATEST per counter (không lùi số liệu).
3. Classify có precedence tường minh, marker đọc `status_code/http_status/error_code/payload/message`.
4. Identity §7 khớp brief (iceman none-available).
5. Bảng transition đã định nghĩa open/half_open non-owner, không có race "2 worker cùng mở" làm phình backoff.
6. Matrix đã bao đúng 2 file tôi nêu ở r2.

## Điều kiện tối thiểu để vòng 4 PASS/AGREE

1. R2-O1: định nghĩa `is_circuit_open` khi half_open (thống nhất với AC10 và §3.1), gọi `acquire_probe` ở MỌI path record (daily, price board, realtime price, company, financials, backfill) hoặc chứng minh bằng bảng transition vì sao half_open tự resolve; `probe_owned = token is not None`; thêm dòng half_open + empty + owner; AC integration half_open → closed.
2. N1: reconcile AC8 env=true với toàn bộ test cũ (2 lượt hoặc patch env từng test) + matrix đầy đủ.
3. N2: check và record dùng cùng domain ở mọi path.

## CHƯA CHẠY

- Không chạy test suite, Redis thật, Postgres hay staging (B3 read-only theo brief): atomicity Lua, race đa tiến trình, regression AC8, AC10/AC12 post-deploy đều **CHƯA CHẠY**.
- Không chạy code; mọi kết luận dựa trên đọc plan tại `2d813b929` + source tại cùng revision + vnbroker 3.11.0.
