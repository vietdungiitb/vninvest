# B3 r3 VERDICT — CUT-DUPLICATE-LOAD-0121 (auditor: subq-go)

> Slice `CUT-DUPLICATE-LOAD-0121` · branch `feat/cut-duplicate-load-0121` · worktree `D:\Mujoco Projects\wt\cut-duplicate-load-0121`
> Đối tượng: `docs/PLAN_CUT_DUPLICATE_LOAD_0121.md` @ `a907fc9b9` (revision B3 vòng 2; trước đó `a6f02a951`, gốc `ccc29ad5e`)
> Đã đọc lại verdict của tôi: `B3-subq-go.md` (`ad6ff49c0`), `B3-subq-go-r2.md` (`a824ae5b6`).
> Ngày: 2026-12-18 · Chế độ: chỉ đọc + viết verdict (không sửa source, không chạy test/gate, không SSH staging)

## Identity

| Vai trò | Model |
|---|---|
| coordinator | `opencode-go/muse-ember-1.1-free` |
| planner (tác giả plan) | `opencode-go/beam-contributor#max` |
| coder dự kiến | `opencode-go/iceman-contributor-free` (highest-variant: none-available) |
| auditor này | `opencode-go/subq-savant-1.4-free#max` |
| auditor còn lại | `opencode/subq-savant-1.4-free#max` |

## VERDICT: NEED_REVISION

Còn **1 major (O1-r3)** về mâu thuẫn flag/TESTING của shard gate; mọi objection lớn khác của vòng 1-2 đã đóng. 8 điểm nhỏ M1-r3…M8-r3. Không có blocker REJECT.

---

## 1. Bảng đóng / mở

| Nguồn | Objection | Trạng thái r3 |
|---|---|---|
| go O1-r2 / oc O14-r2 | Công thức gate | **MỞ một phần (O1-r3)** — công thức `not enabled or window` đã đúng và nhất quán (plan:50,56,86,206); `_in_trading_session` giữ nguyên (plan:47) nên 4 test session `:250-260` an toàn; nhưng shard gate + default TESTING của `TICKER_PREFETCH_SESSION_ONLY` vẫn mâu thuẫn |
| go O2-r2 | Manual bypass | **ĐÓNG** — chuyển sang `data_ingest/views.py:218-234` (reachable; viewset `IsAdminUser` tại `views.py:107`), force xuyên task/materializer (plan:99,117), admin-ops bỏ khỏi SCOPE + non-goals (plan:35,127). Reservation: test #10 chỉ kiểm enqueue |
| go O3-r2 / oc O16-r2 | Planner pre-check | **ĐÓNG** — flag-aware (plan:94-96); mapping skipped/partial/success khớp `data_ingest/tasks.py:2435-2445` (status_lookup có skipped/partial/success/failed). Minor: import layering |
| go O4-r2 / oc O20-r2 | Claim | **ĐÓNG** — claim `origin/vnsc-claims` 9 files gồm `market_serving/**`, không `admin_ops`; plan:127 khớp thực tế |
| go O5-r2 / oc O18-r2 | Deploy/đo staging | **ĐÓNG** — baseline → merge → deploy `dev` → verify → đo lại (plan:171-177); `staging-deploy` có trong `coord.json:26-27` + `protectedPaths /opt/vninvest` (`:45`); AC5b delta cùng cửa sổ + control raw + 4 provider (plan:188-201); AC8 chỉ PASS sau đo lại (plan:177). Minor: cơ chế verify commit; AC9 không contingency |
| oc O15-r2 | TESTING defaults | **MỞ một phần (O1-r3)** |
| oc O17-r2 | AC5b fixed-window | **ĐÓNG** (plan:109,188-189; age check 3000s đủ chừa 600s) |
| oc O19-r2 | `_pick_latest_bar` guard | **ĐÓNG** (plan:67-70 concrete; `test_vnbroker_realtime_latest.py:26-32` vẫn pass với frame 1 dòng) |
| oc O21-r2 | 30-day probe | **ĐÓNG một phần** — AC9 (plan:113) + §9:233; thiếu fallback nếu probe fail (M2-r3) |
| oc O22-r2 | Wording AC1/AC5b | **ĐÓNG** |
| go M1-r2 | Health URL | **RÚT LẠI (tôi sai ở r2)** — `/api/core/v1/health` ĐÚNG qua nginx rewrite `packages/web/docker/nginx.conf:312` (`/api/core/v1/*` → `/core/v1/*`) trên cổng 8080 của frontend nginx |

