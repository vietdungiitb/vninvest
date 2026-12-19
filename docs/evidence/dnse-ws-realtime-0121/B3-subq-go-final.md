# B3 FINAL AUDIT VERDICT - DNSE-WS-REALTIME-0121 (subq-go)

- Auditor nay: `opencode-go/subq-savant-1.4-free#max` (khop system-reported: provider `opencode-go`, model `subq-savant-1.4-free`).
- Identity (coordinator da re-check tu system-reported): coordinator `opencode-go/muse-ember-1.1-free`; planner `opencode-go/beam-contributor#max`; coder du kien `opencode-go/iceman-contributor-free` (highest-variant: none-available); auditor con lai `opencode/hy4-flash-free#high`.
- Doi tuong: `docs/PLAN_DNSE_WS_REALTIME_0121.md` @ `ed2b1f1d1` (revision B3 vong 3; HEAD luc audit = `ed2b1f1d1`, branch `feat/dnse-ws-realtime-0121`).
- Da doc: verdict r3 cua minh `B3-subq-go-r3.md` (66219862c) + verdict r3 slot kia `B3-hy4-r3.md` (0f72626e5). KHONG doc verdict final cua slot kia truoc khi chot.
- Claim: `DNSE-WS-REALTIME-0121` in-progress tren `origin/vnsc-claims`; `claim:heartbeat` exit 0 dau phien.
- Ngay: 2026-12-19 (thu Bay, ngoai phien). Che do: chi doc + viet verdict; KHONG chay code.
- Do lai trong phien nay (SSH read-only): `/opt/vninvest/compose.staging.env` ton tai; `redis-cli` KHONG co tren host; khong co bien `DNSE_WS` nao trong env files hay compose; `realtime_stream` worker concurrency 4, `realtime_prefetch` worker concurrency 4; `LLEN realtime_stream=0`, `LLEN realtime_prefetch=0`, `LLEN celery=169791`.

## Verdict: NEED_REVISION

Blocker: 0 - Major: 2 - Minor: 8.

Revision 3 dong B1, M4, m5-m10 cua hy4 (M2/M3 chi mot phan) va K2-K4, K6, K8 cua minh. Con **P1 [MAJOR]** (cong thuc dedup_key thieu symbol -> trung entry ID giua cac stream -> mat tick that) va **P2 [MAJOR]** (co che inject env qua `compose.staging.env` khong dua bien vao container vi service khong khai `environment`/`env_file`). Neu coordinator muon di tiep, P1/P2 can waiver co van ban hoac micro-revision; tat ca muc con lai la minor.

## Bang dong/mo

### Objection r3 cua hy4 (B3-hy4-r3.md)

| # | Noi dung | Trang thai final | Bang chung |
|---|---|---|---|
| B1 | Priority khong xuong 2 diem acquire that | DONG | §3:45 + §5.6:134: dung tham so tai ca `:1599` va `:1678`; AC6:234 spy dung 2 diem; `acquire_provider_budget` la wrapper module-level (`vnbroker_adapter.py:72`) nen patch/spy duoc |
| B2 | Dedup 4-tuple + seq_in_key khong on dinh | DONG-MOT-PHAN | §5.5:127 doi sang dedup_key tu stream entry ID + consumer group ack sau ghi + test matrix :259 (2 tick cung tuple khac entry => ca hai; replay cung entry => khong trung). Con P1 (thieu symbol trong cong thuc chinh), P5, P6 |
| M1 | Khong co duong inject DNSE_WS_* vao worker | MO-MOT-PHAN | §5.2:105 + §3:61 noi them vao `compose.staging.env` + recreate. Nhung `scripts/deploy-staging.sh:15-17` dung `--env-file` chi de interpolation; container chi nhan bien khai trong `environment:`/`env_file:` (`docker-compose.staging.yml:82-91`, `docker-compose.prod.yml:266-283` deu khong co DNSE_WS). P2 |
| M2 | Lenh AC khong copy-paste | DONG-MOT-PHAN | AC1:224 dung `docker exec` container that + `/app/src/manage.py` + `docker exec vninvest-core-redis redis-cli -n 3` (host khong co redis-cli, da do). Con AC2:226 `-c "..."`, AC7:236 "chay task 60s" => P4 |
| M3 | Session gate fail-open | DONG-MOT-PHAN | §5.3:115: khong dung semantics fail-open, khong connect truoc gio mo, beat retry 60s, unit test mock clock + exception. Nhung `_session_window_open` tu nuot exception va return True (`realtime_prefetch.py:153-155`) nen wrapper try/except ben ngoai khong bat duoc; can tu implement fail-closed. P3 |
| M4 | Guard/retention khong AC | DONG | AC12:246: used_memory/maxmemory/SCAN/XLEN/TTL/guard/test threshold/LLEN celery; §5.7:149 ghi REST writer approximate ngoai guard. Con P7 (AC12 ngoai phien + assert backlog) |
| m5 | Regression thieu module | DONG | AC10:242 them `test_provider_budget`, `test_circuit_v2`, `test_auction_isolation` (ca 3 ton tai) |
| m6 | tasks.py chua danh dau MOI | DONG | §3:44 `(MỚI)`; `Test-Path market_data/tasks.py` = False |
| m7 | AC2 probe chua dinh nghia N/don vi/pass | DONG-MOT-PHAN | §5.1:88 da co so hoc dieu kien; AC2 van khong dinh nghia N va tieu chi ack/error (P4) |
| m8 | Renew interval cung | DONG | §5.3:110 `renew = max(1, TTL//3)` |
| m9 | Fence origin/monotonicity | DONG | §5.3:111 `INCR dnse:ws:fence`, bridge so sanh fence truoc upsert, drop old |
| m10 | Env table lan computed config | DONG | §5.10:183 tach "Computed config (khong phai env)" |

