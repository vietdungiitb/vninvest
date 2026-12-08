# VPS staging 500s — root cause: PgBouncer `max_client_conn` cạn do realtime-prefetch worker leak connection

- Ngày: 2026-12-08 (UTC). Người kiểm tra: SSH root@14.225.255.47 (key `~/.ssh/id_ed25519`, được user cho phép).
- Triệu chứng user báo (browser console):
  - `GET /api/v1/entitlement` → 401
  - `GET /core/v1/auth/me/` → 500
  - `GET /core/v1/identity/profile/` → 500
  - `GET /core/v1/signals/alert-center/summary?timeframe=session` → 500

## Kết luận (1 dòng)

- Các lỗi 500 đều do **PgBouncer hết slot client** (`FATAL: no more connections allowed (max_client_conn)`),
  và kẻ ôm ~1000 slot là **duy nhất container `vninvest-core-worker-realtime-prefetch` (172.19.0.14)**.
- Lỗi 401 `/api/v1/entitlement` là **lành tính, không liên quan**: nginx proxy sang
  `https://saas.edusuccess.vn/api/v1/billing/...`, frontend fallback về tier `free` khi `!ok`
  (`packages/web/.../index-BKP3t-hk.js` → `xn()` return `{tier:'free'}`).

## Bằng chứng trên VPS (`/opt/vninvest`, branch `dev`)

1. `docker logs --tail 50 vninvest-core-api` — mọi 500 đều cùng 1 exception:
   `django.db.utils.OperationalError: connection to server at "pgbouncer" (172.19.0.9), port 6432
   failed: FATAL: no more connections allowed (max_client_conn)`, tại
   `identity_access/authentication.py:30 → models.py:341` (ngay bước authenticate, nên `auth/me`,
   `identity/profile`, `alert-center/summary` rớt đồng loạt).
2. `docker exec vninvest-pgbouncer sh -c "ls /proc/1/fd | wc -l"` → **1018 FD** (trần 1000).
3. `docker exec vninvest-pgbouncer sh -c "cat /proc/net/tcp"` → toàn bộ client đều từ
   peer `0E0013AC` = **172.19.0.14**; `docker network inspect` → đó là
   `vninvest-core-worker-realtime-prefetch`. Các container khác không giữ conn nào đáng kể.
4. `docker exec vninvest-core-db psql ... "select count(*) from pg_stat_activity;"` → **16**
   (Postgres gốc khỏe; chỉ lớp PgBouncer client-side bị nghẽn).
5. Healthcheck PgBouncer fail 603 lần liên tiếp cùng lỗi `max_client_conn` → container
   `Up (unhealthy)` 2 tuần.
6. `vninvest-core-beat` RestartCount=**144** — triệu chứng phụ: beat cũng không lấy được conn
   nên crash-loop (log beat: `OperationalError ... max_client_conn` trong `django_celery_beat`).

## Root cause trong code

`packages/core/backend/src/market_serving/realtime_prefetch.py`:

- `_fetch_with_timeout()` (dòng 164-181) tạo **1 `ThreadPoolExecutor` mới cho MỖI symbol**
  và chỉ `shutdown()` ở nhánh timeout — đường success **không bao giờ shutdown**.
- Comment ở đó yêu cầu "fetch_fn phải không chạm Django ORM", nhưng `fetch_realtime_price()`
  (`market_data/vnbroker_adapter.py:526`, dòng 236-241) **có chạm ORM**
  (`VnbrokerRuntimeConfig.objects...`). Mỗi thread → 1 Django DB connection (thread-local)
  qua PgBouncer, không bao giờ đóng (`CONN_MAX_AGE=0` chỉ có tác dụng với request HTTP,
  không áp dụng cho thread Celery).
- Shard warm ~315 symbols/task, scheduler chạy mỗi vài giây → tích lũy tới 1000 slot rồi
  chặn toàn bộ traffic DB khác.

## Việc chưa kiểm tra (giới hạn)

- `broadcast_ticker_update()` (gọi mỗi symbol, dòng 584) chưa đọc — có thể cũng mở conn,
  nhưng không cần để kết luận leak chính.
- Chưa restart bất cứ service nào trên VPS (chỉ đọc). Chưa đo lại sau khi free pool.

## Đã fix (2026-12-08, commit `dc49db348` trên `dev`, đã deploy staging)

- Task 2: 1 `ThreadPoolExecutor`/shard (`TICKER_SHARD_MAX_WORKERS` default 16),
  `shutdown(wait=False, cancel_futures=True)`, wrapper `_run_fetch_with_db_cleanup`
  (close_old_connections trước, `connections.close_all()` trong finally), main-thread finally close_all.
- Task 3: preload provider config/source 1 lần/shard (không preload circuit state).
- Task 4: `CELERY_MAX_TASKS_PER_CHILD=50` (env + wiring `docker-compose.staging.yml`) +
  check FD PgBouncer trong `deploy-staging.sh --verify` (warn > 500).
- Test: fail-before 2 đỏ → 18/18 xanh trên staging (`market_serving.tests.test_realtime_prefetch`).
- Verify sau deploy: `deploy-staging.sh --verify` exit 0; FD 764 → 18/28 → phẳng 91 (~24 phút);
  `max_client_conn` = 0 trong 30 phút; beat/worker RestartCount = 0.
- Chi tiết vòng làm việc: `docs/LEDGER_PGBOUNCER_FIX_20261208.md` + plan
  `docs/superpowers/plans/2026-12-08-pgbouncer-connection-leak-fix.md`.
