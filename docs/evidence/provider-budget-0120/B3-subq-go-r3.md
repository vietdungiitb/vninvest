# B3 AUDIT VERDICT VÒNG 3/3 (CUỐI) - PROVIDER-BUDGET-0120 (subq-go)

Rule provider/slot (Owner 16/12): độc lập của auditor tính theo **model+provider slot**, không theo family. Slot của tôi `opencode-go/subq-savant-1.4-free#max`; auditor còn lại `opencode/subq-savant-1.4-free#max`; planner `opencode-go/beam-contributor#max`; coder dự kiến `opencode-go/iceman-contributor-free` (highest-variant: none-available); coordinator `opencode-go/muse-ember-1.1-free`.

- Đối tượng: `docs/PLAN_PROVIDER_BUDGET_0120.md` @ `dc7adbe1e` (HEAD worktree đúng commit khi audit).
- Đã đọc verdict r2: của tôi `B3-subq-go-r2.md` (f3c721c74) và slot kia `B3-subq-r2.md` (88784829e). KHÔNG đọc verdict r3 của slot kia trước khi chốt.
- Ngày 2026-12-17. Chỉ đọc + ghi verdict; không sửa source, không chạy test.

## VERDICT: NEED_REVISION

**0 blocker · 1 major mới (M1) · các minor còn mở liệt kê ở §3.**
**N1-N3 của tôi: N1 ĐÓNG · N2 ĐÓNG · N3 ĐÓNG phần lớn.** Không có blocker nào không-thể-đóng bằng sửa plan.

Revision v2 làm đúng việc phải làm: **hợp nhất vào thân plan** (diff `e656bb7b1..dc7adbe1e` = 162 dòng thêm / 104 xoá; §13 giờ chỉ là con trỏ evidence, plan:325-329). Tape raise, price-board 1/symbol, seed flags + deploy order, priority caller table, redis citation, financials 3 method, TIME trong Lua, TESTING override, singleton reset, baseline sha, 12 lessons... đều đã nằm trong §1-§12 và không còn spec thứ hai. M1 là lỗi còn lại trong chính Lua script: TTL rate key set-on-create gây reset burst định kỳ khi có traffic liên tục - đóng bằng 1 dòng.

## 1. Bảng đóng/mở N1-N3 (vòng 2) + N4 của slot kia

| # | Nội dung r2 | Trạng thái r3 | Bằng chứng tự mở |
|---|---|---|---|
| N1 | §13 append tạo 2 spec mâu thuẫn | **ĐÓNG** | Diff `e656bb7b1..dc7adbe1e` sửa thật thân plan (162+/104-). §13 chỉ còn con trỏ: "Spec duy nhất trong thân plan là các mục §1-§12; §13 không chứa spec thứ hai" (plan:329). Grep residual `1/request`, `records đã thu`, `8.1.0`, `DJANGO_TEST`, `5 method`, `sau merge/deploy`, `break` = 0 hit |
| N2 | TESTING no-op làm test budget không đo được; thiếu override/reset; sai tên env | **ĐÓNG** | Override: no-op khi TESTING **trừ khi** `PROVIDER_BUDGET_ENABLED=true` set tường minh (plan:64). Singleton reset setUp/tearDown + guard đúng db (plan:153, test 18 plan:273). Tên đúng `settings.TESTING` (plan:18,29; settings.py:22-28). Còn minor xem §3 |
| N3 | Quota ngày chưa atomic/TTL/increment; AC9 không đo được | **ĐÓNG phần lớn** | 1 Lua với 2 KEYS rate+day (plan:91,95-128); day TTL set-on-create (plan:123); chỉ INCR khi GRANT (plan:119-125); AC9 đo được: TTL không reset + không trừ khi bị chặn (plan:43, test 16 plan:271). Còn minor: seed quota=None, 403 helper |
| N4 (slot kia) | `ProviderBudgetExhausted` bị nuốt ở adapter:1501 | **ĐÓNG ở mức plan** | §5 yêu cầu không nuốt thành `[]` và task retry (plan:218-221); test 12 (plan:267). Còn thiếu test phía caller retry |

