# Q2 CANARY RECOVERY — Staging 2026-11-29 (Owner ủy quyền quyết định kỹ thuật)

- **Repo:** `vninvest@dev` sau PR #648 (hotfix pgbouncer) · VPS `14.225.255.47` · deploy qua `deploy-staging.sh` (không `--verify`).
- **Quyết định của tôi (thay Owner):** snapshot 4 bảng → dry-run → execute **3 mã canary** → materialize lại → đo `I-3`/skew/**coverage**. Không backfill DNSE, không mở rộng toàn sàn.

## 1. Snapshot (rollback point)

4 bảng được copy trước mọi ghi/xóa:
`signal_intelligence_whalealertcanonical_bk_q2_20261129` · `market_serving_sessionfacts_bk_q2_20261129` · `market_serving_sessionfactsbucket_bk_q2_20261129` · `market_data_intraday_bar_bk_q2_20261129`.

## 2. Hotfix trước khi chạy

`recover_whale_auction_canonical --dry-run` v1 lỗi `psycopg2.errors.InvalidCursorName` — `.iterator()` dùng server-side cursor, pgbouncer transaction pooling không giữ được. Đã sửa sang `list(candidates)` (PR #648, regression test patch `QuerySet.iterator`), deploy lại staging, dry-run chạy OK.

## 3. Dry-run (không ghi)

| Mã | Số row ATC trước `2026-11-24` sẽ xóa |
|---|---:|
| VIC | 73 |
| FPT | 63 |
| VNM | 57 |

Tỷ lệ nhỏ so với tổng whale rows (VIC 2.346 · FPT 1.173 · VNM 603) — nhất quán với khung ATC 15 phút/phiên.

## 4. Execute canary + idempotency

| Mã | Trước | Sau | Đã xóa |
|---|---:|---:|---:|
| VIC | 2346 | 2273 | 73 |
| FPT | 1173 | 1110 | 63 |
| VNM | 603 | 546 | 57 |

Chạy lại lần 2 cho VIC → `RECOVER: da xoa 0 row` — **idempotent**.

## 5. Kiểm chứng sau recovery

- **I-3 (0 aggressor ATC trước cutoff):** sạch cho cả 3 mã, trừ **1 row VIC tại `14:30:00`** — theo `PLAN_MARKET_DATA_INTEGRITY_1127.md`/`session_phase.py` biên ATC bắt đầu `14:30:01`, nên `14:30:00` thuộc `CONTINUOUS`. **Không phải vi phạm I-3** theo định nghĩa đã chốt.
- **Skew khung 14:00** (tỷ lệ sell): VIC **0,4409** · FPT **0,5676** · VNM **0,5962** — đều < 0,85 (RFC baseline lệch 93,1–94,5%).
- **Coverage** (`metric=market`): VIC 0,4633 · FPT 0,1153 · VNM 0,2965 — không đổi, đúng vì `coverage_ratio = tick_shares / DailyPrice.volume` (phụ thuộc độ phủ tick, không phải số whale row). Muốn nâng coverage phải backfill `IntradayTick` — **chưa làm**.
- Materialize lại 3 mã `2026-11-27`: 3/3 `status=ok`.

## 6. Kết luận & next step

Canary đạt mục tiêu phản biện (hết lệch bán hệ thống, I-3 sạch theo spec). **Không tự mở rộng toàn sàn** — đó là thay đổi dữ liệu lớn hơn, cần quyết định riêng. Rollback luôn sẵn từ 4 bảng snapshot.
`I-2` parity & `coverage >= 0.80` vẫn chưa đạt vì thiếu tick — ticket backfill riêng.
