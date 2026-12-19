# B3 FINAL Verdict — DNSE-WS-REALTIME-0121 (seat hy4)

- Ngày: 2026-12-19 (thứ Bảy, ngoài phiên ICT).
- Auditor ghế 2: `opencode/hy4-flash-free#high`.
- Identity (theo brief): coordinator `opencode-go/muse-ember-1.1-free` · planner `opencode-go/beam-contributor#max` · coder dự kiến `opencode-go/iceman-contributor-free` (highest-variant: none-available) · auditor còn lại `opencode-go/subq-savant-1.4-free#max`.
- Target: `docs/PLAN_DNSE_WS_REALTIME_0121.md` @ `ed2b1f1d1` (revision B3 vòng 3 / cuối, 305 dòng); worktree `D:\Mujoco Projects\wt\dnse-ws-realtime-0121`, branch `feat/dnse-ws-realtime-0121`.
- Heartbeat đầu phiên: `npm run claim:heartbeat -- --slice DNSE-WS-REALTIME-0121` exit 0.
- Đã đọc: verdict r3 của chính mình `B3-hy4-r3.md` (0f72626e5) + verdict r3 slot kia `B3-subq-go-r3.md` (66219862c). KHÔNG đọc verdict final của slot kia trước khi chốt.
- Chế độ: chỉ đọc + viết verdict; mọi kết luận tự mở `file:line` / lệnh read-only trên VPS; KHÔNG sửa source.

## Verdict

**NEED_REVISION** — Blocker: 2 · Major: 3 · Minor: 4. Cổng B3 (0 blocker + 0 major) KHÔNG đạt. Đây là vòng cuối theo brief; objection còn lại được phân loại rõ ở dưới để coordinator quyết định waiver hoặc mở vòng sửa khác, KHÔNG tự âm thầm chấp nhận.

Rev3 đã đóng đúng B1, B2 (thiết kế tổng quát), M3, K1, K2 và gần như đóng M2/M4. Tuy nhiên rev3 tạo ra **2 blocker mới**: (N1) dedup key chỉ dùng stream entry ID gây va chạm chéo symbol; (N4) inject env qua `compose.staging.env` không bao giờ tới container worker vì compose không có `environment:` mapping/`env_file:` — feature vẫn chết ở B9. Thêm 3 major còn mở: XREAD vs consumer group mâu thuẫn, REST catch-up không có stream entry ID để dedupe, và AC2/AC7/AC9 vẫn chưa copy-paste được.

## Bảng đóng/mở B1/B2/M1-M4 (verdict r3 của mình)

| ID | Trạng thái @ rev3 | Bằng chứng tự verify | Residual |
|---|---|---|---|
| B1 priority `'catchup'` | **ĐÓNG** | Plan §3:45 + §5.6:134 ghi rõ dùng `priority` tại CẢ 2 acquire `vnbroker_adapter.py:1599` (trong `_fetch_dnse_raw_trades`, chỉ có 1 caller nội bộ tại `:1676`) và `:1678` (fallback). AC6:234 spy đúng điểm acquire + assert `priority='catchup'`, domain `intraday_tape_history`, circuit `intraday_history`, chain `['DNSE']`; không còn mock hàm ngoài. `provider_budget.py:34,86` xác nhận `catchup` protected. | — |
| B2 dedupe | **ĐÓNG MỘT PHẦN → BLOCKER mới N1/N2/N3** | Plan §5.5:127 bỏ presence 4-tuple + `assign_dedup_keys` theo batch (đúng), đổi sang dedup theo stream entry ID, AC6:234 + §9:259 khoá test 2 tick cùng tuple khác entry và replay cùng entry. | **N1** cross-symbol ID collision; **N2** XREAD vs consumer group; **N3** REST catch-up không có entry ID |
| M1 env injection | **KHÔNG ĐÓNG → BLOCKER mới N4** | Plan §3:61/§5.2:105 nói inject qua `compose.staging.env` + recreate 2 worker, default `DNSE_WS_ENABLED=false` fail-closed. Nhưng `docker-compose.prod.yml:266-283`, `docker-compose.staging.yml:82-91` KHÔNG map `DNSE_WS_*`, và KHÔNG có `env_file:` active (`grep env_file docker-compose*.yml` chỉ ra 3 dòng bị comment ở `:337,:389,:435`). `scripts/deploy-staging.sh:14-17` dùng `--env-file` chỉ để interpolate compose, không inject container env. | **N4** |
| M2 AC copy-paste | **ĐÓNG MỘT PHẦN → MAJOR** | AC1:224 dùng `docker exec vninvest-core-worker-realtime-stream python /app/src/manage.py shell -c "..."` (đúng container name, đúng path, không đi qua entrypoint), AC3/AC10/AC12 dùng `docker exec vninvest-core-redis redis-cli -n 3 ...` (lệnh tự đo `PONG` thành công; host `command -v redis-cli` = `NO_REDIS_CLI`). | **N5**: AC2:226 còn `shell -c "..."`, AC7:236 không có lệnh, AC9:240 các `GET ...` thiếu prefix |
| M3 session fail-closed | **ĐÓNG** | Plan §5.3:114-115: thứ tự enabled → session → lock → connect; service tự wrap `_session_window_open`, exception ⇒ False, không dùng semantics fail-open `realtime_prefetch.py:153-155`, không pre-connect; §9:255 unit test mock clock + exception path. | — |
| M4 Redis guard | **ĐÓNG MỘT PHẦN** | Plan §5.7:147 guard `used_memory` > 512MB ⇒ từ chối XADD + metric, §AC12:246 có lệnh `INFO memory`, `XLEN`, `TTL`, `--scan ... | wc -l`, "test với threshold rút ngắn"; §9:258 unit guard. | minor N6 (lệnh threshold rút ngắn chưa cụ thể; env lại dính N4) |

