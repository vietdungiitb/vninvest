# B3 r2 verdict - CREDENTIAL-HARDENING-0122 (auditor 1: subq-oc)

- Ngay: 2026-12-20
- Doi tuong: `docs/PLAN_CREDENTIAL_HARDENING_0122.md` @ `c17889c96` (revision B3 vong 1; plan v0 `2ab6dde9b`), worktree `D:\Mujoco Projects\wt\credential-hardening-0122`
- Da doc verdict r1: cua toi `B3-subq-oc.md` (`7a979abfa`, NEED_REVISION O1-O6) va slot kia `B3-beam.md` (`5db283967`, NEED_REVISION O1-O3 + R1-R6). KHONG doc verdict r2 slot kia (chua ton tai luc chot).
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - worker/coder du kien: `opencode/muse-ember-1.1-free#max`
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max`.
- Claim: `origin/vnsc-claims:CREDENTIAL-HARDENING-0122.json` in-progress; `coord-claim status` => active 1. Khong mutate claim trong phien audit (chi doc + verdict).

## Verdict r2

**NEED_REVISION O1 O2 O3 O4** (O1, O2 major; O3, O4 moderate)

Revision dong duoc phan lon chi trich r1: env di qua compose coordinator (dung), telemetry du 5 diem + mobile vao workstream, AC4 rolling 7 ngay co ngay-key/TTL 14/nguong/chi-thanh-cong, AC8 du hai thu muc, GETDEL nguyen tu, `_pat_peppers()` env-first + rehash-on-use + tieu chi dormant. Con 4 diem phai sua trong plan truoc B6; O1 va O2 co the gay ro secret / hong ticket auth neu coder lam dung chu plan.

## Bang dong / mo

| # | r1 | Noi dung | r2 | Bang chung |
|---|---|---|---|---|
| 1 | subq O1 | Env moi khong toi container | **DONG** | §6.2:121 chon (a) coordinator compose; mapping 5 service §6.2:127 trung dung `docker-compose.prod.yml:95,149,233,272,310` (ca 5 la `CORE_PAT_PEPPER` that). `WS_ALLOW_QUERY_TOKEN_COMPAT` chi `core-api`: DU, vi `entrypoint.sh:31-53` chay ca daphne WS (:35-37) va gunicorn HTTP/SSE (:38-46); frontline nginx proxy `/core/v1/` -> core-api (`packages/web/docker/nginx.conf:326-328`) va `/ws/` -> core-api WS (`:340-341`). Mo moi: O1 r2 (lenh verify lo pepper), mapping chua ghi dang `:-`. |
| 2 | subq O2 | Telemetry chi WS; mobile; AC4 | **DONG** | §6.1:113 goi ca 5 diem (surface ws/sse), mobile vao workstream §6.3:142, AC4:193-199 rolling 7 ngay + nguong/ngay/surface + chi thanh cong, denied tach `:111`. Mo moi: O3 r2 (chua co lenh doc rolling chay duoc), ten nguong `DNSE_WS_AUTH_DAILY_MIN_SUCCESS` (:195) sai domain. |
| 3 | subq O3 | AC8 thieu regression hai thu muc | **DONG** | AC8:215 co du `tests.test_ws_ticket`, `tests.test_ws_ticket_machine_scope`, `tests.test_whale_ws_events`, `signal_intelligence.tests.test_alert_center_stream`; da kiem ca 4 file ton tai trong git. AC6:206 dung ten `test_machine_ticket_strips_staff_on_resolve`. |
| 4 | subq O4 | TTL 7 ngay false-zero | **DONG** | §6.1:110 TTL `14*86400` >= 2x cua so 7 ngay; §6.1:117 phan biet Nil (chua co du lieu) vs 0. |
| 5 | subq O5 | TOCTOU get+delete | **DONG mot phan** | §6.5:168-174 GETDEL qua `cache.make_key` + `cache._cache.get_client()`, fallback co warning, test fake/2 luong; integration Redis that ghi `CHUA CHAY` (:175). Mo moi: O2 r2 (thieu deserialize). |
| 6 | subq O6 | Pepper rotation / settings / dormant | **DONG mot phan** | `_pat_peppers()` env-first §6.4:148-149 DUNG vi `settings.py:86-91` validate roi `del` (khong luu); rehash-on-use §6.4:151; thu tu mixed-version §6.4:152-164. Mo moi: O4 r2 (co che `last_used_at`). |
| 7 | beam O1 | Env propagation | **DONG** | Nhu dong 1. |
| 8 | beam O2 | AC4 chua do duoc | **DONG dinh nghia** | AC4:193-199; con O3 r2 cho lenh doc. |
| 9 | beam O3 | Runbook thieu lenh exact | **DONG mot phan** | AC9:218-228 co lenh exact; con O1 r2 (ro pepper) + O3 r2 (`python -c` thieu settings, placeholder, hardcode ngay). |
| 10 | beam R1-R6 | Reservation | **DONG** | R1 §6.1:109, R2 §6.1:113, R3 §10:259, R4 AC8/AC6:206, R5 §6.4:164, R6 §4:70. |

## Objections

### O1 (major) - Lenh verify env in gia tri `CORE_PAT_PEPPER_PREVIOUS` (mau thuan voi chinh "CAM echo pepper")

- §6.2:130-131: `docker compose config | grep -n "CORE_PAT_PEPPER_PREVIOUS\|WS_ALLOW_QUERY_TOKEN_COMPAT"`. `docker compose config` resolve interpolation va render day du `environment:`; grep `-n` in ca dong `CORE_PAT_PEPPER_PREVIOUS: <old pepper>` (x5 service) ra terminal/CI log. Day chinh la ro pepper ma §6.2:134 va AC7 cam.
- Kha thi thay the (da kiem): `docker compose config --quiet` de validate; dem bang `docker compose config | grep -c 'CORE_PAT_PEPPER_PREVIOUS'`; kiem trong container bang `test -n` (da co §6.2:132, an toan); hoac khong in gia tri: `docker exec vninvest-core-api sh -c 'v="$CORE_PAT_PEPPER_PREVIOUS"; test -n "$v" && echo "PREVIOUS_SET len=${#v}" || echo PREVIOUS_EMPTY'` va so sanh `[ "$CORE_PAT_PEPPER" != "$CORE_PAT_PEPPER_PREVIOUS" ] && echo DIFFERENT`.
- Mapping §6.2:127-128 chua ghi dang interpolation; nen dung `:-` (rong duoc) cho ca hai bien, khong `:?` nhu `CORE_PAT_PEPPER`, de deploy thuong khong vo truoc rotation.

### O2 (major) - GETDEL tra raw bytes: thieu buoc deserialize => ticket auth hong (fail closed)

- §6.5:170 `client.getdel(key)` tra raw value do serializer cua cache sinh ra. `RedisSerializer.dumps` pickle dict (ticket payload), `get_client()` tra `redis.Redis` mac dinh (khong decode). Code hien tai `payload["user_id"]` (`identity_access/ws_ticket.py:86`) se nhan bytes => `TypeError`, bi `except Exception: return None` (`:88-89`) nuot => MOI ticket WS/SSE hong.
- Doi chieu: `django/core/cache/backends/redis.py` (local Django 6.0.8; project pin `Django>=5.2,<6.0` `requirements.txt:1` - cau truc `RedisCacheClient.get_client` + `RedisSerializer` da duoc plan do live tren staging). Plan chi do `hasattr getdel`, chua do roundtrip value.
- Fallback LocMemCache: `cache._cache` cua LocMemCache khong co `get_client` => phai bat `AttributeError` quanh buoc lay client, khong chi `hasattr(client,'getdel')` sau khi da goi.
- De nghi: ghi ro `raw = client.getdel(cache.make_key(_cache_key(ticket))); payload = cache._cache._serializer.loads(raw) if raw is not None else None` (kem `shortcut:` nhu §6.5:172), test roundtrip dict + test fallback.

### O3 (moderate) - Lenh doc AC4 rolling 7 ngay chua chay duoc; AC9 con 1 lenh sai moi truong va placeholder

- §6.1:116 `for d in $(date -d '-6 days' +%Y%m%d) ...; do` la pseudo-code, khong phai bash chay duoc; AC4:198 dung placeholder `{ws|sse}`; runbook AC9 khong co lenh doc rolling 7 ngay. Day la tieu chi gating trung tam nen phai co lenh exact + output mau.
- De nghi: `for s in ws sse; do for m in ticket token; do sum=0; for i in $(seq 0 6); do d=$(date -u -d "-$i days" +%Y%m%d); v=$(docker exec vninvest-core-redis redis-cli -n 3 GET core:1:metrics:ws_auth:$s:method:$m:$d); sum=$((sum + ${v:-0})); done; echo "$s $m 7d=$sum"; done; done` (kem nguong hop le/ngay).
- AC9:220 `docker exec vninvest-core-api python -c "from identity_access.models import _pat_peppers..."` thieu `DJANGO_SETTINGS_MODULE` (compose khong set; chi `manage.py:12`/wsgi/asgi set) => `ImproperlyConfigured`. Dung `python /app/src/manage.py shell -c ...` nhu lenh dormant AC9:226.
- AC9:223 mint curl con `<PAT_OLD>` placeholder (khong phai lenh exact); AC9:226 hardcode `datetime(2026,12,20,...)` lam rotation_start - nen la bien `<ROTATION_START>`.
- AC4:195 ten `DNSE_WS_AUTH_DAILY_MIN_SUCCESS` sai domain (day la ws_auth/PAT, khong phai DNSE); nguong "chot sau lan do dau" can ghi ro Owner quyet dinh tren so do da ghi evidence (tranh moving goalposts).

### O4 (moderate) - Tieu chi dormant PAT dua `last_used_at` khong dang tin nhu plan mo ta; query tinh ca PAT mint trong cua so

- §5:96 ghi "PAT last used `models.py:297`, cap nhat `:405-406`". `record_usage()` (`models.py:403-406`) co **0 caller** (grep toan `packages`). Nguoi cap nhat that la `TenantQuotaMiddleware` `identity_access/middleware.py:384-394`; middleware nay chi chay cho HTTP request qua Django middleware, KHONG chay cho WS handshake (Channels `asgi.py:33-42`), va return som voi superuser (`middleware.py:366-367`).
- Query §6.4:159-160 `filter(status='active', expires_at__gt=now).exclude(last_used_at__gte=rotation_start)` tinh ca PAT mint SAU rotation_start (van la hash current pepper) => count >0 vinh vien neu PAT moi khong dung lai. Thieu `created_at__lt=rotation_start` (hoac so hash current).
- Rehash-on-use ghi DB trong auth path (§6.4:151): plan chua ghi fail-open khi UPDATE loi (phai van cho auth), `update_fields`, va co cap nhat `last_used_at` khong. Neu khong cap nhat, PAT da rehash van bi tinh dormant.
- De nghi: sua citation :405-406 (dead code) -> `middleware.py:384-394`; them `created_at__lt`; stamp `last_used_at` trong rehash (hoac dung `record_usage`); ghi ro day la over-approximation va Owner override da co §6.4:161.

## Diem dung can giu (revision)

- 5/5 diem `?token=` BE va 2/2 diem verify pepper (r1) khong doi.
- AC8 du hai thu muc theo L-B02 (`packages/core/backend/tests` + `src/**/tests`).
- Metric theo ngay, TTL 14 >= 2x cua so, nil khac 0, chi dem thanh cong, denied tach.
- GETDEL + fallback + `shortcut:` comment; integration Redis that de `CHUA CHAY`.
- `_pat_peppers()` env-first (dung vi settings khong luu `CORE_PAT_PEPPER`), rehash-on-use, thu tu rotation mixed-version, rollback pepper co gioi han.
- `WS_ALLOW_QUERY_TOKEN_COMPAT` chi `core-api` la du (daphne + gunicorn cung container).
- Default `true`, khong flip trong slice; widget/mobile contract khong doi o BE.

## Ghi chu nho (khong tinh objection)

- Plan:4,59,140-142 ghi mobile la "repo khac": thuc te `packages/mobile` thuoc repo nay (`git ls-files packages/mobile/src/services/realtime.ts`). Follow-up phai la claim/package rieng trong cung repo, khong phai repo khac.
- Plan header :5 van ghi `HEAD: f683b00e9` trong khi doi tuong revision la `c17889c96` - drift tai lieu.
- Plan:75 do `compose.staging.env` qua SSH va Plan:78 nginx container: ngoai repo, `CHUA XAC MINH` tu worktree nay.
- Denied metric (`flag_disabled|invalid_token|expired`) chua co diem ghi/verify; AC1 chi test method khong tang. Can ghi ro hoac ha xuong "not in slice".
- WS token path van khong strip quyen machine (`ws_ticket.py:67-75`) - da ghi §13:290 la follow-up; chap nhan.

## CHUA DO / CHUA CHAY

- Baseline AC8 count/exit - can VPS/DB (L-B01).
- GETDEL concurrency tren Redis that - integration `CHUA CHAY`.
- Django 5.2 `_cache` API - toi kiem cau truc tren local Django 6.0.8; plan do live tren container 5.2; `CHUA XAC MINH` doc lap tu worktree.
- compose.staging.env / nginx config that - ngoai repo.
- Sentry request URL/query scrub - `CHUA XAC MINH`.
- Khong chay test/VPS/network trong phien audit nay.

## Phuong phap & gioi han

- Da mo lai: plan @ c17889c96; 5 diem `?token=`; `ws_ticket.py`; `consumers.py`; `models.py` (pepper, `last_used_at`, `record_usage`); `authentication.py`; `middleware.py`; `settings.py`; `entrypoint.sh`; compose prod/staging/nginx-proxy; deploy script; nginx frontend; mobile realtime; 4 module regression; Django local cache backend.
- Khong doc verdict r2 slot kia; khong chay test; khong SSH VPS; khong mo mang.