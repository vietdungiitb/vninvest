# B8 RE-AUDIT VERDICT VÒNG 2 - PROVIDER-BUDGET-0120 (subq-go)

Rule provider/slot (Owner 16/12): độc lập tính theo **model+provider slot**, không theo family. Slot của tôi `opencode-go/subq-savant-1.4-free#max`; auditor còn lại `opencode/subq-savant-1.4-free#max`; planner `opencode-go/beam-contributor#max`; coder `opencode-go/iceman-contributor-free` (highest-variant: none-available); coordinator `opencode-go/muse-ember-1.1-free`. Tôi không phải planner/coder của slice.

- Gốc audit mới: `023a6c4e3` (evidence commit; code cuối `c5253a400`) - HEAD worktree lúc audit ĐÚNG `023a6c4e3`, không lệch.
- Đã đọc B8 vòng 1: của tôi `B8-subq-go.md` (972e3f619) và slot kia `B8-subq.md` (530d28b8d). KHÔNG đọc verdict B8 vòng 2 của slot kia trước khi chốt.
- Fix commits: `65c5dda62` (F1-F3 + minors) · `f65f81267` (db guard) · `ac56880ce` · `c5253a400` (harness test fixes) · `023a6c4e3` (gates.md B8-fix).
- Ngày 2026-12-18. Chỉ đọc + tự chạy test trên VPS; không sửa source/test/plan/gates.

## VERDICT: AGREE + RESERVATION

**0 blocker · 0 major · F1-F3 ĐÓNG (tự kiểm bằng chạy thật) · minors còn mở liệt kê §3 với owner/stage.**

Tôi tự chạy lại trên VPS tại `023a6c4e3`: targeted suite **37/37 OK** (2.119s, khớp gates.md 37 OK 2.136s @ c5253a400); seed command **chạy thật đủ 4 kịch bản**; test M1 **ĐỎ thật trên bản Lua set-on-create** (probe runtime, không sửa repo) và xanh trên code mới. Các minor còn lại không đụng correctness cốt lõi.

## 1. Bảng đóng/mở F1-F3 + minor

| # | Nội dung B8 r1 | Trạng thái | Bằng chứng tự kiểm |
|---|---|---|---|
| F1 | Seed `--force` crash (`updated_by`, `ServiceRegistry`), test rỗng | **ĐÓNG** | Code: `seed_provider_budget.py:58` import `ServiceDefinition`, `:100-102` dùng ServiceDefinition, `:108` `applied_by='seed_provider_budget'`; grep `updated_by`/`ServiceRegistry` = 0. Chạy thật VPS trên DB migrate: `--dry-run` → ROWS 4→4; `--force` → `APPLIED` 4→5; `--force` lần 2 → `NOOP` 5→5; `--dry-run --force` → `Both --dry-run and --force given; --dry-run wins, no write.` 5→5. Test TestCase mới phủ dry-run/force/idempotent/operator-clobber/dry-run-wins |
| F2 | Test M1 không phân biệt code cũ/mới | **ĐÓNG** | Test mới (test:317-347): TTL=1s, drain burst, sleep 0.7+0.7 với call xen kẽ (tổng > TTL). Probe runtime: thay `_LUA_BUDGET` bằng bản "set-on-create" đúng nghĩa (EXPIRE sau HSET chỉ khi key mới tạo) trong container copy → `FAIL: AssertionError: 5 not less than 5 : bucket was reset to full capacity (M1 regression)`. Trên code thật: 37/37 OK |
| F3 | Test retry xanh vì TypeError | **ĐÓNG** | Test mới gọi keyword `run(symbol='VNM', trade_date='2026-01-02')`, mock `retry(side_effect=Retry())`, assert `Retry` raised + `countdown=300` + `max_retries=3` + không retry khi lỗi khác; thêm test user-backfill retry. 37/37 OK |
| f4 | Thiếu test wiring intraday/price-board | **ĐÓNG** | `test_ac5_intraday_frame_denied_skips_http` + `test_ac5_price_board_denied_skips_http`: deny ⇒ `_load_quote_class` không gọi (không HTTP) |
| f5 | User backfill không retry ProviderBudgetExhausted | **ĐÓNG** | `data_ingest/tasks.py:2891-2902` catch + `self.retry(exc=..., countdown=300*2^n, max_retries=3)`; có test |
| f6 | Test yếu (realtime deny; AC2/AC4 unit mock) | **MỞ MỘT PHẦN** | `test_ac5_realtime_price_denied_returns_none` (test:428-436) vẫn không assert history không gọi; AC2 unit (test:73-89) vẫn test local cap; AC4 unit (test:119-144) vẫn mock eval |
| f7 | `attempted` không tăng → log luôn 0 | **MỞ** | `vnbroker_adapter.py:804,898` không đổi trong fix |
| f8 | Dead code S1 | **ĐÓNG** | `DEFAULT_DAY_QUOTA`, `_local_remaining`, `report_quota_exhausted` đã xoá khỏi `provider_budget.py` |
| f9 | `--dry-run --force` cùng lúc vẫn ghi | **ĐÓNG** | `seed_provider_budget.py:61-66,93` dry-run thắng + cảnh báo; có test |
| f10 | `socket_timeout=2` hot path | **MỞ (chấp nhận)** | `provider_budget.py:181-182` vẫn 2s, chỉ thêm comment; chưa test Redis-hang |
| f11 | Guard cho phép db14 | **ĐÓNG** | `test_provider_budget.py:19-22` chỉ chấp nhận db15 |
| f12 | `dnse:ohlc`/`meta` chưa traffic; tổng sub > top | **MỞ (plan-level)** | Config không đổi; chưa enforce aggregate |

