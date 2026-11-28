# BẰNG CHỨNG CỔNG S4 — REQ-BE-M05: Recovery command (CODE + UNIT TEST ONLY)

- **Ngày:** 2026-11-28 · **Branch:** `feat/m04-recovery-cmd` · **Base:** `origin/dev @ 7a227b810`
- **Claim:** `m04-recovery-cmd` (`5ba7446c3`, trước code) · **Owner Q2:** KHÔNG ghi/xóa staging cho tới khi duyệt dry-run + snapshot 4 bảng.

## 1. Phạm vi & hành vi

| File | Nội dung |
|---|---|
| `signal_intelligence/management/commands/recover_whale_auction_canonical.py` | **Mới** — cleanup idempotent `WhaleAlertCanonical`: `session_date < 2026-11-24`, `side ∈ {buy,sell}`, `alert__source_ref__startswith='whale_tick:'`, `executed_at` trong **14:30:01–14:59:59 ICT**. **Không dùng** `session_phase`/`match_type` (field không tồn tại). Xóa cả `UnifiedAlert` cha tránh orphan. `--dry-run` mặc định; chỉ xóa khi `--execute`; `--symbol` cho canary; `--chain` dispatch `backfill_intraday_tick_system` (Owner-gated) |
| `signal_intelligence/tests/test_recovery_auction_canonical.py` | **Mới** — 4 test: dry-run không xóa, idempotent (2 lần), `--symbol` filter, `--chain` chỉ dispatch khi yêu cầu (mock) |

> **Không** chạy command trên staging. Mọi test chạy DB tạm VPS. Không migration, không sửa runtime path đã đúng (`signal_intelligence/tasks.py:281-282`).

## 2. Fail-before / pass-after (VPS, DB tạm `s4_recovery_m04`)

| Lần | Kết quả |
|---|---|
| Fail-before (test-only) | `CommandError: Unknown command: 'recover_whale_auction_canonical'`, `Ran 3 tests`, `FAILED (errors=3)`, `TEST_EXIT=1` |
| Pass-after (có command) | `Ran 4 tests ... OK`, `TEST_EXIT=0` |

**Chống xanh giả:** assert số row cụ thể (4 → 3), assert row `bad` biến mất, assert lần 2 xóa 0, assert `mock_apply.call_count == 0` khi dry-run & `== 1` khi `--chain`. Có 3 control: row ATC sau cutoff, row CONTINUOUS trước cutoff, row `tick_session:` trước cutoff — đều phải sống.

## 3. Gate tĩnh & môi trường

| Gate | Kết quả |
|---|---|
| `py_compile` command + test | exit 0 |
| `node packages/web/scripts/check-multi-agent.mjs` | exit 0 (base `7a227b810`) |
| `node scripts/pre-push-gate.mjs` | chạy trước merge |
| BE test VPS | 4/4 OK, DB tạm dọn sau khi chạy |

## 4. `CHƯA CHẠY` / bị khóa

- **`--dry-run` trên staging thật** — chưa, chờ Owner + snapshot 4 bảng (`signal_intelligence_whalealertcanonical`, `market_serving_sessionfacts`, `market_serving_sessionfactsbucket`, `market_data_intraday_bar`).
- **`--execute` / `--chain` trên staging** — **CẤM** cho tới khi Owner duyệt output dry-run trên canary `VIC/FPT/VNM`.
- Probe I-1/I-4 sau backfill — chờ deploy + chạy thật.
- S6 reconciliation — chưa mở (làm cuối).

## 5. Kết luận

S4 đã có command + unit test, fail-before đỏ thật, pass-after xanh. **Không đụng dữ liệu staging**. Việc chạy recovery thật vẫn thuộc Owner (Q2).
