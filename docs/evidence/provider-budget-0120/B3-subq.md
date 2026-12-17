# B3 AUDIT VERDICT - PROVIDER-BUDGET-0120 (subq, seat 2)

**Rule provider/slot:** một slot dispatch = `provider/model`; gắn `#<variant>` không tạo slot mới. Độc lập auditor tính theo **model+provider slot** (AGENTS.md HARD RULE, owner override 2026-12-16) - cùng family ở 2 provider vẫn là 2 ghế. Ghế của tôi: `opencode/subq-savant-1.4-free#max` (seat 2). Ghế còn lại: `opencode-go/subq-savant-1.4-free#max`. Planner: `opencode-go/beam-contributor#max`. Coder dự kiến: `opencode-go/iceman-contributor-free` (highest-variant: none-available). Coordinator: `opencode-go/muse-ember-1.1-free`.

- Đối tượng: `docs/PLAN_PROVIDER_BUDGET_0120.md` @ `e656bb7b1` - HEAD worktree đúng commit này, không lệch.
- Branch `feat/provider-budget-0120` · claim `PROVIDER-BUDGET-0120` in-progress · `npm run claim:heartbeat -- --slice PROVIDER-BUDGET-0120` exit 0 đầu phiên.
- Ngày 2026-12-17 · Chế độ: chỉ đọc + ghi verdict; KHÔNG chạy test (audit plan, chưa có code mới).
- Không đọc verdict của ghế còn lại trước khi chốt (thư mục `docs/evidence/provider-budget-0120/` chưa tồn tại lúc bắt đầu phiên).

## Verdict: NEED_REVISION

0 blocker · 8 major (O1-O8) · 13 minor (m1-m13).

Hướng plan đúng và khớp kiến trúc strategy plan §7.2: Redis Lua token bucket, sub-bucket DNSE, priority reserve, kill-switch, seed SOC, wire 5 entrypoint REST. Nhưng 4 lỗ hổng là bản chất chứ không phải polish: (a) token đếm theo logical call chứ không theo HTTP thật (O1); (b) tape partial im lặng có thể làm mất dữ liệu vĩnh viễn (O2); (c) hành vi TESTING/test isolation chưa định nghĩa sẽ vỡ suite hiện có và có thể chạm Redis staging thật (O3); (d) rollout default-on trước seed (O4). Cộng thêm: thiếu quota/24h + 403 so với spec S1 (O5), Redis client/timeout và cộng dồn local cap (O6), priority không theo caller (O7), thiếu test wiring 2/5 entrypoint + mọi nhánh acquire=False (O8). Cần rev plan + re-audit B3 trước khi vào B6.

## Bảng đối chiếu Lessons (brief bắt buộc)

