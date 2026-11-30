# KẾ HOẠCH THỰC THI THEO QUYẾT ĐỊNH KỸ THUẬT — Rev.1 (2026-11-30)

> **Người ra quyết định:** chuyên gia kỹ thuật được Owner ủy quyền thay mặt ra quyết định.
> **Hiệu lực:** ngay khi ban hành. Đội code thực thi theo slice; tôi giám sát và chốt `AGREE` / `NEED_REVISION`.
> **Mốc code:** `origin/dev @ 8a78c001e` · `origin/main @ aaae93c2d` · audit gốc: `docs/AUDIT_INDEPENDENT_FOLLOWUP_20261130.md` (Entry 748).
> **Không tự code, không tự merge vào `dev`, không `--no-verify`, không tự backfill full.**

---

## 0. CÁC QUYẾT ĐỊNH CHỐT (thay cho 4 câu hỏi còn mở trước đó)

| # | Câu hỏi cũ | **Quyết định của tôi** | Căn cứ | Phần còn thuộc Owner |
|---|---|---|---|---|
| **QĐ-1** | Giữ hay bỏ gate "full BE xanh" để redeploy? | **BỎ gate nhị phân. Áp dụng gate regression=0 + waiver kỹ thuật.** Cụ thể: (1) set `CORE_AD_SIGNING_SECRET` trên staging; (2) chạy full suite trên DB tạm bằng lệnh có thể tái tạo; (3) phân loại 60/234 thành **A=env**, **B=pre-existing đã biết Entry 719**, **C=regression mới**; (4) **C phải = 0** mới được redeploy. A/B được miễn **khi có lệnh tái tạo + `file:line`**; thiếu bằng chứng ⇒ giữ `CHƯA XÁC MINH` và **không redeploy**. | `FULL_BE_BASELINE_20261129.md:4,9,14` — baseline 60/234 tồn tại trước các slice; gate "xanh 3865" không đạt được và làm đóng băng mọi delivery. | Owner chỉ ký quota/DNSE và backfill production — **không** ký waiver kỹ thuật (tôi ký sau khi đọc log). |
| **QĐ-2** | D-5 chọn chiều (a) hay (b)? | **Chọn (a) nhưng tách bắt buộc "đã chứng minh" / "chưa chứng minh".** SSOT duy nhất: `Q2_FULL_ROLLOUT:25` ghi — *đã chứng minh*: tick tồn tại 51 ngày, VIC 2026-10-05 có 348 aggressor, sau materialize coverage `0.1717` = `partial_tick`, nên "100% fallback" là **stale materialization**; *chưa chứng minh*: cơ chế (materialize trước ingest / `DailyPrice.volume=0` / symbol inactive). `D4_D5:22` và `AUDIT...:120` phải **bỏ cụm "không còn blocker"**, đổi thành cite chéo + 3 nhánh cần query. | Hai file đang trái chiều (`D4_D5...:22` vs `Q2_FULL...:25`); không được khẳng định cơ chế khi chưa có SQL timestamp. | — |
| **QĐ-3** | Mở backfill canary khi nào? | **Technical GO có điều kiện, chưa được thực thi.** Điều kiện **tất cả**: S1+S2 xong, S3 có waiver kỹ thuật, S7 sạch registry, snapshot `IntradayTick` riêng, **cấm `--chain`**, có `--expect-count` + advisory lock (D-6), quota DNSE kiểm chứng thật trên VPS. Phạm vi tối đa: **canary VIC/FPT/VNM**. Full rollout chỉ sau canary PASS + tôi re-audit. | `Q2_FULL_ROLLOUT:30`; `AUDIT_INDEPENDENT:116,121`; phát hiện P0 mục 5 của audit follow-up. | Owner xác nhận quota + chìa khóa vận hành lệnh ghi. |
| **QĐ-4** | Q-4 (17:30) đi trước không? | **CÓ — đi trước, chạy songsong Track A.** Lý do: đụng `vninvest_core/settings.py`, không trùng `views.py`/`cvd_analytics.py` của S1 ⇒ không xung đốt file; không migration; I-2 đang vô hiệu vì chạy trước writer 17:05 (`settings.py:670` vs `:784-789`). | `HANDOFF...:25,32`; `S6_REAUDIT.md:68`. | — |

** Nguyên tắc còn giữ nguyên:** D-10 của audit 2026-11-29 — mọi thay đổi đi claim + fail-before + PR riêng. Tôi không cấp phép bỏ qua.

---

## 1. Thứ tự & phụ thuộc (dependency)

