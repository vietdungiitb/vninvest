# B3 Verdict (ghe 2) - DNSE-MEASURE-0120 (S0)

> Rule doc lap provider/slot (Owner 2026-12-16): auditor ghe 2 = `opencode/muse-ember-1.1-free#max`; coordinator = `opencode-go/muse-ember-1.1-free`; planner = `opencode-go/beam-contributor#max`; coder du kien = `opencode-go/iceman-contributor-free` (highest-variant: none-available, bang chung phai ghi trong brief/ledger); ghe 1 = `opencode-go/subq-savant-1.4-free#max`. Hai auditor khac provider/slot voi coordinator va khac nhau; cung family muse-ember o provider khac provider duoc chap nhan theo rule slot hien hanh.

- Doi tuong audited: `docs/PLAN_DNSE_MEASURE_0120.md` @ HEAD `e819febb5176d58bdbcf496be46b9be26b223172` (khop brief `e819febb5`; branch `feat/dnse-measure-0120`).
- Dau phien: `npm run claim:heartbeat -- --slice DNSE-MEASURE-0120` exit 0.
- Pham vi ghe nay: rui ro van hanh, kha thi, cong kiem, bai hoc. Chi doc + viet verdict; khong doc verdict ghe 1 truoc khi chot; khong sua source/plan.
- Luu y ve ky thuat ghi file: verdict nay viet bang shell (khong co edit/write tool trong phien ghe 2); da doc lai bang read tool de xac nhan UTF-8.

## Verdict: NEED_REVISION

| # | Muc do | Objection (1 dong) | Vi tri plan |
|---|---|---|---|
| O1 | Major (measurement integrity) | Benchmark DNSE qua price-board do VCI nhung bao la DNSE | AC3, muc 7.3 buoc 3 |
| O2 | Major (AC sai lenh) | Key format chua dong bang + AC6 scan/LLEN sai voi Redis key that | AC1, AC6, 7.1, 8.4 |
| O3 | Major (van hanh VPS) | Muc 8.1 thieu buoc lay PW/tao DB, image :staging lech tien le :cutover, RED tren origin/dev khong thuc hien duoc nhu viet | 8.1 |
| O4 | Major (hot path) | Khong co AC do latency overhead, khong kill-switch, warning-log co the flood khi Redis loi | AC1-AC6, muc 9.5 |
| O5 | Major (probe/closure) | Live probe thieu nguoi chay, quy trinh scrub secret, va quy tac dong slice khi CHUA CHAY | 7.4, 8.4, DoD |
| O6 | Minor lon | Waiver push mo ho pham vi (merge?), thieu yeu cau ly do trong commit body theo L-M07 | 8.1 buoc 1, 8.3 |
| m1 | Minor | Benchmark: latency cua future timeout chua dinh nghia; perf_counter vs monotonic chua chot | 7.3 buoc 1-2 |
| m2 | Minor | Lessons: thieu L-T01; dien giai L-M07/L-M08 rot phan tai trong (commit body, docker ps, cam local fallback) | muc 6 |
| m3 | Minor | 8.4 noi goi warm chunk mau thuan voi guardrail khong enqueue them o 8.3 | 8.3 vs 8.4 |
| m4 | Minor | Cong phu o 8.2 thieu check-experiment-env/normalize-eol da dung o cac slice truoc | 8.2 |

NEED_REVISION (khong phai REJECT): moi objection sua bang sua van ban plan trong 1 vong, khong doi scope S0.

## Bang doi chieu theo 6 trong tam

