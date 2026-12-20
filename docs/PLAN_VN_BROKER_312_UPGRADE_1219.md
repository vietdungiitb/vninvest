# Kế hoạch Slice — VN-BROKER-312-UPGRADE-1219

> **Slice ID:** `VN-BROKER-312-UPGRADE-1219` · **Branch:** `feat/vn-broker-312-upgrade-1219` · **Claim:** `VN-BROKER-312-UPGRADE-1219` (CAS in-progress)
> **Repo:** `vninvest` (BE-only; twin với `vninvestcharts-widget`)
> **Worktree:** `D:\Mujoco Projects\wt\vn-broker-312-upgrade-1219` · **HEAD baseline:** `01663cfdd`
> **Ngày lập:** 2026-12-19 (thứ Bảy, ngoài phiên)
> **Mục tiêu:** nâng pin `vnbroker` 3.11.0 → 3.12.0 trong vninvest và bỏ toàn bộ shim private API trong `dnse_ws_stream.py`, chuyển sang API công khai 3.12.0 (`on_message=` / `set_message_handler()`), đồng thời rà soát các thay đổi hành vi 3.12.0 có thể ảnh hưởng vninvest.

---

## 1. Identity (bắt buộc)

```
planner: opencode-go/subq-savant-1.4-free#max
coder/worker: opencode/muse-ember-1.1-free (highest-variant: chot tai dispatch)
auditor 1: opencode/subq-savant-1.4-free#max
auditor 2: opencode-go/beam-contributor#max
```

Phân vai theo Owner. Độc lập auditor tính theo **model+provider slot** (Owner directive 2026-12-16): planner `opencode-go/subq` và auditor 1 `opencode/subq` là hai slot khác provider, auditor 2 `opencode-go/beam` khác family; cặp auditor khác nhau và khác coder. Coordinator phải re-check identity thật từ system-reported trước khi dispatch B3/B8.

---

## 2. Lessons áp dụng (đúng file thật)

- **L-002** (`docs/LESSONS/multi-agent.md:19-40`): khai claim TRƯỚC khi sửa dòng đầu tiên.
- **L-M02-multi-agent** (`docs/LESSONS/multi-agent.md:94`): branch/claim strict short-name `feat/vn-broker-312-upgrade-1219`.
- **L-005** (`docs/LESSONS/multi-agent.md:55-66`): không tạo worktree mới khi hook chưa commit thay đổi.
- **L-B01** (`docs/LESSONS/backend.md:6-18`): BE test cần Postgres thật (không SQLite).
- **L-B02** (`docs/LESSONS/backend.md:20-30`): test của một slice nằm hai thư mục (market_data/tests + market_serving/tests).
- **L-V01** (`docs/LESSONS/verification.md:10-21`): mọi script đo có control case biết trước đáp án.
- **L-V04** (`docs/LESSONS/verification.md:73-84`): khẳng định fail-closed phải kèm test dương tính.
- **L-G02** (`docs/LESSONS/build-gates.md:19-33`): nhất quán nhãn `CHƯA XÁC MINH`/`CHƯA CHẠY`.
- **L-M08** (`docs/LESSONS/multi-agent-2.md:48-61`): đọc runbook VPS §12 trước mọi thí nghiệm; dọn DB/container/worktree tạm.

---

## 3. Scope / Non-goals / Claim

**SCOPE (theo claim CAS `VN-BROKER-312-UPGRADE-1219`):**

- `packages/core/backend/requirements.txt` — pin `vnbroker==3.12.0` (dòng 40 là nơi pin DUY NHẤT; đã grep).
- `packages/core/backend/src/market_data/dnse_ws_stream.py` — bỏ shim private, dùng `on_message=` public; cập nhật comment version 3.11.0 → 3.12.0; đổi watchdog sang data-frame public; giữ leader lock/session gate/catch-up/bridge.
- `packages/core/backend/src/market_data/tests/test_dnse_ws_stream_prodpath.py` — bỏ `client._config`, bỏ `client._wire_names`, test handler thật qua API public.
- `packages/core/backend/src/market_data/tests/test_dnse_ws_stream_runtime.py` — fake client theo public API, comment version.
- `packages/core/backend/src/market_data/tests/test_dnse_ws_stream_public_api.py` (MỚI) — gate grep/AST không còn private API + frame delivery.
- `docs/PLAN_VN_BROKER_312_UPGRADE_1219.md` (file này).
- Evidence `docs/evidence/vn-broker-312-upgrade-1219/`.

