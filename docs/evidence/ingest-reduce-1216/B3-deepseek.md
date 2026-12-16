# B3 Verdict — INGEST-REDUCE-1216

- Vai trò: auditor B3 độc lập, chỉ đọc (không sửa plan/source/test).
- Plan audit: `docs/PLAN_INGEST_REDUCE_1216.md`
- Revision: `892e830bdcc46cf7d639fef74565e641f20c2438` (branch `feat/ingest-reduce-1216`, worktree `D:\Mujoco Projects\wt\ingest-reduce-1216`)
- Auditor: `opencode/deepseek-v4.1-flash-free` (B3)
- Ngày: 2026-12-16
- **Verdict: NEED_REVISION** — 6 Major (O1–O5, O7) + 2 Minor (O6, O8). Toàn bộ sửa được trong plan/AC/ops-runbook, không phải sửa source.

## 0. Kết luận ngắn

Plan nắm đúng root cause kỹ thuật quan trọng nhất: `beat_reconcile` chỉ set kwargs lúc create nên đổi `days` trong settings không tự xuống DB → cần bước ops riêng (§1, §7.2, §8.1 — đã kiểm chứng đúng). §7.1 bám đúng runbook VPS staging. Tuy nhiên phần thi hành ops/AC4 hiện không chạy được như viết: (a) `--verify` là verify-only, không deploy; (b) queue thật là `enrichment_eod`, không phải `enrichment_offhours`; (c) lệnh run bù §7.3 không sinh ServiceRunLog nên AC4 không kiểm được; (d) ngưỡng AC4 dựa trên "universe ~565" sai — universe fetchable ~1498; (e) không có cơ sở thời gian cho cấu hình VCI-only (workers=1) so với soft_time_limit 10800s; (f) timeline ops quanh mốc 17:05 ICT chưa chốt.

## 1. Bảng kiểm chứng citation (plan → repo thật)

| # | Plan nói (dòng) | Đã mở đọc | Kết quả |
|---|---|---|---|
| 1 | `_HISTORY_PROVIDERS` = VCI+KBS (dòng 16) | `data_ingest/tasks.py:78-81` | khớp |
| 2 | delay/retry (dòng 17) | `tasks.py:84-91` (VCI 0.5; retry 3; backoff 0.5→2.0) | khớp |
| 3 | round-robin + ThreadPool (dòng 18) | `tasks.py:1926-1933` | khớp; bổ sung: `workers = max_workers or n` (xem O5) |
| 4 | soft_time_limit 10800/time_limit 11400 (dòng 19) | `tasks.py:2211-2217` | khớp |
| 5 | beat days=365, 17:05 ICT (dòng 20) | `vninvest_core/settings.py:787-792` | khớp; queue thật `enrichment_eod` (xem O2) |
| 6 | weekly days=1825 (dòng 21) | `settings.py:851-856` | khớp |
| 7 | beat_reconcile kwargs only-on-create (dòng 25) | `service_ops/beat_reconcile.py:95,:108`; nhánh exists `:115-249` | khớp |
| 8 | test mock providers (dòng 41) | `data_ingest/tests/test_tasks.py:168,:366,:408,:431` | khớp |
| 9 | §7.1 bám runbook §12.3 (dòng 108) | `docs/STAGING_VPS_RUNBOOK.md:442-471` | khớp gần nguyên văn |
| 10 | §7.4 đúng bảng/cột DailyPrice | `market_data/models.py:63-70`, unique `:113` | khớp |
| 11 | §7.3 "deploy (`deploy-staging.sh --verify`)" (dòng 134) | `scripts/deploy-staging.sh:5-6,:19-20,:133` | **KHÔNG khớp** (O1) |
| 12 | §7.3 "queue enrichment_offhours" (dòng 134) | `vninvest_core/queue_policy.py:136-150,:218-233` | **KHÔNG khớp** (O2) |
| 13 | AC4 "ServiceRunLog của run bù" (dòng 45) | `tasks.py:1831-1864`; `service_ops/scheduler_catalog.py:77-87` | **KHÔNG khớp** (O3) |
| 14 | AC4 "~88% universe ~565 mã" (dòng 44) | `tasks.py:162-173`; `docs/handoffs/HANDOFF_2026-11-30_SSOT_REALTIME_S1S3.md:15`; `docs/CODE_CHANGE_AUDIT_LEDGER.md:208` | **KHÔNG khớp** (O4) |

## 2. Objections

