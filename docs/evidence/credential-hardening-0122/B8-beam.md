# B8 verdict — CREDENTIAL-HARDENING-0122 (S5b) — auditor slot `opencode-go/beam-contributor#max`

> Slice: `CREDENTIAL-HARDENING-0122` · Branch `feat/credential-hardening-0122` · Worktree `D:\Mujoco Projects\wt\credential-hardening-0122`
> Code reviewed: feat commit `fb56f7bdb` (base plan @d71b846c7, B4 `80770333b`).
> Plan: `docs/PLAN_CREDENTIAL_HARDENING_0122.md` @d71b846c7 · Gates: `docs/evidence/credential-hardening-0122/gates.md` · Runbook: `docs/evidence/credential-hardening-0122/pepper-rotation-runbook.md`.
> B3 final của auditor này: `docs/evidence/credential-hardening-0122/B3-beam-final.md` @c36222ab0 (PASS).
> Auditor: `opencode-go/beam-contributor#max` (Tier-E). Coordinator: `opencode-go/muse-ember-1.1-free`. Planner: `opencode-go/subq-savant-1.4-free#max`. Coder: `opencode-go/iceman-contributor-free` (none-available). Auditor1: `opencode/subq-savant-1.4-free#max`.
> Quy ước: không đọc verdict B8 slot kia trước khi chốt. Không đọc tiếng Việt qua console shell.

## Verdict B8

**PASS.** Code implementation khớp plan/B4, mutation được khoá bằng test, không có blocker/major phần code. Các mục CHƯA CHẠY là integration/VPS-only đã được ghi rõ và không phải blocker cho merge theo B4.

---

## 1. Số liệu tự chạy / kiểm chứng

- Môi trường local: Python 3.13 + Django 6.0.8 (repo pin Django 5.2) + không có Postgres/Redis local. `manage.py check` **PASS** (`System check identified no issues (0 silenced).`, exit 0).
- Targeted 25 test + regression AC8 **CHƯA CHẠY local** vì migration `9000_auth_user_email_ci_unique.py` dùng `array_agg` (Postgres-only) và không có Postgres/Redis local. Số liệu VPS từ gates.md: RED 25 tests (15 fail + 4 error) fail-before đúng kỳ vọng; GREEN 25/25 OK (0.734s); AC8 regression 153/153 OK (5.201s); baseline subset 109/109 OK.
- Secret leak static check: diff chỉ chứa giá trị dummy test (`vni_free_not_a_real_pat_value`, `vni_free_verify-unit-secret-value`), không chứa pepper/token thật. Lệnh verify trong runbook/gates dùng `config --quiet`, `grep -c`, `printenv` SET/UNSET + độ dài, không echo giá trị pepper.
- Port context: host ingress `STAGING_HTTP_PORT` fallback 8080 (`docker-compose.staging.yml:161`), container internal `CORE_API_PORT` fallback 8100 (`docker-compose.prod.yml:86`, `entrypoint.sh:38-40`). Runbook tách bạch host/container và truyền PAT qua stdin, không `docker exec -e PAT=...`.

---

## 2. Dual-pepper (2 điểm verify)

Code đối chiếu:
- `identity_access/models.py`: `_pat_peppers()` env-first, không None; `_hash_pat_secret(raw, pepper=None)`; `verify_pat_secret(raw, stored)` trả `'current'|'previous'|None` (constant-time); `resolve_from_raw_secret` verify qua `verify_pat_secret`, rehash CHỈ khi `'previous'` qua `_rehash_on_use`, fail-open + log + metric; `issue_for_service_account` hash bằng current pepper (implicit `_hash_pat_secret(raw)`).
- `identity_access/authentication.py`: cached path dùng `verify_pat_secret(...) is not None` (chấp nhận cả current/previous), KHÔNG rehash (DB path kế tiếp migrate).

Mutation kiểm tra bằng test:
- `test_cached_credential_legacy_pepper` (test file :216-232): cached credential hash pepper cũ ⇒ authenticate OK; assert `resolve_from_raw_secret` không được gọi; assert hash trong DB vẫn là hash OLD_PEPPER (cached không rehash). ✓
- `test_rehash_on_use_updates_hash` (:233-241): verify previous ⇒ `token_secret_hash` đổi sang hash current + `last_used_at` stamp. ✓
- `test_rehash_failopen_on_update_error` (:242-251): save raise ⇒ vẫn trả credential; hash không đổi. ✓
- `test_current_pepper_verifies`, `test_legacy_pepper_still_verifies`, `test_unknown_pepper_rejected`: cả 3 trường hợp current/previous/unknown. ✓

Kết luận mutation: cached path rehash theo previous bị test khoá (không rehash) — đạt yêu cầu.

---

## 3. GETDEL end-to-end trên Redis thật

