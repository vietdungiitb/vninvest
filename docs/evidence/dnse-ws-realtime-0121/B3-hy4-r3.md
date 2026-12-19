# B3 Audit Verdict vòng 3 — DNSE-WS-REALTIME-0121 (seat hy4, thay deepseek hết quota)

- Ngày: 2026-12-19 (thứ Bảy, ngoài phiên ICT).
- Auditor ghế 2: `opencode/hy4-flash-free#high` (highest-variant theo brief; thay `opencode/deepseek-v4.1-flash-free#max` bị mất quota).
- Identity (theo brief, không tự suy diễn): coordinator `opencode-go/muse-ember-1.1-free` · planner `opencode-go/beam-contributor#max` · coder dự kiến `opencode-go/iceman-contributor-free` (highest-variant: none-available) · auditor còn lại `opencode-go/subq-savant-1.4-free#max`.
- Target: `docs/PLAN_DNSE_WS_REALTIME_0121.md` @ `b2a04af70` (revision B3 vòng 2, 314 dòng). Worktree `D:\Mujoco Projects\wt\dnse-ws-realtime-0121`, branch `feat/dnse-ws-realtime-0121`.
- Heartbeat đầu phiên: `npm run claim:heartbeat -- --slice DNSE-WS-REALTIME-0121` exit 0.
- Nền đã đọc (tự kiểm chứng, không tin kết luận cũ): `B3-deepseek.md` (10e5ec2c1, O1-O6 blocker + O7-O12 major), `B3-deepseek-r2.md` (untracked, r2 của chính ghế bị thay), `B3-subq-go.md` (ff3c41f77), `B3-subq-go-r2.md` (e32dbbfdf). KHÔNG đọc verdict r3 của ghế còn lại (chưa tồn tại tại thời điểm chốt).
- Chế độ: chỉ đọc + viết verdict. Mọi con số tự đo lại bằng `file:line` hoặc lệnh read-only; KHÔNG chạy code/sửa source.

## Verdict

**NEED_REVISION** — Blocker: 2 · Major: 4 · Minor: 6. Cổng B3 (0 blocker + 0 major) KHÔNG đạt. Không mở B5/B6 cho đến khi B1/B2 và M1-M4 được sửa + attestation lại.

Revision vòng 2 đã sửa đúng hướng phần lớn: launch qua Celery task trên queue có sẵn (không đụng entrypoint/compose), canonical schema khớp producer hiện hữu, beat/TASK_ROUTES/queue_policy thành file sửa thật, bridge tách queue `realtime_prefetch`, leader Lua + self-stop, watchdog 240s stamp mọi frame, session gate, auth wiring, runbook/health, AC8/AC9/AC10. Tuy nhiên còn 2 blocker gây mất tick/tiêu quota không bảo vệ và 4 major làm AC không chạy được hoặc feature không bao giờ bật được trong production.

## Đóng/mở blocker deepseek r1 (O1-O6)

