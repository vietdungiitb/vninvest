# B3 VERDICT VÒNG 2 — INGEST-REDUCE-1216 (auditor: deepseek)

- Ngày: 2026-12-16
- Worktree: `D:\Mujoco Projects\wt\ingest-reduce-1216` · branch `feat/ingest-reduce-1216`
- HEAD khi audit: `243b29a95947196fdfb8901453ab2ed4a8baafdd` (`docs(plan): INGEST-REDUCE-1216 revision B3 vong 1 - dong O1-O11`); chuỗi trước: `666fef669` (verdict subq) ← `211add380` (verdict deepseek vòng 1) ← `892e830bd` (plan gốc).
- Đối tượng: `docs/PLAN_INGEST_REDUCE_1216.md` (214 dòng) tại HEAD trên.
- Auditor: `opencode/deepseek-v4.1-flash-free#max` (khai ở plan §5 dòng 101; là tác giả O1–O8 vòng 1 trong `docs/evidence/ingest-reduce-1216/B3-deepseek.md`).
- Claim: `INGEST-REDUCE-1216` in-progress; heartbeat đầu phiên OK (`npm run claim:heartbeat -- --slice INGEST-REDUCE-1216` exit 0).
- Phạm vi: chỉ đọc + ghi đúng file verdict này; không sửa plan/source/test.

## Verdict: AGREE (3 reservation Minor — 0 Major mở)

6/6 objection Major vòng 1 của tôi (O1–O5, O7) đã đóng đúng bằng chứng mới; O8 đóng; O6 đóng phần cổng + phần lớn checklist nhưng còn 4 dòng lessons map sai nội dung (R1). Revision không tạo lỗi mới ảnh hưởng code/ops; còn 2 điểm nhỏ về số học ngưỡng và nhãn trigger cần coder/ops chốt khi thi hành (R2, R3). Không objection nào đòi sửa source ngoài SCOPE 2 dòng.

## 1. Bảng đóng/mở O1–O8 vòng 1 (tự mở file:line kiểm lại)

| ID | Mức | Revision sửa ở | Bằng chứng tôi tự đọc lại | Kết luận |
|---|---|---|---|---|
| O1 | Major | §7.3 bước 1 (plan:153) | `scripts/deploy-staging.sh:5-6` (`--verify` chỉ kiểm tra), `:19-20` (`VERIFY_ONLY=1`), `:133` (exit trước deploy), `:135-166` (deploy thật, tự gọi `verify` ở `:166`) | **ĐÓNG** — lệnh `--verify` thứ hai sau deploy là thừa nhưng vô hại |
| O2 | Major | §1 dòng 22 + §7.3 bước 5 (plan:159) | `queue_policy.py:136-150` (offhours_eod → `enrichment_eod`, route `data_ingest.tasks.backfill_daily_prices`), `:218-224` (`build_task_routes`), `:227-233` (`build_scheduler_queue_map`); `settings.py:791` | **ĐÓNG** |
| O3 | Major | AC4 (plan:51-53) + §7.3 bước 5 (plan:158-159) | `tasks.py:1838-1856` (auto-create ServiceRunLog khi catalog có `service_key`), `:1815-1826` (dedup inflight), `:1888-1911` (BackfillExecutionRun create, `requested_days=days`), `:2144-2166` (finalize); `scheduler_catalog.py:77-84`; `registry.py:213,:269`; `models.py:674-686`; `scheduler.py:543-594` | **ĐÓNG** (kèm R3 về nhãn trigger) |
| O4 | Major | AC4 (plan:53-54) + §7.4 (plan:166-167) | `HANDOFF_2026-11-30_SSOT_REALTIME_S1S3.md:15` (1.942 → 1.498); `CODE_CHANGE_AUDIT_LEDGER.md:208` (1497/1498); `market_data/models.py:63-70,:113` (bảng `market_data_dailyprice`, cột `date`, unique symbol+date); `tasks.py:162-173` (universe) | **ĐÓNG** (kèm R2 về 1348/1349) |
| O5 | Major | AC5 (plan:56-59) + §8.7 (plan:182-187) | `tasks.py:1926-1933` (n=1 ⇒ `workers = max_workers or n = 1`), `:2017` (nhánh tuần tự), `:84-91` (delay VCI 0.5s, retry 3/0.5→2.0s), `:2211-2216` (`soft_time_limit=10800`), `:2249-2295` (handler soft-limit + clear inflight), `:2052` (ThreadPool chỉ khi >1); `models.py:685-686` (`started_at`/`finished_at`) | **ĐÓNG** |
| O6 | Minor | §6 (plan:106-119) + §3 (plan:66-67) + DoD (plan:213) | Đúng: L-002 `multi-agent.md:19`; L-005 `:55`; L-B01 `backend.md:6`; L-B02 `:20`; L-V03 `verification.md:57`; L-V04 `:73`; L-M05 `multi-agent-2.md:6`; 2 cổng `AGENT_PROTOCOL.md:454,:477` + `scripts/pre-push-gate.mjs`, `scripts/check-experiment-env.mjs` tồn tại. Còn sai: L-V01 → `verification.md:10` thật là "phép đo phải có đối chứng", không phải cite file:line (cite đúng là L-T02 `tooling-traps.md:66`); L-V02 → `verification.md:35` thật là "root cause kế thừa phải có phản chứng", không phải "không suy diễn PASS" (đúng là L-G02 `build-gates.md:19`); L-M02 → `migrations.md:24` là "đọc migration head thật", `multi-agent.md:94` là "branch feat/<agent>", không phải "không commit thẳng dev" (đúng là L-008); L-008 `multi-agent.md:81` thêm "không bypass hook" (thuộc L-M07 `multi-agent-2.md:26,:34`) | **ĐÓNG MỘT PHẦN** → R1 |
| O7 | Major | §7.3 (plan:149-162) | `settings.py:789` (crontab 17:05), `:737-742` (reconcile 300s); deploy `up -d` `deploy-staging.sh:153` restart `core-beat` (`docker-compose.prod.yml:293-302`); `beat_reconcile.py:21-27` (daily job KHÔNG trong CRITICAL_JOBS) + `:115-122` (chỉ re-enable critical) ⇒ disable tay bền qua reconcile; `tasks.py:1815-1826` (dedup theo cùng job_key) | **ĐÓNG** — lưu ý nếu phải dùng fallback disable: AC5 bullet "job đêm days=10" chỉ đo được ở đêm kế tiếp, ghi rõ trong evidence |
| O8 | Minor | §7.5 (plan:171) | grep plan không còn `evidence/INGEST` viết hoa, không còn `manual-backfill`; claim glob `docs/evidence/ingest-reduce-1216/**` lowercase | **ĐÓNG** |

