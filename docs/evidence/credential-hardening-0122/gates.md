# CREDENTIAL-HARDENING-0122 (S5b) — gates / evidence (worker B6)

- Date: 2026-12-20 (Asia/Ho_Chi_Minh)
- Worktree: `D:\Mujoco Projects\wt\credential-hardening-0122` (branch `feat/credential-hardening-0122`, HEAD base `80770333b`)
- Coordinator: `opencode-go/muse-ember-1.1-free` | Planner: `opencode-go/subq-savant-1.4-free#max` | Worker (slot dự trữ): `opencode-go/iceman-contributor-free` (none-available)
- Plan: `docs/PLAN_CREDENTIAL_HARDENING_0122.md` @d71b846c7 | B4: `docs/evidence/credential-hardening-0122/B4-consensus.md`
- SCOPE claim BE: chỉ `packages/core/backend/src/identity_access/*`, `signal_intelligence/*(views/consumers)`, `service_ops/views/*_stream.py`, `vninvest_core/settings.py`, test hardening, evidence này. KHÔNG sửa repo widget/mobile, KHÔNG sửa compose/entrypoint.

## Môi trường chạy (VPS, không local Docker)

- VPS: `root@14.225.255.47` (SSH BatchMode=yes), docker network `vninvest-staging_vninvest_network`
- Image: `vninvest-core-api:cutover` (baseline code trên image) + code mount từ worktree (`/tmp/credhard0122/src` + `/tmp/credhard0122/tests`)
- DB tạm riêng mỗi run: `credhard0122_{red|green}` + `test_credhard0122_{red|green}` (tạo trực tiếp trên `vninvest-core-db`, DROP ... WITH (FORCE) trong trap teardown)
- Redis db test riêng: db 15 (`/15`), DEL pattern `core:1:metrics:ws_auth:*`, `core:1:metrics:pat:*`, `core:1:ws_ticket:*` trong trap teardown
- Không in giá trị pepper/token. Env test chỉ đặt giá trị pepper giả (`test-pepper-*`), DEBUG/TESTING bật cho container test tạm.

## RED (fail-before) — baseline code (image :cutover) + test mới mount-in

Lệnh (VPS):
```bash
bash /tmp/run_credhard.sh red > /tmp/credhard_red.log 2>&1; echo EXIT:$?
```
(Run script: tạo DB tạm, mount chỉ `identity_access/tests/test_ws_ticket_hardening.py` vào image baseline, chạy `manage.py test identity_access.tests.test_ws_ticket_hardening --keepdb --noinput -v 2`, teardown WITH (FORCE) + DEL redis db15 keys.)

Exit code: 1 (test runner FAILED)

Output thật (tóm tắt):
```
ERROR: test_cached_credential_legacy_pepper ... AuthenticationFailed: PAT is <MagicMock ... effective_status ...>
ERROR: test_verify_pat_secret_returns_current_previous_none ... ImportError: cannot import name 'verify_pat_secret' from 'identity_access.models'
ERROR: test_redeem_fallback_warns_without_getdel ... AttributeError: ... no attribute '_fallback_warned'
ERROR: test_metric_record_failopen_on_cache_error ... ModuleNotFoundError: No module named 'identity_access.ws_auth_metrics'
FAIL: test_legacy_pepper_still_verifies ... AssertionError: unexpectedly None
FAIL: test_rehash_failopen_on_update_error ... (rehash/cached behavior mismatch on baseline)
FAIL: test_rehash_on_use_updates_hash ... (rehash not present on baseline)
FAIL: test_query_token_allowed_when_compat_on / _rejected_when_compat_off / SSE variants / ticket_still_works_when_compat_off ... (flag/metric behavior absent on baseline)
FAIL: test_no_secret_in_logs_or_metric_keys ... (metric/log hooks absent)
FAIL: test_concurrent_redeem_only_one_wins / test_redeem_getdel_atomic ... (GETDEL atomic path absent)
FAIL: test_auth_method_ticket_counted_sse/ws, test_auth_method_token_counted_sse/ws ... AssertionError: None != 1

Ran 25 tests in 0.684s
FAILED (failures=15, errors=4)
```
Nguyên nhân RED đúng kỳ vọng: baseline image chưa có `ws_auth_metrics.py`, chưa có `verify_pat_secret` trả current|previous|None, chưa có GETDEL/fallback warn, chưa có telemetry/auth_method + flag compat.

## GREEN — code mới (full src mount)

