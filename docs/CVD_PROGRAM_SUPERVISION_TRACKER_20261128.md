# Bảng Điều hành & Giám sát Chương trình CVD / Market Data Integrity (`vninvest`)

- **Cập nhật:** 2026-11-28 · **Branch doc:** `docs/cvd-tv-analysis-plan` · **`origin/dev` hiện tại:** `012fa38f0` (Entry 683)
- **Mục đích:** Theo dõi trạng thái thực thi xuyên suốt từ chương trình nền **Phase 1 (`S0..S6`)** sang **CVD Phase 2 (`C1..C4`)** để Owner đối chiếu, mở cổng và giám sát nhất quán.

---

## 1. Trạng thái Toàn Chương trình (`S0..S6` → `C1..C4`)

| Giai đoạn | Slice / Mã | Branch / PR | Trạng thái (2026-11-28) | Điều kiện mở cổng / Giám sát bắt buộc |
|---|---|---|---|---|
| **Nền P0** | **S0** (`mdi-plan-1127`) | `docs/mdi-plan-1127` / **PR #586** | Chờ merge PR doc | Plan REV.3 + Consensus `AGREE` đã xong |
| **Nền P0** | **S1** (`m01-bar-overwrite`) | `feat/m01-bar-overwrite` / **PR #591** | Đã code + re-audit `AGREE` — **Chờ merge** | Merge **trước** S5/C1 (chặn cụt `IntradayBar`) |
| **Nền P0** | **S2** (`m02-auction-isolation`) | `feat/m02-auction-isolation` / **PR #596** | Đã code + re-audit `AGREE` — **Chờ merge** | Cách ly ATO/ATC + mẫu số `total_v` + whale 500M |
| **Nền P0** | **S3** (`m03-tick-dedup`) | `feat/m03-tick-dedup` / **PR #600** | Đã code + re-audit v2 `AGREE` — **Chờ merge** | Unique `dedup_key` (`seq_in_key`) cho `IntradayTick` |
| **Nền P1** | **S5** (`m05-market-cvd`) | `feat/m05-market-cvd` (`f7bbf8acc`, chưa mở PR) | Đang hoàn tất sau `S5_REAUDIT_R2` | Rebase `origin/dev` + full gates + re-audit v3 `AGREE` trước merge. Ghi nhận 4 điểm giám sát **`SR-01..SR-04`** (fix chính ở **C1**) |
| **Nền P0** | **S4** (Cleanup & Recovery) | Chưa mở claim code | **KHÓA THI HÀNH STAGING (Q2=KHÔNG)** | Chỉ mở sau khi **S1+S2+S3+S5 merge** + Owner duyệt snapshot 4 bảng + `--dry-run` canary `VIC/FPT/VNM` *(đã probe `SR-04`: 55.386/55.401 tick `<1000` là penny/CW thật, chỉ 15 rows/5 mã lỗi đơn vị)* |
| **Nền P1/P2** | **S6** (Reconciliation + Alert) | Chưa mở claim | Chờ sau S4 | Task đối soát `15:15 ICT` + `GlobalSymbolCoverage.detail` (`verified\|degraded`) + `I-1..I-6`. Chạy **trước** `C1` (hoặc đồng bộ nhận `partial_tick`) |
| **Phase 2** | **C0** (`cvd-tv-analysis-plan`) | `docs/cvd-tv-analysis-plan` | **Đang thực thi S0 doc-only** | Phân tích TV CSV + Staging ground-truth + Giám sát S5 + Plan REV.2 + Re-Audit B3 + Consensus B4 |
| **Phase 2** | **C1** (True Coverage + TZ + Guard) | `feat/cvd-c1-true-coverage` *(dự kiến)* | **Chờ S5 (+ S6) merge & Q-C1..Q-C5** | Sửa `SR-01..SR-04`: `coverage_ratio = min(tick_shares / DailyPrice.volume, 1.0)` + cảnh báo `raw > 1.05`, `partial_tick` vs `full_tick` (`>=0.80`), `make_aware`, tổng hợp top-level, unit guard theo `DailyPrice.close` |
| **Phase 2** | **C2** (CVD Candles OHLC + Shares) | `feat/cvd-c2-ohlc-candles` *(dự kiến)* | **Chờ C1 merge** | Thêm `market_delta_high/low`, `market_buy/sell_shares`, `has_intrabar_excursion` (bảo toàn `L<=min(O,C)<=max(O,C)<=H` cả trên pre-C2), migration do `makemigrations` sinh |
| **Phase 2** | **C3** (Anchor Reset + Analytics) | `feat/cvd-c3-anchor-signals` *(dự kiến)* | **Chờ C2 merge** | `?anchor=none|1D|1W|1M` (cache key chứa `anchor` ở cả single & history) + `cvd_analytics.py` (Absorption + Divergence tính trên `anchor=none`, chỉ bật khi `full_tick >= 0.80`, warm-up ≥20 phiên) |
| **Phase 2** | **C4** (FE Wiring & Trust UX) | `feat/cvd-c4-fe-wiring` *(dự kiến)* | **Chờ C1+C2+C3 & S4 canary** | Toggle `Whale/Market CVD`, `Anchor Reset`, thay `darkMoneyData` ở `1D` (giữ `Whale` ở `1W` có nhãn rõ), `VNInvestSignalAdapter.js`, Trust Badge `% coverage` |

