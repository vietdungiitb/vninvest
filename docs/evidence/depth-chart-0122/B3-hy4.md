# B3 AUDIT VERDICT — DEPTH-CHART-0122 (S7)

- Auditor: `opencode/hy4-flash-free#high` — doc lap, CHI DOC + chay kiem chung; KHONG sua source.
- Identity khai (theo brief): coordinator `opencode-go/muse-ember-1.1-free` · planner `opencode/subq-savant-1.4-free#max` · coder du kien `opencode-go/subq-savant-1.4-free#max` · auditor con lai `opencode/deepseek-v4.1-flash-free#max`. KHONG doc verdict slot kia truoc khi chot file nay.
- Object: `docs/PLAN_DEPTH_CHART_0122.md` @ HEAD `9f4d379b5c95479180b61d1e1291b9e7b25cb080` (worktree `D:\Mujoco Projects\wt\depth-chart-0122`, branch `feat/depth-chart-0122`). Commit cua plan: `9f4d379b5` (325 dong moi, khong co commit khac trong nhanh).
- Ngay: 2026-12-19. Heartbeat dau phien: `node scripts/coord-claim.cjs heartbeat --slice DEPTH-CHART-0122` => RC 0.
- Pham vi: 7 trong tam ky thuat theo brief; tu mo moi file:line, khong tin bao cao va khong suy dien tu ten file.

## Verdict: AGREE + reservation

0 blocker + 0 major. Plan dung ky thuat, tu kiem chung duoc, co AC do duoc va fail-before ro rang (L-V04). Cho phep code tiep (B5/B6) voi 1 reservation cao (R-A) va 2 reservation nho (R-B, R-C) — chi tiet o cuoi.

## Bang kiem citation / mapping (tu mo, file:line that)

| # | Trich dan trong plan | File:line that da doc | Ket luan |
|---|---|---|---|
| 1 | Depth hash + TTL 300 (`plan:50-52,73`) | `market_data/dnse_ws_stream.py:389-392` (`hset(depth_key, mapping=...)` + `expire(depth_key, 300)`) | KHOP |
| 2 | Meta writer `symbol/source/leader_fence/updated_at` ISO UTC (`plan:54`) | `dnse_ws_stream.py:834-839` (`datetime.now(dt_timezone.utc).isoformat()`) | KHOP |
| 3 | Flatten top_price bang `str(v)` -> Python repr (`plan:55-56,188,200`) | `dnse_ws_stream.py:840-842` (`out[str(k)] = str(v)`) | KHOP |
| 4 | Dieu kien ghi: payload co dict `top_price`/`topPrice` (`plan:58,295`) | `dnse_ws_stream.py:830-833,859-863` | KHOP |
| 5 | Redis URL dung chung S3/S7 (`plan:53,75`) | `dnse_ws_stream.py:214-217`; `vninvest_core/settings.py:483` (`redis://localhost:6379/1` default) | KHOP |
| 6 | Staging db 3 (`plan:53,76,232`) | `docker-compose.yml:75,116,151` (`REDIS_URL: redis://core-redis:6379/3`); `PLAN_DNSE_WS_REALTIME_0121.md:228,246` (`redis-cli -n 3`) | KHOP |
| 7 | Gap threshold 60s lam can cu stale (`plan:197`) | `settings.py:491` (`DNSE_WS_GAP_THRESHOLD_SECONDS=60`) | KHOP |
| 8 | View hien tai tra 7 khoa, 200, empty (`plan:62,77`) | `market_serving/native_views.py:967-987` (class :967, `get` :975-987) | KHOP |
| 9 | Route + auth + PAT scope (`plan:63,78`) | `market_serving/urls.py:40`; `native_views.py:973,976-977`; `docs/system-design/07-API-SPEC/07.02-danh-muc-api.md:1327` | KHOP |
| 10 | Consumer `useOrderBook` poll 5s (`plan:64,79`) | `packages/web/src/components/workstation/hooks/useOrderBook.js:19,28-30,43-50` (`intervalMs=5000`) | KHOP |
| 11 | Widget doc price/volume/spread/timestamp/data_quality/is_mock (`plan:64,79,164-171`) | `StockOrderBookWidget.jsx:58-91` (bids/asks/price/volume), `:154-161` (badge `data_quality==='unavailable' || is_mock`), `:163-168` (spread `typeof === number`), `:169-173` (`new Date(timestamp)` + `Asia/Ho_Chi_Minh`) | KHOP |
| 12 | Level shape `{price, volume, orders?}`, orders khong render (`plan:66,80,171`) | `StockOrderBookWidget.test.jsx:10-24` (fixture co `orders`), `StockOrderBookWidget.jsx:86-123` (chi `price`/`volume`) | KHOP |
| 13 | `withNote` bo note BE khi snapshot truthy (`plan:169`) | `packages/web/src/lib/chartEnterpriseBinding.js:13-21,32-43` (map ra `{symbol,bids,asks,spread,timestamp}`; khong doc `data_quality`/`note` BE) | KHOP |
| 14 | `bid`/`offer` + `qtty` (khong phai `quantity`) (`plan:82,199`) | site-packages `vnbroker/connector/dnse/services/market_service.py:204-206` (docstring: "server gui `bid[].qtty` / `offer[].qtty` ... Map sang `quantity` se **im lanh tra 0**") | KHOP; luu y day la REST `/price/{symbol}/quotes`, KHONG phai WS `top_price` (xem R-A) |
| 15 | qtty defer S7, fallback quantity (`plan:57,81`) | `docs/PLAN_DNSE_WS_REALTIME_0121.md:60,87`; `DNSE_PRIMARY_STRATEGY_PLAN.md:52` (Q5) | KHOP |
| 16 | Fail-closed convention HTTP 200 rong (`plan:43,201`) | `native_views.py:979-987` (`Response({... 'data_quality':'unavailable','note':'orderbook_not_available'})`, khong set status) | KHOP |
| 17 | Module-level redis client + reset pattern (`plan:202`) | `market_data/vnbroker_provider_health.py:161-188` (`_redis_url`, `_get_redis_client` double-check lock, `_reset_redis_client`) | KHOP (plan doi 2s -> 1s co chu dich) |
| 18 | Regression files ton tai (`plan:83,236`) | `tests/test_workstation_endpoints.py`, `market_serving/tests/test_dot2_honest_contract.py`, `tests/test_w0_6_data_honesty.py`, `market_data/tests/test_dnse_ws_stream_prodpath.py` — deu co that | KHOP |
| 19 | Flag chua ton tai truoc slice (can them) | grep toan repo: `DEPTH_CHART_WS_ENABLED` chi xuat hien trong `PLAN_DEPTH_CHART_0122.md` + `DNSE_PRIMARY_STRATEGY_PLAN.md:227` — dung vi T1 se them | KHOP |
## Ket luan theo 7 trong tam (brief)

