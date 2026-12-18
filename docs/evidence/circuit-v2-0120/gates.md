# Gates / Evidence — CIRCUIT-V2-0120 (S2 Circuit Breaker v2 Redis, DNSE-primary)

- Date: 2026-12-18
- Code commit: `5e6a1db61` (source + tests, branch `feat/circuit-v2-0120`; không push/merge)
- Branch / worktree: `feat/circuit-v2-0120` / `D:\Mujoco Projects\wt\circuit-v2-0120` (base HEAD `b53ebb913`)
- Plan: `docs/PLAN_CIRCUIT_V2_0120.md` @ `9089cc178` (rev B3 vòng 3)
- B4 consensus: `docs/evidence/circuit-v2-0120/B4-consensus.md` @ `b53ebb913` (waiver có điều kiện, 6 ràng buộc)
- B3 final: `B3-subq-final.md` @ `9a405aa21` (NEED_REVISION, 1 blocker + M1-M6) · `B3-iceman-final.md` @ `919f5d25c` (NEED_REVISION, 0 blocker + F1-F3 + minor)
- Identity: coordinator `opencode-go/muse-ember-1.1-free` · planner `opencode-go/beam-contributor#max` · coder cũ `opencode-go/iceman-contributor-free` (fail infra) · coder thay thế `opencode-go/subq-savant-1.4-free#max` · B8 auditors dự kiến `opencode/subq-savant-1.4-free#max` + `opencode/iceman-free`
- Claim: `CIRCUIT-V2-0120` in-progress (heartbeat đầu phiên OK). Không push/merge theo brief.

## VPS test env (runbook §12.3)

- Image: `vninvest-core-api:cutover` (tag có sẵn trên VPS, dùng-một-lần `--rm`)
- DB tạm: `circuit_v2_0120` + Django test DB `test_circuit_v2_0120` trên `vninvest-core-db`
- Redis: `vninvest-core-redis:6379/15` (FLUSHDB trong setUp/tearDown của test v2)
- Worktree VPS: `/tmp/wt-cv20120` (copy từ local bằng tar vì brief cấm push) · baseline `/tmp/wt-cv20120-head` (git archive HEAD)
- Env: `DJANGO_DEBUG=1`, `DJANGO_ALLOWED_HOSTS=localhost`, `CORE_DATABASE_URL` (password đọc từ `compose.staging.env`, không in ra)
- Regression suite cũ chạy **mặc định legacy** (không ép env); `test_circuit_v2` chạy với `PROVIDER_CIRCUIT_V2_ENABLED=true` (AC8).
- Lệnh tái hiện (chạy trên VPS):
```bash
PW=$(grep -E '^CORE_DB_PASSWORD=' /opt/vninvest/compose.staging.env | cut -d= -f2-)
docker run --rm --network vninvest-staging_vninvest_network \
  -v /tmp/wt-cv20120:/app \
  -e CORE_DATABASE_URL="postgresql://vninvest:${PW}@vninvest-core-db:5432/circuit_v2_0120" \
  -e REDIS_URL="redis://vninvest-core-redis:6379/15" \
  -e PROVIDER_CIRCUIT_V2_ENABLED=true -e DJANGO_DEBUG=1 -e DJANGO_ALLOWED_HOSTS=localhost \
  --entrypoint python vninvest-core-api:cutover \
  manage.py test market_data.tests.test_circuit_v2 -v 2
```

## Đánh giá partial state của coder trước (hypothesis -> verified)

Giữ hướng thiết kế (key scheme, Lua record/acquire, legacy wrapper, console aggregate, DB mirror). Đã SỬA các lỗi thật:

