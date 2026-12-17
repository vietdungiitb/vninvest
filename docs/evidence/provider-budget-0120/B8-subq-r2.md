# B8 RE-AUDIT VERDICT (VÒNG 2) - PROVIDER-BUDGET-0120 (subq, seat 2)

**Rule provider/slot:** một slot dispatch = `provider/model`; gắn `#<variant>` không tạo slot mới. Độc lập auditor tính theo **model+provider slot** (AGENTS.md HARD RULE, owner override 2026-12-16) - cùng family ở 2 provider vẫn là 2 ghế. Ghế của tôi: `opencode/subq-savant-1.4-free#max`. Ghế còn lại: `opencode-go/subq-savant-1.4-free#max`. Coder: `opencode-go/iceman-contributor-free` (highest-variant: none-available). Coordinator: `opencode-go/muse-ember-1.1-free`.

- Gốc audit: `023a6c4e3` (HEAD worktree đúng commit này); code cuối `c5253a400`.
- Đã đọc B8 vòng 1: `B8-subq.md` (530d28b8d, của tôi) và `B8-subq-go.md` (972e3f619, ghế còn lại).
- Không có verdict B8 r2 nào trong `docs/evidence/provider-budget-0120/` khi tôi chốt; không đọc verdict r2 của ghế còn lại.
- Claim `PROVIDER-BUDGET-0120` in-progress · heartbeat exit 0 đầu phiên · Ngày 2026-12-18 · Chỉ đọc + ghi verdict, không sửa source/test/plan.

## Verdict: AGREE + reservation (R1-R5)

**0 blocker · 0 major · 5 minor/reservation.**

Mọi major vòng 1 đã đóng thật và tôi tự kiểm lại: seed command chạy đúng trên VPS với 5 test hành vi (dry-run/force/idempotent/dry-run thắng force/không đè key operator); test M1 **đỏ thật khi tôi mutation-revert** dòng `EXPIRE`; test retry assert `Retry` + `countdown=300`/`max_retries=3` với keyword-only call; wiring intraday/price-board deny có assert HTTP không chạy; user backfill retry đã thêm. Module `market_data.tests.test_provider_budget` = **37/37 OK** khi tôi tự chạy lại trên VPS tại `023a6c4e3`. Các reservation còn lại là minor vận hành/tài liệu, không chặn merge.

## Bảng đóng/mở

| Item vòng 1 | Trạng thái r2 | Bằng chứng tự kiểm |
|---|---|---|
| B8-O1 / F1 seed crash (`updated_by`, `ServiceRegistry`, test rỗng) | **ĐÓNG** | `seed_provider_budget.py:58,100` dùng `ServiceDefinition`; `:104-110` không `updated_by`, có `applied_by`; grep toàn backend `ServiceRegistry` = 0; `ServiceConfig.updated_by` = 0. 5 test `test_provider_budget.py:603-654` chạy `call_command` thật; VPS 37/37 OK |
| F2 / M1 test không khoá regression | **ĐÓNG** | Mutation test trên VPS: xoá dòng `EXPIRE KEYS[1]` (`provider_budget.py:104`) → `test_m1_rate_ttl_not_reset_on_each_call` **FAIL** `AssertionError: -1 not greater than 0`; `git checkout` restore, worktree sạch |
| F3 / R4 test retry xanh vì TypeError | **ĐÓNG** | `test_provider_budget.py:533-552` gọi keyword-only `task.run(symbol=..., trade_date=...)`, `assertRaises(Retry)`, `m_retry` kwargs `exc=ProviderBudgetExhausted`, `countdown=300`, `max_retries=3`; test âm tính `:554-569` (RuntimeError không retry) |
| f4 thiếu wiring intraday/price-board | **ĐÓNG** | `test_ac5_intraday_frame_denied_skips_http` `:494-507` + `test_ac5_price_board_denied_skips_http` `:509-521`, cả hai `m_load.assert_not_called()` |
| f5 user backfill không retry | **ĐÓNG** | `data_ingest/tasks.py:2891-2906` catch `ProviderBudgetExhausted` → `self.retry`; test `:571-600` assert `Retry` + countdown 300 |
| f8 dead code S1 | **ĐÓNG** | diff `provider_budget.py`: xoá `DEFAULT_DAY_QUOTA`, `_local_remaining`, `report_quota_exhausted` |
| f9 `--dry-run --force` vẫn ghi | **ĐÓNG** | `seed_provider_budget.py:61-66` dry-run thắng; test `:645-652` |
| f11 guard db14 | **ĐÓNG** | `test_provider_budget.py:17-23` chỉ chấp nhận db15 |
| f10 `socket_timeout=2` hot path | **MỞ MỘT PHẦN** | `provider_budget.py:179-187` vẫn 2s, chỉ thêm comment - R3 |
| f6 test yếu (AC2 local-cap, AC4 mock eval, realtime deny không assert HTTP) | **MỞ MỘT PHẦN** | không đổi trong r2 - R5 |
| f7 `attempted` counter / log `fallback_exhausted attempted=0` | **MỞ** | `vnbroker_adapter.py` không đổi trong r2 - R3 |
| f12 sub-bucket ohlc/meta chưa traffic; tổng 532 > 500 | **MỞ** | config không đổi - R4 |
| Priority caller-controlled (B8-O6 của tôi) | **MỞ** | `vnbroker_adapter.py:326,331,823,988` = normal, `:633` = realtime, không caller override - R3 |
| Post-deploy verify Redis key thật + priority thật ghi `CHƯA CHẠY` (B8-O7) | **MỞ** | `gates.md` vẫn không có mục này - R2 |
| Full 3-app suite rerun sạch (B8-O9) | **CHƯA CHẠY trong phiên tôi** | R1 |
## Bằng chứng VPS phiên này (tự chạy, 2026-12-18)

