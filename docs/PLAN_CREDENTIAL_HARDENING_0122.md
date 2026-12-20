# Kế hoạch Slice S5b — CREDENTIAL-HARDENING-0122 (revision B3 vòng 1)

> **Slice ID:** `CREDENTIAL-HARDENING-0122` · **Branch:** `feat/credential-hardening-0122` · **Claim:** `CREDENTIAL-HARDENING-0122` (CAS in-progress)
> **Repo:** `vninvest` (BE-only; widget + mobile là repo khác, chỉ đọc)
> **Worktree:** `D:\Mujoco Projects\wt\credential-hardening-0122` · **HEAD:** `f683b00e9` (claim) · **Code baseline:** `1db7c4787` (docs closeout; code tương đương merge `7c64f1cf1` ngay trước) · **Plan v0:** `2ab6dde9b`
> **Ngày lập:** 2026-12-20 (Sunday, ngoài phiên)
> **Mục tiêu:** bỏ dần `?token=` trên WS/SSE bằng telemetry có đo (rolling 7 ngày, mọi điểm), flag `WS_ALLOW_QUERY_TOKEN_COMPAT`, dual-pepper cho PAT có rehash-on-use, ticket consume nguyên tử, và runbook rotation; widget/mobile chuyển ticket-only ở slice riêng.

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
- **L-B02** (`docs/LESSONS/backend.md:20`): test của một slice nằm hai thư mục (src/.../tests và packages/core/backend/tests).
- **L-V01** (`docs/LESSONS/verification.md:10`): mọi script đo có control case biết trước đáp án.
- **L-V04** (`docs/LESSONS/verification.md:73`): khẳng định fail-closed kèm test dương tính.
- **L-G02** (`docs/LESSONS/build-gates.md:19`): nhất quán nhãn `CHƯA XÁC MINH`/`CHƯA CHẠY`.
- **L-M08** (`docs/LESSONS/multi-agent-2.md:48`): đọc runbook VPS §12 trước thí nghiệm; dọn tài nguyên tạm.

---

## 3. Scope / Non-goals / Claim

**SCOPE (theo claim CAS `CREDENTIAL-HARDENING-0122`: `packages/core/backend/src/**` + docs):**

- `packages/core/backend/src/identity_access/ws_ticket.py` — gate `?token=` bằng flag, helper telemetry `auth_method`, ticket consume nguyên tử GETDEL.
- `packages/core/backend/src/identity_access/ws_auth_metrics.py` (MỚI) — đếm `core:1:metrics:ws_auth:*` theo ngày bằng cache incr (pattern S0/S2).
- `packages/core/backend/src/identity_access/models.py` — `_hash_pat_secret(raw, pepper=None)`, `_pat_peppers()` (env-first, không bao giờ None), `verify_pat_secret`, rehash-on-use, `resolve_from_raw_secret`.
- `packages/core/backend/src/identity_access/authentication.py` — cached-PAT path (`:97-106`) dùng cùng helper dual-pepper.
- `packages/core/backend/src/identity_access/tests/test_ws_ticket_hardening.py` (MỚI).
- `packages/core/backend/src/signal_intelligence/consumers.py` — dùng `resolve_ws_identity` thống nhất + telemetry (không đổi hành vi).
- `packages/core/backend/src/signal_intelligence/views.py` — gate + telemetry `?token=` ở SSE Alert Center (`:834-844`).
- `packages/core/backend/src/service_ops/views/signals_stream.py`, `overview_stream.py`, `dataops_stream.py` — gate + telemetry 3 SSE SOC (`:148-152`, `:139-143`, `:102-106`).
- `packages/core/backend/src/vninvest_core/settings.py` — env `WS_ALLOW_QUERY_TOKEN_COMPAT`.
- Tests liên quan: `packages/core/backend/tests/test_ws_ticket.py`, `test_ws_ticket_machine_scope.py`, `test_whale_ws_events.py`; `signal_intelligence/tests/test_websocket_consumer.py`, `test_alert_center_stream.py`; `service_ops/tests/test_soc_sse_ticket_c01.py`, `test_soc_overview_stream.py`, `test_soc_signals_stream.py`; `identity_access/tests/test_pat_tenant_binding.py`, `test_personal_keys.py`, `test_dnse_credential.py`.
- `docs/PLAN_CREDENTIAL_HARDENING_0122.md` (file này) + evidence `docs/evidence/credential-hardening-0122/`.