| # | Trong tam | Ket luan ghe 2 | Bang chung chinh |
|---|---|---|---|
| 1 | Lessons that | Citation so dong dung; paraphrase L-M07/L-M08 rot mat phan tai trong; thieu L-T01; khong co vi pham truc tiep L-V01/L-V04/L-G02 o muc khai bao (nhung O1 vi phạm tinh than L-V01) | PLAN:123-136; verification.md:10-21,73-86; build-gates.md:19-33; multi-agent-2.md:6-19,34-46,48-61; tooling-traps.md:44-64 |
| 2 | Test VPS muc 12.3 | CHUA DU: thieu PW extraction + CREATE DATABASE, image :staging, RED wording sai thu tu, teardown thieu docker ps/test-DB | PLAN:251-267; STAGING_VPS_RUNBOOK.md:442-470; ingest-vci-guard-1216/gates.md:22-31,116; intraday-vci-first-1216/gates.md:8,12,27-35 |
| 3 | Metrics additive | RISK THAT chua co AC do: 2 cua so x (add+incr) dong bo moi call o 7 entrypoint; fail-open log moi lan loi; Redis treo lam hot path treo (khong timeout); cardinality thi nho va TTL ngan (diem tot) | PLAN:153-176,183-203,302; settings.py:504-511,530-535 |
| 4 | Live probe trong gio | Thieu owner + scrub + lich chay lai sang mai + closure rule; (a) phu thuoc vnbroker slice rieng | PLAN:215-229,241-243,286-294 |
| 5 | Rollback | Revert code duoc; NHUNG khong co cach tat metrics khong can redeploy (khong env flag) | PLAN:105-108 |
| 6 | Waiver + AC6 | Waiver chua ro pham vi/ghi o dau; AC6 lenh verify sai (xem O2) | PLAN:254,286-294; ingest-vci-guard-1216/gates.md:17-20 |

## Findings

### O1 - DNSE benchmark do nham VCI (Major)

- AC3 yeu cau `providers=['DNSE']` thi DNSE xuat hien trong results (PLAN:61), va muc 7.3 buoc 3 noi DNSE price-board "se fail gracefully" (PLAN:212).
- Thuc te code: `fetch_price_board_snapshots_batch` override moi source khong thuoc {VCI,KBS} ve VCI (vnbroker_adapter.py:741-749). Vi vay DNSE khong fail ma thanh cong bang so do cua VCI, nhung benchmark ghi provider=DNSE (vnbroker_benchmark.py:85-104,159-175).
- Plan muc 9.4 (PLAN:301) co ghi nhan override nhung van giu AC3 bat DNSE xuat hien nhu DNSE that. Voi slice muc tieu la do luong, so lieu gan nhan sai provider la dung bai hoc L-V01 cam (script do sai van trong hop ly, verification.md:20-21).
- Yeu cau sua: chon 1 trong 3 - (a) bo DNSE khoi price-board benchmark cua S0 (DNSE chinh thuc o S4 qua duong daily/intraday); (b) giu nhung report phai ghi `provider_actual` + canh bao ro so do la VCI, khong dung de ket luan DNSE; (c) benchmark DNSE qua entrypoint DNSE dung that. Khong chap nhan cach viet hien tai.

### O2 - Key format chua dong bang va lenh AC6 sai voi Redis that (Major)

- AC1 viet key `metrics:provider:DNSE:intraday:success` tang "cho ca cua so 1 phut va 1 gio" (PLAN:53) - mot key khong the co hai TTL/counter. Snippet lai dung suffix `:1m`/`:1h` (PLAN:153-156) va ghi chu cho phep coder tu chon (PLAN:179); test cung hedge "hoac co suffix" (PLAN:271). AC khong duoc de mo ket qua do nay.
- Django RedisCache co `KEY_PREFIX = 'core'` (vninvest_core/settings.py:504-511) nen key vat ly trong Redis co dang `:1:core:metrics:provider:...`. Pattern o AC6 va muc 8.4 `redis-cli --scan --pattern "metrics:provider:*"` (PLAN:73,292) khong khop key co prefix o dau.
- AC6/8.4 con viet `GET`/`LLEN` (PLAN:73,292): counter INCR la string nen LLEN bao loi WRONGTYPE, chi GET/INCR dung duoc.
- Chua chot ngu nghia cua so: `cache.add(key,0,timeout)` roi `incr` (PLAN:168-172) cho cua so sliding theo lan ghi dau, khong phai bucket phut/gio co dinh; race giua add/incr va viec incr co giu TTL tren RedisCache can ghi ro trong plan de coder viet test dung (test hien tai dung fake cache, khong bat duoc khac biet nay).
- Patch target cung chua chot: AC1 viet patch `market_data.provider_metrics.cache` "(hoac django.core.cache.cache)" (PLAN:53). Snippet import truc tiep (PLAN:149) nen chi mot cach dung; ghi "hoac" se lam test mong manh.
- Yeu cau sua: dong bang 1 dinh dang key cuoi cung (ke ca hanh vi KEY_PREFIX khi verify), lenh verify dung pattern co dau `*` o truoc hoac dung full key Django, chi GET, ghi ro semantics TTL/add-incr, va chot 1 patch target.

