# PLAN: INGEST-REDUCE-1216 — gỡ KBS khỏi backfill + giảm days job đêm

> Slice ID: `INGEST-REDUCE-1216` · Branch: `feat/ingest-reduce-1216` · Claim commit: `6a2653459`.
> Tác giả plan: planner Tier-E. Chỉ planning, KHÔNG sửa source.
> Revision B3 vong 1 (commit này): đóng O1-O11 theo verdict `docs/evidence/ingest-reduce-1216/B3-subq.md` và `docs/evidence/ingest-reduce-1216/B3-deepseek.md`.
> B4 errata (16/12/2026, coordinator theo B3 vòng 2 AGREE reservations): AC4 chấp nhận `success|partial` + failed ≤5%; ngưỡng thống nhất 1349; §6 sửa mapping lessons (thêm L-T02/L-G02/L-M07, tách L-M02 theo file, L-008 bỏ "bypass hook"); §7.3 bước 5 thêm `trigger='operator_run_now'` + inflight pre-check + đếm lỗi KBS. Quyết định B4: `docs/evidence/ingest-reduce-1216/B4-consensus.md`.

## 1. Mục tiêu + bằng chứng đã tự mở đọc

**Mục tiêu:** giảm thời gian/timeout job đêm `daily-backfill-prices-1700` bằng 2 thay đổi tối thiểu:
1. Gỡ `KBS` khỏi `_HISTORY_PROVIDERS` (chỉ còn `VCI`) cho đến khi KBS mở chặn IP.
2. Giảm `kwargs.days` của beat job đêm từ `365` xuống `10` (delta), giữ nguyên job sâu Chủ nhật (`days=1825`).

**Bằng chứng (đã mở file xác minh):**

| # | Claim coordinator/auditor | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | `_HISTORY_PROVIDERS = ['VCI','KBS']` | `packages/core/backend/src/data_ingest/tasks.py:78-81` | khớp |
| 2 | delay/retry | `packages/core/backend/src/data_ingest/tasks.py:84-91` | `_PROVIDER_INTER_SYMBOL_DELAY` VCI 0.5, KBS 0.12; retry 3/0.5/2.0 |
| 3 | round-robin providers | `packages/core/backend/src/data_ingest/tasks.py:1926-1933` | `providers = _HISTORY_PROVIDERS`, buckets round-robin |
| 4 | ThreadPoolExecutor | `packages/core/backend/src/data_ingest/tasks.py:2052` | nhánh song song; nhánh tuần tự `:2017` |
| 5 | soft_time_limit | `packages/core/backend/src/data_ingest/tasks.py:2211-2217` | `time_limit=11400`, `soft_time_limit=10800` |
| 6 | beat kwargs days=365 | `packages/core/backend/src/vninvest_core/settings.py:787-792` | `'kwargs': {'days': 365, ...}`; queue thật `enrichment_eod` (queue_policy.py:136-150) |
| 7 | deep weekly days=1825 | `packages/core/backend/src/vninvest_core/settings.py:851-856` | `'kwargs': {'days': 1825, ...}` |
| 8 | DailyPrice staging facts | staging DB (coordinator đo) | CHƯA XÁC MINH trong repo — cần truy vấn staging (AC4) |
| 9 | PT kwargs chỉ set lúc create | `service_ops/beat_reconcile.py:49-53,95,108,115-249` | chỉ create set kwargs; exists không update |
| 10 | reconcile mỗi 5 phút | `vninvest_core/settings.py:737-742` | schedule 300.0 |
| 11 | universe fetchable ~1498 | `docs/handoffs/HANDOFF_2026-11-30_SSOT_REALTIME_S1S3.md:15`; `docs/CODE_CHANGE_AUDIT_LEDGER.md:208` | 1.942 → 1.498 giữ / 444 bỏ |
| 12 | deploy script verify-only | `scripts/deploy-staging.sh:5-6,19-20,133` | `--verify` thoát trước deploy (O1) |
| 13 | run_now tạo ServiceRunLog | `service_ops/views/scheduler.py:543-594` | run_now đọc settings kwargs (sau merge days=10) và tạo ServiceRunLog |
| 14 | BackfillExecutionRun luôn tạo | `data_ingest/tasks.py:1888-1911,2144-2166` | requested_days, planned_symbols_count, status, finished_at |

