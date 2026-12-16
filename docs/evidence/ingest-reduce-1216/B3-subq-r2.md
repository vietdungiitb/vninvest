# B3 ROUND-2 VERDICT — INGEST-REDUCE-1216 (auditor: subq)

- Ngày: 2026-12-16
- Worktree: `D:\Mujoco Projects\wt\ingest-reduce-1216` · branch `feat/ingest-reduce-1216`
- HEAD khi audit: `243b29a95947196fdfb8901453ab2ed4a8baafdd` (plan gốc `892e830bd` + revision B3 vòng 1)
- Đối tượng: `docs/PLAN_INGEST_REDUCE_1216.md` (215 dòng)
- Auditor: `opencode-go/subq-savant-1.4-free#max` (plan §5 dòng 101)
- Heartbeat claim đầu phiên: OK. Phạm vi: chỉ đọc + ghi đúng file verdict này.
- Verdict vòng 1 của tôi: `docs/evidence/ingest-reduce-1216/B3-subq.md` (NEED_REVISION, O1-O5). Auditor còn lại: `docs/evidence/ingest-reduce-1216/B3-deepseek.md` (NEED_REVISION, O1-O8).

## Verdict vòng 2: AGREE (kèm reservation R1-R4)

Khẳng định lõi của plan vẫn ĐÚNG; toàn bộ objection O1-O5 vòng 1 của tôi đã được xử lý đúng hướng trong revision (O3, O4, O5 đóng hẳn; O1, O2 đóng về cơ chế nhưng còn reservation nhỏ). Không có objection vòng 1 nào của tôi bị bác bỏ mà không có bằng chứng. Các reservation R1-R4 dưới đây phải được đóng bởi đúng người ở đúng bước; R1 là mục quan trọng nhất vì AC4 hiện có mâu thuẫn nội bộ.

## Tái xác nhận khẳng định lõi (mở lại trong phiên này)

- `service_ops/beat_reconcile.py`: grep `kwargs` chỉ trả `:95` và `:108` (đều thuộc nhánh create `:55-113`); nhánh exists `:115-249` không đụng `pt.kwargs`.
- `market_data/vnbroker_adapter.py:762-767`: `fallback_chain` lọc theo SOC config nhưng sau đó vòng `for allowed in _DAILY_HISTORY_ALLOWED_SOURCES` **luôn append** mọi source allowed (VCI, KBS) còn thiếu ⇒ **khẳng định của plan §8.2 (:177) "ops-only không loại được KBS khỏi fallback" là ĐÚNG**. Đề xuất ops-only của tôi ở vòng 1 (đặt SOC `fallback_providers` không chứa kbs) **không khả thi**; tôi rút đề xuất đó.
- Hệ quả vẫn còn: KBS được thử mỗi khi VCI fail (xem R2).

## Bảng đóng/mở O1-O5 vòng 1

| O vòng 1 | Nội dung | Trạng thái r2 | Bằng chứng tôi tự đọc |
|---|---|---|---|
| O1 | Fallback KBS còn sót; circuit không throttle; thiếu định lượng | ĐÓNG về cơ chế, mở reservation R2 | plan :81,:177,:56-59; adapter :762-767; provider_health :167-172,:197-204; AC5 đo được duration thật từ `service_ops/models.py:685-686`; nhưng "đếm số lần thử KBS" không có AC/ngưỡng/cơ chế |
| O2 | AC4 ServiceRunLog của run bù bất khả thi | ĐÓNG về cơ chế, mở reservation R1 + R3 | plan :51,:158-159 dùng `_scheduler_job_key='daily-backfill-prices-1700'`; `scheduler_catalog.py:84` có `service_key='backfill_daily_prices'`; `service_ops/registry.py:213` đăng ký service; `tasks.py:1838-1856` tạo run log; nhưng `tasks.py:2148,:2189` set status `partial` khi có bất kỳ failure |
| O3 | Assert cứng providers (L-V04) | ĐÓNG | plan :48; `tasks.py:2141` `'providers': providers` có thật trong return; `:2202` trong output_summary |
| O4 | workers=1 / nhánh tuần tự không được ghi nhận | ĐÓNG | plan :20,:182-187; AC5 :56-59 có escalate cho job sâu CN; `tasks.py:1928,:2017,:2216` |
| O5 | Citation ThreadPool lệch | ĐÓNG | plan :20 cite `tasks.py:2052` (ThreadPool) + `:2017` (tuần tự) — đúng |

