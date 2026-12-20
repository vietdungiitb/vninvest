# Kế hoạch Slice S5b — CREDENTIAL-HARDENING-0122

> **Slice ID:** `CREDENTIAL-HARDENING-0122` · **Branch:** `feat/credential-hardening-0122` · **Claim:** `CREDENTIAL-HARDENING-0122` (CAS in-progress)
> **Repo:** `vninvest` (BE-only; widget là repo thứ hai, chỉ đọc)
> **Worktree:** `D:\Mujoco Projects\wt\credential-hardening-0122` · **HEAD:** `f683b00e9` (claim) · **Code baseline:** `1db7c4787`
> **Ngày lập:** 2026-12-20 (Sunday, ngoài phiên)
> **Mục tiêu:** bỏ dần `?token=` trên WS/SSE bằng telemetry có đo, flag `WS_ALLOW_QUERY_TOKEN_COMPAT`, dual-pepper cho PAT, và runbook rotation; widget chuyển sang ticket-only ở slice riêng.

---

## 1. Identity (bắt buộc)

```
planner: opencode-go/subq-savant-1.4-free#max
coder/worker: opencode/muse-ember-1.1-free (highest-variant: chốt tại dispatch)
auditor 1: opencode/subq-savant-1.4-free#max
auditor 2: opencode-go/beam-contributor#max
```

Phân vai theo Owner; `iceman` là model dự trữ, không dispatch mặc định. Độc lập auditor tính theo **model+provider slot** (Owner directive 2026-12-16): planner `opencode-go/subq` và auditor 1 `opencode/subq` là hai slot khác provider; auditor 2 `opencode-go/beam` khác family; hai auditor khác nhau và khác coder. Coordinator re-check identity từ system-reported trước khi dispatch B3/B8.

---

## 2. Lessons áp dụng (đúng file thật, đã verify)

- **L-002** (`docs/LESSONS/multi-agent.md:19`): khai claim TRƯỚC khi sửa dòng đầu tiên.
- **L-M02-multi-agent** (`docs/LESSONS/multi-agent.md:94`): branch/claim strict short-name.
- **L-005** (`docs/LESSONS/multi-agent.md:55`): không tạo worktree mới khi hook chưa commit thay đổi.
- **L-B01** (`docs/LESSONS/backend.md:6`): BE test cần Postgres thật.
- **L-B02** (`docs/LESSONS/backend.md:20`): test của một slice nằm hai thư mục.
- **L-V01** (`docs/LESSONS/verification.md:10`): mọi script đo có control case biết trước đáp án.
- **L-V04** (`docs/LESSONS/verification.md:73`): khẳng định fail-closed kèm test dương tính.
- **L-G02** (`docs/LESSONS/build-gates.md:19`): nhất quán nhãn `CHƯA XÁC MINH`/`CHƯA CHẠY`.
- **L-M08** (`docs/LESSONS/multi-agent-2.md:48`): đọc runbook VPS §12 trước thí nghiệm; dọn tài nguyên tạm.

---

## 3. Scope / Non-goals / Claim

**SCOPE (theo claim CAS `CREDENTIAL-HARDENING-0122`: `packages/core/backend/src/**` + docs):**

- `packages/core/backend/src/identity_access/ws_ticket.py` — gate `?token=` bằng flag, helper telemetry `auth_method`, giữ nguyên contract ticket.
- `packages/core/backend/src/identity_access/ws_auth_metrics.py` (MỚI) — đếm `core:1:metrics:ws_auth:*` bằng cache incr (pattern S0/S2).
- `packages/core/backend/src/identity_access/models.py` — `_hash_pat_secret` nhận pepper tham số; helper `verify_pat_secret`; `resolve_from_raw_secret` verify current + previous pepper.
- `packages/core/backend/src/identity_access/authentication.py` — cached-PAT path (`:97-106`) dùng cùng helper dual-pepper (điểm verify thứ hai, tự phát hiện khi đọc code).
- `packages/core/backend/src/identity_access/tests/test_ws_ticket_hardening.py` (MỚI) — telemetry, flag, replay/expiry, dual-pepper.
- `packages/core/backend/src/signal_intelligence/consumers.py` — dùng `resolve_ws_identity` thống nhất + record telemetry (không đổi hành vi).
- `packages/core/backend/src/signal_intelligence/views.py` — gate `?token=` ở SSE Alert Center (`:834-844`).
- `packages/core/backend/src/service_ops/views/signals_stream.py` — gate `:148-152`.
- `packages/core/backend/src/service_ops/views/overview_stream.py` — gate `:139-143`.
- `packages/core/backend/src/service_ops/views/dataops_stream.py` — gate `:102-106`.
- `packages/core/backend/src/vninvest_core/settings.py` — env `WS_ALLOW_QUERY_TOKEN_COMPAT`, `CORE_PAT_PEPPER_PREVIOUS`.
- Tests liên quan: `identity_access/tests/test_pat_tenant_binding.py`, `signal_intelligence/tests/test_websocket_consumer.py`, `service_ops/tests/test_soc_sse_ticket_c01.py` (mở rộng nếu cần).
- `docs/PLAN_CREDENTIAL_HARDENING_0122.md` (file này) + evidence `docs/evidence/credential-hardening-0122/`.

