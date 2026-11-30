# STAGING PROBE SAU DEPLOY — 2026-11-30 (QĐ-10)

> Chạy read-only trên VPS `14.225.255.47` sau khi deploy `dev @ 48e63509e`.
> Mọi số liệu kèm lệnh tái tạo. Không ghi DB staging.

## 1. Deploy (QĐ-9)
- VPS `git fetch origin dev` → `reset --hard origin/dev` → HEAD `48e63509e`.
- `bash scripts/deploy-staging.sh` → `core-api` **healthy**, workers/beat **0 restart**, không crash-loop.
- Lệnh kiểm: `docker ps --format '{{.Names}}\t{{.Status}}'`.

## 2. Probe S4/S9 — lịch beat đã lan xuống DB ✅
```bash
docker exec vninvest-core-db psql -U vninvest -d vninvest_core -tAc \
 "SELECT pt.name, cs.minute, cs.hour, cs.day_of_week FROM django_celery_beat_periodictask pt LEFT JOIN django_celery_beat_crontabschedule cs ON pt.crontab_id=cs.id WHERE pt.name LIKE '%reconcile-market-data%'"
```
Kết quả: `reconcile-market-data-invariants-1515|30|17|1-5` ⇒ **hour=17, minute=30, weekday 1-5**. QĐ-5 xác nhận: `settings.py` đổi có tác dụng runtime nhờ S9 crontab sync + `repair_beat_schedule` lúc deploy.

**CHƯA CHẠY:** 1 chu kỳ beat thật với log I-2 evaluated (cần đợi 17:30 ICT hoặc trigger tay — không tự trigger vì cần Owner gate).

## 3. Probe S2 — 3 nhánh nguyên nhân stale materialization ✅
```bash
docker exec vninvest-core-db psql -U vninvest -d vninvest_core -tAc \
 "SELECT min(date_trunc('day',timestamp)), max(date_trunc('day',timestamp)), count(DISTINCT date_trunc('day',timestamp)), count(*) FROM market_data_intraday_tick"
```
Kết quả: `2026-05-22 | 2026-11-30 | 52 ngày | 5.439.258 row`.

VIC 2026-10-05:
```bash
SELECT side, count(*) FROM market_data_intraday_tick
WHERE symbol='VIC' AND timestamp >= '2026-10-05' AND timestamp < '2026-10-06' GROUP BY side;
-- BUY 161 · SELL 187 · UNKNOWN 1  => 348 aggressor
SELECT date, volume, adj_close FROM market_data_dailyprice WHERE symbol='VIC' AND date='2026-10-05';
-- volume = 2.293.600 (> 0)
```

Timestamp materialize vs tick:
```sql
SELECT f.session_date, f.computed_at, max(t.timestamp) ... WHERE f.session_date='2026-10-05'
-- computed_at = 2026-11-29 11:11Z  >  tick max = 2026-10-05 07:45Z
```
⇒ **Loại nhánh (a)** "materialize trước ingest" và **nhánh (b)** "volume=0". Còn nhánh (c) symbol inactive không phải nguyên nhân (VIC có tick + có DailyPrice).

Coverage sau materialize:
```sql
SELECT count(*), min(coverage_ratio), max(coverage_ratio), bool_or(over_coverage_detected)
FROM market_serving_sessionfactsbucket b JOIN market_serving_sessionfacts f ON b.session_facts_id=f.id
WHERE b.window='1h' AND f.session_date='2026-10-05';
-- 303 bucket · coverage 0.0784 .. 1.0000 · over_coverage_detected = false
```
Có bucket `coverage=1.0` ⇒ **không còn "100% fallback"**. QĐ-2 xác nhận: stale materialization đã được sửa bởi materialize 2026-11-29. S2 đóng ở mức dữ liệu.

## 4. Probe S1 — flag trên API ⚠ CHƯA CHẠY
```bash
curl "https://docker.edusuccess.vn/core/v1/session-facts/VIC/cvd/?window=1h&metric=market"
# HTTP 401 — cần PAT/tenant thật
```
DB confirms `over_coverage_detected=false` trên 303 bucket thật (mục 3). Unit test S1 (3 đỏ→3 xanh) chứng minh flag truyền từ DB → payload. **CHƯA CHẠY** HTTP E2E với PAT thật — cần Owner cung cấp PAT/tenant (QĐ-10). Không báo PASS thay.

## 5. Probe S5 — E2E `/bars/` ⚠ CHƯA CHẠY
Cần PAT tenant A + tenant B + PAT scopes=[] (xem `PLAN_E2E_BARS_20261130.md:36-56`). Không có credentials ⇒ ghi `CHƯA CHẠY`, không suy ra.

## 6. Probe S6 — DB-backed suite ⚠ CHƯA CHẠY
SQLite `array_agg` lỗi (`identity_access/migrations/9000_auth_user_email_ci_unique.py:60`); cần Postgres riêng. Unit test mock 2→5 xanh đã có.

## 7. Tổng kết probe
| Slice | Kết quả |
|---|---|
| S4/S9 lịch beat | ✅ PASS (DB 17:30) — chu kỳ thật CHƯA CHẠY |
| S2 D-5 nguyên nhân | ✅ PASS (3 nhánh loại, data sạch) |
| S1 flag API | ⚠ DB OK / HTTP CHƯA CHẠY (cần PAT) |
| S5 E2E | ⚠ CHƯA CHẠY (cần PAT/tenant) |
| S6 DB suite | ⚠ CHƯA CHẠY (cần Postgres) |

**Backfill vẫn khóa** (QĐ-11) — không phải do probe, mà do Owner quota + snapshot riêng chưa có.