**Non-goals:**

- Không đổi DNSE credential/resolver (S5a đã xong).
- Không sửa `vnbroker`.
- Không đổi contract ticket: `POST /core/v1/auth/ws-ticket/` trả flat `{ticket, expiresIn}`; WS/SSE nhận `?ticket=`.
- Không sửa repo widget/mobile trong slice này (workstream riêng).
- Không đặt mặc định tắt `?token=` trong slice này: flip chỉ sau AC4 + Owner.
- Không xoá `CORE_PAT_PEPPER` cũ khi chưa hết cửa sổ.
- Không sửa `vninvest_core/utils/encryption.py` (`hash_with_pepper` dead code, 0 caller — không liên quan PAT pepper).

**Claim CAS:** `origin/vnsc-claims:CREDENTIAL-HARDENING-0122.json` in-progress; `files` như trên; `denyExemptions: []`. Compose là deny-list → coordinator sở hữu (xem §6.2).

---

## 4. Baseline & đo lường (B1)

- Code baseline `1db7c4787` (docs closeout; code = merge `7c64f1cf1` ngay trước); HEAD claim `f683b00e9`.
- Baseline test S5b trên VPS §12.3, DB tạm riêng: danh sách AC8 => **CHƯA ĐO**; coder đo trước khi sửa và ghi exit code.
- Pin vnbroker không đổi trong slice này; không có requirement mới (GETDEL dùng redis-py hiện hữu `requirements.txt:9` `redis>=6.1.0,<7.0`; Redis 7 `docker-compose.yml:39`).
- Hiện trạng `?token=` (tự grep, đã xác nhận 5/5 điểm): `identity_access/ws_ticket.py:79-93`; `signal_intelligence/views.py:834-844`; `service_ops/views/signals_stream.py:148-152`; `overview_stream.py:139-143`; `dataops_stream.py:102-106`.
- Hiện trạng telemetry: `auth_method` chỉ là attribute in-memory (`signal_intelligence/consumers.py:139`); grep `core:1:metrics:ws_auth` = 0.
- Pepper: `CORE_PAT_PEPPER` đơn (`identity_access/models.py:41-44`; validate prod `vninvest_core/settings.py:86-91` nhưng KHÔNG lưu vào settings); `CORE_PAT_PEPPER_PREVIOUS` = 0 dòng, `WS_ALLOW_QUERY_TOKEN_COMPAT` = 0 dòng (đo `compose.staging.env` qua SSH 2026-12-20; repo `.example` = 0 dòng).
- Compose: `CORE_PAT_PEPPER` được map tường minh ở 5 service (`docker-compose.prod.yml:95,149,233,272,310`); 2 biến mới chưa map. `--env-file` chỉ interpolation (`scripts/deploy-staging.sh:14-17`).
- Cache: `CACHES` `vninvest_core/settings.py:522-529`, `KEY_PREFIX='core'` `:527`, version mặc định 1.
- Access log: nginx-proxy staging generate config trong named volume (`docker-compose.nginx-proxy.yml:47-55`), format `vhost` có `"$request"` + `access_log` (đọc container 2026-12-20: `/etc/nginx/conf.d/default.conf:72-73,96+`) => `?token=`/`?ticket=` vào access log. Daphne/gunicorn: **CHƯA XÁC MINH**.
- Mobile trong repo vẫn `?token=`: `packages/mobile/src/services/realtime.ts:19`.

---

## 5. Hiện trạng đã tự xác minh (file:line)