| ID | Trạng thái @ rev2 | Bằng chứng tự verify | Residual |
|---|---|---|---|
| O1 Launch path entrypoint | **ĐÓNG** | Plan §3:61,63 + §5.2:92-94 dùng Celery task có sẵn; `docker-compose.prod.yml:255,284` service `core-worker-realtime-stream` `command: ["worker"]` (role hợp lệ, `entrypoint.sh:31`). Không sửa entrypoint/compose. | M1 (env không tới worker) |
| O2 Compose deny-list ngoài claim | **ĐÓNG** | Plan §3:61,63 loại compose/entrypoint khỏi SCOPE; mọi path SCOPE nằm `packages/core/backend/src/**` + plan/evidence/claims/ledger/handoffs. | M1 (env injection cần coordinator handoff) |
| O3 Gap catch-up sai API/gate | **MỞ (BLOCKER)** | Plan §3:45/§5.6:128 chỉ thêm `priority` ở `fetch_intraday_tape_history`; `vnbroker_adapter.py:1599` và `:1678` vẫn hardcode `priority='backfill'`. Circuit `intraday_history` (`:1663`) và routing `['DNSE']` (`provider_routing.py:99-104`) đã đúng; AC6:238 chỉ mock hàm ngoài. | **B1** |
| O4 Hai schema trên cùng stream | **ĐÓNG** | Plan §5.5:121 chốt 7 field canonical; producer hiện hữu `vnbroker_adapter.py:263-283` đúng `{symbol,timestamp,time,price,volume,side,match_type}` (+ additive `source`,`leader_fence`). | — |
| O5 Redis capacity/retention | **MỞ (MAJOR)** | Plan §5.7:140-142 có số thật (tự đo: `used_memory=340.08M`, `maxmemory=0`, `noeviction`, `LLEN celery=169876`, `LLEN realtime_stream=0`) + guard 512MB/200 key/exact MAXLEN; nhưng §8 AC1-11 + §9 không có AC/test guard, TTL, trim, cardinality; writer REST vẫn `approximate=True` (`vnbroker_adapter.py:281`). | **M4** |
| O6 Leader lock fencing/self-stop | **ĐÓNG MỘT PHẦN** | Plan §5.3:108-109 có Lua compare-value + PEXPIRE, renew=0 ⇒ đóng WS/dừng XADD, self-stop ≤10s, takeover ≤45s, `leader_fence` trong payload. | minor: nguồn/monotonic fence + consumer drop-old chưa đặc tả; AC1 hỏng (M2) |

## Đóng/mở major deepseek r1 (O7-O12) — tóm tắt

| ID | Trạng thái | Residual |
|---|---|---|
| O7 Session/off-hours | ĐÓNG MỘT PHẦN | **M3**: `_session_window_open` fail-open (`realtime_prefetch.py:153-155`), plan §5.3:111/§5.4:117 dùng trực tiếp; mâu thuẫn "lazy trước mở phiên" vs "ngoài phiên thoát ngay" (§5.2:104). |
| O8 vnbroker 3.11.0 | **ĐÓNG** | Tự verify local repo `vnbroker/pyproject.toml:7` = 3.11.0 và VPS `pip show vnbroker` = 3.11.0; `websocket.py:102` PONG deadline chỉ định nghĩa, `:508-513` connection_expired chỉ log, `:381-384` leak heartbeat task, `:663-677` cap theo `len(wire)`, `:534-536` await handler. Plan §5.1:79-87 mô tả đúng + wrapper xử lý đủ. |
| O9 AC/config contract | ĐÓNG MỘT PHẦN | **M2**: lệnh AC1/AC2/AC7/AC9/AC11 không copy-paste (compose service, entrypoint, manage.py path, `redis-cli` vắng trên host). |
| O10 Runbook/health | **ĐÓNG** | `docs/STAGING_VPS_RUNBOOK.md:421` tồn tại; `views_health.py:10-16` không có field commit; plan §11:292-293 dùng đúng. Residual minor: cần handoff merge-to-dev trước deploy (`scripts/deploy-staging.sh`). |
| O11 Auth/secret | **ĐÓNG** | Plan §5.8:154 resolver → `DNSEConfig` (`vnbroker/.../core/config.py:7`), None ⇒ idle + log throttle, re-resolve mỗi reconnect; AC8:246 grep theo giá trị + positive control. |
| O12 Resource/health/queue | ĐÓNG MỘT PHẦN | **M1** (env) + **M4** (không healthcheck/ngưỡng stale); queue_policy đã thành file sửa thật (§3:48, §5.2:100). |

## Findings mới vòng 3

### B1 [BLOCKER] Catch-up không truyền `priority='catchup'` xuống 2 điểm acquire thật