```
Track A (P0, block backfill/redeploy)
  S1 D-3 API flag ──┬──> S2 Errata/SSOT ──┐
                    └──────────────────────┼──> S8 Backfill canary (Owner quota)
Track B (P0, block redeploy)
  S3 Redeploy gate ────────────────────────┘
Track C (P1, song song)
  S4 Q-4 beat 17:30 ──> (independent)
Track D (P1)
  S5 E2E /bars/ ──> (independent)
Track E (P1)
  S6 _atc_window SSOT ──> (independent)
Track F (P1/P2, coordinator)
  S7 Registry hygiene ──> S8
```

**Ưu tiên thực thi:** `S1 → S2` ‖ `S3` ‖ `S4` → `S5`, `S6`, `S7` → `S8`.
**Không redeploy** cho tới S3 xong. **Không backfill** cho tới S1+S2+S3+S7 xong.

---

## 2. Slice definitions

### S1 — D-3: đưa `over_coverage_detected` từ DB tới API và analytics (P0)
- **Files:** `packages/core/backend/src/market_serving/views.py`, `cvd_analytics.py`, test mới trong `market_serving/tests/`.
- **AC:**
  - AC-S1.1 — `_get_materialized_session_fact_buckets` (`:237-260`) `.values()` có `'over_coverage_detected'`.
  - AC-S1.2 — payload top-level (`:950`) và từng bucket (`:916`) trả **giá trị thật**; test inject DB `True` ⇒ assert `True`.
  - AC-S1.3 — `compute_cvd_analytics` (`cvd_analytics.py:71-78`) nhận flag (scalar hoặc list theo bar); bar có flag ⇒ `analytics_status='over_coverage_blocked'`; **không** làm ảnh hưởng bar khác.
  - AC-S1.4 — caller `views.py:919-923` phải đưa cờ vào rows truyền `_analytics_for_rows` (hiện rows chỉ có `bucket_ts/delta/cvd_source/coverage_ratio`).
  - AC-S1.5 — `_c1_data_quality` (`:135-143`) giữ nguyên contract `verified/partial_tick/degraded`; không đổi nhãn.
- **Fail-before (bắt buộc):** test chưa sửa phải **đỏ** — payload trả `False` dù DB `True`, analytics vẫn `active`.
- **Gates:** pytest scope `market_serving`; `pre-push-gate` 36 PASS; `check-multi-agent` 0; `makemigrations --check` sạch (**không migration**); tôi re-audit.
- **Evidence:** `docs/evidence/market-data-integrity/VERIFY_D3_API_FLAG_20261130.md`.

### S2 — Errata + SSOT D-5 (P0)
- **Files:** `docs/handoffs/HANDOFF_2026-11-30_SESSION_CLOSE.md` (`:8,:21`), `docs/evidence/market-data-integrity/Q2_FULL_ROLLOUT_20261129.md:25`, `D4_D5_VERIFICATION_20261129.md:22`, `docs/AUDIT_INDEPENDENT_20261129.md:59,120`, ledger Entry mới.
- **AC:**
  - AC-S2.1 — chỉ còn **1 chiều** kết luận, đúng cấu trúc QĐ-2 (verified/unverified tách bạch).
  - AC-S2.2 — rút lại probe `over_coverage_detected=false` ở handoff `:21` như bằng chứng sạch; thay bằng "chờ S1 probe lại".
  - AC-S2.3 — có SQL 3 nhánh (materialize vs ingest timestamp / `DailyPrice.volume` / symbol active) với kết quả chạy thật trên staging **read-only**.
- **Gates:** `check-ledger-entry` (số lấy từ `--next-entry`), diff numstat khớp, U+FFFD = 0.
- **Blocking:** S8.

### S3 — Gate redeploy (P0)
- **Files:** staging env (coordinator — `.env*` là deny-list, ghi yêu cầu, không tự sửa), evidence doc mới.
- **AC:**
  - AC-S3.1 — `CORE_AD_SIGNING_SECRET` có trên staging; lệnh kiểm chứng được ghi kèm output.
  - AC-S3.2 — full suite chạy trên **DB tạm** (`final_full_be3`), lệnh tái tạo đầy đủ, log lưu.
  - AC-S3.3 — bảng phân loại A/B/C với `file:line` + lệnh tái tạo cho **từng** nhóm; **C = 0**.
  - AC-S3.4 — waiver kỹ thuật do tôi ký sau khi đọc log; nếu thiếu bằng chứng ⇒ ghi `CHƯA XÁC MINH`, không redeploy.
- **Gates:** không báo PASS thay; tôi đối chiếu log trước khi cấp redeploy.

