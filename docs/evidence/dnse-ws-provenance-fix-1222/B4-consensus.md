# B4 Consensus — DNSE-WS-PROVENANCE-FIX-1222 (Slice 1 P0)

- **Coordinator:** `opencode-go/muse-ember-1.1-free`
- **Planner:** `opencode-go/subq-savant-1.4-free#max`
- **Worker/coder:** `opencode/hy4-flash-free#high` (dự trữ iceman thay thế khi quota chết)
- **B3:** `opencode/subq-savant-1.4-free#max` AGREE+reservation (`B3-subq-oc.md`, a1555ad45) · `opencode/nemotron-3.5-super-vl-free#xhigh` AGREE+reservation (`B3-nemotron.md`, 66819a228) — **0 blocker + 0 major** trên plan @1412b762f. (beam bị Owner loại khỏi pool hôm nay vì rate-limit; nemotron thay ghế 2.)
- **Plan object:** `docs/PLAN_DNSE_WS_PROVENANCE_FIX_1222.md` @1412b762f.

## Quyết định: PASS vào B6 (không waiver)

## Ràng buộc kèm theo cho worker

1. **AC1 không skip xanh:** mọi test chain phải chạy với `DNSE_LIVE_FIX_REAL_REDIS=1` + Redis db test thật trên VPS; nếu bị skip thì cổng coi như chưa chạy (ghi rõ trong gates số lượng skipped).
2. **Nhãn nguồn REST:** caller truyền `rest_{native}` (native lấy từ `source` gốc của trade dict, lowercase); cấm tuyệt đối `dnse_ws` từ đường REST kể cả khi native rỗng (fallback `rest_native`); bridge fallback mặc định vẫn `rest` cho entry lịch sử thiếu field.
3. **Consumer name:** bỏ `os.getpid()` → `dnse_ws_bridge-{hostname}`; giữ XAUTOCLAIM; concurrency 4 cùng host dùng chung tên consumer là chấp nhận được nhờ upsert idempotent qua dedup_key — ghi nhận trong code comment ngắn.
4. **Log frames_skipped:** throttle ≤1/60s, chỉ in `sorted(data.keys())` + `msg_type`, tuyệt đối không in value.
5. **AC6 (B9, coordinator thực hiện):** audit duplicate ngày 22/12 bằng truy vấn đã kiểm chứng, xóa row trùng giữ `id` nhỏ nhất theo từng nhóm `(symbol,timestamp,price,volume,side,match_type)`, ghi số đã xóa vào gates của slice này ở B9 — worker B6 chỉ viết script/đoạn SQL vào evidence, không tự xóa dữ liệu thật khi test.
6. **Compose passthrough** (`DEPTH_CHART_WS_ENABLED`, `DEPTH_CHART_STALE_SECONDS`, `QUEUE_ROUTING_SPLIT_ENABLED`): worker KHÔNG sửa compose trong B6; coordinator thêm ở B9 cùng đợt deploy như tiền lệ S5b.

## Cổng tiếp theo

- B6 worker như trên: TDD fail-before trên VPS (kể cả mutation trả lại nhãn dnse_ws ở REST publish phải đỏ).
- B8: auditor1 `opencode/subq-savant-1.4-free#max` + auditor2 `opencode/nemotron-3.5-super-vl-free#xhigh` tự chạy lại; 0 blocker + 0 major mới merge. Verify live bằng `frames_trade > 0` + duplicate_groups của ngày mới = 0 sau deploy (B9).
