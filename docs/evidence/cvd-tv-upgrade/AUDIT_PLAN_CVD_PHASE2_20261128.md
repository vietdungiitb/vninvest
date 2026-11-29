# BÁO CÁO AUDIT KỸ THUẬT ĐỘC LẬP — Kế hoạch CVD Phase 2 (`docs/cvd-tv-analysis-plan`)

- **Ngày bắt đầu:** 2026-11-28 · **Auditor:** `research` subagent độc lập (`b6461237-5071-468e-8225-7f8445c16d0e`, chỉ đọc — 0 file bị sửa)
- **Đối tượng:**
  1. `docs/evidence/cvd-tv-upgrade/ANALYSIS_TV_CVD_AND_STAGING_GROUNDTRUTH_20261128.md`
  2. `docs/evidence/cvd-tv-upgrade/SUPERVISORY_REVIEW_S5_M05_20261128.md`
  3. `docs/PLAN_CVD_PHASE2_TV_PARITY_AND_COVERAGE_20261128.md`
  4. `docs/CVD_PROGRAM_SUPERVISION_TRACKER_20261128.md`

---

## Vòng 1 — Verdict: `NEED_REVISION` (4 P1 + 3 P2)

### Tóm tắt đối chiếu
- Toàn bộ `file:line` trên `origin/dev` (`wt/cvd-tv-analysis-plan @ 012fa38f0`) và nhánh S5 (`wt/m05-market-cvd`) **khớp 100%**.
- Toàn bộ số liệu định lượng từ 3 CSV TradingView (`VHM 1D`, `VIC 60`, `VIC 1D`) đã được auditor chạy script Python read-only độc lập kiểm chứng **khớp 100%**.
- Các phát hiện giám sát `SR-01..SR-04` trên `feat/m05-market-cvd` đều được xác nhận có thật.
- Số liệu staging DB từ `14.225.255.47` trong `ANALYSIS_TV_CVD...md` §3 do auditor vòng 1 không SSH trực tiếp nên ghi nhận trạng thái `CHƯA XÁC MINH ĐỘC LẬP` bởi auditor.

### Objections cần sửa (4 P1 + 3 P2)

1. **O1 (`P1`) — `C2` (`PLAN_CVD_PHASE2...:62-70`):**
   - Mâu thuẫn tên field DB giữa `:63` (`market_cvd_open/high/low/close`) và `:69` (`delta_high`, `delta_low`).
   - Dữ liệu `SessionFactsBucket` sinh trước C2 có `default=0` ⇒ nếu tính `cvd_high = cvd_open + 0` khi `delta > 0` sẽ vỡ bất biến OHLC (`cvd_high < cvd_close`).
   - `_load_intraday_tick_values` (`session_facts_engine.py:354-357`) thiếu `'pk'` và `.order_by('timestamp', 'pk')`; chưa quy định `cvd_open..close` khi `metric=whale`.
2. **O2 (`P1`) — `C3` (`PLAN_CVD_PHASE2...:78-91`):**
   - `cvd_divergence` nếu tính trên chuỗi sau Anchor Reset sẽ tạo phân kỳ giả tại biên reset (`1D`/`1W`/`1M`).
   - Không nên bật Absorption/Divergence trên `partial_tick` (số liệu VHM biến thiên `5,5% → 59,2%` làm biến dạng `median(|delta|_20)`).
   - Thiếu warm-up 20 phiên trước `start_date`, thiếu làm rõ nguồn OHLC giá cho intraday (staging chỉ có `1m` & `1H`), và thiếu validation/cache key `anchor` ở nhánh single-session.
3. **O3 (`P1`) — `C1` (`PLAN_CVD_PHASE2...:42-57`, `TRACKER...:18,20,35`):**
   - Chưa cập nhật signature `compute_market_cvd_from_ticks` / `_aggregate_market_from_rows` để nhận `daily_volume` & `prev_close`.
   - `min(tick_shares / dp_vol, 1.0)` kẹp trần 1.0 có thể che giấu lỗi nhân đôi tick (`raw_ratio > 1.05`).
   - Công thức `SR-03` ở history còn mơ hồ ("trung bình gia quyền hoặc min") và chưa xử lý trường hợp mọi ngày đều `tick_shares == 0`.
   - Chồng lấn ranh giới `C1` vs `S6` (`data_quality` và `GlobalSymbolCoverage.detail`).
   - `SR-04` chưa chốt phương án + GWT.
4. **O4 (`P1`) — `C4` (`PLAN_CVD_PHASE2...:93-105,124`):**
   - Chưa thiết kế thay `darkMoneyData.cvd_series` trên `1D` (`StockDetailPage.tsx:162-184`, `useStockDetailPageModel.js:126,190`), và bỏ sót khung `1W` (`SessionFactsCvdView` chưa hỗ trợ `1W`).
   - Thiếu `packages/web/src/utils/VNInvestSignalAdapter.js` (`mapToCvdSeries`) trong `SCOPE`.
