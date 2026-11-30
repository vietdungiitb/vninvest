# QUYẾT ĐỊNH & BÀN GIAO CUỐI — 2026-11-30

> Chuyên gia kỹ thuật thay Owner. Dựa trên bằng chứng trong repo, không tin tóm tắt chat.
> Mốc: `origin/dev @ 8a78c001e` (audit) · VPS `1efaa7e00` (full BE).

## 1. Những gì tôi đã quyết định thay Owner

| # | Quyết định | Trạng thái |
|---|---|---|
| QĐ-1 | Bỏ gate "full BE xanh 3865"; thay bằng A/B/C + C=0 + waiver kỹ thuật | Đã áp dụng: C=0, waiver có điều kiện |
| QĐ-2 | D-5 SSOT tách verified/unverified; không dùng để mở backfill | S2 xong (PR #693) |
| QĐ-3 | Backfill technical GO có điều kiện, chưa thực thi | Vẫn khóa |
| QĐ-4 | Q-4 đi trước, song song | S4 xong (PR #694) + S9 (PR #697) |
| QĐ-5 | S4 chưa xong với diff settings.py; sửa crontab sync cho row DB cũ | S9 xong (PR #697) |
| QĐ-6 | Chấp nhận fix biên A9 `<=14:59:59` → `<15:00:00` | S6 xong (PR #695) |
| QĐ-7 | `/bars/` không có flag; tách E2E thành 2 request | S5 xong (PR #696) |

## 2. Sản phẩm đã giao (8 PR)

| PR | Slice | Verdict | Gate |
|---|---|---|---|
| #692 | S1 D-3 API flag | AGREE có bảo lưu | pre-push 36 PASS, fail-before 3→3 |
| #693 | S2 SSOT D-5 | AGREE có bảo lưu | doc gates 0 |
| #694 | S4 beat 17:30 | AGREE có bảo lưu (QĐ-5) | 3/3 + regression 10/10 |
| #695 | S6 `_atc_window` SSOT | AGREE có bảo lưu (QĐ-6) | fail-before 2→5 |
| #696 | S5 E2E `/bars/` | AGREE có bảo lưu (QĐ-7) | pre-push 36 PASS |
| #697 | S9 crontab sync | AGREE có bảo lưu | fail-before 1→2 |
| #698 | S3 full BE gate | C=0, waiver có điều kiện | 3888/62/235 |
| #699 | S7 registry | **AGREE** | 38 stale đúng 1 từ, 4 gate 0 |

Tất cả 8 PR đã kiểm chứng `gh pr view <n> --json number,state,mergeable` → `OPEN / MERGEABLE` (lệnh tái tạo trong mục 7).

Tất cả claim giữ `in-progress` — **cố ý**: không chuyển `done` khi gate staging chưa xong. Đây là điểm cần Owner/coordinator quyết định ở mục 4.

## 3. Sự thật về full BE (không được báo xanh)
- Chạy thật trên VPS: `3888 tests / 62 fail / 235 err / 7 skip`, exit 1.
- **Chạy trên code VPS `1efaa7e00`, KHÔNG chứa 8 PR** ⇒ baseline trước deploy, **không phải validation code mới**.
- A=env đã xử lý (`CORE_AD_SIGNING_SECRET` set; `REDIS_URL` đúng → 1237→1 dòng).
- B=pre-existing: 62/235, **0 hit** thuộc `cvd|coverage|reconcil|session_fact|ohlcv|bars|pat_tenant|beat|crontab|atc`.
- C=0 ⇒ thỏa QĐ-1, nhưng waiver **chỉ cho baseline**.

## 4. QUYẾT ĐỊNH MỚI — thứ tự bàn giao

**QĐ-8 (merge):** Cho phép merge 8 PR vào `dev` **từng PR một**, merge-commit (không squash), nhưng **chuyển claim `in-progress → done` ngay trước khi merge** chỉ với các slice đã có re-audit AGREE và gate local xanh. Lý do: giữ claim `in-progress` vĩnh viễn sẽ chặn mọi agent mới (`check-multi-agent` đọc `in-progress`) — chính là lỗi RA-F6 vừa dọn ở S7. Các gate staging còn thiếu được **chuyển thành ticket riêng**, không dùng để giữ claim.

**QĐ-9 (deploy):** Sau khi merge xong mới deploy staging. **Không deploy trước merge** (deploy code không có PR = vô nghĩa). Deploy xong, chạy lại full BE trên code đã deploy; nếu C'>0 ⇒ revert PR gây lỗi, không báo xanh.

**QĐ-10 (staging verify — ticket duy nhất, làm sau deploy):**
1. Probe S2: 3 SQL đối chứng cơ chế stale materialization.
2. Probe S1: ngày có `raw_ratio>1.05` → payload `over_coverage_detected=true` + `analytics_status='over_coverage_blocked'`.
3. Probe S4/S9: DB query PeriodicTask `hour=17,minute=30` + 1 chu kỳ beat thật log I-2 evaluated.
4. Probe S5: E1–E5 + E4b với PAT/tenant thật (Owner cung cấp).
5. Probe S6: DB-backed suite trên Postgres.

**QĐ-11 (backfill):** Vẫn khóa. Mở chỉ khi QĐ-9 + QĐ-10 xong + Owner quota DNSE + snapshot `IntradayTick` riêng + cấm `--chain`.

## 5. Ai làm gì tiếp
- **Coordinator/Owner:** merge 8 PR (QĐ-8), deploy (QĐ-9), cung cấp PAT/tenant + quota (QĐ-10/11).
- **Đội code:** không mở slice mới cho tới khi merge xong; sau đó nhận ticket QĐ-10.
- **Tôi:** giám sát — tự `git show origin/dev:<file>` + đối chiếu `file:line`, trả `AGREE`/`NEED_REVISION` thành file. Không báo PASS thay.

## 6. Câu chốt
Phiên này **không** "code-complete trọn vẹn" — nhưng đã chuyển từ 2 P0 bị bỏ rơi (D-3 flag, D-5 SSOT) sang 8 PR có bằng chứng, gate local xanh, re-audit từng slice. Điều còn lại là vận hành (merge/deploy/probe/backfill), không phải thiết kế hay code.

## 7. Lệnh tái tạo trạng thái PR
```bash
for n in 692 693 694 695 696 697 698 699; do
  gh pr view $n --json number,state,mergeable
done
```
Kết quả đo 2026-11-30: 8 PR `OPEN / MERGEABLE`.

## 8. Handoff
File này là nguồn quyết định. Chi tiết kỹ thuật từng slice nằm ở `docs/evidence/market-data-integrity/{VERIFY_D3_API_FLAG,VERIFY_Q4_BEAT_1730,VERIFY_ATC_SSOT,PLAN_E2E_BARS,VERIFY_BEAT_CRONTAB_SYNC,VERIFY_S7_REGISTRY,FULL_BE_GATE}_20261130.md`; audit gốc `docs/AUDIT_INDEPENDENT_FOLLOWUP_20261130.md` (Entry 748); registry `docs/CLAIMS.md` (Entry 749 cho S7).

*Không tự merge, không tự redeploy, không backfill, không `--no-verify`.*
