# B4 CONSENSUS — INTRADAY-DNSE-RT-1217

> Ngày: 2026-12-17 · Coordinator: `opencode-go/muse-ember-1.1-free`
> Planner: `opencode-go/beam-contributor#max`
> Coder: `opencode-go/iceman-contributor-free` (highest-variant: none-available)
> Auditors: `opencode-go/subq-savant-1.4-free#max`, `opencode/muse-ember-1.1-free#max`
> Độc lập theo provider/slot (Owner directive 2026-12-16).

## Verdict B3

| Vòng | Auditor | Verdict | File |
|---|---|---|---|
| 1 | subq-go | NEED_REVISION (O1-O6, m1-m6) | `B3_RT_subq-go.md` (`a9afd9e25`) |
| 1 | muse | NEED_REVISION (O1-O9) | `B3_RT_muse.md` (`3adcc6f3f`) |
| 2 | subq-go | AGREE + R1-R5 | `B3_RT_subq-go-r2.md` (`ab8c8b619`) |
| 2 | muse | AGREE + reservation (O5 factory, N1-N10) | `B3_RT_muse-r2.md` (`2e6200fe4`) |

Plan: `ee55de861` → revision `f0722317f`. Cổng B4 → B6: **ĐẠT** (2x AGREE, 0 blocker/major).

## Quyết định của coordinator cho các reservation

### D1. SSOT import point (muse O5 + subq-go R3) — coder đóng ở B6
Hai auditor cùng đề xuất phương án tối thiểu: **factory nội bộ một điểm import**.
- Coder tạo `_dnse_quote(symbol, *, api_key=None, api_secret=None)` trong `market_data/vnbroker_adapter.py`; `DNSEQuote` CHỈ được import/khởi tạo trong factory này.
- `fetch_intraday_tape_history` và `_fetch_intraday_frame` đều dùng factory.
- Comment SSOT (`vnbroker_adapter.py:1121-1125`, `:1221-1222`) được cập nhật đúng sự thật mới: "factory `_dnse_quote` là điểm duy nhất được import DNSEQuote".
- Gate: `grep -rn "DNSEQuote" packages/core/backend/src --include=*.py` cho đúng 1 điểm import (trong factory) + test/patch dùng seam `market_data.vnbroker_adapter._dnse_quote`.
- Không mở rộng `fetch_intraday_tape_history` (bị bác bỏ bởi cả planner và 2 auditor với lý do contract normalize + DailyPrice/ref_close).

### D2. `_RateLimitWatcher` (subq-go R2) — coder đóng ở B6
- Bọc lệnh DNSE realtime bằng `_RateLimitWatcher` (giống `fetch_intraday_tape_history` :1252-1269): nếu watcher triggered sau call → xử lý như rate-limit (swallow + record failure rate_limited=True + fallback VCI/KBS, không retry, không log secret).
- Lý do: `DNSERateLimitError` có thể bị nuốt ở `vnbroker lib quote.py:470-479` → frame cụt trả về như thành công.
- Test: patch `_dnse_quote` trả object intraday ghi log 'rate limit' → assert hành vi rate-limit (không phải success).

### D3. Seam test (subq-go R1) — coder đóng ở B6
- Seam duy nhất cho test là `market_data.vnbroker_adapter._dnse_quote`. Test assert `quote_obj.intraday` được gọi với `order='desc'`, `get_all=False`, `date=today`.
- Không patch 2 nơi khác nhau trong cùng AC.

### D4. `today_str` + env default (subq-go R4) — coder đóng ở B6
- `today_str = timezone.localdate().isoformat()` (Django TIME_ZONE Asia/Ho_Chi_Minh), không dùng `date.today()` trần.
- Kill-switch: `INTRADAY_DNSE_RT_ENABLED` default `true` (DNSE realtime là mục tiêu); đặt `false` để tắt khẩn cấp; pseudocode và test phải đọc/assert flag này (không chỉ ghi prose).

### D5. Fail-before hợp lệ (subq-go R5) — coder đóng ở B6
- Chỉ dùng test signature (`order='desc'`), credential-seam, và skip-khi-thiếu-credential làm bằng chứng fail-before đỏ-trên-code-cũ. Test guard empty-frame/rate-limit có thể xanh trên code cũ → ghi nhận là guard test, không claim fail-before.

### D6. Quota/MAX_PAGES (muse O4 + N2) — coder đóng ở B6
- Định nghĩa công thức rõ trong plan/code: `pages ≈ ceil(ticks_ngày / page_size)`; với `page_size` mặc định và trần DNSE trades 10k request/h dùng chung backfill `rate_limit='20/m'` → `MAX_PAGES` env default an toàn (đề xuất 20) + log khi chạm trần.
- Kill-switch/MAX_PAGES phải xuất hiện trong pseudocode §7.1 + test (không chỉ prose).

## Reservation giao B8
- Nộp evidence: grep đúng 1 import DNSEQuote; log sentinel rate-limit; teardown VPS có `cd /opt/vninvest`; label `test_vnbroker_adapter_circuit_fallback` trong lệnh test; bảng quota có định nghĩa biến.
- Không sửa source ngoài scope: chỉ `vnbroker_adapter.py` + tests + (nếu cần) comment SSOT.
