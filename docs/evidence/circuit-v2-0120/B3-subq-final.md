# B3 Verdict CUỐI — CIRCUIT-V2-0120 (subq)

- **Đối tượng:** `docs/PLAN_CIRCUIT_V2_0120.md` @ `9089cc178` (revision B3 vòng 3/3 cuối; HEAD worktree `feat/circuit-v2-0120` = `9089cc178`, worktree sạch).
- **Đã đọc verdict của chính tôi:** `B3-subq.md` (r1), `B3-subq-r2.md` (r2), `B3-subq-r3.md` (r3, commit `e9334100b`). Không đọc verdict final của slot còn lại trước khi chốt.
- **Vai trò:** auditor B3 độc lập, chỉ đọc + viết verdict. Không chạy test, không sửa plan/source. Heartbeat claim đầu phiên: OK (`coord-claim.cjs heartbeat` → `[coord] heartbeat CIRCUIT-V2-0120`).
- **Identity:** coordinator `opencode-go/muse-ember-1.1-free` · planner `opencode-go/beam-contributor#max` · coder dự kiến `opencode-go/iceman-contributor-free` (highest-variant: none-available) · tôi `opencode/subq-savant-1.4-free#max` · auditor còn lại `opencode/iceman-free` (highest-variant: none-available). Plan §7:328-333 khớp.

## Verdict: NEED_REVISION

Cổng chưa đạt: **1 blocker** (R2-O1 vẫn mở), **0 major mới**, các minor còn lại ở dưới. N1/N2 của vòng trước đã đóng ở mức plan.

## Bảng đóng/mở

| Objection | Trạng thái | Bằng chứng |
|---|---|---|
| **R2-O1 [BLOCKER]** probe handoff mọi path + semantics HALF_OPEN | **CÒN MỞ** | §3.1:211 chỉ intraday; §3.3:234 chỉ probe; không acquire ở §3.2:222-225 và §3.3:229-233 (daily/price_board/realtime_price/company/financials/backfill); §2.5:116 half_open⇒True trong khi §3.1:211 cần acquire ở half_open; §2.4 đã bỏ dòng open+cooldown hết→half_open so với `2d813b929` |
| **N1 [MAJOR]** AC8 env toàn cục | **ĐÓNG** | AC8:44 tách (a) suite cũ mặc định legacy, (b) `PROVIDER_CIRCUIT_V2_ENABLED=true` chỉ cho `test_circuit_v2`; §4:295 mọi test v2 tự set env; matrix :290-294: 3 test nguy cơ thuộc nhóm legacy (provider_health :290 ghi rõ "giữ legacy path") |
| **N2 [MAJOR]** check/record khác domain | **ĐÓNG** | §3.3:229-233 ghi domain tại check `vnbroker_adapter.py:983/694/811` + company/financials; §3.2:223 backfill; §3.5:248-258 bảng đủ 9 entrypoint. Tự mở xác nhận call site tồn tại: :190, :313, :344-349, :661, :694, :811, :891, :983, :1005 |
| R2-O2 seed read path atomic | ĐÓNG (giữ r3) | §2.6:141-145, AC10:46 |
| R2-O3 regression env | ĐÓNG | trùng N1 |
| R2-O4 matrix file đỏ chắc chắn | ĐÓNG (reservation) | §4:291-293 |
| R2-O5 [MINOR] probe TTL | ĐÓNG MỘT PHẦN | §2.5:126 TTL 180s; "semantics max_retries" vẫn là chỉ dẫn, chưa có nội dung |
| R2-O6 identity variant | ĐÓNG | §7:328-333 |
| R2-O7 SCOPE models.py | ĐÓNG | §0:30 |
| R2-O8 window_seconds | ĐÓNG | §2.6:147 |
| R2-O9 [MINOR] DB mirror race | ĐÓNG MỘT PHẦN | §2.6:137-139 CAS flush + GREATEST; transition save chưa CAS/version, flush chưa nói `update_fields` |
| R2-O10 console counters | ĐÓNG | §2.11:186-202 |
| R2-O11 classify | ĐÓNG | §2.3:75-88 |
| R3 N3 service_ops ngoài claim | ĐÓNG MỘT PHẦN | §0:33 non-goal; §4:294 "trừ khi amend claim" |
| R3 N4 open_count/cooldown seed | ĐÓNG | §2.6:130,141-145; §2.7:155 |
| R3 N5 outcome='error' | ĐÓNG | §2.8:163 |
| R3 N6 citations | ĐÓNG | §0 row 6 `:2838-2890`; §4:290-291 |
| R3 N7 company/financials aggregate | ĐÓNG | §3.3:232-233 |

## Objection còn mở (đánh số)

### 1. [BLOCKER] R2-O1 — probe handoff chưa thread tới mọi entrypoint; HALF_OPEN vẫn tự chặn probe và không có đường phục hồi

Đã đóng một phần: `probe_owned` được tách khái niệm (§2.5:124), bảng có dòng half_open+empty+owner (§2.4:106), AC13 có integration half_open→closed (AC13:49, §4:283), test contextvars (§4:287).

