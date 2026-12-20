# B3 verdict - CREDENTIAL-HARDENING-0122 (auditor 1: subq-oc)

- Ngay: 2026-12-20
- Doi tuong: `docs/PLAN_CREDENTIAL_HARDENING_0122.md` @ `2ab6dde9b` (worktree `D:\Mujoco Projects\wt\credential-hardening-0122`)
- Nguon doi chieu:
  - vninvest worktree tren (backend source, tests, settings, compose, deploy script, docs).
  - widget repo `D:\Mujoco Projects\vninvestcharts-widget` (chi doc: `alertStreamClient.ts`, `VNInvestClient.ts`).
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner (B3): `opencode-go/subq-savant-1.4-free#max`
  - worker/coder du kien: `opencode/muse-ember-1.1-free#max`
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max` (khong co `none-available`).
  - Doc lap theo slot model+provider (Owner 2026-12-16): toi khac ca 4 slot con lai.
- Claim: `origin/vnsc-claims:CREDENTIAL-HARDENING-0122.json` status `in-progress` (heartbeat `2026-12-20T00:39:10Z`, ttl 480 phut), files gom `packages/core/backend/src/**` + docs, `denyExemptions: []`. `node scripts/coord-claim.cjs status --slice CREDENTIAL-HARDENING-0122` => active 1. Toi khong mutate claim (vai audit chi doc).

## Verdict

**NEED_REVISION O1 O2 O3 O4 O5 O6**

Kien truc chung dung: inventory BE du 5/5 diem `?token=`, xac dinh dung 2 diem verify pepper, contract ticket giu nguyen va tuong thich widget, metric key shape khop `core:1:*`. Nhung plan hien chua trien khai duoc hai env moi (O1), telemetry khong phu flag (O2), bo sot regression suite truc tiep (O3), metric TTL co the false-zero (O4), TOCTOU ticket chua chot (O5), va runbook pepper co tieu chi go `PREVIOUS` khong an toan (O6).

## Objections

### O1 (major) - Env moi khong toi duoc container: chi them vao `compose.staging.env` la vo hieu

- `scripts/deploy-staging.sh:14-17` chay `docker compose --env-file compose.staging.env -f docker-compose.prod.yml -f docker-compose.staging.yml`. `--env-file` chi phuc vu interpolation, KHONG phai `env_file` cua container.
- Khong service nao dung `env_file` (grep `docker-compose.prod.yml` / `docker-compose.staging.yml` = 0 dong active). Moi bien phai co mat trong `environment:` tung service: `CORE_PAT_PEPPER` duoc truyen tuong minh tai `docker-compose.prod.yml:95,149,233,272,310` (core-api, core-worker, core-worker-realtime-prefetch, core-worker-realtime-stream, core-beat); overlay staging khai tung bien tai `docker-compose.staging.yml:41-102`.
- Vi vay `CORE_PAT_PEPPER_PREVIOUS=` trong `compose.staging.env` se khong vao Django => `_pat_peppers()` khong bao gio thay pepper truoc. Tuong tu, rollback `WS_ALLOW_QUERY_TOKEN_COMPAT=true` (plan:210) cung khong toi container.
- Plan:52 chi sua `settings.py`; plan:209 "Khong sua compose trong repo". Claim `origin/vnsc-claims` khong gom `docker-compose*.yml` => worker khong duoc sua.
- De nghi: (a) ghi ro thay doi compose (5 service) la dieu kien trien khai do coordinator so huu (deny-list), cap nhat runbook/rollback; hoac (b) neu khong sua compose trong slice nay thi ghi `CHUA CHAY` cho dual-pepper va flag flip, khong duoc coi la deployable.

### O2 (major) - AC4 gating chi do WS token trong khi flag tat ca 5 diem (4 SSE khong co metric); mobile trong repo van dung `?token=`

- Plan:109 chot choke point `resolve_ws_identity` (chi WS). Plan:111 noi 4 SSE view KHONG them metric. Plan:117 noi flag ap ca 5 diem. Plan:160 AC4 chi doc `core:1:metrics:ws_auth:ws:method:token`.
- He qua: co the flip flag khi SSE token van dung => 4 SSE (`signal_intelligence/views.py:835-838`; `service_ops/views/signals_stream.py:149-152`; `overview_stream.py:140-143`; `dataops_stream.py:103-106`) vo 401/403 ma khong co so do nao bao truoc.
- Client trong repo: `packages/mobile/src/services/realtime.ts:17-19` van noi `/ws/realtime/?token=<accessToken>` (accessToken la CorePAT human-session tu `/auth/token/`, `identity_access/views/login.py:219`); plan khong nhac mobile. Web da ticket-only cho stream (`packages/web/src/hooks/useSignalStream.ts:51-52,162-170`; `useOverviewStream.ts:38`; `useAlertCenterStream.ts:43`).
- Lich su da do co token tren alert-center: `docs/PLAN_CONTINUATION_20261115.md:37-39` (so cu, nhung chung minh da tung co).
- De nghi: ghi metric `token` tai CA 4 SSE branch (surface `sse`, 1 dong/cho, cac file da trong SCOPE) va gate AC4 tren ca ws+sse; hoac tach 2 flag theo surface. Dua mobile vao danh sach client phai migrate/truoc khi flip.

### O3 (major) - AC8 bo sot regression suite truc tiep cua module bi sua (trai voi L-B02 da trich)

- Plan:30 trich L-B02 "test cua mot slice nam hai thu muc", nhung AC8 (plan:178) chi liet ke `src/**/tests`.
- Thieu: `tests.test_ws_ticket` (`packages/core/backend/tests/test_ws_ticket.py:44-76` - single-use/expiry/token compat), `tests.test_ws_ticket_machine_scope` (`packages/core/backend/tests/test_ws_ticket_machine_scope.py:83-111` - machine single-use/strip/SSE 403), `tests.test_whale_ws_events` (`packages/core/backend/tests/test_whale_ws_events.py:6-29` - `resolve_ws_identity`), `signal_intelligence.tests.test_alert_center_stream` (AlertCenterStreamView bi sua).
- Plan AC6 (plan:169) ghi "`test_machine_ticket_strips_privileges` giu" nhung ten that la `test_machine_ticket_strips_staff_on_resolve` (`test_ws_ticket_machine_scope.py:91`); khong co test trung ten.
- De nghi: bo sung 4 module vao AC8 + baseline count; sua ten test trong AC6.

### O4 (moderate) - Metric key TTL 7 ngay co the het han trong cua so quan sat >=7 ngay => AC4 doc nham 0

- Plan:107 dung `cache.add(key, 0, timeout=7*86400)`; `cache.incr` (pattern `market_data/provider_metrics.py:60-67`) KHONG refresh TTL, TTL chi set o lan `add` dau.
- Neu token dung ngay 6 va khong dung nua, key het han ngay 7 => `GET` tra nil trong khi AC4 (plan:160) coi la "0 on dinh >=7 ngay". Nil va 0 de bi dong nhat.
- De nghi: TTL >= 2x cua so (vd 30 ngay) hoac counter khong TTL; AC4 phai doc them timestamp/last-used hoac bucket theo ngay, khong chi `GET`.

### O5 (moderate) - TOCTOU ticket `get`+`delete`: GETDEL kha dung trong stack; defer phai co quyet dinh

- `identity_access/ws_ticket.py:47-50`: `cache.get` roi `cache.delete`, khong nguyen tu; hai handshake dong thoi deu thay payload truoc khi delete.
- Stack: Redis 7 (`docker-compose.yml:39` `redis:7-alpine`) + `redis>=6.1` (`packages/core/backend/requirements.txt:9`) => GETDEL co (Redis >=6.2, redis-py >=4); Django 5.2 `RedisCache` (`vninvest_core/settings.py:522-529`) dung client nay. Fix nho: raw client GETDEL hoac Lua script.
- Danh gia rui ro: hai lan redeem cung identity, TTL 60s/30s; nhung ticket la bearer khong bind tenant/route va nam trong access log nginx (plan:76) nen replay co gia tri. Plan:141,199 ghi `CHUA XAC MINH` + follow-up.
- De nghi: hoac lam GETDEL trong slice (vai dong + test concurrent), hoac coordinator chap nhan rui ro bang van ban + follow-up co ID; khong de "neu can" mo ho.

### O6 (moderate) - Pepper rotation: tieu chi go `PREVIOUS` khong an toan; `_pat_peppers()` dua vao settings khong ton tai

- Plan:134-135 go `PREVIOUS` khi "legacy on dinh 0". Hash trong DB tinh bang pepper tai thoi diem issue (`identity_access/models.py:370-371`). PAT khong dung trong cua so khong tang legacy metric nhung van la hash pepper cu => sau khi go `PREVIOUS` se invalid. "On dinh 0" khong chung minh het hash cu. Plan:133 noi rehash la "tuy chon sau cua so" - qua tre. De nghi: rehash-on-use TRONG cua so, hoac giu `PREVIOUS` vo thoi han + Owner chap nhan; runbook phai ghi ro PAT dormant se hong.
- `CORE_PAT_PEPPER` KHONG ton tai trong settings: `vninvest_core/settings.py:86-91` chi validate env roi `del`. Plan:132 noi doc settings "voi fallback env" - phai ghi chinh xac thu tu va khong bao gio tra None (neu `getattr(settings,...,None)` => `hmac.new(None.encode())` crash moi PAT). Citation plan:107 `settings.py:504-511` cho KEY_PREFIX la sai: `CACHES` o `settings.py:522-529` (`KEY_PREFIX` :527, version default 1).

## Bang kiem tung diem `?token=` (BE)

| # | Diem | file:line | Co che | Flag ap duoc? |
|---|---|---|---|---|
| 1 | WS resolver token loop | `identity_access/ws_ticket.py:90-92` (helper `:67-75`) | split query, PAT resolve, tra owner | Co - helper cung module |
| 2 | Alert Center SSE | `signal_intelligence/views.py:835-838` (block `:808-848`) | gan `HTTP_AUTHORIZATION` roi `CorePATAuthentication` | Co - trong `initial()` |
| 3 | SOC signals SSE | `service_ops/views/signals_stream.py:149-152` | nhu tren | Co |
| 4 | SOC overview SSE | `service_ops/views/overview_stream.py:140-143` | nhu tren | Co |
| 5 | SOC dataops SSE | `service_ops/views/dataops_stream.py:103-106` | nhu tren | Co |

Grep toan repo: `query_params.get("token")` = dung 4 (SSE) + 1 split o `ws_ticket.py`; khong co `parse_qs`/`access_token`/`auth_token` cho auth, khong middleware doc token query (`AuthMiddlewareStack` `vninvest_core/asgi.py:33-42` chi session). Khong tim thay diem thu 6.

## Bang kiem pepper / diem verify

| # | Diem | file:line | Ghi chu |
|---|---|---|---|
| 1 | `resolve_from_raw_secret` | `identity_access/models.py:338-349` (hash `:343`, compare `:345`) | diem chinh |
| 2 | cached PAT path | `identity_access/authentication.py:97-106` (hash `:101`) | diem thu 2 |
| - | Issue/luu hash | `models.py:370-371`, field unique `:287` | hash tinh bang pepper luc issue |
| - | Caller gian tiep | `ws_ticket.py:72`, `identity_access/middleware.py:195`, `views/login.py:248` | deu qua #1 |
| - | Dead code | `vninvest_core/utils/encryption.py:263-267` | khong phai PAT pepper - plan dung khi loai |

Khong co diem verify PAT thu 3: grep `token_secret_hash` con `identity_access/admin.py:130` (readonly), migration, tests - khong so hash o production path nao khac.

## Tra loi 6 trong tam

1. **Hien trang `?token=`:** DU 5/5 diem BE; khong co diem thu 6. Flag ap duoc ca 5 vi tat ca nam trong view code (khong middleware khac).
2. **Ticket lifecycle:** hien trang dung (TTL `ws_ticket.py:14-16`, single-use `:43-51`, payload `:33-38`, strip `:54-64`). TOCTOU that nhung impact gioi han; GETDEL kha dung => O5.
3. **Dual-pepper:** dung 2 diem verify, khong co diem thu 3. Hash DB = pepper luc issue; verify ca 2 du trong cua so chuyen doi, KHONG can migrate hash (khong the rehash khi khong co raw secret). Can rehash-on-use hoac giu `PREVIOUS` => O6.
4. **Telemetry:** choke point dung cho WS nhung THIEU 4 diem SSE => O2. Key shape dung: `metrics:ws_auth:{surface}:method:{method}` + `KEY_PREFIX='core'` + version 1 => `core:1:metrics:ws_auth:*` (`settings.py:522-529`; tien le `market_data/provider_metrics.py:44-45,60-67`). Log scrub: plan chi log method/surface; 4 warning SSE hien tai khong log gia tri token - dung.
5. **Access log:** nginx-proxy config duoc generate trong named volume (`docker-compose.nginx-proxy.yml:47-55`), khong phai file repo => khong sua duoc trong slice nay. Plan chi ghi nhan la chap nhan duoc, nhung can owner/follow-up ro rang. Chua kiem Sentry request URL/query khi loi tren request `?token=` (`settings.py:1030-1039`, `send_default_pii=False`) - `CHUA XAC MINH`.
6. **Widget:** khop. `StreamCredential` co `"ticket" | "token"` (`alertStreamClient.ts:10`), URL `?ticket=`/`?token=` (`:42-43`); `fetchWsTicket` POST `/core/v1/auth/ws-ticket/` va doc flat `{ticket, expiresIn}` (`VNInvestClient.ts:230,792-806`). BE giu contract la dung. Trong widget `src`, `createAlertStream` hien chi duoc goi tu test; host ben ngoai `CHUA XAC MINH`.

## Diem dung can giu

- Inventory 5 diem `?token=` day du va dung file:line.
- Xac dinh dung 2 diem verify pepper, gom cached path `authentication.py:97-106` (de bo sot).
- Contract ticket khong doi; widget ticket branch tuong thich.
- Metric key shape `core:1:*` + pattern `cache.add`/`cache.incr` fail-open co throttle log giong `provider_metrics.py`.
- Flag default `true` giai doan 1 khi chua co so do; khong tuyen bo du dieu kien tat.
- Claim scope khong gom widget repo - dung.
- Machine strip tai ticket redeem da co test (`test_ws_ticket_machine_scope.py:91-99`).
- Trung thuc khi danh dau `CHUA XAC MINH` cho TOCTOU, daphne log, widget caller, baseline count.

## Ghi chu nho (khong tinh objection nhung nen sua)

- WS token path khong strip quyen machine: `ws_ticket.py:67-75` tra thang `tenant.owner_user`, trong khi ticket path strip (`:87`) va DRF path strip (`authentication.py:72-78` + `resolve_tenant.py:216-226`). Slice dang sua token loop - nen them 1 dong `apply_pat_user_privileges` hoac ghi ly do khong.
- Plan:116 dan precedent `PROVIDER_ROUTING_V2_ENABLED` trong settings; thuc te flag o `market_data/provider_routing.py:37-48` (van la env flag pattern dung, chi sai vi tri).
- Plan:75 "compose.staging.env: 0 dong" - ngoai repo, `CHUA XAC MINH` tu worktree nay; trong repo (`.example`) = 0 dong cho ca hai bien.
- Ticket payload co `tenant_id` nhung redeem khong enforce tenant/route (plan:139 ghi nhan) - giu nguyen duoc, nhung lam tang gia tri cua ticket bi lo (ket hop O5).

## CHUA DO / CHUA CHAY (khong suy dien PASS)

- Baseline test count/exit cua danh sach AC8 - can VPS/DB (L-B01); plan da ghi `CHUA DO`.
- So token hien tai - chua co telemetry; chi co so log cu 2026-11-15.
- Access log daphne/gunicorn - `CHUA XAC MINH`.
- Nginx config staging that (line 72-73,96+) - ngoai repo, `CHUA XAC MINH`.
- Widget host nao truyen `kind:'token'` - ngoai repo hien tai; trong `src` chi test.
- Sentry query scrub - `CHUA XAC MINH`.
- Toi KHONG chay test/VPS/network trong phien audit nay.

## Phuong phap & gioi han

- Da doc vninvest worktree tren: `ws_ticket.py`, `views_ws_ticket.py`, `consumers.py`, `asgi.py`, `authentication.py`, `models.py` (pepper/PAT), `middleware.py`, `resolve_tenant.py`, 5 diem `?token=`, settings cache/pepper/Sentry, requirements, compose prod/staging/nginx, deploy script, tests lien quan, docs lich su.
- Da doc widget repo: `alertStreamClient.ts`, `VNInvestClient.ts` (fetchWsTicket), grep caller.
- Khong doc verdict slot kia (`B3-beam.md`) truoc khi chot; khong chay test; khong SSH VPS; khong mo mang.