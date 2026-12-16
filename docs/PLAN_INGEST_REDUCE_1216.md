# PLAN: INGEST-REDUCE-1216 — gỡ KBS khỏi backfill + giảm days job đêm

> Slice ID: `INGEST-REDUCE-1216` · Branch: `feat/ingest-reduce-1216` · Claim commit: `6a2653459`.
> Tác giả plan: planner Tier-E. Chỉ planning, KHÔNG sửa source.

## 1. Mục tiêu + bằng chứng đã tự mở đọc

**Mục tiêu:** giảm thời gian/timeout job đêm `daily-backfill-prices-1700` bằng 2 thay đổi tối thiểu:
1. Gỡ `KBS` khỏi `_HISTORY_PROVIDERS` (chỉ còn `VCI`) cho đến khi KBS mở chặn IP.
2. Giảm `kwargs.days` của beat job đêm từ `365` xuống `10` (delta), giữ nguyên job sâu Chủ nhật (`days=1825`).

**Bằng chứng (đã mở file xác minh):**

| # | Claim coordinator | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | `_HISTORY_PROVIDERS = ['VCI','KBS']` | `packages/core/backend/src/data_ingest/tasks.py:78-81` | khớp |
| 2 | delay/retry | `packages/core/backend/src/data_ingest/tasks.py:84-91` | `_PROVIDER_INTER_SYMBOL_DELAY` VCI 0.5, KBS 0.12; retry 3/0.5/2.0 |
| 3 | round-robin + ThreadPool | `packages/core/backend/src/data_ingest/tasks.py:1926-1933` | `providers = _HISTORY_PROVIDERS`, buckets round-robin |
| 4 | soft_time_limit | `packages/core/backend/src/data_ingest/tasks.py:2211-2217` | `time_limit=11400`, `soft_time_limit=10800` |
| 5 | beat kwargs days=365 | `packages/core/backend/src/vninvest_core/settings.py:787-792` | `'kwargs': {'days': 365, ...}` |
| 6 | deep weekly days=1825 | `packages/core/backend/src/vninvest_core/settings.py:851-856` | `'kwargs': {'days': 1825, ...}` |
| 7 | DailyPrice max date 2026-12-15, ~120 mã/ngày từ 07/12, 565 mã dừng 04/12 | staging DB (coordinator đo) | CHƯA XÁC MINH trong repo — cần truy vấn staging (AC4) |

**Phát hiện quan trọng — đồng bộ PeriodicTask.kwargs:**
`service_ops/beat_reconcile.py` (hàm `reconcile_beat_schedule`, :29-254) khi PeriodicTask **đã tồn tại** chỉ đồng bộ: `enabled` (:116-122), interval số (:127-144), crontab (:146-208), queue (:210-223), expire_seconds (:225-237), timezone (:239-249). **kwargs CHỈ được set lúc create** (:95, :108: `kwargs=json.dumps(kwargs) if kwargs else "{}"`), không có nhánh update kwargs cho PeriodicTask đã tồn tại. reconcile chạy mỗi 5 phút (`reconcile-beat-schedule-5m`, settings.py:737-742, interval 300s).

**Kết luận:** sau khi đổi `days` trong settings + deploy, PeriodicTask `daily-backfill-prices-1700` trong DB **KHÔNG tự cập nhật kwargs** → cần bước ops riêng (xem §7). Nếu không làm bước này, job đêm vẫn chạy `days=365` trên DB cũ.

## 2. Tiêu chí nghiệm thu (Given/When/Then)

- **AC1** `_HISTORY_PROVIDERS == ['VCI']`
  - Given code sau merge, When import `data_ingest.tasks`, Then `_HISTORY_PROVIDERS == ['VCI']` (và `'KBS' not in _HISTORY_PROVIDERS`).
