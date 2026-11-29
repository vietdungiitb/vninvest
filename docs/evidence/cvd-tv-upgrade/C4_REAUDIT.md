# RE-AUDIT ĐỘC LẬP — C4 / FE Dual-Mode CVD (2026-11-29)

- Auditor: subagent kiểm toán độc lập (KHÔNG phải tác giả slice). Chế độ read-only; không sửa code, không chạy vitest/build/docker.
- Worktree: `D:\Mujoco Projects\wt\c4-fe-wiring` · branch `feat/c4-fe-wiring` · base `origin/dev @ d5d924591` · HEAD `d67d121be`.
- Phạm vi: plan §C4 (`docs/PLAN_CVD_PHASE2_TV_PARITY_AND_COVERAGE_20261128.md:134-156`), `docs/evidence/cvd-tv-upgrade/c4-gates.md`, `git diff origin/dev...HEAD`, code thật.

## Verdict

**NEED_REVISION (3 mục bắt buộc: F1, F2, F3)** — kèm 5 reservation (F4–F8).

Lý do: 2/6 ý đồ thiết kế của §C4 không đạt (quan trọng nhất là **nhánh 1W vi phạm Rule 15**: render Market CVD nhưng gắn nhãn "đang hiển thị Whale CVD"), và bộ test được gọi là component test nhưng **không render component nào**, test vào một util **không được production gọi**. Các phần còn lại (default `enableCVD=false`, default `whale`, 1D không bị `darkMoneyData` ghi đè, 13 field map, URL trailing slash, i18n vi/en) là đúng.

## Kiểm chứng §134-156

| Plan | Thực tế (file:line) | Kết luận |
|---|---|---|
| §145 `market.js:288` forward `metric`/`anchor`/`period` | `market.js:288-297` dùng `Object.entries(params)` generic → forward mọi param; slash giữ ở `:297`. **Nhưng file này có 0 diff** so với base — forward đã có sẵn từ trước slice. | **Đúng về chức năng, sai về tường thuật** (F5). |
| §146 forward 13 field | `VNInvestSignalAdapter.js:72-95`: đủ `delta`, `buy_shares`, `sell_shares`, `cvd_open/high/low/close`, `cvd_ohlc_exact`, `cvd_source`, `coverage_ratio`, `trade_count`, `absorption_signal`, `divergence_signal`; null dùng `??` / `== null ? null : Number()`. | **PASS.** |
| §148 default `cvdMetric='whale'`, `cvdAnchor='none'` | `useStockDetailPageModel.js:81-84`. `enableCVD = false` vẫn nguyên ở `VNStockChartPanel.js:52` (không nằm trong diff). | **PASS — Q-C4 giữ nguyên.** |
| §149 intraday `5m..4h` truyền `window, metric, anchor` | Fetch cũ `useStockDetailPageModel.js:130` vẫn `{ window: DEFAULT_ORDER_FLOW_WINDOW }`; fetch mới `:208-224` hardcode `window:'1D'`. Dropdown metric/anchor **vô tác dụng** ở intraday. | **FAIL một phần** (F4). |
| §150 1D + market: fetch `window=1D&period&metric&anchor`, không để `darkMoneyData` ghi đè | `useStockDetailPageModel.js:208-224`; `StockDetailPage.tsx:172-178` lấy `marketCvdDaily.cvd_series` và return sớm trước nhánh dark-money `:179-182`. | **PASS.** |
| §151 1W + market: giữ `darkMoneyData` (Whale CVD) + nhãn trung thực | `useStockDetailPageModel.js:208-224` **không có guard timeframe** → vẫn fetch 1D Market; `StockDetailPage.tsx:172-178` **không có guard timeframe** → render Market series; `:357-358` lại trả nhãn `cvdWeeklyUnsupported` = "đang hiển thị Whale CVD". | **FAIL** (F1, P1). |
| §152 Trust badge `%` thật, không "Verified 100%" giả | `StockDetailPage.tsx:361-369` tính `pct` từ `_cvd_coverage` thật, dùng `t(...)`, không có chuỗi "Verified 100%". | **PASS cho UI label.** Util `cvdTrustBadge.js` thì có vấn đề (F2, F8). |
| §154-156 Test Vitest (1)(2)(3) | `cvd-dual-mode.component.test.js:7-42` so sánh field thật; `:44-56` so URL thật; `:59-65` so badge thật. Nhưng **không có render React**, không có case 1D override / 1W label như plan. | **PASS một phần** (F3). |

## Chống xanh giả