Các minor B8 r1 của slot kia tôi tự kiểm lại: seed (B8-O1) ĐÓNG; gates overclaim AC5 (B8-O2) ĐÓNG; M1 (O3) ĐÓNG; R4 (O4) ĐÓNG; dry-run+force (O10) ĐÓNG; db14 (đã có ở tôi). Còn MỞ: probe bị budget ảnh hưởng health (O5), priority hardcode (O6), post-deploy verify CHƯA CHẠY (O7), schema SOC tests (O11), `window_seconds` docs (O12), full suite chưa rerun sạch (O9), RED gốc chỉ ImportError (O8).

## 2. Số liệu tự đo vs gates.md

| Hạng mục | gates.md | Tôi tự đo | Khớp? |
|---|---|---|---|
| Targeted suite | `Ran 37 tests in 2.136s` OK @ c5253a400 (gates.md:79) | `Ran 37 tests in 2.119s` OK @ **023a6c4e3** (container :cutover, DB tạm, redis db15) | ✅ |
| Seed `--dry-run` | test mới | chạy thật: không ghi (4→4) | ✅ |
| Seed `--force` | test mới | chạy thật: `APPLIED`, ghi (4→5) | ✅ |
| Seed idempotent | test mới | chạy thật: `NOOP` (5→5) | ✅ |
| Seed `--dry-run --force` | test mới | chạy thật: cảnh báo dry-run thắng, không ghi (5→5) | ✅ |
| M1 test RED trên code cũ | không có log trong gates | Probe runtime trong container: FAIL đúng assertion M1 | ✅ (tôi tự chứng minh) |
| normalize-eol | OK (gates.md:65) | `normalize-eol — OK (0 file thay doi)` | ✅ |
| Scope diff vs claim | 17 file (r1) | `origin/dev...023a6c4e3`: 20 file, tất cả nằm trong claim globs (`market_data/**`, `data_ingest/tasks.py`, `service_ops/domain_configs/**`, `docs/...`) | ✅ |
| Full 3-app suite sau fix | KHÔNG rerun (gates.md:73) | CHƯA CHẠY | ✅ trung thực |
| AC10 latency | CHƯA CHẠY (gates.md:72) | CHƯA CHẠY | ✅ trung thực |

## 3. Reservation còn lại (non-blocking) - owner/stage

