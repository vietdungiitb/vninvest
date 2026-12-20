# B3 verdict — CREDENTIAL-HARDENING-0122 (S5b) — auditor slot `opencode-go/beam-contributor#max`

> Slice: `CREDENTIAL-HARDENING-0122` · Branch `feat/credential-hardening-0122` · Worktree `D:\Mujoco Projects\wt\credential-hardening-0122`
> Plan reviewed: `docs/PLAN_CREDENTIAL_HARDENING_0122.md` @ `2ab6dde9b` (HEAD hiện tại, khớp claim).
> Auditor: `opencode-go/beam-contributor#max` (Tier-E). Coordinator: `opencode-go/muse-ember-1.1-free`. Planner: `opencode-go/subq-savant-1.4-free#max`. Coder dự kiến: `opencode/muse-ember-1.1-free#max` (highest-variant: max). Auditor còn lại: `opencode/subq-savant-1.4-free#max`.
> Rule provider/slot (Owner 16/12): auditor độc lập tính theo **model+provider slot**. Slot của tôi = `opencode-go/beam-contributor#max`, slot còn lại = `opencode/subq-savant-1.4-free#max` — khác nhau và khác coordinator/planner/coder. Plan §1 identity khớp.
> Quy ước: không đọc verdict slot kia trước khi chốt. Không đọc tiếng Việt qua console shell — mọi trích dẫn file:line lấy qua công cụ đọc file UTF-8.

## Verdict

**NEED_REVISION (O1–O3 blocking; R1–R6 reservations).** Kỹ thuật plan đúng hướng, citation khớp code thật (đã tự mở), scope/non-goals khớp claim CAS, lessons checklist đúng file thật. Tuy nhiên có 3 điểm vận hành phải sửa trong plan trước B6: (O1) đường cấu hình env không khả thi theo compose hiện tại; (O2) điều kiện gating AC4 chưa đo được; (O3) runbook rotation thiếu lệnh exact và chưa xử lý rolling-deploy mixed version. Không có REJECT.

---

## 1. Bảng kiểm citation (§4–§5 plan, đã tự mở file thật)

| # | Claim plan | File:line plan trích | Kết quả |
|---|---|---|---|
| 1 | Cấp ticket flat `{ticket, expiresIn}` | `identity_access/views_ws_ticket.py:26-55`; `ws_ticket.py:23-40` | ✓ khớp |
| 2 | TTL human 60s, machine 30s | `ws_ticket.py:14-16` | ✓ khớp (`WS_TICKET_TTL_S=60`, machine 30) |
| 3 | Redeem single-use `get`+`delete` | `ws_ticket.py:43-51` | ✓ khớp |
| 4 | Payload/scope + machine strip | `ws_ticket.py:33-38`, `:54-64` | ✓ khớp |
| 5 | WS resolver `?ticket=` ưu tiên, `?token=` fallback | `ws_ticket.py:78-93` | ✓ khớp |
| 6 | `resolve_ws_identity` trả `auth_method` | `ws_ticket.py:96-108` | ✓ khớp (method derive theo query parts) |
| 7 | MarketTicker dùng legacy resolver; Realtime dùng identity + set auth_method | `consumers.py:58-61`, `:129-139` | ✓ khớp |
| 8 | Machine ticket strip quyền | `consumers.py:201-203` (gate event ticket-only) | ✓ khớp (opted events gated by `auth_method != 'ticket'`) |
| 9 | Token compat SSE 4 view | `signal_intelligence/views.py:834-844`; `signals_stream.py:148-152`; `overview_stream.py:139-143`; `dataops_stream.py:102-106` | ✓ khớp |
| 10 | PAT pepper đơn | `models.py:41-44`; `:338-349` | ✓ khớp (`_hash_pat_secret` dùng env `CORE_PAT_PEPPER`) |
| 11 | Cached PAT path verify lần 2 | `authentication.py:97-106` | ✓ khớp (`_hash_pat_secret` so sánh hash) |
| 12 | Pepper validation prod | `settings.py:86-91` | ✓ khớp |
| 13 | Widget alert stream hỗ trợ cả ticket/token | `alertStreamClient.ts:10,13,42-43` | ✓ (repo widget, chỉ đọc — không verify trong worktree này) |
| 14 | Access log nginx vhost `$request` | compose/nginx (container) | ✓ theo plan, không verify local |
| 15 | `hash_with_pepper` dead code | `vninvest_core/utils/encryption.py:263-267` | ✓ grep 0 caller (plan tự báo) |
| 16 | Telemetry hiện trạng 0 | grep `core:1:metrics:ws_auth` = 0 | ✓ (module chưa tồn tại) |
| 17 | `WS_ALLOW_QUERY_TOKEN_COMPAT` chưa có | grep = 0 | ✓ |
| 18 | `CORE_PAT_PEPPER_PREVIOUS` chưa có | grep compose.staging.env = 0 | ✓ |
| 19 | Baseline sha `1db7c4787` | git | ✓ tồn tại, nhưng là commit docs closeout (VN-BROKER-312); code baseline thực tế là merge commit trước đó — ghi rõ trong evidence. |

