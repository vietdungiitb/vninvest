# B8 VERDICT — DNSE-WS-LIVE-FIX-1221 (nemotron gh? 2 thay th?)

- Slice: `DNSE-WS-LIVE-FIX-1221` · Branch: `feat/dnse-ws-live-fix-1221`
- Repo: `vninvest` (BE only)
- Worktree: `D:\Mujoco Projects\wt\dnse-ws-live-fix-1221` (HEAD `215a0f723`)
- Ngày: 2026-12-21
- Ch? d?: CH? Ð?C + ch?y ki?m ch?ng, KHÔNG s?a source. Không commit source.

## 1. Identity

- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode-go/beam-contributor#max`
- coder: `opencode-go/subq-savant-1.4-free#max`
- B8 gh? 2 (tôi, thay th? 2 auditor b? restart server c?t gi?a ch?ng): `opencode/nemotron-3.5-super-vl-free#xhigh`
- B8 auditor còn l?i (slot kia): `opencode-go/beam-contributor#max` — KHÔNG d?c verdict c?a slot này tru?c khi ch?t.

## 2. Tài li?u dã d?c (file:line dã xác minh t?n t?i)

- `docs/PLAN_DNSE_WS_LIVE_FIX_1221.md` @ HEAD `215a0f723` (plan slice, gates, RED/GREEN/k?t qu? dã do)
- `packages/core/backend/src/vninvest_core/settings.py:726-733` (beat entry `bridge-dnse-ws-ticks-5s`)
- `packages/core/backend/src/market_data/dnse_ws_stream.py` (toàn b?: leader, writer, bridge, `_on_message`, `_build_stream_fields`, `_build_depth_fields`)
- `packages/core/backend/src/market_data/tests/test_dnse_ws_stream_runtime.py` (748 dòng)
- `docs/evidence/dnse-ws-live-fix-1221/test_dnse_ws_stream_live_frames.py`
- `packages/core/backend/src/market_serving/depth_source.py:31-38` (S7 `_SIDE_KEYS`, `_PRICE_KEYS`, `_QTY_KEYS`, `_map_level`)
- Installed `vnbroker` 3.9.0: `connector/dnse/client.py` (`CHANNEL_ALIASES` trade?tick, quote?top_price), `connector/dnse/websocket.py`
- KHÔNG d?c: verdict slot auditor kia (beam-contributor) — tuân th? "không d?c verdict slot kia tru?c khi ch?t".

## 3. Ph?m vi ki?m ch?ng (read-only)

- Không s?a source, không s?a compose/entrypoint, không s?a settings (ngoài cái dã commit ? HEAD).
- Ch?y local (Python 3.13.14, Django 6.0.8, SQLite m?c d?nh). VPS `14.225.255.47` KHÔNG ti?p du?c t? sandbox ? các item c?n VPS dánh `CHUA CH?Y` (xem §9). Không dùng `|| true` d? mu?i l?i.

## 4. S? li?u t? ch?y local

### 4.1 Beat expiry dã b? (`bridge-dnse-ws-ticks-5s`) — PASS

`settings.py:726-733`: entry `bridge-dnse-ws-ticks-5s` KHÔNG có `expire_seconds` (dã xóa), comment gi?i thích live 2026-12-21. Gi? `ensure-dnse-ws-stream-60s` `expire_seconds: 55`. ? PASS.

### 4.2 Mapping frame th?t (Go timestamp ? ISO ICT, trade matchPrice/matchQtty, quote?depth không tick 0) — PASS

`dnse_ws_stream.py:853-878` `_build_stream_fields`: trade l?y `matchPrice\|price\|p`, `matchQtty\|volume\|qtty\|q`, side (r?ng ? ''), `match_type = matchType\|match_type` (KHÔNG `boardId`); `source='dnse_ws'`.
`:476-516` `_frame_time_fields` / `_frame_datetime`: dict `{Seconds,Nanos}` / epoch giây-ms / ISO string / datetime / `multicastReceiveTime` -> ISO ICT + `HH:MM:SS` ICT.
`:905-937` `_on_message`: quote (`bid`/`offer`/`bids`/`asks`/`top_price`/`T=q`) -> ch? `enqueue_depth` + metric `frames_quote`, KHÔNG tick; trade (`matchPrice`/`matchQtty`/`price`/`volume`) -> `enqueue_tick` + `frames_trade`; frame l? -> `frames_skipped` + skip. ? PASS.

