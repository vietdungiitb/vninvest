# ĐỒNG THUẬN (B4) — Phân tích TV CVD, Giám sát S5 & Kế hoạch CVD Phase 2 (`C1..C4`)

- **Ngày đồng thuận:** 2026-11-28 · **Branch:** `docs/cvd-tv-analysis-plan` · **Base:** `origin/dev @ 012fa38f0` (Entry 683)
- **Claim:** `cvd-tv-analysis-plan` (doc-only S0)
- **Đối tượng đồng thuận:**
  1. `docs/PLAN_CVD_PHASE2_TV_PARITY_AND_COVERAGE_20261128.md` (**REV.2**)
  2. `docs/evidence/cvd-tv-upgrade/ANALYSIS_TV_CVD_AND_STAGING_GROUNDTRUTH_20261128.md`
  3. `docs/evidence/cvd-tv-upgrade/SUPERVISORY_REVIEW_S5_M05_20261128.md`
  4. `docs/CVD_PROGRAM_SUPERVISION_TRACKER_20261128.md`

---

## 1. Chuỗi Audit Độc lập (B3)

| Vòng | Tài liệu ghi nhận | Verdict | Tóm tắt |
|---|---|---|---|
| Vòng 1 | `AUDIT_PLAN_CVD_PHASE2_20261128.md` §Vòng 1 | `NEED_REVISION` | `file:line` & CSV số liệu khớp 100%; có 4 objection `P1` (`O1..O4`) và 3 objection `P2` (`O5..O7`) |
| Vòng 2 | `AUDIT_PLAN_CVD_PHASE2_20261128.md` §Vòng 2 | **`AGREE` (với `R-1..R-4`)** | 7/7 objection đã đóng thực chất; 0 blocker/0 major mới |

---

## 2. Trạng thái Reservation (`R-1..R-4`)

| ID | Reservation | Trạng thái | Bằng chứng đóng |
|---|---|---|---|
| **R-1** | Đồng bộ `:19` (`avg(tick_days)`) và `[x]` `:89` (probe `55.401` rows) trong `SUPERVISORY_REVIEW_S5_M05_20261128.md` | **ĐÃ ĐÓNG (B4)** | Đã cập nhật trực tiếp trong `SUPERVISORY_REVIEW_S5_M05_20261128.md` |
| **R-2** | Nới warm-up `median_20` ở `C3` lên `45` ngày lịch (hoặc ≥20 trading rows) | **ĐÃ ĐÓNG (Doc) / Ghi test ở C3** | Đã sửa `PLAN_CVD_PHASE2...md` từ `35` → `45` ngày lịch; test ghim khi mở `C3` |
| **R-3** | Owner chốt `Q-C1..Q-C5`; không mở `C1` trước khi `S1→S2→S3→S5` (+ `S6`) merge vào `dev`; chạy `agent-sync.ps1` + re-verify `file:line` sau rebase (`L-003`) | **MỞ (Gate trước B5)** | Bắt buộc kiểm tra trước khi mở branch `feat/cvd-c1-*` |
| **R-4** | Số liệu staging DB (`14.225.255.47`) trong `ANALYSIS_TV_CVD...md` §3 là do tác giả query read-only trực tiếp trên VPS; auditor B3 không SSH VPS ⇒ trạng thái auditor: `CHƯA XÁC MINH ĐỘC LẬP` | **MINH BẠCH (Ghi nhận)** | Kèm lệnh tái tạo tại `ANALYSIS_TV_CVD...md` §5.2 để kiểm chứng lại bất kỳ lúc nào |

---

## 3. Nội dung Đồng thuận

1. **Kết luận kỹ thuật TV vs `vninvest`:** Không nhập dữ liệu TV (`HOSE_DLY` sai dấu `25,6%` ngày và đảo chiều `4/13` tháng ở khung 1D, lỗ hổng im lặng 4 ngày VHM, lỗi OHLC 31–39% ở CVD Candles); áp dụng các tính năng giá trị (CVD Candles chuẩn OHLC, Anchor Reset, Absorption/Divergence, Coverage metadata) trên nền `IntradayTick` thật của `vninvest`.
2. **Giám sát S5 (`feat/m05-market-cvd`):** S5 tiếp tục hoàn tất rebase + re-audit v3 để merge nền; 4 phát hiện thực địa `SR-01..SR-04` được chốt xử lý tại **Slice C1** (không chặn S5 merge nhưng **cấm bật `enableCVD` công khai** trước khi `C1 + S4` xong).
3. **Lộ trình Phase 2 (`C1 → C2 → C3 → C4`):** Mở tuần tự sau khi nền `S1, S2, S3, S5` (+ `S6`) đã vào `dev`, mỗi slice là 1 claim + 1 branch `feat/<agent>` + 1 PR với fail-before đỏ thật và control dương tính (`L-V04`).

---

## 4. Cổng & Xác nhận Chờ Owner

- **Chạy thật (trước B5 S0):** `check-multi-agent.mjs` (PASS), `check-lessons.mjs` (PASS), Python CSV verification (PASS).
- **`CHƯA CHẠY` (S0 doc-only):** `makemigrations --check`, BE `pytest`, FE `tsc`/`vitest`/`npm run build`, deploy staging.
- **Chờ Owner kiểm duyệt:**
  1. Phê duyệt hoặc điều chỉnh 5 quyết định `Q-C1..Q-C5` trong `PLAN_CVD_PHASE2_TV_PARITY_AND_COVERAGE_20261128.md` §0.
  2. Thứ tự merge nhánh nền (`#586 → #591 → #596 → #600 → S5`) và lệnh mở khóa S4 canary khi sẵn sàng.
