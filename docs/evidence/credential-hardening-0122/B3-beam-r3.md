# B3 r3 verdict — CREDENTIAL-HARDENING-0122 (S5b) — auditor slot `opencode-go/beam-contributor#max`

> Slice: `CREDENTIAL-HARDENING-0122` · Branch `feat/credential-hardening-0122` · Worktree `D:\Mujoco Projects\wt\credential-hardening-0122`
> Plan reviewed: `docs/PLAN_CREDENTIAL_HARDENING_0122.md` @ `d4b264a97` (revision B3 vòng 2).
> Verdict r2 của auditor này: `docs/evidence/credential-hardening-0122/B3-beam-r2.md` @ `6de5a8924`.
> Verdict r2 slot auditor1: `docs/evidence/credential-hardening-0122/B3-subq-oc-r2.md` @ `7ef403d1b` (đã đọc trước khi chốt r3).
> Auditor: `opencode-go/beam-contributor#max` (Tier-E). Coordinator: `opencode-go/muse-ember-1.1-free`. Planner: `opencode-go/subq-savant-1.4-free#max`. Coder dự kiến: `opencode/muse-ember-1.1-free#max`. Auditor1: `opencode/subq-savant-1.4-free#max`.
> Quy ước: không đọc verdict r3 slot kia trước khi chốt. Không đọc tiếng Việt qua console shell.

## Verdict r3

**AGREE (with reservations R11–R13).** Plan revision B3 vòng 2 đóng R7–R10 của auditor này và O1–O4 của auditor1. Không có blocker/major mới về thiết kế; các điểm còn lại là lỗi lệnh runbook/chi tiết triển khai, không chặn plan vào B5 nếu được sửa trước B9.

---

## 1. Bảng đóng reservations auditor này (R7–R10)

| # | Reservation r2 | Trạng thái r3 | Bằng chứng plan @d4b264a97 |
|---|---|---|---|
| R7 | Lệnh verify compose có thể lộ pepper | **CLOSED** | §6.2 `:153-170`: mẫu chuẩn dùng `config --quiet`, `grep -c` trên file repo, `docker exec` chỉ in SET/UNSET + độ dài, so sánh hai pepper không in giá trị; cấm rõ `docker compose config | grep <pepper>` (`:170`). AC9 `:260` dùng đúng mẫu chuẩn. |
| R8 | AC9 hardcode mốc thời gian và port | **CLOSED (một phần)** | AC9 `:258` dùng `ROTATION_START` từ env (không hardcode ngày) và `API_PORT=${CORE_API_PORT:-...}`. Port mặc định sai (R11). |
| R9 | Tên env ngưỡng tối thiểu không nhất quán | **CLOSED** | AC4 `:232` và §6.1 `:118` dùng `WS_AUTH_DAILY_MIN_SUCCESS`. |
| R10 | Đường dẫn `/app/src/manage.py` chưa xác minh | **CLOSED** | `Dockerfile:74` `COPY manage.py /app/src/manage.py`; plan `:73` phân biệt harness `/app/manage.py` và container `/app/src/manage.py`. |

---

## 2. Bảng đóng objections auditor1 r2 (O1–O4)

| # | Objection r2 (subq-oc) | Trạng thái r3 | Bằng chứng plan @d4b264a97 |
|---|---|---|---|
| O1 | Lệnh verify env lộ pepper | **CLOSED** | §6.2 `:153-170` (đồng R7). |
| O2 | GETDEL trả raw bytes thiếu decode | **CLOSED** | §6.5 `:207`: `raw = client.getdel(key)` rồi `payload = cache._cache._serializer.loads(raw) if raw is not None else None`; fallback LocMemCache + warning `:208`; shortcut comment `:209`. |
| O3 | AC4 snippet chưa chạy được / AC9 còn placeholder | **CLOSED** | §6.1 `:116-137` bash chạy nguyên văn; AC4 `:235` trỏ snippet; AC9 `:257-265` dùng biến env (không placeholder `<PAT_OLD>`). |
| O4 | Dormant query + rehash fail-open + update_fields sai trường | **CLOSED** | §6.4 `:196-198`: query có `created_at__lt=rs` và `Q(last_used_at__isnull=True)|Q(last_used_at__lt=rs)`; `:187` update_fields `['token_secret_hash','last_used_at','updated_at']`; fail-open UPDATE lỗi vẫn trả credential + log warning; `:198` giải thích `record_usage` dead code và middleware stamp. |

---

## 3. Kiểm không hồi quy các mục đã đóng