Minor v1 đã đóng trong v2: m2 (plan:296), m3 baseline (plan:290), m5 (plan:317 CHƯA ĐO), m7 clock (Lua dùng `TIME`, plan:95-96), m8 (12 lessons, plan:307), m10 (plan:197), m12 (plan:189,311), m13 (plan:293-296), n6 (3 method, plan:25,215), n8 (plan:27), n10 (plan:18,64).

## 2. M1 [MAJOR] TTL rate key set-on-create → reset burst định kỳ khi traffic liên tục

- plan:88 chốt "TTL set-on-create (không EXPIRE mỗi call)"; script chỉ `EXPIRE` rate key khi key vừa tạo (plan:100-103), còn day key mới đúng là set-on-create (plan:123).
- Rate key TTL = `max(120, 2*window_seconds)` (plan:131). Dưới traffic liên tục, key hết hạn sau ~120s dù đang dùng; acquire kế tiếp thấy `tokens == nil` → `tokens = capacity` (plan:100-101) → **burst đầy định kỳ mỗi 120s**. Ví dụ trades 120 rpm/burst 20 → +20 token/2 phút (~+10 rpm); vci 240/40 → +20 rpm. Idle expiry thì vô hại (sau window bucket đã đầy), nhưng mid-traffic expiry là over-grant thật.
- Hệ quả: trần provider bị vượt có chu kỳ dù không AC nào bắt được (các test chạy < 120s) - đúng loại "xanh vì chưa gặp".
- **Fix 1 dòng:** đưa `EXPIRE KEYS[1]` ra ngoài `if tokens == nil` (refresh rate TTL mỗi call, vẫn set-on-create cho day key). Đóng được ở plan hoặc B6 kèm test key TTL còn > 0 sau nhiều call / giả lập thời gian > rate_ttl. Không cần vòng 4.

## 3. Minor còn mở (không chặn; B6/B7 đóng hoặc ghi CHƯA ĐO)