| Thành phần | File:line | Hiện trạng |
|---|---|---|
| Cấp ticket | `identity_access/views_ws_ticket.py:26-55`; `ws_ticket.py:23-40` | `POST /core/v1/auth/ws-ticket/` flat `{ticket, expiresIn}`; ticket random cache |
| TTL | `ws_ticket.py:14-16` | human 60s, machine 30s |
| Redeem (single-use) | `ws_ticket.py:43-51` | `cache.get` rồi `cache.delete` (không nguyên tử) |
| Payload/scope | `ws_ticket.py:33-38` | `user_id`, `tenant_id`, `machine`, `service_account_id`; redeem không enforce tenant/route |
| Machine strip | `ws_ticket.py:54-64` | strip staff/superuser tại redeem |
| WS resolver | `ws_ticket.py:78-93` (`?ticket=` ưu tiên, `?token=` fallback); `:96-108` `resolve_ws_identity` trả `auth_method` |
| WS consumers | `consumers.py:58-61` (MarketTicker, legacy resolver); `:129-139` (Realtime, identity + `auth_method`); `:201-203` event ticket-only |
| Token compat SSE | `signal_intelligence/views.py:834-844`; `signals_stream.py:148-152`; `overview_stream.py:139-143`; `dataops_stream.py:102-106` | log `sse_token_query_deprecated` rồi giả `Authorization: Bearer <token>` |
| PAT pepper | `models.py:41-44`; verify `:338-349`; verify lần 2 `authentication.py:97-106`; issue `:370-371`; field unique `:287` |
| PAT last used | `models.py:297`, cập nhật `:405-406` | `last_used_at` có sẵn — dùng cho tiêu chí gỡ PREVIOUS |
| Pepper validation | `settings.py:86-91` | Validate env rồi `del` — KHÔNG lưu settings |
| Widget alert stream | `vninvestcharts-widget/src/widget/adapters/alertStreamClient.ts:10,13,42-43` | `StreamCredential` cả `ticket`/`token` |
| Widget ws-ticket | `.../VNInvestClient.ts:792-806`; `VNInvestDataAdapter.ts:64,103,445` | `fetchWsTicket()` POST bằng PAT header; adapter ticket default |
| Widget caller alert stream | grep widget repo | Chỉ adapter + test; host ngoài **CHƯA XÁC MINH** |
| Mobile realtime | `packages/mobile/src/services/realtime.ts:19` | `?token=<accessToken>` |
---

## 6. Quyết định thiết kế (chốt tại plan, auditor verify)

### 6.1 Telemetry `auth_method` cho CẢ WS + 4 SSE (S5b #1, subq O2/O4)

- Module mới `identity_access/ws_auth_metrics.py`:
  `record_ws_auth(method: str, surface: str)` với `surface` ∈ `ws|sse`, `method` ∈ `ticket|token`; chỉ gọi khi auth **THÀNH CÔNG** (user resolve xong).
  Key theo NGÀY: `metrics:ws_auth:{surface}:method:{method}:{YYYYMMDD}` (physical `core:1:...` nhờ `KEY_PREFIX='core'` + version 1, `settings.py:522-529`), `cache.add(key, 0, timeout=14*86400)` rồi `cache.incr` (pattern `market_data/provider_metrics.py:60-67`). TTL 14 ngày ≥ 2× cửa sổ 7 ngày để ngày cuối không bị reset mất.
  Denied TÁCH RIÊNG, không trộn method: `metrics:ws_auth:{surface}:denied:{reason}:{YYYYMMDD}` (`reason` ∈ `flag_disabled|invalid_token|expired`), cùng TTL.
  Fail-open có log throttle: cache lỗi => `logger.warning` 1 lần/phút, auth không bị chặn.
- Điểm gọi (5): `resolve_ws_identity` (`ws_ticket.py:96-108`, surface `ws`; `MarketTickerConsumer` chuyển sang dùng hàm này - giữ single redeem) + 4 SSE view ngay sau khi xác thực ticket/token thành công (`surface='sse'`).
- Log: `logger.info('ws_auth method=%s surface=%s', method, surface)` — KHÔNG log token/ticket.
- Đọc 7 ngày (runbook/B9):
  `for d in $(date -d '-6 days' +%Y%m%d) ...; do docker exec vninvest-core-redis redis-cli -n 3 GET core:1:metrics:ws_auth:ws:method:token:$d; done`
  (hoặc lệnh gộp trong runbook). Nil = chưa có dữ liệu ngày đó, KHÁC 0.

