# B8 verdict — DNSE-WS-LIVE-FIX-1221 live-fix-2 (iceman thay the)

- Thoi diem: 2026-12-22 (ICT ~12:40, UTC 05:36-05:41)
- Worktree: `D:\Mujoco Projects\wt\dnse-ws-live-fix-1221`
- HEAD audited: `66ec2034a` (`docs(evidence): B8 verdict DNSE-WS-LIVE-FIX-1221 live-fix-2 (beam)`)
- Fix audited (code): `7efa89efb` (`fix(market-data): live-fix-2 XADD tick co source/leader_fence (DNSE-WS-LIVE-FIX-1221)`)
- Identity: coordinator `opencode-go/muse-ember-1.1-free` · coder fix `opencode/hy4-flash-free#high` · auditor2 (toi) `opencode-go/iceman-contributor-free` (none-available) · auditor con lai `opencode-go/beam-contributor#max` (da PASS, **khong doc verdict beam truoc khi chot**)

## Verdict

**PASS** (0 blocker, 0 major phan code).

## Pham vi da tu kiem chung

Doc code truc tiep (khong sua source):
- `packages/core/backend/src/market_data/vnbroker_adapter.py:263-291` (`_publish_intraday_stream`): doc `dnse:ws:fence` (fail-open -> 0 khi exception) va XADD them `source='dnse_ws'`, `leader_fence=str(fence)` cung cac field tick goc. Dung theo mo ta.
- `packages/core/backend/src/market_data/dnse_ws_stream.py:862-887` (`_build_stream_fields`): WS writer da co `source='dnse_ws'` va `leader_fence` tu truoc.
- `packages/core/backend/src/market_data/dnse_ws_stream.py:439-454` (`_write_one`): XADD stream + depth HSET + `expire(depth_key, 300)`.
- `packages/core/backend/src/market_serving/depth_source.py:163-208`: S7 fail-closed — missing key / invalid / stale (age > DEPTH_CHART_STALE_SECONDS default 60) / empty-book => `data_quality='unavailable'` (khong sinh so gia).

## Grep XADD / vninvest:ticks:* (toan src)

`Select-String -Path packages\core\backend\src -Pattern "xadd(|vninvest:ticks" (*.py)`:
- Prod XADD vao ticks: `dnse_ws_stream.py:447` (WS writer, fields da co source+leader_fence qua `_build_stream_fields`) va `vnbroker_adapter.py:278` (da fix them source+leader_fence). Khong con duong prod nao XADD ticks thieu `source`.
- `advertising/views.py:409` la stream khac (khong phai `vninvest:ticks:*`).
- Con lai la test/fake.

## Test tu chay tren VPS (that, DB tam rieng, Redis db15, teardown WITH (FORCE))

Moi truong: VPS staging `root@14.225.255.47`, image `vninvest-core-api:cutover`, network `vninvest-staging_vninvest_network`, src copy tu container + overlay 2 file (adapter + test moi) vao `/tmp` workdir rieng, `--entrypoint python`, DB truc tiep `vninvest-core-db:5432` (ten DB tam `b8_livefix2_<ts>` / `b8_e2e_<ts>` / `b8_mut_<ts>`), Redis `redis://vninvest-core-redis:6379/15`, `DNSE_LIVE_FIX_REAL_REDIS=1`.

1. **Targeted + regression subset (cung pham vi gates.md live-fix-2):**
   - Cmd: `manage.py test market_data.tests.test_dnse_ws_publish_source_1222 market_data.tests.test_dnse_ws_stream_dedup market_data.tests.test_dnse_ws_stream_config_session market_data.tests.test_dnse_ws_stream_runtime market_data.tests.test_dnse_ws_stream_prodpath market_serving.tests.test_depth_chart_ws_0122 market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_provider_metrics market_serving.tests.test_realtime_prefetch market_data.tests.test_provider_budget market_data.tests.test_circuit_v2 --noinput`
   - Ket qua: `Ran 217 tests in 19.638s` / `OK (skipped=1)` / `===RC=0===`.
   - Ghi chu: `skipped=1` trong run tong; E2E test cua fix duoc xac nhan PASS rieng o muc (2) duoi.

