# B3 AUDIT VERDICT (VÒNG 2) - PROVIDER-BUDGET-0120 (subq, seat 2)

**Rule provider/slot:** một slot dispatch = `provider/model`; gắn `#<variant>` không tạo slot mới. Độc lập auditor tính theo **model+provider slot** (AGENTS.md HARD RULE, owner override 2026-12-16) - cùng family ở 2 provider vẫn là 2 ghế. Ghế của tôi: `opencode/subq-savant-1.4-free#max` (seat 2). Ghế còn lại: `opencode-go/subq-savant-1.4-free#max`. Planner: `opencode-go/beam-contributor#max`. Coder dự kiến: `opencode-go/iceman-contributor-free` (highest-variant: none-available). Coordinator: `opencode-go/muse-ember-1.1-free`.

- Đối tượng vòng 2: `docs/PLAN_PROVIDER_BUDGET_0120.md` @ `c2b19657f` - HEAD worktree đúng commit này, không lệch.
- Đã đọc vòng 1: `B3-subq.md` (commit `6db1730e6`, của tôi) và `B3-subq-go.md` (commit `60f970825`, ghế còn lại).
- Trước khi chốt: `docs/evidence/provider-budget-0120/` chỉ có 2 verdict r1; không có verdict r2 nào, nên không đọc verdict r2 ghế còn lại.
- Claim `PROVIDER-BUDGET-0120` in-progress · `npm run claim:heartbeat -- --slice PROVIDER-BUDGET-0120` exit 0 đầu phiên · Ngày 2026-12-17.
- Chế độ: chỉ đọc + ghi verdict; KHÔNG chạy test (audit plan, chưa có code mới).

## Verdict: NEED_REVISION

0 blocker · 4 major MỚI (N1-N4) · 6 minor mới (n5-n10) · 4 minor vòng 1 còn mở (m6, m7, m9, m12).

Rev đóng đúng nội dung ở nhiều điểm (O4, O6, m1, m5, m8, m10, m13), nhưng chỉ **append §13** mà không sửa thân plan → plan hiện chứa 2 spec mâu thuẫn cho cùng hành vi (N1). Thêm nữa: no-op TESTING vô hiệu hoá chính 17 test budget (N2); quota ngày/AC9 chưa atomic và không bắt được các kiểu sai phổ biến (N3); tape raise bị `except Exception` nuốt ở `vnbroker_adapter.py:1501` và task không retry (N4). Cần 1 vòng rev ngắn + re-audit B3.

## Bảng đóng/mở so với vòng 1