Kết luận citation: **không có citation sai material**. Lệch nhỏ: plan ghi `ws_ticket.py:96-108` cho `resolve_ws_identity` — đúng (hàm bắt đầu `:96`). Plan ghi `consumers.py:201-203` gate event ticket-only — đúng. Plan ghi `authentication.py:97-106` — đúng.

---

## 2. Đánh giá độc lập các điểm trọng tâm (task)

### 2.1 AC4 gating theo chu kỳ (Rủi ro #1)

**Hiện trạng plan:** §6.2 + AC4: giai đoạn 1 default `true`; giai đoạn 2 chỉ flip default sang `false` sau khi `core:1:metrics:ws_auth:ws:method:token = 0` ổn định trong `≥1 chu kỳ deploy (≥7 ngày hoặc 1 chu kỳ release được chốt)` VÀ widget đã ticket-only. Slice này KHÔNG đổi default. §13 #1 tự báo CHƯA ĐO.

**Đánh giá:**
- Plan **không đổi default trong code** trong slice này — đúng, không có dòng nào set false. ✓
- Nhưng **không có guard cơ học** ngăn ai đó set env `WS_ALLOW_QUERY_TOKEN_COMPAT=false` trên staging trước khi có số đo. Vì flag đọc từ env (§6.2) và code chỉ `os.environ.get(..., 'true')`, chỉ cần env file + recreate là tắt được. Plan §10 nói env thêm trong `compose.staging.env` + recreate. Không có assertion startup "nếu metric token > 0 trong 7 ngày gần nhất thì từ chối boot khi flag false". Điều này là chủ đích (Owner giữ quyền flip), nhưng plan phải ghi rõ **ai được quyền flip và bằng chứng bắt buộc**.
- Điều kiện "ổn định ≥1 chu kỳ" **chưa định nghĩa đo được**: `≥7 ngày hoặc 1 chu kỳ release được chốt` là OR mơ hồ. Metric counter có TTL 7 ngày (`cache.add(key, 0, timeout=7*86400)` trong §6.1) ⇒ "0 ổn định trong ≥1 chu kỳ" nên chốt là **0 trong cửa sổ rolling 7 ngày (tương đương TTL counter) liên tục**, không phải "hoặc 1 release". Cũng cần ngưỡng tối thiểu kết nối (nếu 0 kết nối thì 0 token là vô nghĩa) — ví dụ ≥N kết nối WS thành công trong cửa sổ. Plan không nêu.
- Metric chỉ đếm **auth thành công** (resolve trả user). Token bị từ chối do flag off hoặc token sai → không incr. Vì vậy "token=0" có nghĩa "không có client nào auth thành công bằng token" — đúng semantics gating. ✓ nhưng plan phải ghi rõ (R1).
- Chicken-and-egg: flag vẫn ON trong giai đoạn đo ⇒ token client vẫn auth được và incr ⇒ count không về 0 cho tới khi widget ticket-only. Plan đã ghi widget follow-up. ✓

**Kết luận:** không blocking code, nhưng **blocking deploy/runbook**. → **O2**.

### 2.2 Flag nguồn env→settings & compose propagation (Rủi ro #2)