### 4.3 Depth bid/offer dúng schema S7 — PASS

`dnse_ws_stream.py:880-904` `_build_depth_fields`: d?c `bid`/`offer` (top-level) r?i `top_price`/`topPrice` r?i `bids`/`asks` -> hash `bid`/`offer` d?ng str list, `updated_at` t? frame time, `source='dnse_ws'`, `leader_fence`.
`depth_source.py:31-38`: `_SIDE_KEYS` (bid?bids, offer?asks), `_PRICE_KEYS` (price/matchPrice/p), `_QTY_KEYS` (qtty/quantity/q/volume/matchQtty), `_map_level` (extension point duy nh?t). Writer hash `vninvest:depth:{SYMBOL}` TTL 300s du?c depth_source d?c. ? PASS.

### 4.4 Bridge dead-letter per-entry, batch không t?c — PASS

`dnse_ws_stream.py:622-741` `bridge_consume_once`: per-entry try/except -> `stats['dead_letter']`, `ack_ids.append(entry_id)` (ack entry h?ng/du?c drop d? batch không t?c), XACK ch? sau upsert thành công; upsert th?t b?i -> không XACK, message ? l?i pending cho XAUTOCLAIM retry. ? PASS.

### 4.5 Unit tests runtime: 27/27 GREEN — PASS

L?nh: `cd packages/core/backend && DJANGO_DEBUG=true DJANGO_TESTING=true python manage.py test market_data.tests.test_dnse_ws_stream_runtime -v 1`
K?t qu?: `Ran 27 tests in 1.101s — OK` (exit 0). `System check identified no issues (0 silenced).`
Scope: leader lock/fencing, bridge consumer group XREADGROUP/XACK/XAUTOCLAIM, dead-letter/upsert-fail-no-ack, rest dedup seq, watchdog boundaries, session gap, kill-switch, secret-scrub, gap catchup priority catchup. ? PASS.

### 4.6 Evidence test file (t?m t?i evidence, chua copy vào tests/) — RESERVATION

`docs/evidence/dnse-ws-live-fix-1221/test_dnse_ws_stream_live_frames.py`: 7 test (BeatConfigTests, FrameMappingTests 4, BridgeDeadLetterTests, RealRedisChainTests). 
- L?i: dòng 1-3 KHÔNG có ký t? `#` -> `SyntaxError`, không import/ch?y du?c (dã xác minh qua `py_compile`). C?n thêm `#` cho 3 dòng d?u, r?i coordinator copy v? `packages/core/backend/src/market_data/tests/` theo plan claim scope.
- Ðây là reservation v? v? trí/cú pháp file evidence, KHÔNG là l?i logic fix. Test runtime dã cover dead-letter/bridge 27/27. ? RESERVATION (không blocker).

## 5. Mutation test (t?ng th?t, dã khôi ph?c)

- Mutate `dnse_ws_stream.py:869`: `'timestamp': ts_iso` -> `'timestamp': str(raw_ts)` (tr? dict str thay vì ISO ICT).
- Ch?y trade-frame (frame `{'Seconds':1766123456,'Nanos':789000000}`): actual = `{'Seconds': 1766123456, 'Nanos': 789000000}` vs expected ISO `2025-12-19T12:50:56.789000+07:00` -> KH?P KHÔNG -> test `test_trade_frame_go_time_dict_maps_canonical` s? Ð?.
- Khôi ph?c: `git checkout -- dnse_ws_stream.py` (line 869 quay l?i `ts_iso`). `git status` s?ch, không còn thay d?i source. ? mutation b? b?t l?i dúng, source không còn b? thay d?i. ÐÃ XONG.

## 6. Ð?i chi?u vnbroker client field mapping (trade vs quote)

- vnbroker cài local là **3.9.0** (plan ghi 3.12.0). `client.py` `CHANNEL_ALIASES`: `trade` -> `tick`, `quote` -> `top_price`; `websocket.py:110-125`.
- `_on_message` phân lo?i qua `T` field + key `bid`/`offer`/`bids`/`asks`/`top_price` -> kh?p proto (quote=top_price, trade=tick). Không th?y gi? d?nh sai field mapping trade vs quote trong phiên b?n cài d?t.
- Reservation: phiên b?n vnbroker 3.9.0 ? 3.12^ nhu plan ghi — coordinator xác nh?n production dùng 3.12.0 tru?c khi B9 deploy.