### O3 - Quy trinh test VPS muc 8.1 chua chay duoc nhu viet (Major)

- Runbook §12.3 bat buoc cac buoc: push, fetch+worktree tu /opt/vninvest, lay PW tu compose.staging.env (KHONG in ra), CREATE DATABASE, docker run, don sach ke ca khi do (STAGING_VPS_RUNBOOK.md:444-470).
- PLAN:254-265 thieu buoc lay PW va CREATE DATABASE, nhung lenh docker dung bien `${PW}` chua ton tai trong quy trinh. Buoc 2 chi noi ten thu muc /tmp, khong co lenh fetch/worktree add.
- Image: plan dung `vninvest-core-api:staging` (PLAN:262), dung theo runbook mac dinh (STAGING_VPS_RUNBOOK.md:463) nhung lech moi tien le gan nhat: ingest-vci-guard ghi ro image `vninvest-core-api:cutover` "(KHONG :staging)" (ingest-vci-guard-1216/gates.md:27), intraday-vci-first va intraday-dnse-rt deu :cutover (intraday-vci-first-1216/gates.md:8; intraday-dnse-rt-1217/gates.md:25). Plan khong giai thich lech nay. Coder phai xac nhan image nao ton tai tren VPS truoc khi chay, va plan nen chot :cutover theo tien le hoac ghi ly do chot :staging.
- RED: PLAN:267 viet "RED tren origin/dev: chay test moi tren code cu" - test moi chua ton tai tren origin/dev nen khong thuc hien duoc nhu cau nay. Tien le dung: commit test-only tren nhanh roi chay RED tren VPS (ingest-vci-guard-1216/gates.md:11-14; intraday-vci-first-1216/gates.md:5,10-14). Plan can viet ro thu tu: viet test truoc -> commit test-only -> push -> RED tren VPS -> moi viet impl. Baseline khoa ten test + sha (PLAN:72,267) la huong dung, nhung can buoc khoa thanh bang trong gates.md (ten test pre-existing + commit RED sha + exit) truoc khi sua impl, nhu hai slice truoc da lam (ingest-vci-guard-1216/gates.md:57-65,85-93; intraday-vci-first-1216/gates.md:27-35). Module list cua plan (PLAN:67-71) la hop ly voi scope adapter/benchmark; ghe 2 da xac nhan 4 file test cu deu ton tai.
- Teardown: plan co DROP ... WITH (FORCE) + remove/prune (PLAN:265) - manh hon runbook DROP thuong (STAGING_VPS_RUNBOOK.md:467-470) va khop tien le. Con thieu: don ke ca khi test do, xac nhan `docker ps` khong con container thi nghiem (L-M08 checklist, multi-agent-2.md:58), va xu ly test DB `test_dnse_measure_0120` neu lan chay bi cat giua chung (tien le ingest don ca hai ten, ingest-vci-guard-1216/gates.md:116).
- Bo sung nen co: env `REDIS_URL` khi chay test tren VPS neu module metrics dung cache that (caution: TESTING doi CACHES sang LocMem, settings.py:530-535, nen unit test voi fake cache la cach dung; nhung phai ghi ro).

### O4 - Hot path metrics: khong co AC do latency, khong kill-switch (Major)

