# Gates — DNSE-WS-PROVENANCE-FIX-1222 (Slice 1 P0, B6)

- Worker: `opencode/hy4-flash-free#high` · Ngày: 2026-12-22 · HEAD trước B6 `67fb16ce0` · baseline code `57cd89f64`.
- Môi trường: VPS staging `14.225.255.47`, image `vninvest-core-api:cutover`, network `vninvest-staging_vninvest_network`, mount code worktree `/tmp/prov1222/src`, DB tạm riêng `prov1222_<tag>` (`vninvest-core-db:5432`), Redis db15 (`redis://core-redis:6379/15`), `DNSE_LIVE_FIX_REAL_REDIS=1`, SSH `-o BatchMode=yes`. Teardown: `DROP DATABASE ... WITH (FORCE)` + `FLUSHDB` db15 + `rm -rf /tmp/prov1222` ⇒ 0 DB tạm, `DBSIZE=0`.

## TDD RED → GREEN (file `test_dnse_ws_publish_source_1222.py`)

| Cổng | Lệnh | Kết quả | Exit |
|---|---|---|---|
| RED (code cũ + test mới) | `manage.py test market_data.tests.test_dnse_ws_publish_source_1222 --noinput` | `Ran 9 tests` / `FAILED (failures=5, errors=2)` / 2 giữ nguyên PASS, 0 skipped; chain test chạy thật (assert `source` sai, KHÔNG skip) | **1** |
| GREEN targeted 7 module | `manage.py test market_data.tests.test_dnse_ws_publish_source_1222 market_data.tests.test_dnse_ws_stream_dedup market_data.tests.test_dnse_ws_stream_config_session market_data.tests.test_dnse_ws_stream_runtime market_data.tests.test_dnse_ws_stream_prodpath market_data.tests.test_dnse_ws_stream_live_frames market_serving.tests.test_depth_chart_ws_0122 --noinput` | `Found 104` / `Ran 104` / `OK (skipped=1)` — skip duy nhất: `market_serving.tests.test_depth_chart_ws_0122.DepthChartRedisIntegrationTests.test_redis_integration_roundtrip` (yêu cầu `DEPTH_CHART_REDIS_INTEGRATION=1` + db3, ngoài chain provenance) | **0** |
| Chain real Redis db15 | `manage.py test market_data.tests.test_dnse_ws_publish_source_1222.RealRedisPublishChainTests --noinput -v 2` | `Found 2` / `Ran 2` / `OK`, **0 skipped**: REST 2 publish → cùng `rest:` key + 1 row; WS writer → `source=dnse_ws`, `dedup=ws:ZZWS15:<id>` | **0** |
| Module provenance đơn lẻ (sau khôi phục mutation) | `manage.py test market_data.tests.test_dnse_ws_publish_source_1222 --noinput` | `Ran 9 tests` / `OK`, **0 skipped** | **0** |
| Regression AC5 (S3/S7 + provider subset) | `manage.py test market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_provider_metrics market_serving.tests.test_realtime_prefetch market_data.tests.test_provider_budget market_data.tests.test_circuit_v2 --noinput` | `Found 125` / `Ran 125` / `OK`, **0 skipped** = đúng baseline 125 của live-fix-2 | **0** |
| `manage.py check` | `manage.py check` | `System check identified no issues (0 silenced).` | **0** |

### Mutation tự kiểm (plan §9)

Trả lại `'source': 'dnse_ws'` trong `_publish_intraday_stream` trên bản copy VPS ⇒ `manage.py test market_data.tests.test_dnse_ws_publish_source_1222`: `Ran 9 tests` / `FAILED (failures=3)` / **exit 1** (`test_publish_intraday_stream_does_not_label_dnse_ws`, `test_publish_rejects_dnse_ws_from_rest_caller`, `test_rest_publish_to_bridge_db_chain`). Khôi phục `'source': src` ⇒ 9/9 OK exit 0.

## AC6 script (`docs/evidence/dnse-ws-provenance-fix-1222/ac6_audit_dedup_1222.py`)

- Read-only trên staging thật (`--date 2026-12-22`, KHÔNG `--apply`): `total_labeled: 2585 · duplicate_groups: 215 · extra_rows: 287` = khớp EVIDENCE-START.
- Thử trên DB tạm `prov1222_ac6seed` (seed 4 row: 1 nhóm 3 trùng + 1 unique): audit `4/1/2` → `--apply`: `deleted_duplicate_rows: 2` (giữ `min(id)`) → audit lại `2/0/0`. **Không xóa dữ liệu thật trong B6**; coordinator chạy `--apply` ở B9 sau deploy.

## Verify-ledger (live-fix provenance)

| Property | Trạng thái | Bằng chứng |
|---|---|---|
| REST publish không ghi `source=dnse_ws` / `leader_fence`, không đọc `dnse:ws:fence` | **holds** | RED `dnse_ws != rest` → GREEN 9/9 + mutation RED 3 fail |
| 2 lần REST publish cùng nội dung → cùng `rest:` key, 1 row | **holds** | `test_rest_publish_to_bridge_db_chain` 2/2 OK (real Redis db15) |
| WS writer giữ `source=dnse_ws` + `ws:{symbol}:{entry_id}` | **holds** | `test_ws_writer_to_bridge_db_chain` + `test_bridge_uses_ws_dedup_for_labelled_entry` OK |
| REST caller truyền `dnse_ws` → ép `rest` + warning; native rỗng → `rest_native` | **holds** | `test_publish_rejects_dnse_ws_from_rest_caller`, `test_fetch_intraday_tape_passes_rest_native_source` OK |
| Consumer name không pid, giữ XAUTOCLAIM | **holds** | RED `bridge-<host>-<pid>` → GREEN `bridge-<host>`; assertion `r.claimed=True` |
| Log `frames_skipped` throttle ≤1/60s, chỉ key + msg_type | **holds** | `test_frames_skipped_log_throttled` (2 frame 60s → 1 log, +61s → 2 log, không lộ sentinel) |
| AC4 compose passthrough + live `frames_trade > 0` | **CHƯA CHẠY** | B9 coordinator sau deploy (worker không sửa compose — B4 #6) |
| AC6 xóa duplicate thật 22/12 + dọn consumer chết | **CHƯA CHẠY** | B9 coordinator sau deploy (B4 #5); script + số đếm read-only sẵn ở trên |

## 6 ràng buộc B4 đóng

1. AC1 không skip xanh: `DNSE_LIVE_FIX_REAL_REDIS=1` + Redis db15 thật; chain 2/2, module 9/9 **0 skipped**.
2. Nhãn REST: `vnbroker_adapter.py` caller `source=f"rest_{str(source or 'native').lower()}"`, fallback `rest_native`; coerce `src.startswith('dnse_ws')` → `rest` + warning.
3. Consumer: `dnse_ws_stream.py` bỏ `os.getpid()`, comment concurrency 4 + idempotent upsert, giữ XAUTOCLAIM.
4. Log `frames_skipped`: throttle 60s theo `self.now_fn()`, chỉ `sorted(data.keys())` + `msg_type`.
5. AC6: script evidence (audit mặc định, `--apply` chỉ B9), số read-only 2585/215/287 khớp baseline.
6. Compose: không đụng `docker-compose.prod.yml` trong B6.