### Objection r3 cua subq-go (B3-subq-go-r3.md)

| # | Noi dung | Trang thai final | Bang chung |
|---|---|---|---|
| K1 | AC1 command khong chay duoc | DONG-MOT-PHAN | AC1:224 sua dung container/path/redis; con AC2/AC7 => P4 |
| K2 | `_fetch_dnse_realtime_frame` khong gate | DONG | §5.6:133 dung `_fetch_intraday_frame` (caller co gate budget/circuit/routing), KHONG goi truc tiep helper |
| K3 | Bridge routing mau thuan | DONG | §5.2:98 bridge vao `market_serving_realtime` (queue `realtime_prefetch`), khong vao `realtime_stream_ingest` |
| K4 | Beat entries ghi nham file | DONG | §3:44/§5.2:99: `vninvest_core/settings.py` |
| K5 | Ghi chu healthcheck §13 khong co | DONG-MOT-PHAN | §5.2:106 da co; §11 van khong (P9) |
| K6 | Identity §1 con deepseek | DONG | §1:17 da doi `opencode/hy4-flash-free#high` |
| K7 | AC2/AC7 placeholder | MO | P4 |
| K8 | §5.2:93 gop concurrency/resource | DONG | §5.2:93 tach ro "cpus/mem la resource, khong phai concurrency"; concurrency staging 4, dev 1, prod 4 |

## Findings moi (final)

### P1 [MAJOR] - `dedup_key = f"ws:{stream_entry_id}"` trung giua cac stream khac symbol => mat tick that

- Plan §5.5:127: cong thuc chinh `ws:{stream_entry_id}` (thay the: `{symbol}:{stream_entry_id}`), ly do "moi entry ID duy nhat".
- Thuc te Redis: entry ID (`<ms>-<seq>`) chi duy nhat trong MOT stream key; `seq` dem rieng tung stream. Hai symbol cung XADD trong cung mili-giay se cung ID (vd `1796721179849-0`). Voi ~100 symbol chay song song, trung la gan nhu chac chan.
- Hau qua: `dedup_key` co unique constraint (`models.py:356,371-375`); bridge upsert `ignore_conflicts` => tick cua symbol thu 2 bi nuot im lang - dung lop loi ma B2 sinh ra de chong.
- Fix (1 dong): bat buoc `dedup_key = f"ws:{symbol}:{stream_entry_id}"` (hoac dung ca stream key); bo phuong an khong co symbol. Them test: 2 stream khac symbol cung entry ID => 2 row.

### P2 [MAJOR] - `compose.staging.env` khong inject duoc `DNSE_WS_*` vao worker container