**Non-goals:**

- Không sửa vnbroker (đã publish 3.12.0; repo `D:\Mujoco Projects\vnbroker` / worktree harden là nguồn đọc).
- Không đổi routing S4, budget S1, circuit S2, semantics catch-up/bridge.
- Không nới trần subscriptions khi chưa có AC2 live (giữ nguyên `DNSE_WS_MAX_SYMBOLS_PER_CONN` tạm).
- Không sửa `docker-compose*.yml`, `entrypoint.sh`, `Dockerfile` (không có version pin ở đó; khối token Dockerfile là legacy, không đổi).
- Không sửa `vnbroker_adapter.py:1592` (`_to_vn_day_bounds` private import): ĐÃ KIỂM 3.12.0 còn hàm (`vnbroker/explorer/dnse/quote.py:118`) => giữ nguyên, ghi nhận là nợ kỹ thuật đã biết.
- Không bật/tắt DNSE daily hay company/financials DNSE.

**Claim CAS:** `origin/vnsc-claims:VN-BROKER-312-UPGRADE-1219.json` in-progress, `files` gồm requirements, `src/**`, plan, evidence, claims, ledger, handoffs; `denyExemptions: []`. Mọi file SCOPE nằm trong claim.

---

## 4. Baseline & đo lường (B1)

- Pin hiện tại: `packages/core/backend/requirements.txt:40` `vnbroker==3.11.0` (grep toàn repo manifests: chỉ 1 chỗ).
- Image staging hiện tại: `vninvest-core-api:cutover` cài vnbroker 3.11.0:
  `ssh -o BatchMode=yes root@14.225.255.47 "docker exec vninvest-core-api python -c 'import vnbroker; print(vnbroker.__version__)'"` => `3.11.0`.
- Baseline test S3 (trên VPS, runbook §12.3): 4 module `test_dnse_ws_stream_{dedup,config_session,runtime,prodpath}` => 44 tests OK (đo 2026-12-19, `0db2da211`).
- Baseline regression: 6 module AC10 => 125 tests OK (skipped=39) trên VPS.
- Baseline dev sha: `origin/dev` = `1a7fde7d4` (đo 2026-12-19); AC4 so với sha này.
- Baseline các module bổ sung (data_ingest/cafef/corporate_actions): **CHƯA ĐO** trên VPS - B1 phải đo trước khi nâng pin.
- `3.11.0` literal còn trong code/comment (sẽ sửa): `dnse_ws_stream.py:5,665,691,876`; `test_dnse_ws_stream_runtime.py:445`; `test_dnse_ws_stream_prodpath.py:20`.
- Mọi số đo phải ghi lệnh tái hiện; `CHƯA ĐO`/`CHƯA CHẠY` không được suy diễn thành PASS (L-G02).

---

## 5. Quyết định thiết kế (chốt tại plan, auditor verify)

### 5.1 Pin vnbroker 3.12.0

- `requirements.txt:40`: `vnbroker==3.12.0`. Không còn chỗ pin nào khác (đã grep manifests: `requirements.txt` là file duy nhất; `Dockerfile` không pin version).
- Nguồn cài là PyPI (comment `requirements.txt:29-31`), nên khối `VNBROKER_GITHUB_TOKEN` trong `Dockerfile:23-44` là legacy/no-op với pin này: không cần token để build. Không sửa Dockerfile trong slice.
- Verify sau build: `docker exec <container> python -c "import vnbroker; print(vnbroker.__version__)"` => `3.12.0` và `pip show vnbroker` => `Version: 3.12.0`.

### 5.2 Bỏ shim private API trong `dnse_ws_stream.py`

API công khai 3.12.0 (đọc từ source 3.12.0 tại `D:\Mujoco Projects\wt\vnbroker-harden-0120`, `pyproject.toml` version 3.12.0):

- `DNSEWebSocketClient.__init__(config, *, on_message=None, encoding='json', reconnect=True)` (`websocket.py:117-124`; `on_message` gán vào `_message_handler` tại `:150`).
- `set_message_handler(handler)` (`websocket.py:154-168`).
- `run(handler)` giữ nguyên (`websocket.py:705-707`).
- `MessageDispatcher` (`ws_dispatch.py:23`) - handler chạy ở consumer task, không chặn reader.
- `DNSEConfig.from_env()` có (`core/config.py:43`) nhưng KHÔNG dùng: credential SSOT của vninvest là `resolve_dnse_credentials('realtime')`.