| Lesson | Plan trích | Heading thật | Kết luận |
|---|---|---|---|
| L-V01 | `verification.md:10` | `## L-V01` dòng 10 - đo phải có control trước khi tin số | KHỚP một phần: AC1 (plan:33) đo elapsed/refill thay vì tin số thô; nhưng chưa có control đơn giản (1 thread, đáp án biết trước) trước khi tin đếm 50 thread. Nên ghi control vào test plan. |
| L-V04 | `verification.md:73` | `## L-V04` dòng 73 - assert giá trị thật + luôn có test dương tính | KHÔNG ĐỦ: thiếu wiring test cho price_board/realtime_price và mọi nhánh acquire=False (O8); test chỉ assert "called" vẫn xanh nếu code phớt lờ kết quả acquire. |
| L-G02 | `build-gates.md:19` | `## L-G02` dòng 19 - KHÔNG báo PASS cho thứ chưa chạy | KHỚP một phần: §11 (plan:261-267) ghi CHƯA XÁC MINH; nhưng chưa có block post-deploy AC + `CHƯA CHẠY` cho verify Redis key/priority thật (m3). |
| L-M05 | KHÔNG trích | `multi-agent-2.md:6` - Docker chết chặn new-agent.ps1; slice BE không được "skip DB" | Không vi phạm: slice BE chạy Postgres VPS (AC7). Nên thêm vào danh sách Lessons áp dụng (plan:259) kèm checklist ngắn. |
| L-M07 | chỉ ngầm ở `plan:243` | `multi-agent-2.md:34` - gate byte-sensitive đỏ ở mọi worktree, đo 3 lần trước --no-verify | Thực chất ĐÚNG (SKIP_PRE_PUSH_GATE + lý do trong commit body), nhưng không nằm trong danh sách plan:259 → m8. |
| L-M08 | `multi-agent-2.md:48` | `## L-M08` dòng 48 - đọc runbook §12 trước thí nghiệm, dọn sau | KHỚP một phần: §8 có VPS + DROP DB tạm; thiếu worktree tạm/dọn container/pin image/baseline (m3). |
| L-T01 | KHÔNG trích | `tooling-traps.md:44` - ghi file = đổi line-ending, `numstat` trước stage | Nên thêm: evidence md mới và file Python do coder ghi trên Windows; pre-commit chạy normalize-eol. m8. |
| L-B01 | `backend.md:6` | `## L-B01` dòng 6 - BE test phải Postgres | KHỚP: AC7 (plan:39) chạy Postgres VPS; DB tạm có teardown (plan:242). |

Đã kiểm thêm các lesson plan có trích: L-002 (`multi-agent.md:19`), L-M02 (`:94`), L-005 (`:55`), L-B02 (`backend.md:20`) - tất cả đúng heading/dòng thật.

## Bảng kiểm chứng citation nguồn (tự mở đọc tại e656bb7b1)

| # | Plan nói | Thực tế tại HEAD audit | Kết quả |
|---|---|---|---|
| 1 | §0 bảng bằng chứng #1-#12, #14 (plan:14-27) | Tự đọc đúng file:line: `vnbroker_provider_health.py:46-86`; `domain_configs/vnbroker.py:74-148,207-210`; `settings.py:483,504-535`; `vnbroker_adapter.py:283,651,724,896,1311-1348`; `provider_metrics.py:21-22`; `service_ops/models.py:59-98` | KHỚP |
| 2 | #13 "Redis lib version python redis 8.1.0" (plan:26) | `packages/core/backend/requirements.txt:9` pin `redis>=6.1.0,<7.0` | MÂU THUẪN / CHƯA KIỂM - phải ghi nguồn số 8.1.0 (pip show trên VPS?) hoặc sửa |
| 3 | CACHES Redis db 1 + KEY_PREFIX core | `settings.py:483,504-511`; thêm `CELERY_BROKER_URL = REDIS_URL` `:513-514` | KHỚP; kèm hệ quả chung db với broker/cache (m5) |
| 4 | Entrypoint trong adapter | `vnbroker_adapter.py:283,651,724,896,1348`; tape loop `:1311-1345` (500 page, mỗi page 1 HTTP) | KHỚP |
| 5 | Strategy plan §7.2 | `DNSE_PRIMARY_STRATEGY_PLAN.md:134-146` (quota :141, 429/403 :143, 20%/worker :144) + O2 `:250` | KHỚP ngữ cảnh; plan thiếu quota/403 (O5) |
| 6 | Runbook §12.3 | `docs/STAGING_VPS_RUNBOOK.md:442-471` (image `:staging` :463, worktree :449-450, teardown :466-470) | KHỚP một phần - plan §8 không theo đủ (m3) |
| 7 | Baseline pre-existing | Mẫu `docs/evidence/credential-ssot-0121/gates.md:23-33` (origin/dev sha + 6 failure theo tên) | Plan không nêu baseline/sha (m3) |
| 8 | S0 là predecessor | `PROBE_REPORT.md:18` - không capture được X-RateLimit trong S0 | Plan:263 "sau S0" gây hiểu S0 còn pending (m12) |
| 9 | Warm intraday là beat job | `settings.py:778-783` → `tasks.py:465` → `vnbroker_adapter.py:1239` | KHỚP (O7) |
| 10 | Prefetch realtime | `settings.py:685-690`; `realtime_prefetch.py:594-608` (16 worker) | KHỚP (O7) |
## Findings MAJOR

