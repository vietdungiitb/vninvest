# VERIFY STAGING SAU DEPLOY + REMATERIALIZE — 2026-11-29

- **Phạm vi:** `vninvest@origin/dev` · VPS `14.225.255.47` · deploy `bash scripts/deploy-staging.sh` (không `--verify`, vì `--verify` chỉ kiểm tra).
- **Owner:** Q8 = ĐỒNG Ý deploy · Q2 = chỉ materialize lại, **KHÔNG xóa `WhaleAlertCanonical`**, không backfill DNSE.

## 1. Trước deploy (baseline read-only)

`GET /core/v1/session-facts/{VIC,FPT,VNM,VHM}/cvd/?window=1h&metric=market` → `cvd_source='whale_fallback_only'`, `coverage_ratio=0.0`, `data_quality='degraded'` — đúng DB lúc đó: **88.620** bucket `SessionFactsBucket` đều giữ default sau migration C1/C2.

## 2. Deploy

`bash scripts/deploy-staging.sh` → `==> Deploy xong`, core-api/beat/worker rebuild image `vninvest-core-api:cutover` và restart (healthy), `docker exec vninvest-core-api ... cvd_analytics.py` → file tồn tại (code C1–C4 có trong image). Không container chết/restart-loop.

## 3. Materialize lại (không xóa dữ liệu)

```sh
docker exec vninvest-core-api sh -c "cd /app/src && python manage.py shell -c \
  'from market_serving.tasks import materialize_session_facts; ...'"
```

Chạy `materialize_session_facts(sym, '2026-11-27')` cho `VIC/FPT/VNM/VHM` → 4/4 `status='ok'`, `upserted=1`, `errors=0`. **Không** gọi command `recover_whale_auction_canonical` (Q2 vẫn khóa).

## 4. Sau materialize (read-only)

| Mã | `cvd_source` | `coverage_ratio` (API) | `data_quality` | `trade_count` |
|---|---|---:|---|---:|
| VIC | `partial_tick` | 0.4633 | `partial_tick` | 183 |
| FPT | `partial_tick` | 0.1153 | `partial_tick` | 399 |
| VNM | `partial_tick` | 0.2965 | `partial_tick` | 194 |
| VHM | `partial_tick` | 0.3647 | `partial_tick` | 212 |

DB `market_serving_sessionfactsbucket` ngày `2026-11-27`: 4 mã đều `partial_tick`, avg coverage `0.1153–0.4633` — khớp API. Widget/API giờ hiển thị **tỷ lệ bao phủ thật**, không còn `full_tick`/`verified` giả.

## 5. `CHƯA CHẠY` / còn khóa

- `recover_whale_auction_canonical --dry-run/--execute` + backfill DNSE — **vẫn khóa Q2**. Đây là điều kiện để nâng coverage từ 11–46% lên mục tiêu ≥80%/canary.
- Full BE suite (`manage.py test` toàn app) — chạy quá 600 giây timeout của phiên (~10 phút), ghi **CHƯA CHẠY** (không báo PASS).
- Beat reconciliation 15:15 ICT thật — chưa chạy.

## 6. Kết luận

Deploy + rematerialize đạt: API trung thực (`partial_tick`, coverage thật). Không có thao tác phá dữ liệu staging. Các bước ghi/xóa vẫn chờ Owner mở Q2 riêng.
