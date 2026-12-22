# Fix live khẩn — DNSE-WS-LIVE-FIX-1221

> **Slice:** `DNSE-WS-LIVE-FIX-1221` · **Branch:** `feat/dnse-ws-live-fix-1221` (từ `dev` `c9c704e96`) · **Claim:** `DNSE-WS-LIVE-FIX-1221`
> **Worktree:** `D:\Mujoco Projects\wt\dnse-ws-live-fix-1221` · **HEAD:** `91ff5ce35` (claim) · **Ngày:** 2026-12-21 (phiên live, fix trong phiên)
> **Identity:** coordinator `opencode-go/muse-ember-1.1-free` · planner S3 gốc `opencode-go/beam-contributor#max` · worker (tôi) `opencode-go/subq-savant-1.4-free#max` · B8 `opencode/hy4-flash-free#high` / `opencode-go/beam-contributor#max` / `opencode/nemotron-3.5-super-vl-free#xhigh` (xoay vòng, không tự audit).
> **Waiver B3:** bugfix live khẩn trong phiên (trước 15:00 ICT), dựa trên bằng chứng B8 đã có (B8-subq-go/ B8-deepseek-r2); B3 đầy đủ không kịp trước khi phiên đóng. Ghi rõ để B8 rà lại.

## Bằng chứng đã đo (coordinator, 21/12 ~10:40 ICT)

- WS connect thật; leader fence=1; `last_frame_age=0`; `subscriptions=2`.
- `vninvest:ticks:VNM` XLEN≈506: entry đầu (10:12:53, REST) đúng schema; entry WS sai: `timestamp/time` dạng dict `{'Nanos','Seconds'}`, price 0/53, side rỗng, `match_type=G1`, có `source=dnse_ws`.
- Group `dnse_ws_bridge`: pending=200 (đo sáng), lag≈505 (đo lại 11:0x); DB 0 tick `source=dnse_ws`; `vninvest:depth:VNM` không tồn tại.
- Log worker realtime-prefetch: `Discarding revoked task: market_data.tasks.bridge_dnse_ws_ticks[...]` nhiều id mới khác nhau.

## Nguyên nhân gốc (đã chứng minh)

1. **"Revoked" thực chất là EXPIRED.** Celery 5.7.0 `Request.revoked()`: `expired = self.maybe_expire()` khi `self.expires`, và mọi lý do (expired/revoked_by_id/revoked_by_header) đều log cùng chuỗi `Discarding revoked task: %s[%s]` (đọc source trong container `vninvest-core-worker-realtime-prefetch`). Task attrs: `expires=None, time_limit=None, soft_time_limit=None, acks_late=False`; PeriodicTask row `expires=None`. Nguồn expiry DUY NHẤT là beat entry `bridge-dnse-ws-ticks-5s` `expire_seconds: 10` (`vninvest_core/settings.py:726-731`). Backlog `realtime_prefetch` >10s => message mới bị discard trước khi chạy. Đã thấy `LLEN realtime_prefetch=66` khi kiểm.
2. **Writer map sai frame thật 3.12.0:** trade frame dùng `matchPrice/matchQtty/time{Seconds,Nanos}`; quote frame có `bid/offer` ở top level với `T=q` (đo thật trong `vnbroker/docs/provider/DNSE_WEBSOCKET.md:74-95,174-181`). Code hiện `_build_stream_fields` lấy `time` dict -> str(dict), `match_type` fallback `boardId` -> G1; `_build_depth_fields` chỉ đọc `top_price`/`topPrice` nên quote thật không ghi depth; `_on_message` ghi quote thành tick price 0.
3. **Entry hỏng làm tắc/xoá batch:** `_build_tick_row_from_stream` có thể raise/None; bad entries bị ack nhưng không có dead-letter count, pending treo khi task chết giữa chừng.

## Fix trong claim

