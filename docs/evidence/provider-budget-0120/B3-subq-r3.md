# B3 AUDIT VERDICT (VÒNG 3/3, CUỐI) - PROVIDER-BUDGET-0120 (subq, seat 2)

**Rule provider/slot:** một slot dispatch = `provider/model`; gắn `#<variant>` không tạo slot mới. Độc lập auditor tính theo **model+provider slot** (AGENTS.md HARD RULE, owner override 2026-12-16) - cùng family ở 2 provider vẫn là 2 ghế. Ghế của tôi: `opencode/subq-savant-1.4-free#max` (seat 2). Ghế còn lại: `opencode-go/subq-savant-1.4-free#max`. Planner: `opencode-go/beam-contributor#max`. Coder dự kiến: `opencode-go/iceman-contributor-free` (highest-variant: none-available). Coordinator: `opencode-go/muse-ember-1.1-free`.

- Đối tượng vòng 3: `docs/PLAN_PROVIDER_BUDGET_0120.md` @ `dc7adbe1e` - HEAD worktree đúng commit này.
- Đã đọc 2 verdict r2: `B3-subq-r2.md` (88784829e, của tôi) và `B3-subq-go-r2.md` (f3c721c74, ghế còn lại).
- Không có verdict r3 nào trong `docs/evidence/provider-budget-0120/` lúc chốt; không đọc verdict r3 ghế còn lại.
- Claim `PROVIDER-BUDGET-0120` in-progress · heartbeat exit 0 đầu phiên · Ngày 2026-12-17 · Chỉ đọc + ghi verdict, KHÔNG chạy test (chưa có code).

## Verdict: AGREE + reservation (R1-R10)

**0 blocker · 0 major · 10 minor/reservation.** Vòng này plan được viết lại hợp nhất (không còn §13 song song), các major N1-N4 của tôi và N1-N3 của ghế còn lại đã được xử lý ở mức plan; không còn blocker cần waiver hay dừng slice. Các reservation dưới đây đóng được ở B6/B7 hoặc bằng 1-2 dòng sửa plan, KHÔNG cần vòng 4.

## Bảng đóng/mở (N1-N4 của tôi + m6, m7, m9, m12)

| Item | Yêu cầu | Bằng chứng tại dc7adbe1e | Kết luận |
|---|---|---|---|
| N1 | Thân plan hợp nhất, không 2 spec | `plan:329` "Spec duy nhất ... §1-§12; §13 không chứa spec thứ hai"; §13:325-328 chỉ còn tham chiếu evidence. §5:207-216, §4:193-199, §7:255-275, §10:307, §1:35-44 là bản duy nhất | **ĐÓNG** |
| N2 | Testing override self-consistent | `plan:64` no-op khi TESTING **trừ khi** `PROVIDER_BUDGET_ENABLED=true` set tường minh; `plan:153` reset singleton client test; test 6 `:261`, test 18 `:273`; `settings.py:22-28` đúng là nguồn TESTING | **ĐÓNG** - xem R9 (dùng chung flag production) |
| N3 | Quota atomic + TTL set-once + chỉ tăng khi grant | `plan:86-129`: 1 script với KEYS[1]=rate, KEYS[2]=day, `TIME` (`:95-96`), `INCR` chỉ khi granted (`:119-125`), `EXPIRE` day chỉ khi `day_count == 0` (`:123`); AC9 `:43` ("TTL không reset mỗi call; counter chỉ tăng khi GRANT"); test 16 `:271` | **ĐÓNG** - xem R7 (AC9 chưa đủ chặt) |
| N4 | Exception được xử lý thật ở adapter và task | `plan:218-221` yêu cầu không nuốt thành `[]`, task retry 5/10/20; test 12 `:267` partial → exception. NHƯNG chưa ghi file:line cụ thể (`adapter:1494-1513`, `tasks.py:2756-2764`) và chưa có test phía task retry | **ĐÓNG MỘT PHẦN** - R4 |
| m6 | Reserve off-by-one/AC | Text `plan:131` khớp script, nhưng hệ quả chưa được xử lý trong AC: `plan:35` control 1 thread "đúng B lần" và `plan:38` AC4 (burst 2, reserve 0, 3 lần → 2 True) **không thể xảy ra** với luật `tokens - requested > reserve` | **MỞ MỘT PHẦN** - R1, R2 |
| m7 | Lua dùng clock client | `plan:88` + `:95-96` dùng `redis.call('TIME')` | **ĐÓNG** |
| m9 | Sub-bucket ohlc/meta không traffic; tổng > top-level | `plan:82-84`, `plan:185` vẫn seed ohlc 400/60 + meta 12/5 nhưng trong S1 không entrypoint nào đi vào (DNSE daily hard-disabled `vnbroker_adapter.py:36-37,455-470`; price board chỉ VCI/KBS `:758-771`); 120+400+12=532 > top-level 500 | **MỞ** - R5 |
| m12 | "sau S0" lỗi thời | `plan:189`, `plan:311` đã ghi rõ "S0 probe chưa đo được X-RateLimit" | **ĐÓNG** |
| n5 | Priority caller-controlled | `plan:207-216` (cột Priority) vs `plan:229-239` (bảng caller) còn lệch: price board = `normal` ở bảng entrypoint nhưng `realtime` ở bảng caller; realtime_price = `realtime` nhưng caller duy nhất là prefetch nền = `normal` | **MỞ** - R3 |
## Reservations (minor - đóng ở B6/B7 hoặc 1-2 dòng plan)