### O1 [MAJOR] Token đếm theo logical call, không theo HTTP thật → budget không chặn được trần provider

- `plan:184` chốt price-board = **1 token cho cả `fetch_multiple`** ("không theo symbol"). `market_serving/vnbroker_materializer.py:197` gọi batch cho toàn universe (beat `settings.py:656-661`, mỗi 300s). Nếu `fetch_multiple` là 1 HTTP/mã (đúng cách tải được mô tả ở `DNSE_PRIMARY_STRATEGY_PLAN.md:41`: price board ~1.942 mã/180s), thì 1 token đang đại diện cho N request → budget cho phép vượt trần provider N lần.
- `plan:185` realtime_price = 1 token, nhưng `_fetch_realtime_price_with_quote_class` lặp `lookback_days in (0,3,7,30)` (`vnbroker_adapter.py:604-618`) → tối đa 4 HTTP cho 1 token.
- Hệ quả: mục tiêu số 1 của slice ("không vượt rate limit/quota DNSE", strategy plan `:21`) không được bảo đảm. Các con số rpm/burst trông an toàn nhưng provider có thể nhận gấp nhiều lần.
- Đề xuất: đếm token ở lớp thấy từng HTTP attempt (hoặc cộng theo số symbol/attempt thật), hoặc ghi rõ + đo "HTTP thật/token" cho từng entrypoint trong evidence rồi sizing lại bucket; thêm AC so sánh `provider_metrics` calls với số token tiêu thụ.
- Owner: planner/coder · Stage: sửa plan trước B6; đo ở B6/B7.

### O2 [MAJOR] Tape hết budget trả partial im lặng → caller có thể đánh dấu "đã đủ" và chạy enrichment trên dữ liệu thiếu

- `plan:193`: "dừng pagination (break) và trả records đã thu".
- `fetch_intraday_tape_history` hiện không có tín hiệu partial. Caller `backfill_intraday_tick_system` ghi ticks rồi lần sau skip theo coverage: `has_full_tick` hoặc `tick_shares/daily_volume >= 0.85` (`data_ingest/tasks.py:2741-2747`), và chạy chain whale/session-facts/synthesize ngay trên dữ liệu vừa ghi (`tasks.py:2802-2811`).
- Hệ quả: khi budget cắt ở trang giữa, nếu phần đã lấy đạt >=85% volume → lần sau SKIP vĩnh viễn phần thiếu; enrichment sinh fact sai từ partial. Đây là mất dữ liệu im lặng đúng nghĩa, không phải "trả records đã thu" vô hại.
- Đề xuất: trả tín hiệu partial (raise `BudgetExhausted` hoặc flag), caller KHÔNG chạy enrichment, KHÔNG ghi "full", và cho resume (giữ `next_page_token`); thêm test cho nhánh này (âm tính + dương tính L-V04).
- Owner: planner/coder · Stage: sửa plan trước B6.

### O3 [MAJOR] Hành vi trong TESTING / test isolation chưa định nghĩa → vỡ suite hiện có và có thể bắn vào Redis staging thật