## Đóng K1/K2 của subq-go r3

| ID | Trạng thái | Bằng chứng |
|---|---|---|
| K1 AC1 entrypoint/env/đường dẫn | **ĐÓNG** | AC1:224 bỏ `docker compose run`/`vninvest-core-api`/`manage.py` sai path; dùng `docker exec` thẳng container worker + `/app/src/manage.py` (`Dockerfile:74`, `entrypoint.sh:10-11`) và gọi task **đồng bộ** để env worker có hiệu lực. |
| K2 catch-up `_fetch_dnse_realtime_frame` "không gate" | **ĐÓNG** | Plan §5.6:133/141sửa dùng `_fetch_intraday_frame`; tự verify `vnbroker_adapter.py:337-411`: circuit `acquire_probe(source, domain='realtime')` :349, budget `acquire_provider_budget('DNSE', domain='intraday', priority='normal')` :364, routing `get_provider_chain('intraday', ...)` qua `_build_intraday_source_candidates` :209-216. Helper private `:304` không còn nằm trên đường catch-up. |

## Findings MỚI do revision 3 tạo ra

### N1 [BLOCKER] `dedup_key = f"ws:{stream_entry_id}"` va chạm chéo symbol

- Plan §5.5:127: "Công thức: `dedup_key = f"ws:{stream_entry_id}"` (hoặc `f"{symbol}:{stream_entry_id}"`) — mỗi entry ID duy nhất". Nhận định "mỗi entry ID duy nhất" là SAI ở phạm vi toàn Redis: stream ID chỉ duy nhất **trong một stream**. Các stream `vninvest:ticks:VNM` và `vninvest:ticks:VCB` độc lập, cả hai có thể phát sinh cùng ID (vd `1766123456789-0`) khi XADD cùng mili-giây.
- `IntradayTick.dedup_key` có `UniqueConstraint` **toàn bảng** (`models.py:357,371-375`; migration `0016`), không phải per-symbol. Nếu coder chọn biến thể đầu (plan đưa ra trước), tick của symbol thứ 2 bị `ignore_conflicts` nuốt im lặng — đúng lỗi mất dữ liệu mà B2 được mở ra để sửa.
- Fix bắt buộc: bỏ biến thể không có symbol; chốt `dedup_key = f"ws:{symbol}:{stream_entry_id}"` (hoặc hash của bộ ba) + AC: 2 stream khác symbol có cùng entry ID ⇒ 2 row. Xoá câu "mỗi entry ID duy nhất".

### N2 [MAJOR] Cơ chế bridge mâu thuẫn: `XREAD` + `last_id` VÀ consumer group + ACK

