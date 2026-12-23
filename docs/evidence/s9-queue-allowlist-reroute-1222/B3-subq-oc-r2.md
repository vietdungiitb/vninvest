# B3 r2 verdict - S9-QUEUE-ALLOWLIST-REROUTE-1222 (Slice 3) - auditor slot `opencode/subq-savant-1.4-free#max`

> Slice: `S9-QUEUE-ALLOWLIST-REROUTE-1222` · Branch `feat/s9-queue-allowlist-reroute-1222` · Worktree `D:\Mujoco Projects\wt\s9-queue-allowlist-reroute-1222`
> Plan reviewed: `docs/PLAN_S9_QUEUE_ALLOWLIST_REROUTE_1222.md` @ `9f78241ed` (rev B3 vòng 1).
> Identity (system-reported, variant cao nhất `#max`): coordinator `opencode-go/muse-ember-1.1-free` · planner `opencode-go/subq-savant-1.4-free#max` · worker dự kiến `opencode/muse-ember-1.1-free#max` · auditor1 (tôi) `opencode/subq-savant-1.4-free#max` · auditor2 `opencode-go/beam-contributor#max`.
> Quy ước: đã đọc verdict r1 của tôi (`B3-subq-oc.md` f9ef4b027) và `B3-beam.md` e2e741f21 (AGREE) chỉ để biết phạm vi; chưa đọc verdict r2 của slot kia. Mọi kết luận r2 dưới đây từ tự mở file:line.

## Verdict r2

**AGREE (with reservation R1 - O6 wording/test).** 7/8 objection r1 đã đóng bằng bằng chứng đo lại; O6 còn mở ở mức minor: plan nói test hiện có phủ "periodic name trùng" nhưng test thật chỉ phủ route.

---

## 1. Bảng đóng/mở O1-O8

| O | Vấn đề r1 | Trạng thái r2 | Bằng chứng tự mở |
|---|---|---|---|
| O1 | §9 thiếu bảng disposition ask/AC | **ĐÓNG** | `plan:180-191`: đủ 8 dòng - AC1-AC6 + 11 vs 12 IN_BEAT + `backfill_bulk` consumer; có disposition (fixed-in-slice / measured-with-evidence / deferred-B9 / deferred-Owner) + lệnh/số/acceptance B9 |
| O2 | Tuyên bố consumer quá rộng | **ĐÓNG** (dư 1 câu ở header - N1) | `plan:53` nêu đúng từng compose: `docker-compose.prod.yml:165` đủ 5 queue; `docker-compose.ghcr.yml:129` + `packages/core/docker-compose.core.yml:67` thiếu `backfill_bulk` (tự kiểm 3 file). AC6 `plan:163-164` verify `CELERY_QUEUES` thật trong container + `LLEN` 5 queue |
| O3 | Quy ước key SCHEDULER_QUEUE_MAP | **ĐÓNG** | `plan:105-116`; đối chiếu code thật: `settings.py:884` rebase, `:954` ingest-daily, `:963` anomaly, `:1025` broker-sync dùng beat key; `:972`/`:980` dùng task name; `:752` literal `celery`. Bảng triple 5 entry khớp queue cũ tôi đo lại (enrichment_offhours / enrichment_offhours / celery / manual_on_demand / manual_on_demand); 6 entry còn lại old == new nên đúng khi không vào legacy overrides |
| O4 | AC2 control case không khả thi | **ĐÓNG** | `plan:153`: `route({}, 'x.y.not.a.task').get('queue') is None` (đúng semantics router, default do producer áp) + inventory gieo task giả => UNCLASSIFIED. Khả thi qua module AST tạm; đơn giản hơn có thể dùng lại control `resolve_task_queue(...) is None` đã có ở `test_queue_classification.py:32` |
| O5 | Rollback thiếu reconcile/verify DB | **ĐÓNG** | `plan:143` 3 bước; `repair_beat_schedule` tồn tại và gọi `reconcile_beat_schedule` (`service_ops/management/commands/repair_beat_schedule.py:27-30`); queue sync ở `beat_reconcile.py:209-223`; reconcile 300s `settings.py:810-815`; DatabaseScheduler `entrypoint.sh:76`; `/app/src/manage.py` đúng (`packages/core/backend/Dockerfile:74`) |
| O6 | Test no-duplicate periodic chưa có | **CÒN MỞ (minor)** | `plan:134` nói `test_no_duplicate_route_classification` phủ "route/periodic name trùng trong QUEUE_DOMAIN_MATRIX", nhưng test thật (`test_queue_classification.py:47-54`) chỉ kiểm `TASK_ROUTES` + `fnmatch`; test periodic duy nhất là 1 tên cụ thể (`:60-64`). Không có assert nào cho periodic name trùng giữa domain |
| O7 | Identity §1 lệch dispatch | **ĐÓNG** | `plan:17-23` khớp dispatch: có dòng `coordinator:`, worker `opencode/muse-ember`, auditor1 `opencode/subq`, auditor2 `opencode-go/beam` |
| O8 | Nguồn đặc tả dangling | **ĐÓNG** | `plan:5` trỏ đường dẫn tuyệt đối tới file thật ở checkout chính (`D:\Mujoco Projects\vninvest\docs\handoffs\...` - đã tồn tại và đã đọc); ghi rõ file không có trong worktree và không copy vào repo |