2. **E2E writer -> Redis stream (db15) -> bridge -> DB (standalone):**
   - Cmd: `manage.py test market_data.tests.test_dnse_ws_publish_source_1222.RealRedisPublishChainTests --noinput`
   - Ket qua: `Ran 1 test in 2.213s` / `OK` / `RC=0`.
   - Test assert: entry tren `vninvest:ticks:ZZPUB15` co `source=dnse_ws`, `leader_fence` la digit; `bridge_consume_once` tieu thu -> row `IntradayTick` co `source='dnse_ws'`, `price=53.50`, `dedup_key=ws:ZZPUB15:<entry_id>`.

## Mutation (fail-before tren ban copy)

- Dot bien: bo dong `"                'source': 'dnse_ws',\n"` khoi `_publish_intraday_stream` trong ban copy adapter (temp workdir tren VPS). Xac nhan `MUTATED_OK`.
- Cmd: `manage.py test market_data.tests.test_dnse_ws_publish_source_1222 --noinput` (DB tam `b8_mut_*`, Redis db15, real-redis=1)
- Ket qua: `Ran 4 tests in 3.904s` / `FAILED (failures=1, errors=1)` / `RC=1`.
  - `ERROR test_publish_intraday_stream_xadd_carries_source_and_fence ... KeyError: 'source'` (dung ky vong)
  - `FAIL test_publish_to_bridge_db_chain ... AssertionError: None != 'dnse_ws'` (dung ky vong)
  - 2 test con lai PASS (bridge dedup labelled entry, depth flat frame) vi khong di qua `_publish_intraday_stream`.
- Restore: inherent (mutation chi tren temp copy `/tmp/b8mut.*`, da `rm -rf`).

## Depth / TTL (chan doan)

- Code: `_write_one` ghi `vninvest:depth:{symbol}` (HSET) + `expire(depth_key, 300)` (`dnse_ws_stream.py:450-453`). `_subscription_batches` subscribe `trade`+`quote` (da thay trong gates/soat code). S7 (`depth_source.py`) fail-closed: key missing / stale (>60s, `DEPTH_CHART_STALE_SECONDS` default 60) / invalid / empty => `data_quality='unavailable'`.
- Kiem tra live (read-only, VPS, 2026-12-22 15:11:18+07:00 / 08:11:18 UTC, gio nghi trua): `TTL vninvest:depth:VNM = -2` (het han), key missing. Phu hop chan doan gates: quote frame 11:49 + TTL 300s => het han ~11:54, nen sau do S7 unavailable la dung thiet ke fail-closed, **khong phai loi subscribe/ghi**.

## Teardown

- Moi run test dung DB tam rieng (`b8_livefix2_*`, `b8_e2e_*`, `b8_mut_*`) va `DROP DATABASE IF EXISTS "test_<name>" WITH (FORCE); DROP DATABASE IF EXISTS "<name>" WITH (FORCE);` (log cleanup co `DROP DATABASE` / `NOTICE ... does not exist, skipping` + `CLEANUP_DONE`).
- Redis db15: chi xoa key test `vninvest:ticks:ZZPUB15` (khong FLUSHDB). Xac nhan `REDIS_CLEAN_OK` / cleaned.
- Temp files tren VPS da xoa (`/tmp/b8_run.sh`, `/tmp/b8_e2e.sh`, `/tmp/b8_mut.sh`, overlay copies, `/tmp/b8livefix2_last.out.txt`, workdirs cu).

## Ket luan

Fix dung diem lech (them `source='dnse_ws'` + `leader_fence` fail-open 0 vao `_publish_intraday_stream` XADD). Khong thay duong XADD ticks prod nao con thieu source. E2E Redis->bridge->DB chung minh row duoc ghi `source=dnse_ws` va dedup `ws:{symbol}:{entry}`. Mutation do test bat dung. Khong blocker/major phan code.