- Plan: §3:45 + §5.6:128 "thêm tham số `priority` vào `fetch_intraday_tape_history` (default `backfill`)"; §5.6:135 nói priority `catchup` protected + guard token; §AC6:238 assert `priority='catchup'` nhưng mock chính hàm `fetch_intraday_tape_history`.
- Code thật: `packages/core/backend/src/market_data/vnbroker_adapter.py:1625-1632` signature KHÔNG có `priority`; `:1599` (`_fetch_dnse_raw_trades`, mỗi page) và `:1678` (fallback `q.intraday(get_all=True)`) đều hardcode `priority='backfill'`. `provider_budget.py:34` `PROTECTED_PRIORITIES={'realtime','catchup',...}`, `:86-92` Lua chỉ giữ reserve cho priority KHÔNG protected; `_DNSE_SUB_BUCKET` `:41` map `intraday_tape_history → trades`, `:39` map `intraday → trades` — cùng bucket với REST realtime (`vnbroker_adapter.py:364`).
- Impact: nếu implement đúng plan, catch-up vẫn dùng `backfill` (unprotected) và có thể hút bucket `dnse:trades` về 0, làm REST realtime bị từ chối. AC6 mock hàm ngoài nên ĐẢO xanh dù đường thật sai — vi phạm L-V01/L-V04.
- Fix bắt buộc: ghi rõ trong plan cả 2 điểm sửa (`:1599`, `:1678`) nhận `priority` từ tham số mới; thêm AC gọi adapter thật (fake provider) assert budget receive `priority='catchup'`, domain `intraday_tape_history`, circuit `intraday_history`, routing `['DNSE']`, kèm cap page/token mỗi cycle; cập nhật regression (xem m5).

### B2 [BLOCKER] Bridge dedupe dùng 4-tuple và `seq_in_key` không ổn định qua XREAD batch ⇒ mất tick thật

- Plan §5.5:122: "bridge phải lọc presence theo tuple `(symbol,timestamp,price,volume)` trước insert" + dùng `assign_dedup_keys`/`dedup_key`.
- Code thật: `market_data/tick_dedup.py:1-9` nêu rõ hash phẳng theo tuple (có volume) âm thầm drop 2-5 lệnh lẻ cùng giây/cùng giá ⇒ hụt volume; `:70-92` base key gồm `side,match_type,source` + `seq_in_key` đánh số **trong từng lần gọi batch**. `models.py:356,371-375` unique chỉ trên `dedup_key`.
- Impact: (1) presence filter 4-tuple loại lệnh thật thứ 2 có cùng `(symbol,timestamp,price,volume)` dù đã được `assign_dedup_keys` phân biệt; (2) nếu XREAD replay/batch boundary cắt 2 tick cùng base tuple, `seq_in_key` khởi động lại từ 0 ở batch sau ⇒ `bulk_create(ignore_conflicts=True)` nuốt tick thứ 2. Hai cơ chế này gây mất dữ liệu đúng thứ mà slice S3 phải bảo vệ.
- Fix bắt buộc: bỏ presence 4-tuple; dùng full base key 7 field + nguồn sequence ổn định theo Redis stream ID (hoặc mở rộng `tick_dedup.py` với seq từ stream-id) và AC: 2 lệnh cùng giây/giá/volume qua 2 batch XREAD + retry phải cho 2 row; cross-source dedupe bằng key có `source` hoặc presence full-tuple có đếm số lần xuất hiện.

### M1 [MAJOR] Không có đường inject `DNSE_WS_*` vào worker container — feature chết khi deploy

- Plan §3:61,63 cấm sửa compose; §5.9:158 đặt `DNSE_WS_ENABLED` default `false` staging/prod và nói "rollback = set false + redeploy"; §5.2:102 chỉ giao coordinator nâng `CORE_WORKER_MEM_LIMIT/CPUS`.
- Code thật: `docker-compose.prod.yml:266-283` và `docker-compose.staging.yml:82-91` (service `core-worker-realtime-stream`) KHÔNG có biến `DNSE_WS_*` nào; compose chỉ inject biến được khai trong `environment:`. Task chạy trong worker container (`command: ["worker"]`, `:284`), không phải container sinh ra bởi lệnh test.
- Impact: dù code đúng, worker luôn đọc default `DNSE_WS_ENABLED=false` ⇒ beat enqueue task rồi task thoát ngay; AC1/AC2/AC7 dùng `docker compose run -e ...` chỉ set env ở container client tạm, không ảnh hưởng worker chạy `.delay()`. Không có B9 pass được.
- Fix: plan phải nêu rõ cơ chế được coordinator phê duyệt (compose deny-list do coordinator sửa + handoff trước B5, hoặc env-file/provisioning khác) kèm owner, lệnh cụ thể và AC kiểm worker `docker exec ... env | grep DNSE_WS_ENABLED` trước khi bật.

