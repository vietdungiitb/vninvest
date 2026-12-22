# B4 Consensus — BACKPRESSURE-OBS-0122 (S9)

- **Coordinator:** `opencode-go/muse-ember-1.1-free`
- **Planner:** `opencode-go/subq-savant-1.4-free#max`
- **Worker/coder:** `opencode/muse-ember-1.1-free#max` (dự trữ iceman thay thế khi quota chết)
- **B3 r3:** `opencode/subq-savant-1.4-free#max` AGREE+reservation (`B3-subq-oc-r3.md`, cca5b35e6) · `opencode-go/beam-contributor#max` PASS (`B3-beam-r3.md`, 4d613703f) — **0 blocker + 0 major** trên plan @81b4d6be0.
- **Plan object:** `docs/PLAN_BACKPRESSURE_OBS_0122.md` @81b4d6be0.

## Quyết định: PASS vào B6 (không waiver)

## Ràng buộc kèm theo cho worker (từ reservation B3 r3)

1. **Cổng Owner duyệt allowlist (beam R5/N2):** bước đầu của B6, worker sinh danh sách 55 task default từ inventory script vào evidence; nhóm này **giữ nguyên hành vi hiện hữu** (vẫn rơi default `celery` như hôm nay) nên không đổi hành vi khi chưa duyệt — coordinator trình Owner danh sách để phê chuẩn trước khi đóng slice, worker không tự ý chuyển nhóm này sang queue khác.
2. **Signal `before_task_publish` (subq R1):** đã kiểm Celery 5.7.0 `raise Ignore` chặn publish thật (`amqp.py:604-609`) nhưng beat bắt Exception và log ERROR traceback mỗi lần defer, run-now có thể nhận exception thay vì deferred — worker phải có test qua `Scheduler.apply_entry` thật (không chỉ gọi signal trực tiếp) và/hoặc bọc signal để run-now trả deferred rõ ràng; ghi số liệu log ERROR vào gates nếu không tránh được.
3. **Inventory trong container (subq R2):** AC1 assert số task tối thiểu (≥103 theo AST) để đường quét repo-relative rỗng trong container (`/app/src`) không PASS giả; inventory resolve path theo cả hai dạng repo và container.
4. **Nhất quán run-now (subq R3):** mọi đường `send_task(queue=...)` kể cả scheduler run-now đều qua `resolve_queue()` tôn trọng flag rollback — sửa câu mâu thuẫn §6.2/§6.4 trong evidence ghi chú của worker (không sửa plan ở B6, ghi nhận cách hiểu đã áp dụng).
5. **Lag:** công thức dùng span thực `(ts_newest-ts_oldest)/60`, chỉ tính upper-bound khi đủ 10 mẫu liên tục ≤90s và span ≥ `QUEUE_LAG_MIN_SPAN_MIN=5`; thiếu điều kiện ⇒ `lag_status=CHUA_DO` tường minh.
6. **Beat dangling:** sửa 3 entry `advisory.tasks.*` → `advisory.*` ở settings + gộp hai pattern chết trùng tên trong `queue_policy.py:40,42` — kèm test route khớp ≥1 task thật.

## Cổng tiếp theo

- B6 worker như trên: inventory trước → routing/guard/SOC → test trên VPS; thay đổi compose (consumer queue mới) do coordinator làm ở B9 sau B8.
- B8: auditor1 `opencode/subq-savant-1.4-free#max` + auditor2 `opencode-go/beam-contributor#max` tự chạy lại; 0 blocker + 0 major mới merge.