### 6.2 Flag `WS_ALLOW_QUERY_TOKEN_COMPAT` + cơ chế env tới container (S5b #2, subq O1/beam O1)

- **Quyết định: (a) coordinator sửa compose passthrough trong commit riêng ở B9**, KHÔNG dùng DB runtime config. Lý do:
  1. `CORE_PAT_PEPPER_PREVIOUS` là secret-adjacent (pepper) — không đưa vào DB/`extra` JSON.
  2. Flag là hành vi auth toàn hệ thống, đọc lúc handshake; thêm phụ thuộc DB runtime config chỉ tăng rủi ro.
  3. Strategy rev2 ghi rõ "env flag `WS_ALLOW_QUERY_TOKEN_COMPAT`"; pattern `PROVIDER_ROUTING_V2_ENABLED` nằm ở `market_data/provider_routing.py:37-48` (env trực tiếp, không settings) là tiền lệ.
  4. DB runtime config kiểu S3 (`VnbrokerRuntimeConfig.extra`) là provider-scoped, không phải auth secret.
- **Mapping cần thiết (coordinator commit riêng, deny-list):**
  - `CORE_PAT_PEPPER_PREVIOUS` → cùng 5 service đang nhận `CORE_PAT_PEPPER` (`docker-compose.prod.yml:95,149,233,272,310`).
  - `WS_ALLOW_QUERY_TOKEN_COMPAT` → service `core-api` (nơi daphne ASGI + gunicorn chạy consumers/SSE). Nếu coder chứng minh worker khác đọc thì bổ sung đúng service đó.
- Worker code chỉ đọc env với default an toàn: `settings.py` `WS_ALLOW_QUERY_TOKEN_COMPAT = os.environ.get('WS_ALLOW_QUERY_TOKEN_COMPAT', 'true').lower() in ('1','true','yes','on')`; helper `ws_query_token_compat_enabled()` đọc `getattr(settings, ..., True)`.
- Verify B9 (không in giá trị pepper):
  `docker compose config | grep -n "CORE_PAT_PEPPER_PREVIOUS\|WS_ALLOW_QUERY_TOKEN_COMPAT"`
  `docker exec vninvest-core-api sh -c 'test -n "$CORE_PAT_PEPPER_PREVIOUS" && echo PREVIOUS_SET || echo PREVIOUS_EMPTY'`
  `docker exec vninvest-core-api sh -c 'echo WS_COMPAT=${WS_ALLOW_QUERY_TOKEN_COMPAT:-UNSET}'`
  CẤM `echo $CORE_PAT_PEPPER`/`env` in giá trị pepper.
- Áp dụng flag tại 5 điểm (§4). Khi tắt: token bị bỏ qua → WS `close(code=4401)` (`consumers.py:62-65`), SSE 401/403 theo `IsAuthenticated` hiện hữu.
- Chính sách default: giai đoạn 1 `true` (không chặn client cũ); chỉ flip `false` sau AC4 + widget/mobile xong, bởi Owner/coordinator, ghi evidence.

### 6.3 Widget + mobile migrate ticket-only (S5b #3, subq O2)

- Widget/mobile ngoài repo này ⇒ **workstream riêng** (follow-up slice ở repo tương ứng):
  - Widget: `alertStreamClient.ts:10` bỏ `"token"` khỏi `StreamCredential`; `:42-43` bỏ nhánh token; test `__tests__/alertStreamClient.test.ts`; host lấy ticket qua `VNInvestClient.fetchWsTicket()` (`VNInvestClient.ts:792-806`).
  - Mobile: `packages/mobile/src/services/realtime.ts:19` chuyển `?token=` sang `?ticket=` (fetch ws-ticket trước khi mở WS).