### 1. SSOT dau vao + decode `str(v)` (plan:46-58, 188, 200, 296)

Writer xac nhan: `dnse_ws_stream.py:830-842` tao `out` voi 4 meta field roi flatten `top.items()` bang `out[str(k)] = str(v)`. Voi level list/dict, `str(v)` la **Python repr** (`"[{'price': 100000, 'qtty': 500}]"`), khong phai JSON — plan nhan dung.

Tu chay probe decode chain (`json.loads` -> `ast.literal_eval` -> raw) tren 4 mau trong phien nay (temp script ngoai repo, da xoa):

| Mau | Ket qua |
|---|---|
| `[{'price': 100000, 'qtty': 500}]` | `literal_eval` -> list dict dung |
| `[{'price': 100000, 'qtty': 500, 'note': "it's ok", 'flag': True, 'x': None}]` | `literal_eval` -> dung; **khong** bi pha boi dau nhay don, `True`, `None` |
| `[{"price": 100000, "qtty": 500}]` (JSON that) | `json.loads` -> dung |
| `[{'price': ..., 'raw': nan}]` (token khong phai literal) | ca 2 that -> fallback raw string => cap bi bo (fail-closed) |

`ast.literal_eval` chi nhan literal, khong thuc thi code — nhan dinh D5 (`plan:200`) dung. Khong co counter-example trong cach flatten lam decode sai **gia tri price/qtty so**; truong hop `nan`/im lanh roi vao nhanh bo cap, khong sinh so 0. Ket luan: dung, khong objection.

### 2. Frame phang / khong co structure level (plan:58, 294-295, 126)

`dnse_ws_stream.py:831-833`: `top = payload.get('top_price') or payload.get('topPrice')`; `if not isinstance(top, dict): return None` => khong ghi hash. S7 doc `hgetall` tra `{}` => `test_missing_key_unavailable` (AC2, `plan:93`) tra unavailable — **dung**.

Neu `top_price` LA dict nhung phang (vd `{'bidPrice1': ..., 'askPrice1': ...}` thay vi `{'bid': [...], 'offer': [...]}`), S3 van ghi cac field flatten, nhung bang side cua plan (`plan:187`) khong nhan dang `bidPrice1` => `orderbook_invalid_payload`. Day la **gap cua S3/schema nguon**, KHONG phai gap cua S7: plan ghi ro R1/R2 (`:294-295`), `CHUA XAC MINH` (`:303`), va AC9 (`:126`) yeu cau `CHUA CHAY` + evidence hash that + "bao coordinator S3 gap (S7 KHONG sua writer)". Phan dinh scope chinh xac, co co che phat hien. Khong objection; xem R-A.