### O1 (Major) — `--verify` không deploy: §7.3 làm đúng câu chữ sẽ không đưa code mới lên staging

- Plan: `docs/PLAN_INGEST_REDUCE_1216.md:134` — "Sau deploy (`bash scripts/deploy-staging.sh --verify`), enqueue job bù...".
- Thực tế: `scripts/deploy-staging.sh:5-6` ghi `--verify  # chỉ kiểm tra, không deploy`; `:19-20` set `VERIFY_ONLY=1`; `:133` `[ "$VERIFY_ONLY" = "1" ] && verify; exit $?` — thoát trước mọi bước deploy. Deploy thật ở `:135-166` (git fetch/checkout/pull `dev`, build, `up -d`).
- Hệ quả: ops làm đúng câu chữ ⇒ code (bỏ KBS + days=10) không lên staging ⇒ job đêm vẫn chạy code cũ; mọi số đo §7.2–§7.4 vô nghĩa.
- Sửa: `bash scripts/deploy-staging.sh` (deploy) rồi `bash scripts/deploy-staging.sh --verify` (kiểm tra) — hoặc 1 lệnh deploy, vì script đã tự gọi `verify` ở `:166`.

### O2 (Major) — queue thật của backfill là `enrichment_eod`, không phải `enrichment_offhours`

- Plan: `:134` — "trên queue `enrichment_offhours`".
- Thực tế: `vninvest_core/queue_policy.py:136-150` — domain `offhours_eod` route `data_ingest.tasks.backfill_daily_prices` vào queue `enrichment_eod`; `periodic_tasks` chứa `daily-backfill-prices-1700`. `build_scheduler_queue_map()` `:227-233` dựng map từ ma trận này. `settings.py:791` dùng `SCHEDULER_QUEUE_MAP.get('daily-backfill-prices-1700', 'enrichment_offhours')` — literal `enrichment_offhours` chỉ là fallback khi thiếu key, không phải queue thật.
- Hệ quả: ops/monitoring soi nhầm queue; worker thật là `core-worker` (`docker-compose.prod.yml:158` có `enrichment_eod` trong `CELERY_QUEUES`). Dễ kết luận sai "job treo".
- Sửa: ghi `enrichment_eod`, hoặc bỏ hẳn queue khỏi lệnh vì `TASK_ROUTES` đã tự route (`queue_policy.py:218-224`).

### O3 (Major) — lệnh run bù §7.3 không tạo ServiceRunLog ⇒ AC4 "ServiceRunLog của run bù" bất khả thi

- Plan: `:135` — `backfill_daily_prices.delay(days=14, _scheduler_job_key='manual-backfill-05-15')`; AC4 `:45` — "ServiceRunLog của run bù: status success, failed_count ≤ 5% planned".
- Thực tế: task chỉ auto-tạo ServiceRunLog khi `_scheduler_job_key` có metadata catalog — `tasks.py:1838-1844` (`CATALOG_JOB_METADATA.get(_scheduler_job_key, {})` → `service_key`; rỗng thì bỏ qua). `service_ops/scheduler_catalog.py:77-87` chỉ có key `daily-backfill-prices-1700`; không có `manual-backfill-05-15`. `service_run_log_id=None` ⇒ mọi nhánh run-log bị bỏ qua (`tasks.py:1831-1864`).
- Cơ chế đúng (chọn 1):
  - (a) Trigger qua `run_now` scheduler API: `service_ops/views/scheduler.py:543-584` tạo ServiceRunLog và truyền `service_run_log_id`; `days` lấy từ settings kwargs (`:548`) — sau merge = 10, và cửa sổ 10 ngày lịch chạy trong 16/12 phủ đủ 07–15/12 (xác nhận lại bằng §7.4).
  - (b) Verify bằng `BackfillExecutionRun` — task luôn tạo cho mọi run (`tasks.py:1888-1911`: `requested_days=days`, `planned_symbols_count`, `job_key`), finalize `:2144-2166` với `status`, `completed_symbols_count`, `failed_symbols_count`, `finished_at` (`service_ops/models.py:646-691`). Đây là artifact đúng cho run `.delay` manual.
- Sửa: đổi AC4 sang `BackfillExecutionRun` (hoặc run_now nếu muốn giữ ServiceRunLog).

### O4 (Major) — "universe ~565" sai: universe fetchable ~1498, ngưỡng 500 chỉ ~33%

