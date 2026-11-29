# AUDIT & PHẢN BIỆN ĐỘC LẬP — Master Plan + Q2 + Drop-close-key (2026-11-29)

**5 findings nghiêm trọng nhất (đọc đầu tiên):** (1) lệnh recovery xóa `UnifiedAlert` cha ⇒ CASCADE `UserAlertDelivery`, nhưng snapshot Q2 chỉ có 4 bảng — **4.846 alert + lịch sử delivery của user không có rollback** (`signal_intelligence/models.py:276`); (2) `--chain` xóa **toàn bộ tick cả ngày**, nằm ngoài `transaction.atomic()` và không snapshot `IntradayTick` — cực nguy hiểm ngay trước ticket backfill (`recover_whale_auction_canonical.py:76-91`); (3) cảnh báo `raw_ratio > 1.05` chỉ log rồi `min(...,1.0)` → sau backfill có thể báo `full_tick`/`verified` **giả** (`session_facts_engine.py:512-514,383-387`); (4) flag `PRICE_ADJUSTED_DISPLAY` mặc định `false` nhưng nến vẫn lấy `adj_close` + scale O/H/L, gắn nhãn `raw` → trộn basis user-visible, **pre-existing, không phải lỗi PR #650** (`chartAdapter.js:46-62`, `pricing.py:36-37`); (5) `AGENTS.md` trỏ widget npm `^1.2.5` + file `.d.ts` không tồn tại, thực tế là tarball local `0.4.7-ent` (`AGENTS.md:157,159,178` vs `packages/web/package.json:107`) — mọi audit đi theo hướng dẫn cũ sẽ bỏ sót ranh giới thật.

---

## 0. Nguyên tắc bắt buộc

Mọi khẳng định kèm `file:line` thật. Không chạy lệnh ghi/xóa. Chưa tự verify → ghi rõ `CHƯA XÁC MINH`. Audit này **không** chạy lại test/gate (chỉ đọc + đối chiếu); các số chạy thật trước đó được ghi là "theo evidence" và được đánh giá ở mục E.

## 1. Nguồn đã đọc

`AGENTS.md` · `docs/CODE_CHANGE_AUDIT_LEDGER.md` (Entry 691–724) · `docs/CLAIMS.md` · `docs/PLAN_MARKET_DATA_INTEGRITY_1127.md` · `docs/evidence/market-data-integrity/{s4-gates,CONSENSUS_1127,STAGING_POST_DEPLOY_VERIFY_20261129,Q2_CANARY_RECOVERY_20261129,Q2_FULL_ROLLOUT_20261129,FULL_BE_BASELINE_20261129}.md` · `docs/evidence/ssot-implementation/{PLAN,VERIFY}_DROP_CLOSE_KEY_20261129.md` · 2 báo cáo audit độc lập song song (subagent, read-only) — sau đó **tự kiểm chứng** các finding được nâng lên quyết định.

## 2. Phạm vi