| Item | Nội dung vòng 1 | Rev đóng ở | Tự kiểm bằng file:line | Trạng thái |
|---|---|---|---|---|
| O1 | Token theo HTTP thật | `§13.1:293-306` | Bảng mới đếm price-board 1/symbol, realtime 1/attempt, company 1/method. Nhưng `plan:184-185` vẫn ghi "1/request (không theo symbol)" / "1/request"; vị trí acquire trong lookback loop (`vnbroker_adapter.py:604-618`) không được nêu; financials ghi "5 method" trong khi code có 3 (`vnbroker_adapter.py:1615,1628,1641`) | ĐÓNG MỘT PHẦN - thân plan mâu thuẫn (N1), n6 |
| O2 | Tape partial phải có tín hiệu | `§13.2:308-314` | Chọn raise `ProviderBudgetExhausted` + caller không purge/enrichment + retry. Nhưng `vnbroker_adapter.py:1501-1513` `except Exception` nuốt mọi exception mới → `return []`; `data_ingest/tasks.py:2756-2764` chỉ retry `DnseRateLimitError` | MỞ - N4 |
| O3 | TESTING/isolation | `§13.3:316-320` | no-op khi TESTING + db15 guard + reset bucket. Nhưng `settings.py:22-28` TESTING=True dưới `manage.py test` ⇒ mọi test budget thành no-op; không có cơ chế override cho 17 test | ĐÓNG MỘT PHẦN - N2 |
| O4 | Không default bật trước seed | `§13.4:322-329` | Deploy flag false → dry-run → force → verify → enable → verify key. Đúng trình tự. Nhưng `plan:163` (seed "sau deploy") vẫn còn | ĐÓNG (nội dung) - N1 |
| O5 | Quota/24h + 403 | `§13.5:331-335` | Có quota key `:day` + 403 helper. Chưa atomic, chưa chốt TTL/reset, seed không set quota, 403 để S2 | ĐÓNG MỘT PHẦN - N3 |
| O6 | Redis timeout/singleton + cap per-worker | `§13.6:337-340` | Singleton + 2s socket timeout + retry; caveat N×20% và `CHƯA ĐO` maxmemory-policy | ĐÓNG - n9 nhỏ về tail latency |
| O7 | Priority do caller | `§13.7:342-354` | Có bảng caller→priority, "entrypoint không tự nâng cấp". Nhưng không map caller thật/file:line, và `plan:183-185` vẫn gán realtime cứng | ĐÓNG MỘT PHẦN - n5 |
| O8 | Test 5 entrypoint + acquire=False | `§13.10:368-387` | 17 test mới cover daily/intraday/price_board/realtime_price/tape/company. Nhưng acquire=False chỉ assert ở test daily (#8), financials/get_company_financials_response không có test, `§7:213-227` vẫn 13 test cũ | ĐÓNG MỘT PHẦN - thiếu test âm tính 4 entrypoint + financials |
| m1 | Seed ghi đè operator | `§13.8:356-362` | `--dry-run` mặc định, `--force`, deep-merge, skip khi bằng current | ĐÓNG (thân `§4:152-160` chưa sửa - N1) |
| m2 | Rollback seed | `§13.12:398` | 1 dòng "tạo current mới từ payload cũ + verify"; chưa có lệnh mẫu | ĐÓNG MỘT PHẦN |
| m3 | Test VPS §12.3 + baseline + post-deploy | `§13.12:397`, `§13.14:404-409` | Post-deploy verify + CHƯA CHẠY đã có; image/worktree/danh sách test baseline sha vẫn thiếu | ĐÓNG MỘT PHẦN |
| m4 | AC latency hot path | `§13.11:392` (AC10) | Có AC10 nhưng "nếu chưa đo → CHƯA ĐO" nên không thể đỏ; cách đo không có | ĐÓNG MỘT PHẦN - n7 |
| m5 | Eviction db1 | `§13.6:340`, `§13.14:406` | Ghi CHƯA ĐO maxmemory-policy; không kiểm trên staging | ĐÓNG (đúng L-G02, đo ở B7) |
| m6 | Off-by-one reserve | không | `§2.3:106,114` không đổi | MỞ |
| m7 | Lua dùng clock client | không | `§2.3:91,95-96` không đổi | MỞ |
| m8 | Lessons L-M05/M07/T01 | `§13.13:400-402` | Đã thêm 3 lesson | ĐÓNG |
| m9 | Sub-bucket ohlc/meta không traffic; tổng > top-level | không | `§2.2:72-78`, `§4:155` không đổi | MỞ |
| m10 | Config cache verify seed | `§13.4:327` | Bước 4 có `_invalidate_config_cache()` | ĐÓNG |
| m11 | AC1 multi-process | `§1:33`, `§13.10:371` | Thêm control 1 thread; vẫn chỉ test thread | ĐÓNG MỘT PHẦN |
| m12 | "sau S0" lỗi thời | không | `plan:159,161,263` không đổi | MỞ |
| m13 | DoD đóng phiên | `§13.12:394-398` | Đủ merge --ff-only, ledger, claim done, handoff, worktree sạch | ĐÓNG |
| cit | redis 8.1.0 vs requirements <7 | `§13.14:407` | Ghi "requirements pin 6.x" + CHƯA XÁC MINH VPS; `plan:26` vẫn "8.1.0 | khớp" | ĐÓNG MỘT PHẦN - n8 |
## Findings MAJOR mới (do revision tạo ra)

### N1 [MAJOR] Rev chỉ append §13, thân plan giữ spec cũ → 2 spec mâu thuẫn cho cùng hành vi

- `plan:184` "1/request (không theo symbol)" **vs** `plan:299` "1/symbol (không phải 1 batch)".
- `plan:193` "dừng pagination (break) và trả records đã thu" **vs** `plan:310` "phải raise ProviderBudgetExhausted".
- `plan:163` seed "sau merge/deploy staging" **vs** `plan:324` "Deploy với PROVIDER_BUDGET_ENABLED=false" rồi seed.
- `plan:152-160` seed override thẳng dict provider **vs** `plan:358-362` `--dry-run` mặc định/`--force`/deep-merge.
- `plan:259` lessons 9 mục **vs** `plan:402` thêm 3 mục.
- `plan:213-227` 13 test **vs** `plan:370-387` 17 test.
- Bảng mapping tự khai "đóng ở §5/§7/§4" (`plan:279-286`) nhưng các section đó không được sửa - chỉ §13 mới.
- Hệ quả: coder đọc §5/§7 trước sẽ implement hành vi cũ (đặc biệt tape partial - dữ liệu). Không có dòng nào nói "§13 thay thế §x".
- Đề xuất: sửa trực tiếp thân plan, hoặc tối thiểu ghi rõ ngay đầu §13: "§13 THAY THẾ các dòng sau: §5:184-193, §4:152-163, §7:213-227, §10:259, §11:263" và đánh dấu từng dòng cũ.
- Owner: planner · Stage: rev trước B6.

### N2 [MAJOR] No-op khi TESTING vô hiệu hoá chính 17 test budget; AC10 sẽ xanh giả

- `settings.py:22-28`: dưới `manage.py test`, `TESTING=True` (trừ khi `DJANGO_TESTING` override).
- `plan:318`: acquire no-op (trả True) khi "TESTING=True/DJANGO_TEST truthy". Không có cơ chế force-enable cho test.
- Hệ quả trên test plan `plan:371-387`: AC1 50 thread nhận 50 True > capacity → đỏ vì lý do sai; AC3 (2 True/1 False), AC4 (2 True/1 False), AC9 (5 True/6 False) đều đỏ; AC10 p95 ≈ 0ms → xanh giả vì đo đường no-op chứ không đo EVAL thật.
- Đề xuất: thêm cờ override hẹp (vd `PROVIDER_BUDGET_FORCE_ENABLED=1` đọc per-call hoặc fixture patch `_is_disabled`) áp cho mọi test trừ test kill-switch (`plan:376`); AC10 bắt buộc chạy trên đường thật; ghi rõ thứ tự ưu tiên env/TESTING.
- Owner: planner/coder · Stage: rev + B6.

### N3 [MAJOR] Quota ngày (§13.5) chưa đủ đặc tả và AC9 không bắt được các kiểu sai

- `plan:334`: "acquire kiểm tra cả rate bucket và day quota" - không nói có 1 Lua script 2 KEYS hay 2 lần gọi Redis. Nếu 2 lần: race giữa check và trừ quota giữa nhiều process; AC9 single-thread không bao giờ thấy.
- TTL: nếu day key dùng `EXPIRE 86400` mỗi call (giống `§2.3:110`) thì key không bao giờ hết hạn khi còn traffic → quota không reset; AC9 "reset sau TTL 86400" (`plan:391`) không được test (không có time control/TTL ngắn).
- Không nói quota chỉ bị trừ khi rate bucket cũng cấp → có thể đốt quota cho request bị rate chặn.
- Seed (`plan:155-157`, `§13.8`) không set `quota_per_day` → mặc định None = không enforce sau seed; helper 403 `plan:335` không caller nào trong S1 (đợi S2) → O5 mới đóng trên giấy.
- AC9 dưới TESTING no-op (N2) không chạy được; cần flush day key giữa test.
- Đề xuất: 1 Lua script 2 keys (rate + day), TTL chỉ set khi tạo key (INCR rồi EXPIRE nếu TTL < 0), trừ quota chỉ khi grant, seed giá trị quota đã đo hoặc ghi rõ "không enforce tới S9", AC9 thêm ca 2 process/đa thread + denied-not-counted + reset bằng TTL ngắn configurable.
- Owner: planner/coder · Stage: rev + B6.

### N4 [MAJOR] `ProviderBudgetExhausted` không tới được caller với code hiện tại

- `plan:310-314` yêu cầu raise `ProviderBudgetExhausted`, caller không purge/enrichment, Celery retry 5/10/20 ("đã có").
- Thực tế: `vnbroker_adapter.py:1494-1500` chỉ re-raise `DnseRateLimitError`; `:1501-1513` `except Exception` bắt mọi loại mới → log + `return []`. Exception mới bị nuốt thành list rỗng.
- `data_ingest/tasks.py:2756-2764` chỉ catch `DnseRateLimitError` để retry; exception mới sẽ làm task FAILED, không retry.
- Đề xuất: hoặc cho `ProviderBudgetExhausted` subclass `DnseRateLimitError` (ghi rõ lý do), hoặc thêm `except ProviderBudgetExhausted: raise` trước broad except ở adapter và catch riêng trong task; test assert task nhận exception + không purge/không enrichment + retry được.
- Owner: planner/coder · Stage: rev + B6.
## Findings MINOR mới

### n5 [MINOR] §13.7 priority table chưa map vào caller thật; vẫn mâu thuẫn §5
- `plan:342-354` đưa bảng khái niệm ("user-facing realtime", "catch-up materializer", "warm/prefetch nền") nhưng không nêu hàm/file:line nào nhận `priority` và caller nào truyền giá trị gì. Trong code hiện tại: `fetch_realtime_price` chỉ được prefetch shard gọi (`realtime_prefetch.py:599-608`); `_fetch_intraday_frame` được warm task gọi (`data_ingest/tasks.py:465` → `vnbroker_adapter.py:1239`); `fetch_price_board_snapshots_batch` từ materializer (`vnbroker_materializer.py:197`). Không có caller "user-facing realtime" trực tiếp trong S1.
- `plan:183-185` vẫn gán cứng realtime cho 3 entrypoint, trái `plan:354` "entrypoint không tự nâng cấp".
- Test #17 `plan:387` chỉ "Priority caller table (mock)" - không chứng minh caller thật truyền đúng.
- Đề xuất: bảng caller→priority kèm file:line + chữ ký hàm đổi (`priority` keyword), test tại call site thật.

### n6 [MINOR] §13.1 đếm method financials sai
- `plan:303` "fetch_company_financials | 5 method → 5 HTTP". Code thật có 3 method: `finance.ratio` (`vnbroker_adapter.py:1615`), `finance.income_statement` (`:1628`), `finance.balance_sheet` (`:1641`). Sửa thành 3 (hoặc liệt kê method).

### n7 [MINOR] AC10 không thể đỏ và thiếu định nghĩa phép đo
- `plan:392`: "p95 acquire < 5ms với 50 thread trên Redis VPS; nếu chưa đo → ghi CHƯA ĐO" ⇒ không bao giờ FAIL, không phải gate.
- Không định nghĩa: bao nhiêu sample, warmup, đo latency của `acquire` hay wall-clock, p95 tính trên mẫu nào, Redis server latency baseline.
- Dưới TESTING no-op thì p95 ≈ 0 → xanh giả (N2). Đề xuất: bắt buộc force-enable + VPS Redis thật, ≥1000 mẫu, warmup, ghi p50/p95/p99 + baseline.

### n8 [MINOR] Citation redis version vẫn mâu thuẫn ở thân plan
- `plan:26` vẫn "python redis 8.1.0 | khớp"; `requirements.txt:9` pin `redis>=6.1.0,<7.0`; `plan:407` chỉ ghi CHƯA XÁC MINH VPS. Sửa dòng 26 hoặc bỏ version (EVAL/HSET/EXPIRE có ở 6.x).

### n9 [MINOR] `socket_timeout=2` + retry: worst-case block chưa bound
- `plan:339`: timeout 2s + "retry on timeout", chưa nói số lần retry/backoff tối đa. Với retry, worst-case block > 2s/acquire trong 16-thread prefetch; AC10 p95 không phủ tail. Đề xuất ghi rõ max attempts hoặc hạ timeout (0.5-1s) và một test worst-case.

### n10 [MINOR] Tên setting/env TESTING không khớp code
- `plan:318` ghi "Django setting TESTING=True/DJANGO_TEST truthy"; thực tế env là `DJANGO_TESTING` (`settings.py:22-24`) và biến là `TESTING` (`:28`). Sửa cho khỏi patch nhầm tên.

### Các minor vòng 1 còn MỞ (không được rev đóng)
- m6 off-by-one reserve (`§2.3:106,114` không đổi).
- m7 Lua dùng clock client thay vì Redis TIME (`§2.3:91,95-96` không đổi).
- m9 `dnse:ohlc`/`dnse:meta` chưa có traffic S1 + tổng sub-bucket 532 > top-level 500 (`§2.2:72-78`, `§4:155` không đổi) + trades reserve 35 khác Q2 40 (`STRATEGY_PLAN:49`).
- m12 "điều chỉnh sau S0" lỗi thời (`plan:159,161,263` không đổi).

## AC9 / AC10 có thể xanh giả không? (brief hỏi trực tiếp)

- **AC9 (quota ngày): CÓ.** (a) Dưới TESTING no-op, `acquire` luôn True → test chỉ đỏ/không chạy, không kiểm quota thật (N2). (b) Nếu quota bị trừ trước khi rate bucket cấp, AC9 happy-path vẫn xanh nhưng production đốt quota cho request bị chặn. (c) Nếu day key bị gia hạn TTL mỗi call, AC9 không thấy vì không chờ 24h. (d) Race đa process không được test. AC9 hiện chỉ chứng minh happy-path single-process.
- **AC10 (latency): CÓ.** Không thể FAIL theo thiết kế; nếu chạy trong test suite thì đo đường no-op. Không có định nghĩa mẫu đo. Cần force-enable + VPS Redis thật + số mẫu/warmup/p95 rõ ràng.

## CHƯA ĐO / không kiểm chứng được trong phiên

- Không chạy test/build: audit plan, chưa có code mới (L-G02).
- `fetch_multiple`, VCI intraday: số HTTP thật bên trong SDK CHƯA ĐO (vnbroker không có trong worktree).
- `maxmemory-policy` Redis staging CHƯA ĐO.
- Version redis thật trên VPS CHƯA ĐO; requirements pin `>=6.1,<7.0` (`requirements.txt:9`).
- Không đọc verdict r2 của ghế auditor còn lại trước khi chốt.