- Budget dùng Redis client riêng, không qua `CACHES`, nên `TESTING → LocMem` (`settings.py:523-535`) không tự vô hiệu hoá nó. Plan không nói gì về TESTING.
- CI không có Redis service (grep `redis` trong `.github/workflows` = 0 hit). `_redis_client()` nối `localhost:6379` → exception → local fallback với capacity = max(1,int(10*0.2)) = 2 (`plan:60,133-135`). Local bucket là dict module-global (`plan:132`), không reset giữa test → sau 2 acquire mọi call bị từ chối. Các test hiện có gọi path đã wire nhiều lần: `test_vnbroker_intraday_dnse_rt.py:70`, `test_provider_metrics.py:315`, `test_vnbroker_benchmark.py:131` → đỏ hàng loạt.
- Nếu regression trên VPS chạy với `REDIS_URL` mặc định db 1 (plan §8 `:238-240` không override), budget key của test nằm chung db với cache + Celery broker của staging (`settings.py:483,504-511,513-514`) và ăn vào budget thật của app đang chạy.
- Đề xuất: quy định rõ `PROVIDER_BUDGET_ENABLED=false` khi TESTING (hoặc fake client autouse) + reset state fixture; nếu muốn test thật thì DB riêng (15) cho TOÀN BỘ suite và skip có báo cáo khi không có Redis; atomic test ghi `CHƯA CHẠY` khi thiếu Redis (L-G02).
- Owner: planner/coder · Stage: sửa plan trước B6.
### O4 [MAJOR] Rollout: default bật trong khi seed chạy SAU deploy → cửa sổ throttle bằng config mặc định 60/10

- `plan:59` kill-switch default true; `plan:163` seed "sau merge/deploy staging, trước khi bật traffic".
- Thực tế deploy = traffic bật ngay (beat/worker). Trước seed, bucket dùng default SOC 60 rpm / burst 10 (`vnbroker_provider_health.py:57-58`) cho toàn bộ DNSE trades; prefetch 16 thread (`realtime_prefetch.py:594-608`) + warm mỗi 5 phút đốt hết burst ngay → phần lớn acquire False → dữ liệu realtime stale trong cửa sổ đó; nếu quên seed thì vĩnh viễn.
- Đề xuất: deploy với `PROVIDER_BUDGET_ENABLED=false` → seed → verify `get_soc_vnbroker_config()` → bật. Thêm AC cho trình tự này và test kill-switch đọc per-call (không cache lúc import).
- Owner: planner/coordinator · Stage: sửa plan + B7.

### O5 [MAJOR] Thiếu cửa sổ quota/24h + xử lý 403 quota so với spec S1

- `DNSE_PRIMARY_STRATEGY_PLAN.md:141` ("hai cửa sổ: rate/h + quota/24h (O2)"), `:143` (Retry-After; phân biệt 429/403/transport), `:250` (O2 được đóng bằng S1). Plan chỉ có token bucket rate, không nhắc quota ngày hay 403.
- Đề xuất: implement quota window + 403 pause, hoặc ghi waiver Owner và cập nhật strategy plan (không để "O2 đã đóng" trong khi S1 không làm).
- Owner: planner/Owner · Stage: sửa plan trước B6.

### O6 [MAJOR] Redis client thiếu timeout/pool/singleton; local cap 20% là per-worker nên tổng có thể vượt trần

- Plan không nói `_redis_client()` được tạo thế nào. `redis.from_url` mặc định không socket timeout (tiền lệ `vnbroker_adapter.py:216`; ngược lại `service_ops/tasks.py:853` đặt `socket_connect_timeout=2, socket_timeout=2`). AC3 chỉ mock `eval` raise → không phủ "Redis treo" (block thread của prefetch 16 worker và warm loop).
- `plan:60,133-135`: local cap = 20% **per process**. Với N process (api workers + celery workers + beat), tổng trần fallback = N×20% → N>5 là vượt 100% trần provider khi Redis down. Strategy plan `:144` cũng chốt "20%/worker", nhưng hệ quả cộng dồn chưa được plan này nêu/đo.
- Đề xuất: spec client singleton + `socket_connect_timeout`/`socket_timeout` ≤ 1s + pool size; test Redis-hang (không chỉ raise); ghi rõ rủi ro aggregate và phương án (giảm % theo số worker, semaphore host-level, hoặc chấp nhận có lý do bằng văn bản).
- Owner: planner/coder · Stage: sửa plan trước B6.