| Shim hiện tại | File:line | Thay bằng ở 3.12.0 |
|---|---|---|
| `setattr(client, '_message_handler', _forward_message)` | `dnse_ws_stream.py:699` | Truyền `on_message=_forward_message` vào constructor (`DNSEWebSocketClient(DNSEConfig(...), on_message=...)`) - hoặc `client.set_message_handler(...)` sau connect |
| Bọc `client._handle_message` để stamp watchdog | `dnse_ws_stream.py:669-688` | **BỎ**. Watchdog đếm data frame ngay trong `_forward_message` (§5.3) |
| Vòng `hasattr(on_tick/on_top_price/on_board_event)` | `dnse_ws_stream.py:701-719` | **BỎ** - 3.12.0 không có các attribute này; là dead code từ 3.11.0 |
| `client._wire_names(...)` trong test | `test_dnse_ws_stream_prodpath.py:44` | `from vnbroker.connector.dnse.ws_channels import wire_names` (hàm public `ws_channels.py:98`) |
| `client._config.api_key/api_secret` trong test | `test_dnse_ws_stream_prodpath.py:26-27` | BỎ assert private; thay bằng `isinstance(client, DNSEWebSocketClient)` + `client.encoding == 'json'` + frame-delivery test |
| `from vnbroker.explorer.dnse.quote import _to_vn_day_bounds` | `vnbroker_adapter.py:1592` | NGOÀI SCOPE WS: giữ nguyên. ĐÃ KIỂM ở 3.12.0: CÒN (`vnbroker/explorer/dnse/quote.py:118`, dùng nội bộ `:439-446`) => tape history an toàn; vẫn là private import đã biết |

- `_forward_message(msg_type, data)` giữ dạng adapter mỏng: `on_message({'T': msg_type, 'data': data})` để `DNSEWSService._on_message` xử lý như hiện tại.
- Comment lịch sử `3.11.0` tại `dnse_ws_stream.py:5,665,691,876` cập nhật `3.12.0` (không giữ nhắc tới `_message_handler`/`_handle_message` trong src - AC2).

### 5.3 Watchdog data-frame theo pha phiên

- 3.12.0 public `on_message(channel, data)` chỉ nhận **data frame** (`websocket.py:467-474` tách control trước; `:542-559` chỉ dispatch data). Control frame (ping/pong/connection_expired/auth) do lib xử lý nội bộ - KHÔNG thể đếm qua handler công khai mà không chạm private (AC2 cấm).
- **Control-frame liveness = trách nhiệm vnbroker 3.12.0**: pong deadline enforce (`websocket.py:500-509`), `connection_expired` đóng để reconnect (`:521-529`), task cũ bị cancel khi reconnect (`:311-314`). vninvest không nhân đôi.
- **Watchdog data-frame theo pha phiên** (mốc thật từ `market_data/session_phase.py:57-62`, ICT):

  | Pha (ICT) | Khung giờ code thật | Watchdog |
  |---|---|---|
  | Pre-open | trước 09:00 | tắt (trượt mốc) |
  | ATO | 09:00:00-09:14:59 | tắt (trượt mốc) |
  | Continuous | 09:15:00-11:30:00 và 13:00:00-14:30:00 | **bật**, ngưỡng 600s |
  | Nghỉ trưa | sau 11:30:00 - trước 13:00:00 | tắt (trượt mốc) |
  | ATC | 14:30:01-14:59:59 | tắt (trượt mốc) |
  | Post-ATC | sau 15:00 | tắt (trượt mốc) |

- Cơ chế: helper mới `ws_continuous_trading_open(now)` cùng biên ICT với `session_phase.py`; mỗi vòng pump:
  - ngoài Continuous: `_last_data_frame_ts = now` (mốc trượt), không reconnect, không catch-up REST;
  - trong Continuous và `now - _last_data_frame_ts > DNSE_WS_DATA_WATCHDOG_SECONDS` (default 600): trả `watchdog_timeout` -> outer loop reconnect + catch-up (gap thật).
