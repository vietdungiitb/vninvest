# B3 VERDICT — INGEST-REDUCE-1216 (auditor: subq)

- Ngày: 2026-12-16
- Worktree: `D:\Mujoco Projects\wt\ingest-reduce-1216` · branch `feat/ingest-reduce-1216`
- HEAD khi audit: `892e830bdcc46cf7d639fef74565e641f20c2438` = commit của plan (`docs(plan): INGEST-REDUCE-1216 - go KBS + giam days job dem`), không có commit verdict nào sau đó.
- Đối tượng: `docs/PLAN_INGEST_REDUCE_1216.md` (163 dòng) tại HEAD trên.
- Auditor: `opencode-go/subq-savant-1.4-free#max` (một trong 2 auditor khai ở plan §5 dòng 85; auditor còn lại `opencode/deepseek-v4.1-flash-free#max`).
- Claim: `INGEST-REDUCE-1216` in-progress tại `docs/CLAIMS.md:2199`; heartbeat đầu phiên OK.
- Phạm vi: chỉ đọc + ghi đúng file verdict này; không sửa source/test/plan.

## Verdict: NEED_REVISION

Khẳng định lõi của plan là ĐÚNG (mục ngay dưới). Nhưng còn 2 điểm phải sửa trong plan trước khi code: **O1** (fallback chain vẫn gọi KBS cho mỗi mã VCI-fail) và **O2** (AC4 đòi đọc ServiceRunLog của run bù nhưng lệnh §7.3 không tạo ra nó). O3/O4/O5 là các điểm nhỏ nên đóng cùng lúc khi revise.

## Đồng ý khẳng định lõi (tự trace độc lập): PeriodicTask.kwargs không tự cập nhật

Tôi tự đọc và **đồng ý** với plan §1: `service_ops/beat_reconcile.py` chỉ set `kwargs` ở nhánh CREATE.

- `beat_reconcile.py:49-53`: lấy PT theo tên, `exists = True/False`.
- `beat_reconcile.py:55-113`: nhánh `if not exists:`; `kwargs = schedule_def.get("kwargs")` (:95) chỉ nằm trong nhánh này; `PeriodicTask.objects.create(... kwargs=json.dumps(kwargs) if kwargs else "{}" ...)` (:101-108).
- Nhánh exists `beat_reconcile.py:115-249` chỉ đồng bộ: enabled (:116-122), interval số (:127-144), crontab (:146-207), queue (:209-223), expire_seconds (:225-237), crontab timezone (:239-249). Grep `kwargs` trong file chỉ trả đúng 2 dòng :95 và :108.
- Beat runtime đọc lịch từ DB: `packages/core/backend/entrypoint.sh:76` dùng `--scheduler django_celery_beat.schedulers:DatabaseScheduler`.
- Cùng loại vấn đề đã được ghi nhận trước đây: `data_ingest/migrations/0003_fix_corporate_beat_task.py:3-5` ("Changing CELERY_BEAT_SCHEDULE in settings does NOT rewrite existing PeriodicTask rows").
- reconcile chạy mỗi 5 phút: `vninvest_core/settings.py:737-742` (schedule 300.0 ở :739).

=> Kết luận: sau deploy, PT `daily-backfill-prices-1700` trong DB **không** tự nhận `days=10`; bước ops §7.2 là bắt buộc. Khi rollback (KBS mở chặn) cũng phải làm lại bước ops tương tự.

## Objections

### O1 [Major] Fallback chain của daily-history vẫn gọi KBS cho mỗi mã VCI-fail; plan xếp non-goal mà không định lượng rủi ro