- BE slice này giữ nguyên interface: `POST /core/v1/auth/ws-ticket/` + `?ticket=`; AC8 ghi rõ contract.

### 6.4 Dual-pepper + rotation (S5b #4, subq O6, beam O3/R5)

- Pepper là pepper của **PAT hashing** (`models.py:41-44`), KHÔNG phải ticket (ticket opaque random trong cache).
- `_pat_peppers() -> list[str]` đọc **env trực tiếp trước**, settings fallback, KHÔNG BAO GIỜ None/rỗng:
  `cur = os.environ.get('CORE_PAT_PEPPER') or getattr(settings,'CORE_PAT_PEPPER',None) or 'dev-pat-pepper-replace-in-production'`; `prev = os.environ.get('CORE_PAT_PEPPER_PREVIOUS')` (nếu khác cur thì thêm). Lý do env-first: `settings.py:86-91` validate rồi `del`, không lưu.
- `_hash_pat_secret(raw, pepper=None)`; `verify_pat_secret(raw, stored) -> bool` thử current rồi previous (constant-time). Hai điểm verify dùng helper: `resolve_from_raw_secret` (`models.py:338-349`) và cached path `authentication.py:97-106`.
- **Rehash-on-use TRONG cửa sổ** (không phải "tuỳ chọn sau"): verify bằng previous => cập nhật `token_secret_hash` sang current (`update_fields`), log info + metric `core:1:metrics:pat:pepper_legacy_verified` (không log pepper/hash/secret).
- Thứ tự rotate bắt buộc (runbook AC9):
  1. Deploy code dual-verify (env chưa đổi) → verify mọi core container chạy code mới (`_pat_peppers()` trả 1 phần tử).
  2. Coordinator commit compose passthrough 2 biến → deploy.
  3. Ghi `CORE_PAT_PEPPER_PREVIOUS=<old>`, `CORE_PAT_PEPPER=<new>` → `docker compose up -d` **TẤT CẢ** core service cùng lệnh (không rolling lẻ).
  4. Verify env có mặt trong từng container (lệnh §6.2), KHÔNG mint PAT mới trước bước này.
  5. Verify: PAT cũ mint ticket OK (legacy metric tăng); PAT mới mint ticket OK. Không echo pepper.
  6. Chờ cửa sổ: rehash-on-use migrate các PAT được dùng (`last_used_at` cập nhật).
  7. Trước khi gỡ PREVIOUS: đếm PAT active chưa từng dùng từ mốc rotate:
     `CorePATCredential.objects.filter(status='active', expires_at__gt=now).exclude(last_used_at__gte=rotation_start).count()`
     → phải `0`, hoặc Owner chấp nhận mất các PAT dormant (ghi evidence). "Legacy metric 0" KHÔNG đủ vì PAT dormant không tăng metric.
  8. Gỡ `CORE_PAT_PEPPER_PREVIOUS` → deploy → verify.
- **Mixed-version risk**: worker cũ chỉ verify pepper cũ sẽ reject PAT mint bằng pepper mới → vì vậy bước 1 TRƯỚC, bước 3 dùng một lệnh compose up chung, không mint PAT mới tới sau bước 4.
- **Rollback pepper**: khôi phục `CORE_PAT_PEPPER=<old>` + bỏ PREVIOUS + recreate. Chỉ an toàn **trước khi** mint PAT mới bằng pepper mới; nếu đã mint thì giữ new as current hoặc re-issue PAT. Ghi rõ trong runbook.

### 6.5 Ticket consume nguyên tử bằng GETDEL (S5b #5, subq O5)

- Sửa `redeem_ws_ticket` (`ws_ticket.py:43-51`):
  - Lấy physical key bằng `cache.make_key(_cache_key(ticket))` (Django public API của cache key).
  - Dùng client Redis bên dưới: `client = cache._cache.get_client()` (Django RedisCache) → `client.getdel(key)` (Redis ≥6.2, redis-py ≥4; stack hiện tại Redis 7 + redis-py 6.4 đủ).
  - Fallback `cache.get`+`cache.delete` CHỈ khi client không có GETDEL (vd LocMemCache trong unit test) kèm `logger.warning` một lần.
  - `shortcut:` comment ghi việc dựa vào internal `_cache.get_client()` của Django; upgrade khi Django đổi API hoặc khi có helper chính thức.
  - Đo trên staging container 2026-12-20 (read-only): cache._cache = RedisCacheClient, get_client() -> Redis, hasattr(client,'getdel')=True, cache.make_key('ws_ticket:x') = 'core:1:ws_ticket:x'.