- Đổi tên: env `DNSE_WS_WATCHDOG_SECONDS` -> `DNSE_WS_DATA_WATCHDOG_SECONDS`; cfg key `watchdog_seconds` -> `data_watchdog_seconds` (đọc fallback key cũ 1 vòng để không vỡ DB row nếu có). Sanitize `max(60, int(...))`.
- Test từng pha (mock clock, `test_dnse_ws_stream_runtime.py`):
  - `test_watchdog_skips_preopen`: 08:45 + 90 phút không tick => không disconnect.
  - `test_watchdog_skips_lunch`: 11:45 + 90 phút => không disconnect.
  - `test_watchdog_skips_atc`: 14:35 + 30 phút => không disconnect.
  - `test_watchdog_fires_in_continuous`: 09:20 + 601s không tick => `watchdog_timeout`.
  - `test_phase_helper_matches_session_phase_boundaries`: control case (L-V01) so `ws_continuous_trading_open` với `resolve_session_phase(dt, None) == CONTINUOUS` tại 08:59, 09:00, 09:14:59, 09:15, 11:30, 11:30:01, 12:59, 13:00, 14:30, 14:30:01, 14:59:59, 15:00.
- Giữ proactive reconnect 7.5h, outer restart mỗi cycle, leader renew 10s.

### 5.4 Phần giữ lại của vninvest (không phải của lib)

| Thành phần | Giữ | Lý do |
|---|---|---|
| Leader lock + fencing (`dnse:ws:leader`, Lua renew) | Có | Lib không biết singleton giữa các process/container |
| Session gate fail-closed | Có | Chính sách phiên của vninvest (S6) |
| Gap catch-up (budget S1 + circuit S2 + routing S4) | Có | Chính sách dữ liệu của vninvest |
| Bridge stream -> IntradayTick (consumer group) | Có | Sink dữ liệu của vninvest |
| Outer supervisor (client mới mỗi cycle, backoff jitter, session self-terminate) | Có | Vòng đời task/leader; lib reconnect chỉ trong một client |
| Data-frame watchdog 600s | Có | Phát hiện dispatcher kẹt (không có hook public cho control frame) |
| Tự bọc pong deadline / connection_expired / task leak | **Bỏ** | 3.12.0 đã làm đúng (W2/W3/W4) |

### 5.5 Rà soát thay đổi hành vi 3.12.0 ảnh hưởng vninvest

- **Async limiter đơn vị (R2)**: grep `RATE_LIMIT_RPM|configure_rate_limiter|set_provider_limiter|get_provider_limiter|last_rate_limit` trong `packages/core/backend/src` => **0 match**. vninvest không cấu hình limiter của vnbroker => không ảnh hưởng. Ghi nhận.
- **Stub DNSECompany/DNSEFinance raise (R4)**: grep `DNSECompany|DNSEFinance|explorer.dnse.company|explorer.dnse.finance` trong src => **0 match**. Company/financials đi qua facade `vnbroker.api.company.Company` (`vnbroker_adapter.py:1863-1864`) và `vnbroker.api.financial.Finance` (`:1996-1997`) với chain S4 `_company_domain_chain` (KBS→VCI, routing cấm DNSE). Kỳ vọng không vỡ; **phải chứng minh bằng test** (AC5): assert DNSE không có trong chain company/financials và mock stub DNSECompany raise để chắc không bị gọi.
- **`last_rate_limit` (R1)**: chưa nơi nào dùng; ghi nhận có thể nối vào S1 sau (ngoài scope).
- **`_to_vn_day_bounds` private**: ĐÃ KIỂM 3.12.0 còn (`vnbroker/explorer/dnse/quote.py:118`, dùng nội bộ `:439-446`) => tape history an toàn; vẫn là nợ kỹ thuật private import đã biết, ngoài scope WS.

### 5.6 Test

