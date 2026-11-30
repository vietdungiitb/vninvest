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

## D-5 â Nguuyen nhan 34 ngay fallback 100% (DA SUA KET LUAN)

**Phat hien quan trong: giai thich "retention 7 ngay" trong Q2_FULL_ROLLOUT_20261129.md:25 la SAI, va "100% fallback" la trang thai STALE.

- `market_data_intraday_tick`: min=2026-05-22, max=2026-11-27, **5.409.084 row**, **51 distinct day**, **1377 symbol**. Retention KHONG phai 7 ngay.
- VIC ngay 2026-10-05: **349 tick (348 aggressor BUY/SELL)** ton tai. Sau materialize 2026-11-29, VIC buckets = `partial_tick` coverage 0.1717 (27 bucket) — KHONG con 100% fallback.
- `_load_intraday_tick_values` (session_facts_engine.py:369-380) dung ICT day dung. Khong phai loi date filter.
- **Ket luan (da chinh theo QD-2 2026-11-30):** "34 ngay fallback 100%" la stale materialization — DA CHUNG MINH bang so sanh truoc/sau (VIC 2026-10-05: 348 tick aggressor, sau materialize coverage 0.1717 = partial_tick). Khong phai retention 7 ngay, khong phai data gap. **CHUA CHUNG MINH** co che (materialize truoc ingest / DailyPrice.volume=0 / symbol khong active) — can 3 query doi chuyen tren staging truoc backfill. SSOT: `Q2_FULL_ROLLOUT_20261129.md:25`. Khong tuyen bo "khong con blocker".
- `DailyPrice.volume` va symbol active van can kiem tra truoc backfill (D-3 flag da xu ly over-coverage).
