# Handoff 2026-11-28 — SSOT giá: ngừng đọc `DailyPrice.close` trực tiếp

- **Trạng thái**: `done` (code đã merge vào `dev` qua PR #625 · merge commit `d6161757d`).
- **Branch phiên**: `feat/stop-using-close` · claim `stop-using-close` = `done`.
- **Phạm vi**: 20 file BE/FE + migration merge `0017` + evidence; **không drop/rename cột `close`**, không đổi flag, không deploy staging.

## Kết quả + evidence

| Hạng mục | Kết quả |
|---|---|
| Contract | `adj_close` là giá hệ thống; `close` chỉ còn là fallback trong `market_data/pricing.py` (`effective_close`/`effective_ohlc`/`rebase_base_close`) |
| Consumer | Chart/ohlcv/NAV/trần-sàn/hệ số/technical/screener/advisory không đọc thẳng `close`; FE `chartAdapter.js` bỏ nhánh raw, scale O/H/L luôn theo factor |
| NAV S6 | Guard `deltas is not None → rebase_base_close` giữ value-preserving (`test_nav_basis_s6.py` 10000/12000) |
| Intraday | `hasAdjMetadata` tránh lọc rỗng payload `IntradayBar` (không có `adj_close`) |
| Gate | `pytest` 38 passed · FE vitest 5/5 · `pre-push-gate` 36 PASS sau merge · `tsc --noEmit` 0 lỗi |
| B8 audit | vòng 1 NEED_REVISION (4 objection) → đã sửa → re-audit **AGREE / 0 objection** |
| Ledger | Entry 698 (đổi số 695/696 sau khi merge `dev` để tránh duplicate); Entry 699 (bản rebase) |
| **CHƯA CHẠY** | BE DB-tests (`test_m5b_nav_adjusted.py`): `psycopg.ConnectionTimeout`, không có Postgres local |

Evidence: `docs/evidence/ssot-implementation/STOP_USING_CLOSE_REPORT_20261128.md` · `CLOSE_NULL_CONTRACT_20261128.md` · `BLOCKER_DROP_CLOSE_20261128.md`.

## Next steps / owner

1. Chạy BE DB-tests trên VPS staging (`bash scripts/deploy-staging.sh` rồi `--verify`, repo `/opt/vninvest`) — slice này không tự deploy.
2. Backfill ~930k dòng `adj_close=NULL` (Phase B): cần backup + so sánh 100 mã trước/sau, cột `close` giữ đến khi xong.
3. Sau backfill mới tính xoá cột `close` (đã có 3 vòng audit REJECT/NEED_REVISION — phải mở slice mới với inventory đầy đủ).
4. Reservation cũ đã đóng trong slice này; không còn blocker kỹ thuật cho việc dùng adjusted price ở mọi consumer.