- Plan §3:61 + §5.2:105: "inject qua `compose.staging.env` tren VPS + recreate 2 worker", khong sua compose.
- Thuc te: `scripts/deploy-staging.sh:15-17` chay `docker compose --env-file compose.staging.env -f docker-compose.prod.yml -f docker-compose.staging.yml`; `--env-file` chi phuc vu interpolation. Container chi nhan bien co trong `environment:` hoac `env_file:` cua service. `docker-compose.staging.yml:82-91` va `docker-compose.prod.yml:266-283` khong co `DNSE_WS_*`; khong service nao khai `env_file` (grep 0 match o compose active).
- Hau qua: them bien vao env file roi recreate => worker van doc default `DNSE_WS_ENABLED=false` => task thoat ngay; AC1/AC2/AC7 (task qua beat/worker) khong the pass. AC2 dang dung `docker exec ... env ...` thi chi ap cho process do, khong ap worker.
- Fix: coordinator phai sua `environment:` cua 2 service (compose deny-list, can handoff/denyExemption hoac edit tren deployed compose co kiem soat) hoac them `env_file:` vao service; ghi ro owner + lenh verify `docker exec vninvest-core-worker-realtime-stream env | grep DNSE_WS_ENABLED`.

### P3 [MINOR] - Wrapper session gate khong vo hieu hoa duoc fail-open ben trong helper

`_session_window_open` bat moi exception, log `fail-open` va `return True` (`realtime_prefetch.py:153-155`). Wrapper `try: ... except: False` (§5.3:115) khong bao gio thay exception. Muon fail-closed that: validate env dau vao truoc khi goi (TZ, minutes) hoac tu implement cua so phien trong service (khong sua S6). Them test: env TZ sai => khong connect.

### P4 [MINOR] - AC2/AC7 van chua copy-paste

- AC2:226 con `-c "..."` (chua co lenh that, chua co N).
- AC7:236 "chay task 60s" khong lenh.
- m7 residual: AC2 chua co N, pass criteria ack/error.
Fix: viet lenh day du (co the dung `docker exec ... env ... python /app/src/manage.py shell -c "<code>"`), owner + exit code.

### P5 [MINOR] - Cross-source dedupe con mo ho va co race

§5.5:127: "presence full-tuple co dem so lan xuat hien (khong drop neu count vuot) hoac key co source" - 2 lua chon trai nghia (mot cai dedupe, mot cai KHONG dedupe cross-source). Count-then-insert khong co lock => race khi 2 bridge task chay song song (concurrency 4). Chot 1 cach + test 2 bridge dong thoi.

### P6 [MINOR] - Consumer group: chua co consumer name + pending recovery

§5.5:126 "consumer group + ack sau ghi de replay xu ly pending an toan" nhung khong noi consumer name (moi task 5s la 1 consumer?), khong co `XAUTOCLAIM`/`XCLAIM` khi instance chet, va MAXLEN 500 co the trim entry dang pending truoc khi ack => tick khong bao gio vao DB. Them buoc claim pending + test crash-between-read-and-ack.

### P7 [MINOR] - AC12: chua danh dau ngoai phien; assert backlog celery khong kiem soat duoc

`TTL vninvest:depth:VNM`/tick chi co trong phien => AC12 phai ghi `CHUA CHAY` ngoai phien nhu AC3/AC11 (L-G02). Assert "soak khong lam `celery` backlog tang" phu thuoc workload khac, khong phai thu S3 kiem soat; nen doi thanh "khong lam tang them so voi baseline do truoc".

### P8 [MINOR] - §5.1:88 so hoc van lan don vi

"limit=100 kenh & 2 kenh/symbol => toi da 500 symbol" ap dung dung neu 1 subscription = cap (kenh x symbol). Neu cap dem SO KENH (da do live 2026-10-09: `vnbroker/docs/PM_AUDIT_REPORT_20261009.md:98-110,424`) thi 2 ten kenh phuc vu duoc moi symbol, symbol khong tieu cap. Cau nay chi nen la dieu kien "neu don vi la cap" - da co nhung so hoc chua phan anh nhanh "kenh".

### P9 [MINOR] - §13:304 noi healthcheck ghi o §5.2/§11 nhung §11 khong co

Chu thich "ghi o §5.2 + §11" nhung §11:282-285 chi co deploy/verify/don. Hoac them vao §11, hoac bo "§11".

