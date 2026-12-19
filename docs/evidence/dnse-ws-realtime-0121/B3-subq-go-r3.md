# B3 AUDIT VERDICT vong 3 - DNSE-WS-REALTIME-0121 (subq-go)

- Auditor nay: `opencode-go/subq-savant-1.4-free#max` (khop system-reported: provider `opencode-go`, model `subq-savant-1.4-free`).
- Identity (coordinator da re-check tu system-reported): coordinator `opencode-go/muse-ember-1.1-free`; planner `opencode-go/beam-contributor#max`; coder du kien `opencode-go/iceman-contributor-free` (highest-variant: none-available); auditor con lai `opencode/hy4-flash-free#high`.
- Doi tuong audit r3: `docs/PLAN_DNSE_WS_REALTIME_0121.md` @ `b2a04af70` (revision B3 vong 2; HEAD luc audit = `b2a04af70`, branch `feat/dnse-ws-realtime-0121`).
- Da doc: verdict r2 cua minh `B3-subq-go-r2.md` (e32dbbfdf). KHONG doc verdict r3 cua ghe con lai (hy4) truoc khi chot.
- Claim: `DNSE-WS-REALTIME-0121` in-progress tren `origin/vnsc-claims`; `claim:heartbeat` exit 0 dau phien.
- Ngay: 2026-12-19 (thu Bay, ngoai phien). Che do: chi doc + viet verdict; KHONG chay code.
- Do lai trong phien nay tren VPS staging (SSH read-only): `realtime_stream` worker concurrency 4, `realtime_prefetch` worker concurrency 4 (queue `realtime_prefetch,realtime_scheduler`), `LLEN realtime_stream=0`, `LLEN realtime_prefetch=0`, `LLEN celery=169791`.

## Verdict r3: NEED_REVISION

Revision 2 da dong dung huong N1-N12 (queue routing co entry, beat options.queue tuong minh, queue_policy het audit-only, bridge chot queue rieng, dedupe dung `dedup_key`, guard token, metric shape, env side effect). Con **K1-K2 [MAJOR]** (AC1 command khong chay duoc trong container; `_fetch_dnse_realtime_frame` duoc dung cho catch-up nhung lai "khong gate" trong khi AC6 assert gate) va **K3-K8 [MINOR]**.

Blocker: 0 - Major: 2 - Minor: 6.

## Bang dong/mo (N1-N12 cua r2)

