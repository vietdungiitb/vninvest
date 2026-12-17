# B3 AUDIT VERDICT VÒNG 2 - PROVIDER-BUDGET-0120 (subq-go)

Rule provider/slot (Owner 16/12): độc lập của auditor tính theo **model+provider slot**, không theo family. Slot của tôi `opencode-go/subq-savant-1.4-free#max`; auditor còn lại `opencode/subq-savant-1.4-free#max`; planner `opencode-go/beam-contributor#max`; coder dự kiến `opencode-go/iceman-contributor-free` (highest-variant: none-available); coordinator `opencode-go/muse-ember-1.1-free`.

- Đối tượng: `docs/PLAN_PROVIDER_BUDGET_0120.md` @ `c2b19657f` (HEAD worktree đúng commit khi audit; worktree sạch trước commit verdict).
- Đã đọc verdict vòng 1: của tôi `B3-subq-go.md` (60f970825) và slot kia `B3-subq.md` (6db1730e6). KHÔNG đọc verdict r2 của slot kia trước khi chốt.
- Ngày 2026-12-17. Chỉ đọc + ghi verdict; không sửa source, không chạy test (chưa có code).

## VERDICT: NEED_REVISION

**0 blocker · 3 major mới (N1-N3) · 9 minor (N4-N12).**
r1 của tôi: **3 đóng** (R4, R5, R8) · **7 một phần** (O1, O2, O3, R2, R3, R6, R11) · **4 mở** (R1, R7, R9, R10).

Revision chấp nhận toàn bộ objection và bổ sung §13 đúng hướng ở nhiều mục (§13.4 deploy order, §13.6 singleton/caveat, §13.8 seed flags, §13.1 bảng token, §13.12 DoD). Nhưng: (N1) diff chỉ **append §13**, không sửa §1-§11 → thân plan và §13 mâu thuẫn trực tiếp về đúng những hành vi cốt lõi; (N2) quy tắc TESTING no-op làm chính các test budget (AC3/AC4/AC9) không thể đo đúng và AC1 false-green; (N3) quota ngày thiếu spec TTL/atomic/increment nên AC9 chưa đo được và có thể khoá quota vĩnh viễn. Chưa thể sang B6 ở dạng này.

## 1. Bảng đóng/mở từng O/R vòng 1 (tự mở lại file:line)

| # | Nội dung r1 | Trạng thái r2 | Bằng chứng |
|---|---|---|---|
| O1 | Tape partial phải có tín hiệu, không im lặng | **MỘT PHẦN** | §13.2 (plan:310-314) chốt raise `ProviderBudgetExhausted` + test positive/negative. NHƯNG §5 vẫn ghi break + trả partial (plan:193); caller retry chưa nối (data_ingest/tasks.py:2756 chỉ bắt `DnseRateLimitError`); không test phía caller |
| O2 | Seed ghi đè config operator | **MỘT PHẦN** | §13.8 (plan:358-362): `--dry-run` default, `--force`, deep-merge field. NHƯNG §4 vẫn mô tả hành vi ghi mặc định (plan:160); §9 rollback vẫn còn dấu hỏi (plan:248) |
| O3 | Scope wiring company/financials | **MỘT PHẦN** | §13.9 (plan:366) chọn wire 3 entrypoint; §13.1 có dòng token (plan:302-304). NHƯNG bảng wiring §5 (plan:180-186) không có dòng nào; số method financials sai (N5) |
| R1 | AC4 determinism (reserve=0, luật `>`) | **MỞ** | AC4 (plan:36) không đổi; Lua không đổi (plan:106) |
| R2 | Warm loop gắn priority realtime | **MỘT PHẦN** | §13.7 nói warm/prefetch nền = normal (plan:350); §5 vẫn realtime (plan:183); §11 vẫn CHƯA ĐO (plan:265) |
| R3 | Token accounting theo HTTP thật | **MỘT PHẦN** | §13.1 (plan:291-306) có bảng; mâu thuẫn §5 (N1); test đếm token chỉ có #13 company_info (plan:383) |
| R4 | Local fallback per-process | **ĐÓNG** | Caveat N×20% + phương án giảm % (plan:340); còn chi tiết init dict trong lock (chưa ghi) |
| R5 | Test atomic an toàn DB15 + reset state | **ĐÓNG** | Guard `/15` → skip + CHƯA CHẠY (plan:319); fixture clear local buckets (plan:320); còn thiếu reset Redis singleton (N2) |
| R6 | Redis client pool + clock skew | **MỘT PHẦN** | §13.6 singleton + socket timeout (plan:339); Lua vẫn dùng clock client (plan:96), `TIME` chưa làm |
| R7 | Test schema SOC round-trip/validate/backward-compat | **MỞ** | Danh sách test (plan:371-387) không có mục nào cho schema |
| R8 | AC1 wording tự mâu thuẫn | **ĐÓNG** | AC1 sửa thành `≤ B + ceil(rate*elapsed)` + control case (plan:33); control còn lỗi reserve (N6) |
| R9 | Fail-before tầm thường (ImportError) | **MỞ** | Plan vẫn dựa "ImportError/AttributeError (đỏ)" (plan:370-371, 228) |
| R10 | TTL/window chưa định nghĩa | **MỞ** | plan:114 vẫn `max(120, 2*window)` không định nghĩa window |
| R11 | Citation redis 8.1.0 | **MỘT PHẦN** | §13.14 thừa nhận requirements pin 6.x (plan:407); bảng §0 vẫn "8.1.0 · khớp" (plan:26) |