---

## 2. Findings mới do revision

- **N1 (minor, wording):** `plan:7` (header mục tiêu) vẫn ghi "5 queue chuyên biệt đã có consumer từ S9 passthrough" trong khi `plan:53` đã sửa đúng phạm vi. Sửa 1 câu cho nhất quán.
- **N2 (minor, precision):** `plan:120` ("<map-key-theo-bang-triple-5.1>") - bảng triple chỉ có 5 dòng; 6 entry không đổi nên được ghi rõ "giữ key hiện tại" (hiện chỉ ngầm hiểu qua `plan:105`) để worker không chuẩn hoá ngoài ý.
- **N3 (info):** AC2 "inventory gieo task giả vào nguồn AST" khả thi nhưng cần ghi file AST tạm; test hiện có đã có control `resolve_task_queue('definitely.not.a.real.task') is None` (`test_queue_classification.py:32`) nên dùng lại sẽ ít code hơn.
- **Không có lỗi số liệu mới:** mọi file:line revision thêm - `:884, :954, :963, :972, :980, :1025, :752` (settings), `:165/:129/:67` (3 compose), `:810-815`, `:76`, `/app/src/manage.py` - đều đúng khi tôi tự mở.

---

## 3. Điểm đúng cần giữ (đo lại lần 2, không đổi)

1. Allowlist 49 key unique; evidence JSON đúng 49 task cùng tập; plan 25 dòng unique, còn đúng 24; 24 == handoff §3.1, 25 == §3.2.
2. 25/25 task name tồn tại thật; 11/25 IN_BEAT (không phải 12 - #10 không có beat entry, chỉ `_daily` ở `settings.py:708-712`).
3. 5 queue đích đều có trong `QUEUE_NAMES`; `analytics_heavy_lane` là domain mới dùng queue đã có.
4. Rollback nhận diện đúng lỗ hổng `build_scheduler_queue_map()` chưa đọc flag (`queue_policy.py:319-325`) và bổ sung `LEGACY_SCHEDULER_QUEUE_OVERRIDES`; chỉ 5 beat entry thật sự đổi queue.

---

## 4. Kết luận cho coordinator

**AGREE + reservation R1 (O6 minor).** Không còn blocker/major. Đề nghị trong B5/B6: thêm 1 assertion periodic-name unique (hoặc sửa wording `plan:92/134`), sửa N1/N2. Không chạy test trong B3; gates/test thuộc B6/B8.

---
*Auditor: `opencode/subq-savant-1.4-free#max` · B3 r2 độc lập · không đọc verdict r2 của slot kia trước khi chốt.*
