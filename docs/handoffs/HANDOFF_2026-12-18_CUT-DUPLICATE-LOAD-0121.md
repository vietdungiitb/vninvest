# HANDOFF 2026-12-18 — CUT-DUPLICATE-LOAD-0121 (S6)

## (a) Trạng thái đạt được

- PR **#739 merged** vào `dev` = `d2f4b7ade`; deploy staging exit 0 (sha + code-presence `_session_allows` + health ok); ledger Entry 772.
- Gate ngoài phiên cho 3 đường 24/7 (price-board, warm intraday, materializer live REST — giữ DailyPrice fallback EOD); lookback realtime_price gộp 1 call `today-30d`; flags độc lập theo công thức `not enabled OR window_open`; manual `?force=true` xuyên tới materializer.
- B8: hy4 NEED_REVISION (M1) → fix test-only → subq-go AGREE trên HEAD mới, batch đối chiếu baseline giống hệt tập fail (8F+1E).
- AC5b sau deploy đo được: ngoài phiên 15:08 ICT, delta 130s cùng cửa sổ 1h = +0 trên cả `KBS:realtime_price:empty` và `VCI:daily:success`.

## (b) Việc dở + lệnh tái hiện

1. **% giảm AC5b CHƯA XÁC MINH**: baseline ngoài phiên trước merge chưa kịp đo (cửa sổ 1h chỉ giữ 1 giờ). Đo bổ sung: so rate ngoài phiên hiện tại (≈0/h) với tải suy từ beat schedule cũ (price-board ~1.942 mã/180s + warm 300s + materialize 60s) và ghi rõ là ước lượng từ lịch, không phải đo baseline.
2. **Reservation B8**: thiếu test lock cho shard gate mới (đã probe tay `skipped_offhours`), thiếu test view `?force=true`, truth table flag 4/8 tổ hợp, nhánh skip ở views không set `finished_at`.
3. **Baseline còn đỏ pre-existing**: batch affected 8F+1E (test_tasks/test_views…) có từ trước slice — cần slice dọn riêng, không thuộc S6.
4. Đo lại metrics ngoài phiên bất kỳ lúc nào: đọc `core:1:metrics:provider:*:1h` trong Redis db3 tại 2 mốc cách ≥120s, kiểm `ttl2<ttl1` và delta.

## (c) Blocker cần Owner

- Không blocker. Lưu ý vận hành: KBS/DNSE chưa xác minh được range 30d (KBS timeout từ VPS như cũ, DNSE unsupported trên path adapter) — nếu một provider thật sự từ chối range dài, realtime_price của provider đó sẽ rỗng thay vì fallback lookback cũ; theo dõi metrics `empty` sau deploy vài phiên.

## (d) Bài học mới

- Gate "trước mọi DB call" làm kẹt `ServiceRunLog` ở `queued` — gate phải đặt sau khi tạo log và đóng log `skipped` tường minh; manual force phải có đường xuyên thật view→task→materializer, không đặt trên route đã decommission.
- Thêm kwarg additive vào hàm dùng chung sẽ làm đỏ mọi assertion `assert_called_once_with` cũ — grep toàn repo signature-call trước khi chốt test.
- Đo fixed-window 1h tại 2 mốc tùy ý luôn ra "window đã reset" — phải delta trong cùng cửa sổ + assert ttl giảm.
- Auditor chết quota giữa chừng: thay bằng slot Go còn quota, giữ nguyên worktree/HEAD, không tính vào vòng lỗi.

## (e) File/branch/worktree còn lại + claim

- Worktree `D:\Mujoco Projects\wt\cut-duplicate-load-0121` → gỡ sau commit B9 (file untracked `B8-deepseek.md` dở dang của auditor hết quota sẽ bị xóa cùng worktree — không commit verdict chưa hoàn thành).
- CAS claim `CUT-DUPLICATE-LOAD-0121` → `claim:close` sau commit này; legacy CLAIMS row → `done`.

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| RED VPS | exit 1 | lookback 4!=1 + ImportError helper |
| Targeted mới 14 | exit 0 | coder + B8 tự chạy lại |
| Regression batch 49 (legacy) | 8F+1E = baseline | tập fail giống hệt sau fix M1 |
| Mutation lookback/gate | đỏ đúng mục tiêu | |
| manage.py check | exit 0 | |
| Pre-push gate | SKIP có waiver | gate frontend/docs-sinh ngoài diff |
| Deploy staging + verify | exit 0 | `d2f4b7ade` |
| AC5b sau deploy ngoài phiên | delta +0/130s | % giảm CHƯA XÁC MINH (thiếu baseline trước merge) |