### 3. Mapping side/level + qtty -> volume (plan:187, 190-192, 199)

- Side keys `bid|bids|buy|buys` / `ask|asks|offer|offers|sell|sells` (case-insensitive) phu hop voi bang chung that `market_service.py:204-206` (`bid[].qtty` / `offer[].qtty`) va chien luoc F4/Q5 (`DNSE_PRIMARY_STRATEGY_PLAN.md:40,52`) — F4 ghi ro WS docs cung dang `bid[].qtty`/`offer[].qtty`.
- `qtty` uu tien, `quantity` chi fallback khi **vang mat** (`plan:190,198`), khong fallback khi `qtty` hong — khop y dinh S3 (`PLAN_DNSE_WS_REALTIME_0121.md:60,87`) va ca test AC4 (`:107-109`).
- Validate price/qty > 0 huu han, bo cap thay vi giả 0 — dung nguyen tac L-V04.

Luu y nho: `market_service.py:204-206` la REST lich su `/price/{symbol}/quotes`; tai lieu WS `DNSE_WEBSOCKET.md:169-201` duoc chien luoc F4 trich dan **khong co trong goi vnbroker da cai** (khong tim thay file `.md` nao trong site-packages) — khong the tu kiem chung tai day, nhung F4 da ghi nhan dang cu the va plan khong gia them field nao khac. Xem R-A.

### 4. Response shape 7 khoa + consumer (plan:41, 118-120, 159-183)

View hien tai `native_views.py:979-987` tra đung 7 khoa. Consumer doc:
- `StockOrderBookWidget.jsx:58-91` chi `bids/asks` level `price`/`volume`; `orders` co trong fixture test nhung widget khong render — plan khong phat `orders` la dung (`:66,171`).
- Badge `:154-161` chi kich hoat khi `data_quality==='unavailable' || is_mock`. Response 7 khoa khong co `is_mock` => undefined/falsy; `data_quality='realtime'` khong kich badge — **khong doi hanh vi FE**, nhan dinh plan dung.
- `spread` `:163-168` chi render khi `typeof === number`; `timestamp` `:169-173` parse `new Date()` voi `Asia/Ho_Chi_Minh`.
- `chartEnterpriseBinding.js:13-21,32-43` map ra snapshot 5 truong, bo qua `data_quality`/`note` BE — plan mo ta dung (`:169`).

Khong co field consumer nao bi sot. AC7 field-by-field la du. Khong objection.

### 5. Stale 60s + timestamp tuong lai (plan:94-98, 197)

- `updated_at` duoc ghi `datetime.now(dt_timezone.utc).isoformat()` (`dnse_ws_stream.py:838`) => ISO co `+00:00`; `new Date(...)` doc dung, FE doi sang ICT (verified o muc 4).
- Nguong 60s co co so `settings.py:491` gap threshold 60s; TTL 300 chi backstop (`:392`) — plan phan biet dung (`:197`). Ngoai phien hash con <=300s nhung age >60 => unavailable (fail-closed) — dung.
- Tuong lai xa > nguong => unavailable (`test_far_future_timestamp_unavailable` `:97`); trong nguong => clamp age 0. Nhanh loai du 4 ca (stale / trong nguong / tuong lai / thieu-parse).
- Nhip top_price thật **chua do** — plan ghi ro `CHUA XAC MINH` (`:303`) va cho env-tunable. Khong objection; day la ly do R-A can AC9.

### 6. Taxonomy fail-closed 4 loai, HTTP 200 (plan:43, 92-114, 201)

View cu tra HTTP 200 mac dinh, khong set status, voi `data_quality='unavailable'`, `note='orderbook_not_available'` (`native_views.py:979-987`). 4 loai moi (`orderbook_not_available` / `orderbook_stale` / `orderbook_invalid_payload` / `orderbook_redis_unavailable`) deu giu 200 + `unavailable` + bids/asks rong — **khung khong co exception nao doi status** theo plan (T2/T3 duoc yeu cau nhu vay). Khong xung dot voi convention repo (grep `orderbook_*` chi thay note cu tai `:986`).

AC5 bat `redis.ConnectionError` **va** `OSError`, log khong chua secret — phu hop D7. AC6 field-by-field parity + assert khong goi `hgetall` khi flag off — kiem chung duoc bang test. Khong objection.

### 7. Redis client, timeout 1s, db staging (plan:202, 230-232)

