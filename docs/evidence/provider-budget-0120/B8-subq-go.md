# B8 RE-AUDIT VERDICT - PROVIDER-BUDGET-0120 (subq-go)

Rule provider/slot (Owner 16/12): độc lập tính theo **model+provider slot**, không theo family. Slot của tôi `opencode-go/subq-savant-1.4-free#max`; auditor còn lại `opencode/subq-savant-1.4-free#max`; planner `opencode-go/beam-contributor#max`; coder `opencode-go/iceman-contributor-free` (highest-variant: none-available); coordinator `opencode-go/muse-ember-1.1-free`. Tôi không phải planner/coder của slice.

- Gốc audit: `b27470fe3` - HEAD worktree lúc audit ĐÚNG `b27470fe3`, không lệch.
- Coder commits: `8837f890d` RED · `b998b21e7` impl · `d7d6905ea`/`f9d8c18e0`/`f345a5172` test fixes · `b27470fe3` evidence.
- Đã đọc B3 r1-r3 của 2 slot + B4-consensus + gates.md. KHÔNG đọc verdict B8 của slot kia trước khi chốt.
- Ngày 2026-12-18. Chỉ đọc + tự chạy test trên VPS; không sửa source/test/plan/gates.

## VERDICT: NEED_REVISION

**0 blocker · 3 major (F1-F3) · 9 minor (f4-f12).**

Code lõi đúng: Lua gộp rate+day atomic, M1 implement đúng (EXPIRE rate mỗi call, day set-on-create), wiring đủ 8 entrypoint, tape raise `ProviderBudgetExhausted` và adapter re-raise, system backfill retry. 29/29 targeted test PASS khi tôi tự chạy lại trên VPS. Nhưng: (F1) seed command `--force` **crash thật** (TypeError) nên AC4 seed idempotent không đạt và deploy order không chạy được; (F2) test M1 - điều kiện waiver B4 bắt buộc - **không khoá được regression**; (F3) test task retry **xanh vì TypeError**, không chạm nhánh retry.

## 1. Số liệu tự đo vs gates.md

| Hạng mục | gates.md | Tôi tự đo (2026-12-18, VPS) | Khớp? |
|---|---|---|---|
| Targeted `test_provider_budget` | `Ran 29 tests in 0.648s` OK @ f9d8c18e0 (gates.md:33) | `Ran 29 tests in 0.671s` OK @ **b27470fe3** (container :cutover, DB tạm, redis db15) | ✅ |
| 2 class từng fail do env-pollution, không ép env | `Ran 19 tests ... OK` (gates.md:59) | `Ran 19 tests in 0.456s` OK | ✅ |
| Baseline ref | `origin/dev = f53856b73` (gates.md:7) | `git rev-parse origin/dev` = `f53856b73` | ✅ |
| Baseline 3-app | `Ran 1059`, `FAILED (failures=36, errors=15)` (gates.md:41) | `/tmp/pb0120_baseline.txt`: `Ran 1059 tests in 968.111s` / `FAILED (failures=36, errors=15)` | ✅ (đọc evidence file còn trên VPS) |
| Feat 3-app | `Ran 1088`, `FAILED (failures=42, errors=15)` (gates.md:45) | `/tmp/pb0120_regression.txt`: `Ran 1088 tests in 969.795s` / `FAILED (failures=42, errors=15)` | ✅ |
| 6 new failures | 6 tên cụ thể (gates.md:50-55) | `comm -13` baseline vs feat names = **đúng 6 tên đó**; cả 6 pass khi không ép env | ✅ |
| Full `market_data` không ép env (việc coder chưa rerun) | CHƯA CHẠY | `Ran 475 tests in 924.261s` / `FAILED (failures=14, errors=10)`; **24/24 tên đều có trong baseline**, 6 tên env-pollution **không xuất hiện** | ✅ xác nhận không còn env-pollution |
| `service_ops` schema SOC (3 file liên quan) | không có trong gates | `Ran 51 tests in 1.315s` OK | ✅ |
| Redis server / eviction (plan m5) | CHƯA ĐO | `redis-server v=7.4.12`; `maxmemory-policy=noeviction`; db15 trống | ✅ (đo được, an toàn) |
| Seed command `--force` | AC4 "idempotent" (plan:38) | **`TypeError: ServiceConfig() got unexpected keyword arguments: 'updated_by'`** | ❌ F1 |
| Test M1 (waiver B4) | "kèm test" (B4-consensus:20) | Test không phân biệt được code cũ/mới | ❌ F2 |
| Test R4 task retry | "fix mock target" (f9d8c18e0) | `EXC: TypeError backfill_intraday_tick_system() takes 1 positional argument but 3 were given` | ❌ F3 |
| AC5 wiring intraday/price-board | gates.md:34 báo có | Test file: **0 test** cho 2 entrypoint này | ❌ f4 |
| AC10 latency | CHƯA CHẠY (gates.md:72) | CHƯA CHẠY | ✅ trung thực (L-G02) |