Bằng chứng (tự đọc):
- `packages/core/backend/src/market_data/vnbroker_adapter.py:33`: `_DAILY_HISTORY_ALLOWED_SOURCES = ('VCI', 'KBS')`.
- `vnbroker_adapter.py:762-772`: `fallback_chain` ghép từ SOC config + allowed sources; `sources_to_try = [primary] + fallback_chain` ⇒ khi primary là VCI, KBS vẫn nằm trong danh sách thử.
- `market_data/vnbroker_provider_health.py:52`: default `'fallback_providers': ['kbs', 'dnse']`.
- `vnbroker_adapter.py:788-792`: chỉ skip khi circuit OPEN; `:835-838` ghi nhận failure; `:841-843` nuốt lỗi và trả `[]`.
- `data_ingest/tasks.py:886-892` (`_fetch_daily_history_with_retry`): chỉ retry khi có exception; vì `fetch_daily_history` không raise, mỗi mã VCI-fail đốt **đúng 1 lần thử KBS** (không nhân 3).
- Circuit breaker không chặn hiệu quả sau cooldown đầu: `vnbroker_provider_health.py:167-172` không refresh `circuit_opened_at` khi fail lại; `:197-204` hết cooldown ⇒ chuyển HALF_OPEN và cho qua; `:190-191` HALF_OPEN cũng đi tiếp. Nghĩa là sau ~5 phút đầu, **mỗi** mã VCI-fail lại thử KBS một lần.
- Timeout: `service_ops/domain_configs/vnbroker.py:58-60` default connect 10s / read 30s (enforcement thật nằm trong package `vnbroker` — dependency không có source trong repo ⇒ mức timeout thực tế CHƯA XÁC MINH được từ repo; ít nhất 10s connect theo cấu hình khai báo).

Tác động: VCI có dấu hiệu 418 rate-limit (plan §8.3). Nếu hàng trăm mã fail VCI, mỗi mã cộng thêm một connect-timeout KBS ⇒ có thể cộng hàng chục phút tới hàng giờ vào job đêm, đúng thứ slice này muốn giảm, và có thể chạm `soft_time_limit=10800` (`tasks.py:2216`).

Đề xuất (tối thiểu, coordinator/Owner chọn):
(a) thêm bước ops đặt SOC `fallback_providers` không chứa `kbs` trong thời gian KBS bị chặn (không cần đổi code adapter), hoặc
(b) thêm AC đo duration job đêm + số lần thử KBS, hoặc
(c) guard hẹp trong adapter cho backfill.
Không có 1 trong 3 thì rủi ro này chưa được đóng ở bất kỳ bước nào.

### O2 [Major] AC4 không đo được bằng lệnh §7.3: ServiceRunLog của run bù không tồn tại

Bằng chứng (tự đọc):
- `data_ingest/tasks.py:1838-1856`: ServiceRunLog chỉ được tạo khi `_scheduler_job_key` có trong `CATALOG_JOB_METADATA` và entry có `service_key`; nếu không ⇒ `service_run_log = None`.
- `service_ops/scheduler_catalog.py:77`: chỉ có entry `daily-backfill-prices-1700`; không tồn tại entry `manual-backfill-05-15` (grep `manual-backfill` toàn BE: 0 match).
- Plan §7.3 (:135) enqueue bằng `backfill_daily_prices.delay(days=14, _scheduler_job_key='manual-backfill-05-15')` ⇒ không có ServiceRunLog; chỉ có `BackfillExecutionRun` với `job_key='manual-backfill-05-15'` (`tasks.py:1902-1911`).
- AC4 (:45) lại đòi "ServiceRunLog của run bù: status success, failed_count ≤ 5% planned" ⇒ không có đối tượng để kiểm.

Đề xuất: chọn một hướng rõ ràng — (a) tạo trước ServiceRunLog và truyền `service_run_log_id` khi enqueue; (b) dùng run_now của scheduler (nhưng khi đó days lấy từ PT = 10, không phải 14); hoặc (c) đổi AC4 sang kiểm `BackfillExecutionRun` (requested_days=14, counters) của run bù và chỉ áp ServiceRunLog cho run beat đêm.
### O3 [Minor] L-V04: câu assert cập nhật ở `test_tasks.py:168` chưa được chốt dạng chính xác, dễ xanh giả