### S4 — Q-4: dời reconciliation 15:15 → 17:30 ICT (P1)
- **Files:** `packages/core/backend/src/vninvest_core/settings.py:670`, test cron, evidence doc.
- **AC:**
  - AC-S4.1 — `crontab(hour=17, minute=30, day_of_week='1-5')`; writer DailyPrice 17:05 chạy **trước**.
  - AC-S4.2 — fail-before test assert cron cũ ⇒ **đỏ** trước khi sửa.
  - AC-S4.3 — deploy staging + chạy **1 chu kỳ thật**; log cho thấy I-2 được **evaluate**, không phải skip.
- **Gates:** unit test, `pre-push-gate` 36 PASS, probe staging read-only.

### S5 — E2E HTTP `/bars/` với tenant/PAT thật (P1)
- **Files:** test E2E mới + evidence.
- **AC:** AC-S5.1 401 khi unauth · AC-S5.2 403 cross-tenant · AC-S5.3 PAT scope `market:read` · AC-S5.4 payload có `price_basis` và `over_coverage_detected` đúng sau S1. Chạy staging thật, không dùng probe helper.

### S6 — `_atc_window` thật SSOT (P1)
- **Files:** `signal_intelligence/management/commands/recover_whale_auction_canonical.py:128-133`, `market_serving/reconciliation.py:13-17`, test.
- **AC:** AC-S6.1 recovery command **import** helper, không định nghĩa riêng; AC-S6.2 test boundary chung `14:59:59.x` / `15:00:00` cả 2 path.

### S7 — Vệ sinh registry & tracker (P1/P2, coordinator)
- **AC:** AC-S7.1 Entry mới lấy từ `node packages/web/scripts/check-ledger-entry.mjs --next-entry` (không tự đoán); AC-S7.2 supersede 38 claim stale bằng **đổi 1 từ**, không xóa dòng, giữ 1 claim live; AC-S7.3 `docs/MASTER_TRACKING_2026Q4.md` cập nhật khỏi mốc `91bad0440` (2026-10-22) hoặc thêm pointer tới handoff snapshot; AC-S7.4 normalize encoding `D4_D5...:15-17`.
- **Gates:** `check-ledger-entry` 0 · `check-multi-agent` 0 · `normalize-eol` 0 · U+FFFD = 0.

### S8 — Backfill canary IntradayTick (BLOCKED)
- **Điều kiện mở:** S1+S2+S3+S7 xong + quota Owner + snapshot + cấm `--chain`.
- **AC:** AC-S8.1 snapshot `IntradayTick` riêng (ngoài 4 bảng cũ) · AC-S8.2 `--expect-count` + advisory lock · AC-S8.3 canary VIC/FPT/VNM, so sánh coverage trước/sau · AC-S8.4 không báo `full_tick` khi flag bật · AC-S8.5 tôi re-audit trước khi nói "xong".

---

## 3. Cổng ra của tôi (không thương lượng)

| Đối tượng | Tôi chốt khi nào |
|---|---|
| S1 | Đọc lại `views.py:237-260,916-923,950` + `cvd_analytics.py:71-103`; thấy flag truyền và gate bật thật |
| S2 | Chỉ còn 1 chiều kết luận + SQL 3 nhánh có output |
| S3 | C=0 trong bảng phân loại + mọi dòng có lệnh tái tạo |
| S4 | Log beat thật cho thấy I-2 evaluated |
| S5 | Log E2E 401/403/scope/field assert |
| S6 | 1 định nghĩa + boundary test xanh |
| S7 | 4 gate về 0 + diff đúng quy ước |
| S8 | Tất cả điều kiện trên + re-audit |

**Không chạy được ⇒ ghi `CHƯA CHẠY`.** Tôi không báo PASS thay cho đội code.

## 4. Đội code KHÔNG được

- Tự merge thẳng vào `dev`; tự `--no-verify`; tự dùng `AGENT_PREFLIGHT=0`.
- Tự đặt số migration; tự commit file deny-list (`AGENTS.md`, `package.json`, `.env*`, ...).
- Tự backfill full / dùng `--chain`; tự redeploy trước S3.
- Sửa file đang bị claim `in-progress` của agent khác (kiểm tra `docs/CLAIMS.md` trước).
- Báo "xong" khi gate không có lệnh tái tạo.

## 5. Nhịp giám sát

Sau **mỗi PR merge**, tôi tự `git show origin/dev:<file>` + đối chiếu từng `file:line` trong mục 2, trả verdict `AGREE` / `NEED_REVISION` trong cùng phiên, kèm bằng chứng file:line. Không tin tự báo PASS. Mọi thay đổi phải có evidence commit trong repo — chat-only không có giá trị.

---

*Ban hành 2026-11-30 · chuyên gia kỹ thuật thay Owner · audit gốc Entry 748 · không sửa runtime.*