### O7 [MAJOR] Priority hardcode theo entrypoint, không theo caller → không audit được ai dùng reserve

- `plan:183-186` gán cứng: `_fetch_intraday_frame` = realtime, `fetch_realtime_price` = realtime, price board = realtime, tape = backfill.
- `_fetch_intraday_frame` được `warm_intraday_universe` gọi (`settings.py:778-783` → `tasks.py:465` → `vnbroker_adapter.py:1239`) và `fetch_realtime_price` được prefetch shard gọi (`realtime_prefetch.py:599-608`) → đây là serving/catch-up nền, không phải request người dùng. Theo Q1 (`STRATEGY_PLAN:48`) catch-up cũng thuộc lớp được bảo vệ, nên đây không phải vi phạm spec; nhưng reserve trở thành "reserve chống backfill" chứ không phải "reserve realtime", và warm burst có thể đốt hết reserve trước request realtime.
- Không caller nào truyền priority, nên đường backfill tương lai gọi `_fetch_intraday_frame` sẽ tự động thành protected mà không ai thấy.
- Đề xuất: priority là tham số caller (default normal) + bảng caller→class được test; AC đo tỉ lệ token theo class; cân nhắc bucket catch-up tách khỏi realtime nếu muốn reserve đúng nghĩa.
- Owner: planner · Stage: sửa plan trước B6.

### O8 [MAJOR] Wiring test thiếu 2/5 entrypoint và mọi nhánh acquire=False (L-V04)

- AC5 (`plan:37`) và test list (`plan:222-224`) chỉ cover daily, intraday, tape 2 page. price_board (`plan:184`) và realtime_price (`plan:185`) không có test wiring.
- Không test nào cho hành vi khi acquire False (`plan:188-193`: continue source, return None, break pagination). Test chỉ assert "called", nên nếu code phớt lờ kết quả acquire (luôn gọi HTTP) test vẫn xanh → false-green đúng L-V04.
- Đề xuất: thêm test dương tính + âm tính cho từng entrypoint; assert HTTP KHÔNG được gọi khi acquire False; assert tape không chạy enrichment khi partial (O2).
- Owner: coder · Stage: B6 test plan.
## Findings MINOR

### m1 [MINOR] Seed có thể ghi đè config operator đã sửa và làm mất field khác
- `plan:152` nói "build payload từ current config (để không mất field khác) rồi override", nhưng `plan:154-157` thay cả dict provider. Nếu `per_provider_config['dnse']` đang có `timeout`/`max_retries` do operator set, seed sẽ nuốt. Chạy lại seed cũng reset rpm đã tinh chỉnh.
- Đề xuất: deep-merge từng field + `--force` (mặc định không ghi đè giá trị đã khác default) + `--dry-run` in diff.
- Owner: coder · Stage: B6.

### m2 [MINOR] Rollback seed chưa có quy trình/verify
- `plan:248` còn dấu hỏi ("tạo config mới không override?"). `ServiceConfig` versioned (`service_ops/models.py:88-95` chỉ mark false khi tạo current mới) nên rollback = tạo current mới từ payload cũ; cần lệnh mẫu + verify `get_soc_vnbroker_config()` trước/sau.
- Owner: planner/coder · Stage: B6.

### m3 [MINOR] Test VPS §12.3 chưa đủ chi tiết; baseline chưa khóa; thiếu AC post-deploy
- Plan §8 (`plan:230-243`) thiếu: pin image (runbook `:463` ghi `:staging`; evidence slice trước dùng `:cutover`), worktree tạm + dọn, `docker run --rm --entrypoint python` (runbook `:459-464`), dọn container, `redis-cli -n 15 FLUSHDB` chưa chứng minh db 15 không ai dùng.
- AC7 (`plan:39`) "baseline pre-existing không regression" không nêu sha + tên test. Mẫu đúng: `docs/evidence/credential-ssot-0121/gates.md:23-33` (origin/dev sha + 6 pre-existing failures theo tên). Không baseline thì không tách được regression mới.
- Post-deploy verify Redis key thật (`core:1:budget:*`, `HGETALL tokens/last`, sub-bucket `dnse:trades`) và priority thật chưa phải AC nào → phải thêm block B7 và ghi `CHƯA CHẠY` đúng L-G02 tới khi chạy staging. Hiện §11 chỉ ghi CHƯA XÁC MINH chung.
- Owner: planner/coder/coordinator · Stage: plan + B7.

