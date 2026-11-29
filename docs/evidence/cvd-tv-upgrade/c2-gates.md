# BẰNG CHỨNG CỔNG C2 — True CVD Candles & Dual-Unit

- **Ngày:** 2026-11-29 · **Branch:** `feat/c2-cvd-candles` · **Base:** `origin/dev @ 1a996858c`
- **Claim:** `c2-cvd-candles` (`8e09b5598`, trước code) · **Plan:** §Slice C2 (PLAN_CVD_PHASE2...REV.2).

## 1. Thay đổi

| File | Nội dung |
|---|---|
| `market_serving/models.py` + migration `0009_...` | 5 field additive: `market_delta_high`, `market_delta_low`, `market_buy_shares`, `market_sell_shares`, `has_intrabar_excursion` (migration do `makemigrations` sinh) |
| `session_facts_engine.py` | `compute_cvd_candle` (OHLC an toàn), `_load_intraday_tick_values` lấy `pk` + sort `(timestamp, pk)`, excursion tuần tự mỗi bucket, `_build_bucket_rows`/materialization truyền 5 field |
| `views.py` | `.values()` + history/single-day series trả `cvd_open/high/low/close`, `cvd_ohlc_exact`, `buy_shares`, `sell_shares`; `metric=whale` trả `None` fields (backward-compat) |

## 2. Fail-before / pass-after (VPS DB tạm `c2_candles`)

| Lần | Kết quả |
|---|---|
| Fail-before | `ImportError: cannot import name 'compute_cvd_candle'` → `FAILED` |
| Pass-after | `Ran 21 tests ... OK`, `TEST_EXIT=0` (5 file) |

**Chống xanh giả:** assert giá trị `cvd_high=300M`, `cvd_low=-100M`, `cvd_close=-50M`, `cvd_ohlc_exact=True`; pre-C2 fallback `high=400M, low=0, exact=False`; control penny (`50_000`) vs unit-bug (`5_000_000`); invariant `low<=min(O,C)<=max(O,C)<=high` mọi trường hợp.

## 3. Gate

| Gate | Kết quả |
|---|---|
| `py_compile` 5 file | exit 0 |
| `makemigrations --check` | 0 diff (migration `0009` sau `0008`) |
| `check-multi-agent` | 0 lỗi |
| `pre-push-gate` | 36 PASS / 0 FAIL |
| `check-system-design --check` | SACH — 156 migration |

## 4. `CHƯA CHẠY`

Deploy staging, probe OHLC thực với 4 CSV TV đã cung cấp (`VIC/VCB/TPB/VHM`), C3/C4 chưa mở.