- **AC2** kwargs beat job đêm `days == 10`
  - Given `settings.CELERY_BEAT_SCHEDULE`, When đọc `['daily-backfill-prices-1700']['kwargs']`, Then `days == 10` và `_scheduler_job_key == 'daily-backfill-prices-1700'`.
  - Và job sâu Chủ nhật không đổi: `deep-history-bootstrap-weekly` kwargs `days == 1825`.
- **AC3** test liên quan hiện có vẫn pass (chạy trên VPS staging, Postgres thật):
  - `data_ingest.tests.test_tasks` (đặc biệt `test_backfill_daily_prices_consumes_plan_items_with_detailed_counts`, `test_ingest_daily_prices_runs_backfill_inline`, `test_ingest_daily_prices_updates_service_run_log_when_provided`).
  - `vninvest_core.tests.test_price_migration_pause` (`test_flag_off_keeps_jobs`).
  - `vninvest_core.tests.test_reconcile_beat_1730` (3 test).
  - `service_ops.tests.test_scheduler_catalog` (catalog fixture không assert giá trị days).
  - Lưu ý: các test mock trả `'providers': ['VCI', 'KBS']` (test_tasks.py:366, :408) và assertion `service_run_log.output_summary['providers'] == ['VCI','KBS']` (:431) và `assertIn('KBS', result['per_provider'])` (:168) phải được coder cập nhật về `['VCI']` / bỏ KBS — đây là cập nhật theo thay đổi contract, không phải làm test xanh giả.
- **AC4** ops sau deploy:
  - PT kwargs trong DB = `{"days": 10, "_scheduler_job_key": "daily-backfill-prices-1700"}` (lệnh kiểm §7.2).
  - Chạy bù xong: với mỗi ngày giao dịch 07,08,09,10,11,14,15/12/2026, số mã có DailyPrice ≥ 500 (ngưỡng ~88% universe ~565 mã; lý do: cho phép một phần mã fail VCI rate-limit nhưng không được để cả ngày chỉ ~120 mã như hiện trạng). Lệnh đếm §7.4.
  - ServiceRunLog của run bù: status `success`, `failed_count` ≤ 5% planned.

## 3. Baseline exit-code các cổng

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| `node packages/web/scripts/check-multi-agent.mjs` | PASS exit 0 (chạy lại trong worktree 16/12/2026): "0 lỗi, 0 trùng số migration" | cảnh báo pre-existing về file không tồn tại không chặn |
| BE `manage.py test data_ingest` (VPS staging) | CHƯA CHẠY | slice chưa sửa source; baseline sẽ đo sau khi coder push nhánh |
| `manage.py check` (local, nhẹ) | CHƯA CHẠY trong plan này; coder chạy nếu cần | không bắt buộc cho plan |
| `makemigrations --check --dry-run` | CHƯA CHẠY | không có thay đổi model |

## 4. SCOPE + Non-goals + LIMIT + Rollback

**SCOPE (file chạm khi coder implement):**
- `packages/core/backend/src/data_ingest/tasks.py:78-81` — bỏ `'KBS'` khỏi `_HISTORY_PROVIDERS` (chỉ còn `'VCI'`).
- `packages/core/backend/src/vninvest_core/settings.py:790` — `days: 365` → `days: 10`; cập nhật comment :786 "365 days" → "10 days (delta)".
- `packages/core/backend/src/data_ingest/tests/test_tasks.py:168,366,408,431` — cập nhật contract providers.
- (Tuỳ chọn, coder quyết định) thêm test assert `_HISTORY_PROVIDERS == ['VCI']` và settings days==10.

**Non-goals (xác nhận, KHÔNG làm):**
- Không đổi fallback chain trong `market_data/vnbroker_adapter.py` (VCI/KBS vẫn hỗ trợ ở adapter).
- Không đổi delay VCI (giữ 0.5s) và retry params.
- Không thêm provider mới; không đụng intraday jobs (dnse-quarterly, reconcile-eod-full-tape).
- Không đụng soft_time_limit/time_limit (10800/11400).
- Không sửa `service_ops/beat_reconcile.py` trong slice này (kwargs sync là đề xuất PR riêng — xem §8).
- Không đụng job sâu Chủ nhật (`deep-history-bootstrap-weekly`, days=1825).