- Worktree tạm `/tmp/wt-b8r2-subq` @ `023a6c4e3`; image `vninvest-core-api:cutover` (f3f3bedc6b59); DB tạm `b8r2_subq_0120`; Redis `db15`; `PROVIDER_BUDGET_ENABLED=true`.
- **Module: `Ran 37 tests in 2.210s` - `OK` - exit 0** (gates.md ghi 2.136s @ c5253a400 - khớp).
- **Regression data_ingest (2 class bị ảnh hưởng bởi tasks.py):** `Ran 19 tests` - `FAILED (failures=2)` - đúng 2 tên pre-existing của baseline: `test_backfill_tasks.SystemBackfillTaskTests.test_skip_when_data_already_exists`, `test_backfill_integration.BackfillSystemIntegrationTest.test_system_backfill_idempotent`. Không có failure mới.
- **Mutation M1:** xoá dòng 104 `EXPIRE KEYS[1]` trong worktree tạm → `FAIL ... AssertionError: -1 not greater than 0`; restore `git checkout --`, `git status` sạch.
- **Seed `--dry-run`/`--force`/idempotent/`--dry-run --force`/không đè operator:** 5 test `:603-652` chạy `call_command` thật trên DB test VPS, pass trong lượt 37/37.
- **Dọn dẹp:** `b8r2_subq_0120` + `test_b8r2_subq_0120` DROP WITH (FORCE); `/tmp/wt-b8r2-subq` removed + pruned; không còn container one-off cutover. Ghi nhận (không chạm): worktree `/tmp/wt-pb0120-b8fix` của coder vẫn còn và 1 key mồ côi `core:1:budget:dnse:trades` ở db15 từ phiên khác - B9 nên dọn trước merge.

## Reservations (minor - không chặn merge)

### R1 [MINOR] Full 3-app suite chưa rerun trong phiên B8 r2
- Tôi chỉ chạy module `test_provider_budget` (37) + 2 class `data_ingest` bị ảnh hưởng (19). Diff từ b27470fe3 chỉ chạm seed command, provider_budget (xoá dead code), tasks.py (user backfill retry) và test file; baseline/full market_data đã được B8 vòng 1 xác nhận. Coordinator có thể chấp nhận, hoặc B9 chạy full trước merge nếu muốn chắc.

### R2 [MINOR] Post-deploy verify Redis key thật + priority thật vẫn chưa được ghi `CHƯA CHẠY`
- Plan `:199` yêu cầu verify `core:1:budget:*` + sub-bucket + priority thật. `gates.md` vẫn không có mục này. Phải nằm trong B9/ops trước khi tuyên bố đã bật.

### R3 [MINOR] Redis timeout, priority, counter log
- `provider_budget.py:181-186` vẫn `socket_timeout=2` (chỉ thêm comment) - Redis treo có thể block tới 2s/lần acquire.
- Priority vẫn hardcode (`vnbroker_adapter.py:326,331,823,988` normal; `:633` realtime), không có caller override như plan §6.
- `fallback_exhausted attempted=0` vì counter `attempted` đã bị bỏ - log gây nhiễu.

### R4 [MINOR] Seed sub-bucket & reserve semantics
- `dnse:ohlc`/`dnse:meta` chưa có traffic trong S1 (DNSE daily hard-disabled, price board VCI/KBS); tổng sub-bucket 120+400+12=532 > top-level 500, không có aggregate enforcement.
- Trades reserve 33% token (`floor(20*33/100)=6`) khác cách Q2 mô tả 40/120 (tỉ lệ rate) - số CHƯA ĐO nên giữ nhãn.

### R5 [MINOR] RED phase & một số test còn yếu
- RED vẫn chỉ là ImportError (gates.md đã ghi rõ, chấp nhận ở pha module mới).
- `test_ac4_config_change_reflects_rpm_with_reserve_zero` mock `eval` nên không đo config→rpm thật; `test_ac2_priority_reserve...` thực chất đo local cap.

## CHƯA ĐO / CHƯA CHẠY trong phiên

- AC10 p95 latency hot path: **CHƯA CHẠY** (`gates.md:72` ghi đúng L-G02).
- Full 3-app suite: **CHƯA CHẠY** (R1).
- Số HTTP thật trong SDK (`fetch_multiple`, VCI intraday): **CHƯA ĐO** (vnbroker không có source trong worktree).
- Không đọc verdict B8 r2 của ghế còn lại trước khi chốt.

## Kết luận cổng

0 blocker + 0 major ⇒ đạt cổng B8. Không cần waiver/dừng slice. R1-R5 theo dõi ở B9; R2 (post-deploy verify) phải được ghi `CHƯA CHẠY`/thực hiện trước khi tuyên bố rollout hoàn tất.