## 2. Checklist đặc biệt của brief

| Mục | Kết luận |
|---|---|
| Token đếm theo HTTP thật từng entrypoint (bảng + test) | MỘT PHẦN - bảng §13.1 có; §5 mâu thuẫn; chỉ 1 test đếm (company_info); financials sai số method (N5); realtime lookback 4 HTTP đúng (adapter:604-618) |
| Tape cạn budget raise `ProviderBudgetExhausted`, không partial | MỘT PHẦN - §13.2 đúng hướng; §5:193 còn partial; retry caller chưa nối (N4) |
| Seed `--dry-run` default + `--force` | ĐÓNG ở §13.8; §4:160 còn mô tả cũ (N1) |
| Company/financials wiring | MỘT PHẦN - §13.9 chọn wire; §5 thiếu dòng; §13.1 sai số method |
| TESTING no-op + db15 guard | **KHÔNG ĐẠT** - N2 |
| Deploy order flag false → seed → enable | ĐÓNG - §13.4 (plan:324-329); §2.1 default true cần ghi chú "deploy set false" |
| Quota/day + 403 | MỘT PHẦN - §13.5/AC9 nhưng thiếu spec (N3); 403 defer S2 cần Owner waiver |
| Priority caller table | MỘT PHẦN - §13.7 có bảng; §5 hardcode ngược; chưa gắn caller thật (N11) |
| Redis singleton timeout | ĐÓNG - §13.6; timeout 2s hot path là caveat (N9); clock skew còn mở |
| Local cap caveat | ĐÓNG - §13.6 (plan:340) |
| AC9/AC10 đo được | **KHÔNG** - N3, N12 |

## 3. Findings mới do revision tạo ra

### N1 [MAJOR] Revision chỉ append §13, thân plan không sửa → hai nguồn sự thật mâu thuẫn
`git diff e656bb7b1 c2b19657f -- docs/PLAN_PROVIDER_BUDGET_0120.md`: chỉ thêm §13 (141 dòng thêm, 1 dòng xoá), §1-§11 nguyên văn. Các cặp mâu thuẫn trực tiếp:
- Price board: plan:184 "1/request (không theo symbol)" **vs** plan:299 "1/symbol (không phải 1 batch)".
- Realtime price: plan:185 "1/request" **vs** plan:300 "tối đa 4 HTTP · 1/token mỗi lần thử" (đúng source: adapter:604-618 loop lookback 0/3/7/30).
- Tape: plan:193 "break + trả records đã thu" **vs** plan:310 "phải raise ProviderBudgetExhausted".
- Intraday priority: plan:183 "realtime" **vs** plan:298 "normal (caller override)" / plan:350 "warm/prefetch nền = normal".
- Seed: plan:160 "chạy lại ... tạo row nếu khác" **vs** plan:358-360 "--dry-run default, chỉ ghi khi --force".
- Rollback: plan:248 còn dấu hỏi **vs** plan:398 quy trình cụ thể.
- Redis version: plan:26 "8.1.0 · khớp" **vs** plan:407 "requirements pin 6.x".
- Kill-switch: plan:59 default true **vs** plan:324 deploy với false.
- Bảng ánh xạ plan:279 ghi O1 đóng ở "§5 (bảng đếm token per entrypoint) + §7" nhưng bảng đó nằm ở §13.1 và §5 chưa có.
Hệ quả: coder/gate đọc §5-§9 sẽ implement hành vi cũ; không thể attest plan "đã đóng O". **Fix:** hợp nhất quyết định §13 vào thân §2-§9 (hoặc ghi một dòng NORMATIVE: "§13 override §1-§11 khi lệch" + liệt kê đúng các mục lệch) và xoá câu cũ.