**Non-goals:**

- Không đổi DNSE credential/resolver (S5a đã xong).
- Không sửa `vnbroker`.
- Không đổi contract ticket hiện hữu: `POST /core/v1/auth/ws-ticket/` trả flat `{ticket, expiresIn}`; WS/SSE nhận `?ticket=`.
- Không sửa repo widget trong slice này (workstream riêng, widget repo).
- Không đặt mặc định tắt `?token=` trong slice này: mặc định flip chỉ sau khi có số đo (AC4).
- Không xoá `CORE_PAT_PEPPER` cũ khi chưa hết cửa sổ chuyển đổi.

**Claim CAS:** `origin/vnsc-claims:CREDENTIAL-HARDENING-0122.json` in-progress; `files` như trên; `denyExemptions: []`. Mọi file SCOPE nằm trong claim.

---

## 4. Baseline & đo lường (B1)

- Code baseline `1db7c4787`; HEAD claim `f683b00e9`.
- Test baseline S5b (VPS §12.3, DB tạm riêng): `identity_access.tests.test_pat_tenant_binding identity_access.tests.test_personal_keys identity_access.tests.test_dnse_credential signal_intelligence.tests.test_websocket_consumer service_ops.tests.test_soc_sse_ticket_c01 service_ops.tests.test_soc_overview_stream service_ops.tests.test_soc_signals_stream` => **CHƯA ĐO**; coder đo trước khi sửa, ghi exit code.
- Hiện trạng `?token=` (tự grep, đã xác nhận): `identity_access/ws_ticket.py:79-93`; `signal_intelligence/views.py:834-844`; `service_ops/views/signals_stream.py:148-152`; `service_ops/views/overview_stream.py:139-143`; `service_ops/views/dataops_stream.py:102-106`.
- Hiện trạng telemetry: `auth_method` mới chỉ là attribute in-memory (`signal_intelligence/consumers.py:139`), KHÔNG có metric/log; grep `core:1:metrics:ws_auth` = 0.
- Hiện trạng pepper: `CORE_PAT_PEPPER` đơn (`identity_access/models.py:41-44`, validate prod `vninvest_core/settings.py:86-91`); `CORE_PAT_PEPPER_PREVIOUS` chưa có (đo trên `compose.staging.env`: 0 dòng); `WS_ALLOW_QUERY_TOKEN_COMPAT` chưa có (0 dòng).
- Đường log chứa credential: nginx-proxy staging dùng `log_format vhost` có `"$request"` và `access_log ... vhost` (`nginx.conf` trong container `nginx-proxy`: `/etc/nginx/conf.d/default.conf:72-73,96+`) => `?token=`/`?ticket=` nằm trong access log. Daphne/gunicorn access log: **CHƯA XÁC MINH**.
- Lưu ý: `hash_with_pepper` (`vninvest_core/utils/encryption.py:263-267`) là dead code (0 caller, grep) - không phải pepper của PAT; ghi nhận, không dùng.
---

## 5. Hiện trạng đã tự xác minh (file:line)