- Test: `test_redeem_getdel_atomic` (fake client có GETDEL), `test_concurrent_redeem_only_one_wins` (2 luồng cùng ticket → đúng 1 nhận payload), `test_redeem_fallback_warns_without_getdel`.
  Tầng unit dùng LocMemCache/fake; concurrency trên Redis thật là integration VPS = **CHƯA CHẠY** nếu chưa chạy.
- Ticket lifecycle khác giữ nguyên: TTL 60s/30s, single-use, scope 1 handshake, machine strip; tenant/route binding không enforce (ghi nhận).
---

## 7. AC bắt buộc

- **AC1 Telemetry `auth_method` cho WS + SSE (test):**
  `manage.py test identity_access.tests.test_ws_ticket_hardening.WsAuthMetricTests --noinput` gồm `test_auth_method_token_counted_ws`, `test_auth_method_ticket_counted_ws`, `test_auth_method_token_counted_sse`, `test_auth_method_ticket_counted_sse`, `test_denied_does_not_increment_method`.
  B9: `docker exec vninvest-core-redis redis-cli -n 3 --scan --pattern 'core:1:metrics:ws_auth:*'` + GET. Hiện `CHƯA CHẠY` (chưa deploy).

- **AC2 Flag BẬT giữ hành vi cũ (dương tính, L-V04):**
  `test_query_token_allowed_when_compat_on` (WS resolver trả user + `auth_method='token'`), `test_sse_query_token_allowed_when_compat_on` (SSE qua permission layer).
  Pass: token vẫn xác thực khi flag ON; metric token tăng.

- **AC3 Flag TẮT => token bị từ chối, ticket vẫn chạy:**
  `test_query_token_rejected_when_compat_off` (WS resolver None ⇒ consumer `close(4401)`), `test_sse_query_token_rejected_when_compat_off` (401/403 đúng hiện hữu), `test_ticket_still_works_when_compat_off`.
  Pass: token bị từ chối, token metric KHÔNG tăng; ticket không ảnh hưởng.

- **AC4 Gating theo telemetry - rolling 7 ngày, 5 điểm (chưa được flip):**
  Định nghĩa đo được:
  - Mỗi ngày `d` là "hợp lệ" cho surface `s` khi tổng auth THÀNH CÔNG (`ticket+token`) của `s` trong `d` >= `DNSE_WS_AUTH_DAILY_MIN_SUCCESS` (đề xuất 10; chốt sau lần đo đầu tiên — CHƯA XÁC MINH).
  - Cửa sổ "kết luận được" khi 7 ngày liên tiếp đều hợp lệ cho cả `ws` và `sse`, VÀ tổng `method:token` của cả 7 ngày = 0 cho cả hai surface.
  - Chỉ đếm auth THÀNH CÔNG; denied không tính (xem §6.1).
  Lệnh: đọc từng ngày `docker exec vninvest-core-redis redis-cli -n 3 GET core:1:metrics:ws_auth:{ws|sse}:method:{ticket|token}:$YYYYMMDD` và cộng 7 ngày.
  Hiện trạng: `CHƯA CHẠY` — chưa có số đo nào; KHÔNG tuyên bố đủ điều kiện tắt. Người flip: Owner/coordinator sau evidence.

- **AC5 Dual-pepper:**
  `test_current_pepper_verifies`, `test_legacy_pepper_still_verifies` (env current=new + previous=old => resolve được + metric legacy), `test_unknown_pepper_rejected`, `test_cached_credential_legacy_pepper` (`authentication.py:97-106`), `test_rehash_on_use_updates_hash` (verify previous => `token_secret_hash` đổi sang hash current).
  Pass: cả hai pepper verify; pepper lạ None; rehash đúng.

