# B3 AUDIT VERDICT vong 2 - DNSE-WS-REALTIME-0121 (subq-go)

- Auditor nay: `opencode-go/subq-savant-1.4-free#max` (khop system-reported: provider `opencode-go`, model `subq-savant-1.4-free`).
- Identity (coordinator da re-check tu system-reported): coordinator `opencode-go/muse-ember-1.1-free`; planner `opencode-go/beam-contributor#max`; coder du kien `opencode-go/iceman-contributor-free` (highest-variant: none-available); auditor con lai `opencode/deepseek-v4.1-flash-free#max`.
- Doi tuong audit r2: `docs/PLAN_DNSE_WS_REALTIME_0121.md` @ `c6312e08c` (revision B3 vong 1; HEAD luc audit = `c6312e08c`, branch `feat/dnse-ws-realtime-0121`).
- Da doc: verdict r1 cua minh `B3-subq-go.md` (ff3c41f77) + verdict r1 slot kia `B3-deepseek.md` (10e5ec2c1). KHONG doc verdict r2 slot kia (chua ton tai tai thoi diem audit).
- Claim: `DNSE-WS-REALTIME-0121` in-progress tren `origin/vnsc-claims`; `claim:heartbeat` exit 0 dau phien.
- Ngay: 2026-12-19 (thu Bay, ngoai phien). Che do: chi doc + viet verdict; KHONG chay code (chua co code).
- Nguon vnbroker: container `vninvest-core-api` VPS staging qua SSH read-only, file `connector/dnse/websocket.py` vnbroker 3.11.0 (sha256 `2f2e58f2d2099cc1a987561c598f14efe07f4439ffdc4e1577d068434e49d931`; ASCII-only khop repo local 100%).

## Verdict r2: NEED_REVISION

Revision da dong dung phan lon objection r1 cua ca hai seat (launch qua Celery task thay compose/entrypoint; canonical schema khop producer that; bridge stream->DB co trong SCOPE; leader fencing; watchdog 240s; session gate; deviation rev2 khai bao; lessons/citation sua). Con **N1 [MAJOR]** (dinh tuyen queue cho task moi khong duoc dac ta - task se roi vao default queue `celery` dang 169k backlog) va **N2-N12 [MINOR]**.

Blocker: 0 - Major: 1 - Minor: 11.

## Bang dong/mo

### Objection r1 cua subq-go (B3-subq-go.md)

| # | Noi dung r1 | Trang thai r2 | Bang chung |
|---|---|---|---|
| O1 | Don vi `subscriptions_max` gia dinh cap (kenh x symbol) | DONG-MOT-PHAN | §5.1:85 da ghi cap theo so ten kenh; AC2:201-203 them probe don vi + ghi evidence truoc khi chot sizing; §6.1:162 "truoc probe khong ket luan". Con lai N7: §5.7:129 + §10.1:258 van khang dinh "full universe khong kha thi" va §5.10:156 van tinh `floor(limit_live / channels_per_symbol)` nhu the don vi la cap |
| O2 | Khong co consumer stream; §5.5/§7 mo ta sai hien trang | DONG | §5.5:111 co bridge `bridge_dnse_ws_ticks` trong SCOPE (§3:44,46,47,49), upsert IntradayTick + dedupe; §7:187,191 dung lai "consumers doc DB nhu hien tai". Con lai N3 (dung `dedup_key` co san), N11 (N giay + last_id store chua dinh nghia), N2 (queue) |
| O3 | Idempotency gap catch-up trich nham presence check | DONG | §5.6:121-122: khong tuyen bo adapter co presence check; dedupe o sink bridge; neu dung task backfill thi enqueue task co presence check (`tasks.py:2729-2762`) |
| O4 | Priority `catchup` khong truyen duoc; circuit domain sai; SCOPE | DONG | §3:46 them `vnbroker_adapter.py` vao SCOPE cho tham so `priority`; §5.6:117-119: budget `intraday_tape_history`, circuit `intraday_history` (`vnbroker_adapter.py:1663`), routing `get_provider_chain('intraday_tape_history')` (co that: `provider_routing.py:22,38,99`). Con lai N4 (khoi luong token full-day) + N9 (chain tra `list`, AC6 ghi tuple) |
| O5 | Leader lock thieu fencing/self-terminate | DONG | §5.3:98-99: Lua compare-value + PEXPIRE, renew 0 => dong WS + dung XADD, self-stop <=10s, takeover <=45s, fencing token trong payload |
| O6 | Watchdog 180s trung nhip ping; hook | DONG | §5.4:104: override `_handle_message` (moi frame), nguong 240s. Tu kiem: 240 = 180 (ping) + 60 (pong deadline) la hop ly; khong phai 2x180 nhung co co so. Outer restart moi cycle xu ly `connection_expired` + leak heartbeat (r1 O7) |
| O7 | Proactive reconnect dung `_reconnect` private + ro task | DONG | §5.4:105: `disconnect()` + client moi + subscribe desired; AC5:214 assert heartbeat task set khong tang |
| O8 | Lenh AC/citation sai | DONG-MOT-PHAN | Module `market_serving.tests.test_realtime_prefetch` da sua (§4:69, AC10:234); `-n 3` co o AC1/AC2/AC7 (:198,202,222); runbook da sua (§11:271). Con N6 (AC1 "..." + AC2 `manage.py shell` bare), N5 (session gate), N8 (metric key shape) |
| O9 | 2 citation Lessons sai | DONG | §2:34-35: L-005 -> multi-agent.md:55-66; L-B01/L-B02 -> backend.md:6-18,20-30 |
| O10 | Lech strategy rev2 khong khai bao | DONG | §3:60 + §13:290 khai bao deviation co chu y (heartbeat watchdog thay deadline; qtty raw defer S7) |
| O11 | MAXLEN chua co co so | DONG-MOT-PHAN | §5.7:128-129 co so do that (used_memory, 186 stream keys, ~98 B/entry, max XLEN 553 - toi verify doc lap: used_memory 340.72M, 186 keys, XRANGE SSB dung field schema); exact MAXLEN + memory guard + cardinality guard. Con §6.8 (tick rate dinh) la CHUA XAC MINH co chu dich |