### M2 [MAJOR] AC1-AC11 không copy-paste được (compose service, entrypoint, manage.py, redis-cli)

- AC1 (`PLAN:218`): `docker compose run --rm ... vninvest-core-api python manage.py shell -c ...` — `vninvest-core-api` là `container_name`, service là `core-api` (`docker-compose.yml:56,65`). Ảnh có `ENTRYPOINT ["/app/entrypoint.sh"]` (`Dockerfile:85`), nên ROLE=`python` ⇒ `entrypoint.sh:31,78-81` in `Unknown role` + exit 1. `manage.py` nằm `/app/src/manage.py` (`Dockerfile:74`), không có `/app/manage.py`. Muốn dùng Python trực tiếp phải `--entrypoint` + `python src/manage.py ...` từ `/app` (entrypoint `cd /app`, `PYTHONPATH=/app/src`: `entrypoint.sh:10-11`).
- `redis-cli` KHÔNG có trên host VPS (đo: `ssh ... 'command -v redis-cli'` ⇒ `NO_REDIS_CLI`); phải dùng `docker exec vninvest-core-redis redis-cli -n 3 ...` (đo `PONG`). Ảnh hưởng AC1:218, AC2:222, AC7:242, AC9:250, AC11:258.
- AC2:222 `python manage.py shell` là interactive, không có lệnh; AC4:230 dùng dạng pytest `file.py::test` trong khi lệnh thứ 2 dùng Django runner; AC7:242 "chạy task 60s" không có lệnh; AC10:254 lệnh trần không có container + `CORE_DATABASE_URL` context (runbook §12:421).
- Fix: viết lại từng AC dạng copy-paste có compose `-f` overlay/env-file đúng, `--entrypoint`, `src/manage.py`, `docker exec vninvest-core-redis redis-cli -n 3`, owner + exit code kỳ vọng; giữ nguyên phần live dời thứ Hai (đã đúng ở AC3:227, AC11:259).

### M3 [MAJOR] Session gate fail-open + mâu thuẫn "lazy trước mở phiên"

- `market_serving/realtime_prefetch.py:153-155`: exception ⇒ log `fail-open` và `return True`. Plan §5.3:111 gọi trực tiếp `_session_window_open`, §5.4:117 default `DNSE_WS_SESSION_ONLY=true` dùng helper này, nhưng không wrap fail-closed và không có unit test/AC cho gate (§9:263-272 không có dòng session test).
- Plan §5.4:117 "kết nối lazy trước mở phiên" mâu thuẫn §5.2:104 "ngoài phiên thoát ngay" + nhịp beat 60s: trước mở phiên helper trả False ⇒ task exit; kết nối sớm nhất là đúng giờ mở hoặc trễ tới 60s.
- Fix: tự wrap `_session_window_open` (try/except ⇒ False) trong service mới, KHÔNG sửa S6 helper; chốt một câu: "không connect trước giờ mở; beatretry 60s ⇒ connect chậm nhất 60s sau mở phiên" (hoặc dùng timer âm tính nhưng phải nêu rõ); thêm unit test mock clock + exception path.

### M4 [MAJOR] Guard bộ nhớ/retention không có AC hay test; REST writer vẫn approximate

