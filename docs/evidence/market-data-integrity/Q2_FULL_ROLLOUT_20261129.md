# Q2 FULL ROLLOUT — Recovery toàn sàn staging 2026-11-29 (Owner ủy quyền)

- **Code:** `origin/dev` sau PR #648/#649 · deploy `bash scripts/deploy-staging.sh`.
- **Quyết định:** sau canary đạt (xem `Q2_CANARY_RECOVERY_20261129.md`), rollout lệnh `recover_whale_auction_canonical --execute` cho **toàn bộ symbols**; **không** dùng `--chain`, **không** backfill DNSE.

## 1. An toàn

- Snapshot tươi trước rollout: 4 bảng `*_bk_q2full_20261129` (`signal_intelligence_whalealertcanonical` = **50.984** row) + bộ snapshot canary `*_bk_q2_20261129` trước đó. Rollback luôn sẵn.
- Dry-run toàn sàn: **4.846/50.984 row (9,5%)** thuộc khung ATC trước `2026-11-24` sẽ bị xóa — tỷ lệ nhất quán với khung 15 phút/phiên.
- Execute: `RECOVER: da xoa 4846 row (symbol=ALL)` — khớp 100% dry-run.

## 2. Kiểm chứng sau rollout

| Kiểm tra | Kết quả |
|---|---|
| `WhaleAlertCanonical` ATC aggressor trước cutoff, khung **14:30:01–14:59:59 ICT** | **0 row** — `I-3` đạt toàn cục |
| Row biên `14:30:00` | 24 row — theo `session_phase.py`/PLAN, ATC bắt đầu `14:30:01`, nên `14:30:00` thuộc `CONTINUOUS` → **không vi phạm** |
| Skew khung 14:00 (VIC/FPT/VNM) | 0,4409 / 0,5676 / 0,5962 — đều < 0,85 (trước 0,93–0,95) |
| Coverage `metric=market` | VIC 0,4633 · FPT 0,1153 · VNM 0,2965 — **không đổi** (công thức `tick_shares/DailyPrice.volume`, không phụ thuộc whale row) |

## 3. Materialize lại dữ liệu bị ảnh

- 3.609 cặp `(symbol, date)` / 240 mã / **46 ngày** (2026-05-22 → 2026-11-23) có whale row bị xóa → chạy `compute_session_facts_for_all_active(session_date=d)` cho 46 ngày.
- Script đếm báo `fail=35` nhưng đó là **lỗi bộ đếm grep** (stderr chứa log JSON nên pipeline không khớp `^REMAT`). Chẩn đoán trực tiếp: `2026-10-05` → `symbols_total=100, upserted=100, errors=0`; `2026-11-23` → `symbols_total=145, upserted=144, errors=0`. Không có ngày nào thực sự lỗi.
- 34 ngày có bucket `whale_fallback_only` — **SSOT duy nhất (QĐ-2, 2026-11-30)**, tách bắt buộc:
  - **Đã chứng minh:** `IntradayTick` lưu **51 ngày (2026-05-22 → 2026-11-27, 5,4M row)**; VIC 2026-10-05 có **348 tick aggressor**; sau materialize 2026-11-29, VIC có `partial_tick` coverage **0,1717** (27 bucket). So sánh trước/sau chứng minh "100% fallback" là **stale materialization**, không phải retention 7 ngày cũng không phải data gap.
  - **Chưa chứng minh:** cơ chế dẫn tới stale materialization — (a) materialize chạy trước khi tick ingest, (b) `DailyPrice.volume` null/0, (c) symbol không active trong `compute_session_facts_for_all_active`. Phải chạy 3 query đối chứng trên staging (read-only) trước khi mở backfill. `D4_D5_VERIFICATION_20261129.md` §D-5 và `docs/AUDIT_INDEPENDENT_20261129.md:120` trỏ về mục này; **không** được suy ra "không còn blocker".

## 4. Kết luận & ticket còn lại

- `I-3` sạch toàn sàn; lệch bán khung 14:00 hết; recovery idempotent; rollback sẵn.
- **Không đạt** `full_tick`/`verified` (coverage 11–46%) — cần **backfill `IntradayTick`** (quota DNSE + ghi DB lớn) ⇒ ticket riêng, không tự chạy.
- Full BE suite baseline 3865/60/234 — ghi `CHƯA ĐẠT` ở `FULL_BE_BASELINE_20261129.md`.
- Không đụng repo widget; không sửa schema mới; mọi thay đổi staging có snapshot.