**Phát hiện quan trọng — đồng bộ PeriodicTask.kwargs (giữ nguyên, không sửa ngược):**
`service_ops/beat_reconcile.py` chỉ set `kwargs` ở nhánh CREATE (`:95`, `:108`); nhánh exists (`:115-249`) chỉ đồng bộ enabled/interval/crontab/queue/expire/timezone. reconcile chạy mỗi 5 phút (`settings.py:737-742`).
**Kết luận:** sau deploy, PT `daily-backfill-prices-1700` trong DB **KHÔNG tự cập nhật kwargs** → cần bước ops riêng (§7.2). Nếu không làm, job đêm vẫn chạy `days=365` trên DB cũ.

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
  - `service_ops.tests.test_scheduler_catalog` (catalog fixture không assert days).
  - Cập nhật contract providers với assert cứng (O9): `assertEqual(set(result['per_provider']), {'VCI'})`, `assertEqual(result['providers'], ['VCI'])` (nguồn `tasks.py:2140-2141`), và `assertEqual(service_run_log.output_summary['providers'], ['VCI'])` cho run log. Không dùng `assertNotIn` đơn thuần (L-V04).
- **AC4** ops sau deploy (khớp cơ chế §7.3):
  - PT kwargs trong DB = `{"days": 10, "_scheduler_job_key": "daily-backfill-prices-1700"}` (lệnh kiểm §7.2).
  - Run bù days=14 (enqueue với `_scheduler_job_key='daily-backfill-prices-1700'`) tạo ServiceRunLog + BackfillExecutionRun. Kiểm:
    - `ServiceRunLog.status` ∈ {`success`, `partial`} (code đặt `partial` khi có bất kỳ failure — `tasks.py:2148,2189`; B4 errata theo B3-r2 subq R1), `failed_count` ≤ 5% planned; status `failed`/`skipped_dedup` = AC fail.
    - `BackfillExecutionRun.status` ∈ {`success`, `partial`}, `requested_days == 14`, `planned_symbols_count` ≈ 1498, `failed_symbols_count / planned_symbols_count ≤ 5%`.
    - Số mã có DailyPrice ≥ 1349/ngày cho mỗi ngày giao dịch 07,08,09,10,11,14,15/12/2026 (lệnh §7.4). Công thức: `ngưỡng = ceil(0.90 * 1498) = 1349` (dùng đúng 1349 — B4 errata thống nhất với B3-r2); ghi rõ planned_symbols_count thực tế của run.
  - Thời lượng job đêm days=10 và run bù days=14 đo từ `BackfillExecutionRun.started_at → finished_at` (`service_ops/models.py:685-686`) và so với soft_time_limit 10800s (`tasks.py:2216`).
- **AC5** (mới, O5) theo dõi thời gian:
  - Job đêm days=10 hoàn thành < 10800s và không có `SoftTimeLimitExceeded`.
  - Run bù days=14 hoàn thành < 10800s.
  - Job sâu Chủ nhật days=1825 (VCI-only): đo thời lượng lần chạy đầu sau deploy; nếu ≥ 9000s hoặc xảy ra `SoftTimeLimitExceeded`, escalate (ghi blocker + đề xuất `max_workers>1` hoặc tách batch) — không tự ý đổi code trong slice này.

## 3. Baseline exit-code các cổng

| Cổng | Kết quả | Ghi chú |
|---|---|---|
| `node packages/web/scripts/check-multi-agent.mjs` | PASS exit 0 (chạy lại trong worktree 16/12/2026): "0 lỗi, 0 trùng số migration" | cảnh báo pre-existing về file không tồn tại không chặn |
| `node scripts/pre-push-gate.mjs` | CHƯA CHẠY | coder chạy trên VPS staging trước push (AGENT_PROTOCOL.md:454) |
| `node scripts/check-experiment-env.mjs` | CHƯA CHẠY | quét dòng mới gọi `docker run/exec/...` phải có dấu hiệu VPS (AGENT_PROTOCOL.md:477); §7.1 thêm đúng 1 lệnh `docker run` nên cổng này sẽ soi |
| BE `manage.py test data_ingest` (VPS staging) | CHƯA CHẠY | slice chưa sửa source; baseline sẽ đo sau khi coder push nhánh |
| `manage.py check` (local, nhẹ) | CHƯA CHẠY trong plan này | không bắt buộc cho plan |
| `makemigrations --check --dry-run` | CHƯA CHẠY | không có thay đổi model |

## 4. SCOPE + Non-goals + LIMIT + Rollback