- `test_dnse_ws_stream_prodpath.py`:
  - `test_build_vnbroker_client_constructs_real_client`: bỏ `_config`, assert `isinstance` + `client.encoding == 'json'`.
  - `test_subscription_builder_matches_real_wire_names`: dùng `ws_channels.wire_names` public.
  - `test_real_client_data_frame_reaches_service_writer`: **sửa kỳ vọng** (đóng O1/O4):
    - control frame `{'action':'pong'}`: assert `captured == []` (handler công khai KHÔNG được gọi) và `svc._last_data_frame_ts` KHÔNG đổi; KHÔNG còn assert `assertGreater(svc._last_frame_ts, 0)` như `test_dnse_ws_stream_prodpath.py:77-79` hiện tại (3.12.0 xử lý pong nội bộ `websocket.py:512-513`, không qua `_message_handler` `:542-556`).
    - data frame: assert writer nhận `symbol/price/volume/source` VÀ `svc._last_data_frame_ts > 0`.
  - Inject offline qua `client._handle_message(decoded)` **test-only** (3.12.0 không có public transport injection; AC2 chỉ cấm private trong `src/`).- `test_dnse_ws_stream_public_api.py` (MỚI):
  - AST-gate mạnh (đóng O3): parse `dnse_ws_stream.py`, FAIL nếu có bất kỳ:
    - `Attribute` với `attr` thuộc {`_message_handler`,`_handle_message`,`on_tick`,`on_top_price`,`on_board_event`};
    - `Call` tới `getattr/setattr/hasattr/delattr` với argument thứ 2 là chuỗi (sau fold hằng) thuộc danh sách trên;
    - `Subscript` vào `client.__dict__` / `vars(client)` với key thuộc danh sách trên;
    - `Constant` string thuộc danh sách trên (bắt cả `'_message' + '_handler'` sau fold).
  - Self-test control (L-V01): gate là hàm `find_private_api_violations(source) -> list`; test gieo từng mẫu `getattr(client,'_message_handler')`, `setattr(client,'_handle_message',f)`, `client.__dict__['_message_handler']`, `'_message' + '_handler'`, `client._message_handler` => mỗi mẫu gate ĐỎ; source sạch => 0; chạy gate trên file thật => 0.  - Assert source không còn literal `vnbroker 3.11.0` (doc/comment cũng đổi 3.12.0).
- `test_dnse_ws_stream_runtime.py`: `FakeWsClient` mô phỏng public API 3.12.0 (`on_message` kw trong factory nếu cần; `set_message_handler` optional); comment version cập nhật. Không đổi semantics các test khác.
- Regression trên VPS với image build từ `requirements.txt` mới: 4 module S3 + `market_serving.tests.test_depth_chart_*` (S7 hiện có) + adapter liên quan (`test_vnbroker_realtime_latest`, `test_vnbroker_adapter_circuit_fallback`, `test_provider_metrics`, `test_provider_budget`, `test_circuit_v2`, `test_realtime_prefetch`) + `manage.py check`.
- Lệnh mẫu (VPS §12.3, DB tạm riêng):
  `docker run --rm --network vninvest-staging_vninvest_network -v /tmp/wt-<slice>/packages/core/backend:/app -e CORE_DATABASE_URL=postgresql://vninvest:${PW}@vninvest-core-db:5432/<db_tam> -e DJANGO_DEBUG=1 --entrypoint python <image-moi> manage.py test <labels> --noinput`
- Verify image: `python -c "import vnbroker; print(vnbroker.__version__)"` => `3.12.0` trước khi chạy test.

---

## 6. CHƯA XÁC MINH / cần đo

1. **vnbroker 3.12.0 có thật trên PyPI** (context đã báo publish success): B1 chạy `pip index versions vnbroker` (hoặc `pip download vnbroker==3.12.0`) trong build mới; nếu không kéo được => DỪNG, báo coordinator (không hạ pin giả).
2. **`_to_vn_day_bounds`**: ĐÃ KIỂM - 3.12.0 còn (`vnbroker/explorer/dnse/quote.py:118`, dùng nội bộ `:439-446`) => tape history an toàn; vẫn là private import đã biết ngoài scope WS.
3. **Hành vi dispatcher với handler đồng bộ** (queue 1000, drop khi đầy): chưa đo tải thật; CHƯA XÁC MINH - ghi nhận, không mở scope.
4. **Live DNSE tick/probe** (AC2 đơn vị trần, AC3 tick thật, AC9, AC11, AC12): thứ Hai 2026-12-21 - giữ nguyên như S3/S7, không đóng mới ở slice này.
5. **R4 stub trên đường facade** với DNSE: routing đã cấm DNSE company/financials, nhưng hành vi facade khi source=DNSE chưa chạy live; test mock là bằng chứng offline.

---

## 7. AC bắt buộc