5. **O5 (`P2`):** `L-M02` trùng giữa `multi-agent.md` và `migrations.md`, phải ghi rõ tên file (`INDEX.md:139`).
6. **O6 (`P2`):** Gate `node scripts/check-lessons.mjs` đã PASS (`14 file | 60/60 lesson | sach`), cần cập nhật kết quả thật vào bảng baseline.
7. **O7 (`P2`):** `ANALYSIS_TV_CVD...md:19` sửa mô tả cột trùng là `col[13..25]` ↔ `col[33..45]` (`col[46]` là separator, `col[47..50]` là bản sao `CVD Open/High/Low/Close` rỗng).

### Cổng auditor vòng 1 tự chạy
- `node packages/web/scripts/check-multi-agent.mjs` → **PASS (exit 0)**
- `node scripts/check-lessons.mjs` → **PASS (exit 0)**
- Python read-only verification trên 3 CSV TradingView → **PASS (khớp 100%)**

---

## Vòng 2 — Verdict: `AGREE` (kèm 4 Reservation `R-1..R-4`)

- **Ngày re-audit:** 2026-11-28 · **Auditor:** `research` subagent độc lập (`b6461237-5071-468e-8225-7f8445c16d0e`, chỉ đọc)
- **Đối tượng:** `PLAN_CVD_PHASE2...md` REV.2 (183 dòng), `ANALYSIS_TV_CVD...md` (175 dòng), `SUPERVISORY_REVIEW_S5_M05...md` (91 dòng), `CVD_PROGRAM_SUPERVISION_TRACKER...md` (43 dòng).

### Kết quả đóng Objection Vòng 1
- **O1 (`P1`) — ĐÃ ĐÓNG:** Chốt 5 field additive (`market_delta_high`, `market_delta_low`, `market_buy_shares`, `market_sell_shares`, `has_intrabar_excursion`), `.values('pk', ...).order_by('timestamp', 'pk')`, clamp an toàn cho pre-C2 (`cvd_ohlc_exact=False`) và `None` cho `metric=whale`.
- **O2 (`P1`) — ĐÃ ĐÓNG:** `cvd_divergence` luôn đọc chuỗi `continuous_cvd` (`anchor=none`), gate `full_tick` (`>=0.80`), khóa nguồn OHLC (`1D` / `1h`), warm-up `-35d` (sẽ nới `-45d` theo `R-2`), validation + cache key `{anchor}` cho cả `v6` & `v4`.
- **O3 (`P1`) — ĐÃ ĐÓNG:** Chốt signature `_aggregate_market_from_rows(..., daily_volume, ref_close)` & `compute_market_cvd_from_ticks`, log `raw_ratio > 1.05`, khóa 1 công thức `SR-03` (`avg` trên `tick_days`), tách ranh giới `S6` vs `C1`, chốt ratio guard `SR-04` trên cơ sở probe `55.386` penny/CW vs `15` rows/`5` mã.
- **O4 (`P1`) — ĐÃ ĐÓNG:** Thiết kế chuyển mạch `1D` (`getSessionFactsCvd` không bị `darkMoneyData` ghi đè), giữ `1W` dùng `darkMoneyData` có nhãn rõ, thêm `VNInvestSignalAdapter.js` vào `SCOPE`.
- **O5, O6, O7 (`P2`) — ĐÃ ĐÓNG:** Sửa `multi-agent.md#L-M02` / `migrations.md#L-M02`, cập nhật `check-lessons.mjs` PASS, sửa cột lặp `col[13..25]` ↔ `col[33..45]`.

### 4 Reservation (`R-1..R-4`)
| ID | Nội dung | Người đóng | Thời điểm đóng |
|---|---|---|---|
| **R-1** | Đồng bộ dòng `:19` (`avg(tick_days)`) và đánh `[x]` dòng `:89` (đã chạy probe `55.401` rows) trong `SUPERVISORY_REVIEW_S5_M05_20261128.md` | Tác giả plan | **B4** (đã đóng ngay khi lập Consensus) |
| **R-2** | Nới warm-up `-35d` lên `-45d` (hoặc ≥20 trading rows) tránh thiếu mẫu dịp nghỉ Tết (`PLAN` `:121`) | Tác giả / Implementer `C3` | Đã cập nhật vào `PLAN` REV.2; test ghim khi mở `C3` |
| **R-3** | Owner chốt `Q-C1..Q-C5`; chỉ mở `C1` sau khi `S1→S2→S3→S5` (+ `S6`) merge; chạy `agent-sync.ps1` + re-verify `file:line` trước B5 (`L-003`) | Owner + Coordinator | **B4 / trước B5** |
| **R-4** | Số liệu Staging DB (`14.225.255.47`) trong `ANALYSIS_TV_CVD...md` §3 là do tác giả/đồng nghiệp query trực tiếp, auditor vòng 1–2 không SSH VPS ⇒ ghi nhận trạng thái `CHƯA XÁC MINH ĐỘC LẬP` bởi auditor | Auditor & Tác giả | Ghi minh bạch trong `CONSENSUS` |

### Cổng auditor vòng 2 tự chạy
- `node packages/web/scripts/check-multi-agent.mjs` → **PASS (exit 0)**
- `node scripts/check-lessons.mjs` → **PASS (exit 0)**
- `pytest` / `makemigrations --check` / `tsc` / `npm run build` / SSH VPS staging → **CHƯA CHẠY** (audit read-only doc-only).
