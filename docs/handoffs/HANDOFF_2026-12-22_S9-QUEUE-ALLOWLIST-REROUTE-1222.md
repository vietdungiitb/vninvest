# HANDOFF 2026-12-22 — S9-QUEUE-ALLOWLIST-REROUTE-1222 (Slice 3)

## (a) Trạng thái đạt được

- PR **#750 merged** vào `dev` = `810db78ce`; deploy staging PASS; ledger Entry 782.
- Allowlist default `celery` thu về đúng **24 task nhẹ** (`OWNER_APPROVED` theo DEC-01 của văn bản thẩm định); 25 task nặng đã chuyển đúng queue đích qua `QUEUE_DOMAIN_MATRIX` + beat options.
- Verify sau deploy: core-worker đang lắng nghe `backfill_bulk` + `screener`, realtime-prefetch lắng nghe `realtime_catchup`; LLEN queue mới = 0 lúc mới lên, backlog `celery` cũ còn 6.578 và đang rút dần bằng consumer hiện hữu.
- Dọn DB test sót `test_test_s9rr_core_regression` trên VPS (0 còn lại).

## (b) Việc dở + lệnh tái hiện

1. **Theo dõi LLEN/throughput các queue mới** qua SOC endpoint của S9 sau một chu kỳ beat: `docker exec vninvest-core-redis redis-cli -n 3 --raw LLEN backfill_bulk` (tương tự realtime_catchup/screener/webhooks_queue) tại vài mốc giờ khác nhau; lag chỉ kết luận khi sampler đủ 10 mẫu liên tục (`lag_status` trong SOC payload).
2. **Slice 2 (live soak + depth AC9)** theo văn bản audit: thực hiện trong phiên giao dịch kế tiếp — verify `frames_trade > 0` bằng tick WS thật, AC2 chốt trần subscriptions rồi mới mở rộng hot_symbols lên VN30, AC9 depth khớp HGETALL trong phiên.
3. **Slice 4 (mobile/widget ticket-only)** và **Slice 5 (runbook AC4 + rotate pepper + sửa ledger trùng số + commit báo cáo tổng)** theo đúng lộ trình §4 văn bản audit.

## (c) Blocker cần Owner

- Không blocker. Lưu ý: phê chuẩn allowlist ở slice này đi theo DEC-01 do văn bản thẩm định thay mặt Owner ban hành — nếu Owner muốn đổi phân loại task nào, sửa trực tiếp trong `queue_allowlist.py` + evidence JSON ở slice sau.

## (d) Bài học mới

- Allowlist tĩnh bằng tay luôn lệch khỏi inventory thật sau vài slice — phải sinh từ AST và khóa bằng test ≤ số lượng + 0 UNCLASSIFIED.
- Beat entry có thể trỏ tới task không tồn tại (`advisory.tasks.*`) mà không ai phát hiện cho tới khi có test kiểm tra beat→task đăng ký thật.
- Rollback routing phải bao gồm cả tầng beat + reconcile DB, không chỉ task route.

## (e) File/branch/worktree còn lại + claim

- Worktree này → gỡ sau commit closeout; xóa branch local/remote đã merge.
- CAS claim `S9-QUEUE-ALLOWLIST-REROUTE-1222` → `claim:close` sau commit này; legacy CLAIMS row → `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED baseline + test mới | FAILED đúng kỳ vọng | |
| GREEN classification (20) + AC5 (52) | OK | baseline 46/46 đối chiếu |
| Mutation xóa route / trùng periodic | đỏ đúng mục tiêu | cả 2 auditor tự làm |
| B8 | PASS x2 | subq-oc + beam |
| Pre-push gate | SKIP có waiver | gate frontend/docs-sinh ngoài diff |
| Deploy + verify consumer queue mới | PASS | active_queues chứa đủ queue đích |
| AC6 LLEN theo thời gian | CHƯA CHẠY | theo dõi ở các phiên tới qua SOC |