### Objection r1 cua seat deepseek (B3-deepseek.md, da doc)

| # | Noi dung r1 | Trang thai r2 | Bang chung |
|---|---|---|---|
| O1 | Launch path entrypoint khong nhan role | DONG | §3:61 khong sua compose/entrypoint; §5.2:89-94 chay qua Celery task co san tren queue `realtime_stream` |
| O2 | Compose deny-list ngoai claim | DONG | Compose khong con trong SCOPE/claim (§3:61); claim hien tai van `denyExemptions: []` |
| O3 | Gap catch-up khong dung API/gate | DONG | Nhu bang tren (subq O4/O3): adapter priority param trong SCOPE, domain dung, sink dedupe. Con N4 |
| O4 | Hai schema khong tuong thich tren cung stream | DONG | §5.5:110 chot canonical schema giong writer hien tai `{symbol,timestamp,time,price,volume,side,match_type}` + `source`/`leader_fence` additive, bo `ts`/`raw`. Kiem doc lap live: XRANGE `vninvest:ticks:SSB` tra dung 7 field do, `timestamp=2026-12-08T14:28:14+07:00` |
| O5 | Redis capacity/retention | DONG | §5.7:128-130: memory guard 512MB, max stream keys 200, exact MAXLEN, uoc luong hot subset ~5MB. So do that staging da co (minh verify lai mot phan). Luu y guard dung `used_memory` toan instance (peak tung 1.43G tren cgroup 1GiB) la fail-safe chap nhan duoc |
| O6 | Leader lock fencing/deploy split-brain | DONG | Nhu subq O5 + §5.3:99 deploy sequence, khong scale replica |
| O7 | Khong co session gate / maintenance reconnect | DONG | §5.4:106 session gate `DNSE_WS_SESSION_ONLY` default true (helper that `realtime_prefetch.py:138`), jitter ±10% (:105), max retry theo phien |
| O8 | Mo ta sai behavior vnbroker 3.11.0 | DONG | §5.1:81-87 sua dung het: PONG khong enforce, connection_expired chi log, connect leak task (=> full restart), cap theo ten kenh, callback non-blocking qua queue. Khong con tuyen bo lib `_reconnect` dung truc tiep |
| O9 | AC khong copy-paste duoc; config contract | DONG-MOT-PHAN | §5.10 co bang env day du; AC10 module dung; AC4 co lenh `manage.py test`. Con N6/N5/N8 |
| O10 | Runbook khong ton tai + health contract sai | DONG | §11:271-272: dung `docs/STAGING_VPS_RUNBOOK.md` §12; health chi `{status,package,timestamp,request_id}` (khong commit) => verify bang git log VPS + code-presence nhu S4 |
| O11 | Auth wiring/secret proof thieu | DONG | §5.8:135: resolver -> `DNSEConfig`, None => idle + log throttle 60s + metric, re-resolve moi reconnect; AC8:225-227 test theo GIA TRI + positive control |
| O12 | Resource/health/queue-policy evidence | DONG-MOT-PHAN | §5.2:92-93 ghi concurrency/resource va yeu cau env; `queue_policy.py` vao SCOPE de audit legacy (§3:51). Chua co container healthcheck (plan dua vao metric heartbeat) - chap nhan duoc neu B9 dung logs + heartbeat; con N1 (routing) va N10 (env global) |
| O13 | Lessons mis-citation | DONG | §2:34-35 dung file/topic thuc |

