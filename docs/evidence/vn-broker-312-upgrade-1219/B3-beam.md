# B3 verdict — VN-BROKER-312-UPGRADE-1219 (beam, ghế 2)

**Slice:** `VN-BROKER-312-UPGRADE-1219` · **Plan:** `docs/PLAN_VN_BROKER_312_UPGRADE_1219.md` @ `03ba4662f` · **Worktree:** `D:\Mujoco Projects\wt\vn-broker-312-upgrade-1219` · **HEAD:** `03ba4662f` · **Ngày audit:** 2026-12-19.

## Identity

- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode-go/subq-savant-1.4-free#max`
- coder/worker dự kiến: `opencode/muse-ember-1.1-free#max`
- auditor 1 (ghế 1): `opencode/subq-savant-1.4-free#max`
- auditor 2 (bản này): `opencode-go/beam-contributor#max`
- Nguồn kiểm: code thật hai repo `vninvest` (worktree này) + `vnbroker` worktree `D:\Mujoco Projects\wt\vnbroker-harden-0120` (version 3.12.0, pyproject `version = "3.12.0"`). Không đọc verdict ghế 1.

## Verdict

**NEED_REVISION** — 2 objection phải sửa trước khi code; kèm 3 reservation.

## Bảng đối chiếu tương thích (tự mở code thật)

| # | Trọng tâm 3.12.0 | Bằng chứng code | Kết luận vs plan |
|---|---|---|---|
| 1 | Async limiter đơn vị mới (RPM/60) | vnbroker `rate_limiter.py:22-27` rate là tokens/s; vninvest grep `RATE_LIMIT_RPM|configure_rate_limiter|set_provider_limiter|get_provider_limiter|last_rate_limit` trong `packages/` = 0 match | Plan §5.5 đúng: không ảnh hưởng. Ghi nhận. |
| 2 | Sync limiter giữ tắt | vninvest không cấu hình sync limiter (0 match) | Plan đúng. |
| 3 | `last_rate_limit` mới | vnbroker `http_client.py:61,83`; vninvest 0 match | Plan đúng: ghi nhận, ngoài scope. |
| 4 | R4 stub raise (DNSECompany/DNSEFinance) | vnbroker `explorer/dnse/company.py:29` + `finance.py:28` raise `NotImplementedError` qua `_raise_unsupported`; vninvest `vnbroker_adapter.py:1863-1864` (`Company`) / `:1996-1997` (`Finance`) | Plan §5.5 đúng: routing cấm DNSE company/financials (`provider_routing.py:13-14` `company/financials: (KBS, VCI)`; `DNSE_FORBIDDEN_DOMAINS`). |
| 5 | Dispatcher 3.12.0: handler sync/async, queue full drop | vnbroker `ws_dispatch.py:18` `DISPATCH_QUEUE_MAXSIZE = 1000`; `submit()` drop + `dropped++` (`:70-88`); `_consume()` sync handler chạy trực tiếp, coroutine được await (`:94-113`) | Plan §6.3 đánh `CHƯA XÁC MINH` đúng. vninvest writer queue 5000 (`runtime test cfg writer_queue_max`) không chồng lấp dispatcher 1000 — xem R1. |
| 6 | `_to_vn_day_bounds` private còn không | vnbroker `explorer/dnse/quote.py:118` `def _to_vn_day_bounds` tồn tại | Plan non-goal §3 giữ nguyên adapter:1592 an toàn. |
| 7 | Test prodpath fake client | `test_dnse_ws_stream_prodpath.py:13-88` dùng `_config`, `_wire_names`, `_handle_message` | Plan §5.2/§5.6 đề xuất đúng hướng, nhưng có lỗ hổng O1. |
| 8 | Build/deploy Dockerfile | `Dockerfile:42` `grep -v 'vnbroker @ git+'` chỉ khớp dòng git; `vnbroker==3.12.0` không bị skip; `:47` `--no-cache-dir` | Plan §5.1 đúng: không giữ wheel cũ; image kéo 3.12.0 từ PyPI. |
| 9 | Regression matrix | AC4 liệt kê 12 module; nhưng còn module chạm vnbroker trực tiếp (xem O2) | Plan AC4 chưa đủ — xem O2. |
| 10 | AC1 grep 3.11.0 | `rg` trong `packages/` chỉ `requirements.txt:40` + comments/src/test; không có lockfile/poetry | Plan AC1 khả thi; docs/ledger lịch sử không nằm trong scope AC1. |