- Plan §5.7:141 đặt `DNSE_WS_REDIS_MEMORY_GUARD_MB=512`, `DNSE_WS_MAX_STREAM_KEYS=200`, exact MAXLEN 500, depth TTL 300s; §6:185-188 ghi vài mục CHƯA XÁC MINH. Nhưng §8 AC1-11 và §9 test matrix KHÔNG có AC nào assert: guard từ chối XADD khi vượt ngưỡng, XLEN ≤ 500, TTL depth, số stream key ≤ 200, soak không làm `celery` backlog tăng.
- Tự đo: `used_memory=340.08M`, `maxmemory=0`, `maxmemory_policy=noeviction`, 186 key `vninvest:ticks:*` TTL -1, `LLEN celery=169876`, `LLEN realtime_stream=0`. Writer REST `vnbroker_adapter.py:281` vẫn `maxlen=500, approximate=True` (XLEN có thể vượt 500 như đã đo 553) — guard chỉ áp cho WS, không áp cho đường cũ.
- Fix: thêm AC12 (hoặc gộp AC9) với lệnh `docker exec vninvest-core-redis redis-cli -n 3 ...` đo XLEN/TTL/DBSIZE/used_memory trước-sau soak + owner + ngưỡng báo động; nêu rõ guard là fail-safe toàn instance và REST writer nằm ngoài guard.

### m5 [MINOR] Regression list thiếu caller/test của `fetch_intraday_tape_history`

Plan AC10:254 chỉ 4 module. Việc thêm `priority` + sửa nội bộ adapter chạm `data_ingest/tasks.py:2712,2795,2895,2949` và các test `market_data/tests/test_provider_budget.py`, `test_circuit_v2.py`, `test_auction_isolation.py` (đều tồn tại). Thêm vào AC10 hoặc nêu lý do out-of-scope.

### m6 [MINOR] `market_data/tasks.py` chưa đánh dấu MỚI

Plan SCOPE:44 ghi `market_data/tasks.py` nhưng file KHÔNG tồn tại tại `b2a04af70` (kiểm `Get-ChildItem` trống), khác dòng 43 đã ghi `(MỚI)`. Đánh dấu để claim/audit không tưởng file có sẵn.

### m7 [MINOR] AC2 probe trần chưa định nghĩa N/đơn vị/pass criteria

Plan §5.1:88 công thức `floor(limit_live/channels_per_symbol)` là đúng nếu limit đếm số tên kênh (`websocket.py:663-677` `len(wire)`), nhưng AC2:221-223 không nói N là bao nhiêu, không đặt tên `limit_live` (lib dùng `subscriptions_max`: `:672`), không có tiêu chí ack/error rõ. Cần ghi arithmetic có điều kiện: universe ~1.9k (`PLAN:278`), ≤10 conn/user; nếu limit=100 kênh & 2 kênh/symbol ⇒ tối đa 500 symbol, limit=200 ⇒ 1000 symbol ⇒ KHÔNG phủ universe; chỉ phủ nếu limit≥200 & 1 kênh/symbol. Kết luận chỉ chốt sau probe (plan đã đúng ở §6:181, nhưng số học nên ghi sẵn dạng điều kiện).

### m8 [MINOR] Renew interval cứng 10s vs TTL env 30s

Plan §5.3:108 renew 10s cố định, §5.10:172 cho phép đổi `DNSE_WS_LEADER_LOCK_TTL`. Nếu TTL ≤ 10s thì renew sau expiry. Thêm validation `TTL > renew` hoặc `renew = max(1, TTL//3)`.

### m9 [MINOR] Fence origin/monotonicity + consumer drop-old chưa đặc tả

Plan §5.3:109 ghi `leader_fence` trong payload để consumer loại leader cũ nhưng không nói ai cấp fence (tăng đơn điệu thế nào) và bridge có thực sự drop theo fence không. Tối thiểu ghi fence = unix-ms hoặc counter Redis INCR và bridge so sánh trước khi XREAD/upsert.

### m10 [MINOR] Env table lẫn computed config