- Moi lan goi provider se them toi 4 thao tac cache dong bo (2 cua so x add+incr) tai 7 entrypoint (PLAN:191-201), trong do co duong lap theo symbol/source (vi du fetch_daily_history, price_board batch). Plan chi ghi nhan rui ro o muc 9.5 "neu latency tang >5% thi can nhac follow-up" (PLAN:302) nhung khong co AC nao do overhead truoc/sau, khong co nguong nghiem thu, khong co owner xu ly.
- Fail-open hien tai log warning moi lan loi (PLAN:173-175) va AC2 con assert co warning log (PLAN:57). Khi Redis sap, moi provider call deu tra gia log + 2 lan thu cache loi: flood log va latency giam cung luc, dong thoi che loi (khong ai phan biet metrics loi va provider loi neu khong co bo dem/so lan log). Plan can chot: throttle/1-lan-dau log, hoac ghi bo qua log theo ti le, va co test cho hanh vi do.
- Khong co timeout cho thao tac cache duoc noi den: Redis treo thi thread provider bi treo theo. It nhat ghi ro gioi han nay va dua vao kill-switch (xem O4 tiep theo).
- Rollback (PLAN:105-108) chi co revert code + redeploy. Khong co env flag de tat metrics ma khong redeploy khi phat hien latency/log vo. Ghe 2 de xuat: them `PROVIDER_METRICS_ENABLED` (mac dinh bat) de `record_provider_call` return som, kem test disabled thi khong goi cache. Day vua la co che van hanh vua la rollback nhanh.
- Diem tot can giu: cardinality bi chan theo provider x domain x outcome x window (vua it, TTL 60s/3600s), wrapper khong nhan secret, log chi co provider/domain/outcome/loai loi (PLAN:160-175,180). Fail-open la dung cho metrics (khac bai hoc auth fail-closed L-B04; day khong phai duong quyen).

### O5 - Live probe: thieu owner, scrub va quy tac dong khi CHUA CHAY (Major)

- Muc 7.4 (PLAN:217-229) mo ta (a)(b)(c) nhung khong noi ai chay, chay bang co che nao (script raw dung requests/WS? management command? exec trong container staging nao?), va credential lay tu dau. Muc (a) thua nhan phu thuoc vnbroker-side header capture cua slice rieng (PLAN:220,243) nhung khong chot phuong an raw-probe within S0 hay chap nhan CHUA XAC MINH ngay tu dau.
- An toan mau: plan noi luu "JSON scrubbed, khong token/api key" (PLAN:227) nhung khong co danh sach field bi cam / allowlist, khong co buoc quet evidence truoc commit (tim token/key/secret/auth o moi file samples/). WS auth_success la noi dung co the chua thong tin nhay cam ve tai khoan; payload tick/top_price thuong an toan nhung van can quy trinh chot.
- Neu phien giao dich ket thuc truoc khi code/deploy xong: plan chi co ghi CHUA CHAY + ly do + lenh phan biet (PLAN:229,294), khong co nguoi chay lai sang phien sau, khong co deadline, khong noi ro slice co duoc merge/dong voi AC4/AC6 o trang thai CHUA CHAY hay khong. DoD (PLAN:318) chap nhan "co ket qua hoac CHUA CHAY" nhung khong co follow-up owner. Tien le truoc da dong voi AC6 CHUA CHAY kem ly do cu the (ingest-vci-guard-1216/gates.md:108; intraday-vci-first-1216/gates.md:62-64) - plan nen viet thanh quy tac dong ro: merge duoc voi CHUA CHAY chi khi co timestamp + ly do + lenh tai hien + nguoi chay lai o phien giao dich ke tiep.
- An toan quota van hanh co diem tot: muc 8.3 co guardrail khong enqueue backfill them, kiem in-flight truoc (PLAN:289). Probe WS can luu y gioi han so connection/user khi ket noi them (strategy plan ghi <=10 conn/user, DNSE_PRIMARY_STRATEGY_PLAN.md:76) - nen ghi 1 dong khuyen nghi dung phien ngan va rut lien ket ngay.

### O6 - Waiver push chua ro pham vi (Minor lon)

