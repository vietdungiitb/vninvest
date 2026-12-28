# GATES — PRICE-SCALE-FIX-1227 (coder B6/B7)

- **Ngày**: 2026-12-28. **Branch**: `feat/price-scale-fix-1227` @ `9e6d2ebd5` (plan v2 @ B3 AGREE).
- **Coder**: `opencode/hy4-flash-free#high`. **Claim agent**: `price-scale-fix-1227`. **Coordinator**: `opencode-go/muse-ember-1.1#max`.
- **Điều chỉnh thực tế so plan §3.3 (không bịa lệnh đã chạy)**:
  - Container DB/Redis thật trên VPS: `vninvest-core-db` (user `vninvest`, default db `vninvest_core`), `vninvest-core-redis`; network `vninvest-staging_vninvest_network` (khớp plan). Không tồn tại `vninvest-postgres` / `vninvest-redis`.
  - `DJANGO_SETTINGS_MODULE=vninvest_core.settings` (không có `config.settings`); `DATABASE_URL` lấy động từ `CORE_DATABASE_URL` của `vninvest-core-api`, đổi host `pgbouncer:6432` → `vninvest-core-db:5432` và db → `vninvest_test_price1000`, ghi vào `/tmp/price1000_test.env` (chmod 600), **không in secret**; `REDIS_URL=redis://vninvest-core-redis:6379/15`; `DJANGO_DEBUG=true`, `DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost`, `DJANGO_SECRET_KEY`/`CORE_PAT_PEPPER` giá trị test-only trong container.
  - Ảnh `vninvest-core-api:cutover` có `/app/src` cũ hơn worktree HEAD (thiếu `bypass_cache`), nên copy toàn bộ `packages/core/backend/src` từ worktree sang `/tmp/price1000_src` (giữ `manage.py` của image), mount `-v /tmp/price1000_src:/app/src`.
  - Suite `data_ingest.tests.test_auction_isolation` **KHÔNG TỒN TẠI** → dùng `market_data.tests.test_auction_isolation` (tồn tại thật). `data_ingest.tests.test_intraday_bar_no_partial_overwrite` chạy kèm để đo baseline.
  - Helper đặt trong `packages/core/backend/src/market_data/pricing.py` (cạnh `effective_close`, **nằm trong claim scope**) thay vì file mới `price_scale.py` (plan §2.1 ghi tên file mới nhưng claim không liệt kê file đó; không mở rộng ngoài claim). Ngữ nghĩa guard/cache/test y hệt plan; test patch `market_data.pricing.resolve_ref_close_for_symbol_date`.

## 1. Chuẩn bị VPS (exit code từng lệnh)

| Lệnh | Exit |
|---|---|
| `ssh ... root@14.225.255.47 "docker ps ...; docker network ls ..."` (xác minh tên container/network) | 0 |
| `docker cp vninvest-core-api:/app/src/. /tmp/price1000_src/` | 0 |
| `tar -cf - -C packages/core/backend/src . \| ssh ... "tar -xf - -C /tmp/price1000_src"` | 0 |
| `docker exec vninvest-core-db psql -U vninvest -d vninvest_core -c 'CREATE DATABASE vninvest_test_price1000;'` | 0 |

Lệnh test chung (chạy trong SSH tới VPS):
```bash
DSN=$(docker inspect vninvest-core-api --format '{{range .Config.Env}}{{println .}}{{end}}' | grep '^CORE_DATABASE_URL=' | cut -d= -f2- | sed 's#pgbouncer:6432/vninvest_core#vninvest-core-db:5432/vninvest_test_price1000#')
printf 'DATABASE_URL=%s\nREDIS_URL=redis://vninvest-core-redis:6379/15\nDJANGO_SETTINGS_MODULE=vninvest_core.settings\nDJANGO_DEBUG=true\nDJANGO_ALLOWED_HOSTS=127.0.0.1,localhost\nDJANGO_SECRET_KEY=test-only-key-price1000\nCORE_PAT_PEPPER=test-only-pepper-price1000\n' "$DSN" > /tmp/price1000_test.env && chmod 600 /tmp/price1000_test.env
docker run --rm --name price1000-test --network vninvest-staging_vninvest_network -v /tmp/price1000_src:/app/src --env-file /tmp/price1000_test.env --entrypoint python vninvest-core-api:cutover /app/src/manage.py test --noinput -v 1 <SUITES>
```