- Plan §5.5:126: "`XREAD` ... với `last_id` lưu tại key `dnse:ws:bridge:last_id:{symbol}`; crash ⇒ replay từ last_id" rồi ngay sau "Consumer group + ack sau ghi để replay xử lý pending an toàn".
- `XREAD` (không group) và `XREADGROUP` (có group, cần `XGROUP CREATE ... MKSTREAM` + `XACK`, pending/XAUTOCLAIM) là hai cơ chế loại trừ nhau. Nếu dùng XREAD grup tạo ra vô nghĩa, ACK không bao giờ chạy; nếu dùng XREADGROUP thì `last_id` không bao giờ tiến, restart replay từ đầu hoặc bỏ sót pending chưa ack.
- Fix: chọn MỘT. Khuyến nghị: `XREADGROUP` + group per discovered stream (`XGROUP CREATE key grp 0 MKSTREAM`), `XACK` sau upsert thành công, `XAUTOCLAIM` pending quá TTL; bỏ `last_id` hoặc chỉ giữ làm metric. Ghi rõ trong §5.5 + AC.

### N3 [MAJOR] Catch-up REST không có stream entry ID để dedupe

- Plan §5.6:138: "Fetch là full-day; lọc `timestamp >= gap_start` ở sink bridge; dedupe theo stream entry ID" và AC6:234 lặp lại "sink bridge dedupe theo stream entry ID".
- `fetch_intraday_tape_history` (`vnbroker_adapter.py:1625-1693`) trả `list[dict]` từ provider, **không** đi qua `XADD vninvest:ticks:*`, nên không có entry ID. Công thức §5.5:127 `ws:{...}` vô nghĩa với đường này.
- Fix: tách key theo nguồn — WS dùng `ws:{symbol}:{entry_id}`, REST catch-up dùng `rest:{symbol}:{timestamp}:{seq}` (hoặc `build_dedup_key` có `source='catchup'`); viết rõ trong §5.6/AC6 và test cross-source.

### N4 [BLOCKER] `compose.staging.env` không inject được env vào container worker

- Plan §3:61 + §5.2:105 khẳng định inject `DNSE_WS_*` qua `compose.staging.env` trên VPS + recreate 2 worker, "không sửa file compose trong repo".
- Code thật: `docker-compose.prod.yml:266-283` và `docker-compose.staging.yml:82-91` liệt `environment:` cố định, KHÔNG có biến `DNSE_WS_*`; `grep env_file docker-compose*.yml` chỉ có 3 dòng bị comment (`docker-compose.prod.yml:337,389,435`). `scripts/deploy-staging.sh:14-17`: `docker compose --env-file /opt/vninvest/compose.staging.env -f docker-compose.prod.yml -f docker-compose.staging.yml` — `--env-file` chỉ cấp giá trị **interpolate** (`${VAR}`) cho compose, không đưa biến vào container khi không có `environment:` mapping.
- Tự đo trên VPS: `grep -c DNSE_WS /opt/vninvest/compose.staging.env` = 0; container worker env không có DNSE_WS. Dù planner thêm dòng vào env file, `docker compose config` vẫn không sinh env cho worker; task đọc default `false` ⇒ thoát ngay. B9 không thể bật feature.
- Fix (chọn 1, ghi rõ owner): (a) coordinator thêm `DNSE_WS_*: ${DNSE_WS_*:-false}` vào `environment:` của 2 service trong compose (deny-list, handoff có chữ ký) rồi recreate; hoặc (b) dùng `env_file:` có thật cho 2 service (cũng là sửa compose). "Chỉ sửa env file + recreate" là không đủ — phải sửa luôn mapping. Ghi AC kiểm `docker exec vninvest-core-worker-realtime-stream env | grep DNSE_WS_ENABLED`.

### N5 [MAJOR] M2 chưa đóng hoàn toàn: AC2/AC7/AC9 không copy-paste

