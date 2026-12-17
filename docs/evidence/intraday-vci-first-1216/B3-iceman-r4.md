# B3 Verdict vòng 4 (Owner waiver) — INTRADAY-VCI-FIRST-1216 (iceman, ghế 2)

- Độc lập theo provider/slot (Owner directive 16/12): auditor ghế 2 = `opencode/iceman-free`; coordinator `opencode-go/muse-ember-1.1-free`; planner `opencode-go/beam-contributor#max`; coder dự kiến `opencode-go/iceman-contributor-free` (khác slot); auditor ghế 1 `opencode-go/subq-savant-1.4-free#max`.
- Đối tượng: `docs/PLAN_INTRADAY_VCI_FIRST_1216.md` @ `dde9fd22e8009d3430a1fc079d1ae4bfa89ce03e` (revision v4, waiver Owner 17/12). Đã đọc verdict r3 của tôi (`B3-iceman-r3.md`, `dc5388fd7`).
- Bằng chứng tự đọc: plan `:1-380`; `packages/core/backend/src/data_ingest/tasks.py:27-31,108-114,128-159,449-471,496-506,550-551,648-651`; `packages/core/backend/src/market_data/vnbroker_adapter.py:23-28,50-53,156-167,226-246,268-284,1065-1106`; `packages/core/backend/src/market_data/vnbroker_provider_health.py:180-207`; `packages/core/backend/src/market_data/models.py:276,346,361`; `packages/core/backend/src/data_ingest/tests/test_queue_recovery_slice_c.py:151-172`; runbook `docs/STAGING_VPS_RUNBOOK.md:442-476`; baseline `docs/evidence/ingest-vci-guard-1216/gates.md:61-65,85-93`, `docs/handoffs/HANDOFF_2026-12-16_INGEST-VCI-GUARD-1216.md:38-41`.

## Verdict vòng 4: AGREE (reservation phải chốt ở B4 trước code)

0 blocker mở nếu reservation B4 được chốt; 0 major. Không cần vòng thêm.

## Kiểm chứng M1/M2/M3 (r3 của tôi)

| M# | Trạng thái | Bằng chứng |
|---|---|---|
| M1 per-provider warm circuit record-only (chưa có consumer skip) | **CLOSED trong plan, cần lưu ý B4** | V4 thêm consumer runtime trong adapter `_fetch_intraday_frame` (`plan:267-285`) với check `_circuit_open_provider` trước source (`:270-272`) và record success/fail (`:277,279,282`). Điều này đóng ý M1. Nhưng hàm provider-circuit được plan đặt ở `data_ingest/tasks.py` (`plan:96,172-222`) trong khi adapter import từ `data_ingest.tasks` lúc module load sẽ circular (`tasks.py:27-31` đã import adapter; `vnbroker_adapter.py:23-28` import provider_health). Plan có ghi chú mơ hồ (`plan:285`). **Reservation B4:** coder phải dùng local import trong `_fetch_intraday_frame` (an toàn vì tasks đã load) hoặc chuyển hàm provider-circuit sang module shared (`market_data/*`); không thêm top-level import `data_ingest.tasks` vào adapter. |
| M2 AC3 patch đúng `get_active_config().data_source` | **CLOSED (đủ hướng dẫn)** | Plan nêu rõ "patch preferred=KBS (qua `get_active_config`/`get_soc_vnbroker_config`)" (`plan:67,338`). Phù hợp điểm đọc thật `vnbroker_adapter.py:231`. |
| M3 verify KBS health row trong container context | **CLOSED** | §7.5 bước 1 dùng `docker exec -w /app/src vninvest-core-api python manage.py shell -c ...` (`plan:296`). |

## Kiểm chứng N1-N6 (v4)

| N# | Trạng thái | Bằng chứng |
|---|---|---|
| N1 AC3 "cùng attempt" mâu thuẫn | **CLOSED với lưu ý wording** | AC3 đổi thành fail-fast KBS (không timeout 8s) và bỏ "cùng attempt" (`plan:66-70,338`). Wording "attempt SAU" (`plan:68`) hơi gây hiểu nhầm vì adapter thử candidates tuần tự trong cùng call `_fetch_intraday_frame` (`vnbroker_adapter.py:234-243`); nhưng ý an toàn của test đã đúng (không burn timeout). Minor, không blocker. |
| N2 consumer runtime cho `_circuit_open_provider` | **CLOSED về ý, reservation import (xem M1)** | Có consumer trong adapter (`plan:267-285`). |
| N3 lệnh verify KBS health row | **CLOSED** | `plan:296`. |
| N4 per_symbol_timeout dead code | **CLOSED** | `per_symbol_timeout = per_symbol_timeout_seconds` (`plan:236`), không đọc plan_item. |
| N5 text khớp pseudo | **CLOSED** | Pseudo exception branch khớp (`plan:258-264`). |
| N6 test exception assert provider key | **CLOSED** | `plan:340`. |

## Không làm vỡ các điểm đã AGREE

- O1 baseline+push-origin+runbook: vẫn giữ (`plan:82,317-329`).
- O2 AC3 quan sát được, không cancelled/done: vẫn giữ (`plan:66-70,289`).
- O3 ops 1→5 + §7.5 + owner + ngoài giờ CHƯA CHẠY + không "trước hoặc sau deploy": vẫn giữ (`plan:71-75,292-311,355`).
- O4 không shadow source + không đổi signature fetch: vẫn giữ (`plan:95,98,236-257`; `tasks.py:449-461`, `vnbroker_adapter.py:1065-1106`).
- N1(v3)/compat `_circuit_open(symbol)` đầu loop + skipped_circuit: vẫn giữ (`plan:232-234,243`, tương thích `test_queue_recovery_slice_c.py:151-172`).

## Findings mới r4

### F1 [MINOR] Import path cho provider-circuit trong adapter chưa chốt (circular risk)
- `tasks.py:27-31` import adapter top-level. Plan đặt hàm mới ở tasks (`plan:96`) nhưng yêu cầu adapter gọi chúng (`plan:267-285`). Top-level import ngược sẽ circular.
- Không phải blocker nếu coder dùng local import trong hàm adapter (an toàn sau khi modules đã load) hoặc tách hàm sang shared module. **Chốt ở B4 trước code.**

### F2 [MINOR] Hành vi empty-frame trong adapter consumer mới khác R2 (hydrate)
- Consumer adapter ghi `_circuit_record_provider(..., False)` khi frame rỗng (`plan:279`) và khi exception (`plan:282`). Trong khi hydrate R2 giữ "rỗng KHÔNG record circuit" (`plan:247-248`, `tasks.py:550-551`). Khác ngữ cảnh (adapter-level per-provider vs warm symbol-level) nên không mâu thuẫn trực tiếp, nhưng nên hiểu là có chủ đích.

### F3 [MINOR] Wording AC3 "attempt SAU"
- Như N1: thực tế adapter thử candidate tiếp theo trong cùng call (`vnbroker_adapter.py:234-243`); test đã an toàn nhờ fail-fast. Chỉ là wording.

## Kết luận

**AGREE**. 0 blocker, 0 major. Reservation B4 (phải chốt trước code): chọn local import/tách module shared cho provider-circuit để tránh circular import; giữ F2 như chủ đích; F3 chỉ wording.