- Fake GETDEL in-process: test file :306-358 pass (gates GREEN 25/25): `test_redeem_getdel_atomic` (fake client trả `RedisSerializer.dumps` raw bytes → decode `_serializer.loads`, payload dict đúng, store rỗng), `test_concurrent_redeem_only_one_wins` (2 luồng, đúng 1 thắng), `test_redeem_fallback_warns_without_getdel` (fallback + warn một lần).
- Cross-process trên Redis thật của VPS: **CHƯA CHẠY** (gates ghi rõ). Code path dùng `cache._cache.get_client()` + `getdel(cache.make_key(key))` + `_serializer.loads(raw)`, fallback `AttributeError`/không có getdel. Lệnh B9 có thể chạy bổ sung nếu cần, nhưng không phải blocker theo B4 (integration Redis thật ghi CHƯA CHẠY là chấp nhận).

---

## 4. Flag compat & telemetry 5 điểm

Code wiring:
- `ws_ticket.ws_query_token_compat_enabled()` đọc `settings.WS_ALLOW_QUERY_TOKEN_COMPAT` (default True) mỗi lần gọi; `resolve_user_from_ws_query` trả None khi flag off và có token.
- 4 SSE view (`signal_intelligence/views.py`, `service_ops/views/{signals,overview,dataops}_stream.py`): gate token branch bằng flag; telemetry `record_ws_auth('ticket'|'token', 'sse')` chỉ sau `super().initial()` thành công; denied không gọi record.
- `MarketTickerConsumer` chuyển sang `resolve_ws_identity` (WS) → telemetry WS.
- Test: `QueryTokenFlagTests` + `WsAuthMetricTests` pass (gates 25/25): token allowed/rejected, ticket vẫn chạy, denied không tăng counter, fail-open cache error.
- Flag default true giai đoạn 1; không flip mặc định. ✓

---

## 5. Rò secret

- Diff static check: không có pepper/token thật; chỉ dummy test values.
- Lệnh verify trong runbook/gates: `config --quiet`, `grep -c`, `printenv` SET/UNSET + độ dài, so sánh inequality không in giá trị; cấm `docker compose config | grep <pepper>`, `echo $CORE_PAT_PEPPER`, `env/printenv` không mask (runbook §"Lưu ý an toàn").
- Port context đúng: host `STAGING_HTTP_PORT` fallback 8080, container `CORE_API_PORT` fallback 8100; PAT qua stdin trong container. ✓

---

## 6. Dormant count / runbook

- Mẫu query dormant trong runbook (AC9 bước 7) khớp B4 ràng buộc: `status__in=['active','rotating']`, `Q(expires_at__isnull=True)|Q(expires_at__gt=now)`, `created_at__lt=rs`, `Q(last_used_at__isnull=True)|Q(last_used_at__lt=rs)`; `ROTATION_START` truyền qua `docker exec -e`; parse timezone-aware (`ZoneInfo('Asia/Ho_Chi_Minh')`, fallback naive → ICT).
- Read-only đếm PAT dormant hiện tại trên staging: **CHƯA CHẠY** (không SSH/run trong phiên này; lệnh đã được rà cú pháp và khớp code thật). Không sửa dữ liệu.
- AC9 runbook rotation thực tế (rotate pepper thật / gỡ PREVIOUS): **CHƯA CHẠY** (không chạy trong slice; compose passthrough thuộc B9 coordinator).

---

## 7. Teardown confirm

- Gates.md ghi: DB tạm `credhard0122_{red|green}` + `test_credhard0122_{red|green}` tạo trên `vninvest-core-db`, DROP ... WITH (FORCE) trong trap teardown; Redis db15 DEL pattern `core:1:metrics:ws_auth:*`, `core:1:metrics:pat:*`, `core:1:ws_ticket:*` trong trap teardown. Evidence ghi teardown thực hiện trong script `/tmp/run_credhard.sh`. Auditor không chạy lại trong phiên này (VPS gate); trust gates.md + script. Không có dữ liệu còn sót theo evidence.

---

## 8. Non-blocking CHƯA CHẠY (không chặn merge)

- AC4 rolling 7 ngày trên staging: **CHƯA CHẠY** (telemetry chưa deploy) — không tuyên bố đủ điều kiện tắt `?token=`.
- AC6 integration Redis thật cross-process concurrent GETDEL: **CHƯA CHẠY** (fake in-process pass).
- AC9 rotate pepper thật / gỡ PREVIOUS: **CHƯA CHẠY** (không rotate trong slice).
- Baseline 3 module `tests.test_ws_ticket|machine_scope|whale_ws_events` không tồn tại trên image :cutover: **CHƯA CHẠY** baseline (pass khi mount worktree).
- Dormant count read-only trên staging: **CHƯA CHẠY**.

---

## 9. Kết luận

Code implementation đạt B4 ràng buộc, mutation khoá đúng (cached không rehash, rehash chỉ previous, fail-open, GETDEL atomic + decode + fallback), telemetry wiring 5 điểm, flag default true, không sửa compose/entrypoint, không leak secret. Gates 25/25 + AC8 153/153 pass trên VPS. Các mục CHƯA CHẠY là integration/VPS-only đã được ghi rõ và không phải blocker theo B4. **PASS.**

---
*Auditor: `opencode-go/beam-contributor#max` · B8 independent · không đọc verdict B8 slot kia trước khi chốt.*