| Thành phần | File:line | Hiện trạng |
|---|---|---|
| Cấp ticket | `identity_access/views_ws_ticket.py:26-55`; `identity_access/ws_ticket.py:23-40` | `POST /core/v1/auth/ws-ticket/` trả flat `{ticket, expiresIn}`; ticket random `secrets.token_urlsafe(32)` lưu cache |
| TTL | `ws_ticket.py:14-16` | human 60s, machine 30s |
| Redeem (single-use) | `ws_ticket.py:43-51` | `cache.get` rồi `cache.delete`; lần 2 trả None |
| Payload/scope | `ws_ticket.py:33-38` | `user_id`, `tenant_id`, `machine`, `service_account_id`; redeem không enforce tenant/route binding |
| Machine privilege strip | `ws_ticket.py:54-64` | strip staff/superuser tại redeem |
| WS resolver | `ws_ticket.py:78-93` (`?ticket=` ưu tiên, `?token=` fallback); `:96-108` `resolve_ws_identity` trả `auth_method` |
| WS consumers | `signal_intelligence/consumers.py:58-61` (MarketTicker, dùng legacy resolver); `:129-139` (Realtime, dùng identity + set `auth_method`); `:201-203` gate event ticket-only |
| Token compat SSE | `signal_intelligence/views.py:834-844`; `service_ops/views/signals_stream.py:148-152`; `overview_stream.py:139-143`; `dataops_stream.py:102-106` | Mỗi chỗ log `sse_token_query_deprecated` rồi giả `Authorization: Bearer <token>` |
| PAT pepper | `identity_access/models.py:41-44`; `:338-349` | HMAC-SHA256 1 pepper từ `CORE_PAT_PEPPER`; lookup theo `token_prefix` rồi so hash |
| PAT verify lần 2 | `identity_access/authentication.py:97-106` | Cached `request._pat_credential` được so lại hash trước khi tin - cũng dùng `_hash_pat_secret` nên phải dual-pepper |
| Pepper validation | `vninvest_core/settings.py:86-91` | Prod bắt buộc `CORE_PAT_PEPPER` |
| Widget alert stream | `vninvestcharts-widget/src/widget/adapters/alertStreamClient.ts:10,13,42-43` | `StreamCredential` hỗ trợ cả `ticket` và `token`; URL `?ticket=`/`?token=` |
| Widget ws-ticket | `.../VNInvestClient.ts:792-806`; `VNInvestDataAdapter.ts:64,103,445` | `fetchWsTicket()` POST bằng PAT header, fail-closed null; adapter `wsTicketEnabled` default true |
| Widget caller alert stream | grep toàn widget repo | Chỉ adapter + test; **CHƯA XÁC MINH** host nào truyền `kind:'token'` |
| Access log | nginx-proxy staging `/etc/nginx/conf.d/default.conf:72-73,96+` | `log_format vhost ... "$request" ...` + `access_log` => query string (token/ticket) vào log |

---

## 6. Quyết định thiết kế (chốt tại plan, auditor verify)

### 6.1 Telemetry `auth_method` (S5b #1)

- Module mới `identity_access/ws_auth_metrics.py`:
  `record_ws_auth(method: str, surface: str = 'ws')` -> `cache.incr` key `metrics:ws_auth:{surface}:method:{method}` sau `cache.add(key, 0, timeout=7*86400)`; final key `core:1:metrics:ws_auth:{surface}:method:{method}` nhờ `KEY_PREFIX='core'` + version 1 (`vninvest_core/settings.py:504-511`). `method` ∈ `ticket|token|denied`.
  - Fail-open có ghi log: cache lỗi -> `logger.warning` 1 lần/phút, auth không bị chặn (metric không được làm sập auth).
- Choke point: `resolve_ws_identity` (`ws_ticket.py:96-108`) gọi `record_ws_auth(method)`. `MarketTickerConsumer.connect` chuyển sang `resolve_ws_identity` (giữ user, thêm metric; `consumers.py:58-61`); `RealtimeConsumer` đã dùng sẵn (`:129-139`).
- Log: `logger.info('ws_auth method=%s surface=%s', method, surface)` - KHÔNG log token/ticket.
- SSE: 4 view giữ warning hiện hữu, KHÔNG thêm metric trong slice (giữ scope; AC1 chỉ tính WS).

### 6.2 Flag `WS_ALLOW_QUERY_TOKEN_COMPAT` (S5b #2)