### P10 [MINOR] - So lieu LLEN celery trong plan da cu

§5.2:95 ghi `LLEN celery=169476`; do lai trong phien nay = 169791 (backlog tang lien tuc). Ghi dang "~169k, do 2026-12-19" thay vi so tuyet doi.
## Phan loai cho coordinator (quyet dinh waiver/dung)

- **P1 [MAJOR]** - sua 1 dong cong thuc `dedup_key` (them symbol). Neu khong sua: rui ro mat tick that khi 2 symbol cung mili-giay. Khong the PASS vi co the mat du lieu im lang.
- **P2 [MAJOR]** - can quyet dinh co che env that (sua `environment:`/`env_file:` cua 2 service, hoac cach khac co owner). Neu khong: feature khong bao gio bat duoc tren staging/prod.
- **P3-P10 [MINOR]** - co the sua trong B6/B7 cung slice, khong can them vong B3: wrapper session fail-closed (P3), AC2/AC7 lenh day du (P4), cross-source dedupe (P5), consumer pending (P6), AC12 ngoai phien + baseline backlog (P7), so hoc don vi (P8), ghi chu §13/§11 (P9), so LLEN (P10).

Neu Owner/coordinator chap nhan waiver co van ban cho P1/P2 (kem dieu kien coder xu ly dung), thi cac muc con lai khong chan B5. Neu khong waiver: micro-revision 2 dong (P1, P2) + sua minors roi B5.

## CHUA CHAY / CHUA XAC MINH (final)

- Live DNSE probe (`subscriptions_max` + DON VI, schema tick/top_price, quota): `CHUA CHAY` - thu Bay, ngoai phien, auditor chi doc. Lenh tai hien: AC2:226 (sau khi sua P4), chay thu Hai 2026-12-21.
- Soak 8h / reconnect live / gap that: `CHUA CHAY` (plan §6.4-6.6; AC5/AC6 mock).
- Runtime AC1/AC2/AC3/AC9/AC10/AC11/AC12 tren staging: `CHUA CHAY` - chua co code, B3 chi audit plan.
- Verify env trong worker container: `CHUA CHAY` - phu thuoc P2.
- DA DO trong phien nay (SSH read-only): `compose.staging.env` ton tai; KHONG co `DNSE_WS` trong env/compose; host khong co `redis-cli`; worker `realtime_stream` concurrency 4, worker `realtime_prefetch` concurrency 4; `LLEN realtime_stream=0`, `realtime_prefetch=0`, `celery=169791`.

## Nguon da doc

- `docs/PLAN_DNSE_WS_REALTIME_0121.md` @ `ed2b1f1d1` (toan bo 305 dong).
- `docs/evidence/dnse-ws-realtime-0121/B3-subq-go-r3.md` @ 66219862c; `B3-hy4-r3.md` @ 0f72626e5.
- Source: `market_serving/realtime_prefetch.py:136-165`; `market_data/vnbroker_adapter.py:72,304-412,1599,1625-1682,1826`; `market_data/provider_budget.py:34-92`; `market_data/provider_routing.py:22,38,99-104`; `market_data/models.py:334-380`; `market_data/tick_dedup.py:30-93`; `vninvest_core/queue_policy.py:80-238`; `vninvest_core/settings.py:513-552`; `vninvest_core/celery.py:22`; `service_ops/beat_reconcile.py:30-114`; `service_ops/tasks.py:1339-1351`; `vninvest_core/management/commands/check_scheduler_queue_drift.py:32-68`.
- Deploy/compose: `scripts/deploy-staging.sh:1-30`; `docker-compose.staging.yml:70-103`; `docker-compose.prod.yml:216-291`; `docker-compose.dev.yml:203-240,319-346`; `packages/core/backend/Dockerfile:54-75`; `packages/core/backend/entrypoint.sh:1-82`.
- VPS staging qua SSH read-only: `/opt/vninvest/compose.staging.env` (ton tai, khong co DNSE_WS); `command -v redis-cli` = NO_REDIS_CLI; docker inspect 2 worker (concurrency/queue); `vninvest-core-redis` LLEN.
- `origin/vnsc-claims:DNSE-WS-REALTIME-0121.json` (claim in-progress, branch/worktree khop).