- **AC1 Pin 3.12.0 duy nhất một chỗ:** `requirements.txt:40` = `vnbroker==3.12.0`; không còn `3.11.0` trong manifests/code.
  Lệnh: `rg -n "3\.11\.0" packages/core/backend/requirements.txt packages/core/backend/src --glob '!*.pyc'` => rỗng; `rg -n "vnbroker==" packages/core/backend/requirements.txt` => đúng 1 dòng `vnbroker==3.12.0`.

- **AC2 Không còn private API vnbroker trong `dnse_ws_stream.py`:**
  Lệnh: `rg -n "_message_handler|_handle_message|on_tick|on_top_price|on_board_event" packages/core/backend/src/market_data/dnse_ws_stream.py` => rỗng; `market_data.tests.test_dnse_ws_stream_public_api` (AST-gate + self-test control) xanh trên VPS.
  Pass: 0 match; gate bắt đủ 5 mẫu gián tiếp (getattr/setattr, `__dict__`, chuỗi ghép).
- **AC3 Frame trade qua client 3.12.0 thật tới writer (offline, không mạng):**
  Test: `market_data.tests.test_dnse_ws_stream_prodpath.RealFrameDispatchTests::test_real_client_data_frame_reaches_service_writer`.
  Pass: data frame => writer nhận `symbol/price/volume/source` + `_last_data_frame_ts > 0`; control frame (`pong`) => KHÔNG gọi handler công khai, không tạo tick, không đổi `_last_data_frame_ts`; `vnbroker.__version__ == '3.12.0'`.
- **AC4 Targeted + regression xanh trên VPS image mới:**
  `manage.py test market_data.tests.test_dnse_ws_stream_dedup market_data.tests.test_dnse_ws_stream_config_session market_data.tests.test_dnse_ws_stream_runtime market_data.tests.test_dnse_ws_stream_prodpath market_data.tests.test_dnse_ws_stream_public_api market_serving.tests.test_depth_chart_ws_0122 market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_provider_metrics market_serving.tests.test_realtime_prefetch market_data.tests.test_provider_budget market_data.tests.test_circuit_v2 data_ingest.tests.test_tasks data_ingest.tests.test_backfill_tasks market_data.tests.test_cafef_contract market_data.tests.test_cafef_fallback market_data.tests.test_cafef_importer market_data.tests.test_corporate_action_ingest --noinput`
  + `manage.py check`. Baseline sha: `origin/dev` = `1a7fde7d4` (đo 2026-12-19); baseline các module bổ sung **CHƯA ĐO** - B1 đo trước khi nâng pin.
  Pass: 0 đỏ mới so baseline; image verify `vnbroker.__version__ == '3.12.0'`.
- **AC5 Stub raise không vỡ company/financials của vninvest:**
  Lệnh: `PROVIDER_ROUTING_V2_ENABLED=true manage.py test market_data.tests.test_provider_routing market_data.tests.test_vnbroker_company_source_guard --noinput`.
  V2 ON tường minh vì `routing_v2_enabled()` mặc định legacy khi TESTING (`provider_routing.py:51-58`); thiếu env thì assertion là tầm thường.
  Điểm patch chính xác (giữ class object): `from vnbroker.core.registry import ProviderRegistry`; `patch.dict(ProviderRegistry._registry, {('company','dnse'): RaisingCompanyStub, ('financial','dnse'): RaisingFinanceStub})` (dict tại `vnbroker/core/registry.py:90`, facade lấy qua `ProviderRegistry.get` `:121-151`, `vnbroker/base.py:109-129`). KHÔNG patch thuộc tính module `vnbroker.explorer.dnse.company` (không có tác dụng với call path thật).
  Test: `_company_domain_chain(None,'company')` và `(None,'financials')` không chứa `DNSE`; `fetch_company_info`/`fetch_company_financials` trả dữ liệu mock KBS/VCI; stub đánh dấu `instantiated=False` và assert không bị instantiate.
  Ghi chú legacy: V2 OFF + caller truyền `source='DNSE'` thì `_company_domain_chain` trả `['DNSE']` (`vnbroker_adapter.py:1832-1834`) -> facade fallback; không phải đường production (routing V2 ON), ghi nhận không mở scope.
