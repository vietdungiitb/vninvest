# B3 final verdict — CREDENTIAL-HARDENING-0122 (S5b) — auditor slot `opencode-go/beam-contributor#max`

> Slice: `CREDENTIAL-HARDENING-0122` · Branch `feat/credential-hardening-0122` · Worktree `D:\Mujoco Projects\wt\credential-hardening-0122`
> Plan reviewed: `docs/PLAN_CREDENTIAL_HARDENING_0122.md` @ `d71b846c7` (revision B3 vòng 3, cuối).
> Verdict r3 của auditor này: `docs/evidence/credential-hardening-0122/B3-beam-r3.md` @ `33c151b8f` (staged, giữ nguyên).
> Verdict r3 slot auditor1: `docs/evidence/credential-hardening-0122/B3-subq-oc-r3.md` @ `e0e779f94` (đã đọc trước khi chốt final).
> Auditor: `opencode-go/beam-contributor#max` (Tier-E). Coordinator: `opencode-go/muse-ember-1.1-free`. Planner: `opencode-go/subq-savant-1.4-free#max`. Coder dự kiến: `opencode/muse-ember-1.1-free#max`. Auditor1: `opencode/subq-savant-1.4-free#max`.
> Quy ước: không đọc verdict final slot kia trước khi chốt. Không đọc tiếng Việt qua console shell.

## Verdict final

**PASS.** Plan revision B3 vòng 3 đóng toàn bộ objections/reservations đã nêu qua 3 vòng (beam O1–O3/R7–R13, auditor1 O1–O4, R1–R6) và không phát sinh blocker/major mới. Kế hoạch đủ điều kiện vào B5.

---

## 1. Bảng đóng reservations auditor này (R7–R13)

| # | Reservation | Trạng thái final | Bằng chứng plan @d71b846c7 |
|---|---|---|---|
| R7 | Lệnh verify compose có thể lộ pepper | **CLOSED** | §6.2 `:153-170`: `config --quiet`, `grep -c` trên file repo, `docker exec` chỉ SET/UNSET + độ dài, so sánh không in giá trị; cấm `docker compose config | grep <pepper>` (`:170`); AC9 `:260` dùng đúng mẫu. |
| R8 | AC9 hardcode mốc thời gian và port | **CLOSED** | AC9 `:258` dùng `ROTATION_START` từ env + `STAGING_HTTP_PORT` (host 8080) / `CORE_API_PORT` (container 8100) tách bạch; `:264` truyền `ROTATION_START` qua `docker exec -e`. |
| R9 | Tên env ngưỡng tối thiểu không nhất quán | **CLOSED** | AC4 `:232`, §6.1 `:118`, AC9 `:258` dùng `WS_AUTH_DAILY_MIN_SUCCESS`. |
| R10 | Đường dẫn `/app/src/manage.py` chưa xác minh | **CLOSED** | `Dockerfile:74` `COPY manage.py /app/src/manage.py`; plan `:73` phân biệt harness `/app/manage.py` và container `/app/src/manage.py`. |
| R11 | Port mặc định trong AC9 sai (8080 vs 8100) | **CLOSED** | AC9 `:258`: `STAGING_HTTP_PORT` fallback 8080 (host ingress `docker-compose.staging.yml:161`), `CORE_API_PORT` fallback 8100 (container `docker-compose.prod.yml:86`, `entrypoint.sh:38`). |
| R12 | Lệnh dormant check dùng `datetime` naive trong USE_TZ=True | **CLOSED** | AC9 `:265`: `ROTATION_START` ISO8601 có offset; `datetime.fromisoformat`; fallback `rs.replace(tzinfo=ZoneInfo('Asia/Ho_Chi_Minh'))` nếu naive. |
| R13 | Ngữ cảnh thực thi curl trong runbook | **CLOSED** | AC9 `:261-262`: mint qua host ingress (`STAGING_HTTP_PORT`); PAT truyền vào container qua stdin, không `docker exec -e PAT=...`. |

---

## 2. Bảng đóng objections auditor1 (O1–O4, r2/r3)

| # | Objection | Trạng thái final | Bằng chứng plan @d71b846c7 |
|---|---|---|---|
| O1 | Lệnh verify env lộ pepper | **CLOSED** | §6.2 `:153-170` (đồng R7). |
| O2 | GETDEL trả raw bytes thiếu decode | **CLOSED** | §6.5 `:207`: `raw = client.getdel(key)` rồi `payload = cache._cache._serializer.loads(raw) if raw is not None else None`; fallback LocMemCache + warning `:208`; shortcut comment `:209`; test fake trả raw bytes `:211`. |
| O3 | AC4 snippet chưa chạy được / AC9 còn placeholder | **CLOSED** | §6.1 `:116-137` bash chạy nguyên văn; AC4 `:235` trỏ snippet; AC9 `:257-265` dùng biến env (không placeholder). |
| O4 | Dormant query undercount (expires_at NULL, rotating, ROTATION_START vào container) | **CLOSED** | §6.4 `:196`: `status__in=['active','rotating']`, `Q(expires_at__isnull=True)|Q(expires_at__gt=now)`, `created_at__lt=rs`, `Q(last_used_at__isnull=True)|Q(last_used_at__lt=rs)`; `:198` giải thích middleware stamp + rehash stamp `last_used_at`; AC9 `:265` truyền `ROTATION_START` qua `docker exec -e` và parse có timezone. |