| # | Partial state | Đánh giá | Xử lý |
|---|---|---|---|
| P1 | `tasks.py`: gate nằm TRONG docstring của `backfill_intraday_tick_user` (không chạy, dùng `symbol_upper` trước khi định nghĩa); thiếu gate system backfill | SAI | Đưa gate thật vào thân cả 2 task, trước adapter, có `finally` release |
| P2 | Domain seed ghi counters DB vào state key (nhân bản khi rebuild) | SAI (M1) | Counters domain = 0; counters DB chỉ vào aggregate |
| P3 | Aggregate seed từ DB dù domain keys còn -> mất increment chưa flush | SAI (constraint 2) | Lua rebuild aggregate từ domain counters khi agg miss (công thức trong code comment) |
| P4 | Lua rebuild so sánh `tonumber('') > nil` -> Lua error -> rơi fallback legacy | SAI | Khởi tạo timestamp '0' + numeric compare |
| P5 | `acquire_probe` không idempotent trong cùng context (task gate -> adapter gate sẽ skip ở HALF_OPEN) | SAI (constraint 1) | Token context hiện tại khớp probe key -> `already_owner`, giữ token |
| P6 | Skip path sau acquire (budget/credential/disabled) không release probe | SAI | `finally: release_probe` tại mọi entrypoint |
| P7 | Tape history: empty raw_records không record; exception nuốt không record failure; docstring/comment mojibake | SAI (constraint 4) | Record empty/failure đúng 1 lần (v2), khôi phục docstring gốc |
| P8 | Backfill/price_board/company/financials: record thiếu `probe_owned`/domain/error_class ở một số nhánh | SAI | Thống nhất `record_provider_*` với domain + probe_owned; partial-error -> failure |
| P9 | `record_provider_outcome` legacy empty no-op trong khi site cũ đôi khi record failure | SAI (AC9) | Helper `_record_empty`: v2 = empty; legacy = giữ đúng hành vi từng site |
| P10 | Test mới chỉ 250 dòng, nhiều test yếu (aggregate rebuild không kiểm giá trị, auth dùng assertIn, thiếu wiring) | YẾU | Viết lại 44 test assertion-level, RED kiểm trên HEAD |
| P11 | Test cũ bị nới lỏng vô nghĩa (`assertIn(state, [OPEN, HALF_OPEN, CLOSED])`) | SAI | Khôi phục assertion có nghĩa |
| P12 | File rác `_tmp_*` | RÁC | Đã xóa 6 file |

## RED -> GREEN (VPS, runbook §12.3)

RED chứng minh trên code cũ HEAD `b53ebb913` (copy `git archive HEAD`, chèn nguyên test mới):
- Lệnh: `manage.py test market_data.tests.test_circuit_v2` + `PROVIDER_CIRCUIT_V2_ENABLED=true`
- Kết quả: `Ran 1 test` -> `FAILED (errors=1)` -> **exit 1**
- Lỗi: `ImportError` (`acquire_probe`/`record_provider_outcome`... chưa tồn tại ở HEAD) — RED hợp lệ ở pha module-chưa-tồn-tại (cùng mẫu S1 `provider-budget-0120`). Log VPS: `/tmp/cv2_red_head.log`.

GREEN (code hiện tại, `PROVIDER_CIRCUIT_V2_ENABLED=true`):
- `manage.py test market_data.tests.test_circuit_v2 -v 2` -> **`Ran 44 tests` · `OK` · exit 0** (log `/tmp/cv2_final_v2.log`)

## Regression matrix (AC8) — legacy mặc định

Labels: `market_data.tests.test_vnbroker_provider_health test_vnbroker_adapter_circuit_fallback test_vnbroker_daily_history_guard test_vnbroker_intraday_dnse_rt test_provider_metrics test_provider_budget test_vnbroker_batch_symbol_filter test_vnbroker_benchmark test_auction_isolation service_ops.tests.test_vnbroker_console service_ops.tests.test_soc_tasks data_ingest.tests.test_tasks test_backfill_tasks test_backfill_partial_tick_unlock test_backfill_integration market_serving.tests.test_realtime_prefetch test_cvd_be_s3_and_dnse_units`

| Run | Revision | Kết quả | Exit |
|---|---|---|---|
| Baseline | HEAD `b53ebb913` | `Ran 179 tests` · `FAILED (failures=6)` | 1 |
| Feat | worktree (claim) | `Ran 235 tests` · `FAILED (failures=8)` | 1 |

- 6 failure baseline (pre-existing, y hệt): 4x `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests` + `test_backfill_tasks.SystemBackfillTaskTests.test_skip_when_data_already_exists` + `test_backfill_integration.BackfillSystemIntegrationTest.test_system_backfill_idempotent`.
- 2 failure tăng thêm do mở rộng labels: `service_ops.tests.test_soc_tasks...test_scrape_cell_task_claims_fetches_and_marks_done`, `market_serving.tests.test_cvd_be_s3_and_dnse_units...test_whale_feed_live_price_fallback_when_daily_price_missing` — **verify lại trên HEAD: cũng FAIL y hệt** (log `/tmp/cv2_extra_head.log`), không do slice.
- Kết luận: **0 regression mới** so baseline.
- Env tách đúng AC8: suite cũ chạy legacy mặc định; chỉ `test_circuit_v2` ép `PROVIDER_CIRCUIT_V2_ENABLED=true`.

## Auxiliary gates

