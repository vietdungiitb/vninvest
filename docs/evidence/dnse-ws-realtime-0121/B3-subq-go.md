# B3 AUDIT VERDICT - DNSE-WS-REALTIME-0121 (subq-go)

- Auditor nay: `opencode-go/subq-savant-1.4-free#max` (khop system-reported: provider `opencode-go`, model `subq-savant-1.4-free`).
- Identity nhan tu brief (khong phai tu toi re-check duoc): coordinator `opencode-go/muse-ember-1.1-free`; planner `opencode-go/beam-contributor#max`; coder du kien `opencode-go/iceman-contributor-free` (highest-variant: none-available); auditor con lai `opencode/deepseek-v4.1-flash-free#max`. Plan §1 ghi identity coordinator CHUA re-check tu system-reported; do la trach nhiem cua coordinator truoc khi chon auditor (workflow §2 #9).
- Doi tuong audit: `docs/PLAN_DNSE_WS_REALTIME_0121.md` @ `21dda6eac` (HEAD luc audit = `21dda6eac`, branch `feat/dnse-ws-realtime-0121`).
- Claim: `DNSE-WS-REALTIME-0121` in-progress tren `origin/vnsc-claims` (branch + worktree khop); `claim:heartbeat` exit 0 dau phien.
- Ngay: 2026-12-19 (thu Bay, ngoai phien giao dich).
- Che do: chi doc + viet verdict; KHONG chay code moi (chua co). Khong doc verdict cua slot auditor kia (chua ton tai trong worktree tai thoi diem audit).

## Verdict: NEED_REVISION

Huong tong the dung (tai dung lib da cai, supervisor + leader lock + streams + kill-switch, tach ro phan do duoc ngoai phien). Nhung con **O1-O6 [MAJOR]** (don vi tran subscription dang dua tren gia dinh trai voi do luong that cua vnbroker; khong co consumer nao doc stream ma plan noi co; idempotency gap catch-up trich nham cho; priority `catchup` khong di qua duoc adapter trong SCOPE; leader lock thieu fencing; watchdog 180s trung nhip ping may chu) va **O7-O11 [MINOR]**.

Blocker: 0 - Major: 6 - Minor: 5.

## Bang kiem nang luc DNSEWebSocketClient (vnbroker 3.11.0)

Nguon da doc: file cai dat that trong container `vninvest-core-api` tren VPS staging (`/usr/local/lib/python3.13/site-packages/vnbroker/connector/dnse/websocket.py`, `vnbroker.__version__ = 3.11.0`, sha256 file that `2f2e58f2d2099cc1a987561c598f14efe07f4439ffdc4e1577d068434e49d931`) qua SSH read-only, doi chieu voi repo local `D:\Mujoco Projects\vnbroker` (vnbroker 3.11.0): noi dung ASCII-only trung khop 100%, chi khac ky tu non-ASCII/line-ending. Dong `:line` duoi day la cua file websocket.py 3.11.0.

| # | Plan noi (§5.1) | Bang chung that | Ket qua |
|---|---|---|---|
| 1 | endpoint `wss://ws-openapi.dnse.com.vn/v1/stream` (:80) | `WS_BASE_URL` :97 | KHOP |
| 2 | auth in-band HMAC-SHA256, nonce unix us, timestamp +-5 phut (:81) | `build_auth_message` :206-239; timestamp = unix giay :220-226; nonce us tang nghiem ngat :219-224; docstring :28-31 | KHOP |
| 3 | `PONG_DEADLINE_SECONDS = 60.0` (:82) | :102 - chi dinh nghia, KHONG duoc dung o bat ky dau (khong enforce deadline) | KHOP DINH NGHIA, KHONG ENFORCE |
| 4 | `CLIENT_PING_INTERVAL_SECONDS = 25.0` proactive (:83) | :104 + `_heartbeat_loop` :415-432 | KHOP |
| 5 | `AUTH_TIMEOUT_SECONDS = 30.0` (:84) | :100 + deadline trong `connect` :362-376 | KHOP |
| 6 | `connection_expired` sau 8h -> reconnect (:85) | :508-513 CHI log; khong set running/dong socket/goi reconnect. Reconnect that su chi xay ra khi socket dong (`ConnectionClosed` :443-448 -> `_maybe_reconnect`) | MOT PHAN (plan noi qua) |
| 7 | rate_limit tu `auth_success` co subscriptions_max, property `rate_limit()` (:86) | :482-488 luu `_rate_limit`; property :793-796 | KHOP |
| 8 | `subscribe()` validate va raise neu `len(wire) > subscriptions_max` (:87) | :672-677; `wire` = danh sach TEN KENH (:663-669), KHONG phai cap (kenh x symbol) | KHOP, nhung don vi la SO KENH |
| 9 | `_maybe_reconnect()` + `_reconnect()` backoff 2^(n-1) cap 60s, replay subs, max 5 (:88) | :737-780; max 5 :749-752; delay :754-759; replay gui truc tiep, BO QUA `subscribe()` :761-776 | KHOP |
| 10 | `_dispatch_data` phan loai theo `T` (:89) | :526-536 (data = khong thuoc CONTROL_ACTIONS :459-465) | KHOP |
| 11 | subscribe `tick` + `top_price` (:106) | alias `trade`->`tick`, `quote`->`top_price` :110-125; ten wire `{prefix}.{board}.{enc}` -> `tick.G1.json`, `top_price.G1.json` :244-281 | KHOP |

## Bang kiem citation repo (tu mo doc)

| # | Plan trich | Thuc te | Ket qua |
|---|---|---|---|
| 1 | `vnbroker_adapter.py:263-283` format `vninvest:ticks:{symbol}` (:120) | `_publish_intraday_stream` :263-283, key :271, `xadd maxlen=500 approximate` :273-281 | KHOP |
| 2 | `tasks.py:2705-2759` presence check (:146) | Presence check nam trong task `backfill_intraday_tick_system` (`data_ingest/tasks.py:2729-2762`); :2705 la docstring. `fetch_intraday_tape_history` khong co check nay | LECH KHOANG + SAI NGU CANH SU DUNG |
| 3 | `fetch_intraday_tape_history` / `_fetch_dnse_realtime_frame` (:143) | `vnbroker_adapter.py:1625` / `:304` | KHOP |
| 4 | `acquire_provider_budget` + priority catchup (:143) | `vnbroker_adapter.py:72`; `provider_budget.py:34,86` ho tro `catchup` - NHUNG adapter tape hard-code `priority='backfill'` :1599,1678 | MOT PHAN |
| 5 | circuit domain `intraday` cho tape (:143) | `fetch_intraday_tape_history` dung `acquire_probe('DNSE', domain='intraday_history')` :1663 | SAI TEN DOMAIN |
| 6 | `docker-compose.{dev,staging,prod}.yml` co `core-worker-realtime-stream` (:48) | Co trong dev/staging/prod; `command: ["worker"]`, REDIS_URL db3 | KHOP |
| 7 | Redis db3 theo compose (:97, :150) | `docker-compose.yml:75` `REDIS_URL: redis://core-redis:6379/3`; settings default db1 `settings.py:483` | KHOP (trong compose) |
| 8 | pattern metrics `core:1:metrics` (:150) | `settings.py:504-511` KEY_PREFIX `core` + Django RedisCache version 1 -> `core:1:` | KHOP |
| 9 | AC10 test labels (:241) | 3 file market_data ton tai; `test_realtime_prefetch.py` chi o `market_serving/tests/` | 1 SAI MODULE |
| 10 | AC1/AC2/AC7 `redis-cli GET` (:206,:210,:230) | Thieu `-n 3` (AC3/AC9 co `-n 3`) | SAI LENH |
| 11 | AC11 runbook `deploy/CHARTS-TEST.md` (:276) | Khong ton tai trong repo nay; runbook dung la `docs/STAGING_VPS_RUNBOOK.md` (§12 quy dinh test tren VPS) | SAI FILE |
| 12 | Lessons (:26-35) | Dung: L-002 multi-agent.md:19, L-M02 :94, L-V01 verification.md:10-21, L-V04 :73-84, L-G02 build-gates.md:19-33, L-M05/M07/M08 multi-agent-2.md:6/34/48. Sai: L-005 nam o multi-agent.md:55 (khong phai verification.md); L-B01/L-B02 nam o backend.md:6,20 (khong phai build-gates.md) | 2 SAI |
| 13 | Strategy source `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` (:5) | Ton tai, 303 dong | KHOP |

## Diem plan dung can giu

1. Tai dung `DNSEWebSocketClient` thay vi tu viet lai auth/ping/pong/reconnect: toan bo phan protocol co ban da duoc kiem chung KHOP voi ban 3.11.0 dang cai tren VPS (bang tren, dong #1-#11 tru #6).
2. Khong patch lib trong slice nay: dung, nhung phai chi ro cho bu (xem O6/O7) thay vi dua vao nang luc lib khong co.
3. `vninvest:ticks:{symbol}` tai dung dung format dang co (`vnbroker_adapter.py:263-283`) + `vninvest:depth:{symbol}` hash TTL 300s; dung `MAXLEN ~` approximate nhu writer hien tai.
4. Tai dung container `core-worker-realtime-stream` (da co o dev/staging/prod) bang `command` override; khong doi image. REDIS_URL db3 dung voi compose.
5. Kill-switch fail-closed (`DNSE_WS_ENABLED=false` -> khong WS; Redis down -> khong acquire -> idle) va rollback khong revert code.
6. Tach bach trung thuc phan ngoai phien: AC3/AC11 ghi `CHUA CHAY` + lenh tai hien; AC5 dung moc thoi gian rut ngan thay vi gia dinh soak 8h.
7. Bat buoc control case (L-V01) + test duong tinh (L-V04) cho AC1/AC4/AC7.
8. Khong log secret; AC8 co ca grep lan unit test scan log.
9. Dung resolver credential SSOT da co: `identity_access/broker_credentials.py:27` `resolve_dnse_credentials(purpose)` (S5a da xong), khop `_resolve_dnse_realtime_credentials` hien tai (`vnbroker_adapter.py:293-301`, purpose `realtime`).

## Objections

### O1 [MAJOR] - Don vi tran `subscriptions_max` dang gia dinh trai voi do luong that

Plan §5.3 (:104-105) tinh `1.9k ma x (tick + top_price) = ~3.8k streams`, `tran 100/connection => toi thieu 38 connection`, va `100 symbols x 2 channels = 200 streams => 2 connection`; §10.1 (:264) dung ket luan "khong the subscribe toan bo universe tren 1 account" de bien minh hot subset.

Bang chung nguoc:
- Client 3.11.0 chi validate `len(wire)` = **so ten kenh** (`websocket.py:663-677`), moi kenh mang danh sach symbol.
- vnbroker da do live 2026-10-09: server tinh theo **SO KENH**, khong phai cap (kenh x symbol): `1 kenh x 120 symbols = active`, `5 kenh x 100 symbols = 500 pairs = active x5` khi `cap=100` (`vnbroker/docs/PM_AUDIT_REPORT_20261009.md:98-110`, tong ket :424; `CHANGELOG.md:703,709`). Tai lieu provider cung mo ho: "200 streams/connection" vs live 100, "chua ro stream va subscription co cung don vi" (`vnbroker/docs/provider/DNSE_WEBSOCKET.md:26,195-196`).

Anh huong: neu don vi la kenh thi 100 symbols x 2 kenh = 2 kenh -> 1 connection, khong phai 2; va "khong the subscribe toan bo universe" khong duoc chung minh (chua biet tran symbol tren moi kenh). Nghien cuu sizing/so connection dang dua tren gia dinh sai don vi.

De xuat: AC2 (:210) ngoai log `rate_limit` phai do **don vi**: subscribe 1 kenh x N symbol va 2 kenh x N symbol, ghi ack/error that; sau do moi chot `DNSE_WS_MAX_SYMBOLS_PER_CONN` va ket luan universe. Ghi ro ket qua la `CHUA XAC MINH` truoc probe.

### O2 [MAJOR] - Khong co consumer nao doc Redis Streams; §5.5/§7 mo ta sai hien trang

Plan §5.5 (:121) "Consumer: XREAD truc tiep ... cho materializer/SessionFacts/whale" va §7 (:199) "Consumers (materializer, SessionFacts, whale) doc tu Redis Streams/Hash; khong goi REST cho realtime".

Bang chung:
- Quet toan repo `vninvest:ticks|vninvest:depth`: chi 1 cho GHI `vnbroker_adapter.py:271`; khong co `XREAD`/`xread` nao cho tick (chi advertising dung stream rieng: `advertising/tasks.py:114`).
- Realtime API hien tai doc Postgres `IntradayTick` chu khong doc stream: `market_serving/native_views.py:204-265` (RealtimeIntradayView, `source: intraday_tick_db`).
- Whale/SessionFacts cung doc `IntradayTick` tu DB: `signal_intelligence/tasks.py:102,131`.
- Plan khong liet ke cau noi stream -> DB/materializer trong SCOPE (§3:42-50).

Anh huong: WS chay va XADD nhung khong san pham nao nhan du lieu moi; AC3 chi chung minh stream co entry, khong chung minh "thay the dan REST". Neu de S7/S9 moi lam consumer thi phai ghi ro va sua cau chu §5.5/§7 + goal.

De xuat: neu S3 chi phat stream -> ghi "consumer se do slice X" va AC3 giu nguyen; neu S3 phai co hieu qua san pham -> them workstream bridge stream -> IntradayTick/materializer vao SCOPE (file + test) hoac enqueue task hien co.

### O3 [MAJOR] - Gap catch-up: idempotency trich nham cho; sink/merge khong dinh nghia

Plan §5.6 (:146) "Idempotency: REST tape da co presence check (`tasks.py:2705-2759`) => khong duplicate".

Bang chung:
- Presence check do nam trong Celery task `backfill_intraday_tick_system` (`data_ingest/tasks.py:2729-2762`), khong nam trong `fetch_intraday_tape_history`.
- `fetch_intraday_tape_history` (`vnbroker_adapter.py:1625-1791`) chi tra `list[dict]`; khong doc/ghi DB, khong check ton tai.
- §5.6 goi truc tiep adapter (`fetch_intraday_tape_history` / `_fetch_dnse_realtime_frame`) => presence check khong chay.
- Adapter fetch **ca ngay** giao dich cho symbol, khong phai "tu diem dut gap"; plan khong noi ghi vao dau (stream? IntradayTick?) va dedupe voi tick WS da co nhu the nao.

Anh huong: gap catch-up co the ghi trung tick (hoac khong ghi gi), va "khong duplicate" la khang dinh chua co co so.

De xuat: hoac enqueue `backfill_intraday_tick_system` (co presence check), hoac tu dinh nghia sink + dedupe key (`symbol,timestamp,price,volume` hoac stream ID) va test trung lap; ghi ro fetch full-day roi loc `ts >= gap_start`.

### O4 [MAJOR] - Priority `catchup`, domain circuit, va SCOPE khong khop code that

Plan §5.6 (:143-144) yeu cau goi tape trong budget voi `priority='catchup'` (hoac `realtime`), circuit S2 domain `intraday`, routing S4.

Bang chung:
- `fetch_intraday_tape_history` hard-code `priority='backfill'` tai `vnbroker_adapter.py:1599,1678` (khong co tham so priority trong signature :1625-1632).
- Circuit domain thuc te cua tape history la `intraday_history` (`:1663`), khong phai `intraday`.
- `vnbroker_adapter.py` KHONG nam trong SCOPE (§3:42-50) => muon truyen priority `catchup` phai sua file ngoai SCOPE.
- `provider_budget.py:34,86` co ho tro `catchup` (dung), nhung khong co duong truyen.

Anh huong: AC6 (:226) assert `acquire_provider_budget` voi domain `intraday`/`intraday_tape_history` se de xanh gia hoac do khong dung nguyen nhan; priority reserve cho catch-up khong duoc ap dung.

De xuat: them tham so `priority` (default giu 'backfill') vao adapter + claim file do, hoac ghi ro chap nhan 'backfill' va bo chu `catchup`; sua domain circuit trong plan/AC6 thanh `intraday_history` (circuit) va `intraday_tape_history` (budget).

### O5 [MAJOR] - Leader lock thieu fencing/self-termination; thoi gian takeover khong ghi

Plan §5.2 (:97-100): `SET NX EX`, TTL 30s, renew 10s; instance khac retry 15s. Khong co:
- kiem tra quyen so huu khi renew (renew mu quang co the gia han lock khong con la cua minh trong race hiem);
- hanh vi khi MAT lock (process bi treo > TTL / mat Redis tam thoi nhung van con WS): instance khac acquire va mo WS thu 2 -> 2 leader cung subscribe DNSE (duplicate tick; voi 2 connection/leader thi thanh 4 <= 10, nhung neu hot subset lon hon thi co the cham tran 10);
- thoi gian takeover: TTL 30 + chu ky retry 15 => toi da ~45s (chua ghi trong plan);
- fencing token cho stream writes de consumer loai du lieu cua leader cu.

De xuat: renew bang Lua compare value + PEXPIRE; mat lock -> dung WS ngay (dong connection); ghi `lease_value` vao metrics/payload; AC1 them case "leader bi treo > TTL -> instance kia len, leader cu tu dung".

### O6 [MAJOR] - Watchdog 180s trung nhip server ping 3 phut; diem hook chua dinh nghia

Plan §5.4 (:112): "neu > 180s khong co bat ky frame (data/control) => reconnect".

Bang chung:
- Server PING moi 3 phut = 180s (`websocket.py` docstring :34). Nguong `>180s` se false-positive o bien do (jitter/tre hong).
- Handler nguoi dung chi nhan DATA frame (`_dispatch_data` :526-536); control frame (ping/pong/auth...) di qua `_handle_message` (:467-524), KHONG toi handler. Neu supervisor cap nhat `last_message_at` trong handler thi control frames bi bo dem -> watchdog chay sai tren phien yen.
- `PONG_DEADLINE_SECONDS` khong duoc enforce trong lib (_xem bang #3) => watchdog la enforcement duy nhat, cang phai dung.

De xuat: subclass `DNSEWebSocketClient` override `_handle_message` de stamp moi frame truoc khi goi super; nguong > 240s (4 phut); test bang fake transport im lang; ghi ro metric `last_frame_age_seconds`.

### O7 [MINOR] - Proactive reconnect dung API private + ro task heartbeat

Plan §5.4 (:113) "graceful disconnect -> reconnect (lib `_reconnect` replay subs)".

Bang chung:
- `_reconnect` la method private (:743); `connect()` gan moi `_reader_task`/`_heartbeat_task` (:383-384) ma KHONG cancel task cu (chi `disconnect()` cancel :390-400) => moi lan reconnect ro 1 vong `_heartbeat_loop` (gui ping 25s mai mai tren cung socket).
- Replay trong `_reconnect` gui raw subscribe (:761-776), bo qua validate `subscriptions_max` moi.

De xuat: tao client voi `reconnect=False` (:157) va supervisor lam full restart (client moi + replay tu `dnse:ws:desired_subs`); khong goi `_reconnect` truc tiep.

### O8 [MINOR] - Lenh AC/citation sai (cau chot) 

- AC10 (:241): `market_data.tests.test_realtime_prefetch` khong ton tai; file that o `market_serving/tests/test_realtime_prefetch.py`.
- AC1 (:206), AC2 (:210), AC7 (:230): `redis-cli GET ...` thieu `-n 3` trong khi compose REDIS_URL = db3 (`docker-compose.yml:75`) va AC3/AC9 da dung `-n 3`.
- AC11 (:276): `deploy/CHARTS-TEST.md` khong ton tai trong repo nay; dung `docs/STAGING_VPS_RUNBOOK.md` §12.
- AC8 (:234): grep `(api[_-]?key|...|secret|nonce|signature)` tren diff se match ca ten env/bien (`api_secret`, `DNSE...`) => luon khong rong; can allowlist hoac chi dung unit test scan log.
- AC7 (:230): cau "khong acquire leader lock (hoac acquire nhung idle)" mau thuan voi assertion `GET dnse:ws:leader` rong/null.

### O9 [MINOR] - 2 citation Lessons sai

- L-005 trich `docs/LESSONS/verification.md` (:28) nhung L-005 nam o `docs/LESSONS/multi-agent.md:55` ("Khong tao worktree moi khi hook chua commit").
- L-B01/L-B02 trich `docs/LESSONS/build-gates.md` (:29) nhung nam o `docs/LESSONS/backend.md:6,20`.
Cac lesson con lai trong §2 deu dung heading.

### O10 [MINOR] - Lech khoi strategy rev2 (binding) khong duoc khai bao

- Strategy §8 dong S3 (:226) va Q4 (:51) giao S3 "sua vnbroker websocket heartbeat deadline + qtty"; plan §3 (:58) dat lam non-goal.
- Strategy Q5 (:52) yeu cau S3 "parse qtty, fallback quantity" khi ghi depth; plan §5.1 (:92) giu raw `qtty` va defer `quantity` sang S7.
Ly do ky thuat trong plan co the chap nhan duoc (heartbeat duoc watchdog thay, qtty giu raw khong mat du lieu), nhung phai ghi ro "deviation khoi rev2" + ly do trong plan, khong im lang. `qtty` la bay that da ghi nhan (`vnbroker/docs/provider/DNSE_WEBSOCKET.md:176-185`).

### O11 [MINOR] - Retention MAXLEN chua co co so toc do tick

Plan §5.5 (:122): MAXLEN ticks 500 / depth 1. Khong co uoc luong toc do tick hay muc lag consumer chap nhan duoc. Tham chieu: VNM 2026-12-15 ~2.628 tick/ngay (`DNSE_PRIMARY_STRATEGY_PLAN.md:98`, coordinator do, CHUA XAC MINH doc lap) => 500 entry chi la vai phut luc cao diem; consumer tre hon se mat tick am tham (`MAXLEN ~` con co the dai hon 500). De xuat: uoc luong tick/s dinh diem, chon MAXLEN tu lag toi da cho phep, them alarm `XLEN`/consumer lag, va ghi ro mat du lieu khi consumer downtime la hanh vi chap nhan hay khong.

## Tra loi nhanh 7 cau hoi trong tam

1. **Client that co du nang luc?** Co ban du: endpoint/auth/nonce/ping-pong/backoff/replay/phan loai `T` deu khop 3.11.0 dang cai (bang #1-#11). Diem yeu rev2: header capture/pooling (WS khong can; `auth_success` payload duoc luu day du vao `_capabilities`/`_rate_limit` :482-488,:788-796), heartbeat deadline khong enforce (:102), `connection_expired` chi log (:508-513). Plan bu bang watchdog (O6) + supervisor restart (O7) - dung huong, can chinh nguong/hook.
2. **Tran subscriptions:** so hoc hien gia dinh 1 subscription = 1 cap (kenh x symbol); do luong that cua vnbroker la theo SO KENH (O1). `limit_live` do bang AC2 qua log `auth_success rate_limit` (:210) - co lenh, nhung chua do don vi. `limit_live=100` KHONG lam vo thiet ke (chi giam symbols/conn theo cong thuc :105), nhung ket luan "khong the phu universe" phai do lai.
3. **Leader lock:** TTL 30s/renew 10s/retry 15s => instance khac len thay toi da ~45s (chua ghi trong plan). Khong co fencing/self-terminate => co the duplicate subscription voi DNSE khi leader cu treo nhung socket con song (O5). Voi default 2 conn/leader thi 4/10, chua cham tran, nhung khong duoc dua vao may man.
4. **Redis Streams fanout:** hien khong co consumer nao doc `vninvest:ticks:*` (O2); retention MAXLEN chua co co so toc do tick (O11). Payload: giu raw DNSE + chuan hoa toi thieu, `qtty` giu nguyen (O10 - lech rev2 Q5 vi rev2 muon S3 parse fallback `quantity`); depth hash TTL 300s.
5. **Gap catch-up:** diem noi la `fetch_intraday_tape_history` (:1625) - co circuit `intraday_history` (:1663) va budget `intraday_tape_history` priority backfill (:1678), khong phai `catchup` (O4); goi truc tiep adapter thi khong co presence check (O3); dedupe/merge voi tick WS chua dinh nghia (O3).
6. **Heartbeat + proactive 7.5h:** khong cau hinh duoc trong lib cho deadline (constant khong dung); phai boc ngoai. Watchdog phai hook `_handle_message` va nguong > 240s (O6). Proactive reconnect nen full client restart thay vi goi `_reconnect` private (O7); resubscribe tu `dnse:ws:desired_subs` + verify count = desired (:115).
7. **AC1-AC11 do duoc?** AC1/AC4/AC5/AC6/AC7/AC8/AC9/AC10 do duoc ve hinh thuc, nhung AC10 sai module, AC1/AC2/AC7 thieu `-n 3`, AC8 grep luon khop (O8). AC2/AC3/AC11 phu thuoc runtime phien - AC3/AC11 da tach dung `CHUA CHAY` + lenh; AC2 phan tick that cung phai ghi `CHUA CHAY` ngoai phien (:211 da ghi).

## CHUA CHAY / CHUA XAC MINH

- Live DNSE probe (`subscriptions_max` + DON VI, schema tick/top_price, quota header): `CHUA CHAY` - thu Bay 2026-12-19, khong phien, auditor chi doc. Lenh tai hien: plan AC2 :210.
- Soak 8h / reconnect live: `CHUA CHAY` (plan §6.4 da nhan).
- VPS runtime AC1/AC2/AC3/AC9/AC11, staging deploy: `CHUA CHAY` - day la B3 audit plan, chua co code.
- Doi chieu vnbroker deployed vs local: DA DO (version 3.11.0, sha256 deployed `2f2e58f2...`, ASCII-only content khop 100%).
- 7 muc `CHUA XAC MINH` cua plan §6 (:172-178): dong y cach tach; rieng muc 1 phai bo sung don vi (O1).

## Nguon da doc

- `docs/PLAN_DNSE_WS_REALTIME_0121.md` @ `21dda6eac` (toan bo 297 dong).
- `vnbroker` 3.11.0 `connector/dnse/websocket.py` (811 dong; container VPS + local repo) va `docs/provider/DNSE_WEBSOCKET.md`, `docs/PM_AUDIT_REPORT_20261009.md` (§11.5), `CHANGELOG.md` (grep).
- vninvest source: `market_data/vnbroker_adapter.py` (:263-283, :304-399, :1580-1827), `market_data/provider_budget.py` (:20-99), `data_ingest/tasks.py` (:2680-2779), `market_serving/native_views.py` (:204-265), `signal_intelligence/tasks.py` (:38-131), `vninvest_core/settings.py` (:475-515), `docker-compose*.yml` (REDIS_URL, core-worker-realtime-stream), `docs/LESSONS/*`, `docs/STAGING_VPS_RUNBOOK.md` §12, `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md`.
- `origin/vnsc-claims:DNSE-WS-REALTIME-0121.json` (claim in-progress).