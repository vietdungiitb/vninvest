# Gates - DNSE-WS-LIVE-FIX-1221

## B8-fix test move (2026-12-21)

- Move: `docs/evidence/dnse-ws-live-fix-1221/test_dnse_ws_stream_live_frames.py` -> `packages/core/backend/src/market_data/tests/test_dnse_ws_stream_live_frames.py` sau khi claim mo rong `market_data/tests/**`.
- Header file: 3 dong NOTE tam-luu-evidence (khong hop le Python) -> 2 dong comment `#` ghi lich su move; module docstring giu nguyen.

Lenh + ket qua that (VPS staging §12.3, image `vninvest-core-api:cutover`, code mount tu worktree, DB tam `dnse_wsmove_a/b`, teardown WITH (FORCE), Redis db15 cho E2E):

- `manage.py test market_data.tests.test_dnse_ws_stream_live_frames --noinput`
  => `Ran 7 tests in 2.179s` - `OK (skipped=1)` - **RC 0** (skip = E2E real-Redis mac dinh).
- `DNSE_LIVE_FIX_REAL_REDIS=1 REDIS_URL=redis://vninvest-core-redis:6379/15 manage.py test market_data.tests.test_dnse_ws_stream_live_frames.RealRedisChainTests --noinput`
  => `Ran 1 test in 2.213s` - `OK` - **RC 0**.
- Teardown: DB tam drop `WITH (FORCE)`; `dnse_ws*` con 0; Redis db15 flush.

## CHUA CHAY

- Live verify sau deploy (tick `dnse_ws` vao DB, depth hash) - phu thuoc phien/DNSE; giu lich thu Hai nhu S3/S7.

## live-fix-2 (2026-12-22, worker `opencode/hy4-flash-free#high`)

### Chan doan bang chung that (doc + Redis live db3, read-only)

- Evidence coordinator 11:28: `vninvest:ticks:VNM` entry `2026-12-22T...` (ISO khong offset), `price=53.5`, `side=sell`, `match_type=NormalMatch`, KHONG co `source`/`leader_fence`. Truy xuong: day la dau van tay cua `_publish_intraday_stream` (`packages/core/backend/src/market_data/vnbroker_adapter.py:263-281` truoc fix), duoc goi tu cache-miss `fetch_intraday_tape` (`:1514-1525`). `_build_stream_fields` cua WS writer (`dnse_ws_stream.py:876-887`, blame `835402941` tu 19/12) DA co `source='dnse_ws'` + `leader_fence`; container deployed cung co (`docker exec vninvest-core-api grep -n source ...` => `:885/:907`). Vay diem lech khong phai WS writer ma la XADD cua REST/intraday publisher dung chung stream.
- Bridge doc `source = str(fields.get('source') or 'rest')` (`dnse_ws_stream.py:569`), nhan `dnse_ws` moi di dedup `ws:{symbol}:{entry}` (`:580-582`); entry backlog khong co field van giu `rest` — khong hoi to.
- Depth: `_subscription_batches` (`:947-965`) gui `['trade','quote']` + 3 symbols; log live container `Subscribed to ['tick.G1.json', 'top_price.G1.json'] for ['VNM', 'VCB', 'HPG']` (11:49:01). Metric `subscriptions=2` dem **so channel name** (`:1016-1021`, `:1045`), KHONG phai so symbol x channel — khong co chuyen doi thieu kenh. `frames_quote=2`, `frames_trade` rong; `_write_one` (`:450-453`) HSET `vninvest:depth:VNM` voi `bid/offer/updated_at` TTL 300s. Luc 11:56 `TTL vninvest:depth:VNM = -2` (da het hạn trong nghi trua sau 2 frame quote luc 11:49) — khong phai subscribe thieu, khong phai writer bo qua frame. Khong sua code depth; them regression test frame phang `bid/offer` + `qtty` doc duoc S7.

### Fix

