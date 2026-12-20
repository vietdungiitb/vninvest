# B3 r3 verdict - CREDENTIAL-HARDENING-0122 (auditor 1: subq-oc)

- Ngay: 2026-12-20
- Doi tuong: `docs/PLAN_CREDENTIAL_HARDENING_0122.md` @ `d4b264a97` (revision B3 vong 2), worktree `D:\Mujoco Projects\wt\credential-hardening-0122`
- Da doc verdict r2: cua toi `B3-subq-oc-r2.md` (`7ef403d1b`, NEED_REVISION O1-O4) va slot kia `B3-beam-r2.md` (`6de5a8924`, AGREE + R7-R10). KHONG doc verdict r3 slot kia truoc khi chot.
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - worker/coder du kien: `opencode/muse-ember-1.1-free#max`
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max`.
- Claim: `origin/vnsc-claims:CREDENTIAL-HARDENING-0122.json` in-progress; `coord-claim status` => active 1. Khong mutate claim trong phien audit (chi doc + verdict).

## Verdict r3

**NEED_REVISION O1** (O1 major). Cac O cua r2 da dong, tru tieu chi dormant con 1 loi undercount nghiem trong. Khong con blocker nao khac; R1-R6 la reservation khong chan.

## Bang dong / mo

| # | r2 | Noi dung | r3 | Bang chung |
|---|---|---|---|---|
| 1 | subq O1 | Lenh verify lo pepper | **DONG** | §6.2:153-170 mau chuan: `config --quiet`, `grep -c` tren file repo chua interpolate, `printenv` chi in SET/len, so sanh inequality khong in gia tri; cam han `docker compose config \| grep <pepper>` (:170); mapping dung `${VAR:-}` (:150); AC9:260 dung lai mau. Minor: `grep -c` chi file prod (xem R5). |
| 2 | subq O2 | GETDEL thieu decode | **DONG** | §6.5:207 decode `cache._cache._serializer.loads(raw)`; fallback bat `AttributeError` quanh `get_client` hoac thieu `getdel` (:208); test getdel/concurrent/fallback (:211). Toi da tai va doc source Django 5.2 (`django/core/cache/backends/redis.py`): `RedisCache._cache` la cached_property tra `RedisCacheClient`, co `_serializer = RedisSerializer` va `get_client() -> redis.Redis`; dung API. Reservation R2 (fake phai tra raw bytes). |
| 3 | subq O3 | Lenh AC4 chua chay duoc | **DONG** | §6.1:116-138 la bash chay duoc (ngay tuong doi ICT, `sum`, `INVALID_DAY`); AC4:235 tro dung snippet; ten nguong `WS_AUTH_DAILY_MIN_SUCCESS` nhat quan (grep khong con `DNSE_WS_AUTH`, con :118,232,258,322); ICT khop `TIME_ZONE='Asia/Ho_Chi_Minh'` (`settings.py:354`). |
| 4 | subq O4 | Dormant query / last_used_at | **MO (O1)** | Query §6.4:196 van undercount (expires_at NULL, rotating); `ROTATION_START` khong duoc truyen vao container (AC9:264). Phan dung: `created_at__lt`, `Q(isnull|lt)`, rehash `update_fields=['token_secret_hash','last_used_at','updated_at']` dung ten truong (`models.py:287,297,304-305`), fail-open UPDATE loi (:187). |
| 5 | beam R7 | Pepper leak trong verify | **DONG** | Nhu dong 1. |
| 6 | beam R8 | Hardcode moc/port trong AC9 | **DONG mot phan** | `ROTATION_START`/`PAT_OLD`/`PAT_NEW`/`THRESHOLD` da thanh env (:258); port van `API_PORT=${CORE_API_PORT:-8080}` (:258) - xem R3. |
| 7 | beam R9 | Ten nguong DNSE | **DONG** | `WS_AUTH_DAILY_MIN_SUCCESS` (:232,258,322); grep `DNSE_WS_AUTH` = 0. |
| 8 | beam R10 | `/app/src/manage.py` chua xac minh | **DONG** | `packages/core/backend/Dockerfile:74` `COPY manage.py /app/src/manage.py`; AC9:259,264 dung dung path. |

## Objection

### O1 (major) - Query dormant PAT undercount => co the go `PREVIOUS` khi PAT hop le van con hash pepper cu

Query AC9 (§6.4:196):
`CorePATCredential.objects.filter(status='active', expires_at__gt=now, created_at__lt=rotation_start).filter(Q(last_used_at__isnull=True) | Q(last_used_at__lt=rotation_start)).count()`

1. **`expires_at__gt=now` loai bo PAT `expires_at IS NULL`.** Field nullable (`identity_access/models.py:296`) va issue mac dinh `expires_at=None` (`models.py:352`); API cho phep khong dat han (`views_tenant.py:300-310`, `views_personal.py:175`). SQL `NULL > now` = UNKNOWN => bi loai. Can `Q(expires_at__isnull=True) | Q(expires_at__gt=now)`.
2. **`status='active'` loai bo `rotating`.** `StatusChoices` co `ROTATING='rotating'` (`models.py:258-262`) va ca hai lop auth van chap nhan (`authentication.py:34-38`, `middleware.py:199-203`). Can `status__in=['active','rotating']` (hoac `.exclude(status__in=['revoked','expired'])`).
3. **`ROTATION_START` khong vao container.** AC9:264 chay `docker exec vninvest-core-api python /app/src/manage.py shell -c "... os.environ['ROTATION_START'] ..."`. `docker exec` khong ke thua env cua host => `KeyError`. Can `docker exec -e ROTATION_START="$ROTATION_START" ...` (hoac truyen thang gia tri). Nen yeu cau timestamp co timezone (`fromisoformat` naive se lech mui gio so voi `last_used_at` aware).

Hau qua: count co the la `0` gia trong khi con PAT hop le mang hash pepper cu => buoc 8 go `PREVIOUS` => cac PAT do invalid. Day la dung kieu su co ma dual-pepper sinh ra de tranh; gate hien tai khong du an toan de ghi evidence "0".

## Reservations (khong chan)

- **R1 - `verify_pat_secret(raw, stored) -> bool` khong du thong tin de rehash-on-use.** §6.4:186-187 yeu cau verify bang `previous` thi cap nhat hash, nhung bool khong cho biet pepper nao match. Can doi contract (tra `'current'|'previous'|None`) hoac cho caller re-check current truoc khi update; AC5 `test_rehash_on_use_updates_hash` phai la test khoa.
- **R2 - Fake GETDEL phai tra raw bytes.** §6.5:211 `test_redeem_getdel_atomic` chi co gia tri neu fake client tra bytes do `RedisSerializer.dumps(payload)` sinh ra (khong phai dict), de test that su di qua `_serializer.loads`; assert payload dict bang ban goc.
- **R3 - `API_PORT` sai nguon.** §6.2/AC9:258 `API_PORT=${CORE_API_PORT:-8080}`; host ingress staging la `STAGING_HTTP_PORT` (`docker-compose.staging.yml:161`), con `CORE_API_PORT=8100` la port noi bo container (`docker-compose.prod.yml:86`). Nen `API_PORT=${STAGING_HTTP_PORT:-8080}`.
- **R4 - Tai lieu con drift.** §5:97 van ghi `last_used_at` cap nhat o `models.py:405-406` - `record_usage()` la dead code 0 caller, cap nhat that o `middleware.py:384-394` (chinh §6.4:198 da ghi dung); dong 4 van noi mobile la "repo khac" trong khi §6.3:176 noi dung la trong repo nay; header :1 ghi "vong 1" trong khi :5 ghi Rev2; §12:312 van la commit message cua r1. Chi la doc, nhung de gay hieu nham.
- **R5 - Lenh shell can cung hon.** `grep -c` chi `docker-compose.prod.yml` - neu mapping dat o `docker-compose.staging.yml` thi count = 0; nen grep ca hai. `grep -c` tra exit 1 khi 0 match va `[ "$tot" -lt "$THRESHOLD" ] && echo` tra exit 1 khi dieu kien sai: neu runbook chay duoi `set -e` se dung som; them `|| true` hoac `if`.
- **R6 - Denied khong ghi trong slice.** §6.1:112 va §13:330 chot hoan sang S9; chap nhan duoc cho gating (chi dem thanh cong), nhung sau khi flip se khong co so do ly do tu choi (flag_disabled/invalid/expired) de chan doan. Ghi nhan, khong chan.

## Diem dung can giu (khong hoi quy)

- Telemetry du 5 diem (WS + 4 SSE), surface `ws|sse`, chi dem auth thanh cong (§6.1:110-114).
- Bucket ngay ICT `timezone.localdate()` + TTL 14 ngay + nil khac 0 (§6.1:111,138; TTL 14 dong O4 r1).
- Dual-pepper dung 2 diem verify: `models.py:338-349` + `authentication.py:97-106` (§6.4:186).
- `_pat_peppers()` env-first, khong bao gio None, vi `settings.py:86-91` validate roi `del` (§6.4:184-185).
- Co che env: coordinator compose passthrough tai B9, mapping 5 service cho PREVIOUS, `core-api` cho flag (§6.2:142-150; `entrypoint.sh:31-53`).
- GETDEL + decode `_serializer.loads` + fallback LocMem + `shortcut:` comment (§6.5:205-212).
- AC8 du hai thu muc (L-B02) va AC6 dung ten test machine strip (§7:243,253).
- Default `true`, khong flip trong slice; ticket contract khong doi.

## CHUA DO / CHUA CHAY

- Baseline AC8 count/exit - can VPS/DB (L-B01).
- GETDEL concurrency tren Redis that - integration `CHUA CHAY` (§6.5:212).
- Pepper rotation live / dormant count that - chua dien tap (§13:327).
- Cac so do container 2026-12-20 (`_serializer`, `getdel`, compose.staging.env) do planner bao, toi khong SSH lai duoc tu worktree nay.
- Nginx access log config that - ngoai repo.
- Sentry request URL/query scrub - `CHUA XAC MINH`.
- Khong chay test/VPS/network (tru 1 lan tai source Django 5.2 tu GitHub de doi chieu API cache).

## Phuong phap & gioi han

- Da mo lai: plan @ d4b264a97; `ws_ticket.py`; `models.py` (pepper, status, expires_at, last_used_at, record_usage); `authentication.py`; `middleware.py` (PAT auth, quota, exempt path); `settings.py` (TIME_ZONE, CACHES); `entrypoint.sh`; `Dockerfile`; compose prod/staging; deploy script; 4 module regression; mobile realtime.
- Da tai source Django 5.2 `django/core/cache/backends/redis.py` (GitHub raw) de kiem `_serializer` va `_cache.get_client()`; local cai Django 6.0.8 chi dung doi chieu phu.
- Khong doc verdict r3 slot kia; khong chay test; khong SSH VPS.