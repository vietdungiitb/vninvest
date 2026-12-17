# B4 CONSENSUS — INGEST-VCI-FIRST-1216 (đọc: INTRADAY-VCI-FIRST-1216)

> Ngày: 2026-12-17 · Coordinator: `opencode-go/muse-ember-1.1-free`
> Planner: `opencode-go/beam-contributor#max` · Coder: `opencode-go/iceman-contributor-free` (highest-variant: none-available)
> Auditors: `opencode-go/subq-savant-1.4-free#max` (ghế 1), `opencode/iceman-free` (ghế 2)
> Owner waiver: vượt LIMIT 3/3 → B3 vòng 4 (duyệt trực tiếp 17/12).

## Verdict B3

| Vòng | Auditor | Verdict | File | Commit |
|---|---|---|---|---|
| 1 | subq-go | NEED_REVISION (O1-O12) | `B3-subq-go.md` | `dfb9004da` |
| 1 | iceman | NEED_REVISION (O1-O4) | `B3-iceman.md` | `61a0dbd49` |
| 2 | subq-go | NEED_REVISION (O4/O7/R1-R4) | `B3-subq-go-r2.md` | `249d8e7b7` |
| 2 | iceman | NEED_REVISION (O1-O4/N1) | `B3-iceman-r2.md` | `9cb234837` |
| 3 | subq-go | NEED_REVISION (N1/N2) | `B3-subq-go-r3.md` | `118cdf40b` |
| 3 | iceman | AGREE + reservations | `B3-iceman-r3.md` | `dc5388fd7` |
| 4 | subq-go | NEED_REVISION (N7/N8 — cả 2 đề xuất waiver cho coder) | `B3-subq-go-r4.md` | `87168e9df` |
| 4 | iceman | AGREE (reservation B4: F1 import-path) | `B3-iceman-r4.md` | `f1b3f1a99` |

Plan audit: `26f63f9f` → `b9c3a1ab` → `3df0a8db` → `dde9fd22`.
Cổng B4 → B6: **ĐẠT có điều kiện** — cả 2 auditor cùng kết luận N7/N8 đóng được bằng sửa nhỏ ở B6; coordinator waiver 2 điều kiện đó vào B6, không vòng 5. Mọi điểm khác đã AGREE/đóng.

## Waiver có điều kiện cho CODER (phải đóng TRƯỚC khi xin B8)

### N7 [BẮT BUỘC] — tránh circular import
Helpers circuit per-provider KHÔNG được định nghĩa trong `data_ingest.tasks` rồi import ngược từ adapter (`tasks.py:27-31` đã import adapter top-level → ImportError). Chọn 1 trong 2:
- Đặt helpers trong `market_data/vnbroker_provider_health.py` (module này KHÔNG import adapter — auditor đã kiểm `:26-34`, `:88-91`) rồi re-export từ `tasks.py`; hoặc
- Local import bên trong `_fetch_intraday_frame` (không import top-level).
Coder phải ghi rõ lựa chọn + exit của lệnh import smoke trong evidence; test consumer phải chạy được.

### N8 [BẮT BUỘC] — frame rỗng KHÔNG được record provider failure
`vnbroker_adapter._fetch_intraday_frame` chỉ ghi provider-circuit failure trong nhánh `except`, KHÔNG ghi khi frame rỗng (ngoài giờ giao dịch). Lý do: TTL 24h (`tasks.py:131-132`) + warm beat 300s chạy 24/7 (`settings.py:778-782`) → 3 pass rỗng liên tiếp khóa provider 24h và tái tạo blackout. Phải có test `frame empty → record_provider_failure KHÔNG được gọi` + test `exception → record_provider_failure ĐƯỢC gọi`.

## Reservation khác giao coder B6/B7
- M1/F1: consumer runtime `_circuit_open_provider` trong adapter là thật (không record-only) — test consumer bắt buộc.
- M2: AC3 test patch đúng `get_active_config().data_source` (`vnbroker_adapter.py:231`).
- M3: verify KBS health row bằng `docker exec -w /app/src vninvest-core-api python manage.py shell -c ...`.
- N5: chốt đúng key fallback `'UNKNOWN'` vs key cũ trong pseudo-code; test exception chốt điểm raise sau khi có `resolved_source`.
- F2 (iceman): adapter record provider-circuit khi frame rỗng — XÓA theo N8; hydrate vẫn giữ rỗng không record (R2).
- F3: wording "attempt SAU" — coder/ghi evidence dùng từ trung lập "candidate kế tiếp trong cùng call" theo source `vnbroker_adapter.py:234-243`.

## Nghĩa vụ ghi nhận
- PR body + ledger Entry ghi: 3 vòng LIMIT + Owner waiver vòng 4; N7/N8 waiver có điều kiện vào B6; auditor ghế 2 là `opencode/iceman-free` thay slot `subq-opencode` hết quota (khác slot coder `iceman-go`, provider/slot rule của Owner 16/12).
- AC4/AC6 phụ thuộc cửa sổ giao dịch thật — ngoài giờ ghi CHƯA CHẠY (L-G02), không PASS giả.
- EOD DNSE kẹt queue (~6k/15k message) đã xếp non-goal/follow-up slice ops riêng.