- `vnbroker_adapter.py:273-288`: XADD them `source='dnse_ws'` va `leader_fence` doc tu `dnse:ws:fence` (fail-open ve 0 neu Redis loi). Khong sua bridge (khong hoi to backlog), khong sua compose, khong sua WS writer (da dung).
- Test moi: `market_data/tests/test_dnse_ws_publish_source_1222.py` (4 test: XADD fields, bridge ws-dedup, depth frame phang, E2E Redis that).

### Gates that (VPS staging, image `vninvest-core-api:cutover`, network `vninvest-staging_vninvest_network`, mount src, DB tam, Redis db15, docker run --rm, teardown WITH (FORCE))

Lenh dung chung (script tam `/tmp/livefix2/run.sh`, da xoa sau teardown de khong luu secret):
`ssh -o BatchMode=yes root@14.225.255.47 'bash /tmp/livefix2/run.sh <mode> <db> <modules...>'`

| Cong | Lenh (mode/db/modules) | Ket qua | Exit |
|---|---|---|---|
| RED | `test dnse_livefix2_red market_data.tests.test_dnse_ws_publish_source_1222` | `Ran 4 tests` / `FAILED (errors=1, skipped=1)` / `KeyError: 'source'` (fail-before dung) | **1** |
| GREEN targeted | `test dnse_livefix2_green market_data.tests.test_dnse_ws_publish_source_1222 market_data.tests.test_dnse_ws_stream_dedup market_data.tests.test_dnse_ws_stream_config_session market_data.tests.test_dnse_ws_stream_runtime market_data.tests.test_dnse_ws_stream_prodpath market_serving.tests.test_depth_chart_ws_0122` | `Found 92` / `Ran 92` / `OK (skipped=2)` | **0** |
| E2E writer->Redis db15->bridge->DB | `e2e dnse_livefix2_e2e market_data.tests.test_dnse_ws_publish_source_1222.RealRedisPublishChainTests` | lan dau fail do test doc field bytes (test bug, da sua); lan cuoi `Ran 1 test` / `OK`, row `source=dnse_ws`, `dedup_key=ws:ZZPUB15:<id>` | **0** |
| Regression AC10 subset | `test dnse_livefix2_reg market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_provider_metrics market_serving.tests.test_realtime_prefetch market_data.tests.test_provider_budget market_data.tests.test_circuit_v2` | `Ran 125` / `OK (skipped=7)`, 0 assertion fail | **0** |
| Django check | `check dnse_livefix2_check` | `System check identified no issues (0 silenced).` | **0** |
| Teardown | `drop dnse_livefix2_{red,green,e2e,check,reg}` | `DROP DATABASE ... WITH (FORCE)` cho ca DB va `test_*` (RC 0), `FLUSHDB` db15 (RC 0), xoa `/tmp/livefix2` (env chua secret) | **0** |

### CHUA CHAY / nullable

- Deploy + live verify sau 13:00 ICT do coordinator (khong push/merge/deploy tu worker). Lenh: `XRANGE vninvest:ticks:VNM - + COUNT 5` phai co `source=dnse_ws`, `leader_fence`; `python /app/src/manage.py shell -c "from market_data.models import IntradayTick; print(IntradayTick.objects.filter(source='dnse_ws', timestamp__date='2026-12-22').count())"`; `HGETALL vninvest:depth:VNM` (can co quote frame moi trong 60s — S7 stale).
- Soak/gap catchup live, probe unit subscriptions_max: ngoai scope live-fix-2.
## live-fix-3 (2026-12-23) - bridge starvation + trade_extra

### Chan doan do (deepseek, 09:41 ICT 23/12; worker vong nay khong do lai)
- Beat `bridge-dnse-ws-ticks-5s` -> `realtime_prefetch` (domain `market_serving_realtime`); worker realtime-prefetch concurrency=4 bi `prefetch_realtime_ticker_shard` HTTP cham (timeout 5s) chiem het slot.
- `LLEN realtime_prefetch` 741 -> 827, trong do 494 task bridge trung lap; 1 bridge task received 09:03:51 xong 09:20:19 (~27s).
- Worker realtime-stream gan ranh: `LLEN=0`, leader WS 1/4 slot, heartbeat tuoi.
- `IntradayTick source=dnse_ws` ngay 23/12 van 0 du bridge thinh thoang upsert vai tram (lag tich luy).
- Frame: `T='t'` khong co side; `T='te'` (trade_extra) co side/avgPrice/tradingSessionId (10=ATO, 30=ATC, 40=lien tuc, 80=PCA halt, 99=dong bang).