| # | Noi dung r2 | Trang thai r3 | Bang chung |
|---|---|---|---|
| N1 | Queue routing cho task moi khong dac ta | DONG-MOT-PHAN | §5.2:94-100 da co TASK_ROUTES entry + beat `options.queue` tuong minh + reconcile <=5 phut. Con K3: bridge duoc liet vao `realtime_stream_ingest` (queue realtime_stream) trong khi §5.2:101 chot bridge o `realtime_prefetch` |
| N2 | Bridge dung chung queue voi task WS dai han | DONG | §5.2:101: bridge tren `realtime_prefetch` (worker rieng); §7:206; do lai: prefetch worker concurrency 4. Con K3 (routing entry mau thuan) |
| N3 | Dedupe nen dung `dedup_key` co san | DONG | §5.5:122: `assign_dedup_keys`/`dedup_key`, migration 0016, presence tuple cross-source, KHONG them unique constraint 4 cot. Khop `market_data/tick_dedup.py:34-93` + `models.py:356-376` |
| N4 | Catch-up full-day hut budget | DONG-MOT-PHAN | §5.6:135: guard page/token, 1 page realtime frame neu gap <15 phut, do token con lai (AC6). Con K2: realtime frame bi tuyen bo "khong gate" |
| N5 | Session gate lam AC1/2/7 khong pass ngoai phien | DONG-MOT-PHAN | §5.3:111 chot thu tu lock-vs-session; AC1:217-218 va AC7:242 co `DNSE_WS_SESSION_ONLY=false`. AC2:222 van la lenh placeholder (K7) |
| N6 | Lenh AC chua copy-paste | MO | AC1:218 co lenh nhung khong chay duoc (K1); AC2:222 `python manage.py shell` khong `-c`; AC7:242 "chay task 60s" khong lenh (K7) |
| N7 | O1 con sot: khang dinh universe khong kha thi | DONG | §5.1:88 + §5.7:141 + §5.10:175: ket luan chi sau probe, cong thuc la tam. §10.1:278 them "Sizing chi chot sau AC2 probe" |
| N8 | Metric key shape khong nhat quan | DONG | §5.8:146-153 mot mau duy nhat; AC9:250-251 khop global |
| N9 | AC6 routing chain sai kieu | DONG | AC6:238 + §5.6:131 dung `['DNSE']` (list), khop `provider_routing.py:99-104` |
| N10 | Nang `CORE_WORKER_MEM_LIMIT` anh huong 3 service | DONG | §5.2:102 ghi ro 3 service (`docker-compose.prod.yml:167,252,290`) + kiem capacity VPS |
| N11 | Bridge contract thieu chi tiet | DONG | §5.5:122: 5s trong phien / drain 60s ngoai phien, last_id `dnse:ws:bridge:last_id:{symbol}`, SCAN discovery |
| N12 | §5.2 con cau hoi chua chot | DONG | §5.2:103 lifecycle: ket thuc khi session dong/gap khong recoverable/max retry/mat lock; release lock `finally`; ~390 task/ phien chi leader chay |

## Diem plan dung can giu o r3

1. N1 duoc xu ly dung co che: `TASK_ROUTES` sinh tu `QUEUE_DOMAIN_MATRIX`, beat `options.queue` tuong minh, ghi ro fallback `celery` cua `beat_reconcile.py:87-93` va MISSING_ROW tam thoi.
2. Bridge tach khoi queue `realtime_stream` - dung ly do dev concurrency 1.
3. Dedupe quay ve SSOT `dedup_key` + presence tuple, khong them constraint 4 cot.
4. Guard token catch-up + do token con lai trong AC6.
5. Metric key thong nhat; env side effect duoc ghi; lifecycle task co ket thuc va release lock.

## Findings moi r3

### K1 [MAJOR] - AC1 command khong chay duoc trong container (entrypoint + duong dan + env)

Plan AC1:217-218:
`docker compose run --rm -e DNSE_WS_ENABLED=true -e DNSE_WS_SESSION_ONLY=false -e REDIS_URL=redis://core-redis:6379/3 vninvest-core-api python manage.py shell -c "from market_data.tasks import run_dnse_ws_stream_task; run_dnse_ws_stream_task.delay()"`

Ba loi doc lap:
1. **Entrypoint chan role**: service `core-api` (`docker-compose.yml:56-65`) khong override entrypoint; image co `ENTRYPOINT ["/app/entrypoint.sh"]`. `docker compose run <svc> <cmd>` chi thay CMD, khong thay ENTRYPOINT. `entrypoint.sh:9` `ROLE="${1:-api}"` nhan `python`; `:31` case chi co `api|worker|beat`; `:78-81` in `ERROR: Unknown role 'python'` va `exit 1`. Thieu `--entrypoint`.
2. **Sai duong dan manage.py**: `entrypoint.sh:10` `cd /app`; Dockerfile chi copy `manage.py` -> `/app/src/manage.py` (`Dockerfile:74`). `/app/manage.py` khong ton tai.
3. **Env khong den worker**: `-e DNSE_WS_ENABLED=true ...` chi ap cho one-off container; `run_dnse_ws_stream_task.delay()` day task sang worker `core-worker-realtime-stream` (env rieng: `DNSE_WS_ENABLED` mac dinh false, `DNSE_WS_SESSION_ONLY` mac dinh true) => task thoat ngay, khong bao gio acquire lock.