Còn mở:
- **a. Thiếu acquire_probe ở 7/9 entrypoint.** `acquire_probe` chỉ xuất hiện ở §3.1:211 (intraday realtime) và §3.3:234 (probe_provider). Daily, realtime_price, price_board, company, financials (§3.3:229-233) và backfill system/user (§3.2:222-225) chỉ check + record. Ở half_open mọi outcome của các path này là non-owner ⇒ state remains half_open (§2.4:107), trong khi `is_circuit_open` trả True (§2.5:116) ⇒ mọi caller bị chặn vĩnh viễn, không ai close/reopen.
- **b. Transition OPEN→HALF_OPEN bị bỏ khỏi §2.4** (có ở `2d813b929`). Rev3 chỉ còn `acquire_probe` làm transition (§2.5:121), nhưng acquire lại nằm SAU filter `is_circuit_open` (§3.1:210-211) mà filter trả True khi open (§2.5:115) ⇒ acquire không bao giờ chạy, kể cả intraday ⇒ sau cooldown mạch kẹt open vĩnh viễn. Plan không định nghĩa `is_circuit_open(open)` khi cooldown đã hết (legacy có hành vi False + chuyển half_open tại `vnbroker_provider_health.py:186,203-206`).
- **c. Mâu thuẫn trực tiếp:** §2.5:116 nói half_open ⇒ True (non-probe bỏ qua), §3.1:211 lại nói "nếu state half-open và not acquired ⇒ skip candidate" (muốn acquire chạy ở half_open). Không thể cả hai nếu filter đứng trước acquire.
- **d. [MINOR] probe_owned ở CLOSED:** §2.5:119 nói closed ⇒ "probe_owned context false" nhưng §3.1:212 truyền `probe_owned=probe_acquired` (True ở CLOSED). Nên chốt `probe_owned = token is not None` hoặc ghi rõ CLOSED bỏ qua tham số (đã có §2.5:124) và đừng nói "context false".
- **e. [MINOR] contextvars:** §2.5:123 nói contextvars "propagate sang thread pool" — sai mặc định của Python (thread mới không thừa hưởng context; chỉ asyncio task copy). Test 17 (§4:287) chỉ test 2 thread acquire đồng thời, không test acquire ở thread A → record ở thread B. Cần sửa rationale + thêm test cross-thread hoặc khẳng định acquire/record cùng thread.

## Minor còn lại

| # | Minor | Bằng chứng |
|---|---|---|
| M1 | Counter seed: AC10:46 nói seed vào domain `default`, §2.6:145 nói aggregate key | chốt một cách; console §2.11:197 đọc aggregate |
| M2 | Seed cooldown không nói mốc | §2.6:143 cooldown=base; nếu tính từ now thay vì opened_at+base thì block bị kéo dài |
| M3 | R2-O9 residual | transition save chưa CAS/version (§2.6:132); flush chưa nói `update_fields` để không đè state mới |
| M4 | R2-O5 residual | §2.5:126 chưa ghi semantics max_retries; TTL 180s vs worst case 166s (4 attempt) chỉ còn 14s |
| M5 | Console test ngoài claim | §4:294 cần amend claim mới được sửa `service_ops/tests/test_vnbroker_console.py` (§0:33 đang là non-goal) |
| M6 | Claim note lệch plan | claim JSON ghi "SET NX EX 30" trong khi §2.5:121/126 là EX 180 — cập nhật note khi heartbeat |

## Findings mới do revision 3 tạo ra

| # | Finding | Mức | Chi tiết |
|---|---|---|---|
| N8 | Bỏ dòng transition open+cooldown→half_open ở §2.4 nhưng vẫn `open ⇒ True` (§2.5:115) và acquire sau filter (§3.1:210-211) | **BLOCKER (gộp R2-O1b)** | Không còn đường tự phục hồi; gộp vào objection 1 để không đếm trùng |
| N9 | AC10:46 "Seed counters chỉ vào domain `default`" >< §2.6:145 "chỉ vào aggregate key" | MINOR | M1 |
| N10 | §2.5:123 khẳng định contextvars propagate sang thread pool | MINOR | 1e |

Không có major mới ngoài R2-O1.

## Điều kiện tối thiểu để vòng sau PASS/AGREE

1. R2-O1: chốt MỘT luồng: `acquire_probe` trước filter ở mọi entrypoint (hoặc bảng chứng minh path không acquire tự resolve), định nghĩa `is_circuit_open` cho open khi cooldown đã hết, `is_circuit_open(half_open)` chỉ True với non-owner, `probe_owned = token is not None`, AC integration half_open → acquire → record owner → closed cho ít nhất 2 entrypoint đại diện (intraday + backfill).
2. Minor M1-M6 (có thể waiver riêng lẻ, ghi lý do).

## CHƯA CHẠY

- Không chạy test suite, Redis thật, Postgres hay staging (B3 read-only theo brief): atomicity Lua, race đa tiến trình, regression AC8, AC10/AC12 post-deploy đều **CHƯA CHẠY**.
- Không chạy code; mọi kết luận dựa trên đọc plan tại `9089cc178` + source tại cùng revision (vnbroker 3.11.0 theo plan §0).