- Hiện tại `data_ingest/tests/test_tasks.py:168`: `self.assertIn('KBS', result['per_provider'])` — sẽ đỏ sau khi gỡ KBS nếu không sửa (đúng như plan nêu ở AC3).
- Nhưng plan (:41) chỉ nói "bỏ KBS". Nếu coder thay bằng `assertNotIn('KBS', result['per_provider'])` thì test vẫn XANH khi `per_provider` rỗng (ví dụ bucket lỗi bị nuốt ở `tasks.py:932-935` hoặc stats không được ghi). Đó là vi phạm L-V04 đúng nghĩa.
- Đề xuất chốt cứng: `assertEqual(set(result['per_provider']), {'VCI'})`, thêm `assertEqual(result['providers'], ['VCI'])` (nguồn: `tasks.py:2140-2141`), và với run log `assertEqual(service_run_log.output_summary['providers'], ['VCI'])` (thay mock :366/:408/:431 bằng giá trị mới) thay vì chỉ sửa cho hết đỏ.

### O4 [Minor] Hệ quả "chỉ còn 1 provider" chưa được plan ghi: workers=1 → nhánh tuần tự; scheduler catalog vẫn hợp lệ

- `tasks.py:1928`: `workers = max_workers or n`; với n=1 ⇒ workers=1.
- `tasks.py:2017`: `if workers <= 1 or len(non_empty_buckets) <= 1:` ⇒ chạy nhánh tuần tự, mỗi bucket một luồng.
- Hệ quả: bucket VCI tăng gấp đôi số mã (~1498) và chạy đơn luồng; riêng inter-symbol delay 0.5s (`tasks.py:84-87`) đã ≥ 12.5 phút. Không phải blocker (vì days 365→10 giảm mạnh phần fetch), nhưng plan nên ghi 1 dòng xác nhận và đối chiếu `soft_time_limit` 10800 (`tasks.py:2216`).
- `service_ops/scheduler_catalog.py:85`: `max_expected_run_seconds: 10800` vẫn là upper bound an toàn sau khi giảm tải (không cần đổi; chỉ comment "1 năm" thành stale). Tương tự `service_ops/registry.py:216` (description "Backfills 365 days") thành stale sau thay đổi.

### O5 [Minor] Citation lệch nhẹ: ThreadPool không nằm ở 1926-1933

- Plan §1 dòng 18 ghi "round-robin + ThreadPool | tasks.py:1926-1933".
- Thực tế: round-robin/buckets đúng ở :1926-1933; `ThreadPoolExecutor` ở `tasks.py:2052`, nhánh tuần tự ở :2017. Không ảnh hưởng kết luận, nhưng nên sửa citation để L-V01 đúng.

## Đánh giá fail-before và AC1-AC4

**Fail-before (câu hỏi 4):**
- `assert _HISTORY_PROVIDERS == ['VCI']`: hiện ĐỎ vì :78-81 có KBS → XANH sau sửa. Đạt.
- `assert settings['daily-backfill-prices-1700']['kwargs']['days'] == 10`: hiện ĐỎ vì :790 = 365 → XANH sau sửa. Đạt.
- Không có test hiện có nào assert days=365 (grep `daily-backfill-prices-1700` trong tests chỉ thấy dùng job key, không assert days) ⇒ không vỡ ngoài dự kiến ở phần days.
- `test_tasks.py:168` hiện XANH, sẽ ĐỎ **sau** thay đổi nếu không cập nhật; plan đã nêu đúng. Các mock `:366`, `:408`, `:431` không tự vỡ (chúng chỉ feed giá trị vào `ingest_daily_prices`), nhưng nên cập nhật đồng bộ để không ghi contract cũ.
- Lưu ý L-V04: chỉ `assertEqual`/`assertIn` giá trị cụ thể mới chứng minh được; xem O3.

**AC1-AC4 (câu hỏi 5):**
- AC1: đo được (unit test import module).
- AC2: đo được (unit test đọc settings); nhánh Chủ nhật 1825 được giữ đúng (`settings.py:851-856`).
- AC3: đo được trên VPS staging; toàn bộ test được liệt kê đều tồn tại: `test_tasks.py:89,:355,:379`; `test_price_migration_pause.py:37`; `test_reconcile_beat_1730.py` đúng 3 test (:22,:37,:49); fixture `test_scheduler_catalog.py:51` không assert days.
- AC4: PT kwargs đo được (§7.2); đếm DailyPrice đo được (§7.4); **ServiceRunLog thì KHÔNG** với lệnh §7.3 (O2).
- **AC còn thiếu:** (a) đo thời lượng job đêm / số lần gọi KBS sau thay đổi (O1); (b) assertion chính xác contract providers (O3).