**Hiện trạng plan:** §6.2: `WS_ALLOW_QUERY_TOKEN_COMPAT = os.environ.get('WS_ALLOW_QUERY_TOKEN_COMPAT', 'true')...`; code đọc `getattr(settings, ...)`. §10: "Env thêm trong `compose.staging.env` + recreate service đọc biến (`core-api`, worker liên quan). Không sửa compose trong repo."

**Đánh giá (đã mở compose thật):**
- `docker-compose.yml` (prod) map `REDIS_URL`, `CORE_PAT_PEPPER` cho core-api/worker/beat, **không** map `WS_ALLOW_QUERY_TOKEN_COMPAT` hay `CORE_PAT_PEPPER_PREVIOUS`. `docker-compose.prod.yml` tương tự. `docker-compose.staging.yml` overlay cũng **không** map hai biến này (chỉ thêm Turnstile/CSRF/...).
- Bài học L-M08 + comment trong staging overlay (dòng 15-30) stating rõ: "Thêm biến vào file env **không đủ** — biến phải được truyền vào container." Đây là bài học đã trả giá.
- Vì vậy plan §10 "Env thêm trong compose.staging.env + recreate" **không làm biến vào container**. Hệ quả:
  - `WS_ALLOW_QUERY_TOKEN_COMPAT`: code default `true` ⇒ staging/prod vẫn compat ON; không nguy hiểm bảo mật ngay, nhưng **không thể tắt** bằng env ⇒ AC4 gating không thể thực thi. Flag trở thành dead config.
  - `CORE_PAT_PEPPER_PREVIOUS`: luôn rỗng trong container ⇒ rotation dual-pepper **không hoạt động**; metric legacy luôn 0; PAT mint bằng pepper cũ bị reject sau khi đổi current ⇒ **rớt toàn bộ PAT đang dùng**. Đây là rủi ro cao.
- Plan §6.4 nói `_pat_peppers()` đọc settings với fallback env — "một nguồn đọc duy nhất" — nhưng nếu env không vào container thì fallback cũng rỗng.

**Kết luận:** đây là lỗi vận hành cụ thể, phải sửa plan trước B6. Hai đường:
  (a) Thêm mapping vào `docker-compose.staging.yml` overlay (và prod nếu muốn vĩnh viễn) — overlay là cơ chế đã chấp nhận, không phải sửa prod compose. Cần coordinator exemption vì compose trong deny-list shared.
  (b) Hoặc cấu hình qua DB (không phù hợp flag hành vi auth toàn hệ thống; plan đã chọn env).
  Plan phải chốt đường (a) và ghi exact lines + verify `docker exec ... env | grep`. → **O1**.

### 2.3 Rollback (Rủi ro #3)

**Hiện trạng plan:** §10 rollback: đặt `WS_ALLOW_QUERY_TOKEN_COMPAT=true` + khôi phục pepper cũ + recreate; "không cần revert code. Ticket vẫn chạy." §6.4: rollback rotate = `CORE_PAT_PEPPER=<old>` + bỏ PREVIOUS + deploy.

**Đánh giá:**
- Flag compat đọc per-request/connect (helper `ws_query_token_compat_enabled()` gọi tại 5 điểm). Bật lại ⇒ các handshake mới chấp nhận `?token=` ngay sau recreate. ✓ không cần revert code.
- **Kết nối đang mở không bị ảnh hưởng** (WS đã upgrade, SSE stream đang chạy): flag chỉ áp cho connect/handshake mới. Plan không nói rõ điều này cho compat flag (chỉ nói cho pepper rotation §6.4 "kết nối WS đang mở không re-auth"). Cần ghi rõ để vận hành không kỳ vọng cắt kết nối cũ ngay.
- Tắt nhầm giữa phiên: không cắt kết nối đang sống, nhưng client mới (hoặc reconnect sau mất mạng) bị 4401/401. Plan nên ghi "rollback compat = recreate, ảnh hưởng handshake mới, kết nối cũ giữ nguyên".
- Pepper rollback: đặt current=old + bỏ PREVIOUS + recreate. PAT mint bằng new pepper trong cửa sổ sẽ bị invalid sau rollback (vì old pepper không verify new-pepper hash). Plan nên ghi rõ: rollback pepper chỉ an toàn **trước khi** mint PAT mới; nếu đã mint thì phải giữ new as current hoặc re-issue. Hiện plan không nêu. → reservation.
- Cached path (`request._pat_credential`): sau rollback, cached credential hash (new pepper) không match old current ⇒ fallback DB ⇒ resolve_from_raw_secret với old pepper ⇒ PAT cũ OK, PAT mới fail. Nhất quán. ✓