| # | Reservation | Owner / stage |
|---|---|---|
| 1 | `socket_timeout=2` hot path, pool chưa cap, chưa test Redis-hang (`provider_budget.py:181-186`) | coder / B6-B7 (hoặc chấp nhận có văn bản) |
| 2 | `attempted` log luôn 0 (`vnbroker_adapter.py:804,898`) - cosmetic | coder / B6 |
| 3 | `probe_provider` dùng chung `_fetch_realtime_price_with_quote_class`; budget deny ⇒ `record_provider_failure('Provider trả về rỗng.')` có thể mở circuit oan (`vnbroker_provider_health.py:350,368-369`) | coder / S2 |
| 4 | Priority vẫn hardcode theo entrypoint, chưa caller-controlled (`vnbroker_adapter.py:326,331,823,988,633`) - bảng plan §6 chưa nối | planner/coder |
| 5 | Post-deploy verify Redis key thật `core:1:budget:*` + sub-bucket/priority CHƯA CHẠY (plan §4 bước 6) | coordinator / B9 |
| 6 | Thiếu test schema SOC round-trip/validate/backward-compat trong `service_ops/tests/**` | coder |
| 7 | `report_quota_exhausted` bị xoá trong khi plan §2.6 vẫn yêu cầu "S1 expose helper + test" → plan drift | planner |
| 8 | Plan còn `max(120, 2*window_seconds)` chưa định nghĩa; code dùng `RATE_WINDOW_SECONDS=60` | planner |
| 9 | Full 3-app regression chưa rerun sạch sau fix | coordinator / B9 |
| 10 | RED gốc vẫn chỉ ImportError; RED assertion-level cho seed/R4 chưa có log (M1 tôi đã tự chứng minh) | coder / B9 |
| 11 | `dnse:ohlc`/`dnse:meta` chưa có traffic S1; tổng sub-bucket 532 > top-level 500 chưa enforce aggregate | planner / S4-S10 |

## 4. Findings mới do fix tạo ra

- **New-1 [MINOR] BOM thêm vào đầu `seed_provider_budget.py`** (diff `-"""` → `+﻿"""`). Python 3 xử lý được, không lỗi runtime; chỉ là nhiễu. Owner coder, stage B6.
- Không phát hiện lỗi hành vi mới nào khác: seed giờ dùng ServiceDefinition/applied_by, dry-run thắng force, user-backfill retry, db guard chỉ db15; `provider_budget.py` chỉ bị xoá dead code + comment.

## 5. CHƯA CHẠY / không kiểm chứng
- Full 3-app regression sau fix (chưa rerun; targeted 37 + market_data full ở gốc trước đó).
- Post-deploy verify key Redis thật + sub-bucket/priority; AC10 latency; số HTTP thật trong SDK.
- Không đọc verdict B8 vòng 2 của slot kia trước khi chốt.

## 6. Bằng chứng phiên B8 r2
- HEAD `023a6c4e3f5099464e290402be47152789d8c2ae`; origin/dev `f53856b73`; branch origin = 023a6c4e3.
- VPS: worktree `/tmp/wt-b8r2-pb0120` @ 023a6c4e3 (đã remove), image `vninvest-core-api:cutover`, DB tạm `provider_budget_r2` (đã DROP WITH FORCE), redis db15.
- Lệnh targeted: `manage.py test market_data.tests.test_provider_budget --noinput -v 2` với `REDIS_URL=.../15 PROVIDER_BUDGET_ENABLED=true` → `Ran 37 tests ... OK`.
- Probe M1: file tạm `/tmp/probe_m1_oldlua.py` (đã xoá) patch `_LUA_BUDGET` runtime, chạy đúng test `test_m1_rate_ttl_not_reset_on_each_call` → FAIL với bản cũ, PASS với bản thật.
- Seed: 4 lần chạy `manage.py seed_provider_budget ...` trên DB tạm đã migrate; đếm row `service_ops_serviceconfig` trước/sau.
- Dọn: worktree removed + pruned; DBs dropped; không còn container `pb0120`.