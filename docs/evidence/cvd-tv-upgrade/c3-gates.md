# BẰNG CHỨNG CỔNG C3 — Anchor Reset (none|1D|1W|1M) & CVD Analytics

- **Ngày:** 2026-11-29 · **Branch:** `feat/c3-anchor-analytics` · **Base:** `origin/dev @ 20360287a`
- **Claim:** `c3-anchor-analytics` (`7145906d6`, trước code).

## 1. Thay đổi

| File | Nội dung |
|---|---|
| `market_serving/cvd_analytics.py` (mới) | `anchor_key`, `running_by_anchor`, `compute_cvd_analytics` (pure): luôn dùng `continuous_cvd` (anchor=none) chống false divergence; gate `full_tick`/coverage>=0.80; window `1D`/`1h` (khác → `unsupported_window`); absorption & divergence theo PLAN §122-126 |
| `views.py` | validate `?anchor` → 400 `UNSUPPORTED_ANCHOR`; cache key history `v6` + single `v4` đều có `{self._anchor}`; running display reset theo anchor; series trả `analytics_status`/`absorption_signal`/`divergence_signal` |
| test mới 7 case | anchor 1M/none, low-coverage skip, unsupported window, bullish absorption (control biết trước), no-false-divergence, bad anchor 400 |

## 2. Fail-before / pass-after

| Lần | Kết quả |
|---|---|
| Fail-before | `ModuleNotFoundError: market_serving.cvd_analytics` → `FAILED` |
| Pass-after | `Ran 29 tests ... OK`, `TEST_EXIT=0` (6 file) |

**Control L-V01:** 20 phiên nền + phiên cuối `delta=-3*median`, `range=0.3*median`, close>open → `bullish_absorption`; 25 phiên giá & CVD cùng tăng → cả 4 cờ `False` (không false divergence).

## 3. Gate

| Gate | Kết quả |
|---|---|
| `py_compile` 3 file | exit 0 |
| `check-multi-agent` | 0 lỗi |
| BE test VPS | 29/29 OK |

## 4. `CHƯA CHẠY` / nợ đã ghi

- Deploy staging / probe anchor thực trên 4 CSV TV.
- `absorption_signal`/`divergence_signal` ở API trả `None` + `analytics_status` — tín hiệu chi tiết có sẵn trong pure engine nhưng chưa inject OHLC giá thật vào read-path (`DailyPrice`/`IntradayBar`); để reservation cho C3b nếu Owner muốn bật.
- C4 (FE wiring) chưa mở.