## Bảng kiểm chứng citation

| Plan nói (file:line) | Tôi tự đọc | Kết luận |
|---|---|---|
| `_HISTORY_PROVIDERS = ['VCI','KBS']` — `tasks.py:78-81` | :78-81 đúng nội dung | KHỚP |
| delay/retry — `tasks.py:84-91` | VCI 0.5, KBS 0.12 (:84-87), default 0.12 (:88), retry 3/0.5/2.0 (:89-91) | KHỚP |
| round-robin + ThreadPool — `tasks.py:1926-1933` | round-robin đúng :1926-1933; ThreadPool ở :2052; tuần tự :2017 | KHỚP MỘT PHẦN (O5) |
| soft_time_limit — `tasks.py:2211-2217` | time_limit=11400 (:2215), soft=10800 (:2216) | KHỚP |
| beat days=365 — `settings.py:787-792` | :790 `'kwargs': {'days': 365, ...}`; comment :786 | KHỚP |
| weekly days=1825 — `settings.py:851-856` | :854 | KHỚP |
| DailyPrice staging facts — DB staging | Không có trong repo | CHƯA XÁC MINH (plan ghi đúng, L-V02) |
| beat_reconcile :29-254, kwargs chỉ :95/:108, exists :115-249 | Đúng từng ý; crontab sync :146-207 (plan ghi :146-208) | KHỚP (lệch 1 dòng) |
| reconcile-beat-schedule-5m 300s — `settings.py:737-742` | :737-742, schedule 300.0 :739 | KHỚP |
| Test lines :168,:366,:408,:431 | :168 `assertIn('KBS', per_provider)`; :366/:408 mock providers; :431 `assertEqual(...['providers'], ['VCI','KBS'])` | KHỚP |
| Runbook test trên VPS §12.3 | `docs/STAGING_VPS_RUNBOOK.md:442` | KHỚP |
| Claim commit `6a2653459` | Tồn tại (commit, docs/CLAIMS.md +1 dòng; claim :2199) | KHỚP |
| check-multi-agent PASS (baseline §3) | Không chạy lại trong phiên audit này | CHƯA CHẠY (không xác minh) |

## Điểm plan đúng cần giữ

1. Phát hiện cốt lõi: PT kwargs chỉ set lúc create ⇒ bắt buộc bước ops §7.2 sau deploy. Đây là giá trị lớn nhất của plan; giữ nguyên và giữ AC4 kiểm PT kwargs.
2. Không đụng job sâu Chủ nhật (days=1825) và không đụng soft/time limit, intraday jobs — scope đúng.
3. Giữ `KBS` trong adapter cho các luồng khác (price board, intraday, company info mặc định KBS) — gỡ KBS chỉ khỏi backfill daily history là đúng hướng.
4. Rollback 2 dòng rõ ràng (§4) + bước ops rollback.
5. Trung thực CHƯA XÁC MINH cho số liệu staging DB (§1 dòng 22, §8.4) — đúng L-V02.
6. Fail-before bắt buộc và ý thức "không làm test xanh giả" (§7.1, AC3 note).
7. Danh sách test AC3 chính xác (tên + số lượng đúng).
8. Identity block có 2 auditor khác family (plan :85).

## Ghi chú ngoài scope (không phải objection)

- `market_data/promotion_fast_path.py:101-107` truyền `requested_days` — không phải tham số của `backfill_daily_prices` (signature `tasks.py:2218-2230`). Đây là bug có sẵn từ trước, không do slice này gây ra; không sửa trong slice này nhưng nên ghi nhận lại (có thể mất tác dụng targeted repair nếu Celery raise TypeError).
- `data_ingest/tasks.py:2588` `_MAX_BACKFILL_DAYS = 30` là hằng số chết (không dùng) — không liên quan slice.
- `_PROVIDER_INTER_SYMBOL_DELAY['KBS']` (:86) giữ lại là vô hại (chỉ dùng khi provider KBS được truyền trực tiếp vào `_fetch_and_upsert_bucket`).