## Findings moi r2 (do revision tao ra hoac con sot)

### N1 [MAJOR] - Dinh tuyen queue cho task moi khong duoc dac ta: task se roi vao `celery` (169k backlog)

- Plan §5.2:92 noi task `run_dnse_ws_stream_task` chay tren queue `realtime_stream`, beat enqueue `ensure-dnse-ws-stream-60s` moi 60s. Nhung:
  - `vninvest_core/celery.py:22` dat `task_default_queue = 'celery'`; `TASK_ROUTES` chi sinh tu `QUEUE_DOMAIN_MATRIX` (`vninvest_core/queue_policy.py:218-238`), hien KHONG co entry cho `market_data.tasks.run_dnse_ws_stream_task` hay `bridge_dnse_ws_ticks`.
  - Staging do 2026-12-19: `LLEN celery = 169476` (minh do doc lap; con tang), `LLEN realtime_stream = 0`. Task khong route se nam sau backlog nay.
  - Beat entry: `service_ops/beat_reconcile.py:87-93` - neu khong co `options.queue` va khong co `SCHEDULER_QUEUE_MAP` entry thi PeriodicTask.queue = `celery`. Plan khong ghi beat entry YAML.
  - Plan §3:51 dua `queue_policy.py` vao SCOPE chi de "ghi chu legacy ... non-goal sua behavior" => mau thuan voi yeu cau task chay tren `realtime_stream`.
- Fix (1-2 dong): them vao `QUEUE_DOMAIN_MATRIX['realtime_stream_ingest']['task_routes']` hai task moi va `periodic_tasks` (hoac `options: {'queue': 'realtime_stream'}` cho moi beat entry + moi `.delay()`), va khai queue_policy.py la file sua that (bo chu non-goal). Luu y: PeriodicTask row se duoc `reconcile_beat_schedule_ssot` tu tao trong <=5 phut (`service_ops/tasks.py:1339-1351`), nen `check_scheduler_queue_drift.py:53-58` se bao MISSING_ROW tam thoi - ghi ro.

### N2 [MINOR] - Bridge task dung chung `realtime_stream` voi task WS dai han: starve o dev, phai chot queue

- Concurrency hien tai (do/xac minh): dev `1` + pool solo (`docker-compose.dev.yml:333-334`), staging `4` (docker inspect `vninvest-core-worker-realtime-stream`: `CELERY_CONCURRENCY=4`, mem 2 GiB, 0.25 CPU), prod `4` (`docker-compose.prod.yml:282`), prod mem_limit mac dinh `128m`/`cpus 0.25` (`:290-291`).
- Task WS dai 6,5h chiem 1 slot. O dev (1 slot) moi task khac tren `realtime_stream` - ke ca bridge - khong bao gio chay trong phien. Plan §5.2:93 noi "khong co task khac tren queue realtime_stream" nhung §5.5:111 lai them bridge vao queue do ("hoac realtime_prefetch").
- Fix: chot bridge tren `realtime_prefetch` (co worker rieng: `docker-compose.dev.yml:216`, `docker-compose.prod.yml:242`) hoac queue rieng; ghi ro lua chon.

### N3 [MINOR] - Dedupe nen dung `dedup_key` co san, khong them unique constraint 4 cot

- Model da co `dedup_key` + partial unique `uniq_intraday_tick_dedup_key` (`market_data/models.py:356-376`), SSOT builder `market_data/tick_dedup.py:34-93`, migration `0016_intradaytick_dedup_key_and_more.py`.
- Plan §5.5:111 + §5.6:121 de xuat unique constraint `(symbol,timestamp,price,volume)`. Van de:
  - comment `models.py:356` ghi ro key gom `seq_in_key` de "chong nuot lenh trung giay" - 4-tuple se nuot 2 lenh that cung giay/gia/volume;
  - them unique constraint tren bang lon phai dedupe du lieu truoc (migration rui ro), trong khi dedup_key da lam dung viec nay;
  - `build_dedup_key` gom `source` (`tick_dedup.py:52-53`) => WS `dnse_ws` vs REST `dnse_system` sinh key KHAC nhau: "dedupe cross-source" khong tu dong co.