### 2.4 Runbook rotation dual-pepper (Rủi ro #4)

**Hiện trạng plan:** §6.4 trình tự 6 bước; AC9 yêu cầu `docs/evidence/.../pepper-rotation-runbook.md` với thứ tự deploy, lệnh verify, rollback. §13 #6: "Pepper rotation live: chưa diễn tập (chỉ unit-level dual verify + runbook)."

**Đánh giá:**
- Trình tự thêm pepper mới → deploy → verify → bỏ cũ **không rớt PAT đang dùng** nếu `PREVIOUS=old` được set **trước hoặc cùng lúc** đổi current. Vì resolve thử current (new) rồi previous (old). PAT cũ hash bằng old pepper ⇒ previous match. ✓ logic đúng.
- Nhưng **rolling deploy mixed version**: trong thời gian recreate từng service, worker cũ (chỉ biết current=old, không có previous logic nếu chưa update code) sẽ reject PAT mint bằng new pepper. Plan §6.4 giả định code đã deploy xong rồi mới mint PAT mới, nhưng không ghi "recreate tất cả core service cùng lúc / không rolling từng service". Cần bổ sung: deploy atomic (recreate core-api + tất cả core-worker* + beat trong cùng lệnh compose up), và không mint PAT mới cho tới khi `docker exec ... env` xác nhận PREVIOUS có mặt ở mọi container.
- "Lệnh kiểm tra pepper nào đang được dùng (không lộ pepper)": plan chỉ có metric `core:1:metrics:pat:pepper_legacy_verified` + log info. Cần runbook ghi lệnh:
  - `docker exec vninvest-core-redis redis-cli -n 3 GET core:1:metrics:pat:pepper_legacy_verified` (count, không lộ giá trị).
  - Kiểm tra env có mặt (không in giá trị): `docker exec <container> sh -c 'test -n "$CORE_PAT_PEPPER_PREVIOUS" && echo PREVIOUS_SET || echo PREVIOUS_EMPTY'`.
  - Không in `$CORE_PAT_PEPPER`. ✓ nhưng phải ghi rõ "cấm echo pepper".
- Rehash-on-use là tùy chọn sau cửa sổ — plan ghi. ✓.
- AC9 hiện chỉ "runbook tự nêu lệnh (redis-cli, docker exec) - không chạy thật trong slice" — chưa có lệnh exact. Cần exact command + expected output + verify + rollback. → **O3** (blocking AC9 đo được).

### 2.5 Regression (Rủi ro #5)

**Hiện trạng plan:** AC8 list 8 test module (src roots) + baseline sha `1db7c4787`; baseline count CHƯA ĐO. Test matrix §8.

**Đánh giá:**
- Test files tồn tại: `identity_access/tests/test_pat_tenant_binding.py`, `test_personal_keys.py`, `test_dnse_credential.py`, `signal_intelligence/tests/test_websocket_consumer.py`, `service_ops/tests/test_soc_sse_ticket_c01.py`, `test_soc_overview_stream.py`, `test_soc_signals_stream.py`. ✓ (đã liệt kê).
- Nhưng **L-B02**: test nằm ở hai thư mục. `backend/tests/` có `test_ws_ticket.py`, `test_ws_ticket_machine_scope.py`, `test_whale_ws_events.py` — các test này chạm `resolve_ws_identity`/`resolve_user_from_ws_query` và sẽ bị ảnh hưởng bởi thay đổi MarketTickerConsumer/telemetry. Plan AC8 **không liệt kê** các file này. Cần thêm vào regression list (hoặc chạy toàn bộ `backend/tests/` liên quan). → reservation R4.
- New test file `src/identity_access/tests/test_ws_ticket_hardening.py` chưa tồn tại (chưa code) — OK cho plan.
- Baseline sha `1db7c4787` là commit docs closeout, không chứa code change mới; baseline test count nên đo trên commit đó (plan nói CHƯA ĐO). Acceptable nhưng nên ghi "baseline đo trên sha 1db7c4787 với DB Postgres thật trên VPS".
- AC9 runbook: hiện chỉ mô tả; cần exact commands. → O3.