### m4 [MINOR] Không có AC latency hot-path
- AC1 chỉ đếm grant; AC6 chỉ đo nhánh timeout/deny. 1 EVAL/request × 16 thread prefetch + warm loop chưa được đo p95. Đề xuất AC: p95 acquire < 5ms khi 50 thread trên Redis VPS, hoặc ghi `CHƯA ĐO` + cách đo ở B7.
- Owner: coder · Stage: B6/B7.

### m5 [MINOR] Budget key ở db 1 chung cache + broker; eviction policy CHƯA ĐO
- `settings.py:483,504-511,513-514`: cùng db 1. Nếu `maxmemory-policy` evict (allkeys-lru...) thì mất hash → lần sau tokens reset về full → burst vượt trần ngay sau eviction. Repo không khai maxmemory (grep compose = 0 hit).
- Đề xuất: kiểm `CONFIG GET maxmemory-policy` trên staging, ghi evidence; hoặc dùng db riêng (ngoài 1 và 15) cho budget.
- Owner: coder/coordinator · Stage: B7.

### m6 [MINOR] Off-by-one reserve
- Script từ chối khi `tokens - requested <= reserve` (`plan:106`) → backfill dừng khi còn reserve+1 token; text `plan:114` nói "remaining sau cấp <= reserve". Không sai an toàn nhưng lệch mô tả và AC2 không phân biệt. Sửa text hoặc dùng `>=` cho khớp.
- Owner: planner · Stage: 1 dòng plan.

### m7 [MINOR] Lua dùng clock của client
- `plan:91,95` truyền `now` từ client thay vì `redis.call('TIME')`; multi-process clock skew (một process nhanh) có thể refill quá mức. Đề xuất lấy TIME trong script.
- Owner: coder · Stage: B6.

### m8 [MINOR] Danh sách Lessons thiếu L-M05/L-M07/L-T01
- `plan:259`; L-M07 chỉ được áp dụng ngầm ở `plan:243`. Thêm 3 lesson + checklist ngắn (bảng Lessons ở trên).
- Owner: planner · Stage: 1 dòng plan.

### m9 [MINOR] DNSE `ohlc`/`meta` sub-bucket không có traffic trong S1; tổng sub-bucket > top-level
- DNSE daily hard-disabled (`vnbroker_adapter.py:36-37,455-470`); price board chỉ VCI/KBS (`:758-771`); company/financials không nằm trong 5 entrypoint wire → `dnse:ohlc` và `dnse:meta` là config chưa có tác dụng.
- Tổng sub-bucket 120+400+12 = 532 > top-level 500 (`plan:155`) mà không có aggregate enforcement. Ngoài ra trades reserve seed 35 khác Q2 đề xuất 40 (`STRATEGY_PLAN:49`).
- Đề xuất: ghi rõ "CHƯA ĐO, chưa có traffic tới khi S4/S10" hoặc bỏ bớt; chốt mô hình aggregate.
- Owner: planner · Stage: plan.

### m10 [MINOR] Config cache 45s và verify sau seed
- `plan:120`: cache 45s/process. Sau seed, lệnh verify `get_soc_vnbroker_config()` (`plan:163`) có thể đọc cache cũ ở process khác → verify phải gọi `_invalidate_config_cache()` hoặc chờ TTL. Cũng nên ghi rõ cache miss = 1 DB query trong hot path.
- Owner: coder · Stage: B6.