**LIMIT:** tối đa 3 vòng sửa plan/code. Sau 3 vòng chưa xanh → ghi blocker + partial state, dừng.

**Rollback (revert 2 dòng):**
- `tasks.py:78-81`: thêm lại `'KBS'` vào `_HISTORY_PROVIDERS`.
- `settings.py:790`: `days: 10` → `days: 365`.
- Ops rollback: cập nhật lại PT kwargs days=365 (§7.2) và restart beat.

## 5. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode/big-pickle (highest-variant: none-available)
auditors: opencode-go/subq-savant-1.4-free#max, opencode/deepseek-v4.1-flash-free#max
```

## 6. Lessons áp dụng

`Lessons áp dụng: [L-002, L-M02, L-005, L-B01, L-B02, L-V01, L-V02, L-V03, L-V04, L-008]`

Checklist tick:
- [ ] L-002: claim trước code — đã có claim commit `6a2653459`; coder không code khi claim stale.
- [ ] L-M02: không commit thẳng `dev`; làm trên nhánh `feat/ingest-reduce-1216`.
- [ ] L-005: test BE phải chạy trên VPS staging, không local Docker (§7.1).
- [ ] L-B01: Postgres thật trên VPS, không SQLite.
- [ ] L-B02: assert giá trị thật (days==10, providers==['VCI']), không chỉ `assertIsNotNone`.
- [ ] L-V01: cite file:line cho mọi claim trong plan (§1).
- [ ] L-V02: không suy diễn PASS khi chưa đo — BE test baseline ghi CHƯA CHẠY.
- [ ] L-V03: sau mỗi lần ghi file chạy `git diff --numstat` đối chiếu.
- [ ] L-V04: số đo kèm lệnh tái hiện (AC4 SQL + Django shell).
- [ ] L-008: không bypass hook (`--no-verify`).

## 7. Task breakdown cho coder

### 7.1 Chạy test fail-before / pass-after trên VPS staging

Theo `docs/STAGING_VPS_RUNBOOK.md` §12.3 (container dùng-một-lần + DB tạm, xoá sau chạy). Tóm tắt:
1. Push nhánh: `git push origin feat/ingest-reduce-1216`.
2. Trên VPS: `cd /opt/vninvest && git fetch origin feat/ingest-reduce-1216 && git worktree add /tmp/wt-ingest-reduce-1216 origin/feat/ingest-reduce-1216`.
3. Tạo DB tạm `ingest_reduce_1216` trên `vninvest-core-db`.
4. Chạy:
   docker run --rm --network vninvest-staging_vninvest_network \
     -v /tmp/wt-ingest-reduce-1216/packages/core/backend:/app \
     -e CORE_DATABASE_URL="postgresql://vninvest:${PW}@vninvest-core-db:5432/ingest_reduce_1216" \
     -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:staging \
     manage.py test data_ingest.tests.test_tasks vninvest_core.tests.test_price_migration_pause vninvest_core.tests.test_reconcile_beat_1730 service_ops.tests.test_scheduler_catalog --noinput
5. Dọn DB tạm + worktree (bắt buộc kể cả khi đỏ).

**Fail-before (chứng minh test đỏ trên code cũ):** trước khi sửa, chạy suite trên nhánh base `origin/dev` và lưu log; sau sửa phải xanh. Coder phải chứng minh ít nhất 1 test mới (ví dụ assert `_HISTORY_PROVIDERS == ['VCI']`) đỏ trên code cũ.

### 7.2 Kiểm PeriodicTask.kwargs trong DB (AC4)

Chạy trong container core-api (hoặc Django shell trên VPS):
`python manage.py shell -c "import json; from django_celery_beat.models import PeriodicTask; pt=PeriodicTask.objects.get(name='daily-backfill-prices-1700'); print(json.loads(pt.kwargs))"`
Kỳ vọng: `{'days': 10, '_scheduler_job_key': 'daily-backfill-prices-1700'}`.

Nếu vẫn `days=365` (do reconcile không sync kwargs — xem §1), cập nhật thủ công:
`python manage.py shell -c "import json; from django_celery_beat.models import PeriodicTask; pt=PeriodicTask.objects.get(name='daily-backfill-prices-1700'); pt.kwargs=json.dumps({'days':10,'_scheduler_job_key':'daily-backfill-prices-1700'}); pt.save(update_fields=['kwargs']); print('updated')"`
Sau đó restart beat (hoặc chờ reconcile 5 phút — reconcile không đổi kwargs nên phải save tay) và verify lại.

### 7.3 Trigger chạy bù 05-15/12

Sau deploy (`bash scripts/deploy-staging.sh --verify`), enqueue job bù với days=14 (bao phủ 02-15/12, idempotent upsert) trên queue `enrichment_offhours`:
`python manage.py shell -c "from data_ingest.tasks import backfill_daily_prices; r=backfill_daily_prices.delay(days=14, _scheduler_job_key='manual-backfill-05-15'); print(r.id)"`
Theo dõi `ServiceRunLog` (status, failed_count, output_summary.providers) và `BackfillExecutionRun`.

### 7.4 Đếm DailyPrice theo ngày (AC4)

`docker exec vninvest-core-db psql -U vninvest -d vninvest_core -c "SELECT date, count(*) AS n FROM market_data_dailyprice WHERE date BETWEEN DATE '2026-12-07' AND DATE '2026-12-15' GROUP BY date ORDER BY date;"`
Ngưỡng: mỗi ngày giao dịch (07,08,09,10,11,14,15/12) ≥ 500 mã. Cuối tuần 12,13/12 có thể 0 hoặc dữ liệu cũ — không tính fail.

### 7.5 Evidence cần nộp

- File `docs/evidence/INGEST-REDUCE-1216/gates.md` với commit sha, exit code từng cổng, AC pass/fail, và log đếm §7.4.
- Entry `docs/upgrade-standard/AUDIT_LEDGER.md` đúng scope (Rule 0/4).

## 8. Rủi ro / câu hỏi mở

1. **PT kwargs không auto-sync (đã xác minh)** → bắt buộc bước ops §7.2; nếu bỏ qua, job đêm vẫn days=365. Đề xuất PR riêng: thêm nhánh sync kwargs trong `beat_reconcile.reconcile_beat_schedule` (so sánh `json.loads(pt.kwargs)` với `schedule_def['kwargs']`, update nếu khác) để durable. Slice này cố tình không làm để giữ scope 2 dòng.
2. KBS bị chặn IP có thể là tạm thời; khi KBS mở chặn, thêm lại `'KBS'` vào `_HISTORY_PROVIDERS` (rollback §4).
3. VCI có dấu hiệu 418 rate-limit; giữ delay 0.5s và retry 3. Nếu VCI cũng fail, job bù days=14 có thể partial — theo dõi failed_count §7.3.
4. Baseline BE test chưa đo (CHƯA CHẠY) — coder phải đo trên VPS trước merge.
5. Test mock providers `['VCI','KBS']` cần cập nhật; coder phải đảm bảo không làm test xanh giả (chỉ đổi theo contract mới).

## 9. Definition of Done

- [ ] AC1, AC2 pass (unit test).
- [ ] AC3: suite liệt kê pass trên VPS Postgres.
- [ ] check-multi-agent exit 0.
- [ ] Merge `--ff-only` vào `dev`, push.
- [ ] AC4: PT kwargs days=10 + đếm DailyPrice ≥ 500/ngày cho 7 ngày giao dịch.
- [ ] Ledger entry + handoff ghi theo Rule 19.