Plan §5.10:175 đưa `DNSE_WS_MAX_SYMBOLS_PER_CONN` (computed) vào bảng ENV. Tách mục "computed config" để tránh hiểu nhầm cần inject env.

## Phần tự xác nhận đúng (không objection)

- `vnbroker` 3.11.0: local `pyproject.toml:7` và VPS `pip show vnbroker` đồng nhất; `DNSEConfig` tồn tại (`vnbroker/connector/dnse/core/config.py:7`); auth in-band, URL không secret (`websocket.py:194-239`).
- Watchdog stamp mọi frame: `_handle_message` (`websocket.py:467-519`) là điểm chung cho data (`:472-474`) lẫn control (welcome/auth/ping/pong/subscribed/error) nên override subclass ở plan §5.4:115 là hợp lệ; 240s = 180s ping + 60s pong deadline có cơ sở.
- Định tuyến queue: `queue_policy.py:5-21` có `realtime_prefetch`/`realtime_stream`; `:124-130` `realtime_stream_ingest` hiện `task_routes: ()`, `periodic_tasks: ('run_stream_consumer_batch',)` (task ma) — plan §5.2:96-100 sửa đúng; `celery.py:22` default `celery`; `beat_reconcile.py:87-93` fallback `celery`; `check_scheduler_queue_drift.py:53-58` MISSING_ROW tạm thời đúng như plan.
- Circuit/budget/routing: `vnbroker_adapter.py:1663` circuit `intraday_history`; `provider_budget.py:34,37-42,86-92` protected priority + bucket `trades`; `provider_routing.py:22,38,99-104` chain `list[str]` `['DNSE']` — plan AC6:238 đã đúng dạng list.
- Schema canonical `vnbroker_adapter.py:263-283`; unique `dedup_key` `models.py:356,371-375`; migration SSOT hiện hữu.
- Runbook `docs/STAGING_VPS_RUNBOOK.md:421` §12; `/core/v1/health` không có commit (`views_health.py:10-16`) — plan §11 dùng đúng.
- Số đo staging tự verify: `LLEN celery=169876`, `LLEN realtime_stream=0`, Redis `used_memory=340.08M`, `maxmemory=0`, `noeviction`, `docker exec vninvest-core-redis redis-cli PONG` (host không có `redis-cli`).

## CHƯA CHẠY / CHƯA XÁC MINH

- Probe live `subscriptions_max` + đơn vị (limit_live), schema tick/top_price thực, quota per-key: CHƯA CHẠY (ngoài phiên, B3 chỉ đọc). Lệnh tái hiện: AC2:221-223 (sau khi sửa M2/m7) chạy thứ Hai 2026-12-21 trong phiên.
- Tick thật vào `vninvest:ticks:*`, soak 8h/reconnect, gap có ngắt thật: CHƯA CHẠY — plan AC3:227, AC11:259 đã ghi rõ + lịch; giữ nguyên.
- Runtime AC1/AC2/AC7/AC9/AC11 trên staging: CHƯA CHẠY — chưa có code, B3 chỉ audit plan.
- Đo hiệu năng catch-up/token `dnse:trades` sau fix B1: CHƯA CHẠY.

## Thứ tự sửa đề xuất (owner: planner, re-audit B3 round 4)

1. B1: truyền `priority` xuống `vnbroker_adapter.py:1599,1678` trong plan + AC path thật (blocker).
2. B2: bỏ presence 4-tuple, chốt sequence ổn định theo stream-id + AC 2 lệnh trùng tuple qua 2 batch (blocker).
3. M1: cơ chế inject env vào worker + owner/handoff (major).
4. M2: viết lại AC dạng copy-paste (`core-api`, `--entrypoint`, `src/manage.py`, `docker exec ... redis-cli -n 3`) (major).
5. M3: fail-closed session gate + test (major).
6. M4: AC guard/retention/soak (major).
7. m5-m10: bổ sung như mục findings.

Không có source nào bị sửa bởi auditor này; chỉ file verdict này được ghi.


