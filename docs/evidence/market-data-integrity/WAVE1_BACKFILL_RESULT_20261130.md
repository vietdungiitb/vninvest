# WAVE 1 BACKFILL — KẾT QUẢ THẬT (2026-11-30)

> Chạy trên staging VPS `14.225.255.47`, code `dev @ 48e63509e`. Slow & safe: 30 slot, 10s gap, không `--chain`, snapshot riêng.

## 1. Lệnh tái tạo
```bash
# snapshot trước khi xóa
CREATE TABLE market_data_intraday_tick_bk_wave1_1130 AS SELECT * FROM market_data_intraday_tick
  WHERE symbol IN ('ACB','ANV','BAF','BID','BMP') AND timestamp >= '2026-11-17' AND timestamp < '2026-11-25';  -- 10379 row
DELETE FROM market_data_intraday_tick WHERE symbol IN (...) AND timestamp >= '2026-11-17' AND timestamp < '2026-11-25';
# backfill tuần tự
for sym in ACB ANV BAF BID BMP; do for d in 2026-11-17 18 19 20 23 24; do
  python manage.py shell -c "backfill_intraday_tick_system.apply(kwargs={'symbol':'$sym','trade_date':'$d'})"
  sleep 10
done; done
# materialize
python manage.py backfill_session_facts_buckets --symbol <sym> --from-date 2026-11-17 --to-date 2026-11-24
```

## 2. Kết quả thật
- **30/30 slot**: 24 `ok`, 6 `empty` (cuối tuần), **0 error, 0 rate-limit**.
- Tick sau backfill: ACB 19.553 · BID 28.995 · ANV 3.538 · BAF 2.295 · BMP 996.
- `dedup_key` distinct = count tuyệt đối ⇒ **không tick nhân đôi**.
- `over_coverage_detected=false` trên tất cả bucket ⇒ flag chạy đúng.
- Coverage sau materialize: ACB 0,106 · BID 0,102 · ANV 0,102–0,486 · BAF 0,100–0,583 · BMP 0 (không có DailyPrice).

## 3. Phát hiện quan trọng
DNSE tape completeness varies **0,1–1,11** so với `DailyPrice.volume` (VCI/KBS). Coverage thấp không phải vì backfill thiếu, mà vì **hai provider khác nhau**. `full_tick` (≥0,80) **không đạt được** với công thức hiện tại, dù backfill đầy đủ DNSE tape. Chi tiết: `docs/evidence/market-data-integrity/DNSE_VS_DAILY_VOLUME_20261130.md` (PR #706).

## 4. Quyết định của Owner (2026-11-30)
**Chọn (C): giữ `partial_tick` là trạng thái thường trực.** Không chạy Wave 2. Backfill Wave 2 vẫn khóa (QĐ-11) — cần Owner quota DNSE + snapshot riêng + cấm `--chain`.

## 5. Dọn
- Snapshot `market_data_intraday_tick_bk_wave1_1130` (10.379 row) giữ để rollback.
- Container/log tạm đã xóa; DB staging `vninvest_core` không bị đụng.