### N2 [MAJOR] TESTING no-op làm test budget không đo được; thiếu cơ chế override và reset singleton
- plan:318: `acquire` no-op (True) khi `TESTING=True`. Mọi test budget chạy dưới `manage.py test` đều có TESTING=True (settings.py:22-28) ⇒ AC3 (plan:35) kỳ vọng 2 True/1 False sẽ nhận 3 True (FAIL), AC4 (plan:36) 2 True/1 False cũng FAIL, AC9 (plan:391) 5 True/1 False FAIL; AC1 (plan:33) assert `granted ≤ B` luôn xanh với 0 grant = **false green**.
- Không có cơ chế tắt no-op cho budget tests (override_settings(TESTING=False) hay env riêng), không có test khẳng định no-op chỉ dành cho suite thường.
- Tên env: settings dùng `DJANGO_TESTING` (settings.py:22), plan ghi "DJANGO_TEST" (plan:318) - sai tên.
- §13.6 singleton (plan:339) + §13.3 guard (plan:319): nếu client singleton đã tạo từ `settings.REDIS_URL` trước khi `override_settings(REDIS_URL=.../15)`, guard sẽ kiểm URL mới nhưng client vẫn trỏ DB cũ (db1 dùng chung cache/Celery - settings.py:483,513-514). §13.3 chỉ reset `_LOCAL_BUCKETS` (plan:320), không reset Redis client.
- **Fix:** budget tests dùng `@override_settings(TESTING=False)` (và override REDIS_URL=/15) + fixture reset `_REDIS_CLIENT` và `_LOCAL_BUCKETS`; giữ no-op cho regression suite; sửa tên env thành `DJANGO_TESTING`.

### N3 [MAJOR] Quota ngày: TTL, atomicity, increment semantics chưa đủ spec; AC9 chưa đo được
- plan:334: day key `{prefix}:budget:{bucket}:day` TTL 86400s. Nếu dùng cùng pattern `EXPIRE` mỗi lần acquire như script rate (plan:110) thì TTL bị refresh liên tục ⇒ dưới traffic liên tục quota **không bao giờ reset** (khoá quota vĩnh viễn). Phải set TTL **một lần khi tạo key** (hoặc key theo ngày lịch).
- Atomicity: plan không nói rate-check và day-check nằm trong **cùng 1 EVAL**. Nếu 2 script riêng: 2 process cùng thấy count=4 và cùng được cấp ⇒ overspend quota. Cần 1 script với 2 key (repo 1 Redis, không cluster) hoặc spec thứ tự INCR.
- Increment semantics: tăng day counter khi **grant** hay **attempt**? Nếu tăng trước khi rate grant, request bị rate chặn vẫn ăn quota ngày; nếu sau, AC9 "6 lần → 6 False" phải định nghĩa lần thứ 6 bị chặn bởi day check (rate bucket phải đủ).
- AC9 (plan:391) "reset sau TTL 86400" **không thể test** trong suite; cần tham số TTL/clock inject hoặc assert `TTL > 0` như AC1. AC9 cũng không nằm trong danh sách AC §1.
- **Fix:** spec rõ key/TTL set-once, script gộp, thứ tự tăng, và cách test reset.

### N4 [MINOR] `ProviderBudgetExhausted` chưa được retry thật
plan:313 nói "Celery retry theo backoff 5/10/20 phút (đã có)" nhưng `backfill_intraday_tick_system` chỉ catch `DnseRateLimitError` (data_ingest/tasks.py:2756-2764). `ProviderBudgetExhausted` mới sẽ propagate → task fail, không retry, trừ khi nó subclass `DnseRateLimitError` (plan không nói) hoặc thêm except (tasks.py nằm trong claim). Thiếu test phía caller.

### N5 [MINOR] Số method financials sai
plan:303 "5 method → 5 HTTP"; thật tế `fetch_company_financials` gọi 3 method: ratio, income_statement, balance_sheet (vnbroker_adapter.py:1615, 1628, 1641). Dòng wrapper 0 acquire là đúng: `get_company_financials_response` reuse `fetch_company_financials` (adapter:1795) + cache 12h (adapter:1789-1792, 1812).

### N6 [MINOR] AC1 control case sai khi reserve bật
plan:33 "control case 1 thread trả True đúng B lần đầu". Với priority mặc định normal và reserve 35%, script chỉ cấp khi `tokens - 1 > reserve` (plan:106) ⇒ capacity 10 chỉ được 6 grant, không phải 10. Control phải dùng priority `realtime` (hoặc reserve=0) và ghi rõ.

### N7 [MINOR] AC5 không cập nhật theo bảng mới; AC9/AC10 nằm ngoài §1
AC5 (plan:37) vẫn chỉ daily/intraday/tape; AC9/AC10 chỉ có ở §13.11 (plan:391-392), không ở danh sách AC §1. Gate/attestation đọc §1 sẽ không thấy.