**SCOPE (file chạm khi coder implement):**
- `packages/core/backend/src/data_ingest/tasks.py:78-81` — bỏ `'KBS'` khỏi `_HISTORY_PROVIDERS` (chỉ còn `'VCI'`).
- `packages/core/backend/src/vninvest_core/settings.py:790` — `days: 365` → `days: 10`; cập nhật comment :786 "365 days" → "10 days (delta)".
- `packages/core/backend/src/data_ingest/tests/test_tasks.py:168,366,408,431` — cập nhật contract providers (assert cứng §AC3).
- (Tuỳ chọn) cập nhật comment stale trong `service_ops/scheduler_catalog.py:85` ("1 năm × toàn bộ symbol") và `service_ops/registry.py:216` ("Backfills 365 days") — chỉ comment, không logic.

**Non-goals (xác nhận, KHÔNG làm):**
- Không đổi fallback chain trong `market_data/vnbroker_adapter.py` (VCI/KBS vẫn hỗ trợ ở adapter) — rủi ro fallback KBS còn sót được xử lý bằng AC đo thời lượng/số lần thử KBS (§8.1), không sửa code.
- Không đổi delay VCI (giữ 0.5s) và retry params.
- Không thêm provider mới; không đụng intraday jobs (dnse-quarterly, reconcile-eod-full-tape).
- Không đụng soft_time_limit/time_limit (10800/11400).
- Không sửa `service_ops/beat_reconcile.py` trong slice này (kwargs sync là đề xuất PR riêng — §8.1).
- Không đụng job sâu Chủ nhật (`deep-history-bootstrap-weekly`, days=1825) trong settings; rủi ro VCI-only serial được theo dõi AC5.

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

`Lessons áp dụng: [L-002, L-M02-multi-agent, L-M02-migrations, L-005, L-B01, L-B02, L-V01, L-V02, L-V03, L-V04, L-T02, L-G02, L-008, L-M05, L-M07]`

Checklist tick (đã sửa theo nội dung lesson thật — B4 errata theo B3-r2 deepseek R1, coordinator đã tự đọc lại từng file):
- [ ] L-002 (`multi-agent.md:19`): claim trước code — đã có claim commit `6a2653459`; coder không code khi claim stale.
- [ ] L-M02-`multi-agent.md:94`: branch đúng `feat/<agent>` (agent = `ingest-reduce-1216`); L-M02-`migrations.md:24` là bài đọc migration head thật — slice không migration nên N/A, ghi kèm tên file để tránh nhầm ID trùng.
- [ ] L-005 (`multi-agent.md:55`): không tạo worktree mới khi hook chưa commit; `git status --short` sạch trước. (Đã verify: hook chặn commit sai scope thật rồi thông sau migrate.)
- [ ] L-B01 (`backend.md:6`): BE test cần Postgres thật trên VPS, không SQLite.
- [ ] L-B02 (`backend.md:20`): test nằm 2 thư mục — xác nhận đường dẫn đúng trước khi kết luận lỗi test.
- [ ] L-V01 (`verification.md:10`): phép đo/script đo phải có đối chứng biết trước đáp án; lệnh kiểm tồn tại phải đọc exit code, không đọc stdout rỗng.
- [ ] L-V02 (`verification.md:35`): root cause kế thừa phải có phản chứng (fail-before chạy thật) trước khi hành động.
- [ ] L-T02 (`tooling-traps.md:66`): citation là (file, dòng, nội dung) — mở đúng file đọc đúng dòng trích nguyên văn trước khi tin.
- [ ] L-G02 (`build-gates.md:19`): không báo PASS cho thứ chưa chạy — ghi CHƯA CHẠY kèm lý do.
- [ ] L-V03 (`verification.md:57`): sau mỗi lần chạy lệnh ghi file, `git status --short` đối chiếu, không commit sản phẩm phụ mặc định.
- [ ] L-V04 (`verification.md:73`): assert giá trị thật (days==10, providers=={'VCI'}), không chỉ `assertNotIn`; có test dương tính.
- [ ] L-008 (`multi-agent.md:81`): không commit thẳng `dev` — làm trên nhánh `feat/ingest-reduce-1216`, merge qua PR. (Kỷ luật bypass hook thuộc L-M07 `multi-agent-2.md:34`, không thuộc L-008.)
- [ ] L-M05 (`multi-agent-2.md:6`): slice sửa BE ⇒ bắt buộc Docker/Postgres, không có đường skip DB; chạy test trên VPS staging.
- [ ] L-M07 (`multi-agent-2.md:34`): gate fail chỉ trong worktree ⇒ đo lại 3 lần trước khi quyết định `--no-verify`; lý do phải nằm trong commit body nếu dùng.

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

