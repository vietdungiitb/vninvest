# B3 r2 verdict — CREDENTIAL-HARDENING-0122 (S5b) — auditor slot `opencode-go/beam-contributor#max`

> Slice: `CREDENTIAL-HARDENING-0122` · Branch `feat/credential-hardening-0122` · Worktree `D:\Mujoco Projects\wt\credential-hardening-0122`
> Plan reviewed: `docs/PLAN_CREDENTIAL_HARDENING_0122.md` @ `c17889c96` (revision B3 vòng 1).
> Verdict r1 của auditor này: `docs/evidence/credential-hardening-0122/B3-beam.md` @ `5db283967`.
> Verdict r1 slot auditor1: `docs/evidence/credential-hardening-0122/B3-subq-oc.md` @ `7a979abfa` (đã đọc trước khi chốt r2).
> Auditor: `opencode-go/beam-contributor#max` (Tier-E). Coordinator: `opencode-go/muse-ember-1.1-free`. Planner: `opencode-go/subq-savant-1.4-free#max`. Coder dự kiến: `opencode/muse-ember-1.1-free#max`. Auditor1: `opencode/subq-savant-1.4-free#max`.
> Quy ước: không đọc verdict r2 slot kia trước khi chốt. Không đọc tiếng Việt qua console shell.

## Verdict r2

**AGREE (with reservations R7–R10).** Plan revision B3 vòng 1 đóng toàn bộ O1–O3 của auditor này và O1–O6 của auditor1, cùng R1–R6 của auditor này. Không có blocker/major mới; các điểm còn lại là reservations về an toàn lệnh runbook và chi tiết triển khai, không chặn plan vào B5.

---

## 1. Bảng đóng objections auditor này (O1–O3)

| # | Objection r1 | Trạng thái r2 | Bằng chứng plan @c17889c96 |
|---|---|---|---|
| O1 | Env không tới container (compose passthrough) | **CLOSED** | §6.2 quyết định (a) coordinator commit compose passthrough ở B9; mapping `CORE_PAT_PEPPER_PREVIOUS` → 5 service (cùng dòng `CORE_PAT_PEPPER` `docker-compose.prod.yml:95,149,233,272,310`); `WS_ALLOW_QUERY_TOKEN_COMPAT` → `core-api`; verify `docker exec` không in pepper (`:130-134`); AC9 khóa bước này ở B9. |
| O2 | AC4 gating chưa đo được (rolling 7 ngày + ngưỡng + semantics auth thành công) | **CLOSED** | AC4 §7: ngày hợp lệ khi tổng auth thành công ≥ `DNSE_WS_AUTH_DAILY_MIN_SUCCESS` (đề xuất 10, CHƯA XÁC MINH); cửa sổ kết luận = 7 ngày liên tiếp hợp lệ cho cả `ws` và `sse` VÀ tổng `method:token` 7 ngày = 0; chỉ auth thành công; denied không tính; người flip Owner/coordinator. |
| O3 | Runbook thiếu lệnh exact + mixed-version + cấm mint PAT mới + rollback giới hạn | **CLOSED** | §6.4 bước 1–8 + §6.2 verify; `docker compose up -d` **TẤT CẢ** service cùng lệnh (`:155`); không mint PAT mới trước verify env (`:156`); dormant PAT count trước khi gỡ PREVIOUS (`:159-161`); rollback chỉ an toàn trước khi mint PAT mới (`:164`, §10). AC9 có lệnh exact (`:218-227`). |

---

## 2. Bảng đóng objections auditor1 (O1–O6)

| # | Objection r1 (subq-oc) | Trạng thái r2 | Bằng chứng plan @c17889c96 |
|---|---|---|---|
| O1 | Env mới không tới container | **CLOSED** | §6.2 (đồng O1 auditor này). |
| O2 | Telemetry thiếu 4 SSE; mobile còn `?token=` | **CLOSED** | §6.1: 5 điểm gọi (WS + 4 SSE), surface `ws|sse`; §6.3 mobile `packages/mobile/src/services/realtime.ts:19` đưa vào follow-up. |
| O3 | AC8 thiếu 4 test module + tên test sai | **CLOSED** | AC8 §7: bao gồm `tests.test_ws_ticket`, `tests.test_ws_ticket_machine_scope`, `tests.test_whale_ws_events`; AC6 dùng tên đúng `test_machine_ticket_strips_staff_on_resolve` (`:206`). |
| O4 | Metric TTL 7 ngày có thể false-zero | **CLOSED** | §6.1: TTL 14 ngày (≥2× cửa sổ 7 ngày); key theo ngày `:{YYYYMMDD}`; AC4 tổng 7 ngày. |
| O5 | TOCTOU ticket `get`+`delete` | **CLOSED** | §6.5: GETDEL qua `cache._cache.get_client()` (đo staging 2026-12-20: RedisCacheClient, `getdel` available); fallback LocMemCache + `logger.warning`; shortcut comment; test `test_concurrent_redeem_only_one_wins`. |
| O6 | Pepper rotation: tieu chi go PREVIOUS không an toàn; `_pat_peppers` dựa settings không tồn tại | **CLOSED** | §6.4: rehash-on-use TRONG cửa sổ (`:151`); `_pat_peppers()` env-first, không None (`:148-149`); dormant count trước khi gỡ PREVIOUS (`:159-161`); settings chỉ validate+del (`:97`); rollback giới hạn ghi rõ (`:164`). |