- Fix: bridge dung `assign_dedup_keys`; neu can dedupe cross-source thi loc presence theo tuple truoc insert (khong them constraint); ghi ro.

### N4 [MINOR] - Catch-up full-day tieu budget nhieu, co the hut can bucket `trades`

- `_fetch_dnse_raw_trades` acquire 1 token MOI PAGE (`vnbroker_adapter.py:1599`), fallback `q.intraday(get_all=True)` cung acquire (`:1678`). Full-day tape cua symbol thanh khoan = nhieu chuc page.
- Priority `catchup` la protected: Lua chi doi `tokens >= req`, KHONG giu reserve (`provider_budget.py:86-92`) => catch-up co the hut ve 0; REST realtime priority `normal` cung sub-bucket `trades` (`provider_budget.py:37-42`, `vnbroker_adapter.py:364`) bi doi.
- Plan (`DNSE_WS_GAP_CATCHUP_MAX_SYMBOLS=20`) khong uoc luong token/cycle.
- Fix: cap page/token moi cycle; voi gap ngan uu tien `_fetch_dnse_realtime_frame` 1 page (co budget/circuit qua caller); do budget that thu Hai.

### N5 [MINOR] - Session gate lam AC1/AC2/AC7 khong the pass ngoai phien nhu viet

- `DNSE_WS_SESSION_ONLY` default `true` (§5.10:146); helper `_session_window_open` false ngoai T2-T6 08:30-15:30 (`market_serving/realtime_prefetch.py:138-148`).
- AC7:221-223 yeu cau `DNSE_WS_ENABLED=true` => "leader acquire + auth"; ngoai phien task thoat ngay (§5.2:94) => FAIL ngoai phien. AC2:202 tuong tu. AC1:197-199 chua dinh nghia thu tu lock vs session check.
- Fix: ghi ro AC1/2/7 chay trong phien hoac set `DNSE_WS_SESSION_ONLY=false`/mock clock; chot thu tu lock-vs-session trong §5.2.

### N6 [MINOR] - Lenh AC chua copy-paste duoc

- AC1:198 con placeholder `...` trong `manage.py shell -c "..."`.
- AC2:202 `python manage.py shell` khong kem lenh (mo interactive).
- AC8:226 `<sample-secret-value>` la placeholder.
- Fix: lenh day du + owner + exit code ky vong (L-V01).

### N7 [MINOR] - O1 con sot: van khang dinh universe khong kha thi; cong thuc van theo cap

- Client `subscribe()` chi so `len(wire)` = so ten kenh (`websocket.py:663-677`); vnbroker da do live 2026-10-09 ket luan server tinh theo so KENH (`vnbroker/docs/PM_AUDIT_REPORT_20261009.md:98-110,424`; `CHANGELOG.md:703,709`).
- §5.7:129 ("Full universe khong kha thi do conn limit") va §10.1:258 van khang dinh truoc probe, trai voi §6.1:162 ("truoc probe khong ket luan").
- §5.10:156 `DNSE_WS_MAX_SYMBOLS_PER_CONN = floor(limit_live / channels_per_symbol)` van tinh nhu don vi la cap.
- Fix: cau dieu kien theo ket qua AC2 probe; khong khang dinh truoc.

### N8 [MINOR] - Metric key shape khong nhat quan

- §5.4:104: `last_frame_age_seconds:{symbol?}` hoac global; §5.8:134 va AC9:230: mot key `core:1:metrics:dnse_ws:last_frame_age_seconds`.
- Fix: chot 1 dang (de xuat global + suffix symbol tuy chon) va ghi trong §5.8 + AC9.

### N9 [MINOR] - AC6 routing chain sai kieu du lieu

- AC6:218 assert chain `('DNSE',)`; `get_provider_chain` tra `list[str]` (`market_data/provider_routing.py:99-104`) => `['DNSE']`.
- Fix: sua wording/assert.

### N10 [MINOR] - Nang `CORE_WORKER_MEM_LIMIT` anh huong 3 service prod

