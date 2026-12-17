# B3 Verdict vòng 3/3 (CUỐI) — INTRADAY-VCI-FIRST-1216 (iceman, ghế 2)

- Độc lập theo provider/slot (Owner directive 16/12): auditor ghế 2 = `opencode/iceman-free`; coordinator `opencode-go/muse-ember-1.1-free`; planner `opencode-go/beam-contributor#max`; coder dự kiến `opencode-go/iceman-contributor-free` (khác slot); auditor ghế 1 `opencode-go/subq-savant-1.4-free#max`.
- Đối tượng: `docs/PLAN_INTRADAY_VCI_FIRST_1216.md` @ `3df0a8db28b854333715f473c7fe21145f54551f`. Đã đọc verdict vòng 2 của tôi (`B3-iceman-r2.md`, `9cb234837`).
- Bằng chứng tự đọc: plan `:1-360`; code `packages/core/backend/src/data_ingest/tasks.py:108-114,128-159,449-471,491-506,550-551,648-651`; `packages/core/backend/src/market_data/vnbroker_adapter.py:23-28,50-53,156-167,226-246,268-284,1065-1106`; `packages/core/backend/src/market_data/vnbroker_provider_health.py:180-207`; `packages/core/backend/src/market_data/models.py:276,346,361`; tests `packages/core/backend/src/data_ingest/tests/test_queue_recovery_slice_c.py:151-172,174-185`; baseline `docs/handoffs/HANDOFF_2026-12-16_INGEST-VCI-GUARD-1216.md:38-41`; `docs/evidence/ingest-vci-guard-1216/gates.md:61-65,85-93`; runbook `docs/STAGING_VPS_RUNBOOK.md:442-476`.

## Verdict vòng 3 (CUỐI): AGREE (có reservation cho B6/B8)

Không còn blocker/major mở trong phạm vi plan. Hướng sửa giữ đúng root cause và khả thi thi hành; các reservation dưới đây không cần vòng 4.

## Bảng đóng/mở (các điểm vòng 2 của tôi)

| Điểm | Trạng thái | Bằng chứng |
|---|---|---|
| O1 baseline tên test + sha + push-origin + runbook §12.3 | **CLOSED** | Plan nêu baseline 5 fail + trỏ `docs/evidence/ingest-vci-guard-1216/gates.md:61-65,85-93` + handoff `§(f):38-51` + base `1e112eb3d` (`plan:79`). Push origin trước worktree VPS có trong §8.1 bước 1-2 (`plan:298-301`), DB tạm + DROP WITH (FORCE) + dọn (`plan:301-310`). Image `:cutover` rõ (`plan:298,307`) — khớp practice VCI-GUARD (`docs/evidence/ingest-vci-guard-1216/gates.md:71`), lệch runbook default staging nhưng không blocking vì mount `/app` (`STAGING_VPS_RUNBOOK.md:457-476`). |
| O2 AC3 bỏ future.cancelled, fail-before quan sát được | **CLOSED** | AC3/§7.4/§8.1 không assert `future.cancelled()/done()`; dùng `warmed_up_count==1`, `sources=['VCI']`, không `_timed_out`, elapsed < budget (`plan:64-67,269,319`). Đúng semantics thread chạy (`tasks.py:462-470`). |
| O3 thứ tự ops + cite §7.5 + owner/cửa sổ + bỏ "trước hoặc sau deploy" | **CLOSED** | §7.5 chốt 1→5 baseline→ops→verify (cửa sổ giao dịch, ngoài giờ CHƯA CHẠY)→deploy→verify (`plan:271-291`), owner coordinator/ops VPS (`plan:272`), AC4/DoD cite §7.5 (`plan:68,360`), §8.3 chốt "KHÔNG \"trước hoặc sau deploy\"" (`plan:335`). |
| O4 không shadow source + signature fetch không đổi | **CLOSED** | Không còn per-candidate loop shadow `source`; hydrate dùng `resolved_source` (`plan:235,244,252-260`). Không đổi signature `fetch_intraday_tape(symbol,page_size,bypass_cache)` và `_fetch_tape_with_timeout` giữ call cũ (`plan:95,237`; code hiện `tasks.py:449-461`, `vnbroker_adapter.py:1065-1106`). Fallback VCI nằm trong adapter `_fetch_intraday_frame` đã iterate candidates (`vnbroker_adapter.py:234-243`) nên vẫn cùng attempt. |
| N1 giữ `_circuit_open(symbol)` đầu loop + skipped_circuit compat | **CLOSED** | Giữ `if _circuit_open(symbol): skipped_circuit += 1; continue` đầu loop (`plan:227-230`, khớp `tasks.py:496-498`). Timeout vẫn record symbol key (`plan:241`). WarmCircuitBreakerTest được giữ nguyên và nằm trong AC5 (`plan:74,100,323`; test thật `test_queue_recovery_slice_c.py:151-172,174-185`). Rỗng không record/fail (`plan:245-249`, khớp hành vi cũ `tasks.py:550-551`). |