---

## 3. Kiểm không hồi quy các mục đã đóng (qua 3 vòng)

- Telemetry 5 điểm (WS + 4 SSE), surface `ws|sse`, TTL 14 ngày, key theo ngày `:{YYYYMMDD}`, nil ≠ 0, chỉ auth thành công: §6.1 `:109-115`, `:110-111`, `:117`, `:138`.
- Dual-pepper 2 điểm verify + env-first `_pat_peppers()` + rehash-on-use trong cửa sổ + stamp `last_used_at`: §6.4 `:184-187`.
- `verify_pat_secret` trả `'current'|'previous'|None`; AC5 khóa cả 3 trường hợp (chỉ previous mới rehash): §6.4 `:186`, AC5 `:239-240`.
- Fake GETDEL trả raw bytes qua serializer thật: AC6 `:211`.
- Cơ chế env tới container ở B9 (coordinator commit compose, mapping 5 service + core-api, interpolation `:-`): §6.2 `:142-151`.
- AC8 đủ suite hai thư mục (incl. `tests.test_ws_ticket`, `tests.test_ws_ticket_machine_scope`, `tests.test_whale_ws_events`, `signal_intelligence.tests.test_alert_center_stream`): AC8 `:253`.
- AC4 rolling 7 ngày + ngưỡng hợp lệ/ngày + tổng token 7 ngày = 0: AC4 `:230-236`.
- AC9 runbook lệnh exact + mixed-version + cấm mint PAT mới + dormant count + rollback giới hạn + mẫu verify pepper không lộ giá trị + `set -e` safety: §6.4 `:188-201`, AC9 `:256-268`, §6.2 `:153-170`.
- Tài liệu drift đã dọn: `models.py:403-406` dead code ghi rõ `:97`; mobile cùng repo `:176-178`; header rev3 `:1`, `:5`; §12 commit message rev3 `:314`.

---

## 4. Non-blocking notes (không chặn B5)

- **N1 — `ZoneInfo('Asia/Ho_Chi_Minh')` trong lệnh dormant check** (`AC9:265`) phụ thuộc tzdata trong container. Python 3.13 slim + Django thường có; nếu thiếu, fallback `rs.replace(tzinfo=timezone(timedelta(hours=7)))`. Kiểm trong B9.
- **N2 — Denied metric không ghi trong slice** (`:112`, `:234`, `:330`): quy ước dự phòng cho S9; gating chỉ đếm auth thành công. Sau flip sẽ không có số liệu lý do từ chối để chẩn đoán. Ghi nhận, không chặn.
- **N3 — WS token path không strip quyền machine** (`ws_ticket.py:67-75` trả `tenant.owner_user`, trong khi ticket path strip `:87`): ghi chú của auditor1, KHÔNG sửa trong slice này; khuyến nghị follow-up.

---

## 5. Điểm đúng cần giữ (coder không được làm lệch)

1. Default `WS_ALLOW_QUERY_TOKEN_COMPAT=true` giai đoạn 1 (`:60`, `:136`, `:151`, `:172`).
2. Telemetry chỉ đếm auth thành công; denied tách riêng/quy ước dự phòng (`:110`, `:112`, `:234`, `:330`).
3. 5 điểm gọi telemetry: `resolve_ws_identity` (WS) + 4 SSE view (`:114`).
4. Key theo ngày TTL 14 ngày; nil ≠ 0 (`:111`, `:116-117`, `:138`).
5. `_pat_peppers()` env-first, không None (`:185`); rehash-on-use trong cửa sổ + stamp `last_used_at` (`:187`).
6. `verify_pat_secret` trả `'current'|'previous'|None`; chỉ previous mới rehash (`:186`, `:239-240`).
7. GETDEL với decode + fallback LocMemCache + shortcut comment (`:205-211`); fake test trả raw bytes (`:211`).
8. Mixed-version: deploy code dual-verify trước, đổi pepper bằng `up -d` tất cả service (`:189`, `:191`, `:200`).
9. Dormant PAT count trước khi gỡ PREVIOUS (`:195-199`).
10. Rollback giới hạn ghi rõ (`:201`, §10).
11. Ticket contract không đổi; widget (repo ngoài) + mobile (`packages/mobile`) follow-up slice (`:138-143`, `:176-178`).
12. Mẫu verify pepper không lộ giá trị (`:153-170`).
13. `set -e` safety trong runbook (`:134`, `:160-161`, `:267`).

---

## 6. Kết luận cho coordinator

Plan `CREDENTIAL-HARDENING-0122` @ `d71b846c7` **đủ điều kiện vào B5**. Toàn bộ objections và reservations qua 3 vòng đã đóng. Các non-blocking notes N1–N3 là chi tiết triển khai/runbook, có thể đóng trong coder step/evidence mà không chặn plan. Không có NEED_REVISION kỹ thuật; không có citation sai material; không có blocker/major.

---
*Auditor: `opencode-go/beam-contributor#max` · B3 final independent · không đọc verdict final slot kia trước khi chốt.*