---

## 3. Bảng đóng reservations auditor này (R1–R6)

| # | Reservation r1 | Trạng thái r2 | Bằng chứng |
|---|---|---|---|
| R1 | Metric semantics & denied tách riêng | **CLOSED** | §6.1 denied key riêng `metrics:ws_auth:{surface}:denied:{reason}:{YYYYMMDD}`; AC1 có `test_denied_does_not_increment_method`. |
| R2 | MarketTickerConsumer migration | **CLOSED** | §6.1 MarketTicker chuyển sang `resolve_ws_identity`; §3 scope. |
| R3 | Rollback compat chỉ handshake mới | **CLOSED** | §10: "chỉ ảnh hưởng handshake MỚI, kết nối đang mở giữ nguyên". |
| R4 | Regression scope & test tier (backend/tests + LocMemCache) | **CLOSED** | AC8 bao gồm `tests.test_*`; AC6 expired dùng `timeout_s=0`; §6.5 fallback LocMemCache; §8 ghi integration VPS CHƯA CHẠY. |
| R5 | Pepper rollback safety | **CLOSED** | §6.4 bước 7 + §10 rollback giới hạn. |
| R6 | Identity block & baseline sha code | **CLOSED** | §1 identity khớp slot; header code baseline = merge `7c64f1cf1` (`:5`, `:70`). |

---

## 4. Findings mới (R7–R10) — reservations, không chặn plan

- **R7 — Lệnh verify compose trong runbook có thể lộ pepper.** Plan §6.2 có lệnh `docker compose config | grep -n "CORE_PAT_PEPPER_PREVIOUS\|WS_ALLOW_QUERY_TOKEN_COMPAT"` (`:131`). `docker compose config` interpolate env → output chứa giá trị thật của `CORE_PAT_PEPPER_PREVIOUS` (pepper) nếu grep khớp dòng environment. Mâu thuẫn với cấm echo pepper (`:134`). **Fix runbook:** thay bằng grep trên file repo (chưa interpolate) `grep -n "CORE_PAT_PEPPER_PREVIOUS\|WS_ALLOW_QUERY_TOKEN_COMPAT" docker-compose.prod.yml docker-compose.staging.yml` + kiểm tra presence bằng `docker exec ... sh -c 'test -n "$CORE_PAT_PEPPER_PREVIOUS" && echo PREVIOUS_SET || echo PREVIOUS_EMPTY'`. Không in `$CORE_PAT_PEPPER`.
- **R8 — Lệnh dormant PAT check trong AC9 hardcode mốc thời gian và port.** AC9 (`:225-226`) dùng `datetime(2026,12,20,tzinfo=...)` làm `rotation_start` và port `8080` (`:223`). Mốc phải là timestamp thực tế bắt đầu rotate (lưu trong evidence) và port phải theo ingress staging (không hardcode). Cần parameterize trong runbook.
- **R9 — Tên env ngưỡng tối thiểu không nhất quán.** AC4 (`:195`) dùng `DNSE_WS_AUTH_DAILY_MIN_SUCCESS` cho metric vninvest (không phải DNSE). Nên đổi thành `VNINVEST_WS_AUTH_DAILY_MIN_SUCCESS` (hoặc tên trung tính) để tránh nhầm module; giá trị đề xuất 10 vẫn CHƯA XÁC MINH.
- **R10 — Đường dẫn `manage.py` trong container chưa xác minh.** AC9 (`:226`) dùng `/app/src/manage.py`; plan không chứng minh layout container. Cần verify (`docker exec vninvest-core-api ls /app/...`) trong B9 hoặc điều chỉnh theo Dockerfile `ENTRYPOINT`. Không chặn B5 vì là runbook.

---

## 5. Điểm đúng cần giữ (coder không được làm lệch)

1. Default `WS_ALLOW_QUERY_TOKEN_COMPAT=true` giai đoạn 1 (`:60`, `:136`).
2. Telemetry chỉ đếm auth thành công; denied tách riêng (`:109-111`).
3. 5 điểm gọi telemetry: `resolve_ws_identity` (WS) + 4 SSE view (`:113`).
4. Key theo ngày TTL 14 ngày; nil ≠ 0 (`:110`, `:115-117`).
5. `_pat_peppers()` env-first, không None (`:148-149`); rehash-on-use trong cửa sổ (`:151`).
6. GETDEL với fallback LocMemCache + shortcut comment (`:168-172`).
7. Mixed-version: deploy code dual-verify trước, đổi pepper bằng `up -d` tất cả service (`:153`, `:155`, `:163`).
8. Dormant PAT count trước khi gỡ PREVIOUS (`:159-161`).
9. Rollback giới hạn ghi rõ (`:164`, §10).
10. Ticket contract không đổi; widget/mobile follow-up slice (`:138-143`).

---

## 6. Kết luận cho coordinator

Plan `CREDENTIAL-HARDENING-0122` @ `c17889c96` **đủ điều kiện vào B5** sau khi các O/R đã đóng như trên. Reservations R7–R10 là chi tiết runbook/đặt tên, có thể đóng trong coder step/evidence mà không chặn plan. Không có NEED_REVISION kỹ thuật; không có citation sai material; không có blocker/major.

---
*Auditor: `opencode-go/beam-contributor#max` · B3 r2 independent · không đọc verdict r2 slot kia trước khi chốt.*
