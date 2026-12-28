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

## 6. CHƯA CHẠY (thuộc OPS sau deploy, ngoài scope code)

- **Sửa dữ liệu lịch sử 21–25/12 (§4 plan) CHƯA CHẠY**: không thao tác DB thật trên staging; chỉ chạy test trên `vninvest_test_price1000` tạm rồi DROP. Repair do coordinator ops thực hiện sau deploy (`OPS-1..OPS-7`).
- Verify truy vấn §1 sau repair trả 0, spot-check VIC/VHM/FPT, chụp chart staging: **CHƯA CHẠY** (chờ repair).