| Gate | Kết quả | Exit |
|---|---|---|
| `manage.py check` (VPS, cutover) | `System check identified no issues (0 silenced).` | 0 |
| `manage.py makemigrations --check --dry-run` (VPS) | `No changes detected` (không đổi schema) | 0 |
| `node scripts/normalize-eol.mjs` | `OK (10 file thay doi, tat ca khop dang blob goc)` | 0 |
| `python -m py_compile` (3 source + test files đã sửa) | không lỗi | 0 |

## 6 ràng buộc B4 — đóng bằng test

| # | Ràng buộc | Test (file:line) | Implementation |
|---|---|---|---|
| 1 | Probe ownership mọi entrypoint; acquire trước filter; HALF_OPEN 1 owner; empty owner đóng mạch | `market_data/tests/test_circuit_v2.py:164` (read-only filter), `:172` (2 thread 1 owner), `:228` (non-owner no state change), `:238` (empty no failure), `:273` (nested acquire idempotent), `:461,:492,:529,:548,:567,:595` (wiring 1 record/entrypoint), `:586` (tape half_open skip), `:610,:620,:630` (task gates) | `vnbroker_provider_health.py` `acquire_probe`/`_LUA_ACQUIRE`; gate tại mọi entrypoint adapter/task; `_probe_token_var` contextvars |
| 2 | Aggregate rebuild khi agg miss mà domain keys còn | `test_circuit_v2.py:315` (A+5, B+7, xóa agg, record -> 13, không phải 1) | `_LUA_RECORD` nhánh `#KEYS > 3` + `_domain_state_keys` |
| 3 | Exactly-once HINCRBY mỗi outcome | `test_circuit_v2.py:327` (delta=1 cho success/failure/empty), `:461,:492,:529,:548,:567` (1 call site record/entrypoint) | `_LUA_RECORD` bump 1 lần/call; task không record; helper `record_outcome=False` tại realtime price/probe |
| 4 | Backfill/tape HALF_OPEN non-owner skip; probe_provider owner path; empty đóng mạch | `test_circuit_v2.py:586`, `:595` (probe empty -> closed, failed không tăng), `:610,:630` (task skip), `:620` (task owner -> adapter gọi) | task gate + tape gate; `probe_provider` acquire/record owner |
| 5 | Minors M1-M6; open_count/cooldown chỉ Redis | `:283` (M2 seed cooldown theo opened_at), `:307` (M1 counters chỉ aggregate), `:349` (M3 flush monotonic/high-water), `:264` (M4 TTL 180), `:441` (M5 console test trong claim), M6 ghi dưới | `_seed_args`, `_seed_cooldown_until`, `_db_flush` (`select_for_update` + `update_fields`), comment TTL worst case 166s |
| 6 | Contextvars + 2 thread 1 owner | `:192` (thread mới không thừa hưởng token), `:172` (2 thread chỉ 1 owner) | Comment contract tại `_probe_token_var`; acquire/record cùng logical context |

M5: `service_ops/tests/test_vnbroker_console.py` KHÔNG sửa (ngoài claim) — file hiện có vẫn PASS trong runs trên. Console v2 shape được test tại `test_circuit_v2.py:441`.
M6: claim note ghi cũ `SET NX EX 30`; plan §2.5 (`EX 180`) thắng. Không cập nhật CAS claim vì brief cấm push — coordinator cập nhật khi đóng claim.

## CHƯA CHẠY (kèm lý do)

- **Full 3-app suite** (`market_data data_ingest service_ops`): CHƯA CHẠY — ~16 phút/lượt ×2 baseline; affected matrix ở trên phủ đúng các module bị chạm + baseline HEAD đã đối chiếu.
- **AC12 post-deploy** (Redis key thật `core:1:circuit:*`, KBS burst, console payload sau deploy): CHƯA CHẠY — không deploy trong brief này.
- **E2E runtime staging** (Rule 17): CHƯA CHẠY — brief không yêu cầu deploy; test runtime là unit/integration với Redis + Postgres thật trên VPS.
- **CAS claim note update (M6)**: CHƯA CHẠY — cần push `origin/vnsc-claims`, brief cấm push.

## Teardown (đã chạy + verify)

- DB tạm `circuit_v2_0120` / `test_circuit_v2_0120`: đã `DROP DATABASE ... WITH (FORCE)`; verify `psql -l | grep -i circuit` = không còn dòng nào.
- `/tmp/wt-cv20120`, `/tmp/wt-cv20120-head`, `/tmp/cv20120*.tgz`, script runner tạm: đã xóa. Log `/tmp/cv2_*.log` giữ lại cho B8 đối chiếu số liệu.
- Container: mọi run dùng `docker run --rm`; `docker ps | grep -i circuit` = không còn container.