### 2.6 Lessons checklist & tầng cache (Rủi ro #6)

**Hiện trạng plan §2:** L-002 `multi-agent.md:19`, L-M02 `:94`, L-005 `:55`, L-B01 `backend.md:6`, L-B02 `:20`, L-V01 `verification.md:10`, L-V04 `:73`, L-G02 `build-gates.md:19`, L-M08 `multi-agent-2.md:48`.

**Đánh giá:**
- Đã tự mở từng file:line — **đúng nội dung** (L-002 claim trước sửa; L-M02 branch strict; L-005 không tạo worktree khi hook chưa commit; L-B01 BE test cần Postgres; L-B02 test hai thư mục; L-V01 control case; L-V04 assert giá trị thật + dương tính; L-G02 không báo PASS cho chưa chạy; L-M08 đọc runbook VPS §12). ✓
- Thiếu lesson liên quan env-propagation? `multi-agent-2.md` hoặc `tooling-traps` có thể có bài học compose env. Plan không cite — nên bổ sung nếu có. (Chưa kiểm tra exhaustively; reservation.)
- Tầng cache: unit tests chạy với `TESTING=True` ⇒ `CACHES = LocMemCache` (settings.py:541-553), không phải Redis. Vì vậy AC6 replay/expired và AC1 metric test sẽ chạy trên LocMemCache. Plan AC1 command `manage.py test ...` dùng LocMemCache ⇒ key không có prefix `core:1:` (LocMemCache không có KEY_PREFIX) ⇒ test assert `cache.get('metrics:ws_auth:ws:method:token')` đúng. ✓ consistent.
- Nhưng AC6 `test_ticket_expired_rejected` cần cơ chế hết hạn trên LocMemCache. `issue_ws_ticket(..., timeout_s=0)` đã có precedent (`test_ws_ticket.py:... redeem_expired_none`). Plan nên ghi rõ dùng `timeout_s=0` hoặc cache manipulation, và lưu ý TTL granularity khác Redis (LocMemCache timeout giây). → reservation R4.
- TOCTOU concurrent replay: LocMemCache single-process không tái hiện; plan đã ghi CHƯA XÁC MINH. ✓ trung thực. Nhưng nếu muốn test trên Redis thật (VPS db 3) thì phải ghi rõ là integration test ngoài scope unit. Plan nên chốt: unit = LocMemCache (mock-tier), integration replay concurrency = CHƯA CHẠY (VPS), không tuyên bố pass. → reservation.

---

## 3. Điểm đúng cần giữ (coder không được làm lệch)

1. **Default `WS_ALLOW_QUERY_TOKEN_COMPAT=true` giai đoạn 1** — không đổi trong code slice này.
2. **Metric chỉ đếm auth thành công** (resolve trả user), method derive theo query parts; denied không incr (để gating có thể về 0).
3. **MarketTickerConsumer chuyển sang `resolve_ws_identity`** + record telemetry; giữ single redeem (legacy gọi bên trong).
4. **Dual-pepper: `_hash_pat_secret(raw, pepper=None)` + `verify_pat_secret` thử current rồi previous (constant-time)**; cả hai điểm verify (`resolve_from_raw_secret` và `_credential_for` cached) dùng helper.
5. **`_pat_peppers()` một nguồn đọc duy nhất** từ settings/env.
6. **Không ghi DB trong auth** (chỉ verify); rehash-on-use tùy chọn sau cửa sổ.
7. **Ticket contract không đổi** (`POST /core/v1/auth/ws-ticket/` + `?ticket=`).
8. **Fail-open metric** có log, không chặn auth.
9. **Không log token/ticket/pepper/hash** (AC7 scrub).
10. **`CORE_PAT_PEPPER` vẫn bắt buộc prod** (settings validation giữ nguyên).

