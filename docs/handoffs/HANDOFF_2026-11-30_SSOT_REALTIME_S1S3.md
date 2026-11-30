# Handoff 2026-11-30 — SSOT giá + realtime price S1/S2/S3

- **Phạm vi/ngày**: 2026-11-29 → 2026-11-30. Kết thúc phiên lúc `dev @ 5ef804c26` (sau PR #689).
- **Trạng thái**: `done` cho SSOT price + realtime S1/S2/S3. Còn `in-progress/owner` cho ticket ops backpressure, worker cadence, long-run quota.
- **Lessons áp dụng**: [L-001, L-002, L-005, L-V01, L-V02, L-V04, L-M02]. Check checklist: worktree riêng từ `origin/dev` (`wt/realtime-price-s1s2`, `wt/realtime-s3`) · claim/branch khớp · hook cài · `check-multi-agent` PASS · fail-before thật · audit B3/B8 độc lập · evidence thành file · không đụng WIP của agent khác ở cây chính.

## 1. Đã xong (có bằng chứng)

| Việc | Evidence | Kết quả |
|---|---|---|
| Xoá cột `close`, `adj_close` SSOT | PR #643/#650/#651 · Entry 713–717 | `information_schema` không còn `close`; payload vẫn trả key `close` nhưng lấy từ `adj_close`; backup `market_data_close_backup_final_20261129` |
| Bỏ key `close` khỏi payload | PR #650/#651 · Entry 721/722 | grep scope `PAYLOAD_KEY close = 0`; full vitest 1391/0/0 |
| Đóng 18 FE test pre-existing | PR #679 · Entry 739 | 1373/18/3 → **1391 passed / 0 failed**, tsc 0, gate 36 |
| Điều tra giá realtime đứng im | DIAG + review · Entry 740 | Root cause: KBS circuit open → `return {}` → DailyPrice → `stale=False`; **không phải banner lọc phiên** |
| S1 lọc symbol gốc | PR #684 · Entry 741/742 | `re.fullmatch`, 1.942 → 1.498 giữ / 444 bỏ, 0 mã StockProfile cắt; VCI sau lọc 1497/1498 |
| S2 stale/market_status trung thực | PR #684/#685 · Entry 741/742 | DB-test 6/6; probe `live=0` → `stale=True/closed`, có live → `False/open` |
| S3 fallback provider (có điều kiện) | PR #686/#687 · Entry 743/744 | Probe điều kiện xong mới ship; cap 2 attempt, DNSE/SSI override VCI, skip không mark failure; staging KBS mở giả → VCI 1 result / 2.29s |
| S4 tier + fallback lặp | PR #688 · Entry 745 | Tier selector đúng (hot 79/warm 1863/cold 0), backpressure là guard thiết kế; 3 fallback 3/3, 2.59→0.51→0.51s |
| Probe trong giờ giao dịch | PR #689 · Entry 746 | 14:42–14:54 ICT: provider 12250→12200, `materialize` → DB+HTTP 12200; T0+4p vẫn 12200 vì provider vẫn 12200 |

Gate chung: `pre-push-gate` **36 PASS** mỗi PR; `check-multi-agent` PASS; `makemigrations --check` sạch; B3/B8 audit **PASS** (có 3 vòng NEED_REVISION ở S1/S2, 2 vòng ở S3 — đều đóng).

## 2. CHƯA CHẠY / reservation (không báo PASS)

1. **Worker tự đổi giá** khi provider biến động trong lúc không can thiệp — mới chỉ chứng minh luồng truyền khi gọi `materialize` thủ công; T0+4p provider đứng giá nên không có biến động để quan sát.
2. **Long-run quota fallback** — mới 3 lần short-run (Entry 745), không suy ra ổn định dài hạn.
3. **Queue backpressure** `realtime_prefetch depth≈1900 > max 20` → hot/warm bị skip dispatch. Guard chạy đúng thiết kế; tăng throughput là ticket ops, cần Owner chốt.
4. HTTP endpoint auth probe đã chạy 200 (`/realtime/ticker/TPB/`, `/tickers/?symbols=TPB`) — chỉ ghi rõ để không lặp lại.

## 3. Next steps / owner

- **Owner ops**: quyết định dọn backlog `realtime_prefetch` (tăng consumer / chỉnh max depth / dọn queue) — không gộp vào slice code.
- **Agent kế**: nếu muốn đóng reservation (1), dựng probe tự động chờ provider đổi giá rồi đo snapshot trong 1 chu kỳ worker (không can thiệp thủ công); ghi `CHƯA CHẠY` nếu provider không đổi.
- **Không làm tiếp trong phiên này**: S4 code, fallback long-run, sửa FE (badge đã có tại `StockDetailHeader.js:87`), đụng WIP `feat/broker-config-r1` ở cây chính.

## 4. Điểm vào tài liệu

- `docs/CODE_CHANGE_AUDIT_LEDGER.md` Entry **681–746** (mục lục cuối file).
- `docs/evidence/ssot-implementation/`: `FINAL_*`, `CLOSE_NULL_CONTRACT_*`, `REPORT_DROP_CLOSE_FINAL_*`, `VERIFY_DROP_CLOSE_KEY_*`, `DIAG_REALTIME_PRICE_FROZEN_*`, `REVIEW_REALTIME_PRICE_FROZEN_*`, `PLAN_REALTIME_S1S2_*`, `PLAN_REALTIME_S3_*`, `VERIFY_REALTIME_S1S2_*`, `VERIFY_REALTIME_S3_*`, `VERIFY_S4_TIER_AND_FALLBACK_REPEAT_*`, `VERIFY_MARKET_HOURS_PROBE_*`.
- Handoff trước đó: `docs/handoffs/HANDOFF_2026-11-30_SESSION_CLOSE.md` (tech leader — khác phạm vi, giữ cả hai để truy vết).