- **Gate tự chạy lại (read-only):** `check-multi-agent` → `0 lỗi, 0 trùng số migration — PASS` (các dòng `!` là claim stale lịch sử, không phải lỗi). `check-i18n-hardcoded-scope --all` → `PASS ... 305 / baseline 309` (không dùng `--write-baseline`, không ghi file).
- **Không tự chạy được / không chạy theo lệnh:** Vitest 3/3, `pre-push-gate` 36 PASS, tsc/build, staging — chỉ đọc `c4-gates.md:23,29-30`; ghi **CHƯA CHẠY**, không suy diễn.
- **Xanh nhưng không phủ:**
  1. Test badge (`:59-65`) gọi `formatCvdTrustBadge`, nhưng production badge ở `StockDetailPage.tsx:359-370` **không gọi util đó** → test xanh không chứng minh UI đúng (F2).
  2. File tên `*.component.test.js` nhưng 0 lần `render`/`mount` → renaming `cd16ace37` chỉ để Vitest discovery, không nâng độ phủ (F3).
  3. Gate i18n `--all` chỉ quét `src/pages` + `src/components` (`check-i18n-hardcoded-scope.mjs:95`) và chỉ đếm chuỗi **tiếng Việt** → util mới `src/utils/cvdTrustBadge.js:7-9` (3 chuỗi Việt hardcode) lọt khỏi gate; label option tiếng Anh ở `VNStockChartPanel.js:707,712-713,718` cũng lọt. Số 305 giảm là thật cho scope đó, nhưng **không phản ánh toàn bộ slice**.
  4. `c4-gates.md:31` ghi "giảm 2 vi phạm" trong khi 309−305 = **4**.
  5. `c4-gates.md` đang **untracked** (`??`); nếu không `git add`, bằng chứng mất khi merge.
- **Fail-before ImportError — chấp nhận được nhưng yếu:** tại commit `d1383992d`, `cvdTrustBadge.js` chưa tồn tại (`git ls-tree` trả rỗng) nên suite đỏ đúng; tuy nhiên assertion URL adapter (test `:44-56`) **sẽ vẫn xanh ở base** vì `market.js:288-297` đã forward generic param từ trước → 1/3 tín hiệu đỏ là tautology đối với thay đổi của slice này. Không có bằng chứng inject lỗi thật cho gate.

## Findings (ID | mức | file:line | thực tế | tác động | đề xuất)

| ID | Mức | file:line | Thực tế | Tác động | Đề xuất |
|---|---|---|---|---|---|
| F1 | **P1** | `useStockDetailPageModel.js:208-224`; `StockDetailPage.tsx:146-149,172-178,357-358` | 1W + `metric='market'`: fetch 1D Market CVD, chart dùng `marketCvdDaily.cvd_series`, badge vẫn nói "Market CVD chưa hỗ trợ 1W — đang hiển thị Whale CVD" | Vi phạm plan §151 (`PLAN_...:151`) và Rule 15 (trộn/ngụy trang nguồn dữ liệu); người dùng đọc nhãn sai về dữ liệu đang thấy. Đây là tiêu chí Q-C4 bị hỏng. | Guard fetch + nhánh chart theo `activeTimeframe`: ở `1W` bỏ qua `marketCvdDaily`, ép dùng `darkMoneyData`; đồng thời reset/lock `cvdMetric` về `whale` khi vào 1W. Thêm test render cho case này. |
| F2 | **P2** | `utils/cvdTrustBadge.js:5-16`; `cvd-dual-mode.component.test.js:4,59-65`; `StockDetailPage.tsx:359-370` | `formatCvdTrustBadge`/`cvdTrustLevel` chỉ được test import, **không ai ở production gọi**; production tự dựng chuỗi bằng `t()`; util lại hardcode 3 chuỗi tiếng Việt nằm ngoài scope gate i18n | "Badge test 3/3" không chứng minh badge thật; nếu sau này dùng util thì locale/en bị hỏng và gate không bắt. | Hoặc xoá util + test, hoặc dùng util trong `StockDetailPage` với đối tượng `t` truyền vào (không hardcode VI); test trên DOM render thay vì test hàm thuần. |
| F3 | **P2** | `cvd-dual-mode.component.test.js:1-66` (toàn file) | Zero JSX/render; plan §154 (`1D market không bị darkMoney ghi đè`, render `21%`, không `Verified 100%`) và §155 (1W render nhãn) **không có test nào** | Component test chỉ là tên; regression đúng vào F1 đã lọt qua 3/3 xanh. | Viết 2 component test thật (mock adapter + render `StockDetailPage`/`VNStockChartPanel`) cho 1D market và 1W market. |
| F4 | P3 | `useStockDetailPageModel.js:130,208-224` | Fetch intraday không truyền `metric`/`anchor`; fetch C4 luôn `window:'1D'` | §149 chưa đóng; dropdown metric/anchor vô hiệu trên `5m..4h`. | Map `activeTimeframe` → window và truyền `metric`/`anchor` cho cả nhánh intraday. |
| F5 | P3 | `c4-gates.md:10,31`; `CLAIMS.md:2146`; `market.js:288-297` | Claim/gate ghi `market.js` là file thay đổi nhưng `git diff` = 0; "giảm 2" sai số (4) | Bằng chứng sai lệch, audit sau này tốn công tra lại. | Sửa claim/gate thành "forward đã có sẵn ở base, C4 chỉ tiêu thụ"; sửa 2→4. |
| F6 | P3 | `VNStockChartPanel.js:707,712-713,718`; i18n `vi/en/stockDetail.js:66` | Key `cvdMarket` thêm vào cả 2 locale nhưng **không ai dùng**; option label + `aria-label` là tiếng Anh hardcode | i18n chưa parity đúng quy ước `LangContext`; gate không thấy vì chỉ quét VI trong pages/components. | Dùng `t('stockDetail.cvdWhale')` / `t('stockDetail.cvdMarket')`; thêm key aria nếu cần. |
| F7 | P3 | `git status` → `?? docs/evidence/cvd-tv-upgrade/c4-gates.md` | File bằng chứng chưa được commit | Mất evidence sau merge. | `git add` cả `c4-gates.md` và file re-audit này trước push. |
| F8 | P4 | `utils/cvdTrustBadge.js:7`; `StockDetailPage.tsx:367` | `full_tick` + `coverage_ratio=1` → vẫn render `100%`; test chỉ chặn `100%` cho `partial_tick 0.21` | Rủi ro diễn giải Q-C4 "never 100%"; hiện tại là % thật nên không phải fabricated, nhưng không có guard/chú thích rõ. | Ghi rõ trong doc: 100% chỉ được phép khi coverage thật = 1; hoặc clamp hiển thị + test trường hợp đó. |

