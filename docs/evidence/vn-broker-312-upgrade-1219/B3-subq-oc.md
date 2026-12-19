# B3 verdict - VN-BROKER-312-UPGRADE-1219 (auditor 1: subq-oc)

- Ngay: 2026-12-19
- Doi tuong: `docs/PLAN_VN_BROKER_312_UPGRADE_1219.md` @ `03ba4662f` (worktree `D:\Mujoco Projects\wt\vn-broker-312-upgrade-1219`)
- Nguon doi chieu:
  - vninvest worktree tren (source, tests, requirements, Dockerfile, compose).
  - vnbroker worktree `D:\Mujoco Projects\wt\vnbroker-harden-0120` HEAD `580d21e` (`pyproject.toml:7 version = "3.12.0"`, `CHANGELOG.md:5` muc v3.12.0, wheel `dist/vnbroker-3.12.0-py3-none-any.whl`). Luu y: worktree nay KHONG co tag `v3.12.0` (`git describe` = `v3.11.1-7-g580d21e`) - source 3.12.0 xac dinh bang pyproject + CHANGELOG + wheel, khong bang tag. Tag `v3.11.0`/`v3.11.1` dung de doi chieu hanh vi cu.
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner (B3): `opencode-go/subq-savant-1.4-free#max`
  - worker/coder du kien: `opencode/muse-ember-1.1-free#max`
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max` (khong co `none-available`).

## Verdict

**NEED_REVISION O1 O2 O3 O4**

Phan su kien ve API 3.12.0 trong plan dung gan het: moi citation trong §5.2 khop source that (bang duoi). Con 1 lo hong thiet ke watchdog (O1, major) va 3 diem test/AC can chot lai truoc khi code (O2-O4, minor).

## Objections

### O1 (major) - Watchdog data-frame 600s: chua xu ly khoang lang co ky luat, chua co so do nhip tick

Plan §5.3:109 doi watchdog tu "bat ky frame" (hien tai) sang "chi data frame", default 600s, ly do "chuoi hot symbol thanh khoan phai co tick trong 10 phut". Dung la control frame khong the toi handler cong khai (vnbroker 3.12.0 `websocket.py:467-474` tach control truoc `_dispatch_data`; pong xu ly tai `:512-513`), nen khong the dem pong qua API cong khai. NHUNG:

- Session window cua vninvest la MOT khoang lien tuc 8:30-15:30 (`dnse_ws_stream.py:197-200`), khong tru nghi trua 11:30-13:00; watchdog duoc kiem moi vong lap (`:1052-1067`, `:1121-1124`) dua vao `_last_frame_ts` set luc dau cycle (`:951`) va trong `_on_message` (`:844-846`).
- Sau khi bo shim `_handle_message` (`:669-688`), pong khong con stamp. Hien tai chinh pong (client ping 25s -> server pong, `websocket.py:106,425-428`) giu watchdog 240s luon tuoi.
- He qua: nghi trua 90 phut -> `watchdog_timeout` khoang 9 lan/ngay; pre-open 8:30-9:00 va post-ATC 14:45-15:30 cung vay (moi khoang > 600s khong tick).
- Moi lan timeout: `should_catchup` = true (`:1189-1200`) -> `_run_gap_catchup` cham REST cho toi da 20 symbol (`:1236-1254`): gap < 15 phut dung `_fetch_intraday_frame`, gap dai hon dung `fetch_intraday_tape_history` + budget `intraday_tape_history`. Trong nghi trua viec nay lap lai va tieu budget vo ich.
- Nhip tick that (top_price/tick) CHUA DO o bat ky dau; §9.2 chi noi "ghi ro CHUA XAC MINH neu chua do live", khong xu ly khoang lang 90 phut la tat yeu dinh (khong can do live cung biet nghi trua khong co lenh).

De nghi sua plan (chon 1, ghi ro trong §5.3): (a) gate watchdog theo phase giao dich lien tuc (bo qua nghi trua/pre-open/post-ATC); (b) chi bat watchdog khi `ws_session_window_open` VA dang phase trading (helper hien co `market_data/session_phase.py` la per-tick, can them ham now-based); hoac (c) do nhip tick that tren VPS roi chot nguong, neu chua do thi ghi `CHUA XAC MINH` + hanh vi chap nhan duoc. Dong thoi ghi ro doi ten env `DNSE_WS_WATCHDOG_SECONDS` (`:160`) -> `DNSE_WS_DATA_WATCHDOG_SECONDS` va default 240 (`:56`) -> 600 la thay doi hanh vi (VPS env chua kiem), va cfg key `watchdog_seconds` giu hay doi.

### O2 (minor) - AC5: test chua chot chay duoi V2 va mock stub theo duong khong hieu luc

- `routing_v2_enabled()` mac dinh LEGACY khi TESTING tru khi `PROVIDER_ROUTING_V2_ENABLED` duoc set tuong minh (`provider_routing.py:51-58`). AC5 (§7:176) chi noi test `_company_domain_chain(None,'company'/'financials')` khong chua DNSE - neu khong set V2 ON, `_company_domain_chain` tra `[_resolve_realtime_source(None)]` (`vnbroker_adapter.py:1830-1834`, `:509-513`), tuc khong di qua bang S4 (`provider_routing.py:20-29`, DNSE forbidden o `:35`); assertion co the dung tam thuong hoac do gia khi active config = DNSE. Pattern hien co dung `@patch.dict(os.environ, V2_ON)` (`test_provider_routing.py:247,445`).
- Mock `vnbroker.explorer.dnse.company.DNSECompany` / `finance.DNSEFinance` de raise la KHONG hieu luc voi call path that: `ProviderRegistry` giu class object trong dict (`vnbroker/core/registry.py:90,140-151`), facade lay tu registry (`vnbroker/base.py:109-129`); patch module attribute sau khi registry da dang ky khong doi class ma `_instantiate_provider` nhan. Muon mock co tac dung phai patch `ProviderRegistry._registry[('company','dnse')]` / `[('financial','dnse')]` (hoac patch `vnbroker.base.ProviderRegistry.get`).
- De nghi AC5 ghi ro: set V2 ON + patch `get_soc_vnbroker_config`, assert chain = ['KBS','VCI'] (hoac it nhat khong DNSE), assert `DNSECompany`/`DNSEFinance` khong duoc instantiate bang cach patch registry; fallback KBS/VCI tra data.

### O3 (minor) - AST-gate AC2 chi bat Attribute access -> lot bien the gian tiep

Plan §5.6:138 mo ta gate: "assert khong co attribute access `_message_handler`/`_handle_message`/`on_tick`/`on_top_price`/`on_board_event` tren object client". Shim hien tai khong chi Attribute ma con `getattr(client,'_handle_message')`/`setattr(...)` (`dnse_ws_stream.py:669,688,699,703-717`). Bien the gate khong bat: `getattr(client, '_message_handler')` (Call + Constant), `client.__dict__['_handle_message']`, `vars(client)['_message_handler']`, chuoi ghep `'_message' + '_handler'` (lot ca rg AC2), hoac import module roi goi thang class `DNSEWebSocketClient._handle_message(client, ...)`.

De nghi: gate duyet them moi `ast.Constant` string khop ten cam; moi Call `getattr/setattr/hasattr/delattr` tren client voi arg thu 2 khong phai literal thuoc allowlist public; Subscript vao `__dict__`/`vars()`; va co self-test chung minh gate DO voi file chua `getattr(client,'_message_handler')` (L-V01 control case).

### O4 (minor) - prodpath:77-79 mau thuan voi watchdog data-frame; plan ghi "giu" test

`test_dnse_ws_stream_prodpath.py:77-79` hien assert control frame (`pong`) stamp `_last_frame_ts` (`assertGreater(svc._last_frame_ts, 0)`). Sau khi bo wrap `_handle_message`, pong khong toi handler -> assertion nay DO. Plan §5.6:136 noi "giu" test nay, trong khi §5.3:109 va §8:193 noi control khong dung watchdog data-frame. Can sua plan: ghi ro cap nhat assertion (vi du assertEqual(svc._last_frame_ts, 0) sau pong, hoac bo stamp ban dau roi assert khong doi), va giu assert `captured == []`.

## Bang kiem tung dong §5.2 (plan:87-100)

| # | Plan noi | Source that | Ket |
|---|---|---|---|
| 1 | `__init__(config, *, on_message=None, encoding='json', reconnect=True)` `websocket.py:117-124` | Dung y het, kw-only | DUNG |
| 2 | `on_message` gan `_message_handler` tai `:150` | Dung (`websocket.py:150`) | DUNG |
| 3 | `set_message_handler(handler)` `:154-168` | Dung (`:154-168`); docstring `:165-167` con noi legacy gan private van chay - khong sao vi plan bo han | DUNG |
| 4 | `run(handler)` giu nguyen `:705-707` | Dung (`:705` def, `:707` gan handler) | DUNG |
| 5 | `MessageDispatcher` `ws_dispatch.py:23` | Dung (`ws_dispatch.py:23`) | DUNG |
| 6 | `DNSEConfig.from_env()` `core/config.py:43` nhung KHONG dung | Dung; quyet dinh dung: credential SSOT o vninvest (`dnse_ws_stream.py:754-759`) | DUNG |
| 7 | setattr `_message_handler` (`dnse_ws_stream.py:699`) -> constructor `on_message=` hoac `set_message_handler` | API ton tai; `_forward_message(msg_type,data)` khop contract `handler(channel, data)` (`websocket.py:557-559`) | DUNG |
| 8 | Bo boc `_handle_message` (`:669-688`); watchdog data frame trong `_forward_message` | Dung: control frame khong toi handler (`websocket.py:467-474`); chi data frame co `T` moi qua `_dispatch_data` (`:542-559`). Nguong 600s: xem O1 | DUNG (kem O1) |
| 9 | Bo vong hasattr `on_tick/on_top_price/on_board_event` (`:701-719`) la dead code tu 3.11.0 | Dung: 0 match trong 3.12.0 (grep vnbroker) va ca tag `v3.11.0`/`v3.11.1` (`git grep`). Depth di qua `on_message` `T=top_price` (`dnse_ws_stream.py:855-864`, `:830-842`) - khong mat duong depth | DUNG |
| 10 | `_wire_names` test `prodpath.py:44` -> `ws_channels.wire_names` public (`:98`) | `wire_names` public ton tai `ws_channels.py:98-118`; line that trong test la 45 | DUNG (drift 1 dong) |
| 11 | Bo `_config.api_key/api_secret` (`prodpath.py:26-27`) -> isinstance + `client.encoding` | `encoding` la property public `websocket.py:173-175`; line that 27-28 | DUNG (drift 1 dong) |
| 12 | `_to_vn_day_bounds` (`vnbroker_adapter.py:1592`) ngoai scope WS: giu, kiem tra con ton tai | CON: `vnbroker/explorer/dnse/quote.py:118`, dung noi bo `:439-446` | DUNG - CXN §6.2 dong duoc: con |

## Tra loi 7 trong tam

1. **Bang private -> public (§5.2)**: ca 12 dong khop source (bang tren). `on_message` kw-only + `set_message_handler()` co that o 3.12.0. Watchdog data-frame KHONG bat duoc control frame (pong) qua handler cong khai - plan doi chu y DUNG ve mat API; nhung nhip top_price/tick that CHUA DO va khoang lang nghi trua/pre-open/post-ATC dai hon 600s la tat yeu dinh -> O1.
2. **Vong hasattr on_tick/on_top_price/on_board_event**: xoa KHONG mat duong depth. 3 thuoc tinh nay khong ton tai o 3.12.0 (va ca v3.11.0/v3.11.1 - dead code that). Depth den tu data frame `T=top_price.*` qua `_message_handler` -> `_on_message` -> `_build_depth_fields` (`dnse_ws_stream.py:855-864`, `:830-842`).
3. **`_to_vn_day_bounds`**: 3.12.0 VAN CON `vnbroker/explorer/dnse/quote.py:118` va duoc dung noi bo (`:439-446`) -> tape history khong gay. Plan da dung khi de NGOAI SCOPE va mo finding rieng neu mat; khong can finding. Ghi nhan: day van la private import (no ky thuat da biet).
4. **AC2 AST-gate**: chi bat Attribute access -> lot `getattr/setattr` literal, `__dict__`, chuoi ghep, class-level call. AC2 rg `_message_handler|_handle_message` bat literal truc tiep nhung khong bat chuoi ghep. De xuat mo rong gate + self-test o O3.
5. **AC5 stub raise**: routing S4 that su cam DNSE cho company/financials - bang `provider_routing.py:25-26` (KBS->VCI), `:35` DNSE_FORBIDDEN_DOMAINS, `:132` chain lay tu bang va preferred chi de log. Facade `Company(source="DNSE")` van tu fallback theo CHANGELOG 3.12.0 (`:50-53`) nho `common/data.py` bat NotImplementedError. Khong co caller production nao truyen DNSE: `vnbroker_adapter.py:2203` resolve KBS, `stock_mgmt_native_views.py:1918` source='KBS'. Rieng legacy V2-off + caller tu truyen source='DNSE' van co the dung DNSE (facade fallback) - khong phai duong production. Test AC5 can chay duoi V2 ON va mock dung registry (O2).
6. **AC4 image**: staging build tu `packages/core/backend/Dockerfile` (`docker-compose.prod.yml:74-81`, `scripts/deploy-staging.sh:148 docker compose build`) -> `pip install ... -r requirements.build.txt` tu PyPI (`Dockerfile:22,47`), khong local. Verify 3.12.0 bang `docker exec <container> python -c "import vnbroker; print(vnbroker.__version__)"` + `pip show vnbroker` (§5.1:81, AC6:180) - kha thi vi `vnbroker/__init__.py:8-10` lay version tu importlib.metadata. Luu y: voi container tam `docker run --rm`, dung `docker run ... python -c` thay `docker exec`.
7. **AC7 rollback ha pin**: Dockerfile cai voi `--no-cache-dir` (`:47`) -> image khong giu pip wheel cache; Docker layer cache keyed theo noi dung `requirements.txt` (`COPY requirements.txt` `:22`) nen revert pin ve 3.11.0 se cai dung 3.11.0 (hoac tai dung layer 3.11.0 cu - cung ket qua). Khong co rui ro wheel 3.12.0 sot lai. Can `docker compose up -d` recreate container sau build.

## Diem dung can giu

- Non-goal khong sua `_to_vn_day_bounds` - dung (ngoai scope WS; ghi no ky thuat).
- Giao control-frame liveness cho lib W2/W3/W4 - verified dung: pong deadline `websocket.py:500-509`, connection_expired `:521-529`, cancel task khi reconnect `:311-314`.
- Giu leader lock/session gate/gap catch-up/bridge/outer supervisor - dung trach nhiem (lib khong biet singleton giua process).
- Pin duy nhat `requirements.txt:40`; verify image version truoc test; rollback 1 dong pin + revert - dung va du.
- Khong noi tran subscriptions, khong sua routing/budget/circuit/docker-compose - dung.
- §5.5 R2: grep limiter trong src = 0 match (toi chay lai: dung); R1 `last_rate_limit` = 0 match (dung).

## CHUA DO / CHUA CHAY (khong suy dien PASS)

- Image staging hien tai co vnbroker 3.11.0 (§4:66-67) - can VPS.
- Baseline 44 tests / 125 tests (§4:68-69) - can VPS; CHUA CHAY tu checkout nay. Commit `0db2da211` co that trong repo.
- `vnbroker==3.12.0` tren PyPI - local co wheel `dist/vnbroker-3.12.0-py3-none-any.whl`; PyPI chua kiem tu day; plan da dung khi de CHUA XAC MINH (§6.1).
- Nhip tick that / nguong watchdog 600s - O1.
- Live DNSE tick/soak - giu CHUA CHAY, lich thu Hai 2026-12-21 nhu plan.

## Phuong phap & gioi han

- Da doc CA HAI repo: vninvest (source, tests, requirements, Dockerfile, compose, deploy script) va vnbroker (websocket.py, ws_dispatch.py, ws_channels.py, core/config.py, base.py, core/registry.py, api/company.py, api/financial.py, explorer/dnse/{company,finance,quote}.py, CHANGELOG v3.12.0, pyproject), doi chieu tag v3.11.0/v3.11.1 bang git.
- Khong doc verdict slot kia truoc khi chot; khong chay test/VPS; khong mo mang.