## Objections (phải sửa plan trước khi code)

### O1 [MAJOR] Prodpath test vẫn giữ assertion watchdog control-frame, nhưng 3.12.0 không expose control frame ra handler

- Bằng chứng:
  - Plan §5.3: control frame do lib xử lý nội bộ, vninvest chỉ có **data-frame watchdog**; `_forward_message` (data frame) là nơi stamp.
  - Code hiện tại `dnse_ws_stream.py:844` `_on_message` stamp `_last_frame_ts` ở đầu; `_forward_message` (shim) gọi `on_message({'T': msg_type, 'data': data})` → đi qua `_on_message` → stamp cho data frame. Control frame không gọi `_forward_message`.
  - Plan §5.6 vẫn giữ test `test_real_client_data_frame_reaches_service_writer` inject `client._handle_message({'action': 'pong'})` và assert `svc._last_frame_ts > 0` (`test_dnse_ws_stream_prodpath.py:77-79`).
  - 3.12.0 `websocket.py:467` `_handle_message` xử lý control frame nội bộ, **không** gọi `_message_handler`/dispatcher (`:542-556` chỉ dispatch data frame qua `_dispatch_data` → `dispatcher.submit`).
- Hậu quả: nếu implement đúng plan §5.3, assertion `svc._last_frame_ts > 0` sau control frame sẽ đỏ; nếu giữ stamp ở `_handle_message` (shim) thì vi phạm AC2 (private hook) và plan §5.2.
- Yêu cầu sửa plan: tách rõ trong test:
  - control frame: assert **không tick**, không assert watchdog;
  - data frame: assert writer nhận symbol/price/volume/source; watchdog được stamp (assert `_last_frame_ts > 0` sau data frame).
  - Cập nhật §5.6 và AC3 cho khớp (AC3 hiện chỉ nói "frame control không tạo tick", không nhắc watchdog — giữ nguyên AC3, sửa test).

### O2 [MAJOR] AC4 regression matrix thiếu module chạm vnbroker trực tiếp ngoài S3

- Bằng chứng (grep `import vnbroker`/`from vnbroker` trong `packages/core/backend/src`):
  - `data_ingest/tasks.py:3874,4034` `from vnbroker import Vnbroker` (`.stock(...)`) — đường ingest realtime/daily.
  - `market_data/cafef/fallback.py:22` và `market_data/cafef/importer.py:48` `from vnbroker import Vnbroker` / `vnbroker.reference.client` — đường CafeF.
  - `market_data/corporate_actions/ingest.py:207` `from vnbroker.explorer.vci.company import Company as VCICompany` — đường corporate actions (VCI, nhưng pin ảnh hưởng import path/version).
  - `market_data/vnbroker_adapter.py` (đã có trong AC4 qua adapter tests).
- Plan AC4 hiện chỉ có `test_vnbroker_realtime_latest`, `test_vnbroker_adapter_circuit_fallback`, `test_provider_metrics`, `test_provider_budget`, `test_circuit_v2`, `test_realtime_prefetch`, `test_depth_chart_ws_0122` + 4 module S3. Không có `data_ingest.tests.test_tasks` hay `market_data.tests.test_cafef_*` hay corporate_actions tests.
- Hậu quả: pin 3.11.0→3.12.0 có thể làm vỡ import/API ở các đường trên mà AC4 không bắt.
- Yêu cầu sửa plan: bổ sung vào AC4 (hoặc §8) ít nhất `data_ingest.tests.test_tasks`, `market_data.tests.test_cafef_contract` (hoặc toàn bộ `test_cafef_*`), `market_data.tests.test_corporate_action_*`; hoặc ghi rõ lý do loại trừ + waiver. Nếu không, B8 không có bằng chứng regression đầy đủ.

## Reservations (không chặn, nhưng phải ghi trong plan/ledger)

### R1 [RESERVATION] Dispatcher queue 1000 vs writer queue 5000 — vninvest không có visibility vào drop của lib