## Cổng đã chạy / CHƯA CHẠY

| Cổng | Trạng thái |
|---|---|
| `git status` / `git log` / `git diff --stat origin/dev...HEAD` | **Đã chạy.** Chỉ 1 file untracked (`c4-gates.md`); 9 file tracked đổi; KHÔNG có `package.json`, `package-lock.json`, `docker-compose*`, `.env*`, migration, hay file staging nào. |
| `node packages/web/scripts/check-multi-agent.mjs` | **Đã chạy — PASS** (`0 lỗi, 0 trùng số migration`). |
| `node packages/web/scripts/check-i18n-hardcoded-scope.mjs --all` | **Đã chạy — PASS** (`305 / 309`), nhưng scope không bao phủ `src/utils` (xem F6). |
| `npx vitest run .../cvd-dual-mode.component.test.js` (3/3) | **CHƯA CHẠY** (theo lệnh read-only); chỉ đọc `c4-gates.md:23,29`. |
| `scripts/pre-push-gate.mjs` (36 PASS), tsc, build | **CHƯA CHẠY**; chỉ đọc `c4-gates.md:30`. |
| Deploy staging / E2E browser trên 4 CSV TV | **CHƯA CHẠY** (Q8, ngoài slice). |

## Kết luận (B9 readiness + Entry)

**B9: CHƯA SẴN SÀNG.** Điều kiện để chuyển sang `done`:

1. **Bắt buộc:** sửa F1 (guard 1W ở hook + chart + nhãn), F2 (util hoặc test phải chạm production), F3 (component test thật cho 1D/1W).
2. Chạy lại Vitest + `pre-push-gate` **sau khi sửa** — gate cũ chạy trên code có F1 nên không đại diện code cuối.
3. Kiểm tra protocol (đã PASS ở hiện trạng): claim `2f7e78b72` **trước** code `d1383992d` ✅ · branch `feat/c4-fe-wiring` ↔ agent `c4-fe-wiring` ✅ · không file deny-list / staging ✅ · claim vẫn `in-progress` ✅.
4. **Entry:** ledger hiện head là `## Entry 709` (C3). Tác giả phải append **Entry 710** khi merge — claim đã ghi "Entry sau rebase" (không hardcode số) là đúng; **phải đọc lại head ngay trước push** vì `dev` có thể tiến thêm. Không tự đặt số nóc khác.
5. Commit `docs/evidence/cvd-tv-upgrade/c4-gates.md` + file re-audit này; đổi claim `c4-fe-wiring` → `done` chỉ sau PR merge.

Sau khi đủ 1–5, slice C4 đạt mức **AGREE** với các reservation F4–F8 (có thể đưa vào ticket riêng, không chặn merge).