Citation mới đã tự mở trong r3: `settings.py:656-661` ĐÚNG; `materializers.py:25-46` ĐÚNG; `vnbroker_materializer.py:142,196-197,245-257` ĐÚNG; `data_ingest/views.py:218-234` ĐÚNG; `vninvest_core/urls.py:75-76` ĐÚNG; `coord.json:26-27,45` ĐÚNG; `deploy-staging.sh:12-13,136-140` ĐÚNG; `nginx.conf:310-323` ĐÚNG; `test_vnbroker_realtime_latest.py` TỒN TẠI; baseline `a6f02a951` code-identical `c6a6dfa67` (đã tự kiểm `git diff c6a6dfa67 a6f02a951` chỉ docs, `merge-base --is-ancestor` exit 0).

---

## 2. Objection còn mở

### O1-r3 [Major] Shard gate: `TICKER_PREFETCH_SESSION_ONLY` default ON ở TESTING (plan:58,82) mâu thuẫn với việc 5 test shard phải pass (plan:165)

- Plan:76 vẫn thêm fail-fast `_in_trading_session()` (hoặc wrapper) ở đầu `prefetch_realtime_ticker_shard`.
- `_in_trading_session()` giữ nguyên (plan:47) = `DEFAULT_SESSION_ONLY=True` khi env None (`realtime_prefetch.py:68,146-152`), không có nhánh TESTING, và không có env override toàn cục trong repo (grep `TICKER_PREFETCH_SESSION_ONLY`: chỉ `realtime_prefetch.py:146` + test tự set tạm `:266-274`).
- Vì vậy ngoài phiên, shard `.run()` trả `skipped_offhours`; 5 test `test_realtime_prefetch.py:290,372,396,405,439` assert `status == 'ok'` (ví dụ `:295`) sẽ ĐỎ. Plan:58 và §4:160-165 khẳng định chúng pass theo default hiện tại là **không đúng**.
- Nếu thay vào đó shard dùng `_session_allows('TICKER_PREFETCH_SESSION_ONLY')` với `_session_gate_enabled` TESTING-off thì 5 test pass, nhưng plan:58 ("không TESTING-aware") và plan:82 ("on") lại SAI; đồng thời line 60 chỉ yêu cầu TESTING default off cho "flag mới".
- **Sửa (chọn 1, ghi rõ vào plan + test):**
  (a) giữ shard gate dùng legacy `_in_trading_session`, sửa 5 test shard patch `_in_trading_session` + thêm test dương tính gate-on; hoặc
  (b) shard dùng wrapper `_session_allows` và `TICKER_PREFETCH_SESSION_ONLY` TESTING-off, cập nhật plan:58/82; hoặc
  (c) bỏ shard gate khỏi scope (scheduler đã gate `:366-377`) và ghi lý do.
  Dù chọn cách nào, thêm 1 test ghim hành vi thay vì phụ thuộc giờ chạy thật (tránh flaky ngoài 08:30–15:30 ICT).

---

## 3. Điểm nhỏ mới / còn lại