Lệnh (VPS):
```bash
bash /tmp/run_credhard.sh green > /tmp/credhard_green.log 2>&1; echo EXIT:$?
```

Exit code: 0

Output thật (đuôi):
```
test_auth_method_ticket_counted_sse ... ok
test_auth_method_ticket_counted_ws ... ok
test_auth_method_token_counted_sse ... ok
test_auth_method_token_counted_ws ... ok
test_denied_does_not_increment_method ... ok
test_metric_record_failopen_on_cache_error ... ok
...
test_redeem_getdel_atomic ... ok
test_ticket_expired_rejected ... ok
test_ticket_replay_rejected ... ok

Ran 25 tests in 0.734s
OK
```

## Regression AC8 (VPS)

Danh sách AC8 (plan §7): `identity_access.tests.test_pat_tenant_binding identity_access.tests.test_personal_keys identity_access.tests.test_dnse_credential identity_access.tests.test_ws_ticket_hardening signal_intelligence.tests.test_websocket_consumer signal_intelligence.tests.test_alert_center_stream service_ops.tests.test_soc_sse_ticket_c01 service_ops.tests.test_soc_overview_stream service_ops.tests.test_soc_signals_stream tests.test_ws_ticket tests.test_ws_ticket_machine_scope tests.test_whale_ws_events --noinput`

- GREEN (full src+tests mount, image :cutover): `Ran 153 tests in 5.201s` / `OK` / exit 0.
- Baseline đối chiếu (image :cutover, không mount code mới; chỉ các module tồn tại trên image — loại `test_ws_ticket_hardening` mới và `tests.test_ws_ticket*` chưa có trong image): `Ran 109 tests in 2.359s` / `OK` / exit 0. Delta (+44) do 25 test hardening mới + 19 test `tests.test_ws_ticket|machine_scope|whale_ws_events` được mount từ worktree (không có trên image baseline) — không phải regression.

## manage.py check

Lệnh (VPS, docker run --rm image :cutover, mount src worktree, DEBUG/TESTING=true, sqlite tạm, REDIS db15):
```bash
python manage.py check
```
Output: `System check identified no issues (0 silenced).` / exit 0.

## normalize-eol

Lệnh (worktree local): `node scripts/normalize-eol.mjs --fix` (sau đó `node scripts/normalize-eol.mjs`)
Kết quả: 9 file modified (CRLF->LF) chuẩn hóa; check lại báo `OK (9 file thay doi, tat ca khop dang blob goc)`. Hai file mới (ws_auth_metrics.py, test_ws_ticket_hardening.py) đã LF-only.

## Đóng AC (bằng test file:line)

- **AC1 Telemetry auth_method WS+SSE (test):** `identity_access/tests/test_ws_ticket_hardening.py:84-136`
  - `test_auth_method_token_counted_ws` :85 (WS ticket/token path qua `resolve_ws_identity` đếm `ws`+method)
  - `test_auth_method_ticket_counted_ws` :94
  - `test_auth_method_token_counted_sse` :101 (`/core/v1/signals/alert-center/stream/?token=...`)
  - `test_auth_method_ticket_counted_sse` :108 (`?ticket=...`)
  - `test_denied_does_not_increment_method` :114 (denied không tăng counter)
  - `test_metric_record_failopen_on_cache_error` :123 (fail-open, không raise)
  - Điểm gọi thật: `identity_access/ws_ticket.py` (record_ws_auth sau resolve success), `signal_intelligence/views.py` (sau super().initial khi ticket_ok/token_ok), `service_ops/views/{signals,overview,dataops}_stream.py` (tương tự). Key theo ngày ICT TTL 14d: `identity_access/ws_auth_metrics.py`.
