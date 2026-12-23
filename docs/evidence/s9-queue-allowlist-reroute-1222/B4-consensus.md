# B4 Consensus — S9-QUEUE-ALLOWLIST-REROUTE-1222 (Slice 3)

- **Coordinator:** `opencode-go/muse-ember-1.1-free`
- **Planner:** `opencode-go/subq-savant-1.4-free#max`
- **Worker/coder:** `opencode/muse-ember-1.1-free#max` (dự trữ iceman thay thế khi quota chết)
- **B3 r2:** `opencode/subq-savant-1.4-free#max` AGREE+reservation O6-minor (`B3-subq-oc-r2.md`, trong commit 071a1ec59) · `opencode-go/beam-contributor#max` AGREE+reservation N1-N4 (`B3-beam-r2.md`, 071a1ec59) — **0 blocker + 0 major** trên plan @9f78241ed.
- **Plan object:** `docs/PLAN_S9_QUEUE_ALLOWLIST_REROUTE_1222.md` @9f78241ed. Quyết định nền: DEC-01 trong `HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md` §3 (24 giữ nguyên / 25 chuyển queue).

## Quyết định: PASS vào B6 (không waiver)

## Ràng buộc kèm theo cho worker

1. **O6 (subq minor):** bổ sung assert periodic name không trùng giữa các domain vào test classification (test hiện có `test_no_duplicate_route_classification` chỉ phủ route) — hoặc sửa claim trong evidence nếu giữ nguyên test cũ; khuyến nghị thêm assert thật.
2. **LEGACY overrides (beam N1):** implement `LEGACY_SCHEDULER_QUEUE_OVERRIDES` + flag-aware `build_scheduler_queue_map()` và test parity rollback cho cả beat (không chỉ task route) theo bảng triple §5.1.
3. **analytics_heavy_lane (beam N2):** tạo domain mới chỉ khi cần cho periodic_tasks; bảo đảm không trùng periodic name với `market_serving_analytics` hiện hữu (test inventory/classification khóa).
4. **Baseline trước khi sửa:** đo baseline AC5 tại `89bd632cf` trên VPS trong cùng lượt B6 (trước thay đổi code), ghi count/exit vào gates.md.
5. **Allowlist JSON:** sau khi trừ 25 task, cập nhật evidence JSON thành `total: 24`, `status: OWNER_APPROVED` kèm tham chiếu DEC-01; 25 task chuyển queue phải xuất hiện đúng domain/queue đích trong `queue_policy.py` để inventory test khớp.
6. **Compose khâu B9 (coordinator):** kiểm tra cả `docker-compose.ghcr.yml` và `packages/core/docker-compose.core.yml` — bổ sung `backfill_bulk` vào danh sách queue của core-worker ở mọi file compose thực tế dùng để deploy (prod đã có từ S9 passthrough).

## Cổng tiếp theo

- B6 worker như trên: TDD fail-before trên VPS, inventory test là cổng chặn đầu tiên.
- B8: auditor1 `opencode/subq-savant-1.4-free#max` + auditor2 `opencode-go/beam-contributor#max` tự chạy lại; 0 blocker + 0 major mới merge. AC6 (consumer thật + LLEN sau deploy) xác minh ở B9.