- `CORE_WORKER_MEM_LIMIT` dung o `docker-compose.prod.yml:167,252,290` (3 service worker). Plan §5.2:93 noi "coordinator dieu chinh env VPS" nhung khong ghi side effect.
- Fix: ghi ro hoac override rieng cho realtime-stream; kiem capacity VPS truoc.

### N11 [MINOR] - Bridge contract thieu chi tiet

- "moi N giay" chua chot N; last_id per consumer luu o key nao chua dinh nghia (crash => replay tu 0 hoac mat tick); stream discovery (`SCAN vninvest:ticks:*`) chua noi; bridge chay 24/7 hay chi trong phien de drain.
- Fix: chot N, key `dnse:ws:bridge:last_id:{symbol}`, discovery, che do drain ngoai phien.

### N12 [MINOR] - §5.2:94 con cau hoi chua chot

- Plan tu viet: "thoat truoc beat tiep theo?" - chua tra loi. Voi task 6,5h, beat se enqueue ~390 task trong phien (vo hai vi lock nhung phai ghi ro); chua co quy tac ket thuc task (session dong / gap / max retry) va release lock khi ket thuc.

## CHUA CHAY / CHUA XAC MINH (r2)

- Live DNSE probe (`subscriptions_max` + DON VI, schema tick/top_price, quota): `CHUA CHAY` - thu Bay, ngoai phien, auditor chi doc. Lenh tai hien: AC2:201-203.
- Soak 8h / reconnect live: `CHUA CHAY` (plan §6.4).
- VPS runtime AC1/AC2/AC3/AC9/AC11, staging deploy: `CHUA CHAY` - chua co code, day la B3.
- Hanh vi launch qua Celery (task dai han tren `realtime_stream`, bg bridge): `CHUA CHAY` - phan tich tinh tren compose/settings hien tai, chua co code de chay.
- DA DO doc lap trong phien nay: vnbroker deployed 3.11.0 (version, sha256, ASCII-only content khop local); staging Redis `used_memory=340.72M`, `maxmemory=0`/noeviction, db3 `DBSIZE=73545`, 186 key `vninvest:ticks:*`, `XRANGE vninvest:ticks:SSB` = `{symbol,timestamp=2026-12-08T14:28:14+07:00,time,price,volume,side,match_type}`, `LLEN realtime_stream=0`, `LLEN celery=169476`; staging worker `CELERY_CONCURRENCY=4`, `CELERY_QUEUES=realtime_stream`, mem 2 GiB, 0.25 CPU.

## Nguon da doc

- `docs/PLAN_DNSE_WS_REALTIME_0121.md` @ `c6312e08c` (toan bo 292 dong).
- `docs/evidence/dnse-ws-realtime-0121/B3-subq-go.md` @ ff3c41f77; `B3-deepseek.md` @ 10e5ec2c1.
- vnbroker 3.11.0 `connector/dnse/websocket.py` (container VPS + local repo); `docs/provider/DNSE_WEBSOCKET.md`, `docs/PM_AUDIT_REPORT_20261009.md` (§11.5), `CHANGELOG.md`.
- vninvest source: `vninvest_core/celery.py:22`, `vninvest_core/queue_policy.py:114-238`, `vninvest_core/settings.py:513-552`, `service_ops/beat_reconcile.py:30-114`, `service_ops/tasks.py:1339-1351`, `vninvest_core/management/commands/check_scheduler_queue_drift.py:32-68`, `market_data/models.py:334-380`, `market_data/tick_dedup.py:30-93`, `market_data/provider_routing.py:22,38,99-104`, `market_data/provider_budget.py:34-92`, `market_data/vnbroker_adapter.py:263-283,304-412,1586-1830`, `market_serving/realtime_prefetch.py:138-148`, `market_serving/native_views.py:204-265`, `signal_intelligence/tasks.py:102,131`, `data_ingest/tasks.py:2700-2799`, `identity_access/broker_credentials.py:27`.
- Compose: `docker-compose.yml`, `docker-compose.dev.yml:319-346`, `docker-compose.staging.yml:82-103`, `docker-compose.prod.yml:167,242,252,255-291`.
- Staging VPS (SSH read-only): container `vninvest-core-api` (vnbroker 3.11.0), `vninvest-core-redis` (INFO memory, DBSIZE, SCAN, XRANGE, LLEN), `vninvest-core-worker-realtime-stream` (docker inspect env/resources).
- `origin/vnsc-claims:DNSE-WS-REALTIME-0121.json` (claim in-progress, branch/worktree khop).