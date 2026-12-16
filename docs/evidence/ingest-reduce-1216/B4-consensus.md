# B4 CONSENSUS — INGEST-REDUCE-1216

> Ngày: 2026-12-16 · Coordinator: `opencode-go/muse-ember-1.1-free`
> Planner: `opencode-go/beam-contributor#max` · Coder: `opencode/big-pickle` (highest-variant: none-available)
> Auditors: `opencode-go/subq-savant-1.4-free#max`, `opencode/deepseek-v4.1-flash-free#max`

## Verdict B3

| Vòng | Auditor | Verdict | File | Commit |
|---|---|---|---|---|
| 1 | subq | NEED_REVISION (O1-O5) | `B3-subq.md` | `666fef669` |
| 1 | deepseek | NEED_REVISION (O1-O8) | `B3-deepseek.md` | `211add380` |
| 2 | subq | AGREE + R1-R4 reservations | `B3-subq-r2.md` | `64b285371` |
| 2 | deepseek | AGREE + R1-R3 reservations (Minor) | `B3-deepseek-r2.md` | `a02f67d11` |

Plan được audit: gốc `892e830bd` -> revision vòng 1 `243b29a95` -> errata B4 (commit này).
Cổng B4 -> B6: **ĐẠT** (2x AGREE, 0 Major mở). Errata dưới đây chỉ áp đúng
correction mà auditor đã prescribe trong reservation; không đổi scope.

## Quyết định theo reservation

### Subq R1 [bắt buộc] — AC4 mâu thuẫn success vs partial: ĐÓNG ở errata plan
Chấp nhận `ServiceRunLog.status` ∈ {`success`, `partial`} (`tasks.py:2148,2189`
đặt `partial` khi có bất kỳ failure), kèm bound `failed_count` ≤ 5% planned
và ngưỡng đếm DailyPrice. Status `failed`/`skipped_dedup` = AC4 fail.
Đã sửa AC4 trong plan.

### Subq R2 — đếm số lần thử KBS: ĐÓNG ở ops (coordinator, §7.3 bước 5)
Không đặt ngưỡng fail-slice; trong lúc run bù chạy, đếm dòng lỗi KBS
(`grep -c kbbuddywts` trên log `vninvest-core-worker` trong cửa sổ run) và
ghi vào evidence §7.5 để theo dõi rủi ro §8.2 (fallback còn sót). Đã thêm
bước này vào §7.3 bước 5 của plan.

### Subq R3 — dedup cùng job_key: ĐÓNG ở ops (coordinator, §7.3 bước 5)
Trước khi enqueue run bù: kiểm inflight marker vắng
(`cache.get('scheduler:inflight:daily-backfill-prices-1700') is None`).
Dedup guard (`tasks.py:1818-1824`) trả `skipped_dedup` TRƯỚC khi tạo
ServiceRunLog nên AC4 không được kết luận trên run bị skip; nếu bị skip thì
chờ/clear marker (TTL 7200s; clear ở terminal `:2207,:2294`) rồi enqueue lại.
Đã thêm vào plan.

### Subq R4 + Deepseek R2 — số 1348/1349: ĐÓNG ở errata plan
Thống nhất ngưỡng = `ceil(0.90 * 1498) = 1349` ở AC4, §7.4, Definition of Done.
Sửa tham chiếu "(O3/O8)" thành "(O9)" ở §AC3 theo bảng §9.

### Deepseek R1 — lessons §6 sai mapping: ĐÓNG ở errata plan
Coordinator đã tự đọc kiểm chứng 4 file lesson trước khi sửa:
`verification.md:10` (L-V01 phép đo phải có đối chứng), `verification.md:35`
(L-V02 root cause kế thừa phải có phản chứng), `tooling-traps.md:66`
(L-T02 citation đúng file đúng dòng), `build-gates.md:19`
(L-G02 không báo PASS cho thứ chưa chạy), `migrations.md:24` (L-M02 đọc
migration head) vs `multi-agent.md:94` (L-M02 branch `feat/<agent>`, ID trùng),
`multi-agent-2.md:34` (L-M07 kỷ luật `--no-verify` thuộc L-M07, không phải L-008).
§6 đã viết lại đúng mapping + bổ sung L-T02, L-G02, L-M07 vào Lessons áp dụng.

### Deepseek R3 — nhãn trigger run bù: ĐÓNG ở errata plan + ops
§7.3 bước 5 thêm `trigger='operator_run_now'` vào lệnh `.delay(...)` để
`input_summary`/`BackfillExecutionRun` gắn nhãn operator thay vì mặc định
`beat_schedule` (`tasks.py:1851-1855,1899-1901,2228`).

## Ghi chú thi hành cho các bước sau

- Merge (B9): `scripts/agent-pr.ps1` hỏng cú pháp theo
  `docs/LESSONS/multi-agent-2.md` L-M06 (`:21-32`) — dùng `gh pr create`
  trực tiếp + tự đưa checklist reviewer vào PR body; pre-push chạy
  `node scripts/pre-push-gate.mjs` trực tiếp. `--no-verify` chỉ khi gate đỏ
  do môi trường (L-M07), lý do ghi trong commit body — không tự ý dùng.
- PT kwargs sau deploy: reconcile không sync kwargs (`beat_reconcile.py:95,108`
  create-only) nên bước ops §7.2 (sửa tay + verify query) là bắt buộc; mốc
  16:30 ICT trong §7.3 giữ nguyên.
- AC5 job sâu CN days=1825 VCI-only serial: ước lượng plan §8.7 cho thấy có
  thể vượt 10800s — escalate theo AC5, không tự đổi code trong slice này.