- Nguồn đọc: **env -> settings** (một nguồn): `settings.py` `WS_ALLOW_QUERY_TOKEN_COMPAT = os.environ.get('WS_ALLOW_QUERY_TOKEN_COMPAT', 'true').lower() in ('1','true','yes','on')`; code đọc `getattr(settings,'WS_ALLOW_QUERY_TOKEN_COMPAT', True)` qua helper `ws_query_token_compat_enabled()` trong `ws_ticket.py`.
- Lý do env: flag hành vi auth toàn hệ thống (không per-tenant) và strategy rev2 ghi "env flag"; pattern hiện hữu `PROVIDER_ROUTING_V2_ENABLED`, các flag session.
- Áp tại 5 điểm: `ws_ticket.py:90-92` (token loop) + 4 SSE view. Khi tắt: token bị bỏ qua -> WS `close(code=4401)` (`consumers.py:62-65`), SSE `IsAuthenticated` trả 401/403 hiện hữu.
- Chính sách default theo giai đoạn: **giai đoạn 1 (slice này) default `true`** để không chặn client cũ, nhưng telemetry đếm. **Giai đoạn 2: chỉ flip default sang `false` sau khi AC4 đo được `token=0` trong ≥1 chu kỳ deploy** - flip bằng env, không sửa code; hiện **CHƯA CÓ SỐ ĐO** nên KHÔNG tuyên bố đủ điều kiện tắt.

### 6.3 Widget migrate ticket-only (S5b #3)

- Widget nằm ngoài repo này ⇒ **workstream riêng ở repo `vninvestcharts-widget`** (follow-up slice):
  - `src/widget/adapters/alertStreamClient.ts:10` bỏ `"token"` khỏi `StreamCredential`; `:42-43` bỏ nhánh token; test `__tests__/alertStreamClient.test.ts` cập nhật.
  - Host lấy ticket qua `VNInvestClient.fetchWsTicket()` (`VNInvestClient.ts:792-806`) như `VNInvestDataAdapter.ts:445`.
- BE slice này giữ nguyên interface: `POST /core/v1/auth/ws-ticket/` + `?ticket=`; AC8 ghi rõ widget contract không bị đổi.

### 6.4 Dual-pepper verification (S5b #4)

- Pepper hiện tại là pepper của **PAT hashing** (`identity_access/models.py:41-44`), KHÔNG phải của ticket (ticket là chuỗi random opaque trong cache - không ký pepper). Dual-pepper = verify PAT bằng cả pepper hiện tại và pepper luân phiên.
- Thêm env `CORE_PAT_PEPPER_PREVIOUS` (optional) -> settings. `_hash_pat_secret(raw, pepper=None)`; helper `verify_pat_secret(raw, stored_hash) -> bool` thử pepper hiện tại rồi pepper trước (constant-time).
- Hai điểm verify phải dùng helper: `CorePATCredential.resolve_from_raw_secret` (`models.py:338-349`) VÀ cached path `CorePATAuthentication._credential_for` (`authentication.py:97-106`). Khớp pepper trước => metric `core:1:metrics:pat:pepper_legacy_verified` + log info (không log pepper/hash/secret). Không khớp cả hai => None/fallback DB.
- `_pat_peppers()` đọc settings (`CORE_PAT_PEPPER`, `CORE_PAT_PEPPER_PREVIOUS`) với fallback env - một nguồn đọc duy nhất.
- Không ghi DB trong auth (chỉ verify); rehash-on-use là bước tùy chọn sau cửa sổ, ghi trong runbook.
- Trình tự rotate: (1) sinh pepper mới; (2) `CORE_PAT_PEPPER_PREVIOUS=<old>` + `CORE_PAT_PEPPER=<new>` trong `compose.staging.env`; (3) deploy/recreate; (4) verify: PAT cũ mint ticket được (metric legacy tăng), PAT mới mint ticket được; (5) chờ hết cửa sổ, xác nhận legacy ổn định 0; (6) bỏ `CORE_PAT_PEPPER_PREVIOUS`. Rollback: `CORE_PAT_PEPPER=<old>` + bỏ PREVIOUS + deploy.
- Runbook ghi trong evidence (AC9), gồm lệnh kiểm không rớt kết nối đang sống: kết nối WS đang mở không re-auth khi rotate; kiểm bằng cách mở kết nối mới (ticket mới) trước/sau và đọc metric, KHÔNG restart worker đang chạy giữa phiên nếu không cần.