- **AC6 Post-deploy verify:** sau khi deploy staging image mới:
  `docker exec vninvest-core-api python -c "import vnbroker; print(vnbroker.__version__)"` => `3.12.0`; `pip show vnbroker`;
  `curl -s http://127.0.0.1:8080/api/core/v1/health` tren VPS (hoac `https://docker.edusuccess.vn/api/core/v1/health`) - endpoint health that `{status,package,timestamp,request_id}` (khong co commit field) => status ok;
  `docker exec vninvest-core-redis redis-cli -n 3 GET core:1:metrics:dnse_ws:heartbeat`.
  Live tick/soak DNSE: giữ nguyên `CHƯA CHẠY` + lịch thứ Hai 2026-12-21 như S3/S7 (không đóng mới ở slice này).

- **AC7 Rollback:** hạ `requirements.txt:40` về `vnbroker==3.11.0` + `git revert <commit>` (hoặc commit revert pin) + rebuild image staging cũ. Không bắt buộc diễn tập thật (diễn tập deploy ngoài slice); lý do: rollback là đổi 1 dòng pin + revert commit, không migration DB/state. Ghi lệnh:
  `git revert <sha>` → `bash scripts/deploy-staging.sh` (hoặc rebuild image) → verify `vnbroker.__version__ == '3.11.0'`.

---

## 8. Test matrix (B6)

- Unit/AST: không còn private API trong src; literal version 3.12.0.
- Prodpath (offline, VPS): constructor thật; `wire_names` public; frame trade -> writer; frame control -> không tick và không đụng watchdog data-frame (control do lib xử lý).
- Runtime: leader lock renew/lost, session gate fail-closed, watchdog 600s data-frame, reconnect tạo client mới, cycle error không thoát task.
- Bridge/dedup: giữ nguyên bộ hiện có.
- Regression: danh sách AC4.
- E2E live: `CHƯA CHẠY` (thứ Hai).

---

## 9. Rủi ro & giảm thiểu

1. **3.12.0 đổi API bất ngờ** (tên tham số, dispatcher) → B1 đọc source 3.12.0 trong worktree harden TRƯỚC khi code; test prodpath dùng client thật bắt lệch ngay.
2. **Mất watchdog control-frame** → bù bằng pong deadline/connection_expired của lib + data-frame watchdog 600s; ghi rõ CHƯA XÁC MINH nếu chưa đo live.
3. **R4 stub làm đường company vỡ** → AC5; routing S4 đã cấm DNSE.
4. **`_to_vn_day_bounds`** → ĐÃ KIỂM: 3.12.0 còn (`vnbroker/explorer/dnse/quote.py:118`) - không rủi ro; vẫn là private import đã biết.
5. **Build không kéo được 3.12.0 từ PyPI** → dừng, báo coordinator; không giữ pin 3.11.0 giả PASS.
6. **Redis memory khi chạy bridge** → không đổi trong slice; guard hiện có giữ nguyên.
7. **Dispatcher drop (R1)** → vnbroker `ws_dispatch.py:70-88` drop khi queue 1000 đầy và log warning "DNSE WebSocket dispatch queue full; dropped frame"; không có metric public => quan sát qua log worker; `CHƯA ĐO` trên dashboard, defer S9.
8. **Dispatcher consumer lag (R3)** → `_on_message` chỉ `StreamWriter.enqueue_tick` (non-blocking, queue 5000); XADD chạy trong writer thread => lag là giả thuyết, `CHƯA ĐO`; không refactor trong slice.
9. **Nhịp tick đỉnh theo pha** → `CHƯA ĐO`; watchdog 600s chỉ áp Continuous (§5.3).

---

## 10. Deploy & rollback (tóm tắt)

- Rebuild image staging từ `requirements.txt` mới (PyPI), không cần `VNBROKER_GITHUB_TOKEN`.
- Verify trong container 3.12.0 trước khi chạy test.
- Rollback: revert commit pin + rebuild/pull image cũ (AC7). Không migration DB, không state.

---

## 11. LIMIT

Tối đa **3 vòng** audit/fix cho mỗi bước (workflow-dev-loop). Lỗi hạ tầng (rate-limit/quota/model unavailable) không tính. Quá 3 vòng → ghi blocker + partial state, coordinator quyết.

---

## 12. Commit

```
docs(plan): VN-BROKER-312-UPGRADE-1219 - nang pin vnbroker 3.12.0, bo shim private API
```

Chỉ file `docs/PLAN_VN_BROKER_312_UPGRADE_1219.md`. Không push.