### R1 [MINOR] AC1 control và AC2 setup chưa tính reserve
- `plan:35`: "control case 1 thread trả True đúng B lần đầu" với B=10. Script `:112-118` với priority mặc định `normal` và reserve 35% chỉ cấp tới khi `tokens - 1 > 3` ⇒ tối đa 6 True, không phải 10.
- `plan:36` AC2 setup "đã cấp 7 token (remaining 3)" cũng không đạt được nếu setup bằng `normal` (max 6); phải cấp bằng `realtime`/reserve=0.
- Đề xuất: control/ setup dùng priority `realtime` (hoặc reserve=0), ghi rõ trong AC.

### R2 [MINOR] AC4 không thể xanh với luật hiện tại
- `plan:38`: burst 2, reserve = floor(2*35/100) = 0, 3 lần acquire. Lần 1: `2-1=1 > 0` ⇒ True (tokens 1). Lần 2: `1-1=0 > 0` false ⇒ False. Kỳ vọng "2 True, lần 3 False" không xảy ra (chỉ 1 True) trừ khi clock trôi đủ 6s (rate 10/60 = 0.167/s).
- Đề xuất: pin clock + dùng priority `realtime` cho AC4, hoặc đổi AC thành 1 True/2 False theo đúng semantics `>`.

### R3 [MINOR] Priority ở §5 và §6 mâu thuẫn
- `plan:211` price board = `normal` vs `plan:233` "user-facing realtime price/board = realtime".
- `plan:212` realtime_price = `realtime` vs `plan:235` "warm/prefetch nền = normal" - mà caller duy nhất hiện tại của `fetch_realtime_price` là prefetch shard (`realtime_prefetch.py:599-608`).
- Test 17 `plan:272` chỉ mock bảng, không chứng minh call site.
- Đề xuất: cột §5 ghi "default priority" + bảng caller override; liệt kê caller thật kèm file:line và test tại call site.

### R4 [MINOR] N4 còn thiếu file:line cụ thể và test phía task
- `plan:221` "Ghi file:line cụ thể sẽ sửa trong B6" - chưa có trong plan.
- Cần ghi rõ: `vnbroker_adapter.py:1494` thêm `except ProviderBudgetExhausted: raise` trước broad `:1501-1513`; `data_ingest/tasks.py:2756-2764` catch thêm (hoặc cho exception subclass `DnseRateLimitError`).
- Test 12 `plan:267` chỉ kiểm phía adapter; thiếu test task nhận exception ⇒ retry và KHÔNG purge/enrichment.

### R5 [MINOR] m9 - sub-bucket chết và mô hình tổng
- `plan:82-84` + `plan:185`: `dnse:ohlc`/`dnse:meta` không có traffic trong S1 (DNSE daily hard-disabled; price board VCI/KBS; company/financials thuộc KBS/VCI) ⇒ là config CHƯA ĐO, chưa có tác dụng.
- Tổng sub-bucket 120+400+12 = 532 > top-level 500 (`plan:185`) nhưng không có aggregate enforcement.
- `plan:189` lý giải reserve trades 33% bằng "40/120" (tỉ lệ rate) trong khi reserve token = floor(20*33/100) = 6 token - hai nghĩa khác nhau.
- Đề xuất: ghi rõ "CHƯA ĐO, chưa có traffic tới S4/S10" hoặc bỏ ohlc/meta khỏi seed S1; chốt reserve theo token hay theo rate.

### R6 [MINOR] Thiếu test schema SOC cho sub_buckets/quota_per_day
- §3 `plan:163-170` đổi contract dùng chung nhưng §7 `plan:255-273` không có test round-trip `from_dict`/`to_dict`, validate reserve 0..100, quota None/≥1, backward-compat config cũ. Claim có `service_ops/tests/**` ⇒ thêm test ở đó.