### 6.5 Ticket lifecycle (S5b #5)

- Giữ hiện hữu: TTL 60s/30s, single-use, scope = 1 handshake, payload có `tenant_id` nhưng redeem không enforce tenant/route binding (ghi nhận), machine ticket strip quyền tại redeem.
- Replay tuần tự (dùng lại ticket) => từ chối (đã có do cache delete) - AC6 test.
- Concurrent replay: `cache.get` + `cache.delete` không atomic => TOCTOU, **CHƯA XÁC MINH**; follow-up GETDEL nếu cần, ngoài scope.
---

## 7. AC bắt buộc

- **AC1 Telemetry `auth_method` (2 ca, test):** đếm đúng `ticket` và `token`.
  Lệnh: `manage.py test identity_access.tests.test_ws_ticket_hardening.WsAuthMetricTests --noinput`.
  Test: `test_auth_method_token_counted` / `test_auth_method_ticket_counted` -> `cache.get('metrics:ws_auth:ws:method:token')` tăng 1, `...:ticket` tăng 1.
  B9 (sau deploy): `docker exec vninvest-core-redis redis-cli -n 3 --scan --pattern 'core:1:metrics:ws_auth:*'` + `GET` từng key. Hiện `CHƯA CHẠY` (chưa deploy).

- **AC2 Flag BẬT giữ hành vi cũ (dương tính, L-V04):**
  Test `test_query_token_allowed_when_compat_on`: `resolve_ws_identity('token=<PAT that>')` trả user + `auth_method='token'`; SSE `?token=` với flag ON => qua permission layer (200 hoặc stream iterator mở).
  Pass: token vẫn xác thực khi flag ON.

- **AC3 Flag TẮT => token bị từ chối, ticket vẫn chạy:**
  Test `test_query_token_rejected_when_compat_off`: `resolve_ws_identity('token=<PAT>')` => None (WS close 4401 ở consumer); SSE `?token=` => 401/403 đúng convention hiện hữu; `resolve_ws_identity('ticket=<ticket>')` vẫn trả user.
  Pass: token bị từ chối, ticket không bị ảnh hưởng.

- **AC4 Gating theo telemetry (chưa được flip):**
  Điều kiện: `core:1:metrics:ws_auth:ws:method:token` = 0 ổn định trong ≥1 chu kỳ deploy (≥7 ngày hoặc 1 chu kỳ release được chốt) VÀ widget đã ticket-only. Chưa đo => **KHÔNG đủ điều kiện tắt**; slice này KHÔNG đổi default.
  Lệnh đo (sau deploy): `docker exec vninvest-core-redis redis-cli -n 3 GET core:1:metrics:ws_auth:ws:method:token`.
  Hiện trạng: `CHƯA CHẠY` - chưa có số đo token nào; không tuyên bố đủ điều kiện.

- **AC5 Dual-pepper:**
  Test `test_legacy_pepper_still_verifies` (credential hash bằng pepper cũ, env current=new + previous=old => resolve được + metric legacy), `test_current_pepper_verifies`, `test_unknown_pepper_rejected` (hash bằng pepper lạ => None), `test_cached_credential_legacy_pepper` (`request._pat_credential` hash pepper cũ => `CorePATAuthentication` chấp nhận như `resolve_from_raw_secret`).
  Pass: cả hai pepper verify được trong cửa sổ; pepper lạ bị từ chối.

- **AC6 Ticket hết hạn / dùng lại bị từ chối:**
  Test `test_ticket_replay_rejected` (redeem 1 lần OK, lần 2 None), `test_ticket_expired_rejected` (TTL hết => None), `test_machine_ticket_strips_privileges` giữ.
  Pass: replay/expired => None.

- **AC7 Không rò secret:**
  Test caplog khi connect bằng token và ticket: không chứa giá trị token/ticket; metric key không chứa giá trị.
  Lệnh grep diff: `git diff --cached -- packages/core/backend/src | grep -F '<sample-secret-value>'` => rỗng (allowlist reviewed lines); unit test scrub là cổng chính.
  Pass: 0 leak.

