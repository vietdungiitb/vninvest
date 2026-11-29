# RE-AUDIT ĐỘC LẬP VÒNG 2 — C4 (2026-11-29)

- Auditor: cùng subagent độc lập vòng 1 (KHÔNG phải tác giả). Read-only; không sửa code, không chạy vitest/build/docker.
- Worktree `D:\Mujoco Projects\wt\c4-fe-wiring` · branch `feat/c4-fe-wiring` · base `origin/dev @ d5d924591`.
- Commit mới cần audit: `e717a018d fix(c4-fe-wiring): F1 ... F2 ... F3 ...` (1 commit sau `d67d121be`). Đối chiếu: `git show e717a018d`, code thật, `git diff origin/dev...HEAD`.

## Verdict

**AGREE (reservations)** — đã nâng từ `NEED_REVISION` vòng 1. F1/F2/F3 được sửa đúng về mặt chức năng; **không có P0/P1 mới**. Còn 6 reservation (R1–R6, cao nhất P3) chủ yếu là độ khớp nhãn 1W, regression nhỏ ở intraday, và thủ tục B9 (Entry/evidence/gate doc).

## Trả lời F1..F3

| Vòng 1 | Kết quả vòng 2 (bằng chứng) | Kết luận |
|---|---|---|
| **F1 (P1)** — 1W+market render Market CVD dưới nhãn Whale | Hook `useStockDetailPageModel.js:209-212` thêm guard `tf === 'w' \|\| tf === '1w'` → `setMarketCvdDaily(null)` **không fetch**; dependency `activeTimeframe` thêm ở `:226`. Helper `cvdChartData.js:15-17` tính `isWeekly` rồi **skip nhánh market** `:17`; nhánh whale `:31-41` trả `source:'whale_weekly'`, `_cvd_metric:'whale'`. `StockDetailPage.tsx:352-353` giờ trả nhãn Whale cho market; `:354-357` dùng util. Test `cvd-dual-mode.component.test.js:73-82` assert `whale_weekly` + series `whale`. 1D+market vẫn lấy series Market, coverage `0.21` không bị darkMoney ghi đè (`:61-71`). | **ĐÃ SỬA** (xem R1 về nhãn "chưa hỗ trợ 1W"). |
| **F2 (P2)** — util không dùng trong production, hardcode tiếng Việt ở `src/utils` | `cvdTrustBadge.js:5-16` nhận `t`, dùng map key i18n `stockDetail.cvdFullTick/PartialTick/FallbackOnly`, **không còn literal tiếng Việt trong code** (chỉ còn trong comment). `StockDetailPage.tsx:9` import + `:357` gọi `formatCvdTrustBadge(source, _cvd_coverage, t)`. Test `:85-99` truyền translator thật và assert `95%/21%/500M`, `not 100%`. | **ĐÃ SỬA.** |
| **F3 (P2)** — test tên component nhưng không render, thiếu case 1D/1W | Thêm `utils/cvdChartData.js` (helper thuần) + 2 test mới `:60-83` cho 1D override và 1W fallback, assert giá trị thật (`_cvd_coverage === 0.21`, `cvd_series[0].bucket_ts === 'm'/'whale'`). Tổng 5 case, assertions không tautology. | **ĐÃ SỬA ở mức logic** (xem R3: vẫn chưa assert badge render). |

## Findings mới