| # | Vấn đề | File:line |
|---|---|---|
| a | AC1 control "1 thread True đúng B lần" sai khi reserve 35% + priority normal (chỉ ~B-reserve); cần priority `realtime` hoặc reserve=0 | plan:35,106 |
| b | AC4 burst=2 → reserve `floor(0.7)=0`; grant thứ 2 phụ thuộc refill lẻ giữa 2 lần gọi → pin clock hoặc dùng priority realtime | plan:38,106 |
| c | AC10 "nếu chưa đo → CHƯA ĐO" nên không bao giờ FAIL; nếu chạy dưới TESTING no-op sẽ đo no-op. Cần force-enable + định nghĩa sample/warmup/p95 | plan:44 |
| d | Reset `_LOCAL_BUCKETS` bị bỏ khỏi v2 (r2 plan:320 có); test 18 chỉ reset Redis client → AC3/AC4 (Redis-down) không isolate | plan:153,273 |
| e | Precedence TESTING: "set tường minh" chưa định nghĩa presence-check; test list không ghi test budget nào set `PROVIDER_BUDGET_ENABLED=true` | plan:63-64,255-273 |
| f | `window_seconds` chưa định nghĩa ở đâu → không tính được TTL | plan:131 |
| g | Mô tả hash fields `day_count`,`day_start` không khớp script (day counter ở KEYS[2] qua INCR); dòng no-op `if tokens == ... then end` | plan:88,127 |
| h | `fetch_daily_history` ghi "1/symbol" nhưng thực tế 1 token mỗi source attempt (fallback chain) | plan:209; adapter:921-931 |
| i | Price-board: acquire N lần cho 1 batch; nếu 1 lần bị từ chối thì "continue provider" trong khi N-1 token đã cấp bị lãng phí → cần all-or-nothing hoặc fetch subset | plan:211 |
| j | Priority caller table chưa map file:line; caller `realtime_prefetch.py` / `vnbroker_materializer.py` ngoài claim scope (claim chỉ market_data/**, data_ingest/tasks.py) | plan:229-239 |
| k | Quota seed = None cho mọi bucket → không enforce sau seed; `report_quota_exhausted` chưa caller/test S1 | plan:183-185,159 |
| l | `dnse:ohlc`/`dnse:meta` chưa có traffic S1; tổng sub-bucket 120+400+12=532 > top-level 500 | plan:185 |
| m | AC1 nói thread/process nhưng test vẫn chỉ thread | plan:35,256 |
| n | `socket_timeout=2` + "retry" chưa bound số lần/backoff → tail latency xấu nhất chưa biết | plan:153 |
| o | `ProviderBudgetExhausted` chưa định nghĩa module/class; thiếu test caller retry (chỉ test adapter) | plan:218-221,267 |
| p | Không test schema SOC round-trip/validate/backward-compat; fail-before vẫn dựa ImportError (L-V04) | plan:161-170,255,275 |
| q | `TIME` trong script + ghi sau đó cần Redis ≥7 (effects replication); compose dùng `redis:7-alpine` nhưng version staging CHƯA ĐO | plan:88,95; docker-compose.ghcr.yml:54 |

## 4. Điểm đúng cần giữ

1. Hợp nhất thân plan, §13 thành con trỏ - đúng yêu cầu N1; không còn spec thứ hai.
2. Tape: `raise ProviderBudgetExhausted` là hành vi duy nhất (plan:213,244), caller retry/không enrichment (plan:218-221), test positive/negative (plan:267).
3. §5 bảng token/HTTP per entrypoint, price-board 1/symbol, company 4 method, financials đúng 3 method (plan:207-216).
4. Seed: `--dry-run` mặc định, `--force`, deep-merge, skip khi bằng current (plan:176-180); deploy order false → dry-run → force → verify → enable → verify key (plan:193-199); rollback cụ thể (plan:296).
5. Lua: 1 script gộp rate + quota 2 KEYS, `TIME` server, chỉ tăng quota khi grant, day TTL set-on-create (plan:86-131).
6. TESTING override hẹp + singleton reset + guard db15 + baseline sha/tên test (plan:64,153,251,290).
7. §0 citation đã sửa: requirements pin redis 6.x CHƯA KIỂM (plan:27), financials 3 method (plan:25), TESTING (plan:18,29).
8. 12 lessons đúng file:line thật (plan:307).

## 5. CHƯA ĐO / không kiểm chứng trong phiên

- Không chạy test/build - chưa có code mới (L-G02).
- Số HTTP thật trong SDK (`fetch_multiple`, VCI intraday) CHƯA ĐO (plan:319); Redis server version staging CHƯA ĐO; maxmemory-policy CHƯA ĐO (plan:317).
- Không đọc verdict r3 của slot kia trước khi chốt.

## 6. Bằng chứng phiên audit

- `git rev-parse HEAD` = `dc7adbe1e6a56d99c65b9ef42a67c7239e4b3774`; worktree sạch trước khi commit verdict.
- `git diff --stat e656bb7b1 dc7adbe1e -- docs/PLAN_PROVIDER_BUDGET_0120.md` = 162 insertions, 104 deletions.
- Tự mở đọc: plan đầy đủ (dc7adbe1e); `vnbroker_adapter.py:1478-1517` (nuốt exception), `:921-931` (fallback chain); `data_ingest/tasks.py:2756-2764`; `vninvest_core/settings.py:18-47`; `docker-compose.ghcr.yml:53-54`; `requirements.txt:9`; 12 lesson file:line; verdict r1/r2 của cả 2 slot.