- Telemetry 5 điểm (WS + 4 SSE), surface `ws|sse`, TTL 14 ngày, key theo ngày `:{YYYYMMDD}`, nil ≠ 0, chỉ auth thành công: §6.1 `:109-115`, `:110`, `:117`, `:138`.
- Dual-pepper 2 điểm verify + env-first `_pat_peppers()` + rehash-on-use trong cửa sổ: §6.4 `:184-187`.
- Cơ chế env tới container ở B9 (coordinator commit compose, mapping 5 service + core-api, interpolation `:-`): §6.2 `:142-151`.
- AC8 đủ suite hai thư mục (incl. `tests.test_ws_ticket`, `tests.test_ws_ticket_machine_scope`, `tests.test_whale_ws_events`, `signal_intelligence.tests.test_alert_center_stream`): AC8 `:253`.
- AC4 rolling 7 ngày + ngưỡng hợp lệ/ngày + tổng token 7 ngày = 0: AC4 `:230-236`.
- AC9 runbook lệnh exact + mixed-version + cấm mint PAT mới + dormant count + rollback giới hạn: §6.4 `:188-201`, AC9 `:256-265`.

---

## 4. Findings mới (R11–R13) — reservations, không chặn plan nếu sửa trước B9

- **R11 — Port mặc định trong AC9 sai (8080 vs 8100).** AC9 `:258` dùng `API_PORT=${CORE_API_PORT:-8080}`; nhưng `entrypoint.sh:38` và `docker-compose.prod.yml:86` đặt `CORE_API_PORT` mặc định `"8100"`. Nếu env không set, curl trong runbook sẽ gọi sai port. **Fix:** đổi mặc định thành `8100` (`${CORE_API_PORT:-8100}`).
- **R12 — Lệnh dormant check dùng `datetime` naive trong môi trường USE_TZ=True.** AC9 `:264` gọi `datetime.fromisoformat(os.environ['ROTATION_START'])` rồi so sánh với `created_at`/`last_used_at` (tz-aware vì `settings.py:356` `USE_TZ=True`). Nếu `ROTATION_START` naive, Django/DB comparison raise `TypeError` (hoặc trả kết quả sai). **Fix:** yêu cầu `ROTATION_START` là ISO8601 có offset (vd `2026-12-20T14:00:00+07:00`) và dùng `datetime.fromisoformat` (Python 3.13 xử lý offset) hoặc `timezone.make_aware(..., timezone.get_current_timezone())`; ghi rõ format trong runbook.
- **R13 — Ngữ cảnh thực thi curl trong runbook.** AC9 `:261` gọi `curl ... http://127.0.0.1:${API_PORT}/...` mà không bọc `docker exec`. Port core-api là `expose` (không `ports`) trong compose, nên từ VPS host có thể không tới 127.0.0.1:8100. **Fix:** bọc `docker exec vninvest-core-api curl ... http://127.0.0.1:${API_PORT}/...` (container có curl theo healthcheck Dockerfile:87) hoặc đi qua nginx ingress; ghi rõ trong runbook.

---

## 5. Điểm đúng cần giữ (coder không được làm lệch)

1. Default `WS_ALLOW_QUERY_TOKEN_COMPAT=true` giai đoạn 1 (`:60`, `:136`, `:151`, `:172`).
2. Telemetry chỉ đếm auth thành công; denied tách riêng/quy ước dự phòng (`:110`, `:112`, `:234`, `:330`).
3. 5 điểm gọi telemetry: `resolve_ws_identity` (WS) + 4 SSE view (`:114`).
4. Key theo ngày TTL 14 ngày; nil ≠ 0 (`:111`, `:116-117`, `:138`).
5. `_pat_peppers()` env-first, không None (`:185`); rehash-on-use trong cửa sổ + stamp `last_used_at` (`:187`).
6. GETDEL với decode + fallback LocMemCache + shortcut comment (`:205-209`).
7. Mixed-version: deploy code dual-verify trước, đổi pepper bằng `up -d` tất cả service (`:189`, `:191`, `:200`).
8. Dormant PAT count trước khi gỡ PREVIOUS (`:195-199`).
9. Rollback giới hạn ghi rõ (`:201`, §10).
10. Ticket contract không đổi; widget/mobile follow-up slice (`:138-143`, `:176-178`).
11. Mẫu verify pepper không lộ giá trị (`:153-170`).

---

## 6. Kết luận cho coordinator

Plan `CREDENTIAL-HARDENING-0122` @ `d4b264a97` **đủ điều kiện vào B5**. Reservations R11–R13 là lỗi lệnh runbook/chi tiết triển khai (port mặc định, timezone naive, ngữ cảnh thực thi curl), có thể đóng trong coder step/runbook mà không chặn plan. Không có NEED_REVISION kỹ thuật; không có citation sai material; không có blocker/major về thiết kế.

---
*Auditor: `opencode-go/beam-contributor#max` · B3 r3 independent · không đọc verdict r3 slot kia trước khi chốt.*