| ID | Mức | file:line | Thực tế | Tác động | Đề xuất |
|---|---|---|---|---|---|
| R1 | **P3** | `StockDetailPage.tsx:352`; `cvdChartData.js:16`; `VNStockChartPanel.js:555-557`; test `:75` | Điều kiện nhãn "Market CVD chưa hỗ trợ khung 1W" chỉ check `tf === 'w'`. Widget map `'1d'→'D'`, `'1h'→'1H'`, còn lại giữ nguyên ⇒ giá trị thực của khung tuần là **`'1w'`**, và `isDailyOrWeeklyChart` (`:146-149`) cũng nhận `'1w'` chứ không nhận `'w'`. Test lại dùng `"W"` + tự set `isDailyOrWeeklyChart:true` — trạng thái production không tạo ra. | Dữ liệu đã đúng Whale (không còn ngụy trang), badge nói "Whale CVD" là đúng sự thật, **nhưng thiếu câu nhắc §151** ("Market CVD chưa hỗ trợ 1W — đang hiển thị Whale CVD"); nếu `activeTimeframe='w'` trần thì badge báo unsupported nhưng chart rơi vào `source:'intraday'`. | Đổi điều kiện thành `w \|\| 1w`; đổi test dùng `activeTimeframe:'1w'`;` cân nhắc test cả nhãn. |
| R2 | P3 | `StockDetailPage.tsx:167-192`; `cvdChartData.js:13` | Vòng 1 có `if (!isDailyOrWeeklyChart) return orderFlowData;` (early return). Vòng 2 xoá early return đó: với `source:'intraday'` (và cả `whale` khi thiếu `darkMoneyData.cvd_series`) vẫn chạy block enrich `dark_flow*` `:182-189`. | Regression ngoài scope C4: chart intraday giờ nhận thêm field `dark_flow/darkFlowStrength` từ `darkMoneyData`, có thể bật badge "Dark Flow" trên widget nơi trước đây không có. Dữ liệu vẫn thật nên không phải P1. | Thêm `if (resolved.source === 'intraday') return base;` trước block dark-flow, hoặc giữ nguyên hành vi cũ. |
| R3 | P3 | `cvd-dual-mode.component.test.js:60-99` | 5 case đều là pure-function; **không có assert nào trên badge render** (nhãn 1W, "21%"), plan §154-155 vẫn chưa được phủ trực tiếp. | F1 nửa "badge đúng nhãn" chỉ được verify bằng đọc code, không bằng test. | Thêm 1 component test render `StockDetailPage` với mock adapter cho 1D market (badge `21%`) và 1W (badge Whale). |
| R4 | P3 | `c4-gates.md:23,37,39` | File vẫn **untracked**; §2:23 ghi 5/5 nhưng §3:37 vẫn `3/3 OK`; `:39` vẫn "giảm 2 vi phạm" (309−305 = **4**, đã báo vòng 1 F5). | Bằng chứng tự mâu thuẫn, có thể cho rằng gate cũ chạy trên code cũ. | Cập nhật §3 thành 5/5 + "giảm 4", rồi `git add` cả `c4-gates.md`, `C4_REAUDIT.md`, `C4_REAUDIT_R2.md`. |
| R5 | P3 | `docs/CLAIMS.md:2146`; ledger head | Claim `c4-fe-wiring` vẫn `in-progress` (đúng cho tới khi merge); `docs/CODE_CHANGE_AUDIT_LEDGER.md` head vẫn **Entry 709** → next free **710**, chưa hardcode trong branch (đúng). | Chưa có Entry = thủ tục B9 chưa đóng. | Append Entry 710 ngay trước push (đọc lại head vì `dev` có thể tiến thêm), rồi claim `done` sau merge. |
| R6 | P4 | `cvdChartData.js:23`; `cvdTrustBadge.js:12`; `StockDetailPage.tsx:367` | Fallback `_cvd_source:'market_tick_aggregate'` khi BE thiếu `cvd_source` bị util map sang nhãn "Chỉ lệnh lớn ≥500M" (BE thực tế chỉ trả 3 giá trị: `full_tick`/`partial_tick`/`whale_fallback_only` → rủi ro thấp). `full_tick` + coverage `1.0` vẫn render `100%` (F8 vòng 1, chưa có guard). | Nhãn có thể sai trong trường hợp response thiếu field; "100%" là % thật nên không phải fabricated. | Giữ map mặc định trung tính (`market` thay vì fallback-only); ghi rõ doc cho phép 100% khi coverage thật = 1. |

## Cổng đã chạy / CHƯA CHẠY

| Cổng | Trạng thái |
|---|---|
| `git status` / `git log --oneline -10` / `git diff --stat origin/dev...HEAD` / `git show e717a018d` | **Đã chạy.** 10 file tracked đổi, 291 insertions; KHÔNG có `package.json`, `package-lock.json`, `docker-compose*`, `.env*`, migration hay staging write. Chỉ 2 file evidence untracked (v1 + `c4-gates.md`) + file re-audit này sau khi ghi. |
| `node packages/web/scripts/check-multi-agent.mjs` | **Đã chạy — PASS**: `0 lỗi, 0 trùng số migration` (các dòng `!` là claim stale lịch sử). |
| Kiểm tra thủ công `src/utils/cvdTrustBadge.js`, `src/utils/cvdChartData.js` | **Đã đọc:** không có literal tiếng Việt trong code (chỉ comment) → F2 đúng. |
| Vitest 5/5, `pre-push-gate` 36 PASS, tsc/build | **CHƯA CHẠY** vòng 2 (theo lệnh); chỉ đọc `c4-gates.md:23,38`. Không suy diễn là đã xác minh. |
| `check-i18n-hardcoded-scope --all` vòng 2 | **CHƯA CHẠY** vòng 2 (vòng 1 đã chạy: `305/309`); scope cũng không phủ `src/utils`. |
| Deploy staging / E2E 4 CSV TV (Q8) | **CHƯA CHẠY**, ngoài slice. |
| Protocol | **PASS:** claim `2f7e78b72` trước code · branch `feat/c4-fe-wiring` ↔ agent `c4-fe-wiring` · không deny-list/staging file · commit rebase-free (1 commit mới, không rebase cần thiết). |

## Kết luận (B9 readiness + Entry)

- **Code: AGREE.** F1/F2/F3 đóng; không finding P0/P1 mới; có thể merge sau khi xử lý R1–R2 nếu muốn khớp plan §151 tuyệt đối.
- **B9: CHƯA ĐÓNG về thủ tục.** Trước khi đổi claim sang `done`: (1) sửa R4 (doc gate 5/5, "giảm 4") và commit 3 file evidence; (2) append **Entry 710** vào `docs/CODE_CHANGE_AUDIT_LEDGER.md` — head hiện 709, **đọc lại ngay trước push**; (3) chạy lại Vitest + `pre-push-gate` trên code cuối; (4) xử lý R1/R2 nếu chốt là blocker của plan.
- Reservation còn lại sau merge: R3 (component test badge), R5 (claim/Entry), R6 (fallback nhãn + 100%), Q8 E2E staging — đưa ticket riêng, không chặn merge.