## Reservations (phải đóng, kèm người đóng + bước)

### R1 [Cần đóng - AC mâu thuẫn] AC4 đòi ServiceRunLog `success` trong khi cho phép fail ≤5%

- Plan :52: `ServiceRunLog.status == 'success'`, `failed_count ≤ 5% planned`.
- Thực tế: `data_ingest/tasks.py:2148` và `:2189`: `_final_status = 'partial' if all_failed else 'success'` ⇒ chỉ cần 1 mã fail là `partial`. Với 1-5% failure (điều AC cho phép), AC4 dòng 52 **không thể xanh**.
- Cùng lúc dòng 53 lại viết đúng cho BackfillExecutionRun (`success'/'partial'`) → nội bộ AC4 không nhất quán.
- Người đóng: **coordinator, tại B4** (sửa dòng 52 thành chấp nhận `success`/`partial` khi `failed_count ≤ 5% planned`, hoặc siết tolerance về 0). Không đóng thì B8 sẽ phải waiver.

### R2 [Cần đóng - đo thiếu] §8.2 hứa "đếm số lần thử KBS" nhưng AC5 không có mục này

- Plan :177 hứa "đếm số lần thử KBS trong log"; AC5 :56-59 chỉ có thời lượng + SoftTimeLimitExceeded, không có ngưỡng/số kỳ vọng cho KBS attempts.
- Thời lượng thì đo được thật và có ngưỡng rõ (`BackfillExecutionRun.started_at → finished_at`, `service_ops/models.py:685-686`; ngưỡng <10800s, escalate ≥9000s) — phần này đạt.
- KBS attempts: không có metric sẵn; muốn đo phải grep log warning `fetch_daily_history KBS failed` (`vnbroker_adapter.py:838`).
- Người đóng: **coder, tại B7** (thêm 1 dòng đếm log vào `gates.md`) hoặc **coordinator, tại B4** bỏ câu hứa khỏi §8.2 nếu chấp nhận không đo.

### R3 [Cần đóng - edge case] Run bù có thể bị dedup skip trước khi tạo ServiceRunLog

- Run bù dùng cùng job key với job đêm (plan :158). Dedup cache: `tasks.py:1818-1824` (key `scheduler:inflight:<job_key>`, TTL 7200s) return `{'status':'skipped_dedup'}` **trước** khối tạo ServiceRunLog `:1827-1864`.
- Cache được clear ở đường thành công `:2207` và soft-timeout `:2294`, nhưng KHÔNG clear nếu worker chết cứng (kill/OOM).
- Người đóng: **ops, tại §7.3 bước 5** — sau enqueue, kiểm ServiceRunLog mới/BackfillExecutionRun mới tồn tại; nếu `skipped_dedup` thì xoá cache hoặc chờ, không kết luận AC4 fail.

### R4 [Editorial, không chặn] Lỗi nhỏ do revision

- Plan :48 ghi "(O3/O8)" nhưng §9 :201 gọi đúng là "O9 (subq)" → lệch số hiệu nội bộ.
- Plan :54: `ceil(0.90 * 1498) = 1349` nhưng lại "làm tròn 1348 cho an toàn" — 1348 là làm tròn XUỐNG dưới 90% (1348/1498 = 89.99%), không phải an toàn hơn; §7.4 :167 dùng 1348. Không ảnh hưởng code, nên chốt 1 con số.
- Người đóng: **coordinator, tại B4** (sửa text).
## Bảng kiểm chứng citation MỚI của revision