- Plan: AC4 `:44` — "≥ 500 (ngưỡng ~88% universe ~565 mã; ... không để cả ngày chỉ ~120 mã như hiện trạng)".
- Thực tế: danh sách mã của job lấy từ `GlobalSymbolRegistry(is_active=True)` qua `filter_fetchable_symbols` (`tasks.py:162-173`); sau S1 lọc còn **1.498** mã — `docs/handoffs/HANDOFF_2026-11-30_SSOT_REALTIME_S1S3.md:15` ("1.942 → 1.498 giữ / 444 bỏ"), `docs/CODE_CHANGE_AUDIT_LEDGER.md:208` ("1497/1498"). "565" là số mã có max date dừng 04/12 (plan §1 dòng 7), không phải universe.
- Hệ quả: 500/1498 ≈ 33% — AC xanh trong khi ~2/3 universe vẫn thiếu; mục tiêu slice không được chứng minh.
- Sửa: neo ngưỡng theo universe thật hoặc theo kết quả run — ví dụ `failed_symbols_count / planned_symbols_count ≤ 5%` trên `BackfillExecutionRun` + số mã/ngày ≥ 90% × 1498 (≈1348), hoặc ghi rõ "ngưỡng tạm" kèm lệnh đo capacity VCI trước khi chốt.

### O5 (Major) — không có cơ sở thời gian cho cấu hình VCI-only; bỏ KBS làm giảm song song

- Plan: mục tiêu `:8` "giảm thời gian/timeout" nhưng không có phép tính/đo nào cho cấu hình mới; §8.3 chỉ dặn "theo dõi failed_count".
- Thực tế: `tasks.py:1926-1933` — `providers = _HISTORY_PROVIDERS`, `workers = max_workers or n`, chia bucket round-robin theo provider. Bỏ KBS ⇒ n=1, workers=1 ⇒ ~1498 mã chạy tuần tự 1 thread (trước đây 2 provider = 2 thread). Sàn thời gian: delay VCI 0.5s/mã (`:84-91`) ≈ 749s + HTTP latency + tối đa 3 lần thử backoff 0.5→2.0s (`:89-91`, `:751-783`). Trần `soft_time_limit=10800s` (`:2211-2217`); vượt ⇒ `SoftTimeLimitExceeded` finalize `failed` (`:2249`, `:2265`). Job Chủ nhật `days=1825` (`settings.py:851-856`) cũng thành serial VCI-only — plan khai non-goal không đổi nhưng không nêu rủi ro này.
- Hệ quả: days 365→10 giảm payload/request chứ không giảm số request; nếu latency/retry VCI cao (plan §8.3 đã ghi 418) job đêm và run bù days=14 vẫn có thể chạm 10800s ⇒ mục tiêu slice không đạt dù code đúng.
- Sửa: thêm AC đo thời gian thật từ `BackfillExecutionRun.started_at → finished_at` (`service_ops/models.py:685-686`) cho (a) job đêm days=10, (b) run bù days=14; kèm phép tính sàn delay+retry; cân nhắc `max_workers>1` (task hỗ trợ, `tasks.py:2222`, `:1928`) — đo trên staging trước khi chốt.

### O6 (Minor) — checklist lessons sai nội dung/ID trùng + thiếu cổng chặn thật

- Plan §6 `:90-102`:
  - L-005 gán "test BE phải chạy trên VPS staging" — sai; L-005 (`docs/LESSONS/multi-agent.md:55`) là "không tạo worktree khi hook chưa commit". Quy tắc VPS staging ở AGENTS.md Rule 17 + `docs/AGENT_PROTOCOL.md` §12.
  - L-B02 gán "assert giá trị thật" — sai; L-B02 (`docs/LESSONS/backend.md:20`) là "test cùng slice nằm 2 thư mục"; "assert giá trị thật" là L-V04 (`docs/LESSONS/verification.md:73`).
  - L-V03 gán "git diff --numstat" — sai; L-V03 (`verification.md:57`) là "test/gate có thể ghi đè file tracked → `git status --short` sau khi chạy".
  - L-008 gán "không bypass hook" — sai; L-008 (`multi-agent.md:81`) là "cần điểm merge/PR, không commit thẳng dev".
  - `L-M02` trùng ID giữa `migrations.md:24` và `multi-agent.md:94`; plan trích trần, vi phạm `docs/LESSONS/INDEX.md:139` (ID trùng phải kèm tên file).
  - Thiếu L-M05 (`docs/LESSONS/multi-agent-2.md:6`): slice sửa BE ⇒ bắt buộc Docker/Postgres, không có đường skip DB.