- **AC6 Ticket hết hạn / dùng lại bị từ chối:**
  `test_ticket_replay_rejected` (redeem 1 lần OK, lần 2 None), `test_ticket_expired_rejected` (`issue_ws_ticket(timeout_s=0)` theo precedent), `test_concurrent_redeem_only_one_wins` (GETDEL fake, 2 luồng), `test_machine_ticket_strips_staff_on_resolve` (tên đúng của test hiện hữu).
  Pass: replay/expired None; concurrent đúng 1 thắng.

- **AC7 Không rò secret:**
  caplog khi connect bằng token và ticket: không chứa giá trị token/ticket/pepper/hash; metric key không chứa giá trị.
  `git diff --cached -- packages/core/backend/src | grep -F '<sample-secret-value>'` => rỗng (allowlist reviewed lines).
  Pass: 0 leak.

- **AC8 Regression auth/WS/ticket (hai thư mục, L-B02):**
  `manage.py test identity_access.tests.test_pat_tenant_binding identity_access.tests.test_personal_keys identity_access.tests.test_dnse_credential identity_access.tests.test_ws_ticket_hardening signal_intelligence.tests.test_websocket_consumer signal_intelligence.tests.test_alert_center_stream service_ops.tests.test_soc_sse_ticket_c01 service_ops.tests.test_soc_overview_stream service_ops.tests.test_soc_signals_stream tests.test_ws_ticket tests.test_ws_ticket_machine_scope tests.test_whale_ws_events --noinput`
  Baseline sha `1db7c4787` (code = merge `7c64f1cf1`); baseline count **CHƯA ĐO**. Widget/mobile contract: không đổi trong slice này; thay đổi widget/mobile thuộc repo tương ứng.

- **AC9 Runbook rotation (evidence, lệnh exact):**
  `docs/evidence/credential-hardening-0122/pepper-rotation-runbook.md` chứa đúng thứ tự §6.4 với lệnh exact:
  - verify code mới: `docker exec vninvest-core-api python -c "from identity_access.models import _pat_peppers; print(len(_pat_peppers()))"` (1 trước rotate, 2 sau khi thêm PREVIOUS).
  - verify env (không in pepper): như §6.2.
  - mint ticket giữ kín ticket:
    `curl -s -X POST -H "Authorization: Bearer <PAT_OLD>" http://127.0.0.1:8080/core/v1/auth/ws-ticket/ | python -c "import json,sys; d=json.load(sys.stdin); print('ticket_len', len(d.get('ticket') or ''))"`
  - legacy metric: `docker exec vninvest-core-redis redis-cli -n 3 GET core:1:metrics:pat:pepper_legacy_verified`.
  - dormant PAT check trước khi gỡ PREVIOUS:
- `docker exec vninvest-core-api python /app/src/manage.py shell -c "from identity_access.models import CorePATCredential; from django.utils import timezone; from datetime import datetime, timezone as dt_tz; print(CorePATCredential.objects.filter(status='active', expires_at__gt=timezone.now()).exclude(last_used_at__gte=datetime(2026,12,20,tzinfo=dt_tz.utc)).count())"`
  - rollback: restore env + recreate; ghi rõ giới hạn rollback (§6.4).
  Test mức unit: AC5 cover logic; runbook tự nêu lệnh (không chạy thật trong slice).

---

## 8. Test matrix (B6)

- Unit: telemetry 4 ca + denied; flag ON/OFF (WS + SSE); dual-pepper (current/previous/unknown/cached/rehash); ticket replay/expired/GETDEL concurrent (fake); scrub.
- Integration (VPS, Redis thật): concurrency GETDEL + metric key thật — **CHƯA CHẠY** nếu không chạy.
- Regression: AC8 list.
- Widget/mobile: ngoài repo (follow-up).

---

## 9. Rủi ro & giảm thiểu