| Plan (rev) | Tôi tự đọc | Kết quả |
|---|---|---|
| :20 ThreadPoolExecutor `tasks.py:2052`; tuần tự `:2017` | `:2052` `ThreadPoolExecutor(max_workers=workers)`; `:2017` nhánh serial | KHỚP |
| :22 queue thật `enrichment_eod` (`queue_policy.py:136-150`) | :136-150 domain `offhours_eod` → queue `enrichment_eod`, `periodic_tasks` chứa `daily-backfill-prices-1700` | KHỚP |
| :22 `settings.py:791` literal chỉ là fallback | :791 `SCHEDULER_QUEUE_MAP.get(..., 'enrichment_offhours')`; map thật từ `queue_policy.py:227-233` | KHỚP |
| :27 universe ~1498 (`HANDOFF...S1S3.md:15`; `CODE_CHANGE_AUDIT_LEDGER.md:208`) | HANDOFF:15 "1.942 → 1.498 giữ / 444 bỏ ... VCI sau lọc 1497/1498"; ledger Entry 743 cùng số 1497/1498 | KHỚP |
| :28 `--verify` là verify-only (`deploy-staging.sh:5-6,19-20,133`) | :5-6 comment; :19-20 `VERIFY_ONLY`; :133 `if VERIFY_ONLY then verify; exit` | KHỚP |
| :29 run_now (`scheduler.py:543-594`) | :543-594 đọc settings kwargs (:546-548), pre-create ServiceRunLog (:567-577), truyền `service_run_log_id` + `_scheduler_job_key` (:579-580) | KHỚP |
| :30 BackfillExecutionRun (`tasks.py:1888-1911,2144-2166`) | create :1902-1911 (`requested_days`, `planned_symbols_count`); finalize :2144-2166 (`status`, counters, `finished_at`) | KHỚP |
| :48 `result['providers']` nguồn `tasks.py:2140-2141` | :2140 `'per_provider'`, :2141 `'providers': providers` | KHỚP |
| :55 duration từ `service_ops/models.py:685-686` | `started_at` :685, `finished_at` :686 | KHỚP |
| :155 `docker-compose.prod.yml:293-302` | core-beat block :293, container_name :302 | KHỚP |
| :171 evidence lowercase | claim glob `docs/evidence/ingest-reduce-1216/**` (`docs/CLAIMS.md:2199`) | KHỚP |
| :177 adapter append-all-allowed (`vnbroker_adapter.py:757-773`) | :762-767 đúng hành vi append mọi allowed source | KHỚP |
| :177 circuit bug (`vnbroker_provider_health.py:167-172`) | :167-172 không refresh `circuit_opened_at` khi fail lại | KHỚP |
| :54 `ceil(0.90 * 1498) = 1349` → "1348 cho an toàn" | 0.9×1498 = 1348.2, ceil = 1349; dùng 1348 là làm tròn xuống | CHÊNH NHẸ (R4) |

## Đánh giá AC1-AC5 sau revision

- AC1, AC2: đo được, không đổi.
- AC3: đo được; assert cứng đã chốt và `result['providers']` tồn tại thật (`tasks.py:2141`).
- AC4: cơ chế ServiceRunLog/BackfillExecutionRun đã nhất quán với `tasks.py:1838-1864` + `scheduler_catalog.py:77-84`; còn R1 (status) và R3 (dedup edge).
- AC5: đo được; ngưỡng rõ; chỉ thiếu phần đếm KBS attempts (R2).
- Không có AC nào còn "không kiểm được" ngoài R1.

## Điểm plan đúng cần giữ

1. Khẳng định lõi PT kwargs chỉ set lúc create + bước ops §7.2 (không đổi qua revision).
2. Kết luận "ops-only không loại được KBS khỏi fallback" (§8.2) — đúng theo `vnbroker_adapter.py:762-767`; xử lý bằng AC5 duration thay vì mở scope code là hợp lý.
3. Queue thật `enrichment_eod` và `--verify` verify-only đã được sửa đúng (deepseek O1/O2).
4. Timeline ops trước 17:05 + đường disable job (§7.3).
5. Assert cứng providers (AC3) và cập nhật lessons đúng ID kèm tên file (§6).
6. Giữ nguyên scope 2 dòng source + rollback; các xử lý thêm đều ở AC/ops.

## Kết luận

Plan đủ điều kiện để coder bắt đầu sau khi R1 (bắt buộc) và tốt nhất là R2-R4 được coordinator sửa ở B4. Không có blocker kỹ thuật nào trong scope code.