## 2. RED (code HEAD `9e6d2ebd5`, test mới `test_price_scale_guard_1227.py`)

- Lệnh: `... manage.py test --noinput -v 1 market_data.tests.test_price_scale_guard_1227 market_data.tests.test_dnse_ws_stream_runtime market_data.tests.test_auction_isolation data_ingest.tests.test_intraday_bar_no_partial_overwrite`
- **Exit 1** · `Found 42 test(s)` · `FAILED (failures=2, errors=1)`:
  - `ERROR: test_price_scale_guard_1227` — `ImportError: cannot import name '_clear_ref_close_cache' from 'market_data.dnse_ws_stream'` (helper/guard chưa tồn tại → fail-before).
  - 2 failure baseline có sẵn trên HEAD (trước sửa): `test_batch2_must_accumulate_not_overwrite` (`5 != 3`) và `test_warm_path_creates_all_timeframe_bars` (`bypass_cache` unexpected kwarg) trong `data_ingest.tests.test_intraday_bar_no_partial_overwrite` — **không do slice này**, lặp y hệt sau fix.

## 3. GREEN (code sau fix + test mới)

- Suite chính: `... manage.py test --noinput -v 2 market_data.tests.test_price_scale_guard_1227 market_data.tests.test_dnse_ws_stream_runtime market_data.tests.test_auction_isolation`
  - **Exit 0** · `Found 47 test(s)` · `Ran 47 tests` · `OK` (trong đó **10 test mới** thuộc `test_price_scale_guard_1227`: helper 1, bridge 3, adapter 2, recompute 2, warm-path seam 1 + `resolve_ref_close` 1).
- Suite mở rộng (kèm `data_ingest.tests.test_intraday_bar_no_partial_overwrite`): **Exit 1** · `Found 51 test(s)` · `FAILED (failures=2)` — đúng 2 failure baseline đã ghi ở §2, **0 failure mới**.

## 4. Mutation / planted-bug

- Thay đổi tạm trên `/tmp/price1000_src/data_ingest/tasks.py`: bỏ `ref_close=recompute_ref_close,` tại lời gọi `recompute_bar_payloads_from_ticks` (warm path).
- Lệnh: `... manage.py test --noinput -v 1 market_data.tests.test_price_scale_guard_1227.WarmPathPriceScaleTests.test_warm_intraday_universe_passes_ref_close_to_recompute`
- **Exit 1** · `FAILED (failures=1)`: `AssertionError: [None] != [239100.0] : warm path phải truyền ref_close cho recompute` → test khóa được điểm rò rỉ ref.
- Khôi phục từ backup, chạy lại suite chính: **Exit 0 · 47/47 OK**.

## 5. Teardown

| Lệnh | Exit |
|---|---|
| `docker rm -f price1000-test` | 0 |
| `docker exec vninvest-core-db psql -U vninvest -d vninvest_core -c 'DROP DATABASE IF EXISTS vninvest_test_price1000 WITH (FORCE);' -c 'DROP DATABASE IF EXISTS test_vninvest_test_price1000 WITH (FORCE);'` | 0 |
| `rm -rf /tmp/price1000_src /tmp/price1000_test.env` | 0 |
| `docker ps --filter name=price1000-test` (rỗng) | 0 |

## 6. Repair dữ liệu lịch sử (OPS sau deploy — coordinator thực thi 2026-12-28 sáng ICT)