## 2. Reservation (Minor, không chặn bắt đầu code — phải đóng trước merge)

### R1 — Checklist lessons §6 còn 4 dòng map sai (owner: planner/doc-updater, đóng trước commit đầu tiên của coder ở B6)
- plan:114 `L-V01 (verification.md)` mô tả "cite file:line cho mọi claim" — sai nội dung L-V01 (`verification.md:10`: script đo phải chạy control đối chứng). Ý "cite file:line phải mở đúng file" là **L-T02** (`tooling-traps.md:66-75`).
- plan:115 `L-V02 (verification.md)` mô tả "không suy diễn PASS khi chưa đo" — sai nội dung L-V02 (`verification.md:35-47`: root cause kế thừa phải có phản chứng). Ý "không báo PASS cho thứ chưa chạy" là **L-G02** (`build-gates.md:19`).
- plan:110 `L-M02` gán nội dung "không commit thẳng `dev`" — sai cả 2 file: `migrations.md:24` là "đọc migration head thật"; `multi-agent.md:94` là "branch phải là `feat/<tên-agent>`". Nội dung "không commit thẳng dev" thuộc **L-008** (`multi-agent.md:81-92`).
- plan:118 `L-008` thêm "không bypass hook" — ngoài phạm vi L-008; thuộc **L-M07** (`multi-agent-2.md:26,:34`).
- Ghi chú truy vết: bảng §9 (plan:191-203) đánh số lại objection deepseek (O6 lessons → O8, O8 lowercase → O11). Nội dung đúng nhưng lệch số với verdict vòng 1; khi ghi ledger nên dẫn kèm tên file verdict để tránh nhầm.

### R2 — Ngưỡng AC4 tự mâu thuẫn 1 mã (owner: coder, ghi vào `docs/evidence/ingest-reduce-1216/gates.md` ở B7)
- plan:54 ghi "ngưỡng = ceil(0.90 * 1498) = 1349 → làm tròn 1348 cho an toàn". Số học: 0.90 × 1498 = 1348.2 → ceil = **1349**; 1348/1498 = 89.99% (< 90%). Dùng 1349, hoặc giữ 1348 nhưng ghi rõ lý do chọn ngưỡng thấp hơn và giữ `planned_symbols_count` thực tế của run trong evidence.

### R3 — Run bù bị gắn nhãn `beat_schedule` (owner: ops, áp dụng ở §7.3 bước 5 và ghi evidence B7)
- Lệnh plan:158 `.delay(days=14, _scheduler_job_key='daily-backfill-prices-1700')` không truyền `trigger` ⇒ `trigger` mặc định `'beat_schedule'` (`tasks.py:2228`, nhánh `:1899-1901`), ServiceRunLog ghi `triggered_by='beat_schedule'` (`tasks.py:1851-1855`) ⇒ run bù không phân biệt với run beat ở 2 field này. AC4 vẫn phân biệt được bằng `requested_days == 14` nên không chặn; nên thêm `trigger='operator_run_now'` và chạy lệnh trong container (`docker exec vninvest-core-api python manage.py shell -c ...` — ngữ cảnh plan:141).

