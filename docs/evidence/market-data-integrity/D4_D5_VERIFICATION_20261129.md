# VERIFY D-4 / D-5 — Staging read-only (2026-11-29, audit độc lập)

- **Phạm vi:** VPS `14.225.255.47`, DB staging `vninvest_core`, **chỉ SELECT**, không ghi/xóa.
- **Quyết định:** audit độc lập `docs/AUDIT_INDEPENDENT_20261129.md` (Entry 725) đặt D-4/D-5 là P1 blocker trước backfill tick.

## D-4 — I-3 kiểm chứng độc lập

- **Join đúng:** `signal_intelligence_whalealertcanonical.alert_id` (bigint PK of `UnifiedAlert`) → `signal_intelligence_unifiedalert.id` (bigint). Lần verify trước (`Q2_FULL_ROLLOUT_20261129.md:16`) không lưu SQL và dùng join sai (`u.alert_id` uuid) ⇒ lỗi type; nay đã sửa.
- **Kết quả:**
  - Strict ATC khung `14:30:01–14:59:59.999 ICT` (session_date < 2026-11-24, side buy/sell, source_ref `whale_tick:`) = **0 row**.
  - Boundary `14:30:00` = **24 row** — theo `session_phase.py:59-62` ATC bắt đầu `14:30:01`, nên `14:30:00` thuộc `CONTINUOUS` ⇒ **không vi phạm I-3** (khớp spec).
  - Phân bố phút 14: phút 16–29 (continuous) còn row; phút 30 = 24 (boundary); phút 31–59 = 0. minute 27–30 heavy (14:27–14:30) là continuous hợp lệ.
- **Kết luận D-4:** I-3 đạt toàn cục theo spec, nhưng bằng chứng **độc lập** mới có giờ (query trên). Evidence cũ (`Q2_FULL_ROLLOUT_20261129.md:16`) nên được cập nhật trỏ vào file này. Beat reconciliation 15:15 ICT thật vẫn **CHƯA CHẠY**.

## D-5 — Nguyên nhân 34 ngày fallback 100%

**Phát hiện quan trọng: giải thích "retention 7 ngày" trong `Q2_FULL_ROLLOUT_20261129.md:25` là SAI.**

- `market_data_intraday_tick`: `min(timestamp)=2026-05-22`, `max=2026-11-27`, **5.409.084 row**, **51 distinct day**, **1377 symbol**. Retention rõ ràng KHÔNG phải 7 ngày.
- VIC ngày 2026-10-05: **349 tick** (348 aggressor BUY/SELL) — ticks TỒN TẠI, nhưng bucket `cvd_source='whale_fallback_only'` 100%.
- `_load_intraday_tick_values` (`session_facts_engine.py:369-380`) dùng `start=make_aware(combine(session_date, time.min))` với `TIME_ZONE='Asia/Ho_Chi_Minh'` ⇒ đúng ICT day. Không phải lỗi date filter.
- **Kết luận:** fallback 100% không do thiếu tick. Nguyên nhân thực chưa xác định — khả năng: (a) materialize chạy trước khi tick được ingest cho ngày đó, (b) `DailyPrice.volume` cho ngày đó = 0/NULL ⇒ `classify_cvd_source` trả `whale_fallback_only` (line 393), (c) symbol không active trong `compute_session_facts_for_all_active`. Cần điều tra từng ngày/mã trước khi backfill.

## Hậu quả cho audit

- D-5 trong `AUDIT_INDEPENDENT_20261129.md` phải đổi từ "chứng minh retention" sang "điều tra data gap thực sự".
- `Q2_FULL_ROLLOUT_20261129.md:25` câu "hợp lệ: IntradayTick chỉ giữ 7 ngày" **không còn đúng** — cần sửa để tránh lừa người đọc.
- Backfill `IntradayTick` không phải điều kiện duy nhất để đạt `full_tick`; cần xác định tại sao ticks có sẵn không được dùng.