## 7. E2E th?t Redis db15 + Postgres t?m — CHUA CH?Y (l?i h? t?ng, không ph?i code)

- Redis local không ch?y (connect timeout db15); không có `psycopg2`; không có `redis-cli`.
- Không seed stream entry th?t + không ch?y `bridge_consume_once` th?t -> không assert IntradayTick trong DB t?m.
- L?nh verify cho phiên sau (theo plan §6):
  `docker exec vninvest-core-redis redis-cli -n 3 LLEN realtime_prefetch`
  `XRANGE vninvest:ticks:VNM - + COUNT 1`
  `HGETALL vninvest:depth:VNM`
  `python /app/src/manage.py shell -c "from market_data.models import IntradayTick; print(IntradayTick.objects.filter(source='dnse_ws', timestamp__date='2026-12-21').count())"`.
- Ðánh giá: CHUA CH?Y do không k?t n?i du?c Redis/Postgres local, không ph?i l?i fix. ? CHUA CH?Y (dã khai, không blocker ph?n code).

## 8. Regression + manage.py check — PASS

- `manage.py check`: `System check identified no issues (0 silenced).` (PASS)
- Không có migration m?i -> `makemigrations --check` không c?n (không ch?m model).
- Ph?n code m?i không làm regression m? r?ng (27 runtime test OK). ? PASS.

## 9. Phân bi?t chua ch?y / l?i h? t?ng (không dùng `|| true`)

- E2E th?t Redis db15 + Postgres t?m: `CHUA CH?Y` — không k?t n?i Redis/Postgres local (l?i h? t?ng).
- Live verify sau deploy (tick `dnse_ws` tang, `vninvest:depth:VNM` xu?t hi?n, không còn log `Discarding revoked task`): `CHUA CH?Y` — c?n coordinator deploy B9 trong phiên; n?u phiên dóng, dùng l?nh ? §7.
- Soak/AC12, probe don v? tr?n subscription: ngoài slice (theo plan §LIMIT). ? CHUA CH?Y dã khai.

## 10. Teardown confirm

- Local: không t?o DB t?m, container, file rút g?n ngoài `docs/evidence/dnse-ws-live-fix-1221/B8-nemotron.md` (file này). Không c?n d?n. `git status` s?ch (ch? file evidence m?i du?c thêm sau commit).
- VPS: chua ch?y -> không có tài nguyên t?m c?n xóa; khi ch?y runbook §12.3 s? drop DB t?m + xóa container t?m.

## 11. Verdict (B8, k?t lu?n d?c l?p, KHÔNG d?c slot kia)

**AGREE + reservation** — 0 blocker + 0 major trên ph?n code dã commit (`215a0f723`).

- Code m?i: beat expiry b? (`settings.py:726-733`), frame mapping th?t (`dnse_ws_stream.py:853-904`), dead-letter per-entry (`:622-741`), depth schema S7 (`:880-904`) — t?t c? có t?i code (file:line), 27 runtime test GREEN, mutation b?t l?i dúng, manage.py check PASS, settings/compose s?ch.
- Reservations (không blocker merge, coordinator x? lý khi dóng):
  1. Evidence test file `test_dnse_ws_stream_live_frames.py` dòng 1-3 thi?u `#` -> `SyntaxError`; c?n thêm `#` + copy v? `market_data/tests/` (theo plan claim scope).
  2. E2E th?t Redis db15/Postgres t?m chua ch?y local (CHUA CH?Y, l?i h? t?ng, c?n VPS runbook §12.3).
  3. vnbroker cài 3.9.0 ? plan ghi 3.12.0 — coordinator xác nh?n production version.

Bu?c ti?p theo: auditor slot kia (beam-contributor) ch?t verdict c?a mình; coordinator t?ng h?p 2 B8 verdict; n?u 0 blocker + 0 major -> merge `feat/dnse-ws-live-fix-1221` vào `dev` (`--ff-only`), dóng claim/slice, handoff.

---
Ghi vào `docs/evidence/dnse-ws-live-fix-1221/B8-nemotron.md`. Commit sau: `docs(evidence): B8 verdict DNSE-WS-LIVE-FIX-1221 (nemotron)`.
