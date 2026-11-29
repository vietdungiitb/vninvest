# Deploy staging bị chặn bởi migration 0016 (2026-11-29)

- **Phạm vi**: deploy `dev` lên staging VPS `14.225.255.47` để chạy BE DB-tests cho slice `stop-using-close`.
- **Lệnh**: `ssh root@14.225.255.47 'cd /opt/vninvest && bash scripts/deploy-staging.sh'`.
- **Kết quả**: build image thành công, `docker compose up -d` **thất bại** — `container vninvest-core-api is unhealthy`. Không chạy được `--verify`, không chạy được BE DB-tests.

## Bằng chứng

| Kiểm chứng | Kết quả |
|---|---|
| `docker logs --tail=60 vninvest-core-api` | Dừng ở `Running migrations:` — không có dòng `Applying ...` tiếp theo |
| `docker exec ... python manage.py showmigrations market_data` | `0015 [X]`, `0016 [ ]`, `0017 [ ]` |
| `pg_stat_activity` (pid 701178) | `UPDATE "market_data_intraday_tick" SET "dedup_key" = ...`, tiến triển id `970724 → 1942703 → 2369412` |
| `docker stats --no-stream vninvest-core-api` | CPU 86.76%, MEM 304 MiB / 4 GiB |
| Các SELECT tới `market_data_intraday_tick` từ probe của tôi | `wait_event_type=Lock, wait_event=relation` — bị chặn bởi transaction migration; đã `pg_cancel_backend` 5 pid |

## Nguyên nhân

Migration `packages/core/backend/src/market_data/migrations/0016_intradaytick_dedup_key_and_more.py:40-67` (của agent `m03-tick-dedup`) chạy backfill `dedup_key` bằng Python `.iterator(chunk_size=2000)` + `bulk_update` trên toàn bộ bảng `IntradayTick`. `AddField` giữ khoá `ACCESS EXCLUSIVE` trong cùng transaction ⇒ mọi truy vấn khác tới bảng này bị chặn cho tới khi backfill xong. API không bind port ⇒ healthcheck `curl` exit 7 ⇒ compose không start các service phụ thuộc.

**Không phải regression của slice `stop-using-close`** — slice đó không thêm migration schema nào (chỉ `0017_merge` do `makemigrations --merge` sinh để giải 2 leaf).

## Xử lý

- **Không sửa migration của agent khác.** Để migration chạy xong, sau đó chạy lại `docker compose up -d` / `bash scripts/deploy-staging.sh` rồi `--verify`.
- Trước khi retry phải đo lại `showmigrations` — số liệu trên chỉ có giá trị tại thời điểm đo.
- Mọi kết luận BE DB-tests trước khi deploy xong đều ghi **`CHƯA CHẠY`**.

## Owner / next

Coordinator theo dõi upgrade của `m03-tick-dedup`; slice `adj-close-backfill` sẽ retry deploy + verify khi `0016` xong. Không tự ý giết migration đang chạy.
