# AUDIT — Phạm vi DNSE vs VCI/KBS (2026-11-30)

> Auditor: chuyên gia kỹ thuật thay Owner. Chỉ đọc code + trả lời; KHÔNG sửa runtime.
> Câu hỏi: DNSE ngoài backfill IntradayTick còn dùng được gì, có phối hợp với VCI/KBS không?

## 1. Tóm tắt 5 findings nghiêm trọng nhất (đọc đầu tiên)
1. DNSE **chỉ có 2 purpose** trong config mặc định: `backfill` + `signal` (`service_ops/domain_configs/broker.py:187-199`) — **không có daily history**.
2. Daily history **chỉ cho phép VCI/KBS** (`vnbroker_adapter.py:32` `_DAILY_HISTORY_ALLOWED_SOURCES = ('VCI','KBS')`) — DNSE bị loại.
3. Realtime price board dùng VCI/KBS; DNSE nằm trong roster source (`:31`) nhưng **config routing `snapshot` đang trỏ SSI** (`broker.py:194-197`), không phải DNSE.
4. DNSE + VCI/KBS **bổ trợ, không thay thế**: DNSE cho tape tick (side/aggressor), VCI/KBS cho giá/OHLCV + fundamentals. Coverage = `tick_shares / DailyPrice.volume` → cần cả hai.
5. Muốn mở rộng DNSE sang purpose mới phải sửa `purpose_allowlist` + **test fail-before** — không tự thêm trong lúc backfill đang chạy.

## 2. Nguồn đã đọc
`service_ops/domain_configs/broker.py:120-199` · `service_ops/broker_runtime.py:73-75` · `market_data/vnbroker_adapter.py:31-33,120-131,306-349,467-789,928,968,1022-1136,1138,1215,1422` · `data_ingest/tasks.py:2475-2495,2506-2607,2755-2922`.

## 3. Bản đồ năng lực (file:line)

| Năng lực | Provider | Bằng chứng |
|---|---|---|
| Intraday **tape history** (tick side/aggressor) | **DNSE độc quyền** | `vnbroker_adapter.py:1022-1136` (`DNSEQuote.intraday(get_all=True)`) · `tasks.py:2480-2495` fail-closed về DNSE |
| Purpose routing | DNSE = `backfill`, `signal` · SSI = `snapshot` · TCBS dự phòng | `broker.py:187-199` |
| **Daily history** OHLCV | **VCI/KBS** (DNSE bị loại) | `vnbroader_adapter.py:32-33` · `fetch_daily_history:680-789` |
| Realtime price board snapshot | VCI/KBS (fallback VCI) | `fetch_price_board_snapshots_batch:560` · `_resolve_realtime_source:306-319` · `:31` roster có DNSE nhưng config snapshot=SSI |
| Listing symbols / nhóm mã | KBS → VCI → TCBS | `fetch_listing_symbols:789` · `fetch_symbol_group_members:840` · `_PROVIDER_SYNC_ORDER:1422` |
| Company info / financials | **KBS** | `fetch_company_info:1138` · `fetch_company_financials:1215` |
| Intraday OHLCV (bar 1H…) | VCI/KBS | `fetch_intraday_ohlcv:928` |
| Realtime tape cache (Redis 5p, DB fallback) | internal cache, nguồn gốc DNSE | `fetch_intraday_tape:968-1020` |

## 4. Luồng dữ liệu đã trace (use-case thực)
`DNSE tape` → `backfill_intraday_tick_system` (`tasks.py:2506`, bulk_create `:2604`) → `IntradayTick` → `backfill_session_facts_buckets` → `SessionFactsBucket.coverage_ratio = tick_shares / DailyPrice.volume` (DailyPrice từ **VCI/KBS** `fetch_daily_history:680`). ⇒ **Cần cả hai nhà cung cấp**; VCI/KBS không có tape, DNSE không có daily history.

## 5. CONTRADICTIONS
| Doc/ý nghĩ | Code thật | Tác động |
|---|---|---|
| "DNSE thay được VCI/KBS" | `_DAILY_HISTORY_ALLOWED_SOURCES` chỉ VCI/KBS (`:32`) | Không thay được daily history |
| "Dùng KBS/VCI backfill tick" | `_resolve_system_backfill_provider` fail-closed về DNSE (`tasks.py:2480-2495`) | Mọi provider khác bị ép về DNSE |
| "Config snapshot dùng DNSE" | default `snapshot` = SSI (`broker.py:194-197`) | Realtime price board không đi DNSE |

## 6. Findings
| ID | Loại/Mức | file:line | Thực tế | Đề xuất |
|---|---|---|---|---|
| F1 | GAP P2 | `broker.py:187-199` | DNSE chỉ 2 purpose | Muốn mở `signal`→ kiểm chứng consumer trước, test fail-before |
| F2 | RISK P2 | `vnbroker_adapter.py:32` | Daily history loại DNSE | Không cố đưa DNSE vào; giữ VCI/KBS |
| F3 | GAP P2 | `broker.py:194-197` vs `:31` | DNSE có trong source roster nhưng không có route | Nếu muốn realtime DNSE ⇒ đổi config + probe riêng |
| F4 | INFO | `tasks.py:2755-2922` | Orchestrator quarterly đã là cơ chế rate-limit (countdown + 20/m + retry) | Dùng cho wave sau, không viết lại |

## 7. Câu trả lời trực tiếp
- **DNSE dùng được**: (1) backfill IntradayTick [đang chạy], (2) `signal` — tape realtime phục vụ phát hiện tín hiệu (cần xác nhận consumer hiện có trước khi bật).
- **Phối hợp VCI/KBS**: có, và thực tế là **bắt buộc** — VCI/KBS cung cấp DailyPrice để tính coverage, DNSE cung cấp tick. Ngoài ra VCI/KBS đảm nhiệm daily history, realtime price board, listing/nhóm mã, company info/financials.
- **Không dùng được**: DNSE thay VCI/KBS cho daily history (code cấm), KBS/VCI thay DNSE cho tape (code fail-closed).

## 8. Quality gates / Câu hỏi / Overall
- Gate: KHÔNG chạy (doc-only, KHÔNG đụng runtime lúc wave backfill đang chạy).
- Câu hỏi cho Owner: có muốn bật `signal` cho DNSE không? Có muốn đổi route `snapshot` từ SSI sang VCI/DNSE không? (hai việc này đều cần PR riêng).
- Overall: implementable; không blocker; **không mở rộng scope trong phiên backfill này** (D-10).

---
*Ghi theo documentation-evidence-rule · 2026-11-30 · không sửa runtime.*