- `settings.REDIS_URL` default db1 (`:483`), compose staging override db3 (`docker-compose.yml:75,116,151`), evidence S3 dung `redis-cli -n 3` (`PLAN_DNSE_WS_REALTIME_0121.md:228,246`). Plan ghi db 3 **dung**.
- D7 `redis.from_url(... socket_connect_timeout=1, socket_timeout=1, decode_responses=True)` khop pattern `vnbroker_provider_health.py:161-188` (pattern dung 2s; plan chon 1s co chu dich, khong xung dot). Khong dung Django cache vi KEY_PREFIX `core` doi key — dung (cung ly do da ghi trong B3 provider-budget).
- Integration test gate `DEPTH_CHART_REDIS_INTEGRATION=1`, seed `ZZTEST` + `EXPIRE 60`, `finally DEL`, khong cham symbol that (`:90,232`) — an toan. Khong objection.
## Diem dung can giu (khong duoc sua sai khi code)

1. **SSOT la S3 writer, khong phai docs DNSE**: `dnse_ws_stream.py:830-842` la nguon that; tu do suy them field (vd `bidPrice1`) se vi pham R1/§10 `:303`.
2. **`str()` => Python repr, decode `json.loads` -> `ast.literal_eval` -> raw**: da probe that o muc 1; giu thu tu fallback va tinh chat fail-closed cua `literal_eval`.
3. **Doi scope S3/S7**: writer khong bi sua (`:140`); neu schema phang/S3 khong ghi hash thi bao coordinator, khong them workaround o view (Rule 12 tuong duong cua repo nay).
4. **7 khoa response, khong them `is_mock`/`source`/`age_seconds`** (AC7 `:119`) — FE badge da phu thuoc vao su vang mat cua `is_mock`.
5. **Flag-off giu nguyen van code** `native_views.py:979-987` (D1 `:196`) — parity theo cau truc + test field-by-field, khong viet lai nhanh legacy.
6. **Fail-closed khong 500, khong REST fallback, khong mock** (D6/D8 `:201-203`) — moi nhanh loi deu `200 + unavailable`.
7. **db 3 lay tu REDIS_URL compose, khong hardcode 1** — neu test override settings thi reset client (pattern `:185-191`).

## Reservation (can dong o stage nao)

| ID | Muc | Noi dung | Ai dong / stage |
|---|---|---|---|
| R-A | CAO | Schema live `top_price` va nhip tick **chua do** ( weekend 2026-12-19, ngoai phien ). AC1 test dung hash **gia dinh** `bid`/`offer`; neu payload that phang hoac ten khac, S7 se tra `unavailable` hop le ve fail-closed nhung vo dung ve chuc nang. Plan da ghi R1/R2/CHUA XAC MINH va AC9 de phat hien — khong chua merge, nhung **cam** claim "production correctness" truoc AC9. | Coordinator + coder, **B9/AC9 post-deploy** 2026-12-21 09:00 ICT (hoac phien gan nhat); neu mismatch => ghi `CHUA CHAY` + hash scrub + bao S3 gap, khong sua writer trong slice nay. |
| R-B | nho | `plan:182` ghi `data_quality` partial la `'realtime' (hoac partial)` — khong co gia tri duy nhat; AC4 `test_partial_side_served` (`:111`) chi assert note, khong assert `data_quality`. FE khong bi anh huong (chi so sanh `'unavailable'`), nhung hop dong kick ro rang. | Coder o B6: chon 1 gia tri (de xuat `'realtime'` + `note='dnse_ws_top_price_partial'`) va them assert vao `test_partial_side_served`; B8 verify. |
| R-C | nho | Decode fallback raw cho token khong literal (vd `nan`) da probe that; plan co AC4 `qtty='abc'` nhung chua co test cho **nested non-literal**. Nhanh bo cap la fail-closed nen khong sao, nhung nen khoa bang 1 test am tinh. | Coder o B6 them 1 case vao bang AC4 (`:101-109`); B8 verify. |

## Kiem chung doc lap da chay trong phien nay

- `git rev-parse HEAD` = `9f4d379b5c95479180b61d1e1291b9e7b25cb080`; `git status --short --branch` = `## feat/depth-chart-0122` (sach).
- `node scripts/coord-claim.cjs heartbeat --slice DEPTH-CHART-0122` => RC 0.
- `python` decode probe 4 mau (ket qua o muc 1) — chay temp script ngoai repo, da xoa, khong gam source/worktree.
- Khong chay code/test cua slice (object la plan, B3 chi doc + verify citation). Moi so lieu tren deu tu file:line that da mo, khong suy dien.

## Ket luan

**AGREE + reservation** — cho phep mo claim/code (B5/B6). Khong co blocker/major can sua plan. R-A phai duoc dong bang AC9 truoc khi cong bo production; R-B/R-C la cac sua nho trong B6, khong chan merge. Khong doc verdict cua slot `opencode/deepseek-v4.1-flash-free#max` truoc khi chot file nay.
