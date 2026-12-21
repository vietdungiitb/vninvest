# B8 verdict — DNSE-WS-LIVE-FIX-1221 (beam, auditor 1)

**Slice:** `DNSE-WS-LIVE-FIX-1221` · **Plan:** `docs/PLAN_DNSE_WS_LIVE_FIX_1221.md` · **Worktree HEAD:** `215a0f723` · **Ngày audit:** 2026-12-21.

## Identity

- coordinator: `opencode-go/muse-ember-1.1-free`
- coder: `opencode-go/subq-savant-1.4-free#max`
- auditor 1 (bản này): `opencode-go/beam-contributor#max`
- auditor 2: `opencode/nemotron-3.5-super-vl-free#xhigh`
- Nguồn kiểm: code thật worktree + VPS staging `root@14.225.255.47` (BatchMode) + vnbroker trong image `vninvest-core-api:cutover`. Chỉ đọc + chạy kiểm chứng, không sửa source. Không đọc verdict slot kia.

## Verdict

**PASS** — 0 blocker, 0 major. Tất cả kiểm chứng tự chạy PASS; mutation gate bắt đúng vi phạm; teardown VPS xác nhận.

## Số liệu tự chạy (VPS, image `vninvest-core-api:cutover`, DB tạm `dnsewsb8`, Redis db 15, teardown `WITH (FORCE)`)

1. `manage.py check`: `System check identified no issues (0 silenced).` — RC 0.
2. `market_data.tests.test_dnse_ws_stream_live_frames` (7 tests, strip 3 dòng NOTE đầu vì file evidence không phải module Python hợp lệ — chạy bằng bản copy đã bỏ NOTE): `Ran 7 tests ... OK (skipped=1)` — RC 0. Skip = E2E real-Redis mặc định.
3. S3 4 module + S7 depth (88 tests):
   `market_data.tests.test_dnse_ws_stream_dedup`, `..._config_session`, `..._runtime`, `..._prodpath`, `market_serving.tests.test_depth_chart_ws_0122`: `Ran 88 tests ... OK (skipped=1)` — RC 0.
4. E2E writer → Redis stream → bridge → IntradayTick (Redis db 15 + Postgres tạm, `DNSE_LIVE_FIX_REAL_REDIS=1`): `Ran 1 test ... OK` — RC 0.
5. Tổng hợp sau restore sạch: 95 tests `OK (skipped=2)` — RC 0.

## Mutation testing

(a) Re-add `'expire_seconds': 10` vào beat entry `bridge-dnse-ws-ticks-5s` trong `settings.py` (container, không sửa worktree): `BeatConfigTests::test_bridge_beat_has_no_expire_seconds` → `FAILED (failures=1)` — RC 1. Restore từ `/tmp/settings.py` sạch: PASS lại.

(b) Phá `_frame_datetime` để trả nguyên dict (không parse Go `{Seconds,Nanos}`): `FrameMappingTests::test_trade_frame_go_time_dict_maps_canonical` → `ERROR (AttributeError: 'dict' object has no attribute 'astimezone')`, 3 errors tổng — RC 1. Restore từ `/tmp/dnse_ws_stream_fresh.py` sạch: PASS lại.

## Đối chiếu mapping với vnbroker thật trong container

- Image dùng `vnbroker 3.12.0` (task ghi 3.11.0; thực tế trong image cutover là 3.12.0).
- `vnbroker/connector/dnse/ws_channels.py`: `CHANNEL_ALIASES` `trade -> tick`, `quote -> top_price`. Data frame được phân loại bằng field `T` (`_dispatch_data`: `msg_type = data.get("T")`); `_handle_message` gọi `_dispatch_data` khi không phải control frame.
- `_TRADES_COLUMN_MAP` (`vnbroker/explorer/dnse/quote.py`) xác nhận tên field thật: `matchPrice -> price`, `matchQtty -> volume`. Test live_frames dùng đúng `matchPrice`/`matchQtty`.
- Timestamp: vnbroker chỉ pass-through JSON, không xử lý `Seconds`/`Nanos`; server DNSE (Go) serialize `time.Time` thành `{Seconds, Nanos}` — khớp evidence live trong plan (entry WS có `timestamp/time` dạng dict `{'Nanos','Seconds'}`). Test dùng `time: {'Seconds': 1766123456, 'Nanos': 789000000}` → `_frame_datetime` parse đúng → ISO ICT `2025-12-19T12:50:56.789000+07:00`.
- Quote frame: test dùng `T='q'`, `bid`/`offer` top-level; `_on_message` classify quote qua `msg_type in {'q','quote','top_price'}` hoặc key `bid`/`offer`/`bids`/`asks`; chỉ ghi depth, không tick. Khớp.
- `boardId` không được dùng làm `match_type` (test assert `match_type == ''`). Code: `match_type = payload.get('matchType') or payload.get('match_type') or ''`. Đúng.

## Đọc diff — rủi ro

1. Bỏ `expire_seconds` cho bridge: task tồn đọng chạy lại không gây hại DB vì dedup idempotent — WS source dùng `dedup_key = "ws:{symbol}:{entry_id}"` (`_build_tick_row_from_stream`), `_upsert_tick_rows` dùng `bulk_create(..., ignore_conflicts=True)`. Chạy lại cùng entry_id → cùng dedup_key → ignore_conflict, không duplicate. Bridge consumer group + XACK sau upsert giữ pending retry khi fail. Rủi ro còn lại: dữ liệu stale được xử lý trễ (acceptable, tốt hơn mất việc); queue `realtime_prefetch` có thể backlog lớn khi worker chậm — không phải lỗi correctness.
2. Quote frames không còn ghi tick price=0: `_on_message` quote branch `return` sau `enqueue_depth`; không gọi `enqueue_tick`. `_write_one` chỉ `XADD` khi `item.fields` truthy; depth item có `fields={}` nên không XADD. Xác nhận qua code + test `test_quote_frame_writes_depth_not_tick` (ticks == []).
3. Depth fields khớp `depth_source.py` (S7): writer ghi `bid`/`offer` = `str(list)` (Python repr) + `updated_at` ISO + `symbol`/`source`/`leader_fence`; `_decode` trong depth_source thử `json.loads` rồi `ast.literal_eval` (Python repr) → list dict `{price, qtty}`; `_map_level` đọc `_PRICE_KEYS` (price/matchPrice/p) và `_QTY_KEYS` (qtty/quantity/q/volume/matchQtty). Test `test_s7_depth_source_reads_written_hash` PASS (bids[0].price=52.7, asks[0].price=52.9, volume=100).

## Teardown VPS

- Container `dnseb8tmp` removed.
- DB `dnsewsb8` dropped `WITH (FORCE)` → còn 0 DB tên đó.
- Redis db 15 flushed.
- Temp files `/tmp/*` còn lại không ảnh hưởng production.

## Kết luận

B8: PASS. 0 blocker + 0 major. live_frames 7/7 (skip E2E mặc định, E2E riêng PASS), S3 4 module + S7 depth 88/88, mutation 2/2 RED đúng, teardown xác nhận. Live verify sau deploy giữ `CHƯA CHẠY` theo slice (coordinator B9).