1. **Token còn trong access log** (nginx đã xác nhận) tới khi widget/mobile ticket-only: ticket single-use 60s giảm cửa sổ lộ; PAT dài hạn là rủi ro chính => chỉ tắt compat sau AC4 + widget/mobile xong.
2. **Env không tới container** => flag/rotation vô hiệu: coordinator commit passthrough + verify `docker exec ... env` trước B9 (không dựa unit test).
3. **Rotate pepper sai thứ tự** => mọi PAT invalid: bắt buộc deploy code dual-verify trước, set PREVIOUS cùng lúc, không mint PAT mới tới khi verify, rollback 1 lệnh.
4. **Mixed-version rolling deploy**: worker cũ reject PAT pepper mới => `docker compose up -d` tất cả service cùng lúc ở bước đổi pepper; không rolling lẻ.
5. **PAT dormant** không tăng legacy metric nhưng vẫn hash pepper cũ => tiêu chí dormant-count trước khi gỡ PREVIOUS (§6.4 bước 7).
6. **GETDEL dựa internal Django cache** `_cache.get_client()` => `shortcut:` comment + test fallback.
7. **Telemetry lỗi cache**: fail-open có log, không chặn auth.
8. **Machine ticket 30s TTL** hết hạn trên handshake chậm: hiện hữu, không đổi; ghi nhận.
9. **Widget/mobile host nào truyền token**: CHƯA XÁC MINH - follow-up grep callers trước khi bỏ union.
10. **Baseline test counts**: CHƯA ĐO - coder đo trước khi sửa.

---

## 10. Deploy & rollback

- Deploy: merge `dev` rồi `bash scripts/deploy-staging.sh` trên `/opt/vninvest` (runbook §12). Env thêm qua coordinator commit compose + `compose.staging.env` + recreate service đọc biến.
- Rollback compat: `WS_ALLOW_QUERY_TOKEN_COMPAT=true` + recreate; chỉ ảnh hưởng handshake MỚI, kết nối đang mở giữ nguyên; không cần revert code.
- Rollback pepper: `CORE_PAT_PEPPER=<old>`, bỏ PREVIOUS, recreate; chỉ an toàn trước khi mint PAT mới bằng pepper mới (nếu đã mint: giữ new as current hoặc re-issue).
- Không migration DB mới.

---

## 11. LIMIT

Tối đa **3 vòng** audit/fix cho mỗi bước. Lỗi hạ tầng không tính. Quá 3 vòng => blocker + partial state.

---

## 12. Commit

```
docs(plan): CREDENTIAL-HARDENING-0122 revision B3 vong 1 - env toi container qua compose coordinator, AC4 rolling 7 ngay moi diem, GETDEL nguyen tu
```

Chỉ file `docs/PLAN_CREDENTIAL_HARDENING_0122.md`. Không push.

---

## 13. CHƯA XÁC MINH

1. **Số token hiện tại**: CHƯA ĐO (chưa có telemetry trước slice) => KHÔNG tuyên bố đủ điều kiện tắt `?token=`.
2. Ngưỡng tối thiểu/ngày `DNSE_WS_AUTH_DAILY_MIN_SUCCESS`: đề xuất 10, chưa có số đo đầu tiên để chốt.
3. GETDEL concurrency trên Redis thật: unit fake đã thiết kế, integration VPS `CHƯA CHẠY`.
4. Access log daphne/gunicorn; nginx đã xác nhận. Sentry request URL/query scrub `CHƯA XÁC MINH`.
5. Widget/mobile production caller (`createAlertStream`, ai truyền `kind:'token'`, mobile `realtime.ts:19`).
6. Baseline test count/exit của danh sách AC8 trên VPS.
7. Pepper rotation live: chưa diễn tập (chỉ unit dual verify + runbook).
8. WS token path không strip quyền machine (`ws_ticket.py:67-75` trả `tenant.owner_user`, trong khi ticket path strip `:87`): ghi chú của subq-oc, KHÔNG sửa trong slice này; khuyến nghị follow-up.
9. Ticket binding theo tenant/route: hiện không enforce - giữ nguyên.