---

## 4. Blocking items (O) — phải sửa plan trước B6

- **O1 — Env propagation không khả thi theo plan hiện tại.** §10 "Env thêm trong compose.staging.env + recreate" mâu thuẫn bài học L-M08 (đã ghi trong staging overlay). Phải chốt đường cấu hình thật: thêm mapping vào `docker-compose.staging.yml` overlay (và prod nếu muốn vĩnh viễn) cho `WS_ALLOW_QUERY_TOKEN_COMPAT` và `CORE_PAT_PEPPER_PREVIOUS`, kèm exact lines + verify `docker exec <container> sh -c '...'` (không in pepper) + rollback. Nếu không, flag không thể flip và rotation rớt PAT.
- **O2 — AC4 gating chưa đo được.** Định nghĩa lại: "0 token-auth thành công trong cửa sổ rolling 7 ngày (tương đương TTL counter) liên tục, với ≥N kết nối WS thành công trong cùng cửa sổ, sau khi widget ticket-only được xác minh, và chỉ Owner flip env sau khi ghi evidence." Bỏ OR "1 chu kỳ release được chốt" hoặc định nghĩa release cycle = 7 ngày. Ghi rõ metric semantics (auth thành công) và ai được quyền flip.
- **O3 — AC9 runbook thiếu lệnh exact và rolling-deploy risk.** Bổ sung exact commands + expected output + verify + rollback; ghi rõ recreate **tất cả** core service trong cùng lệnh compose up (không rolling từng service) trước khi mint PAT mới; cấm echo pepper.

## 5. Reservations (R) — đóng trong coder/evidence, không chặn plan

- **R1 — Metric semantics & denied.** Ghi rõ `record_ws_auth` chỉ gọi khi `user is not None`; denied (flag off / token sai / hết hạn) không incr. AC1 test asserts increment cho ticket/token thành công; AC3 flag off asserts không incr token. Thêm test denied không incr (optional).
- **R2 — MarketTickerConsumer migration.** Chuyển sang `resolve_ws_identity`, record telemetry; đảm bảo không double-redeem ticket (legacy gọi bên trong helper). AC2/AC3 asserts cả MarketTicker path.
- **R3 — Rollback compat semantics.** Ghi rõ: bật/tắt flag chỉ ảnh hưởng handshake mới; kết nối WS/SSE đang mở giữ nguyên; recreate cần thiết để env mới vào container (không hot-reload).
- **R4 — Regression scope & test tier.** Thêm `backend/tests/test_ws_ticket.py`, `test_ws_ticket_machine_scope.py`, `test_whale_ws_events.py` vào AC8 (L-B02). AC6 expired dùng `timeout_s=0` precedent; ghi rõ unit tier = LocMemCache, concurrency TOCTOU = CHƯA XÁC MINH (VPS Redis db 3) ngoài scope. Ghi baseline đo trên sha `1db7c4787` với Postgres thật (L-B01).
- **R5 — Pepper rollback safety.** Ghi rõ rollback pepper chỉ an toàn trước khi mint PAT mới bằng pepper mới; nếu đã mint thì phải giữ new as current hoặc re-issue PAT. Runbook thêm bước "không mint PAT mới trong cửa sổ rotation cho tới khi verify xong".
- **R6 — Identity block & baseline.** Plan §1 identity khớp slot; coordinator cập nhật ledger nếu dispatch slot thực tế khác. Baseline sha là docs commit — ghi rõ code baseline = merge commit ngay trước (không ảnh hưởng AC).

## 6. Kết luận cho coordinator

Plan `CREDENTIAL-HARDENING-0122` **chưa đủ điều kiện vào B5** cho tới khi đóng O1–O3 (đặc biệt O1 env propagation, vì nếu không thì flag/rotation không hoạt động trên staging). Sau khi đóng O1–O3, R1–R6 có thể đóng trong coder step/evidence mà không chặn plan. Không có REJECT kỹ thuật; không có citation sai material.

---
*Auditor: `opencode-go/beam-contributor#max` · B3 independent · không đọc verdict slot kia trước khi chốt.*