### 7.3 Timeline ops quanh mốc 17:05 ICT (chốt thứ tự)

Mục tiêu: tránh job đêm days=365 chạy thêm 1 lần sau deploy song song run bù.

1. Merge → deploy **trước 16:30 ICT**: `bash scripts/deploy-staging.sh` (deploy thật, không dùng `--verify`) rồi `bash scripts/deploy-staging.sh --verify` (O1).
2. Cập nhật PT kwargs (§7.2) và verify bằng query.
3. Restart/verify `core-beat` (`docker-compose.prod.yml:293-302`) để beat đọc DB mới.
4. 17:05 ICT: job đêm chạy với days=10 (verify ServiceRunLog/BackfillExecutionRun).
5. Sau job đêm xong: enqueue run bù days=14:
   `python manage.py shell -c "from data_ingest.tasks import backfill_daily_prices; r=backfill_daily_prices.delay(days=14, _scheduler_job_key='daily-backfill-prices-1700', trigger='operator_run_now'); print(r.id)"`
   (dùng `_scheduler_job_key='daily-backfill-prices-1700'` để task auto-tạo ServiceRunLog vì catalog có `service_key='backfill_daily_prices'` — `scheduler_catalog.py:77-84`; queue tự route `enrichment_eod` qua `TASK_ROUTES` — `queue_policy.py:136-150,218-224`; `trigger='operator_run_now'` để phân biệt run bù với run beat trong `input_summary`/`BackfillExecutionRun` — `tasks.py:1851-1855,1899-1901`.)
   Trước khi enqueue: kiểm inflight marker vắng (`cache.get('scheduler:inflight:daily-backfill-prices-1700') is None` trong Django shell — B4 errata theo B3-r2 subq R3: dedup guard `tasks.py:1818-1824` trả `skipped_dedup` TRƯỚC khi tạo ServiceRunLog nếu marker còn (TTL 7200s, chỉ bị clear ở đường terminal `:2207,:2294`); nếu bị dedup-skip thì chờ/clear marker rồi enqueue lại, không kết luận AC4 trên run bị skip). Trong lúc run bù chạy: đếm số dòng lỗi KBS trong log `vninvest-core-worker` (`grep -c kbbuddywts` trên cửa sổ run) và ghi vào evidence §7.5 (đóng B3-r2 subq R2; không đặt ngưỡng fail-slice, chỉ ghi số để theo dõi §8.2).
6. Chạy §7.4 đếm DailyPrice.

Nếu không kịp mốc 16:30 ICT: disable job trước 17:05 qua scheduler API (capability `disable` trong catalog) hoặc set PT `enabled=False` tay, cập nhật kwargs, verify, rồi re-enable cho ngày hôm sau. Không enqueue run bù cùng job_key khi job đêm đang chạy (dedup inflight chỉ bảo vệ cùng job_key).

### 7.4 Đếm DailyPrice theo ngày (AC4)

`docker exec vninvest-core-db psql -U vninvest -d vninvest_core -c "SELECT date, count(*) AS n FROM market_data_dailyprice WHERE date BETWEEN DATE '2026-12-07' AND DATE '2026-12-15' GROUP BY date ORDER BY date;"`
Ngưỡng: mỗi ngày giao dịch (07,08,09,10,11,14,15/12) ≥ 1349 mã (`ceil(0.90 × 1498) = 1349` universe fetchable — B4 errata thống nhất). Cuối tuần 12,13/12 có thể 0 hoặc dữ liệu cũ — không tính fail.

### 7.5 Evidence cần nộp

- File `docs/evidence/ingest-reduce-1216/gates.md` (lowercase) với commit sha, exit code từng cổng, AC pass/fail, và log đếm §7.4.
- Entry `docs/upgrade-standard/AUDIT_LEDGER.md` đúng scope (Rule 0/4).

## 8. Rủi ro / câu hỏi mở