Anh huong: AC1 (leader lock) khong the chung minh tren VPS nhu viet; chi con unit test fake Redis.

Fix: vi du `docker compose run --rm --entrypoint sh vninvest-core-api -c "cd /app && PYTHONPATH=/app/src python src/manage.py shell -c '...'"` va chay task **dong bo** (khong `.delay()`) trong chinh container do (de env co hieu luc), hoac `docker exec` vao worker voi env tuong ung; ghi owner + exit code. Unit test fake Redis van la duong chinh (giu).

### K2 [MAJOR] - Duong catch-up gap ngan dung `_fetch_dnse_realtime_frame` nhung lai tuyen bo "khong gate"

- §5.6:135: "uu tien `_fetch_dnse_realtime_frame` 1 page neu gap < 15 phut".
- §5.6:136: "`_fetch_dnse_realtime_frame` (adapter) giu nguyen **khong gate** ... Khong tu y them gate ngoai pham vi".
- Nhung §5.6:127-131 yeu cau catch-up qua `acquire_provider_budget` + circuit + routing, va AC6:238 assert "budget/circuit duoc goi".
- Code: `_fetch_dnse_realtime_frame` (`vnbroker_adapter.py:304`) la private, nhan `api_key, api_secret`, KHONG co budget/circuit/routing. Gate nam o caller `_fetch_intraday_frame`: circuit `acquire_probe(source, domain='realtime')` (:349) va budget `acquire_provider_budget('DNSE', domain='intraday', priority='normal')` (:364).

Anh huong: coder co the goi thang helper cho gap ngan => 1 provider call ngoai S1/S2/S4, trai quy tac cua chinh plan; AC6 (mock) se khong thay budget/circuit cho nhanh nay.

Fix: chot mot cach - (a) service boc `acquire_provider_budget` + circuit + routing TRUOC khi goi helper va ghi ro trong §5.6/AC6; hoac (b) bo helper khoi catch-up, chi dung `fetch_intraday_tape_history(priority='catchup')` (da gate) voi cap page nho. Ghi ro `_fetch_intraday_frame` la duong co gate, khong phai `_fetch_dnse_realtime_frame`.

### K3 [MINOR] - Routing bridge mau thuan: `realtime_stream_ingest` vs `realtime_prefetch`

- §5.2:96-98: them ca `market_data.tasks.run_dnse_ws_stream_task` VA `market_data.tasks.bridge_dnse_ws_ticks` vao `QUEUE_DOMAIN_MATRIX['realtime_stream_ingest']['task_routes']`. Domain nay co queue `realtime_stream` (`queue_policy.py:124-126`); `build_task_routes` map theo domain (`:218-224`) => bridge se vao `realtime_stream`, nguoc voi §5.2:101 va §5.5:122.
- Domain co queue `realtime_prefetch` la `market_serving_realtime` (`queue_policy.py:94-100`).
- Beat entry cua bridge (5s) cung can `options.queue='realtime_prefetch'`; §5.2:99 chi noi `options={'queue': 'realtime_stream'}`.

Fix: chuyen route `bridge_dnse_ws_ticks` sang `market_serving_realtime['task_routes']` va ghi ro beat entry bridge queue `realtime_prefetch`.

### K4 [MINOR] - Beat entries khong nam o `market_data/tasks.py`

§3:44 noi `tasks.py` chua "beat entries voi options={'queue': ...} tuong minh"; thuc te `CELERY_BEAT_SCHEDULE` o `vninvest_core/settings.py:545` (mau entry co `options` :548-552). Sua SCOPE cho dung file.

### K5 [MINOR] - Ghi chu healthcheck trong §13 khong co o §5.2/§11

§13:314: "O12 healthcheck container-level defer sang S9 voi follow-up named metric heartbeat (ghi §5.2/§11)". Doc §5.2 va §11: khong co cau nay. Hoac them that, hoac bo "ghi §5.2/§11".