Lenh tai hien:
```bash
docker exec vninvest-core-redis redis-cli -n 3 LLEN realtime_prefetch
docker exec vninvest-core-redis redis-cli -n 3 LLEN realtime_stream
docker exec vninvest-core-worker-realtime-prefetch celery -A vninvest_core inspect active stats
docker exec vninvest-core-worker-realtime-prefetch celery -A vninvest_core inspect ping
```

### Fix (commit nay)
- `queue_policy.py`: bridge task + periodic `bridge-dnse-ws-ticks-5s` chuyen `market_serving_realtime` -> `realtime_stream_ingest` (queue `realtime_stream`); `settings.py` fallback `realtime_prefetch` -> `realtime_stream`.
- `dnse_ws_stream.py`: subscribe `trade_extra` thay `trade`; `tradingSessionId` -> match_type `ATO/ATC/NormalMatch/HALT/CLOSED`; side tu frame te, rong khi HALT/CLOSED; bridge ap `normalize_tick_side` -> ATO/ATC => UNKNOWN.
- Test moi `test_dnse_ws_stream_bridge_starvation_1223` (7 test) + cap nhat 2 assertion cu (`['trade_extra','quote']`, `tick_extra.G1.json`).

### Gates (VPS §12.3, DB tam rieng, teardown WITH (FORCE))
- RED baseline `3858434d4` + test moi: `Ran 7 tests` - `FAILED (failures=10)`.
- GREEN fixed: `Ran 7 tests` - `OK`.
- Regression S3 4 module + S7 depth + test moi: `Ran 95 tests` - `OK (skipped=1)`.
- `manage.py check`: no issues (RC 0).
- Teardown: DB tam drop WITH (FORCE), 0 con lai.

### CHUA CHAY
- Deploy + beat reconcile (`PeriodicTask.queue` phai sync: `repair_beat_schedule` hoac `reconcile-beat-schedule-5m`) + live verify trong phien: `LLEN realtime_stream`, bridge consumer, `frames_trade`, `IntradayTick source=dnse_ws` tang. Ly do: worker khong deploy.
### Probe that (coordinator, 23/12/2026, trong phien lien tuc) - dong O1-O3 cua B8 subq-oc

- Thoi diem: 23/12/2026, trong phien lien tuc. Cach do: ket noi RIENG VNM 120s, client vnbroker 3.12.0. Credential: lay qua resolver he thong (khong ghi gia tri).
- COUNTS `{'t': 19, 'te': 19, 'q': 29}` => `trade_extra` bao phu 1:1 `trade`; bo subscribe `trade` khong mat tick thuong.
- SIDES `{'BUY': 14, 'SELL': 5}` => `side` la tu day du (khong phai `B`/`S`).
- SESSIONS `{'tradingSessionId=40': 38}` => `tradingSessionId` dang CHUOI.
- SAMPLE_KEYS:
  - `te`: `[T, avgPrice, boardId, grossTradeAmount, highestPrice, isin, lowestPrice, marketId, matchPrice, matchQtty, multicastReceiveTime, openPrice, side, symbol]` (+ `tradingSessionId`)
  - `t`: khong co `side`
  - `q`: `[T, bid, boardId, isin, marketId, multicastReceiveTime, offer, symbol, time]`
- Test khoa cac ket luan tren: `ProbeFrameTests` trong `test_dnse_ws_stream_bridge_starvation_1223.py`.- VPS targeted sau probe (23/12): `bridge_starvation_1223 + live_frames + runtime` => `Ran 44 tests` - `OK (skipped=1)` - RC 0.