## Findings mới vòng 3 (không blocker)

### M1 [MINOR] Per-provider warm circuit chỉ được ghi, chưa được dùng để skip trong hydrate
- Plan thêm `_circuit_open_provider/_circuit_record_provider` (`plan:174-218`) và ghi provider key khi success/exception (`plan:252-260`), nhưng hydrate không bao giờ gọi `_circuit_open_provider` để bỏ qua candidate/provider. Skip thực tế vẫn là symbol-level (`plan:227-230`) + health-circuit ở adapter (`plan:161-163`).
- Không phá AC2 như viết (AC2 yêu cầu hàm mới + key exact + reset đúng scope). Nhưng lợi ích "per-provider warm circuit" chỉ một phần.
- **Reservation B6/B8:** chấp nhận theo scope hiện tại; nếu muốn skip per-provider thật sự thì cần follow-up slice (không mở rộng vòng này).

### M2 [MINOR] AC3 test cần patch đúng lớp config mà `_fetch_intraday_frame` đọc
- AC3 hydrate test mô tả "patch preferred=KBS (qua `get_active_config`/`get_soc_vnbroker_config`)" (`plan:319`). Vì fetch đi qua `_fetch_intraday_frame` đọc `get_active_config().data_source` (`vnbroker_adapter.py:231`), coder B6 phải patch đúng điểm này (hoặc env/config) để dựng tình huống KBS-first; nếu chỉ patch `_build_intraday_source_candidates` sẽ không ép được đường hydrate.
- **Reservation B6:** coder chọn 1 điểm patch và chứng minh bằng fail-before.

### M3 [MINOR] Verify KBS health row ở §7.5 bước 1 dùng `python -c` ngoài container context
- Lệnh `python -c "from market_data.vnbroker_provider_health..."` (`plan:276`) cần chạy trong môi trường Django (container/app). Bước 2/3 đã dùng `docker exec ... manage.py shell -c`; B6/ops nên dùng cùng pattern cho bước 1 để tránh chạy nhầm host.

## Điều không thể đóng bằng sửa plan (để coordinator quyết ở vận hành)

- AC4/AC6 phụ thuộc cửa sổ giao dịch thực và dữ liệu staging thật; ngoài giờ phải `CHƯA CHẠY` (`plan:70,80,288,339`) — không phải blocker plan.
- Code-skip KBS ở adapter chỉ hiệu lực khi có health row/circuit mở (`plan:71,349`); ops `data_source=VCI` là đường chính.

## Kết luận cuối

**AGREE**. 0 blocker, 0 major. Reservation cho B6: patch đúng `get_active_config()` trong AC3; chạy verify KBS health row bằng `manage.py shell` trong container; chấp nhận M1 (per-provider warm circuit chỉ ghi, chưa skip) theo scope.