- PLAN:254 cho phep `SKIP_PRE_PUSH_GATE=1` "neu pre-push do - do 3 lan + ghi ly do" nhung khong noi ghi o commit body hay evidence. L-M07 yeu cau 3 doi chung cu the (eol i/w, worktree khong sua gi, dev sach o main tree) va ly do trong commit body (multi-agent-2.md:39-45); L-G08 cung vay (build-gates.md:128-137).
- PLAN:287 lai viet merge `--ff-only`, push "(waiver neu can, ghi evidence)" - doc ra waiver co the ap cho ca push merge. Tien le ingest noi ro waiver chi dung cho push nhanh, khong dung cho merge (ingest-vci-guard-1216/gates.md:19-20). Plan can chot: waiver chi cho push nhanh, merge push phai chay gate day du hoac co duyet ghi ro cua coordinator; cac gate bi bo qua phai liet ke CHUA CHAY trong gates.md (L-G02).
- Phan biet "gate do do moi truong khong cau hinh duoc" voi "gate do do code" cung chua co trong plan; dieu kien waiver hien tai qua rong.

### m1 - Benchmark chi tiet chua chot (Minor)

- PLAN:210-213 dung `time.perf_counter` trong khi code hien tai dung `time.monotonic` (vnbroker_benchmark.py:115,120,144). Chot mot dong ho roi va mot co che control deterministic (patch clock hay do qua wrapper inject) de tranh test flaky.
- Future timeout/exception o benchmark hien tai chi cong counter ma khong co latency (vnbroker_benchmark.py:125-140). Plan chua dinh nghia latency cho cac request nay (bo qua? gan timeout? dem rieng?) - neu bo qua thi p50/p95 lech vi chi do request hoan thanh.

### m2 - Lessons: citation dung, dien giai thieu L-T01 (Minor)

- Cac citation so dong trong PLAN:126-136 ghe 2 doi chieu dung file that: L-002 multi-agent.md:19, L-M02 multi-agent.md:94, L-005 multi-agent.md:55, L-B01 backend.md:6, L-B02 backend.md:20, L-V01 verification.md:10, L-V04 verification.md:73, L-G02 build-gates.md:19, L-M05 multi-agent-2.md:6, L-M07 multi-agent-2.md:34, L-M08 multi-agent-2.md:48.
- Claim hien tai (commit a326bd6a5) co agent `dnse-measure-0120` va branch `feat/dnse-measure-0120` nen L-M02 theo nghia chat (ten branch = feat/ten-agent) la dat; plan nen ghi ro dieu kien nay thay vi chi ghi ten branch.
- Thieu L-T01 (tooling-traps.md:44-64): coder se cham CLAIMS/ledger/evidence tren Windows worktree, rui ro drift line-ending la co that; muc 6 khong co muc nay va muc 8 khong co buoc `git diff --numstat` truoc commit.
- Dien giai L-M07 o PLAN:135 ("do lai 3 lan + ghi ly do") rot mat 3 doi chung cu the va yeu cau commit body. Dien giai L-M08 o PLAN:136 rot mat cac muc: VPS khong truy cap duoc thi ghi CHUA CHAY chu khong doi sang local Docker (multi-agent-2.md:57), `docker ps` sach sau thi nghiem, ghi bang chung VPS vao ledger.
- L-G02 o file that liat ke 3 trang thai PASS/FAIL/CHUA CHAY (build-gates.md:30); plan dung them CHUA XAC MINH (PLAN:133,220) - cach dung nay thuc chat tot (phan biet chua chay voi chay roi nhung khong ket luan duoc, dung tinh than L-V02) nhung nen ghi ro CHUA XAC MINH la lop bo sung ngoai L-G02 de khong bi hieu la trich sai.
- Cac AC co diem tot so voi lessons: AC1 co test duong tinh counter=1 di kem AC2 phu dinh (L-V04, PLAN:52-57); AC3 co control case biet truoc dap an va tuyen bo control hong thi loai ca bang do (L-V01, PLAN:58-60); AC4 co nhan CHUA CHAY kem ly do (L-G02, PLAN:62-65).