## 2. Findings

### F1 [MAJOR] Seed command write path hỏng - AC4 seed idempotent không đạt
- `seed_provider_budget.py:102-108`: `ServiceConfig.objects.create(..., updated_by=None, ...)`. Model `ServiceConfig` (service_ops/models.py:59-98) **không có** field `updated_by` (chỉ `applied_by`). Bảng DB thật `service_ops_serviceconfig` cũng không có cột này.
- Bằng chứng chạy thật trên VPS với DB tạm đã migrate: `manage.py seed_provider_budget --force` → `TypeError: ServiceConfig() got unexpected keyword arguments: 'updated_by'`. `--dry-run` thì chạy đúng.
- Latent: `seed_provider_budget.py:97-98` import `ServiceRegistry` - model này **không tồn tại** trong src (chỉ tham chiếu ở chính file này; đúng là `ServiceDefinition`/`get_registered_service`). Nhánh chỉ chết khi current config đã có (sau migrate luôn có), nhưng vẫn là code sai.
- `applied_by='seed_provider_budget'` (plan §4 yêu cầu) không được set.
- Test tương ứng `test_provider_budget.py:519-522` chỉ assert module/Command tồn tại - không chạy `--dry-run`/`--force`/idempotent ⇒ không bắt được lỗi (L-V04).
- Hệ quả: AC4 (plan:38) chưa đạt; deploy order plan §4 bước 3 (`--force`) không thực hiện được.
- Fix: bỏ `updated_by`, set `applied_by`, dùng `get_registered_service`; thêm test TransactionTestCase gọi command thật (dry-run không ghi; force ghi; chạy 2 lần payload ổn định).

### F2 [MAJOR] Test M1 (điều kiện waiver B4) không khoá được regression
- `test_provider_budget.py:318-347`: patch `RATE_TTL_SECONDS = 2` rồi acquire liên tục trong <1s; key **không bao giờ hết hạn** trong thời gian test ⇒ cả implementation cũ (EXPIRE set-on-create) lẫn mới đều pass mọi assert (`ttl>0`, `grants<5`). Test không phân biệt được 2 hành vi.
- B4-consensus:20 yêu cầu rõ: "acquire 2 lần cách nhau > TTL giả lập (inject TIME) → tokens không bị reset về capacity". Test hiện tại không inject TIME, không chờ > TTL.
- Code hiện tại **ĐÚNG** (tự đọc): `provider_budget.py:104-105` `EXPIRE KEYS[1]` mỗi call; day key set-on-create `:123`. Nhưng không có test bảo vệ.
- Fix: test với TTL=1s + sleep > 1s giữa các acquire (chấp nhận chậm ~2s) hoặc fake TIME; assert tokens không quay về capacity. Hoặc coordinator waiver lại bằng văn bản.

### F3 [MAJOR] Test R4 task retry xanh vì TypeError
- `test_provider_budget.py:494-516` gọi `task.run('VNM', '2026-01-02')` nhưng task là keyword-only: `def backfill_intraday_tick_system(self, *, symbol, trade_date, force=False)` (data_ingest/tasks.py:2666).
- Bằng chứng chạy thật (container, django.setup): `EXC: TypeError backfill_intraday_tick_system() takes 1 positional argument but 3 were given`.
- Test chỉ `assertRaises(Exception)` + `not isinstance(dict)` ⇒ TypeError thoả mãn; nhánh retry `ProviderBudgetExhausted` (tasks.py:2765-2773) **không được test**.
- Fix: gọi keyword `task.run(symbol='VNM', trade_date='2026-01-02')`; assert `Retry` được raise (hoặc `task.retry` được mock gọi) và không purge/enrichment.