- Thiếu cổng thật trong baseline/DoD: `node scripts/pre-push-gate.mjs` (`docs/AGENT_PROTOCOL.md:454`) và `node scripts/check-experiment-env.mjs` (`AGENT_PROTOCOL.md:477` — quét dòng mới gọi `docker run/exec/...` phải có dấu hiệu VPS; §7.1 thêm đúng 1 lệnh `docker run` nên cổng này sẽ soi).
- Sửa: map lại checklist đúng ID + kèm tên file; bổ sung 2 cổng vào baseline/DoD.

### O7 (Major) — chưa chốt thứ tự/mốc ops quanh 17:05 ICT; thiếu đường disable job

- Plan §7.2 `:128-130` — sửa kwargs tay rồi "restart beat (hoặc chờ reconcile 5 phút — reconcile không đổi kwargs nên phải save tay)"; §7.3–§7.4 không nêu thứ tự so với job đêm `crontab(hour=17, minute=5)` (`settings.py:787-792`).
- Thực tế: deploy `up -d --remove-orphans` (`scripts/deploy-staging.sh:153`) restart cả `core-beat` (`docker-compose.prod.yml:293-302`), nhưng reload schedule chỉ đọc settings, không sửa kwargs trong DB. Nếu deploy/ghi kwargs sau 17:05 ngày deploy, job đêm chạy thêm 1 lần days=365 (nguy cơ timeout 10800s + chiếm worker) song song run bù.
- Hệ quả: AC4 có thể đo trong lúc job đêm cũ còn chạy/retry; thời điểm "xanh" không đại diện.
- Sửa: chốt timeline — merge → deploy trước 16:30 ICT → UPDATE PT kwargs (`:129`) → restart/verify `core-beat` → 17:05 job chạy days=10 → sau job đêm chạy run bù days=14 → §7.4. Nêu thêm lựa chọn disable job qua scheduler API nếu không kịp mốc.

### O8 (Minor) — đường dẫn evidence không nhất quán (hoa/thường)

- Plan §7.5 `:145` ghi `docs/evidence/INGEST-REDUCE-1216/gates.md` (in hoa); claim `INGEST-REDUCE-1216` (JSON trên `origin/vnsc-claims`) map `docs/evidence/ingest-reduce-1216/**` (thường).
- Hệ quả: evidence rơi ngoài claim glob ⇒ pre-commit `coord-claim check --staged` chặn, hoặc gate/ledger tìm sai thư mục.
- Sửa: đổi plan sang lowercase.

## 3. Điểm plan đúng — giữ nguyên khi sửa

- Phát hiện `beat_reconcile` chỉ set kwargs lúc create (`beat_reconcile.py:95,:108`; nhánh exists `:115-249`) — đúng, là rủi ro vận hành lớn nhất; plan xử lý đúng hướng (ops riêng + đề xuất PR durable §8.1).
- Scope tối thiểu 2 dòng, non-goals rõ, rollback 2 dòng + rollback ops (§4).
- §7.1 bám đúng runbook `docs/STAGING_VPS_RUNBOOK.md:442-471` (DB tạm, worktree /tmp, dọn sau — L-B01).
- Trung thực baseline: BE test ghi `CHƯA CHẠY`, không suy diễn PASS (L-V02).
- Xác định đúng 4 vị trí test contract cần cập nhật (`test_tasks.py:168,:366,:408,:431`) + cảnh báo không làm test xanh giả.
- AC1/AC2 kiểm được chính xác (`['VCI']`, `days=10`, weekly 1825 giữ nguyên).
- §7.4 SQL đúng bảng/cột (`market_data_dailyprice.date`, `market_data/models.py:63-70,:113`).

## 4. Cổng B3

- Verdict `NEED_REVISION` — 6 Major (O1–O5, O7) + 2 Minor (O6, O8); không objection nào đòi sửa source, toàn bộ đóng được trong plan/AC/ops.
- Điều kiện qua B3 vòng 2: O1–O8 đóng kèm `file:line` mới; AC4 dùng `BackfillExecutionRun` (hoặc run_now); ngưỡng neo 1498; timeline ops trước 17:05 rõ; lessons/gates cập nhật.
- Giới hạn: chỉ đọc repo + claim; staging DB `CHƯA ĐO` (đúng như plan tự ghi §1 dòng 7) — không kết luận thay số liệu staging.

— Hết verdict —
