# BẰNG CHỨNG CỔNG C1 — True Coverage & SR-01..SR-04

- **Ngày:** 2026-11-29 · **Branch:** `feat/c1-true-coverage` · **Base:** `origin/dev @ 38fdd2933`
- **Claim:** `c1-true-coverage` (`70a2edee7`, trước code) · **Owner Q-C1..Q-C5:** đều theo khuyến nghị (dưới đây).
- **Plan:** `docs/PLAN_CVD_PHASE2_TV_PARITY_AND_COVERAGE_20261128.md` REV.2 + `CONSENSUS_CVD_PHASE2_20261128.md`.

## 1. Quyết định Owner đã chốt

- Q-C1: `coverage_ratio = min(tick_shares / DailyPrice.volume, 1.0)`; `>=0.80 → full_tick`, `(0,0.80) → partial_tick`, `0 → whale_fallback_only`; cảnh báo `raw_ratio > 1.05`.
- Q-C2: giữ `unit='vnd'`, bổ sung shares additive (`market_buy_shares`/`market_sell_shares` — tính ở C1, lưu schema ở C2).
- Q-C3: KHÔNG fallback `bar_polarity_proxy_1m` trước `coverage_from` (Rule 15).
- Q-C4: giữ `enableCVD=false` mặc định đến sau C1 + S4 canary.
- Q-C5: mở C1→C2→C3→C4 sau khi S0–S6 merge (đã xong).

## 2. Thay đổi

| File | Nội dung |
|---|---|
| `market_serving/session_facts_engine.py` | `compute_coverage_ratio`, `classify_cvd_source`, `is_unit_mismatch`; `_load_intraday_tick_values` dùng `django.timezone.make_aware` (SR-02); `_aggregate_market_from_rows(..., daily_volume=...)` trả coverage thật + shares; `compute_market_cvd_from_ticks` đọc `DailyPrice.volume` |
| `market_serving/views.py` | Top-level (history + single-day) tổng hợp **toàn bộ bucket** thay vì `bucket_rows[0]` (SR-03): `cvd_source` worst-case, `coverage_ratio` min, `trade_count` sum |

## 3. Fail-before / pass-after (VPS, DB tạm `c1_coverage`)

| Lần | Kết quả |
|---|---|
| Fail-before | `ImportError: cannot import name 'compute_coverage_ratio'` → `FAILED (errors=4)` |
| Pass-after bản cuối | `Ran 17 tests ... OK`, `TEST_EXIT=0` (4 file: `test_true_coverage`, `test_c1_api`, `test_market_cvd_ssot`, `test_session_facts_api`) |

**Chống xanh giả:** assert số cụ thể (`800/1000=0.8`, `1500/1000→1.0`, class 3 mức); `market_buy_shares=80`; timestamp aware; unit guard tỷ lệ (`300 vs close 500` hợp lệ · `300000 vs 500` lỗi) — không dùng ngưỡng `<1000` cứng.

## 3b. Sửa theo re-audit v1 (`C1_REAUDIT.md`, `NEED_REVISION` 4 P1)

| ID | Mức | Fix |
|---|---|---|
| F-01 | P1 | SR-04 vào **data path**: `_aggregate_market_from_rows(..., ref_close=...)` normalize `price*1000` chỉ khi `ref_close>=5000`, `0<price<1000`, `ref_close/price>=100`; test assert `5_000_000` vs control penny `50_000`. |
| F-02 | P1 | History top-level dùng **trung bình trên `tick_days`** (không tính ngày `whale_fallback_only` tự fill) + `all(full_tick)`; single-session theo PLAN §69 lấy `bucket_rows[0]` cho source/coverage, `trade_count` sum. Test 3 ngày → `0.75 / partial_tick / 35`. |
| F-03 | P1 | `data_quality` map 3 trạng thái PLAN §57-61: whale→`derived_from_whale_alerts`, market+full→`verified`, partial→`partial_tick`, fallback→`degraded`. |
| F-04 | P1 | `daily_volume=0` nhưng có tick → `partial_tick` (không under-report thành fallback). |

R-3: `is_unit_mismatch` (10×/0.1×) chỉ là helper test — guard thật dùng 100× theo PLAN §71; ghi rõ để tránh drift. `_reconciliation_quality` của S6 giữ lại nhưng C1 không còn dùng cho API field (PLAN §55-62). Audit v2 `C1_REAUDIT_R2.md` → **AGREE**.

## 4. Regression

`market_serving` 66 test: 1 fail `test_min_value_floor_and_empty_state` (`200 != 400`) — **đã tái hiện trên `origin/dev` gốc ở S2/S5**, không phải C1.

## 5. Gate

| Gate | Kết quả |
|---|---|
| `py_compile` 3 file | exit 0 |
| `check-multi-agent` | exit 0 |
| `pre-push-gate` | 36 PASS / 0 FAIL |
| BE test VPS | 12/12 OK, DB tạm dọn sau |

## 6. `CHƯA CHẠY`

Deploy staging / probe coverage thật theo CSV TV 4 mã mới (`VIC/VCB/TPB/VHM`) — chờ Owner/Q8. C2/C3/C4 chưa mở.

## 7. Phân tích 4 CSV TV mới (read-only, 2026-11-29)

| File | rows | range | `H<max(O,C)` | `L>min(O,C)` | `after-before≠delta` |
|---|---:|---|---:|---:|---:|
| VIC 1D (4) | 2682 | 2016-02-18..2026-11-27 | 0 | 0 | 0 |
| VCB 1D (1) | 1571 | 2020-08-12..2026-11-27 | 0 | 0 | 0 |
| TPB 1D (5) | 1571 | 2020-08-12..2026-11-27 | 0 | 0 | 0 |
| VHM 1D (4) | 1571 | 2020-08-12..2026-11-27 | 0 | 0 | 0 |

`up+dn ≠ total` là bình thường (volume trung tính), không phải lỗi dữ liệu.