### K6 [MINOR] - Identity §1 con ten auditor cu

§1:17 van liet ke `opencode/deepseek-v4.1-flash-free#max`; brief hien tai: auditor con lai `opencode/hy4-flash-free#high`. §1:20 giai thich deepseek mat quota nhung danh sach chua cap nhat. Cap nhat hoac ghi ro "seat thay the: hy4".

### K7 [MINOR] - AC2/AC7 van chua co lenh day du

- AC2:222: `python manage.py shell` khong `-c` (mo interactive) va thieu ngu canh container (`src/manage.py`, entrypoint - xem K1).
- AC7:242: "chay task 60s" khong lenh cu the.
Can lenh copy-paste duoc + exit code ky vong (L-V01/L-G02).

### K8 [MINOR] - §5.2:93 gop concurrency voi resource

"concurrency staging 4 (dev 1, prod 0.25 CPU/128m default)": prod concurrency thuc te la 4 (`docker-compose.prod.yml:282`, do lai staging: 4); `0.25 CPU/128m` la `cpus`/`mem_limit` (`:290-291`). Tach cau cho ro.
## CHUA CHAY / CHUA XAC MINH (r3)

- Live DNSE probe (`subscriptions_max` + DON VI, schema tick/top_price, quota): `CHUA CHAY` - thu Bay, ngoai phien, auditor chi doc. Lenh tai hien: AC2:221-223.
- Soak 8h / reconnect live: `CHUA CHAY` (plan §6.4).
- VPS runtime AC1/AC2/AC3/AC9/AC11, staging deploy: `CHUA CHAY` - chua co code.
- Hanh vi bridge 5s / task WS 6,5h tren worker that: `CHUA CHAY` - chua co code; phan tich dua tren compose/settings hien tai.
- DA DO trong phien nay: `realtime_stream` worker concurrency 4 (queue realtime_stream), `realtime_prefetch` worker concurrency 4 (queue realtime_prefetch,realtime_scheduler), `LLEN realtime_stream=0`, `LLEN realtime_prefetch=0`, `LLEN celery=169791` (con tang so voi 169476 ghi trong plan).

## Nguon da doc

- `docs/PLAN_DNSE_WS_REALTIME_0121.md` @ `b2a04af70` (toan bo 314 dong).
- `docs/evidence/dnse-ws-realtime-0121/B3-subq-go-r2.md` @ e32dbbfdf.
- `packages/core/backend/entrypoint.sh:1-82`, `packages/core/backend/Dockerfile:54-75`, `packages/core/backend/manage.py` (ton tai o host; container copy vao `/app/src/manage.py`).
- `docker-compose.yml:56-65` (core-api), `docker-compose.dev.yml:203-240,319-346`, `docker-compose.prod.yml:216-242,255-291`.
- `packages/core/backend/src/vninvest_core/queue_policy.py:1-238`, `vninvest_core/celery.py:22`, `vninvest_core/settings.py:545-552`, `service_ops/beat_reconcile.py:30-114`, `service_ops/tasks.py:1339-1351`, `vninvest_core/management/commands/check_scheduler_queue_drift.py:32-68`.
- `packages/core/backend/src/market_data/vnbroker_adapter.py:263-283,304-412,1586-1830`, `provider_budget.py:34-92`, `provider_routing.py:22,38,99-104`, `tick_dedup.py:30-93`, `models.py:334-380`.
- `packages/core/backend/src/market_serving/realtime_prefetch.py:138-148`.
- VPS staging qua SSH read-only: `vninvest-core-worker-realtime-stream`, `vninvest-core-worker-realtime-prefetch` (docker inspect env), `vninvest-core-redis` (LLEN).
- `origin/vnsc-claims:DNSE-WS-REALTIME-0121.json` (claim in-progress, branch/worktree khop).