1. **PT kwargs không auto-sync (đã xác minh)** → bắt buộc bước ops §7.2; nếu bỏ qua, job đêm vẫn days=365. Đề xuất PR riêng: thêm nhánh sync kwargs trong `beat_reconcile.reconcile_beat_schedule` (so sánh `json.loads(pt.kwargs)` với `schedule_def['kwargs']`, update nếu khác) để durable. Slice này cố tình không làm để giữ scope 2 dòng.
2. **Fallback KBS còn sót (O1):** adapter logic `vnbroker_adapter.py:757-773` luôn append mọi source trong `_DAILY_HISTORY_ALLOWED_SOURCES` (VCI, KBS) vào fallback_chain, nên SOC config `fallback_providers` không thể loại KBS hoàn toàn. Ops-only không khả thi. Xử lý: AC đo thời lượng job đêm/run bù (§AC5) và đếm số lần thử KBS trong log; bug `circuit_opened_at` không refresh (`vnbroker_provider_health.py:167-172`) ghi nhận follow-up, không mở rộng scope code slice này.
3. KBS bị chặn IP có thể là tạm thời; khi KBS mở chặn, thêm lại `'KBS'` vào `_HISTORY_PROVIDERS` (rollback §4).
4. VCI có dấu hiệu 418 rate-limit; giữ delay 0.5s và retry 3. Nếu VCI cũng fail, job bù days=14 có thể partial — theo dõi failed_count §7.3.
5. Baseline BE test chưa đo (CHƯA CHẠY) — coder phải đo trên VPS trước merge.
6. Test mock providers `['VCI','KBS']` cần cập nhật; coder phải đảm bảo không làm test xanh giả (chỉ đổi theo contract mới) — assert cứng §AC3.
7. **Ước lượng thời gian VCI-only (O5):**
   - n=1, workers=1, ~1498 mã (`tasks.py:1928,2017`).
   - delay VCI 0.5s/mã → sàn ~749s (`tasks.py:84-87`).
   - days=10: thêm HTTP latency/retry (tối đa 3 × backoff 0.5→2.0s, `:89-91,:751-783`) → ước lượng 1.500-4.500s, dưới 10800s.
   - run bù days=14: payload lớn hơn nhưng số request tương tự → 2.000-6.000s, dưới 10800s.
   - job sâu CN days=1825: 5.000-15.000s, **có thể vượt** 10800s → AC5 escalate.

## 9. Phản biện B3 (vòng 1) — ánh xạ objection → vị trí plan

| Objection | Loại | Đã đóng ở | Bằng chứng |
|---|---|---|---|
| O1 (deepseek) deploy `--verify` verify-only | Major | §7.3 bước 1 | `scripts/deploy-staging.sh:5-6,19-20,133` |
| O2 (deepseek) queue `enrichment_eod` | Major | §7.3 bước 5 + §3 | `queue_policy.py:136-150,218-224`; `settings.py:791` |
| O3 (deepseek+subq) ServiceRunLog run bù | Major | §AC4 + §7.3 bước 5 | `tasks.py:1838-1864`; `scheduler_catalog.py:77-84` |
| O4 (deepseek) universe 1498, ngưỡng | Major | §AC4 + §7.4 | HANDOFF:15; ledger:208 |
| O5 (deepseek+subq) thời gian VCI-only | Major | §AC5 + §8.7 | `tasks.py:1928,2017,2216` |
| O6 (subq) fallback KBS còn sót | Major | §8.2 | `vnbroker_adapter.py:757-773`; `vnbroker_provider_health.py:167-172` |
| O7 (deepseek) timeline 17:05 | Major | §7.3 | `settings.py:787-792` |
| O8 (deepseek) lessons ID sai + gates | Minor | §6 + §3 | `docs/LESSONS/*` đã mở đọc |
| O9 (subq) assert cứng providers | Minor | §AC3 | `tasks.py:2140-2141` |
| O10 (subq) citation ThreadPool :2052 | Minor | §1 dòng 4 | `tasks.py:2052` |
| O11 (deepseek) evidence lowercase | Minor | §7.5 | claim glob lowercase |

**Bác bỏ:** không bác bỏ objection nào. Tất cả được đóng trong plan. Một điểm coordinator quyết định: ops-only không thể loại KBS khỏi fallback (§8.2) do adapter append-all-allowed; vì vậy không thêm bước ops SOC, thay bằng AC đo thời lượng/số lần thử KBS.

## 10. Definition of Done

- [ ] AC1, AC2 pass (unit test).
- [ ] AC3: suite liệt kê pass trên VPS Postgres; assert cứng providers.
- [ ] AC4: PT kwargs days=10 + ServiceRunLog (`success`|`partial`, failed ≤5%) / BackfillExecutionRun xanh + đếm DailyPrice ≥ 1349/ngày cho 7 ngày giao dịch.
- [ ] AC5: job đêm days=10 < 10800s; run bù days=14 < 10800s; job sâu CN đo thời lượng.
- [ ] check-multi-agent exit 0; pre-push-gate + check-experiment-env exit 0.
- [ ] Merge `--ff-only` vào `dev`, push.
- [ ] Ledger entry + handoff ghi theo Rule 19.