- **Deploy:** PR #760 merged `96a5d048e`; dừng beat + 2 realtime worker (OPS-1) lúc 09:59 ICT, `deploy-staging.sh` exit 0 (~10:05), stack healthy, VPS HEAD `96a5d048e`. Probe sau deploy: tick `dnse_ws` mới nhất 10:08 ICT đã ở thang VND đầy đủ (VIC max 240500) — bridge mới normalize cả stream backlog tồn đọng lúc dừng worker (XINFO group: pending 0, lag 0).
- **Backup (OPS-3):** `CREATE TABLE AS` các bảng `*_bak_20261228` — tick 2.508.140 dòng (từ 21/12), bar 81.934, facts bucket 83.710, whale canonical 3.191. Giữ ≥7 ngày làm rollback.
- **Dry-run:** 677 symbol-days ứng viên (21/12: 141 mã, 22/12: 143, 23/12: 138, 24/12: 109, 25/12: 116, 28/12: 30), tổng ứng viên 1.199.479 tick, va chạm `dedup_key` mới với row hiện có = **0**, nhóm trùng key mới = **0** (`repair-dry-1228.log`).
- **Chuẩn hoá tick (OPS-4):** 1.199.479 tick ×1000 theo guard (`effective_close` mới nhất ≤ ngày tick), 933.415 key REST tính lại bằng `assign_rest_dedup_keys` (seq theo id), **0 dòng phải xoá vì va chạm** (`repair-ticks-1228.log`, 677 symbol-days APPLIED, 0 IntegrityError/traceback).
- **Whale/facts sửa lớp (ngoài plan gốc, phát hiện khi chạy):** materialize lần đầu bị dirty-check skip toàn bộ (facts cũ "tươi" hơn tick theo timestamp dù giá đã sửa) và detect ghi thiếu vì dòng whale cũ mang `matched_value` thang nghìn. Đã xoá whale canonical + unified alert thang sai cho các mã bị ảnh hưởng (21/12: 1.611+1.460, 22/12: 1.665+1.466, 23–25/12: 0 dòng) và đánh dấu `SessionFacts.stale=True` cho 675 cặp (symbol,date) trước khi detect/materialize lại. Kết quả detect lại: whale ticks 21/12: 1.472 (trước sửa chỉ ghi thêm 98), 22/12: 1.408, 23/12: 1.105, 24/12: 55, 25/12: 118; materialize errors=0 mọi ngày, upserted 145/146/152/113/127 (`repair-facts-1228.log`). Whale canonical cuối: 21/12: 1.494, 22/12: 1.436, 23/12: 1.070, 24/12: 36, 25/12: 91 — 24–25/12 thấp vì độ phủ tick backfill `dnse_system` của hai ngày này vốn chưa đầy đủ từ trước repair (không phải do sửa thang).
- **Tính lại bar (OPS-5):** xoá 30.135 bar thang nghìn, synthesize lại 281 symbol-days `ok` (`repair-bars-1228.log`); gồm cả 3 mã hôm 28/12 buổi sáng trước deploy.
- **Verify (OPS-6):** truy vấn LATERAL §1 trả **0 tick lỗi và 0 bar lỗi** cho cả 6 ngày 21,22,23,24,25,28/12. Spot-check bar 1H liền mạch một thang: VIC 23/12: 240200–242400, 25/12: 236700–238100; VHM 23/12: 52000–52700; FPT 23/12: 46900–47600.
- **Còn lại:** facts/whale buổi sáng 28/12 trước deploy tự lành dần trong phiên (beat materialize/detect chạy lại trên tick đã sửa; dirty-check so theo timestamp mới nhất đang tiến). Ảnh chụp chart đối chứng: **CHƯA CHẠY** (phiên hôm nay đang mở, kiểm tra tay sau giờ đóng cửa hoặc qua API bars spot-check ở trên).