## 3. Bảng kiểm chứng citation mới của revision

| Plan nói | Tôi tự đọc | Kết luận |
|---|---|---|
| §7.3 bước 1: deploy thật rồi `--verify` (plan:153) | `deploy-staging.sh:133` verify-only exit; `:135-166` deploy thật; `:166` tự verify | KHỚP |
| §7.3 bước 3: restart/verify `core-beat` (`docker-compose.prod.yml:293-302`) | `:293-302` là service `core-beat`; deploy `up -d` `:153` | KHỚP |
| §7.3 bước 5: auto ServiceRunLog nhờ catalog `service_key` (plan:159) | `tasks.py:1838-1856`; `scheduler_catalog.py:77-84`; `registry.py:213,:269` | KHỚP |
| §7.3 bước 5: queue tự route `enrichment_eod` (plan:159) | `queue_policy.py:136-150,:218-224` | KHỚP |
| AC4: BackfillExecutionRun có `requested_days`, `planned_symbols_count`, `failed_symbols_count` (plan:53) | `tasks.py:1888-1911,:2144-2166`; `models.py:674-686` | KHỚP |
| AC5: đo bằng `started_at → finished_at` (plan:55) | `models.py:685-686` | KHỚP |
| §8.7: `workers=1`, nhánh tuần tự (plan:183) | `tasks.py:1928,:2017` | KHỚP |
| §8.7: sàn ~749s = 0.5s × 1498 (plan:184) | `tasks.py:84-87`; `HANDOFF…:15` (1.498) | KHỚP (số học đúng) |
| AC4: `planned_symbols_count ≈ 1498` (plan:53) | `HANDOFF…:15` (1.498 giữ); `LEDGER:208` (1497/1498) | KHỚP |
| §1 dòng 9/10: kwargs chỉ set lúc create; reconcile 300s | `beat_reconcile.py:95,:108`; nhánh exists `:115-249` không đụng kwargs; `settings.py:737-742` | KHỚP |
| §3: `pre-push-gate` + `check-experiment-env` là cổng thật (plan:66-67) | `AGENT_PROTOCOL.md:454,:477`; 2 script tồn tại trong `scripts/` | KHỚP |
| §6 checklist lessons (6 dòng đúng + 4 dòng sai như R1) | `verification.md:10,:35`; `migrations.md:24`; `multi-agent.md:81,:94` | KHÔNG khớp một phần (R1) |
| §7.5 evidence lowercase (plan:171) | plan không còn path viết hoa; claim glob lowercase | KHỚP |

## 4. Điểm plan đúng — giữ nguyên khi coder thi hành

1. Phát hiện lõi: PT `kwargs` chỉ set ở nhánh create (`beat_reconcile.py:95,:108`), nhánh exists `:115-249` không sync kwargs; reconcile 5 phút (`settings.py:737-742`) ⇒ bước ops §7.2 là bắt buộc, rollback ops cũng phải làm lại.
2. §7.3 giờ chốt đúng thứ tự: deploy thật → UPDATE PT kwargs → restart/verify beat → 17:05 job days=10 → run bù days=14 → §7.4; fallback disable bền vì daily job không thuộc `CRITICAL_JOBS` (`beat_reconcile.py:21-27,:115-122`).
3. AC4 dùng đúng 2 artifact có thật: ServiceRunLog auto-create khi `_scheduler_job_key` có `service_key` trong catalog (`tasks.py:1838-1856`) + BackfillExecutionRun luôn tạo/finalize (`tasks.py:1888-1911,:2144-2166`).
4. Ngưỡng neo universe thật 1498 và lệnh đếm đúng bảng/cột (`market_data/models.py:63-70,:113`).
5. AC5 + §8.7 nêu giả định thời gian, đo bằng mốc DB, đối chiếu soft limit 10800 (`tasks.py:2216`), nêu rủi ro job CN days=1825 và hướng escalate không đổi code trong slice.
6. Giữ trung thực baseline `CHƯA CHẠY`; fail-before bắt buộc; AC3 assert cứng `{'VCI'}` / `['VCI']` đúng nguồn `tasks.py:2140-2141`, 4 vị trí test `test_tasks.py:168,:366,:408,:431` đã kiểm lại.

## 5. Cổng B3 vòng 2

- Verdict: **AGREE** — được chuyển B5→B6 khi R1 được planner/doc-updater đóng hoặc coordinator chấp nhận waiver có lý do (ghi vào `.planning/INGEST-REDUCE-1216/`); R2, R3 đóng trong evidence B7. Không còn Major; không objection nào ngoài SCOPE 2 dòng.
- Giới hạn: staging DB `CHƯA ĐO` (plan tự ghi §1 dòng 24) — verdict không kết luận thay số liệu staging; chưa chạy lại BE suite (auditor chỉ đọc, slice chưa có source change).

— Hết verdict vòng 2 —