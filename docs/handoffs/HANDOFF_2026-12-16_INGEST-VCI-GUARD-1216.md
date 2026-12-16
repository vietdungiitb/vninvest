# HANDOFF 2026-12-16 — INGEST-VCI-GUARD-1216

## (a) Trạng thái đạt được

- Code + test + evidence trên branch `feat/ingest-vci-guard-1216` (base `origin/dev @ 4c2221a7c`):
  - `a89cf1cfd` claim · `76a18a658` plan · `54eea18bf`/`c33143934` B3 vòng 1 (NEED_REVISION)
  - `5d0d5f7f4` plan revision · `49d0ad3fd`/`e3d734872` B3 vòng 2 (AGREE x2)
  - `c64297cf6` B4 consensus + errata · `551891246` test RED · `d017a82c6` impl
  - `26f647dc8` B7 gates evidence · `8d8e74069`/`d46f9b706` B8 verdicts (AGREE, 0 blocker + 0 major x2)
  - PR **#732 MERGED** (`82c4bba30`, 20:56 ICT) · deploy staging exit 0, verify PASS · Entry 765 này + handoff này.
- Fix: delay VCI 1.5s, backoff rate-limit 10/20s + budget 300s/run, phân loại không match số trần, circuit refresh, re-raise SoftTimeLimit, legacy command bọc try/except.
- AC6 `CHƯA CHẠY` (không có 418/429 thật sau deploy) — trung thực, không PASS giả.

## (b) Việc dở + lệnh tái hiện

1. **AC6 (ops, sau deploy)**: khi có cửa sổ 418/429 thật, kiểm `GET /operator/soc/vnbroker/provider-health/` → `rate_limited_requests` của VCI > 0; kèm `health.json` so commit. Nếu không có sự kiện, giữ `CHƯA CHẠY` + lý do.
2. **AC5 job sâu CN 20/12** (`deep-history-bootstrap-weekly`, days=1825, VCI-only serial): đo thời lượng lần chạy đầu sau deploy; nếu ≥9000s hoặc `SoftTimeLimitExceeded` → escalate mở slice tối ưu (`max_workers>1`/tách batch), không tự sửa trong slice này.
3. **Job đêm 17:05 ICT hằng ngày** (days=10, delay 1.5s): theo dõi run-log sáng hôm sau — thời lượng phải <10800s, không `SoftTimeLimitExceeded`, không success-rỗng.
4. **Queue backlog** `enrichment_eod` (~6.087) / `enrichment_offhours` (~15.208) đo ngày 16/12: nếu job đêm vào hàng chờ lâu, mở slice ops riêng rà throughput/consumer.

## (c) Blocker cần Owner

- Không có blocker cho merge/deploy (đã xong). Pool free cạn nhiều lần trong phiên (subq-opencode/muse-opencode/big-pickle/deepseek/hy4/flint/mimo/nemotron thay nhau hết quota) — Owner đã chốt pool tạm: việc nặng = muse-free → 2×subq → beam → 2×iceman → hy4; độc lập theo provider/slot; việc nhẹ = model khác. Quy tắc đã lưu GBrain (#391, #405, #406).

## (d) Bài học mới

- Đếm "418/429" bằng grep log thô tạo false-positive mili-giây timestamp — plan slice này đã ghi rõ không dùng làm bằng chứng; bằng chứng thật duy nhất là `rate_limited_requests` trong DB. Đủ điều kiện ghi lesson atomic vào `docs/LESSONS/` (có proof file:line + hậu quả + checklist) — để phiên sau khi có slot, không vượt scope claim slice này.
- Verdict mồ côi từ session bị quota ngắt (`B8-subq.md` draft, AGREE nhưng chưa commit): đã gỡ khỏi cây + lưu tạm máy coordinator + ghi ledger Entry 765. Quy ước: chỉ 2 verdict đã commit mới có giá trị cổng.

## (e) File/branch/worktree còn lại + claim

- Worktree: `D:\Mujoco Projects\wt\ingest-vci-guard-1216` (branch `feat/ingest-vci-guard-1216`) — dọn sau merge (gỡ worktree, xoá branch local + remote).
- CAS claim `INGEST-VCI-GUARD-1216`: đóng bằng `npm run claim:close -- --slice INGEST-VCI-GUARD-1216` sau commit docs đóng phiên này; legacy CLAIMS row đã chuyển `done`.
- Branch đích: `dev`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED VPS (§8.1) | exit 1 (đúng kỳ vọng) | 82 tests / 15 fail + 1 error — 10 contract fail đúng ý đồ |
| GREEN VPS | exit 1 | 82 / 5 fail — 5 pre-existing (đối chứng base dev fail y hệt) |
| Focused contract | PASS | AC1-AC8 (trừ AC6 CHƯA CHẠY) |
| `check-experiment-env` | exit 0 | |
| `check-multi-agent` | exit 0 | auditor đo lại đúng path (gates.md cũ ghi CHƯA CHẠY do sai path — đính chính tại đây) |
| `makemigrations --check` | exit 0 | auditor chạy |
| Pre-push gate (push nhánh) | SKIP có waiver | `SKIP_PRE_PUSH_GATE=1` + bằng chứng, ghi PR body/ledger |
| Deploy + verify staging | exit 0 / PASS | `82c4bba30`, API healthy, 0 container chết |
| Post-deploy code check | PASS | delay 1.5, budget 10/30/300, raise path, VCI healthy |
| AC6 (418/429 thật) | CHƯA CHẠY | chờ cửa sổ sự kiện thật sau deploy; retest 21:52 ICT 16/12: VCI healthy/closed rate_lim=0, anchored 418=0/429=0 — vẫn CHƯA CHẠY |
| AC5 Sunday deep | CHƯA CHẠY | theo dõi lần chạy CN 20/12 |

## Addendum retest AC6 — 16/12/2026 21:52 ICT (sau deploy ~1h)

- Lệnh: provider-health payload + quét log `vninvest-core-worker` từ 13:56Z (lúc deploy) bằng pattern anchored (loại false-positive mili-giây).
- Kết quả: VCI `healthy/closed`, `rate_limited_requests=0`, `consecutive_failures=0`, last success 20:55 ICT; KBS `half_open`, 40.576 failures liên tiếp (last success 04/12 — đúng bug circuit cũ, code mới đã deploy nhưng row DB giữ `opened_at` cũ tới khi có failure mới refresh). Anchored `418 = 0`, `429 = 0`, không có dòng log rate-limit nào.
- Kết luận: AC6 vẫn `CHƯA CHẠY` (không có 418/429 thật trong cửa sổ sau deploy) — giữ nguyên trạng thái, không PASS giả. Retest khi có sự kiện thật hoặc job đêm/CN tạo tải lớn.
