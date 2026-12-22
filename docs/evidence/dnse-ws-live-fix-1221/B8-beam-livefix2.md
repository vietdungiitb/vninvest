# B8 verdict - DNSE-WS-LIVE-FIX-1221 live-fix-2 (beam, auditor 1)

**Slice:** `DNSE-WS-LIVE-FIX-1221` (live-fix-2)  
**Worktree HEAD:** `7efa89efb3d5eeedb6676c221e2130297fc3c888`  
**Ngay audit:** 2026-12-22  
**Evidence coordinator:** `docs/evidence/dnse-ws-live-fix-1221/gates.md` (live-fix-2 section)

## Identity

- coordinator: `opencode-go/muse-ember-1.1-free`
- coder fix: `opencode/hy4-flash-free#high`
- auditor 1 (ban nay): `opencode-go/beam-contributor#max`
- auditor 2: `opencode/deepseek-v4.1-flash-free#max`
- Pham vi: chi doc + chay kiem chung, khong sua source. Khong doc verdict slot kia.

## Verdict

**PASS** - 0 blocker, 0 major (phan code). Tat ca kiem chung tu chay PASS; mutation gate bat dung vi pham; teardown VPS xac nhan.

## So lieu tu chay (VPS, image `vninvest-core-api:cutover`, network staging, DB tam truc tiep `core-db:5432`, Redis db15, teardown `WITH (FORCE)`/FLUSHDB)

1. `manage.py check` (CORE_DATABASE_URL direct core-db): `System check identified 1 issue (0 silenced)` - warning `vninvest_core.W004` (BROKER_SECRET_KEY rotation readiness, pre-existing env), RC 0. Khong blocker.
2. Targeted moi (4 tests, RED->GREEN):
   - `market_data.tests.test_dnse_ws_publish_source_1222` (khong E2E): `Found 4 / Ran 4 / OK (skipped=1)` - RC 0. Skip = E2E real-Redis mac dinh.
   - E2E `RealRedisPublishChainTests`: `Found 1 / Ran 1 / OK` - RC 0. Row `source=dnse_ws`, `dedup_key=ws:ZZPUB15:<id>`.
3. Regression S3/S7 (92 tests):
   - `market_data.tests.test_dnse_ws_publish_source_1222` + `test_dnse_ws_stream_dedup` + `test_dnse_ws_stream_config_session` + `test_dnse_ws_stream_runtime` + `test_dnse_ws_stream_prodpath` + `market_serving.tests.test_depth_chart_ws_0122`: `Found 92 / Ran 92 / OK (skipped=2)` - RC 0.
4. Tong hop sau restore sach: 92/92 PASS, 2 skip, RC 0.

## Mutation testing

- Mutate (container copy): xoa dong `'source': 'dnse_ws'` khoi `_publish_intraday_stream` (`vnbroker_adapter.py:286`).
- Run `PublishSourceTests`: `Ran 3 / FAILED (errors=1)` - `KeyError: 'source'` tai test line 42, RC 1 (fail-before dung).
- Restore tu `/tmp/livefix2audit/vnbroker_adapter.py` (worktree goc): source count = 1, test chay lai PASS.

## Danh gia provenance `source=dnse_ws` tai REST cache-miss path

- `_publish_intraday_stream` (`vnbroker_adapter.py:263-288`) goi tu cache-miss `fetch_intraday_tape` (`:1519-1532`), lay trade tu provider REST (VCI/KBS/DNSE) roi XADD vao `vninvest:ticks:{SYMBOL}`.
- Fix label `source='dnse_ws'` va `leader_fence` doc tu `dnse:ws:fence` (fail-open 0). Day la provenance cua WS bridge, khong phai REST tape goc.
- Danh gia: label khong gay hai cho consumer:
  - Bridge `_build_tick_row_from_stream` (`dnse_ws_stream.py:567-605`): `source='dnse_ws'` => `dedup_key = ws:{symbol}:{entry_id}` va khong chay rest dedup path; REST rows giu `rest:` prefix + seq. Nhan dung entry stream, tranh duplicate WS/REST cung entry.
  - Consumer phan biet nguon de chon dedup strategy va fence filter (`leader_fence < fence_filter` => drop), khong dung de hien thi nguon goc tick. Consumer downstream (IntradayTick) luu `source='dnse_ws'` theo contract WS, khong lam sai gia.
  - Khong co consumer nao phu thuoc vao nhan `rest` cho entry nay de tinh gia tri; label nay la expected contract cua WS bridge.
- Ket luan: chap nhan provenance hien tai; khong can doi label hay them provenance REST goc (YAGNI). Neu can audit nguon goc provider, nen dung field rieng (vi du `provider_source`) trong slice rieng, khong trong live-fix-2.

## Depth: HSET path, TTL va subscriptions semantics

- Writer `_write_one` (`dnse_ws_stream.py:449-453`): `HSET vninvest:depth:{SYMBOL}` mapping `bid/offer/updated_at/symbol/source/leader_fence`, `EXPIRE ... 300`.
- `_build_depth_fields` (`:889-913`): bid/offer la `str(list)` Python repr; `_decode` trong `depth_source.py:84-98` thu `json.loads` roi `ast.literal_eval`, `_map_level` doc `_PRICE_KEYS` (`price/matchPrice/p`) va `_QTY_KEYS` (`qtty/quantity/q/volume/matchQtty`).
- `_subscription_batches` (`:947-965`): channel aliases `['trade', 'quote']` (2 channels) x 3 symbols; metric `SUBSCRIPTIONS_KEY` duoc set bang `total_wire` (`:1045`) tinh `len(channels)` theo batch = 2. Day la so ten channel, khong phai so symbol x channel. Khong co bang chung subscribe thieu.
- Log live: `Subscribed to ['tick.G1.json', 'top_price.G1.json'] for ['VNM', 'VCB', 'HPG']` (11:49:01), `frames_quote=2`, hash TTL 300. Luc 11:56 `TTL vninvest:depth:VNM=-2` la het han trong nghi trua sau 2 frame quote; khong phai writer bo qua frame.
- Ket luan: chap nhan. Khong sua subscribe/mapping/TTL trong live-fix-2. TTL 300 la contract S7; staleness threshold 60s. Neu muon giu depth qua nghi trua, can slice rieng (cache/last-good) vi anh huong semantics data_quality.

## Teardown VPS

- Test DB `test_vninvest_core` da drop (khong ton tai sau teardown).
- Redis db15 `FLUSHDB` RC 0.
- Container copy restore sach (`source count = 1`), mutation verified RED roi restore.
- Khong de lai DB tam / Redis data.

## Ket luan

B8 live-fix-2: **PASS** - 0 blocker + 0 major phan code. Targeted 4/4 (1 skip E2E mac dinh, E2E rieng PASS), regression 92/92 (2 skip), mutation RED dung, teardown xac nhan. Live verify sau deploy van `CHUA CHAY` theo slice (coordinator B9).