### N8 [MINOR] realtime_price "cap lookback configurable" chưa có trong code
plan:300 nói cap lookback configurable; hiện tuple `(0, 3, 7, 30)` hardcode (adapter:604). Hoặc ghi rõ giữ nguyên tối đa 4, hoặc thêm scope đổi code.

### N9 [MINOR] socket_timeout=2s trên hot path
plan:339 đặt `socket_timeout=2`. Khi Redis treo, mỗi acquire có thể block tới 2s (× source × symbol; warm loop 30 mã có thể ~60-120s, prefetch 16 thread cùng block). AC6 (plan:38) chỉ đo bucket cạn, không đo Redis-hang. Cân nhắc ≤0.5s + test Redis-hang (không chỉ `eval` raise).

### N10 [MINOR] `report_quota_exhausted` chưa caller trong S1
plan:335 thêm helper nhưng S2 mới wire ⇒ dead code trong S1. Ghi rõ hoặc bỏ khỏi S1.

### N11 [MINOR] Bảng priority §13.7 chưa gắn vào caller thật
Bảng caller generic (plan:344-354) nhưng chưa chỉ điểm gọi thật: warm loop (settings.py:779 → tasks.py:465/511 → adapter:345) và prefetch (market_serving/realtime_prefetch.py:594-608, 16 worker gọi fetch_realtime_price). Vẫn không audit được ai tiêu reserve.

### N12 [MINOR] AC10 p95 chưa có cách đo
plan:392: thiếu sample size, warm-up, công cụ percentile; và dưới TESTING no-op (N2) sẽ đo no-op chứ không đo acquire thật. Cần đo ngoài no-op (override) trên Redis VPS.

## 4. Điểm đúng cần giữ của revision

1. AC1 sửa đúng dạng đo được: `granted ≤ B + ceil(rate*elapsed)` với elapsed đo thật + control case (plan:33) - chỉ cần sửa priority của control (N6).
2. §13.1 là hướng đúng: bảng HTTP thật/token cho từng entrypoint, thừa nhận chỗ xấp xỉ và đối chiếu `provider_metrics` (plan:293-306).
3. §13.2 quyết định raise thay vì partial + test positive/negative (plan:310-314) - đúng L-V04, cần hợp nhất vào §5.
4. §13.3 guard DB15 → skip + CHƯA CHẠY (L-G02) và reset local buckets (plan:319-320) - đúng, cần thêm reset singleton.
5. §13.4 deploy order đầy đủ false → dry-run → force → verify → enable → verify key thật (plan:324-329).
6. §13.6 singleton client + socket timeout + caveat aggregate per-worker (plan:337-340).
7. §13.8 `--dry-run` default, `--force`, deep-merge field (plan:356-362).
8. §13.9 chọn wire company/financials để giữ "mọi entrypoint REST" (plan:366).
9. §13.10 test list mở rộng gồm wire 5 entrypoint + price_board/realtime/company + assert HTTP not called khi acquire False (plan:371-387).
10. §13.12 DoD + post-deploy verify + rollback concrete (plan:394-398).
11. Lessons bổ sung đúng file:line thật: L-M05 (multi-agent-2.md:6), L-M07 (:34), L-T01 (tooling-traps.md:44).

## 5. CHƯA XÁC MINH

- Số HTTP thật bên trong SDK (`fetch_multiple`, VCI intraday, `q.intraday(get_all=True)`) - vnbroker package không có trong worktree; §13.1 ghi CHƯA ĐO là trung thực.
- maxmemory-policy Redis staging (plan:406).
- Version redis thật trên VPS - requirements pin `>=6.1,<7.0` (requirements.txt:9).
- AC10 p95, priority classification thật, regression baseline (plan:405-409).
- Không chạy test nào trong phiên này (chưa có code) - L-G02.

## 6. Bằng chứng phiên audit

- `git rev-parse HEAD` = `c2b19657fbd4bae07ce1a0fe25a17b812bd63ce4`; worktree sạch; diff `e656bb7b1..c2b19657f` chỉ thêm §13 vào plan + 2 verdict r1.
- Tự mở đọc trong phiên: plan đầy đủ, `settings.py:18-47,470-539,779`, `vnbroker_adapter.py:283,592-631,896,1516-1673,1772-1813`, `data_ingest/tasks.py:2677,2756-2764,2828`, `market_serving/realtime_prefetch.py:594-608`, `docs/LESSONS/multi-agent-2.md:1-40`, `tooling-traps.md:40-51`, `requirements.txt:9`.
- Không đọc verdict r2 của slot kia trước khi chốt (tại thời điểm chốt chỉ có verdict r1 trong thư mục).