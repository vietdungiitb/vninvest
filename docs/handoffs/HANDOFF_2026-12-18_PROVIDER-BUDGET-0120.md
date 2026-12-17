# HANDOFF 2026-12-18 — PROVIDER-BUDGET-0120 (S1)

## (a) Trạng thái đạt được

- PR **#737 merged** vào `dev` = `064f2842`; deploy staging verify PASS; ledger Entry 770.
- `provider_budget.py`: Lua atomic rate+day quota, sub-bucket DNSE trades/ohlc/meta, reserve 35% realtime, Redis singleton timeout + local cap fallback, kill-switch `PROVIDER_BUDGET_ENABLED`.
- Seed command `--dry-run/--force`, idempotent, deep-merge; đã APPLIED trên staging 03:01 ICT 18/12 và verify:
  - DNSE 500 rpm/burst 80; trades 120/20 reserve 33; ohlc 400/60; meta 12/5; VCI 240/40; KBS 180/30; reserve 35%.
  - Redis `core:1:budget:vci` = hash {tokens: 39, last, TTL 120s}; `core:1:budget:kbs` tồn tại.
- B8 AGREE x2 (0 blocker/major); 2 major F1-F3 đã đóng với mutation test thật (revert M1 → test đỏ; seed chạy thật dry-run/force/idempotent).

## (b) Việc dở + lệnh tái hiện

1. **AC10 latency p95** trước/sau budget: CHƯA CHẠY. Đo khi có cửa sổ giao dịch:
   `docker exec -w /app/src vninvest-core-api python manage.py shell -c "from market_data.provider_budget import acquire; import time; t=time.perf_counter(); [acquire('VCI','daily') for _ in range(50)]; print('avg_ms', (time.perf_counter()-t)*1000/50)"`
2. **Full 3-app suite không ép env** sau B8-fix: auditors chạy từng phần (market_data không env: 24 pre-existing; data_ingest 19/2 pre-existing); một phiên chạy đủ cả 3 app sạch chưa có.
3. **Sub-bucket tổng số**: trades 120 + ohlc 400 + meta 12 = 532 > DNSE tổng 500 (budget tổng là trần chung nên không vượt thật, nhưng số khai báo nên chỉnh cho nhất quán khi S0 có dữ liệu đo).
4. Đo request thật theo provider từ metrics S0: `docker exec vninvest-core-redis redis-cli -n 3 --scan --pattern "core:1:metrics:provider:*"` + GET theo giờ.

## (c) Blocker cần Owner

- Không blocker. Cần quyết: (i) ưu tiên xử lý backlog queue (46k/6-7k/15k) trước khi thêm tải; (ii) có mua gói DNSE trả phí không (directive Q3 defer); (iii) KBS mở chặn IP hay tiếp tục VCI/DNSE.

## (d) Bài học mới

- "Test xanh vô điều kiện" lặp lại 2 lần trong ngày (AC3e price-board, retry R4) — test phải gọi đúng chữ ký/seam thật và có khả năng đỏ; mutation test (revert tính năng rồi chạy test) là cách chứng minh mạnh nhất.
- Seed/config ghi vào DB staging phải chạy dry-run trước và có verify đọc lại; lỗi `updated_by` chỉ lộ khi chạy thật, không lộ khi test cũ.
- Revision plan chỉ append gây 2 nguồn sự thật (N1) — luôn sửa thân plan.

## (e) File/branch/worktree còn lại + claim

- Worktree `D:\Mujoco Projects\wt\provider-budget-0120` (branch `feat/provider-budget-0120`) → gỡ sau commit B9 này.
- CAS claim `PROVIDER-BUDGET-0120` → `claim:close` sau commit này; legacy CLAIMS row → `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED VPS | exit 1 (đúng kỳ vọng) | ImportError module mới |
| Targeted GREEN VPS | exit 0 | 37/37 OK |
| Full market_data không env | exit 1 | 24 pre-existing, 6 env-pollution đã hết |
| check-experiment-env / normalize-eol / manage.py check / makemigrations --check | exit 0 | |
| Pre-push gate | SKIP có waiver | `SKIP_PRE_PUSH_GATE=1` (L-M07) |
| Deploy + verify staging | exit 0 / PASS | `064f2842` |
| Seed dry-run/force/idempotent | PASS | NOOP khi chạy lại |
| Verify Redis budget keys | PASS | `core:1:budget:vci` tokens=39 TTL=120 |
| AC10 latency | CHƯA CHẠY | đo trong giờ giao dịch |