### m3 - Mau thuan noi bo o muc 8.3/8.4 (Minor)

- Muc 8.3 cam enqueue backfill them (PLAN:289) nhung muc 8.4 lai de xuat "chay 1 chu ky (warm chunk...)" de metric tang (PLAN:293). Warm chunk chinh la enqueue backfill. Chot mot phuong an an toan: goi truc tiep entrypoint trong container staging (shell) thay warm chunk, hoac neu dung warm chunk thi ghi ro gioi han quy mo/symbol va dieu kien truoc sau.

### m4 - Cong phu thieu o muc 8.2 (Minor)

- Hai slice truoc deu chay `check-experiment-env.mjs` va `normalize-eol.mjs` (intraday-vci-first-1216/gates.md:52-53; ingest-vci-guard-1216/gates.md:98-99). Ca hai script deu ton tai trong worktree nay (ghe 2 da kiem tra). Plan muc 8.2 (PLAN:280-284) chi co BE tests, check, makemigrations va check-multi-agent co dieu kien "neu repo co" - nen bo sung hai cong nay hoac ghi ro ly do khong chay.

## Diem manh ghi nhan

- Scope/Non-goals ro: khong enforce budget, khong dong VCI/KBS logic, vnbroker pooling tach slice rieng (PLAN:97-101,241-243).
- Identity khai bao du: coordinator/planner/coder/auditors theo slot (PLAN:112-119); coder variant none-available co yeu cau bang chung (PLAN:115).
- AC1/AC2 cap test duong tinh + fail-open khong log secret; AC3 co control; AC4/AC6 co duong CHUA CHAY (du chua du quy tac dong, xem O5).
- Snapshot DNSE co nguon URL + ngay fetch + tuyen bo chua luu HTML goc (PLAN:65,233-239) - dung yeu cau O6 vong truoc.

## Viec can lam de lenh PASS o b3 vong sau

1. Sua AC3/muc 7.3 theo mot trong ba lua chon o O1; khong de DNSE price-board bao so VCI nhu DNSE.
2. Dong bang dinh dang key + lenh verify AC6 dung voi KEY_PREFIX (chi GET, pattern dung), chot patch target va semantics TTL (O2).
3. Viet lai muc 8.1 thanh quy trinh chay duoc: lay PW (khong in), CREATE DATABASE, image chot ro, thu tu RED test-only commit, bang baseline ten+sha trong gates.md, teardown ca khi do + docker ps + test-DB (O3).
4. Them AC do overhead hot path (truoc/sau hoac on/off) va env kill-switch kem test; chot cach xu ly log flood khi Redis loi (O4).
5. Ghi ro nguoi chay probe, co che chay, allowlist scrub + buoc quet secret truoc commit, quy tac chay lai phien sau va dieu kien merge/dong voi CHUA CHAY (O5).
6. Chot waiver: chi push nhanh, ly do trong commit body theo L-M07, gate bo qua liet ke CHUA CHAY; merge khong waiver ngam (O6).
7. Bo sung L-T01 vao muc 6 + buoc numstat truoc commit; sua dien giai L-M07/L-M08 day du hon; goi warm chunk o 8.4 hoac giai thich mau thuan voi 8.3; bo sung hai cong phu o m4.

## Gioi han cua lan audit nay (CHUA CHAY)

- CHUA CHAY: khong chay lai test VPS / verify image ton tai tren VPS (B3 chi doc); ket luan image :cutover dua tren tien le evidence ghi nhan, coder phai xac nhan truc tiep tren VPS truoc lan chay dau.
- CHUA XAC MINH: hanh vi TTL chinh xac cua Django RedisCache incr tren ban dang dung (plan can ghi ro gia dinh hoac kiem chung bang test fake chua du); danh gia nay dua tren settings.py va semantics tai lieu cong khai.
- Khong co nhan xet ve dung/sai cua kien truc S1-S4; pham vi ghe nay chi la S0 nhu brief.