### R7 [MINOR] AC9 chưa đủ chặt (có thể xanh vì lý do sai)
- `plan:43` không pin burst ≥ 6: nếu burst nhỏ, lần thứ 6 False do rate chứ không phải quota.
- Không assert `GET {bucket}:day == 5`, không assert denied không INCR (test 16 `:271` mới nói chung).
- Không test reset sau TTL (không thể chờ 86400) ⇒ cần TTL injectable/clock hoặc ít nhất assert TTL > 0 và giảm dần.
- Đề xuất: pin burst, assert day key + TTL giữa 2 lần gọi, cấu hình TTL ngắn để test reset.

### R8 [MINOR] AC10 không đo được như AC
- `plan:44`: "p95 < 5ms; nếu chưa đo → CHƯA ĐO" ⇒ không bao giờ FAIL; thiếu sample size, warmup, cách tính p95, VPS Redis, và dưới TESTING no-op sẽ đo no-op.
- Đề xuất: force-enable + Redis VPS thật, N≥1000, warmup, ghi p50/p95/p99 + baseline server latency; nếu B7 chưa chạy thì giữ `CHƯA ĐO` (L-G02).

### R9 [MINOR] Testing override dùng chung flag production
- `plan:64` bypass no-op bằng chính `PROVIDER_BUDGET_ENABLED=true`. Nếu shell env VPS đang set true (sau deploy bước 5 `plan:198`), lệnh regression `plan:287` sẽ chạy budget THẬT trên Redis dùng chung (cache/Celery broker) thay vì no-op.
- Đề xuất: cờ test riêng (vd `PROVIDER_BUDGET_TEST_FORCE`) hoặc `override_settings(TESTING=False)` trong fixture + reset singleton/local bucket; lệnh regression unset flag.

### R10 [MINOR] Lua doc/hygiene
- `plan:88` nói hash chứa `day_count`, `day_start` nhưng script dùng key riêng `KEYS[2]` và không dùng `day_start`.
- `plan:127` là dòng dead code (`if ... then end`).
- Rate key chỉ `EXPIRE` khi tạo (`plan:100-103`): key tồn tại không TTL (version cũ/operator) sẽ không bao giờ hết hạn - thêm `if TTL < 0 then EXPIRE`.
- `window_seconds` ở `plan:131` vẫn chưa định nghĩa.

## Trả lời cụm kiểm của brief

- **Thân plan hợp nhất, không 2 spec:** ĐÓNG (`plan:329`; §13 chỉ tham chiếu).
- **Testing override self-consistent:** ĐÓNG với R9 (nên tách cờ test).
- **Quota atomic/TTL:** ĐÓNG (`plan:86-129`, AC9:43) với R7.
- **ProviderBudgetExhausted xử lý thật ở `vnbroker_adapter.py:1501-1513`/`data_ingest/tasks.py:2756-2764`:** ĐÓNG MỘT PHẦN - plan yêu cầu hành vi nhưng chưa ghi file:line và thiếu test task (R4).
- **Financials 3 method:** ĐÓNG (`plan:25,215,268`; code `vnbroker_adapter.py:1615,1628,1641`).
- **AC1 reserve-adjusted:** CHƯA - R1 (control) và R2 (AC4).
- **Rà lỗi mới do revision v2:** R1, R2, R3, R10 (Lua doc/dead code), R5 (mô hình tổng) - tất cả minor; không có major mới.

## CHƯA ĐO / không kiểm chứng được trong phiên

- Không chạy test/build: audit plan, chưa có code mới (L-G02).
- Số HTTP thật trong SDK (`fetch_multiple`, VCI intraday, `q.intraday(get_all=True)`) CHƯA ĐO - vnbroker không có trong worktree.
- `maxmemory-policy` Redis CHƯA ĐO; db thật của staging CHƯA ĐO (settings default `/1` `settings.py:483`; compose dev/ghcr override `/3`; staging qua env ngoài repo).
- Redis server version CHƯA ĐO (compose dev/ghcr: `redis:7-alpine`; requirements redis-py `>=6.1,<7.0` `requirements.txt:9`). `redis.call('TIME')` cần Redis ≥ 5 - với redis:7 không vấn đề, nhưng staging phải xác nhận.
- Priority classification thật, AC10 p95, regression baseline: CHƯA CHẠY (B6/B7).
- Không đọc verdict r3 của ghế auditor còn lại trước khi chốt.

## Kết luận cổng

0 blocker + 0 major ⇒ đạt cổng B3. Không cần waiver, không dừng slice. Coordinator cho sang B6 với R1-R10 là điều kiện theo dõi (R1-R4 nên đóng trước khi viết test để tránh đỏ oan).