### Minor (không chặn)
- **f4** Thiếu test wiring `_fetch_intraday_frame` và `fetch_price_board_snapshots_batch` (plan §7 #9/#10) trong khi gates.md:34 báo AC5 có "intraday/price-board" - grep test file 0 hit. Code wiring đúng khi đọc.
- **f5** `backfill_intraday_tick_user` (tasks.py:2891-2895) không bắt `ProviderBudgetExhausted` ⇒ task fail không retry (chỉ system backfill có retry tasks.py:2765-2773).
- **f6** Test yếu: `test_ac5_realtime_price_denied_returns_none` (test:428-436) không assert HTTP không được gọi; `test_ac2_priority_reserve...` (test:73-89) thực chất test local cap chứ không test reserve; `test_ac4_config_change...` (test:119-144) mock `eval` nên không test config→rpm.
- **f7** `attempted` không còn tăng (vnbroker_adapter.py:804,898) ⇒ log `fallback_exhausted attempted=0` sai.
- **f8** Dead code S1: `DEFAULT_DAY_QUOTA` (provider_budget.py:27), `_local_remaining` (:339), `report_quota_exhausted` (:415 - hook S2, chưa caller/test).
- **f9** `--dry-run --force` cùng lúc vẫn ghi (seed_provider_budget.py:61,89).
- **f10** `socket_timeout=2` trên hot path + pool không cap (provider_budget.py:181-186); Redis treo có thể block 2s/lần gọi.
- **f11** Guard atomic cho phép db14 ngoài plan db15 (test_provider_budget.py:20-22).
- **f12** `dnse:ohlc`/`dnse:meta` chưa có traffic trong S1; tổng sub-bucket 120+400+12=532 > top-level 500 (config, chưa enforce aggregate).

## 3. Điểm đúng cần giữ
1. Lua 1 script gộp rate + day quota (2 KEYS), `TIME` server, chỉ INCR khi GRANT, day TTL set-on-create, rate EXPIRE mỗi call (M1 waiver) - `provider_budget.py:56-107`.
2. Reserve `floor(burst*pct/100)`, sub-bucket mapping + fallback field-level, local cap 20% thread-safe, kill-switch + TESTING override hẹp, config cache 45s, singleton + timeout + reset.
3. Wiring đủ 8 entrypoint đúng provider/domain/priority; price-board acquire theo symbol và fetch subset; tape raise `ProviderBudgetExhausted` + fallback path; adapter re-raise (:1539-1546) và system task retry.
4. Test atomic Redis thật: AC1 reserve-adjusted (6-7), control realtime (10), AC2 reserve, AC9 quota/TTL/không trừ khi deny.
5. Baseline được khoá đúng sha; 6 env-pollution được tôi tái xác nhận là hết khi không ép env; full market_data 24 fail đều pre-existing.
6. AC10 ghi CHƯA CHẠY trung thực; Redis staging đo được 7.4.12 + noeviction.
7. Dọn môi trường: DB `provider_budget_0120` của coder đã drop, không còn container pb0120; tôi đã dọn worktree/DB/container của mình.

## 4. Status từng AC
AC1 PASS · AC2 PASS · AC3 PASS · AC4 **PARTIAL** (config path OK, seed F1) · AC5 **PARTIAL** (thiếu test 2 entrypoint) · AC6 PASS · AC7 PASS (baseline verified) · AC8 PASS · AC9 PASS · AC10 CHƯA CHẠY (trung thực).

## 5. CHƯA ĐO / không kiểm chứng
- AC10 latency hot path (CHƯA CHẠY - cần cửa sổ tải thật).
- Số HTTP thật bên trong SDK (`fetch_multiple`, VCI intraday) - vnbroker không có source trong worktree.
- Không đọc verdict B8 của slot kia trước khi chốt.

## 6. Bằng chứng phiên B8
- HEAD `b27470fe3e7070561a7f9040c8b0483a8d1e0a42`; origin/dev `f53856b73`.
- VPS: worktree `/tmp/wt-b8-pb0120` @ b27470fe3 (đã remove), image `vninvest-core-api:cutover`, DB tạm `provider_budget_b8`/`b8b` (đã DROP WITH FORCE), redis db15 (dnse-none; đã flush bởi test).
- Log VPS: `/tmp/pb0120_b8_marketdata.txt` (full market_data, không env), `/tmp/pb0120_b8_serviceops.txt` (51 OK), `/tmp/pb0120_baseline.txt`, `/tmp/pb0120_regression.txt`, `/tmp/pb0120_baseline_names.txt`, `/tmp/pb0120_feat_names.txt`, `/tmp/pb0120_red.txt`.
- Lệnh targeted: `manage.py test market_data.tests.test_provider_budget -v 2 --noinput` với `REDIS_URL=.../15 PROVIDER_BUDGET_ENABLED=true`.
- Seed probe: `manage.py seed_provider_budget --dry-run` (OK) và `--force` (TypeError updated_by) trên DB tạm đã migrate.