# AUDIT & PHẢN BIỆN ĐỘC LẬP SAU CHỐT PHIÊN — 2026-11-30

> Vai trò: kiểm toán viên thay Owner. **KHÔNG sửa runtime, KHÔNG chạy lệnh ghi/xóa, KHÔNG tự merge.**
> Mọi khẳng định kèm `file:line` đọc từ `origin/dev` tại `8a78c001e` (trừ khi ghi rõ mốc khác).
> Chưa tự kiểm chứng → ghi `CHƯA XÁC MINH`. Không báo PASS cho thứ chưa chạy.

## 0. Tóm tắt 5 findings nghiêm trọng nhất (đọc đầu tiên)

1. **D-3 chưa đóng (P0, ERROR).** Handoff `HANDOFF_2026-11-30_SESSION_CLOSE.md:8` ghi "cvd_analytics gate over_coverage" — **bị bác bỏ**. `views.py:166` tính `over_coverage`, `views.py:232` tính `over_coverages`, rồi **cả hai bị bỏ rơi**; `compute_cvd_analytics()` (`cvd_analytics.py:71-78,99-103`) không có tham số cờ. Fail-closed thật chỉ nằm ở `classify_cvd_source()` (`session_facts_engine.py:393-394`).
2. **Flag `over_coverage_detected` trên API luôn = `False` (P0, ERROR).** `_get_materialized_session_fact_buckets()` (`views.py:237-260`) `.values(...)` đóng ngoặc ở `coverage_ratio` — **không select `over_coverage_detected`**, trong khi `views.py:916,950` đọc `bucket_row.get('over_coverage_detected', False)`. Vì vậy dòng "over_coverage_detected=false" trong handoff `:21` là **false-green**, không phải bằng chứng sạch.
3. **D-5 có SSOT mâu thuẫn (P1).** `D4_D5_VERIFICATION_20261129.md:22` khẳng định "đã giải quyết ... không còn blocker cho backfill"; `Q2_FULL_ROLLOUT_20261129.md:25` (trên chính `origin/dev`) vẫn ghi **"NGUYÊN NHÂN CHƯA XÁC MINH ... Cần điều tra ... trước khi backfill"**. Cơ chế "stale materialization" được khẳng định nhưng **không có bằng chứng timestamp** so sánh materialize vs ingest. Không được dùng D-5 để mở khóa backfill.
4. **Mốc HEAD trong tóm tắt đã lỗi thời (P1).** Tóm tắt ghi `dev @ 809642233 · main @ fe5620be7` (đúng là merge commit của PR #682/#681 — đã kiểm chứng). Nhưng HEAD hiện tại: `origin/dev=8a78c001e`, `origin/main=aaae93c2d`; handoff tự ghi `3ff6d424c/c7ac2ca7b`. **Ba mốc khác nhau** — tracker cần ghi rõ đây là snapshot tại merge commit.
5. **Registry nhiễu (P1).** "Ledger Entry mới nhất: 733" sai theo số: max trên `origin/dev` là **747**, head file lại là Entry **733** (734–747 nằm phía dưới). `docs/CLAIMS.md` có **39** dòng `in-progress`: 12 branch không tồn tại, 26 đã merge, chỉ 1 còn mở. Gate `check-ledger-entry` chỉ chặn trùng số mới, không chặn sai thứ tự.

---

## 1. Phạm vi, nguồn, phương pháp

- **Phạm vi:** đối chiếu tóm tắt chốt phiên 2026-11-29→30 (deploy staging, Q-2, D-1..D-8, audit 10 directive, handoff) với code/evidence thật; ra quyết định chỉ đạo + kế hoạch giám sát.
- **Nguồn đã đọc:** `git log/rev-parse` trên `origin/dev`, `origin/main`; `docs/handoffs/HANDOFF_2026-11-30_SESSION_CLOSE.md`; `docs/AUDIT_INDEPENDENT_20261129.md`; `docs/CODE_CHANGE_AUDIT_LEDGER.md`; `docs/CLAIMS.md`; `docs/evidence/market-data-integrity/{FULL_BE_BASELINE,D4_D5_VERIFICATION,Q2_FULL_ROLLOUT}_20261129.md`; code `market_serving/{views,cvd_analytics,reconciliation,reconciliation_tasks,session_facts_engine}.py`, `signal_intelligence/management/commands/recover_whale_auction_canonical.py`, `market_data/core_urls.py`, `identity_access/permissions.py`, `vninvest_core/settings.py`, `packages/web/src/adapters/chartAdapter.js`.
- **Phương pháp:** git state → CLAIMS/ledger → evidence docs → `git show origin/dev:<path>` đọc code thật → đối chiếu tóm tắt vs code (mục 4) → đánh giá gate theo evidence (mục 6). **Không tự chạy test/gate** (vai trò giám sát, không phải thực thi); số liệu gate được ghi là "theo evidence" và đánh giá ở mục 6.

## 2. Xác nhận tóm tắt session (đối chiếu git thật)

| Khẳng định trong tóm tắt | Kiểm chứng | Kết luận |
|---|---|---|
| Handoff merge vào cả 2 nhánh, PR #681 (main) / #682 (dev) | `git log --all`: `fe5620be7 Merge PR #681`, `809642233 Merge PR #682` | **CONFIRMED** |
| dev @ `809642233`, main @ `fe5620be7` | `git rev-parse origin/dev=8a78c001e`, `origin/main=aaae93c2d`; 2 commit trên vẫn tồn tại trong history | **CONFIRMED tại thời điểm chốt, nhưng lỗi thời hiện tại** |
| Mọi claim của tôi `done`, không còn `in-progress` | Các claim `q2-p0-fixes`, `d4-d5-verify`, `d7-ssot-docs`, `chart-basis-label`, `independent-audit`, `session-close*`, `fullbe-baseline-evidence`, `q2-*-evidence`: đều `done` (`CLAIMS.md:2157,2162,2164-2166,...`) | **CONFIRMED** (39 dòng `in-progress` còn lại thuộc workstream khác, 38 stale) |
| Ledger Entry mới nhất 733 | Regex `^## Entry (\d+)` trên `origin/dev`: count=351, min=384, **max=747**, head=733 | **REFUTED** |
| Q-2: reconciliation `_atc_window` unify <15:00 | `reconciliation.py:13-17` + `reconciliation_tasks.py:33,91` dùng chung helper; **nhưng** `recover_whale_auction_canonical.py:128-133` vẫn định nghĩa riêng `_ATC_START_ICT`/`_ATC_UPPER_ICT` | **CONFIRMED có điều kiện** (cùng ngưỡng, chưa SSOT 1 nơi) |
| Q-2: cvd_analytics gate over_coverage | `views.py:164,232` gán rồi bỏ rơi; `cvd_analytics.py:71-78` không nhận cờ | **REFUTED** |
| Q-2: views `_c1_data_quality` + gate + `_get_materialized` select field | `_c1_data_quality` (`views.py:135-143`) đúng; gate `:951-954` đúng; **select `:237-260` thiếu `over_coverage_detected`** | **REFUTED một phần (2/3)** |
| D-3: migration 0010 + fail-closed classify | `migrations/0010_over_coverage_detected.py:13-17`; `models.py:145`; `session_facts_engine.py:393-394,516-530` | **CONFIRMED** (fail-closed ở classify, không ở analytics) |
| D-8: basis label theo dữ liệu | `chartAdapter.js:69-116` — `:95-103` basis theo `hasAdjMetadata`/`withFactor`; `:105` `price_basis` override; flag chỉ lọc unmapped CafeF `:82` | **CONFIRMED** |
| Beat 15:15 ICT, đề xuất dời 17:30 (Q-4) | `settings.py:670` `crontab(hour=15, minute=15, day_of_week='1-5')`; writer DailyPrice `:784-789` chạy 17:05; đề xuất `HANDOFF...:25,32` | **CONFIRMED** |
| Backfill khóa bởi Owner gate | `HANDOFF...:27,30,35`; `Q2_FULL_ROLLOUT...:30` — là quyết định vận hành trong docs, **không phải flag hard-block trong code** | **CONFIRMED** |
| HTTP `/bars/` với tenant/PAT: chưa E2E | Route `core_urls.py:76`; auth `views.py:356,4566-4568`; tenant-PAT match `permissions.py:39-77`; test `test_ohlcv_bars_native_api.py:20,50-54` chỉ unit | **CONFIRMED** (mới probe helper nội bộ) |
| Full BE 3865/60/234 CHƯA CHẠY lại | `FULL_BE_BASELINE_20261129.md:4,14` — `Ran 3865 tests ... FAILED (failures=60, errors=234, skipped=7)` | **CONFIRMED** |

## 3. Bản đồ trạng thái (ngắn)

| Thành phần | Trạng thái thực | Bằng chứng |
|---|---|---|
| Q-2 predicate ATC | Đúng spec, **chưa SSOT 1 nơi** | `reconciliation.py:13-17` vs `recover...py:128-133` |
| Q-2 over-coverage API | **Sai** — flag luôn False, analytics không gate | `views.py:232-233,237-260,916,950`; `cvd_analytics.py:71-78` |
| D-1/D-6 recovery safety | Theo evidence đã xong (Entry 729); **CHƯA tự chạy lại** | ledger `Entry 729` |
| D-3 classify + migration | Đúng ở engine | `session_facts_engine.py:393-394`; `migrations/0010...:13-17` |
| D-4 I-3 | Query độc lập = 0 row; beat thật **CHƯA CHẠY** | `D4_D5_VERIFICATION...:10-13` |
| D-5 retention claim | Bị bác bỏ; nguyên nhân khẳng định nhưng chưa có bằng chứng timestamp | `D4_D5...:17-22` vs `Q2_FULL...:25` |
| D-7 SSOT docs | Theo evidence đã xong (Entry 726) | ledger `Entry 726` |
| D-8 basis label | Đúng (Entry 732) | `chartAdapter.js:89-105` |
| Full BE | CHƯA ĐẠT | `FULL_BE_BASELINE...:4,14` |

## 4. CONTRADICTIONS (tóm tắt/evidence vs code)

| Tóm tắt / doc | Thực tế | Tác động |
|---|---|---|
| `HANDOFF...:8` "cvd_analytics gate over_coverage" | `views.py:164,232` biến bị bỏ rơi; `cvd_analytics.py:71-78` không có param | **P0** — tưởng đã chặn nhưng không chặn |
| `HANDOFF...:21` "over_coverage_detected=false" | `views.py:237-260` không select cờ ⇒ `:916/:950` luôn False | **P0** — false-green, không chứng minh sạch |
| `D4_D5...:22` "không còn blocker cho backfill" | `Q2_FULL...:25` "CHƯA XÁC MINH ... điều tra trước khi backfill" | **P1** — SSOT mâu thuẫn, backfill có thể mở nhầm |
| `AUDIT_INDEPENDENT...:59` trích "retention 7 ngày" như finding cần phản biện | `:120` đã đổi thành "ĐÃ GIẢI QUYẾT" cùng file | Tài liệu tự mâu thuẫn trong 1 file |
| "Entry mới nhất 733" | max=747, head=733 | Traceability gãy; gate không bắt |
| `HANDOFF...:8` "_atc_window unify" | recovery command vẫn định nghĩa riêng | Ngưỡng đúng nhưng chưa DRY; dễ drift |

## 5. Findings

| ID | Loại/Mức | file:line | Thực tế | Tác động | Đề xuất fix |
|---|---|---|---|---|---|
| **RA-F1** | ERROR **P0** | `views.py:164,232-233`; `cvd_analytics.py:71-78,99-103` | Cờ tính rồi bỏ; caller dựng rows mới chỉ gồm `bucket_ts/delta/cvd_source/coverage_ratio` (`:919-923`) | `analytics_status` vẫn `active` dù over-coverage | Thêm paramflag vào `compute_cvd_analytics`; truyền flag từ rows; fail-closed `over_coverage_blocked`; regression test injecting flag |
| **RA-F2** | ERROR **P0** | `views.py:237-260,916,950` | `.values()` thiếu cột; payload đọc default | API báo `false` mọi ngày ⇒ probe vô nghĩa | Thêm `'over_coverage_detected'` vào `.values()`; test assert payload=True trên ngày có `raw_ratio>1.05` |
| **RA-F3** | GAP **P1** | `D4_D5...:22` vs `Q2_FULL...:25` | Kết luận trái ngược; không có query chứng minh materialize sau ingest | Backfill có thể mở khi nguyên nhân chưa rõ | Thống nhất 1 SSOT: kèm SQL timestamp hoặc hạ cấp về "chưa xác minh" |
| **RA-F4** | RISK **P1** | tóm tắt vs `git rev-parse` | 3 mốc HEAD khác nhau | Coordinator đọc nhầm HEAD hiện tại | Ghi "snapshot @ merge commit" vào tracker; cập nhật `MASTER_TRACKING` (hiện vẫn `dev @ 91bad0440`, 2026-10-22) |
| **RA-F5** | GAP **P1** | `reconciliation.py:13-17` vs `recover...py:128-133` | 2 định nghĩa cửa sổ ATC | Drift ngưỡng ở lần sửa sau | Recovery command `import _atc_window`; test boundary chung |
| **RA-F6** | GAP **P1** | `CODE_CHANGE_AUDIT_LEDGER.md` head vs max; `CLAIMS.md` | max=747/head=733; 39 in-progress (12 mất branch, 26 đã merge, 1 live) | Gate/preflight nhiễu; traceability sai | Coordinator prepend Entry mới (lấy số từ `--next-entry`, không đoán); supersede 38 dòng stale **1 từ**, không xóa |
| **RA-F7** | GAP **P2** | `D4_D5...:15-17` | Mojibake `â€`, mất dấu tiếng Việt (file trộn encoding) | File làm SSOT nhưng không đạt chuẩn encoding | Normalize UTF-8; chạy gate quét U+FFFD/normalize-eol |
| **RA-F8** | GAP **P2** | `core_urls.py:76`; `views.py:356,4566-4568`; `permissions.py:39-77` | Route/tenant/PAT đúng nhưng chỉ probe helper | Contract `/bars/` chưa đóng E2E | E2E staging: 401 unauth, 403 cross-tenant, scope `market:read`, field basis/flag |
| **RA-F9** | RISK **P2** | `settings.py:670` vs `:784-789` | Reconcile 15:15 chạy **trước** writer 17:05 ⇒ I-2 luôn skip | Invariant I-2 vô hiệu | Q-4: dời 17:30, PR riêng, fail-before test cron, chạy 1 chu kỳ thật |
| **RA-F10** | GAP **P2** | `FULL_BE_BASELINE...:9`; `AUDIT...:60` | Attribution "phần lớn do env" chỉ 1 dòng tail | 234 error chưa được giải thích | Phân loại lỗi bằng lệnh tái tạo; giữ `CHƯA XÁC MINH` cho tới khi có |

## 6. Quality gates audit (không tự chạy)

| Gate | Theo evidence | Đánh giá |
|---|---|---|
| `pre-push-gate` 36 PASS mỗi PR | `HANDOFF...:18` | Chấp nhận theo evidence; **CHƯA tự chạy lại** |
| `tsc --noEmit` / `build` exit 0 | `HANDOFF...:19` | Chấp nhận theo evidence |
| BE subset staging 19/19 | `HANDOFF...:20` | Chấp nhận; **không thay** full suite |
| Full BE 3865 | `FULL_BE_BASELINE...:4` = 60 fail/234 err | **CHƯA ĐẠT** — giữ nguyên |
| `over_coverage_detected=false` | `HANDOFF...:21` | **KHÔNG CHẤP NHẬN** làm gate (RA-F2) |
| I-3 = 0 row | `D4_D5...:10` (query có lưu) | Chấp nhận cho I-3; **không** suy ra beat reconciliation đã chạy |
| `check-ledger-entry` | Theo các entry cũ: chặn trùng số mới | Không bắt sai thứ tự (RA-F6) |
| Gate trên `main` | Không tự chạy | `CHƯA CHẠY` |

## 7. QUYẾT ĐỊNH CHỈ ĐẠO ĐỘI CODE (có hiệu lực ngay)

> Nguyên tắc: tôi **không sửa runtime**. Mọi thay đổi đi claim + fail-before + PR riêng (D-10 của audit 2026-11-29 vẫn còn hiệu lực). Mỗi quyết định có **tiêu chí đóng** để giám sát.

| # | Quyết định | Mức | Tiêu chí đóng (bắt buộc có bằng chứng) |
|---|---|---|---|
| **RA-1** | **GIỮ KHÓA backfill IntradayTick.** Không chạy canary/full cho tới khi RA-2 + RA-3 xong. D-5 không được dùng làm lý do mở khóa. | P0 | Owner waiver bằng văn bản + đủ gate RA-2/RA-3 |
| **RA-2** | **Sửa D-3 đến nơi.** (a) thêm `over_coverage_detected` vào `.values()` tại `views.py:237-260`; (b) truyền cờ qua rows vào `compute_cvd_analytics` (`views.py:919-923`, `cvd_analytics.py:71-78`); (c) fail-closed `analytics_status='over_coverage_blocked'`; (d) regression test **đỏ trước** với flag injected; (e) re-audit độc lập trước merge. | P0 | Test đỏ→xanh + query staging trên **ngày có raw_ratio>1.05** trả `true` + `analytics_status` bị chặn |
| **RA-3** | **Rút lại probe `over_coverage_detected=false`** trong handoff `:21` như bằng chứng sạch. Chạy lại sau RA-2, và phải chọn ngày/mã có over-coverage thật để chứng minh gate bật. | P0 | Evidence mới có SQL + ngày/mã + giá trị `true` (probe âm tính) |
| **RA-4** | **Thống nhất D-5 SSOT.** Chọn 1: (a) cập nhật `Q2_FULL_ROLLOUT...:25` thành "đã xác minh — stale materialization" kèm SQL so sánh `computed_at` vs tick `timestamp`; hoặc (b) hạ `D4_D5...:22` + `AUDIT...:120` về "chưa xác minh". **Không được giữ cả hai chiều.** | P1 | 1 file SSOT duy nhất + cite chéo từ 2 file kia |
| **RA-5** | **Định nghĩa lại gate redeploy.** Không dùng "full BE xanh 3865" như điều kiện nhị phân (baseline đã 60 fail/234 err). Gate thay thế: set `CORE_AD_SIGNING_SECRET` → chạy full suite trên DB tạm → phân loại fail/err bằng lệnh tái tạo → **regression mới = 0** ⇒ cho redeploy; pre-existing chỉ được miễn bằng waiver Owner có danh sách. Nếu Owner vẫn giữ điều kiện full-green, ghi rõ "không redeploy" — không báo PASS giả. | P0 | Waiver hoặc full-suite log + lệnh tái tạo phân loại |
| **RA-6** | **Q-4 trong 1 PR riêng:** dời beat `15:15` → `17:30` ICT (sau writer 17:05), fail-before test assert `crontab(hour=17,minute=30)`, deploy staging + chạy **1 chu kỳ thật**, log phải cho thấy I-2 được evaluate (không phải skip). | P1 | Log beat thật + evidence doc + ledger Entry mới |
| **RA-7** | **HTTP E2E `/bars/`:** test staging với tenant + PAT thật: 401 unauth, 403 cross-tenant, scope `market:read`, kiểm tra `price_basis` + `over_coverage_detected`. Không được đóng contract bằng probe helper. | P1 | E2E log + assert file:line |
| **RA-8** | **True SSOT cửa sổ ATC:** recovery command import `_atc_window` từ `reconciliation.py`; test boundary chung `14:59:59.x` / `15:00:00`. | P1 | 1 định nghĩa + test chung xanh |
| **RA-9** | **Vệ sinh registry (coordinator):**Entry ledger mới lấy số từ `node packages/web/scripts/check-ledger-entry.mjs --next-entry` (max hiện 747, **không tự đoán 748**), prepend ở đầu; supersede 38 claim stale **đổi 1 từ**, không xóa dòng; giữ nguyên 1 claim live `docs/allsymbols-close-claims`. Cập nhật tracker khỏi mốc `91bad0440`. | P1 | Gate `check-ledger-entry` 0 + `check-multi-agent` 0 + diff chỉ đổi 1 từ/dòng |
| **RA-10** | **Normalize encoding** `D4_D5_VERIFICATION_20261129.md:15-17` (mojibake) trước khi dùng làm SSOT; chạy gate quét U+FFFD. | P2 | Gate encoding 0 + diff numstat khớp |

**Ưu tiên thực thi:** RA-2 → RA-3 → RA-4 (cùng nhóm D-3/D-5, block backfill) ‖ RA-5 (block redeploy) → RA-6/7/8 → RA-9/10.

## 8. KẾ HOẠCH GIÁM SÁT (không tự code)

| Checkpoint | Hành động giám sát của tôi | Bằng chứng bắt buộc từ đội code | Tiêu chí tôi chốt |
|---|---|---|---|
| Sau mỗi PR merge | `git show origin/dev:<file>` + grep đối chiếu từng `file:line` ở mục 5 | PR number + diff + gate log | `AGREE` / `NEED_REVISION` kèm file:line; **không tin tự báo PASS** |
| RA-2 | Đọc lại `views.py:237-260,919-923,916` + `cvd_analytics.py:71-103` | Fail-before log (đỏ) + test sau (xanh) + probe ngày over-coverage | Flag truyền được & gate bật thật |
| RA-3 | Đọc evidence mới, so sánh với handoff `:21` | SQL + ngày/mã + giá trị `true` | Probe âm tính có thật |
| RA-4 | So sánh 3 file, đếm chiều kết luận | SQL timestamp | Chỉ còn 1 chiều |
| RA-5 | Đọc log full suite + waiver | Lệnh tái tạo + danh sách phân loại | Regression mới = 0 hoặc có waiver |
| RA-6 | Đọc `settings.py:670` + log beat | Log 1 chu kỳ thật | I-2 evaluated |
| RA-7 | Đọc test E2E | Log staging | 401/403/scope/basis/flag assert |
| RA-9 | `git show origin/dev:docs/CLAIMS.md` + regex in-progress; ledger max/head | Gate output | 38 stale → supersede, max/head khớp |
| Backfill | Chỉ sau khi **RA-1** được mở bằng waiver Owner | Snapshot IntradayTick riêng, cấm `--chain`, quota approved, canary VIC/FPT/VNM | Mới xem xét |

> **Không chạy được ⇒ ghi `CHƯA CHẠY`.** Tôi không suy ra "chắc là được" và không báo PASS thay cho đội code.

## 9. Câu hỏi cần Owner chốt

1. Chấp nhận RA-5 (gate redeploy theo regression=0 + waiver) hay giữ điều kiện "full BE xanh" và **không redeploy** cho tới khi dọn xong 60/234?
2. RA-4 chọn chiều (a) hay (b) cho D-5?
3. Ai là Owner waiver cho backfill canary VIC/FPT/VNM, và quota DNSE đã duyệt chưa?
4. Có duyệt PR riêng Q-4 (17:30) trước các việc khác không?

## 10. Đánh giá tổng thể

**Implementable có điều kiện — KHÔNG nên coi phiên là "code-complete trọn vẹn".** Các thay đổi key/format (drop-close-key, D-8, predicate ATC, migration 0010, classify engine) đúng và có bằng chứng. Nhưng **D-3 trên đường API chưa hoạt động** (RA-F1/F2), **D-5 chưa SSOT** (RA-F3), và **full BE + beat thật + E2E auth vẫn CHƯA CHẠY**. Không redeploy, không backfill cho tới khi RA-2/RA-3/RA-4/RA-5 xong và được re-audit.

---

*Người lập: kiểm toán viên độc lập thay Owner · ngày 2026-11-30 · mốc code `origin/dev @ 8a78c001e` · không sửa runtime, không chạy gate ghi.*
