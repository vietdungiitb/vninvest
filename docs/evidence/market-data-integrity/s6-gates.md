# BẰNG CHỨNG CỔNG S6 — REQ-BE-M09/10: Reconciliation 6 bất biến

- **Ngày:** 2026-11-29 · **Branch:** `feat/m06-reconciliation` · **Base:** `origin/dev @ 0dc3fc116`
- **Claim:** `m06-reconciliation` (trước code) · **Owner:** S6 cuối, code + unit test, không deploy staging.

## 1. Thay đổi

| File | Nội dung |
|---|---|
| `market_serving/reconciliation.py` (mới) | `check_invariants(payload)` thuần: I-1 bảo toàn khối lượng (whale ≤ market ≤ bar×1.02), I-2 parity DailyPrice ±5%, I-3 0 aggressor ATC, I-4 skew 5 phiên ≤85%, I-5 unit ±1%, I-6 không zero-fill trước `coverage_from` |
| `market_serving/reconciliation_tasks.py` (mới) | `_build_payload` (doc DB), task `reconcile_market_data_invariants` + wrapper daily; ghi `data_quality`/`coverage_ratio` vào `GlobalSymbolCoverage.detail`; SOC alert qua `ops_audit.AuditEvent` |
| `market_serving/tasks.py` | export task + `_notify_soc` |
| `vninvest_core/settings.py` | beat `reconcile-market-data-invariants-1515` — `crontab(hour=15, minute=15, day_of_week='1-5')` |
| `market_serving/views.py` | `data_quality` từ `GlobalSymbolCoverage.detail` thay vì hard-code `verified` |
| test mới 11 case | 6 invariant + clean control + task degraded/SOC + AuditEvent thật + empty payload fail-closed + I-2 paired-date regression |

## 2. Fail-before / pass-after (VPS, DB tạm)

| Lần | Kết quả |
|---|---|
| Fail-before | `ModuleNotFoundError: No module named 'market_serving.reconciliation'` (test import) → `FAILED`, `TEST_EXIT=1` |
| Pass-after bản cuối | `Ran 11 tests ... OK`, `TEST_EXIT=0` |

## 3. Sửa theo re-audit v1 (`S6_REAUDIT.md`, `NEED_REVISION`)

| ID | Mức | Fix |
|---|---|---|
| R1 | P0 | I-3 dùng **cùng `_atc_window` ICT** với S4 (trước lọc `14<=hour<=15` UTC ⇒ giao rỗng) |
| R2 | P0 | I-2 lấy `DailyPrice` gần nhất ≤ session_date (beat 15:15 chạy trước backfill 17:05) |
| R3 | P1 | `sell_ratios_5d` tính từ 5 phiên `WhaleAlertCanonical` thật (trước hard-code `[]`) |
| R4 | P1 | Payload rỗng → `data_quality != verified` + vi phạm `I-0` (fail-closed) |
| R5 | P1 | SOC alert = `ops_audit.AuditEvent(resource_type='soc_alert')`; API CVD đọc `data_quality` từ coverage detail |
| N1 | P1 (v2) | I-2 dùng cặp `(DailyPrice, bar volume)` **cùng ngày tham chiếu** — tránh so volume hôm nay với daily hôm qua |

## 4. Gate

| Gate | Kết quả |
|---|---|
| `py_compile` 5 file | exit 0 |
| `check-multi-agent` | exit 0 |
| `pre-push-gate` | 36 PASS / 0 FAIL |
| `check-system-design --check` | SACH — 50 beat entries |
| BE test VPS | 9/9 OK, DB tạm dọn sau khi chạy |

## 5. `CHƯA CHẠY`

- Deploy staging / chạy beat thật 15:15 — chờ Owner (Q8).
- Snapshot + dry-run S4 trên staging — vẫn khóa Q2.

## 6. Kết luận

S6 hoàn tất chuỗi master plan ở mức code + unit test. Mọi thao tác ghi trên staging (S4 recovery, S6 beat) vẫn chờ Owner.