- **AC2 Flag BẬT giữ hành vi cũ:** :138-153 (`test_query_token_allowed_when_compat_on` :139, `test_sse_query_token_allowed_when_compat_on` :147) — token vẫn xác thực khi flag ON; metric token tăng.
- **AC3 Flag TẮT từ chối token, ticket vẫn chạy:** :154-175 (`test_query_token_rejected_when_compat_off` :154, `test_sse_query_token_rejected_when_compat_off` :161, `test_ticket_still_works_when_compat_off` :168) — token bị từ chối/không tăng metric; ticket OK.
- **AC4 Gating theo telemetry rolling 7 ngày (CHƯA CHẠY):** **CHƯA CHẠY** — telemetry chưa deploy trên staging nên chưa có số đo thực. Kịch bản/định nghĩa đo theo plan §6.1/AC4: đếm auth THÀNH CÔNG, bucket ngày ICT `core:1:metrics:ws_auth:{ws|sse}:method:{ticket|token}:{YYYYMMDD}` TTL 14 ngày, cửa sổ 7 ngày liên tiếp hợp lệ khi tổng ticket+token >= `WS_AUTH_DAILY_MIN_SUCCESS` (mặc định 10) và tổng token 7 ngày = 0 cho cả ws và sse; denied không ghi trong slice này. Không tuyên bố đủ điều kiện tắt `?token=`.
- **AC5 Dual-pepper:** :177-251 (`test_verify_pat_secret_returns_current_previous_none` :178, `test_current_pepper_verifies` :191, `test_legacy_pepper_still_verifies` :203, `test_unknown_pepper_rejected` :211, `test_cached_credential_legacy_pepper` :216, `test_rehash_on_use_updates_hash` :233, `test_rehash_failopen_on_update_error` :242).
- **AC6 Ticket hết hạn/dùng lại/GETDEL atomic:** :296-358 (`test_ticket_replay_rejected` :297, `test_ticket_expired_rejected` :302, `test_redeem_getdel_atomic` :306 fake GETDEL trả `RedisSerializer.dumps` bytes thật + decode), `test_concurrent_redeem_only_one_wins` :320 (2 luồng, 1 thắng), `test_redeem_fallback_warns_without_getdel` :339 (fallback + warn một lần), `test_machine_ticket_strips_staff_on_resolve` :350. **Integration Redis thật concurrent GETDEL trên VPS: CHƯA CHẠY** (chỉ fake in-process GETDEL đã chạy; cần chạy trên VPS với Redis thật nếu muốn đo atomic cross-process — chưa thực hiện trong phiên này).
- **AC7 Không rò secret:** :360-377 (`test_no_secret_in_logs_or_metric_keys` :361) — caplog không chứa token/ticket/pepper/hash; metric key không chứa giá trị bí mật. Không in secret trong lệnh verify/gates.
- **AC8 Regression:** xem mục Regression AC8 ở trên (153 OK green / 109 OK baseline subset).
- **AC9 Runbook rotation (evidence, không chạy thật):** chưa tạo file runbook riêng trong phiên này; lệnh/dạng chuẩn đã có trong plan §6.4/AC9 và đã được B4 ràng buộc. **CHƯA CHẠY** (không rotate pepper thật). Cần tạo `docs/evidence/credential-hardening-0122/pepper-rotation-runbook.md` theo mẫu plan trước B9 (điều phối).

## Lệnh B9 đo rolling 7 ngày (copy-paste được, không in secret)

```bash
THRESHOLD=${WS_AUTH_DAILY_MIN_SUCCESS:-10}
for s in ws sse; do
  for m in ticket token; do
    sum=0
    for i in 0 1 2 3 4 5 6; do
      d=$(TZ=Asia/Ho_Chi_Minh date -d "-$i days" +%Y%m%d)
      v=$(docker exec vninvest-core-redis redis-cli -n 3 GET "core:1:metrics:ws_auth:$s:method:$m:$d")
      sum=$((sum + ${v:-0}))
    done
    echo "$s $m 7d=$sum"
  done
  for i in 0 1 2 3 4 5 6; do
    d=$(TZ=Asia/Ho_Chi_Minh date -d "-$i days" +%Y%m%d)
    tt=$(docker exec vninvest-core-redis redis-cli -n 3 GET "core:1:metrics:ws_auth:$s:method:ticket:$d")
    tk=$(docker exec vninvest-core-redis redis-cli -n 3 GET "core:1:metrics:ws_auth:$s:method:token:$d")
    tot=$(( ${tt:-0} + ${tk:-0} ))
    if [ "$tot" -lt "$THRESHOLD" ]; then echo "$s $d INVALID_DAY total=$tot < $THRESHOLD"; fi
  done
done
```

## 6 ràng buộc B4 — đóng bằng gì