- **AC8 Regression auth/WS/ticket:**
  `manage.py test identity_access.tests.test_pat_tenant_binding identity_access.tests.test_personal_keys identity_access.tests.test_dnse_credential signal_intelligence.tests.test_websocket_consumer service_ops.tests.test_soc_sse_ticket_c01 service_ops.tests.test_soc_overview_stream service_ops.tests.test_soc_signals_stream identity_access.tests.test_ws_ticket_hardening --noinput`
  Baseline sha `1db7c4787`; baseline count **CHƯA ĐO**. Widget contract: không đổi (`POST /core/v1/auth/ws-ticket/` + `?ticket=`); thay đổi widget thuộc slice repo widget.

- **AC9 Runbook rotation trong evidence:**
  `docs/evidence/credential-hardening-0122/pepper-rotation-runbook.md` với thứ tự deploy, lệnh verify, rollback. Test mức unit: AC5 cover logic current+previous; runbook tự nêu lệnh (`redis-cli`, `docker exec`) - không chạy thật trong slice.

---

## 8. Test matrix (B6)

- Unit: telemetry 2 ca; flag ON/OFF; dual-pepper (current/previous/unknown); replay/expiry; scrub.
- Integration: SSE view token ON/OFF (status code), WS consumer resolver (nếu hạ tầng channels test có sẵn).
- Regression: AC8 list.
- Widget: ngoài repo (follow-up) - ghi rõ.

---

## 9. Rủi ro & giảm thiểu

1. **Token còn trong access log** (nginx vhost `$request` - đã xác nhận) cho tới khi widget ticket-only: ticket single-use 60s giảm cửa sổ lộ; PAT dài hạn là rủi ro chính => chỉ tắt compat sau AC4 + widget xong.
2. **Rotate pepper sai thứ tự** => mọi PAT invalid: runbook bắt buộc set `PREVIOUS=old` TRƯỚC/CÙNG lúc đổi current; rollback 1 lệnh.
3. **Ticket TOCTOU** (concurrent replay): CHƯA XÁC MINH; follow-up GETDEL nếu cần.
4. **Telemetry lỗi cache**: fail-open có log, không chặn auth.
5. **Machine ticket 30s TTL** có thể hết hạn trên handshake chậm: hiện hữu, không đổi trong slice; ghi nhận.
6. **Widget host nào truyền token**: CHƯA XÁC MINH - widget follow-up phải grep callers trước khi bỏ union.
7. **Baseline test counts**: CHƯA ĐO - coder đo trước khi sửa.

---

## 10. Deploy & rollback

- Deploy: merge vào `dev` rồi `bash scripts/deploy-staging.sh` trên `/opt/vninvest` (runbook §12). Env thêm trong `compose.staging.env` + recreate service đọc biến (`core-api`, worker liên quan). Không sửa compose trong repo.
- Rollback: đặt `WS_ALLOW_QUERY_TOKEN_COMPAT=true` và khôi phục pepper cũ (`CORE_PAT_PEPPER=<old>`, bỏ PREVIOUS) + recreate; không cần revert code. Ticket vẫn chạy (không phụ thuộc flag).
- Không migration DB mới (trừ khi AC6 cần - không).

---

## 11. LIMIT

Tối đa **3 vòng** audit/fix cho mỗi bước. Lỗi hạ tầng (rate-limit/quota/model unavailable) không tính. Quá 3 vòng => blocker + partial state.

---

## 12. Commit

```
docs(plan): CREDENTIAL-HARDENING-0122 - S5b bo ?token=, dual-pepper, telemetry theo chu ky
```

Chỉ file `docs/PLAN_CREDENTIAL_HARDENING_0122.md`. Không push.

---

## 13. CHƯA XÁC MINH

1. **Số token hiện tại**: CHƯA ĐO (chưa có telemetry trước slice) => KHÔNG tuyên bố đủ điều kiện tắt `?token=`.
2. Concurrent ticket replay (TOCTOU `cache.get`+`cache.delete`).
3. Access log daphne/gunicorn; nginx đã xác nhận. 
4. Widget production caller của `createAlertStream` / ai truyền `kind:'token'`.
5. Baseline test count/exit của danh sách AC8 trên VPS.
6. Pepper rotation live: chưa diễn tập (chỉ unit-level dual verify + runbook).
7. Ticket binding theo tenant/route: hiện không enforce - giữ nguyên, ghi nhận.