- AC2:226: `docker exec ... python /app/src/manage.py shell -c \"...\"` — nội dung `-c` vẫn là dấu `...` placeholder; AC2 K7 chưa sửa dù §13:305 tuyên bố đóng.
- AC7:236: "`DNSE_WS_ENABLED=false` chạy task 60s" — không có lệnh `docker exec -e ...` cụ thể; không đo được exit code.
- AC9:240: chỉ câu đầu có prefix `docker exec vninvest-core-redis redis-cli -n 3`; các dòng `GET core:1:metrics:...` viết tắt, dán thẳng vào shell host sẽ lỗi (`redis-cli` không có trên host — tự đo `NO_REDIS_CLI`).
- Fix: viết đủ lệnh cho 3 AC, kèm exit code kỳ vọng (L-V01); cập nhật §13:305 cho đúng sự thật.

### N6 [MINOR] AC12 "test với threshold rút ngắn" thiếu lệnh và dính N4

§AC12:246 nói test ngưỡng thấp nhưng không nêu cách set `DNSE_WS_REDIS_MEMORY_GUARD_MB` trong worker (phải `docker exec -e ...` hoặc env mapping như N4). Thêm lệnh cụ thể + assert log `DNSE_WS_REDIS_MEMORY_GUARD`.

### N7 [MINOR] §5.2:104/§5.4:121 vẫn nói gọi `_session_window_open` trực tiếp

§5.3:115 đã đúng (tự wrap fail-closed), nhưng hai chỗ trên chưa nhắc wrapper ⇒ coder có thể gọi helper fail-open. Thêm "(qua wrapper fail-closed §5.3:115)" ở cả hai.

### N8 [MINOR] AC8 placeholder + AC11 thiếu `cd /opt/vninvest`

AC8:238 vẫn `grep -F '<sample-secret-value>'` (phải thay bằng giá trị mẫu thật hoặc định nghĩa biến); AC11:244 dùng `docker compose ps ...` mà không nói chạy từ `/opt/vninvest` với `--env-file` như deploy script.

## Xác nhận đúng không objection

- B1: 2 điểm acquire `:1599`,`:1678` được chỉ đích danh; spy ở tầng acquire, không mock hàm ngoài; `provider_budget.py:34,86` protected priority đúng; `provider_routing.py:99-104` trả `list[str]`.
- K2: `_fetch_intraday_frame:337-411` có đủ circuit :349, budget :364, routing :209-216; helper private `:304` không còn trên đường catch-up.
- M3: wrap fail-closed + không pre-connect + unit test mock clock/exception.
- AC1/AC3/AC4/AC10/AC12 dùng `docker exec <container_name> python /app/src/manage.py` và `docker exec vninvest-core-redis redis-cli -n 3` đúng thực tế (`Dockerfile:74`, `docker-compose.yml:65`, tự đo `PONG`).
- Guard/retention: exact MAXLEN 500, TTL 300s, cardinality 200, REST writer approximate vẫn được ghi rõ §5.7:149; AC12 có lệnh đo.
- Env table tách computed config (§5.10:183); renew `max(1, TTL//3)` (§5.3:110); fence `INCR` + bridge drop-old (§5.3:111); regression list mở rộng (AC10:242); `tasks.py (MỚI)` (§3:44); arithmetic universe (§5.1:88); identity/lessons/runbook/health đúng.

## CHƯA CHẠY

- Probe live `subscriptions_max` + đơn vị, schema tick, quota: CHƯA CHẠY (ngoài phiên); lệnh AC2 sau khi sửa N5, hẹn thứ Hai 2026-12-21 09:00 ICT.
- AC1/AC2/AC3/AC9/AC11/AC12 runtime trên staging, soak 8h, gap có ngắt thật: CHƯA CHẠY (chưa có code, B3 chỉ audit plan).
- Inject env thật vào worker (N4): CHƯA THỬ — đang phân tích tĩnh compose + self-test interpolation; không tuyên bố PASS.

## Đề xuất xử lý (coordinator quyết định)

- Bắt buộc sửa trước B5: **N1** (thêm symbol vào dedup key + AC), **N4** (compose env mapping do coordinator, handoff + AC).
- Nên sửa cùng: **N2** (chọn XREADGROUP hoặc XREAD), **N3** (key riêng cho REST catch-up), **N5** (AC2/AC7/AC9 copy-paste).
- Minor N6-N8 có thể waiver có lý do trong evidence nếu coordinator chốt, nhưng phải ghi rõ không âm thầm chấp nhận.
- Không có source nào bị sửa; chỉ file verdict này được ghi.