1. **verify_pat_secret trả current|previous|None; rehash chỉ khi previous, fail-open khi UPDATE lỗi (log), update_fields=['token_secret_hash','last_used_at','updated_at'] + stamp last_used_at cùng lần lưu; cached path (authentication.py) chấp nhận cả hai pepper nhưng không rehash.** — `identity_access/models.py` (`_pat_peppers`, `_hash_pat_secret(raw, pepper=None)`, `verify_pat_secret` trả current|previous|None, `resolve_from_raw_secret` rehash chỉ khi previous, `_rehash_on_use` save `update_fields=['token_secret_hash','last_used_at','updated_at']` fail-open + log warning + metric). `identity_access/authentication.py` cached path dùng `verify_pat_secret(...) is not None` (chấp nhận current/previous) và không rehash. Tests: AC5 :177-251.
2. **Ticket consume GETDEL nguyên tử qua cache._cache.get_client()+make_key, raw bytes qua _serializer.loads; fallback get+delete khi AttributeError (LocMem) log một lần; fake test trả RedisSerializer.dumps bytes thật; test concurrent replay 2 luồng chỉ 1 thắng (integration Redis thật trên VPS).** — `identity_access/ws_ticket.py` (`_redeem_fallback` log 1 lần, `redeem_ws_ticket` dùng `cache._cache.get_client()` + `getdel(cache.make_key(key))` + `_serializer.loads(raw)`; fallback khi AttributeError/không có getdel). Tests: :296-358, fake `_FakeCacheClient._serializer = RedisSerializer()` trả raw bytes; concurrent 2 luồng 1 thắng. Integration Redis thật cross-process: **CHƯA CHẠY**.
3. **Telemetry auth_method chỉ đếm auth THÀNH CÔNG tại đủ 5 điểm (WS ws_ticket.py + signal_intelligence/views.py:834-844 + 3 SSE service_ops views), key theo ngày ICT TTL 14 ngày; denied KHÔNG ghi trong slice; metric pepper_legacy_verified có helper seed/TTL/fail-open theo pattern telemetry (không báo 0 giả).** — `identity_access/ws_auth_metrics.py` (key ngày `timezone.localdate()`, TTL 14d, fail-open throttle, no seed). `ws_ticket.resolve_ws_identity` ghi sau resolve success (WS). `signal_intelligence/views.py` + `service_ops/views/{dataops,overview,signals}_stream.py` ghi sau `super().initial()` khi ticket_ok/token_ok. Denied không gọi record. `record_pepper_legacy_verified()` helper fail-open. Tests: AC1 :84-136.
4. **Dormant query chỉ nằm trong runbook/evidence script AC9 đúng mẫu §6.4 (status active/rotating, expires null|future, created<rotation, last_used null|<rotation) — KHÔNG chạy gỡ pepper thật trong slice.** — Không thêm query dormant vào code runtime; mẫu query chỉ trong plan §6.4/AC9 và lệnh B9/runbook spec. **KHÔNG chạy gỡ pepper thật**.
5. **Flag WS_ALLOW_QUERY_TOKEN_COMPAT: settings default true giai đoạn 1 đọc qua helper ws_ticket; KHÔNG flip mặc định, KHÔNG sửa compose (coordinator làm passthrough ở B9).** — `vninvest_core/settings.py` default true (env đọc). `ws_ticket.ws_query_token_compat_enabled()` đọc `settings.WS_ALLOW_QUERY_TOKEN_COMPAT` default True. Không sửa compose/entrypoint.
6. **Mọi lệnh verify trong gates/runbook không in giá trị pepper/token (mẫu chuẩn §6.2: grep -c / đếm độ dài / SET-UNSET); timestamp parse timezone-aware ICT (ZoneInfo, fallback pytz).** — Evidence/gates không in secret; B9 command dùng GET/đếm. Runbook mẫu plan dùng `printenv` SET/UNSET+len, không echo giá trị; dormant check parse ISO8601 có offset, fallback `ZoneInfo('Asia/Ho_Chi_Minh')` (plan §6.4/AC9). 

## CHƯA CHẠY / giới hạn

- AC4 số đo rolling 7 ngày trên staging: **CHƯA CHẠY** (telemetry chưa deploy) — không tuyên bố đủ điều kiện tắt `?token=`.
- AC6 integration Redis thật cross-process concurrent GETDEL: **CHƯA CHẠY** (đã có fake GETDEL bytes + 2 luồng in-process pass; có thể chạy bổ sung trên VPS Redis thật nếu cần).
- AC9 runbook rotation thực tế (rotate pepper thật / gỡ PREVIOUS): **CHƯA CHẠY** (không chạy trong slice; compose passthrough thuộc B9 coordinator).
- Baseline `tests.test_ws_ticket|machine_scope|whale_ws_events` không tồn tại trong image :cutover nên baseline đối chiếu cho 3 module này: **CHƯA CHẠY trên image baseline** (nhưng PASS khi mount từ worktree trên GREEN).
- `git commit` / push / merge / deploy: **CHƯA LÀM** (theo chỉ đạo).