- **A.** Chiến dịch Q2 recovery ATC/staging + materialize 46 ngày (S0–S6/C1–C4 nói chung đã bàn giao ở Entry 691–717; không mở lại khi không có bằng chứng mới).
- **B.** Slice drop-close-key (PR #650) + ranh giới BE ↔ `chartAdapter` ↔ widget.
- **C.** Cross-package: web widget/adapter, core payload, ledger/claims/quality gates.
- **D.** Quality gates: chỉ đối chiếu evidence, không tự chạy.

## 3. Phương pháp

B1 đọc docs/plans → B2 read code thật ở worktree `dev` → B3 grep toàn repo (`.js/.ts/.tsx/.py/.css/.json/.d.ts/i18n/test`) → B4 trace 2 use-case → B5 đối chiếu plan/AGENTS.md vs code (mục C) → B6 đánh giá gate theo evidence + đánh dấu `CHƯA XÁC MINH`.

## 4. Đầu ra

### A. Bản đồ file chính

| File | Dòng | Trách nhiệm |
|---|---|---|
| `signal_intelligence/management/commands/recover_whale_auction_canonical.py` | 99 | Predicate xóa ATC + `--chain` |
| `signal_intelligence/models.py` | 284 | `UnifiedAlert`, `UserAlertDelivery` (`:266-276`) |
| `market_data/session_phase.py` | 90 | SSOT pha phiên: ATC `14:30:01–14:59:59` (`:59-62`) |
| `market_serving/session_facts_engine.py` | 529 | `compute_coverage_ratio` clamp (`:383-387`), warning raw_ratio (`:512-514`) |
| `market_data/stock_mgmt_native_views.py` | 5235 | `_serialize_price_point` (`:1000-1020`), `_aggregate_daily_rows` (`:1023-1090`) |
| `packages/web/src/adapters/chartAdapter.js` | 336 | payload → engine bar (`mapToBar:42-67`, `parseBars:69-119`) |
| `packages/web/src/adapters/__tests__/chartAdapter.adjusted.component.test.ts` | 143 | 9 test khóa contract; poison test `:117-128` |
| `packages/web/package.json` | 158 | widget/engine là tarball local (`:73-75,107`) |
| `packages/web/src/components/VNStockChartPanel.js` | 730 | `mappedWhaleOrders:373-390` — **không** phải payload giá |
| `docs/CODE_CHANGE_AUDIT_LEDGER.md` | — | Entry 691–724; Entry 720 dính bullet 721 (`:27`) |
| `docs/CLAIMS.md` | 2153+ | Trạng thái claim; trùng agent + sai số Entry |

### B. Luồng dữ liệu đã trace

**Use-case 1 — ATC bị ép sell → recovery → CVD API:**
tick DNSE/live `UNKNOWN→sell` trước `6e50418a9` → `WhaleAlertCanonical` (`source_ref='whale_tick:'`, `side='sell'`, `executed_at` ATC) → `backfill_session_facts_buckets` đọc lại → skew 14h 93–95% → lệnh `--execute` lọc `session_date<cutoff` + giờ ICT + `source_ref` (`recover:47-61,94-99`) → xóa canonical **và UnifiedAlert cha** (`:70-75`) → `materialize_session_facts` → `compute_coverage_ratio` clamp 1.0 → API `metric=market`. Điểm yếu nằm ở khâu xóa cha và khâu clamp, không phải predicate giờ (predicate khớp `PLAN:118` + `session_phase.py:59-62`).

**Use-case 2 — DailyPrice → payload → widget:**
`DailyPrice.adj_close` (SSOT, không fallback `raw_close`) → `_serialize_price_point`/`_aggregate_daily_rows` trả key `adj_close` (không còn `close`) → `chartAdapter.mapToBar` đọc `p.adj_close`, suy `factor` từ `adj_factor`/`raw_close`, scale O/H/L → `OHLCVBar` (`close` bắt buộc) do **chính tarball** định nghĩa (`engine-core/dist/index.d.ts:767-772`) → widget. Không có consumer payload giá nào còn đọc `close`; `VNStockChartPanel.js:377` là whale signal (`StockDetailPage.tsx:153-167`), non-goal.

### C. CONTRADICTIONS

| Plan/doc/code | Thực tế | Tác động |
|---|---|---|
| `AGENTS.md:157` npm `vninvestcharts-widget ^1.2.5` | `packages/web/package.json:107` `file:vendor/vninvestcharts-widget-0.4.7-ent.tgz`; engine local `:73-75` | Tên/nguồn/phiên bản đều sai ⇒ audit trail không tái tạo được |
| `AGENTS.md:159,178,220` `src/types/vninvestcharts-widget.d.ts` 44 dòng | **KHÔNG TỒN TẠI**; types do package self-typed `dist/dts/public-api.d.ts` | Hướng dẫn audit trỏ file ma; tsc vẫn xanh nên lỗi không lộ |
| `docs/evidence/market-data-integrity/Q2_FULL_ROLLOUT_20261129.md:16` "I-3 = 0" | Evidence **không lưu câu SQL**; nếu query dùng predicate xóa → tự quy chiếu | Chưa có kiểm chứng độc lập dù spec có sẵn (`PLAN:118`, `session_phase.py:59-62`) |
| `Q2_FULL_ROLLOUT_20261129.md:25` "34 ngày fallback do retention 7 ngày" | Config 7 ngày có thật (`admin_ops/views.py:107-108`), nhưng **không tìm thấy job purge `IntradayTick`** | Nguyên nhân là suy luận; có thể che data gap |
| `FULL_BE_BASELINE_20261129.md:9` "phần lớn errors do env" | `DJANGO_DEBUG=1` probe có hiệu lực (`settings.py:67`, `env_validation.py:109-111`) ⇒ chỉ có 1 dòng tail làm bằng chứng | Attribution `CHƯA XÁC MINH`, không được coi là đã giải thích 234 error |
| `docs/CLAIMS.md:2153` `drop-close-key` ghi "Entry 720" | Ledger Entry 720 = Q2 canary; drop-close-key là Entry 721 (`CODE_CHANGE_AUDIT_LEDGER.md:22`) | Traceability gãy |
| `docs/CLAIMS.md:2137/2140` (`adj-close-backfill`) + `:2138/2139` (`cvd-tv-analysis-plan`) | Cùng agent 2 dòng, `done` + `in-progress` | Preflight đọc cell đầu có thể nhầm danh tính claim |
| `STAGING_POST_DEPLOY_VERIFY_20261129.md:36` "recover vẫn khóa Q2" | `:25-33` của Q2_CANARY + `:10` Q2_FULL ghi đã chạy | Stale theo thời gian (không phải sai sự thật) |

### D. Findings

| ID | Loại/Mức | file:line | Thực tế | Tác động | Đề xuất fix |
|---|---|---|---|---|---|
| **A1** | ERROR **P0** | `signal_intelligence/models.py:276`; `recover...py:70-75`; `Q2_FULL_ROLLOUT_20261129.md:8` | Xóa `UnifiedAlert` cha ⇒ **CASCADE `UserAlertDelivery`** (seen/ack/muted). Snapshot 4 bảng không có `useralertdelivery`. Theo evidence: 4.846 alert đã xóa | Mất lịch sử delivery của user, **không rollback** được từ snapshot hiện có | Snapshot bổ sung ngay (từ `*_bk_q2full_20261129` khớp `alert_id`) trước bất kỳ lần xóa tiếp; đổi chiến lược sang xóa canonical + vô hiệu hóa `source_ref`; thêm test assert delivery rows |
| **A2** | ERROR **P0** (chưa kích hoạt) | `recover...py:76-91` | `--chain` xóa **toàn bộ tick `(symbol,date)`**, kể cả CONTINUOUS/ATO; xóa **ngoài** `atomic()` (kết thúc `:74`); không snapshot `IntradayTick` (snapshot chỉ có `intraday_bar`); dispatch trước khi rollback | Backfill lỗi/quota DNSE ⇒ mất sạch tick ngày, không phục hồi | Cấm `--chain` tới khi tách `--purge-ticks` có snapshot riêng + chỉ xóa tick khớp ATC + outbox sau commit |
| **A3** | RISK **P0** (trước backfill) | `session_facts_engine.py:512-514,383-387`; `docs/evidence/cvd-tv-upgrade/C1_REAUDIT.md:27` | `raw_ratio>1.05` chỉ log; `coverage_ratio=min(ratio,1.0)`; **không có cờ `over_coverage_detected`** dù plan yêu cầu (`PLAN_CVD_PHASE2...:52`). Log staging từng báo 1.075/1.110/1.250 | Tick nhân đôi sau backfill → báo `full_tick`/`verified` giả | Thêm flag vào payload/DB + gate fail-closed; điều tra ngày/mã phát sinh trước khi backfill |
| **A4** | GAP **P1** | `recover...py:47-75`; `Q2_CANARY...md:33`, `Q2_FULL...md:29-30` | Dry-run/execute tính `matched` riêng, không lock/checksum/expect-count; idempotent chỉ đúng khi không có row mới | Race giữa 2 bước; backfill chèn row cũ sẽ bị xóa ở lần sau | Lưu IDs/checksum lúc dry-run; execute bắt `--expect-count`; advisory lock; log checksum |
| **A5** | GAP **P1** | `Q2_FULL_ROLLOUT_20261129.md:16`; `PLAN_MARKET_DATA_INTEGRITY_1127.md:118`; `session_phase.py:59-62` | Không lưu SQL kiểm chứng; kết luận "I-3 = 0" có thể tự quy chiếu; beat reconciliation 15:15 chưa chạy | Thiếu bằng chứng độc lập cho invariant quan trọng nhất | Ghi SQL thật + bỏ cutoff trong query đối chứng; chạy `check_invariants` qua `_build_payload` |
| **A6** | GAP **P1** | `Q2_FULL_ROLLOUT_20261129.md:25`; `admin_ops/views.py:107-108` | "Retention 7 ngày" mới là default/preview; không tìm thấy job purge. 34 ngày fallback chưa giải thích | Có thể là data gap chưa từng backfill, không phải retention | Query `min/max(timestamp)` theo symbol; locate job; nếu không có ⇒ đổi kết luận thành "data gap chưa giải thích" |
| **A7** | RISK **P1** (pre-existing) | `chartAdapter.js:46,53,56-62`; `chartAdapter.adjusted.component.test.ts:24-33`; `pricing.py:36-37`; `VNStockChartPanel.js:271` | Flag off mặc định ⇒ nhãn `raw`, nhưng `close=adj_close` + O/H/L scale theo factor **bất kể flag**; test khóa cứng `open=18044.91` với nhãn raw; `nextBar` đẩy quote raw vào lịch sử đã scale | Trộn basis + nhãn sai, user-visible. **Không quy lỗi PR #650** (`git diff` slice chỉ đổi 1 dòng intraday) | Owner chốt: BE trả O/H/L raw khi flag off **hoặc** FE scale có điều kiện; tách ticket riêng |
| **A8** | GAP **P2** | `recover...py:30,99` | `list(candidates)` nạp toàn bộ vào RAM; comment "tap canary nho" sai khi ALL (50.984 row) | Memory/độ trễ rollout | `.values_list(...)` + lọc giờ ở DB hoặc keyset pagination |
| **A9** | GAP **P2** | `recover...py:30,99`; `docs/evidence/market-data-integrity/S4_REAUDIT.md:50` | Biên trên `<=14:59:59` ⇒ row `14:59:59.x` sót; finding F-08 cũ vẫn mở | I-3 có thể không sạch ở microgiây | Đổi thành `< time(15,0,0)` |
| **A10** | GAP **P2** | `Q2_FULL_ROLLOUT_20261129.md:23-24` | "46 ngày đều ok" chỉ sample 2 ngày; `fail=35` giải thích bằng grep nhưng không re-run tổng hợp | 44 ngày `CHƯA XÁC MINH` | Re-run summary JSON có field `errors`, không parse stderr |
| **A11** | GAP **P2** | `CODE_CHANGE_AUDIT_LEDGER.md:27` | Entry 720 dính cuối bullet 721 (thiếu LF); `^## Entry` bỏ sót 720 | Gate quét ledger sai | Sửa newline, chạy lại ledger gate |
| **A12** | GAP **P2** | `AGENTS.md:157,159,178,220` vs `package.json:73-75,107` | Widget/type SSOT lỗi thời | Audit sau đi hướng dẫn cũ | Coordinator cập nhật AGENTS.md (file deny-list → cần trailer/coordinator) |
| **A13** | GAP **P2** | `CLAIMS.md:2137,2140,2138,2139,2153` | Claim trùng agent + sai số Entry | Preflight nhầm danh tính/traceability | Coordinator gộp dòng trùng, sửa Entry 720→721 |
| **A14** | GAP **P2** | `VERIFY_DROP_CLOSE_KEY_20261129.md:37,74` | 7 nhóm DB-test CHƯA CHẠY (SQLite `array_agg`; staging DB bị giữ 2 session) | AC4/AC5 DB chưa đóng | Chạy trên Postgres riêng/VPS; không báo PASS |
| **A15** | GAP **P2** | `VERIFY_DROP_CLOSE_KEY_20261129.md:79`; `screenerHistoryStore.ts:8,58,63,77` | localStorage cũ lưu key `close`, store mới đọc `adj_close` | Mất giá history đã lưu (đã chấp nhận) | Owner acknowledge hoặc migration đọc cũ (ngoài scope) |

**Đã phản biện và BÁC bỏ 2 nghi ngờ** (không đưa thành finding): `VNStockChartPanel.js:377` `.close` là whale signal, không rơi null do slice này (`StockDetailPage.tsx:153-167`); residual `close` production readers đều provider dict / model attribute / alias contract / `.close()` UI — không có consumer payload giá nào còn đọc `close`. Poison test `chartAdapter.adjusted.component.test.ts:117-128` chặn tái lỗi.

### E. Quality gates audit (không tự chạy)

| Gate | Kết quả theo evidence | Đánh giá |
|---|---|---|
| `pre-push-gate` (dev) | 36 PASS / 0 FAIL ở PR #646/647/648/649/652/654 | Chấp nhận; có gate tự báo `CHUA CHAY` nhưng được tính PASS theo thiết kế — không báo giả |
| `check-multi-agent` | 0 lỗi | Chấp nhận, **nhưng** A13 cho thấy gate không phát hiện claim trùng |
| `tsc --noEmit`, 9 vitest, 126 FE component, 21 BE unit | Xanh (`VERIFY_DROP_CLOSE_KEY...:26-31`) | Chấp nhận theo evidence; **CHƯA XÁC MINH** bởi audit này |
| BE DB-test slice + full suite | `CHƯA CHẠY` / `CHƯA ĐẠT` (`FULL_BE_BASELINE...:4,14`) | Đúng — không báo PASS |
| Staging probe payload | `HAS_CLOSE False`, `ADJ=12100` (`VERIFY...:67-72`) | Có giá trị, nhưng **không thay** DB-test |
| Gate trên `main` | `CHƯA CHẠY` — `scripts/pre-push-gate.mjs` không tồn tại trên `main` | Ghi đúng, không suy ra PASS |

### F. Câu hỏi cần làm rõ

1. Có snapshot `signal_intelligence_useralertdelivery` trước khi xóa 4.846 alert không? (A1)
2. Câu SQL kiểm chứng I-3 thật là gì, có chạy `check_invariants` qua `_build_payload` không? (A5)
3. Job nào thực thi retention 7 ngày `IntradayTick`? 34 ngày fallback là purge hay chưa từng có tick? (A6)
4. Ngày/mã nào phát sinh `raw_ratio 1.075–1.250`; ai đóng `C1_REAUDIT.md:27`? (A3)
5. Ticket backfill tới dùng `--chain` hay luồng riêng? Ai duyệt snapshot bổ sung? (A2)
6. Chấp nhận hay sửa trộn basis/nhãn `raw` khi flag off? (A7 — quyết định sản phẩm)
7. Ai cập nhật `AGENTS.md`/`CLAIMS.md` (đều là file shared/deny-list)? (A12/A13)

### G. Đánh giá tổng thể

**Implementable có điều kiện.** Code drop-close-key an toàn ở mức đổi key (có poison test, không consumer sót), song **chưa đóng hoàn toàn** vì DB-test CHƯA CHẠY (A14). Chiến dịch Q2 có predicate đúng spec và không dùng `--chain`, nhưng **không sạch 100%**: A1 (mất delivery không rollback) là rủi ro dữ liệu cao nhất, A3 là điều kiện tiên quyết trước backfill. Không nên mở ticket backfill `IntradayTick` cho tới khi A1/A2/A3/A5/A6 được xử lý.

### H. Quyết định chỉ đạo đội code (có hiệu lực ngay)

| # | Quyết định | Priority | Blocking |
|---|---|---|---|
| D-1 | **Dừng mọi lệnh recovery/xóa có `--chain`**; xóa flag `--chain` khỏi command hoặc đổi tên `--purge-ticks` + require snapshot riêng tick + parse `errors` trước dispatch. Không tự ý backfill. | P0 | Chặn backfill |
| D-2 | **Khôi phục/đóng băng `UserAlertDelivery`**: snapshot bảng từ `*_bk_q2full_20261129` theo `alert_id`, đổi chiến lược xóa (giữ alert, vô hiệu `source_ref`), thêm regression test. Không viết lại lịch sử user nếu không có lệnh riêng. | P0 | Chặn lần xóa tiếp |
| D-3 | **Thêm cờ `over_coverage_detected`** vào payload/DB + gate fail-closed khi `raw_ratio>1.05` (`session_facts_engine.py:512-514`); điều tra 1.075/1.110/1.250 **trước** backfill. Không được báo `full_tick` khi cờ bật. | P0 | Chặn backfill |
| D-4 | **Ghi lại SQL kiểm chứng I-3** (có + không cutoff) và chạy `check_invariants` qua `_build_payload`; chạy beat 15:15 thật. Kết quả cũ "I-3 = 0" chỉ là số liệu đã xóa. | P1 | Chặn báo code-complete |
| D-5 | **Điều tra data gap thật**: `IntradayTick` thực lưu 51 ngày (5,4M row) và VIC 2026-10-05 có 348 tick aggressor, nhưng coverage 0. Kiểm tra (a) materialize chạy trước ingest, (b) `DailyPrice.volume` null/0, (c) symbol không active trong `compute_session_facts_for_all_active`. Cập nhật `Q2_FULL_ROLLOUT_20261129.md` (đã sửa claim retention). Xem `D4_D5_VERIFICATION_20261129.md`. | P1 | Chặn backfill |
| D-6 | **Khóa dry-run→execute**: lưu candidate IDs/checksum, `--expect-count`, advisory lock; logs checksum. | P1 | Chặn lần xóa tiếp |
| D-7 | **Cập nhật SSOT tài liệu**: `AGENTS.md` (widget tarball 0.4.7-ent, types trong package), `CLAIMS.md` (gộp claim trùng, sửa Entry 720→721), ledger Entry 720 newline. Coordinator làm, ghi trailer deny-list nếu cần. | P1 | Không chặn code |
| D-8 | **A7 là quyết định sản phẩm của Owner**: mặc định flag off mà vẫn hiện adjusted + nhãn raw là sai. Đội code không tự đổi mà chờ Owner chọn (a) BE trả raw khi off hoặc (b) FE scale có điều kiện. Tách ticket riêng, không gán cho PR #650. | P1 | Chờ Owner |
| D-9 | **Chạy 7 nhóm DB-test** trên Postgres riêng/VPS rồi mới đóng AC4/AC5; full BE 3865/60/234 giữ `CHƯA ĐẠT` cho tới khi dọn env. Không báo PASS thay. | P1 | Chặn báo "đóng" |
| D-10 | Giữ nguyên các slice đã merge; **không mở PR sửa code Master Plan** trong đợt audit này. Mọi thay đổi theo D-1..D-9 đi claim + fail-before + PR riêng. | — | Bắt buộc |

## 5. Đầu ra ngắn

Audit độc lập xác nhận predicate xóa ATC khớp spec và slice drop-close-key an toàn ở mức key, nhưng **không đồng ý** với kết luận "Q2 sạch": xóa `UnifiedAlert` CASCADE mất `UserAlertDelivery` ngoài snapshot (`models.py:276`), `--chain` xóa cả ngày tick ngoài atomic (`recover...py:76-91`), cảnh báo coverage >1.05 bị nuốt bởi clamp (`session_facts_engine.py:512-514,383-387`), kiểm chứng I-3 tự quy chiếu, và AGENTS.md trỏ widget/file .d.ts không còn đúng (`package.json:107`). Đội code phải dừng `--chain`, khôi phục snapshot delivery, thêm cờ fail-closed cho coverage, ghi SQL đối chứng, và chạy DB-test thật trước khi mở backfill `IntradayTick`. Mọi gate không chạy được giữ `CHƯA CHẠY`.