- **M1-r3** — §5 bước 4 "Verify commit đang chạy khớp sha merge" chưa có cơ chế: health payload không có commit (`vninvest_core/views_health.py:10-16`), label `com.vninvest.release` mặc định `staging` (`docker-compose.staging.yml:154-156`) và `deploy-staging.sh` không set `APP_RELEASE`. Cần lệnh cụ thể (vd `git -C /opt/vninvest rev-parse HEAD` + code-presence check `docker exec vninvest-core-api python -c "import market_serving.realtime_prefetch as m; print(hasattr(m,'_session_allows'))"`).
- **M2-r3** — AC9 nếu probe empty/exception thì slice "không triển khai no-retry production" nhưng plan không định nghĩa contingency (fallback 1 call ngắn khi empty, hay đóng slice partial). Chốt trước B6.
- **M3-r3** — Test #10 chỉ kiểm enqueue; thiếu test materializer thật sự nhận `force_session_override` (batch fetch được gọi khi force ngoài phiên).
- **M4-r3** — §11:248 vẫn gán "subq-go O1" cho đường materializer; O1 vòng 1 của tôi là shard gate TESTING. Sửa traceability.
- **M5-r3** — Claim note trên `origin/vnsc-claims` ghi "MATERIALIZER_SESSION_ONLY" (4 flag) trong khi plan chỉ có 3 flag, materializer dùng chung `PRICE_BOARD_SESSION_ONLY` (plan:55,83). Đồng bộ note hoặc tách flag.
- **M6-r3** — Plan:98 mô tả mapping skipped/partial/success nhưng bỏ case `failed`; chốt bảng mapping đầy đủ (kể cả failed) để khớp `global_symbol_planner.py:316-323` + `data_ingest/tasks.py:2435-2445`.
- **M7-r3** — Plan:104 để ngỏ patch target "nếu import lazy, hoặc top-level"; chốt lazy import cho `_session_allows`/`_session_window_open` ở `data_ingest.tasks` và `global_symbol_planner` (repo pattern, tránh vòng import market_serving ↔ data_ingest).
- **M8-r3** — Plan:47 giữ `_in_trading_session` nguyên vẹn nhưng :51 tách `_session_window_open` khỏi nó ⇒ dễ nhân đôi logic thời gian. Nên để `_in_trading_session` gọi lại `_session_window_open` (behavior giữ nguyên, kể cả fail-open) thay vì copy.

## 4. Điểm đúng cần giữ

- Công thức `_session_allows = (not _session_gate_enabled) or _session_window_open` đúng nghĩa rollback và nhất quán ở §1.2/§1.5/§6.
- Không đổi `_in_trading_session` ⇒ 4 test session cũ (`test_realtime_prefetch.py:250-274`) an toàn.
- Manual trigger chuyển sang đường reachable thật (`data_ingest/views.py:218-234`, admin-only sẵn), bỏ admin-ops 410 khỏi SCOPE.
- Planner pre-check flag-aware + mapping status khớp code thật; tránh log `queued` bị reconciler gắn `failed`.
- Protocol đo: baseline trước merge, deploy đúng `dev` sau merge, giữ resource `staging-deploy`, AC5b delta cùng cửa sổ 1h với control raw và TTL age, AC8 chỉ PASS sau đo lại.
- AC3 A/B/C, AC9 probe, materializer gate chỉ live REST + DailyPrice fallback, `_pick_latest_bar` algorithm concrete, regression matrix 14 file.

## 5. Giới hạn của audit này

- B3 chỉ đọc: KHÔNG chạy test/gate, KHÔNG SSH staging, KHÔNG gọi provider.
- Claim JSON đọc từ `origin/vnsc-claims` tại thời điểm audit.
- Không đọc verdict r3 của ghế còn lại trước khi chốt verdict này.

## 6. Kết luận

**NEED_REVISION** vì O1-r3. Chỉ cần chốt rõ helper + TESTING default của shard gate và cập nhật danh sách test tương ứng (hoặc bỏ shard gate); các mục M1-r3…M8-r3 sửa cùng vòng. Các objection lớn O2-r2…O5-r2 đã đóng.
