# B4 CONSENSUS — CREDENTIAL-SSOT-0121 (S5a)

> Ngày: 2026-12-17 · Coordinator: `opencode-go/muse-ember-1.1-free`
> Planner: `opencode/muse-ember-1.1-free#max` · Coder: `opencode-go/iceman-contributor-free` (highest-variant: none-available)
> Auditors B3: `opencode-go/beam-contributor#max` (R1-R5), `opencode-go/subq-savant-1.4-free#max` (R1-R9) — độc lập theo provider/slot (Owner 16/12).

## Verdict

| Vòng | Auditor | Verdict | File |
|---|---|---|---|
| 1 | beam | AGREE + R1-R5 | `B3-beam.md` (`21c521530`) |
| 1 | subq-go | AGREE + R1-R9 | `B3-subq-go.md` (`aee8fb0d6`) |

Plan: `e4462f93c`. Cổng B4 → B6: **ĐẠT** (2x AGREE, 0 blocker/major).

## Coordinator đóng TRƯỚC B6

- **R1/R5 (VALID_PURPOSES thiếu 'realtime')**: KHÔNG sửa config trong slice này (ngoài claim). Quyết định: resolver coi purpose là *preference*: (a) đọc per-purpose override nếu có trong JSON secrets; (b) nếu không, dùng key chung `client_id/client_secret` của SystemBrokerCredential BẤT KỂ allowed_purposes (log WARNING throttle 1 lần/phiên nếu purpose chưa nằm trong allowed_purposes, không log secret); (c) legacy fallback cuối. Ops sau deploy: cập nhật `allowed_purposes=['backfill','realtime']` trên row staging bằng django shell (ghi lệnh + verify vào evidence, chỉ metadata không secret).
- **R4 (identity block §0 lệch slot)**: planner đã ghi planner = muse; auditors thực tế là `opencode-go/beam-contributor#max` + `opencode-go/subq-savant-1.4-free#max`. Coder ghi chú đính chính trong gates.md.
- **R1 (subq-go, directive citation không verify được từ sandbox)**: coordinator XÁC NHẬN tài liệu directive TỒN TẠI trên máy coordinator (`C:\Users\vietd\.gemini\...`) và đã đọc; cho các citation không truy cập được thì dùng bản trong repo `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` làm tham chiếu thay thế.
- **R2 (baseline sha sai)**: gốc đúng là `origin/dev = 92d3126a5` (claim commit `38f0e429a` chỉ là commit local của branch, không ở remote — coder dùng 92d3126a5 cho baseline).
- **R3 (labels chưa tồn tại)**: AC5 chỉ dùng label/module TỒN TẠI tại HEAD; label mới thuộc chính slice này được phép nếu do coder tạo trong cùng slice.

## Giao coder đóng ở B6/B7

- **R4 subq-go [quan trọng]**: 2 assert cũ ghim purpose `'backfill'` cho realtime (`test_vnbroker_intraday_dnse_rt.py:99,:265`) phải cập nhật thành `'realtime'` (cấm giữ 'backfill' để test xanh); có test dương tính resolver nhận purpose realtime.
- **R2 beam**: chứng minh 2 trạng thái `get_secrets()` phân biệt được bằng test đọc log record (không chỉ kiểm log string), dương tính roundtrip.
- **R3 beam**: ghi rõ resolver không cache là chủ đích (1 query/symbol); nếu N+1 đo được thì ghi số vào evidence và đề xuất cache ở S1 (ngoài scope).
- **R5 beam + minor**: bổ sung AC còn thiếu (caplog sạch mọi nhánh; resolver gọi đúng 1 lần/symbol).
- **R7 subq-go**: runbook rotation Hệ B thêm bước quiesce (dừng api/worker/beat) + ma trận rollback partial re-encrypt.
- **R9 subq-go**: rollback = revert code (không migration, đủ); ghi rõ không có flag.
- Lessons: bổ sung L-M05, L-M07, L-T01 vào danh sách nếu plan chưa khai.
