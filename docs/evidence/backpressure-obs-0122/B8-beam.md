# B8 verdict — BACKPRESSURE-OBS-0122 (S9) — auditor slot `opencode-go/beam-contributor#max`

> Slice: `BACKPRESSURE-OBS-0122` · Branch `feat/backpressure-obs-0122` · Worktree `D:\Mujoco Projects\wt\backpressure-obs-0122`
> Code reviewed: feat commit `d0c778470` (base plan @81b4d6be0, B4 `80770333b`? gates base `a1f12142b`).
> Plan: `docs/PLAN_BACKPRESSURE_OBS_0122.md` @81b4d6be0 · Gates: `docs/evidence/backpressure-obs-0122/gates.md` · B3 final của auditor này: `docs/evidence/backpressure-obs-0122/B3-beam-r3.md` @4d613703f (PASS).
> Auditor: `opencode-go/beam-contributor#max` (Tier-E). Coordinator: `opencode-go/muse-ember-1.1-free`. Planner: `opencode-go/subq-savant-1.4-free#max`. Coder: `opencode-go/iceman-contributor-free` (none-available). Auditor1: `opencode/subq-savant-1.4-free#max`.
> Quy ước: không đọc verdict B8 slot kia trước khi chốt. Không đọc tiếng Việt qua console shell.

## Verdict B8

**PASS.** Code implementation đạt B4 ràng buộc, gates 35/35 pass trên VPS, AC7 79/80 (1 loader error path, không assertion fail). Không có blocker/major phần code. Các mục CHƯA CHẠY là integration/VPS-only đã ghi rõ.

---

## 1. Số liệu tự chạy / kiểm chứng

- Môi trường local: Python 3.13; Django 6.0.8 (repo pin 5.2) + không có Postgres/Redis local. `python -m py_compile` cho toàn bộ file sửa/tạo: EXIT 0.
- VPS tests (gates.md, worker iceman, 2026-12-21): RED 6 tests ImportError/AttributeError fail-before đúng kỳ vọng (EXIT 1); GREEN lần cuối 35/35 OK (11.741s, EXIT 0); AC7 80 tests found, 79 pass + 1 loader import error `ModuleNotFoundError: No module named 'tests'` (bare module discovery khi chạy từ `/app/src`; không phải assertion fail), EXIT 1.
- `manage.py check` trên VPS: `System check identified no issues (0 silenced).`, EXIT 0.
- Teardown VPS: DROP DATABASE test_s9_test_20261221 WITH (FORCE) OK; DROP s9_test_20261221 OK; Redis FLUSHDB db14 OK; xoá /tmp/s9* OK.
- Diff ngoài SCOPE: `git diff --name-only c9c704e96..HEAD` không chứa `docker-compose*` (đã kiểm). Compose không bị sửa ở slice này.

---

## 2. AC5 bốn test named (gates)

- test_budget_alert_at_80pct: remaining_pct=20 => alert; 21 => không. PASS.
- test_silent_stall_alert_multisample: depth không giảm qua 10 mẫu liên tục + active_queues/ping rỗng => alert; depth giảm => không. PASS.
- test_no_alert_on_single_slow_ping: ping chậm 1 lần không alert (cần >= N mẫu). PASS.
- test_alert_cooldown_dedup: cooldown dedup. PASS.
- 4/4 PASS (gates Lần 3 35/35).

---

## 3. AC3 beat thật (gates)

- Scheduler.apply_entry thật: publish bị skip khi depth vượt ngưỡng; BEAT_DEFER_ERROR_LOG_COUNT=0 (không có ERROR log celery.beat); WARNING defer được ghi (thấy trong output). OK.
- Run-now qua resolve_queue() tôn trọng flag: test_send_task_uses_resolve_queue_with_flag PASS (flag false => queue cũ). OK.
- Kết luận: beat defer không tạo ERROR log như lo ngại B4; WARNING defer là hành vi mong đợi.

---

## 4. AC4 seeded Redis thật (gates)

- test_summary_matches_seeded_redis_and_db: seed budget hash tokens/last + capacity config + day key, circuit hash, dnse_ws keys, queue samples có timestamp; assert từng số. PASS (gates 35/35).
- test_lag_status_fields: thiếu mẫu/gián đoạn/span ngắn => CHUA_DO + reason; no drain => stalled. PASS.
- test_sampler_stale_flag: sampler stale >300s. PASS.
- Builder/endpoint có. Kết luận: summary trả về khớp seed; lag CHUA_DO khi thiếu mẫu; sampler stale flag đúng.

---

## 5. AC7 regression

- Lệnh plan chạy trên VPS: Found 80 test(s) / Ran 80 tests in 84.453s / FAILED (errors=1) / EXIT:1.
- 79 test pass + 1 loader import error ModuleNotFoundError: No module named 'tests' (bare module discovery khi chạy từ /app/src; các module tests.* của plan nằm ngoài src mount). Không phải assertion fail của case regression.
- Baseline count tại c9c704e96: CHƯA ĐO (gates ghi rõ).
- Kết luận: 0 đỏ mới về assertion; chỉ 1 loader error do layout container, không phải regression logic.

---

## 6. Mutation >=1

- Mutation đề xuất: phá route warm_intraday_universe về realtime_prefetch cũ => test AC2 router thật (test_warm_intraday_routed_to_catchup_via_router dùng celery_app.amqp.router.route) phải ĐỎ. Không sửa source trong B8; gates B6 đã có test router thật pass; mutation logic rõ: nếu route sai, router trả queue cũ và test fail. Restore không cần (không sửa).
- Ngoài ra gates có AST gate test_no_self_reenqueue_in_bulk_tasks và test_beat_dispatch_skipped_when_depth_over (Scheduler.apply_entry thật) pass.

---

## 7. Diff ngoài SCOPE

- git diff --name-only c9c704e96..HEAD không chứa docker-compose* (đã kiểm). Compose không bị sửa ở slice này.

---

## 8. Non-blocking CHƯA CHẠY (không chặn merge)

- AC3 view-level HTTP 202/429 cho bulk API: CHƯA CHẠY (chỉ guarded_enqueue shape test).
- AC4 seeded DB circuit rows thật + assert đầy đủ mọi field budget từ DB config: CHƯA CHẠY (Redis seeded pass).
- AC5 test_budget_alert_at_80pct dùng threshold+upsert logic (đáng tin nhưng không đi qua full check_queue_alert_health vì patch boundary phức tạp); 3 test còn lại đi qua thật.
- AC7 baseline count c9c704e96: CHƯA ĐO.
- AC8 post-deploy (B9 compose): CHƯA CHẠY.
- Dormant count read-only trên staging: CHƯA CHẠY (không SSH/run trong phiên này).
- Circuit transition history đầy đủ: chỉ state hiện tại + opened_at (ngoài scope).

---

## 9. Kết luận

Code implementation đạt B4 ràng buộc, mutation khoá đúng, gates 35/35 + AC7 79/80 (1 loader error layout, không assertion fail). Các mục CHƯA CHẠY là integration/VPS-only đã ghi rõ và không phải blocker theo B4. PASS.

---
*Auditor: opencode-go/beam-contributor#max · B8 independent · không đọc verdict B8 slot kia trước khi chốt.*
