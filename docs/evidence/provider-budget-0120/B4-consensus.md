# B4 CONSENSUS — PROVIDER-BUDGET-0120 (S1)

> Ngày: 2026-12-17 · Coordinator: `opencode-go/muse-ember-1.1-free`
> Planner: `opencode-go/beam-contributor#max` · Coder: `opencode-go/iceman-contributor-free` (highest-variant: none-available)
> Auditors B3: `opencode-go/subq-savant-1.4-free#max`, `opencode/subq-savant-1.4-free#max` (độc lập theo provider/slot).

## Verdict B3

| Vòng | subq-go | subq |
|---|---|---|
| 1 | NEED_REVISION (O1-O3, R1-R11) | NEED_REVISION (8 major, 13 minor) |
| 2 | NEED_REVISION (N1-N3) | NEED_REVISION (N1-N4) |
| 3 | NEED_REVISION (1 major M1) | AGREE + R1-R10 |

Plan: `e656bb7b1` → `c2b19657f` → `dc7adbe1e`. Đã đạt LIMIT 3 vòng sửa plan.
Cổng B4 → B6: **ĐẠT CÓ WAIVER** — 1 auditor AGREE (0 blocker/0 major); auditor còn lại chỉ còn 1 major M1 (fix 1 dòng) mà cả hai auditor cùng chỉ ra; coordinator waiver M1 + reservation vào B6 kèm test bắt buộc (đúng đề xuất của auditor: không cần vòng B3 thứ 4).

## Waiver có điều kiện cho CODER (bắt buộc đóng ở B6, kèm test)

- **M1/R10 [BẮT BUỘC]**: TTL rate key KHÔNG được set-on-create. `EXPIRE KEYS[1]` mỗi lần acquire (rate key), giữ set-on-create cho day key. Test: acquire 2 lần cách nhau > TTL giả lập (inject TIME) → tokens không bị reset về capacity.
- **R1/m6**: AC1 control phải tính reserve (1 thread normal ở B=10, reserve 35% chỉ ~6/10 True) — sửa kỳ vọng hoặc assert theo công thức.
- **R2/m6**: AC4 burst 2 / reserve 0 theo luật `>` chỉ 1 True → sửa kỳ vọng.
- **R3**: priority §5 vs §6 mâu thuẫn → chốt 1 bảng.
- **R4**: `ProviderBudgetExhausted` phải có file:line cụ thể ở adapter + task retry + test phía task.
- **R7**: AC9 phải phân biệt được xanh do quota hay do rate (assert counter day cụ thể).
- **R8**: AC10 không thể FAIL → thiết kế lại hoặc ghi CHƯA CHẠY (L-G02).
- **R9**: testing override dùng chung flag production → ghi rõ rủi ro + guard.
- **m9**: sub-bucket ohlc/meta chưa có traffic; tổng 532 > 500 → chỉnh số cho nhất quán.
- Reset `_LOCAL_BUCKETS` trong test; định nghĩa `window_seconds`; precedence TESTING vs presence-check.