- vnbroker `ws_dispatch.py:70-88` drop frame khi queue đầy và tăng `dropped`, nhưng không propagate vào service writer; vninvest `writer_queue_max=5000` chỉ bảo vệ sink, không bảo vệ dispatcher.
- Plan §6.3 đánh `CHƯA XÁC MINH` — giữ. Khuyến nghị: trong §5.4/§9 thêm 1 dòng ghi nhận rủi ro drop dưới burst và cách quan sát (`client._dispatcher.dropped` sau cycle, hoặc metric) — **không** mở scope sửa lib. Nếu không quan sát được dropped count trong prod, ghi `CHƯA ĐO`.

### R2 [RESERVATION] AC5 guard chỉ test `_company_domain_chain(None, ...)`, nhưng legacy mode (routing_v2 OFF) với source='DNSE' trả DNSE

- Bằng chứng: `_company_domain_chain` legacy (`vnbroker_adapter.py:1832-1834`) trả `[_resolve_realtime_source(source)]`; `_resolve_realtime_source('DNSE')` trả `'DNSE'` (`:509-526`).
- Tests chạy mặc định `routing_v2_enabled()` = False (TESTING default OFF, `provider_routing.py:37-48`), trừ khi env `PROVIDER_ROUTING_V2_ENABLED` set.
- Plan AC5 test guard `_company_domain_chain(None, 'company')`/`(None,'financials')` không chứa DNSE — đúng trong cả hai mode với source=None. Nhưng nếu caller truyền source='DNSE' trong legacy mode, facade gọi `Company(source='DNSE')` → stub raise. Plan nên nêu rõ AC5 chạy với `PROVIDER_ROUTING_V2_ENABLED=1` (production default) hoặc mở rộng guard test thêm source='DNSE'. Không chặn.

### R3 [RESERVATION] `_on_message` sync với Redis XADD có thể làm dispatcher consumer lag → tăng drop

- `_on_message` (`dnse_ws_stream.py:844`) là sync và thực hiện Redis XADD trong `_build_stream_fields`/writer; dispatcher consumer task gọi handler sync trực tiếp (`ws_dispatch.py:101`). Under high frame rate, consumer có thể không theo kịp và queue 1000 đầy. Plan nên ghi nhận trong §9 rủi ro; không yêu cầu refactor (ngoài scope), nhưng nếu B6/B7 đo tải thì cần ghi `CHƯA ĐO`.

## Đánh giá AC (plan §7)

- AC1: khả thi; không có lockfile/poetry trong repo.
- AC2: khả thi sau khi sửa O1 (AST gate cấm `_message_handler`/`_handle_message` trong src; test-only `_handle_message` vẫn dùng được). Lưu ý `_build_vnbroker_client` hiện dùng `setattr(client, '_handle_message', ...)` và `setattr(client, '_message_handler', ...)` — phải xóa hoàn toàn; watchdog stamp chuyển vào `_forward_message` qua `_on_message` (data frame).
- AC3: khả thi; cần tách control/data frame assertion (O1).
- AC4: chưa đủ — O2.
- AC5: khả thi; cần làm rõ env routing_v2 (R2).
- AC6: khả thi; Dockerfile `--no-cache-dir` + requirements đổi ⇒ không giữ wheel cũ; health endpoint trả đúng shape (`views_health.py:10-15`).
- AC7: rollback 1 dòng pin + revert; hợp lý.

## Ghi chú build/deploy

- Dockerfile builder `grep -v 'vnbroker @ git+'` (`Dockerfile:42`) **không** loại `vnbroker==3.12.0` (không khớp pattern), nên pin mới được cài từ PyPI. Khối token là legacy/no-op với pin PyPI — plan §5.1 đúng.
- `requirements.txt:40` là chỗ pin duy nhất; không có manifest khác mang version (đã quét toàn repo).

## Kết luận

Plan tổng thể sound về tương thích 3.12.0 (R2/R4/dispatcher/_to_vn_day_bounds/build). Hai objection O1 (test watchdog control-frame) và O2 (regression matrix thiếu module) phải được sửa trong plan trước khi dispatch coder. Sau khi plan cập nhật, auditor ghế 1 và tôi có thể re-audit nhanh; không cần reject.

---

*Auditor ghế 2 — `opencode-go/beam-contributor#max` — chỉ đọc + viết verdict, không sửa src.*