### m11 [MINOR] AC1 "thread/process" nhưng test chỉ thread
- `plan:33` nói N thread/process; test thực tế dùng 50 thread (`plan:214`). Lua atomic đảm bảo lý thuyết cho multi-process, nhưng AC rộng hơn test. Ghi rõ giới hạn hoặc thêm test 2 process.
- Owner: coder · Stage: B6.

### m12 [MINOR] "Điều chỉnh sau S0" lỗi thời
- `plan:161,263` nói "sau S0", nhưng S0 (`DNSE-MEASURE-0120`) đã done và probe không đo được header (`docs/evidence/dnse-measure-0120/PROBE_REPORT.md:18`). Sửa thành "S0 probe không đo được X-RateLimit; cần đo ở ..." để không ai chờ S0 lần nữa.
- Owner: planner · Stage: 1 dòng plan.

### m13 [MINOR] Plan thiếu DoD/đóng phiên
- Không có block DoD (merge `--ff-only`, ledger, handoff, claim `done`, deploy verify `CHƯA CHẠY`) như các slice trước. Thêm để B7/B8 có cổng đóng nhất quán.
- Owner: planner · Stage: plan.

## Trả lời 8 trọng tâm (brief)

1. **Rà lessons:** plan không vi phạm nội dung lesson nào; checklist đúng nội dung file thật (bảng). Thiếu khai L-M05/L-M07/L-T01 → m8.
2. **Head-of-line / latency / db chung:** acquire False ở daily/intraday/price-board/realtime-price chỉ skip hoặc trả None; fallback dữ liệu cũ tồn tại (materializer `vnbroker_materializer.py:245-257` fallback DailyPrice; prefetch cache TTL 5 phút `realtime_prefetch.py:626`) → không mất dữ liệu. Riêng tape partial im lặng = mất dữ liệu tiềm ẩn → O2. Latency hot path không có AC → m4. db1 chung + eviction → m5.
3. **Priority reserve:** caller không truyền được priority (hardcode) → O7. Hiện 5 entrypoint không có backfill đội lốt realtime (tape = backfill đúng), nhưng classification không kiểm chứng được và warm/catch-up chiếm reserve. Sub-bucket DNSE có trades/ohlc/meta riêng (`plan:72-78`), ohlc/meta chưa có traffic S1 → m9.
4. **Redis-down local cap:** 20% của burst/rpm per bucket, **PER WORKER** (`plan:133-135`) → N worker = N×20%, vượt trần khi N>5 → O6. Cần ghi nhận và phương án.
5. **SOC seed:** có validate + idempotent + verify (`plan:158-163`); lỗ hổng ghi đè operator/mất field → m1; rollback chưa chốt → m2.
6. **Test VPS §12.3:** chưa đủ → m3 (image, worktree, baseline sha+tên test, teardown, db15).
7. **Rollback flag:** acquire trả True trước mọi Redis/log (`plan:59`) → no-op đúng; test #7 (`plan:220`) assert không chạm Redis. Cần chốt env đọc per-call và ghi rõ seed config còn lại là vô hại khi flag off. Không thấy log noise trong thiết kế.
8. **AC post-deploy:** chưa có AC nào → thêm verify `core:1:budget:*` thật + priority thật, ghi `CHƯA CHẠY` tới khi chạy staging (m3).

## CHƯA ĐO / không kiểm chứng được trong phiên

- Không chạy test/build: audit plan, chưa có code mới (L-G02).
- `fetch_multiple` internals: package vnbroker không có trong worktree → O1 nêu câu hỏi phải chứng minh, không phải kết luận đã đo.
- `maxmemory-policy` của Redis staging: CHƯA ĐO.
- Version redis thật trên môi trường chạy: requirements pin `>=6.1,<7.0` (`requirements.txt:9`) mâu thuẫn `plan:26` ("8.1.0") → CHƯA KIỂM.
- Không đọc verdict của ghế auditor còn lại trước khi chốt.