---

## 2. Thứ tự Merge & Deploy Chuẩn trên VPS Staging (`14.225.255.47`)

1. **Đợt 1 (Code P0 nền):** Merge PR `#586` (S0 doc) → `#591` (S1) → `#596` (S2) → `#600` (S3, có migration `market_data`).
2. **Đợt 2 (Market CVD nền — S5):** Rebase `feat/m05-market-cvd` lên `dev` mới → chạy gates + re-audit v3 → merge PR S5 (có migration `market_serving` `0008`).
3. **Đợt 3 (Deploy, Canary S4 & S6 — cần Owner chốt Q2):**
   - Deploy `dev` lên `14.225.255.47` (`bash scripts/deploy-staging.sh --verify`).
   - Snapshot 4 bảng DB → `--dry-run` → backfill 1 lần duy nhất cho canary `VIC, FPT, VNM` → xác minh `coverage_ratio` tăng từ ~20% lên ≥95% và `I-1..I-3` xanh → mở rộng VN30/toàn sàn.
   - Triển khai **S6** (reconciliation `15:15 ICT`, `GlobalSymbolCoverage.detail`).
4. **Đợt 4 (CVD Phase 2 — `C1 → C2 → C3 → C4`):** Mở tuần tự sau khi Đợt 2 (+ S6) xong.

---

## 3. Rủi ro Trọng yếu cần Giám sát liên tục

1. **Migration conflict (`L-M01`, `migrations.md#L-M02`):** S3 (`market_data`) và S5 (`market_serving`) đều có migration mới; `C2` tuyệt đối không mở migration trước khi S5 merge vào `dev`.
2. **Ảo giác `full_tick` (`SR-01`):** Sau khi deploy S5 nhưng trước khi chạy S4 backfill + C1, mọi symbol trên staging bị thiếu tick (như VHM 20,9%) sẽ tự báo `coverage_ratio = 1.0, full_tick, verified`. **Không được bật `enableCVD` hay giới thiệu `metric=market` ra UI công khai cho tới khi C1 + S4 hoàn tất.**
3. **Bẫy đơn vị giá (`SR-04`):** `55.386/55.401` tick `< 1000` là penny/CW thật — tuyệt đối **không** nhân `1000×` mù theo ngưỡng `< 1000`; chỉ chuẩn hóa 15 rows/5 mã có `DailyPrice.close >= 5000` (tỷ lệ `>= 100`).