- `vninvest_core/settings.py`: bỏ `expire_seconds` của bridge (hoặc nâng >=300s) + comment; giữ `ensure` 55s.
- `market_data/dnse_ws_stream.py`:
  - `_frame_time_iso`: dict `{Seconds,Nanos}` / epoch / ISO / datetime / `multicastReceiveTime` -> ISO ICT; `time` HH:MM:SS ICT.
  - `_build_stream_fields`: trade = `matchPrice|price|p`, `matchQtty|volume|q`, side (rỗng -> ''), `match_type = matchType|match_type|''` (KHÔNG boardId).
  - `_build_depth_fields`: đọc `bid/offer|bids/asks|top_price` -> field hash `bid`, `offer` dạng str list, `updated_at` từ frame time; schema S7 `depth_source.py:31-38,163-223` đọc được.
  - `_on_message`: quote (bid/offer/top_price/T=q) -> chỉ depth, KHÔNG tick; trade -> tick; frame lạ -> skip + metric `core:1:metrics:dnse_ws:frames_{trade,quote,skipped}`.
  - `StreamWriter`: `enqueue_depth()` + `_write_one` chỉ XADD khi có fields.
  - `bridge_consume_once`: per-entry try/except -> `stats['dead_letter']`, ack entry hỏng, không tắc batch.
- Tests: `test_dnse_ws_stream_live_frames.py` (mới; TẠM lưu tại `docs/evidence/dnse-ws-live-fix-1221/` vì claim chưa gồm `market_data/tests/` - coordinator mở rộng claim rồi copy về `packages/core/backend/src/market_data/tests/`) + `test_dnse_ws_stream_runtime.py` (bridge dead-letter, real frame qua client thật offline) + `market_serving/tests/test_depth_ws_0122.py` (S7 đọc hash sau writer).

## Gates (VPS §12.3, DB tạm riêng, Redis db test riêng, teardown)

1. RED: test live-frames trên code hiện tại (dict timestamp, quote->tick, depth rỗng) phải ĐỎ.
2. GREEN: targeted 4 module S3 + live-frames + S7 depth.
3. Regression AC10 subset S3/S7 + `manage.py check`.
4. E2E writer->stream->bridge->DB (Redis db test + Postgres tạm) 1 tick dnse_ws.
5. Deploy/live verify do coordinator B9 sau B8 nhanh — `CHƯA CHẠY` trong slice này nếu phiên đóng.

## Rollback

Revert commit (không compose/entrypoint, không migration). Bridge giữ consumer group nên không mất dữ liệu khi rollback; tăng tạm `expire_seconds` không cần revert code nếu khẩn.

## LIMIT

3 vòng fix. Live DNSE thật: `CHƯA CHẠY` tới khi coordinator deploy.
## Kết quả gates (VPS staging, DB tạm riêng, Redis db15 cho E2E, teardown WITH (FORCE))

- **RED** baseline `91ff5ce35` + test mới (`live_frames`): `Ran 7 tests` - `FAILED (failures=4, errors=2, skipped=1)` - **RC 1**.
- **GREEN** fixed `live_frames`: `Ran 7 tests` - `OK (skipped=1)` - **RC 0** (skip = E2E real-Redis mặc định).
- **GREEN** S3 4 module + S7 depth: `Ran 88 tests` - `OK (skipped=1)` - **RC 0**.
- **GREEN** E2E writer->Redis stream->bridge->IntradayTick (Redis db15 + Postgres tạm): `Ran 1 test` - `OK` - **RC 0**.
- `manage.py check`: `System check identified no issues (0 silenced).` - **RC 0**.
- Teardown: DB tạm drop `WITH (FORCE)`, `dnse_ws*` còn 0; Redis db15 flush.
- Lưu ý: teardown test DB của suite S3 cần `WITH (FORCE)` (vài session còn mở khi Django DROP) - hạ tầng test, không phải lỗi code.

## CHƯA CHẠY

- Live verify sau deploy (tick `dnse_ws` vào DB tăng, `vninvest:depth:VNM` xuất hiện, bridge không còn `Discarding revoked task`): **CHƯA CHẠY** - cần coordinator deploy trong phiên; nếu phiên đóng, lệnh verify cho phiên kế:
  `docker exec vninvest-core-redis redis-cli -n 3 LLEN realtime_prefetch`, `XRANGE vninvest:ticks:VNM - + COUNT 1`, `HGETALL vninvest:depth:VNM`, `python /app/src/manage.py shell -c "from market_data.models import IntradayTick; print(IntradayTick.objects.filter(source='dnse_ws', timestamp__date='2026-12-21').count())"`.
- Soak/AC12, probe đơn vị trần subscription: ngoài slice.