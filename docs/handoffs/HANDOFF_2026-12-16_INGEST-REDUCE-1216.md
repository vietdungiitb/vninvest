# HANDOFF 2026-12-16 — INGEST-REDUCE-1216

## (a) Trạng thái đạt được

- Code + test + evidence trên branch `feat/ingest-reduce-1216` (base `origin/dev @ da6e7218c`):
  - `6a2653459` claim legacy · `892e830bd` plan · `666fef669`/`211add380` B3 vòng 1 (NEED_REVISION)
  - `243b29a95` plan revision · `64b285371`/`a02f67d11` B3 vòng 2 (AGREE x2)
  - `f7d96ff6d` B4 consensus + errata · `432abe644` test RED · `0f6aa3cae` impl
  - `ce8a51921` B7 gates evidence · `e6f0b35b4`/`78c3839b4` B8 verdicts (AGREE, 0 blocker + 0 major x2)
  - commit B9 này: ledger Entry 764 + handoff này.
- Fix: `_HISTORY_PROVIDERS=['VCI']` (`data_ingest/tasks.py:78-81`), beat đêm `days 365->10` (`vninvest_core/settings.py:790`).
- Push nhánh dùng waiver `SKIP_PRE_PUSH_GATE=1` (kill-switch chính thức, lý do trong gates.md + Entry 764) — không dùng cho merge.
- CAS claim `INGEST-REDUCE-1216` = `in-progress` trên `origin/vnsc-claims` (đóng sau AC4).

## (b) Việc dở + lệnh tái hiện (AC4 ops, làm ngay sau merge)

Thứ tự theo plan §7.3 (chốt B4), ưu tiên trước 16:30 ICT cùng ngày làm việc:

1. Merge PR vào `dev` -> deploy staging:
   `ssh root@14.225.255.47 'cd /opt/vninvest && bash scripts/deploy-staging.sh'` rồi `... --verify`
   (script tự `git pull --ff-only origin dev` — `scripts/deploy-staging.sh:137-140`).
2. PT kwargs trong DB (reconcile không sync kwargs — `service_ops/beat_reconcile.py:95,108`):
   `docker exec -w /app/src vninvest-core-api python manage.py shell -c "import json; from django_celery_beat.models import PeriodicTask; pt=PeriodicTask.objects.get(name='daily-backfill-prices-1700'); print(json.loads(pt.kwargs))"`
   Nếu vẫn `days=365`: cập nhật tay về `{"days":10,"_scheduler_job_key":"daily-backfill-prices-1700"}`, save `update_fields=['kwargs']`, query lại xác nhận.
3. Inflight pre-check (B4/subq R3): trong Django shell `cache.get('scheduler:inflight:daily-backfill-prices-1700')` phải là `None` trước khi enqueue.
4. Enqueue chạy bù: `backfill_daily_prices.delay(days=14, _scheduler_job_key='daily-backfill-prices-1700', trigger='operator_run_now')` trong `vninvest-core-api` shell. Theo dõi `ServiceRunLog` + `BackfillExecutionRun` (status ∈ success|partial, failed ≤5%, requested_days=14, planned≈1498, duration <10800s); nếu trả `skipped_dedup` thì chờ/clear marker rồi enqueue lại — không kết luận AC4 trên run bị skip.
5. Đếm DailyPrice: `SELECT date, count(*) FROM market_data_dailyprice WHERE date BETWEEN DATE '2026-12-07' AND DATE '2026-12-15' GROUP BY date ORDER BY date;` — kỳ vọng ≥1349/mỗi ngày giao dịch 07,08,09,10,11,14,15/12.
6. Đếm lỗi KBS trong cửa sổ run: `docker logs vninvest-core-worker --since <start> --until <end> | grep -c kbbuddywts` (ghi số vào addendum).
7. Job đêm 17:05 ICT cùng ngày phải chạy với days=10 (verify run log hôm đó khi có thể) và marker inflight trống trước 17:05.

## (c) Blocker cần Owner

- Không có blocker cho merge/deploy. AC5 (job sâu CN 1825 VCI-only serial) chỉ theo dõi được ở lần chạy CN đầu sau deploy: nếu ≥9000s hoặc SoftTimeLimitExceeded -> escalate mở slice tối ưu (max_workers/chia batch), không tự sửa trong slice này.
- Follow-up ngoài scope (ghi ở Entry 764): system-design drift 159/160; beat_reconcile sync kwargs; bug `circuit_opened_at`; 4 test pre-existing fail; KBS mở chặn IP `14.225.255.47`.

