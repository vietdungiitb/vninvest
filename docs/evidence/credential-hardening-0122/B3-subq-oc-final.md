# B3 final verdict - CREDENTIAL-HARDENING-0122 (auditor 1: subq-oc)

- Ngay: 2026-12-20
- Doi tuong: `docs/PLAN_CREDENTIAL_HARDENING_0122.md` @ `d71b846c7` (revision B3 vong 3, cuoi), worktree `D:\Mujoco Projects\wt\credential-hardening-0122`
- Da doc: verdict r3 cua toi `B3-subq-oc-r3.md` (`e0e779f94`) va slot kia `B3-beam-r3.md` (dang staged, chua commit). KHONG doc verdict final slot kia truoc khi chot (chua ton tai).
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - worker/coder du kien: `opencode/muse-ember-1.1-free#max`
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max`.
- Claim: `origin/vnsc-claims:CREDENTIAL-HARDENING-0122.json` in-progress; `coord-claim status` => active 1. Khong mutate claim trong phien audit (chi doc + verdict).

## Verdict final

**AGREE + reservation** - 0 blocker, 0 major. O1 cua r3 da dong dung; R1-R5 da dong; chi con reservation nho S1-S5 (khong chan B5/B6).

## Bang dong / mo

| # | r3 | Noi dung | Final | Bang chung |
|---|---|---|---|---|
| 1 | subq O1 | Dormant query undercount + ROTATION_START | **DONG** | §6.4:196 dung `status__in=['active','rotating']`, `created_at__lt`, `Q(expires_at__isnull=True)\|Q(expires_at__gt=now)`, `Q(last_used_at__isnull=True)\|Q(last_used_at__lt)` - khop `models.py:258-262` (rotating), `:296` (nullable), `:352` (issue default None); auth chap nhan rotating `authentication.py:34-38`, `middleware.py:199-203`. AC9:265 dung `docker exec -e ROTATION_START="$ROTATION_START"`, parse aware hoac naive->`ZoneInfo('Asia/Ho_Chi_Minh')`; khong con KeyError, la 1 lenh don duoi `set -e`. |
| 2 | R1 | Helper verify tra gi | **DONG** | §6.4:186 `verify_pat_secret(...) -> str \| None` tra `current/previous/None`; rehash chi o `resolve_from_raw_secret`, cached path chap nhan ca hai khong rehash; AC5:239 khoa 3 truong hop (previous => hash doi + stamp; current => khong doi; unknown => khong ghi). |
| 3 | R2 | Fake GETDEL | **DONG** | §6.5:211 fake tra `RedisSerializer.dumps(payload)` raw bytes (khong phai dict), assert payload dict bang ban goc. |
| 4 | R3 / beam R11 / beam R13 | Port va ngu canh lenh | **DONG** | AC9:258 phan biet `STAGING_HTTP_PORT` (host ingress, `docker-compose.staging.yml:161`, fallback 8080) va `CORE_API_PORT` (container, `docker-compose.prod.yml:86`, `entrypoint.sh:38`, fallback 8100); :261 mint qua host nginx ingress; :262 container chi manage.py/redis-cli, PAT qua stdin, khong `docker exec -e PAT`. |
| 5 | R4 | Drift tai lieu | **DONG** | §5:97 tro `middleware.py:384-394` + ghi `record_usage` dead; dong 4 mobile trong repo; header Rev3; §12:314 commit message v3. |
| 6 | R5 | An toan shell / mau verify | **DONG** | §6.2:160-161 `grep -c` ca hai file compose + `\|\| true`; §6.1:134 dung `if`; AC9:267 ghi set -e; mau verify khong lo pepper nhat quan §6.2/AC9:260. |
| 7 | R6 | Denied metric | **CHAP NHAN scope** | §6.1:112, §13:332 hoan sang S9; gating chi dem thanh cong nen khong anh huong quyet dinh. |

## Khong hoi quy

- Telemetry 5 diem (WS + 4 SSE), surface `ws|sse`, TTL 14 ngay, nil khac 0, chi auth thanh cong (§6.1:110-114,138).
- GETDEL decode `_serializer.loads` + fallback LocMem + `shortcut:` (§6.5:205-212; API Django 5.2 da doi chieu).
- Dual-pepper 2 diem verify (`models.py:338-349`, `authentication.py:97-106`) + `_pat_peppers()` env-first khong None (§6.4:184-186).
- Co che env compose coordinator tai B9, mapping 5 service cho PREVIOUS, `core-api` cho flag, interpolation `:-` (§6.2:142-151).
- AC8 du hai thu muc (L-B02) (§7:253); ticket contract khong doi; default flag `true`.

## Reservations (khong chan)

- **S1 - Test import `RedisSerializer` (private).** §6.5:211 can `from django.core.cache.backends.redis import RedisSerializer`; da co `shortcut:` cho `_cache.get_client` (:209) nhung nen mo rong cho serializer hoac dung `cache._cache._serializer.dumps(payload)`.
- **S2 - Rehash fail-open co the lam dormant gate false-negative.** §6.4:187: neu UPDATE rehash loi (fail-open, chi warning) thi `TenantQuotaMiddleware` van stamp `last_used_at` cua request do (`middleware.py:384-394`) => PAT hash cu co `last_used_at` moi, bi loai khoi count. Hiem nhung truoc khi go PREVIOUS nen grep log warning rehash hoac ghi marker rehash-thanh-cong.
- **S3 - Metric `pepper_legacy_verified` chua co helper.** §6.4:187 + AC9:263 dung key `core:1:metrics:pat:pepper_legacy_verified` nhung plan khong noi seed `cache.add`/TTL/fail-open. `cache.incr` tren key chua ton tai se raise; coder phai dung cung pattern fail-open nhu §6.1.
- **S4 - Chi tiet runbook con mo.** `PAT_NEW` khai (:258) nhung chua dung; lenh container-context (:262) chua neu URL/mau day du; `ZoneInfo` can tzdata trong image - app dang dung `TIME_ZONE='Asia/Ho_Chi_Minh'` nen ky vong co, nhung `CHUA XAC MINH`.
- **S5 - Ngoai pham vi con mo.** Access log nginx (`?token=`/`?ticket=`) va Sentry request URL/query: ghi nhan/`CHUA XAC MINH` (§13:326).

## CHUA DO / CHUA CHAY

- Baseline AC8 count/exit - can VPS/DB (L-B01).
- GETDEL concurrency tren Redis that - integration `CHUA CHAY` (§6.5:212).
- Pepper rotation live / dormant count that - chua dien tap (§13:329).
- Do live container (`_serializer`, `getdel`, `compose.staging.env`) do planner bao; toi khong SSH lai trong phien nay.
- Nginx access log config that - ngoai repo; Sentry scrub `CHUA XAC MINH`.
- Khong chay test/VPS/network trong phien audit nay.

## Phuong phap & gioi han

- Da mo lai plan @ d71b846c7; `models.py` (status, expires_at, last_used_at, record_usage, pepper); `authentication.py`; `middleware.py` (quota exempt/stamp); `settings.py` (TIME_ZONE); `Dockerfile`; `entrypoint.sh`; compose staging/prod; deploy script; mobile realtime; 4 module regression.
- Da doc `B3-beam-r3.md` (staged) truoc khi chot; khong doc verdict final slot kia; khong chay test; khong SSH VPS.