## (d) Bài học mới

- KBS IP-drop + PT-kwargs-không-sync đã có bằng chứng đầy đủ trong plan/gates.md (đủ 4 điều kiện ghi lesson §1.3): khi đóng slice, cân nhắc ghi 1 lesson atomic vào `docs/LESSONS/multi-agent-2.md` hoặc `backend.md` — phải kiểm tra C1 (≤120 dòng/file) và chạy `node scripts/check-lessons.mjs` trước khi commit; chưa ghi trong phiên này để không vượt scope claim docs.

## (e) File/branch/worktree còn lại + claim

- Worktree: `D:\Mujoco Projects\wt\ingest-reduce-1216` (branch `feat/ingest-reduce-1216`) — dọn sau merge + đóng claim (gỡ worktree bằng `git worktree remove`, node_modules trong wt không có junction do chưa cài).
- CAS claim `INGEST-REDUCE-1216`: `in-progress` (TTL 480 phút + heartbeat) — đóng bằng `npm run claim:close -- --slice INGEST-REDUCE-1216` sau khi AC4 verify xong. Legacy `docs/CLAIMS.md` row `ingest-reduce-1216`: `in-progress` -> `done` ở commit đóng phiên.
- Branch đích: `dev` (baseBranch trong `.opencode/coord.json`).

## (f) Cổng đã chạy (exit code)

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| `check-multi-agent` | PASS exit 0 | tái hiện ở B8 |
| `check-experiment-env` | PASS exit 0 | |
| `normalize-eol` | PASS exit 0 | |
| BE test RED VPS (§7.1) | exit 1 (đúng kỳ vọng) | 58 tests/6 fail — 2 contract của slice đỏ đúng ý đồ |
| BE test GREEN VPS | exit 1 | 58/4 — 4 fail pre-existing (đối chứng base dev fail y hệt x2 auditor tự chạy lại) |
| Focused contract tests | PASS | `test_history_provider_contract_vci_only`, `test_daily_backfill_days_contract` |
| Pre-push gate (push nhánh) | SKIP có waiver | `SKIP_PRE_PUSH_GATE=1` — lý do + bằng chứng ở gates.md mục Push waiver |
| AC4 ops (deploy/PT/run bù/counts) | CHƯA CHẠY | làm ở mục (b) ngay sau merge |
| AC5 Sunday deep duration | CHƯA CHẠY | theo dõi lần chạy CN đầu sau deploy |

## Addendum 16/12/2026 (sau merge #731 + deploy + chạy bù) — AC4 ĐÃ ĐÓNG

- Merge `78020a969` + deploy staging exit 0 (verify PASS). PT kwargs DB đã sửa tay 365->10 và verify lại.
- Chạy bù: queue `enrichment_eod` tồn ~6.000 message FIFO nên enqueue bị kẹt hàng chờ; coordinator chạy đồng bộ detached (`.run()`, cùng celery_task_id `240ccabd-...`, trigger operator) và purge bản queued trùng. Kết quả: exec `success` 1.498/1.498, failed=0, inserted 19.461, 1.220s; runlog `success` providers=[VCI]; inflight đã clear. Đếm DailyPrice 07-15/12: 797-905/ngày — đúng vùng baseline khỏe (794-1.064), không đạt ngưỡng chữ 1.349 (không thể đạt như giải thích ở ledger Entry 764 addendum/gates.md AC4 addendum).
- Việc còn mở: (1) kiểm tra job đêm 17:05 ICT 16/12 (days=10) có vào chạy thật không do queue backlog — xem ServiceRunLog sáng 17/12; nếu kẹt hàng chờ thì xử lý throughput `enrichment_eod` ở slice ops riêng. (2) AC5 job sâu CN 20/12 (1825, VCI-only serial): đo thời lượng lần đầu, escalate nếu ≥9000s/lỗi SoftTimeLimit.
- Claim: CAS `INGEST-REDUCE-1216` đóng bằng `npm run claim:close -- --slice INGEST-REDUCE-1216` ngay sau commit docs đóng phiên này; legacy CLAIMS row đã chuyển `done`.
