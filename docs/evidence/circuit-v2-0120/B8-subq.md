# B8 Verdict độc lập - CIRCUIT-V2-0120 (subq-oc)

- Ngày: 2026-12-18.
- Vai trò: auditor B8 độc lập, chỉ đọc + chạy kiểm chứng; KHÔNG sửa source.
- Identity: coordinator `opencode-go/muse-ember-1.1-free` · planner `opencode-go/beam-contributor#max` · coder `opencode-go/subq-savant-1.4-free#max` · auditor này `opencode/subq-savant-1.4-free#max` (khác provider/slot với coder) · auditor còn lại `opencode/iceman-free` (highest-variant: none-available). Không đọc verdict B8 của slot còn lại trước khi chốt.
- Đối tượng: worktree `D:\Mujoco Projects\wt\circuit-v2-0120`, branch `feat/circuit-v2-0120`, HEAD `291110b84` (code `5e6a1db61`, gates evidence `260c14a07`); `origin/dev` tại thời điểm audit `51c1871eb`.
- Đã đọc: `docs/PLAN_CIRCUIT_V2_0120.md` (rev B3 vòng 3), `B4-consensus.md` (6 ràng buộc waiver), `gates.md` (coder), `B3-subq-final.md`, `B3-iceman-final.md`, `FREE_POOL_PROBE_2026-12-18.md`.
- Claim: `CIRCUIT-V2-0120` in-progress; `npm run claim:heartbeat -- --slice CIRCUIT-V2-0120` đầu phiên: OK (`[coord] heartbeat CIRCUIT-V2-0120`).

## 1. Verdict: **AGREE** (có reservation)

- Merge gate: **0 blocker · 0 major**. Reservation là minor, không chặn merge (§6).
- 6/6 ràng buộc B4 đã đóng bằng test + code đọc trực tiếp; mutation spot-check làm test ĐỎ đúng chỗ (§3).
- Số liệu báo cáo của coder được tái tạo độc lập trên VPS (§2).

## 2. Số liệu tự chạy (VPS staging `14.225.255.47`, image `vninvest-core-api:cutover`, DB tạm `circuit_v2_0120_b8`, Redis db15)

Lệnh nền (lặp cho mỗi run; password đọc từ `/opt/vninvest/compose.staging.env`, không in ra):

```bash
docker run --rm --network vninvest-staging_vninvest_network \
  -v /tmp/wt-cv20120-b8/packages/core/backend:/app \
  -e CORE_DATABASE_URL="postgresql://vninvest:${PW}@vninvest-core-db:5432/circuit_v2_0120_b8" \
  -e REDIS_URL="redis://vninvest-core-redis:6379/15" \
  -e PROVIDER_CIRCUIT_V2_ENABLED=true -e DJANGO_DEBUG=1 -e DJANGO_ALLOWED_HOSTS=localhost \
  --entrypoint python vninvest-core-api:cutover manage.py test <labels> -v 2 --noinput
```

| Run | Labels | Kết quả thật | Exit |
|---|---|---|---|
| Targeted (AC8b) | `market_data.tests.test_circuit_v2` + `PROVIDER_CIRCUIT_V2_ENABLED=true` | `Ran 44 tests` · `OK` | 0 |
| Targeted sau khi restore mutation | như trên | `Ran 44 tests` · `OK` | 0 |
| Regression feat (legacy mặc định, không ép env) | 17 labels như `gates.md:63` | `Ran 235 tests` · `FAILED (failures=8)` | 1 |
| Regression HEAD `b53ebb913` (cùng bộ labels) | 17 labels như trên trên `git archive b53ebb913` | `Ran 235 tests` · `FAILED (failures=8)` | 1 |
| `manage.py check` | — | `System check identified no issues (0 silenced).` | 0 |
| `makemigrations --check --dry-run` | — | `No changes detected` | 0 |

- Regression feat và HEAD có **cùng 8 tên test fail**: 4x `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests` (backfill_daily_prices, warm_intraday_universe x3), `test_backfill_tasks.SystemBackfillTaskTests.test_skip_when_data_already_exists`, `test_backfill_integration.BackfillSystemIntegrationTest.test_system_backfill_idempotent`, `service_ops.tests.test_soc_tasks.ServiceOpsTasksTestCase.test_scrape_cell_task_claims_fetches_and_marks_done`, `market_serving.tests.test_cvd_be_s3_and_dnse_units.BeS3HistoryAndWhalePriceTests.test_whale_feed_live_price_fallback_when_daily_price_missing` → **0 regression mới** (mạnh hơn cách tách 6+2 của coder vì chạy cùng label set trên 2 revision).
- Lưu ý: chạy regression **có** ép `PROVIDER_CIRCUIT_V2_ENABLED=true` cho suite cũ thì fail 16+3 errors (thêm 9 lỗi ở `service_ops.tests.test_vnbroker_console`...) - đúng như AC8 yêu cầu tách env; không phải regression của slice.

## 3. Đối chiếu log coder `/tmp/cv2_*.log` trên VPS

| Log | Nội dung | Khớp `gates.md` |
|---|---|---|
| `/tmp/cv2_final_v2.log` | `Ran 44 tests` · `OK` | khớp |
| `/tmp/cv2_final_reg.log` | `Ran 235 tests` · `FAILED (failures=8)` | khớp |
| `/tmp/cv2_reg_head.log` | `Ran 179 tests` · `FAILED (failures=6)` | khớp (baseline label set nhỏ hơn) |
| `/tmp/cv2_extra_head.log` + `/tmp/cv2_extra_feat2.log` | 2 tests · 2 failures, cùng 2 tên test | khớp |
| `/tmp/cv2_red_head.log` | `ImportError: cannot import name '_aggregate_key'` trên HEAD | khớp RED fail-before |

## 4. Sáu ràng buộc B4 - tự kiểm (đọc code + test + mutation)

| # | Ràng buộc | Code `file:line` | Test | Tự kết luận |
|---|---|---|---|---|
| 1 | Probe ownership mọi entrypoint, acquire trước filter | acquire tại `vnbroker_adapter.py:332` (intraday realtime), `:724` (realtime_price), `:850` (price_board), `:1025` (daily), `:1470` (tape), `:1644` (company), `:1768` (financials); `tasks.py:2755`, `:2909`; `vnbroker_provider_health.py:1804` (probe_provider). `is_circuit_open` không còn call site nào trong adapter (chỉ import). `_LUA_ACQUIRE:624-690` là owner duy nhất open->half_open | `test_circuit_v2.py:164` (filter read-only), `:172` (2 thread 1 owner), `:228` (non-owner no state change), `:273` (nested acquire idempotent) | ĐÓNG |
| 2 | Aggregate rebuild khi agg miss mà domain keys còn | `vnbroker_provider_health.py:398-443` (Lua `#KEYS > 3`), `:1284-1287` (scan domain keys khi agg miss), `_rebuild_aggregate:968-1044` | `:315` (A+5, B+7, xóa agg, record -> 13) | ĐÓNG - mutation M1 làm test ĐỎ |
| 3 | Exactly-once HINCRBY mỗi outcome | `_LUA_RECORD` bump 1 lần/call `:469-470, :503, :516, :581-585`; task không record (`tasks.py:2751-2787`, `:2905-2931`); `record_outcome=False` tại `vnbroker_adapter.py:733` + `vnbroker_provider_health.py:1824` | `:327` (delta=1 cho success/failure/empty), `:461,:492,:529,:548,:567` (1 call site/entrypoint) | ĐÓNG - mutation M4 (nhân đôi record) làm `test_intraday_success_records_once` ĐỎ |
| 4 | Backfill/tape HALF_OPEN skip; probe_provider empty đóng mạch | `tasks.py:2755-2758`, `:2909-2912`; tape `vnbroker_adapter.py:1470-1473`; probe empty `vnbroker_provider_health.py:1842-1847` + Lua `:517-529` | `:586` (tape non-owner skip), `:595` (probe empty -> closed, failed không tăng), `:610,:630` (task skip), `:620` (task owner -> adapter gọi) | ĐÓNG - mutation M3 (bỏ gate system) làm `test_system_task_skips_adapter_when_probe_not_acquired` ĐỎ |
| 5 | Minors M1-M6 | M1 counters domain=0 `:381-384`; M2 `_seed_cooldown_until:769-779`; M3 `_db_flush:847-921` (`select_for_update` + `update_fields`); M4 TTL 180 `:55`; M6 ghi `gates.md:96` | `:307` (M1), `:283` (M2), `:349` (M3), `:264` (M4), `:441` (M5 console trong claim) | ĐÓNG; M6 chấp nhận được: plan §2.5 (EX 180) thắng claim note cũ (EX 30), claim note cần coordinator cập nhật khi đóng claim |
| 6 | Contextvars 2 thread 1 owner | `:61-66` comment đúng (không tự propagate sang ThreadPoolExecutor; contract acquire/record cùng context) | `:172` (2 thread 1 owner), `:192` (thread mới không thừa hưởng token) | ĐÓNG |

## 5. Mutation spot-check (trên bản copy `/tmp`, không chạm source worktree; restore + diff xác nhận)

| # | Mutation | Test chạy | Kết quả |
|---|---|---|---|
| M1 | `#KEYS > 3` -> `#KEYS > 999` (tắt aggregate rebuild) | `test_aggregate_rebuild_from_domains_when_missing` | **ĐỎ** (exit 1, failures=1, đúng tên test) |
| M2 | `owned_flag = 1 if (probe_owned and token) else 0` -> `owned_flag = 0` | `test_half_open_success_closes_and_failure_reopens_with_backoff` | **ĐỎ** (exit 1, failures=1, đúng tên test) |
| M3 | `if not acquire_probe('DNSE', domain='intraday_history'):` -> `if False and ...` (bỏ gate system backfill) | `test_system_task_skips_adapter_when_probe_not_acquired` | **ĐỎ** (exit 1, failures=1, đúng tên test) |
| M4 | Nhân đôi dòng `record_provider_success(... domain='realtime' ...)` trong `_fetch_intraday_frame` | `test_intraday_success_records_once` | **ĐỎ** (exit 1, failures=1, đúng tên test) |

Sau mỗi mutation đã restore từ bản pristine; `diff -r` = RESTORE-OK và targeted 44/44 xanh lại (§2).

## 6. Reservation (minor, không chặn merge)

1. **AC9 legacy parity chưa tuyệt đối tại realtime price empty** - `vnbroker_adapter.py:733-738`: `fetch_realtime_price` gọi helper với `record_outcome=False`, rồi `_record_empty(..., legacy_error=None)`. Trong khi code cũ `origin/dev` ghi `record_provider_failure(source, str(last_error or 'empty frame'))` khi frame rỗng (đã tự đối chiếu `git show origin/dev:...vnbroker_adapter.py`). Khi kill-switch OFF, hành vi này khác code cũ (không tăng failure). Không ảnh hưởng đường v2 mặc định, không mất dữ liệu; nên truyền `legacy_error` hoặc record failure ở nhánh legacy.
2. **Aggregate rebuild ưu tiên domain counters hơn DB history** - `vnbroker_provider_health.py:398-443` + `:968-1044`: nếu agg key mất SAU một lần flush, rebuild = sum(domain counters hiện có) có thể thấp hơn high-water đã flush trong DB; `_db_flush` dùng max nên DB không giảm, nhưng console `_v2_aggregate_snapshot:1558` có thể under-report counter tới khi có seed lại. Chỉ là số liệu hiển thị, không mất increment chưa flush (đúng ràng buộc 2).
3. **`last_error` lưu nguyên văn exception (cắt 500)`** - `vnbroker_adapter.py:1618` (tape) và các site mới khác; console trả `last_error` ra API. Mẫu này có từ legacy (`record_provider_failure(provider, str(exc))`), nhưng tape là site mới. Không thấy interpolate api_key/api_secret/credential trực tiếp trong diff; rủi ro phụ thuộc message của provider. Nên cân nhắc redaction.
4. **M6** claim note CAS vẫn ghi `SET NX EX 30` (claim `CIRCUIT-V2-0120.json` trên `origin/vnsc-claims`) trong khi plan/code là EX 180; đã ghi nhận trong `gates.md:96`, coordinator cập nhật khi đóng claim.
5. Cosmetic: `is_circuit_open` còn import nhưng không dùng trong `vnbroker_adapter.py:31`.

## 7. Rà diff tổng `git diff origin/dev`

- **24 file** (brief ghi 23 - chênh 1 vì commit HEAD `291110b84` thêm `docs/evidence/circuit-v2-0120/FREE_POOL_PROBE_2026-12-18.md` sau commit gates `260c14a07`): 13 file docs/plan/evidence + `docs/CLAIMS.md` + 3 source (`vnbroker_provider_health.py`, `vnbroker_adapter.py`, `data_ingest/tasks.py`) + 9 test file.
- Ngoài SCOPE: **không**. Không chạm `models.py`, settings, migration, `service_ops/tests/**`, `provider_budget.py`. Không có migration thừa (`makemigrations --check` = No changes).
- Kill-switch legacy thật: nhánh `circuit_v2_enabled()` `vnbroker_provider_health.py:142-149`, legacy record/is-open `:1369-1434`, test `test_kill_switch_legacy_path:423`, `test_default_testing_legacy:53`. Xác nhận OFF -> legacy DB path, không tạo key v2 (test assert scan `*:circuit:*` rỗng). Trừ reservation 1 ở trên.
- TESTING default legacy: `:128-149` + test `:53` - đúng AC8/AC9.
- Không thấy secret mới trong diff (không có f-string chứa api_key/api_secret/password; log chỉ dùng type/exception đã cắt).

## 8. Teardown (đã chạy + verify)

- `DROP DATABASE IF EXISTS test_circuit_v2_0120_b8 WITH (FORCE)` -> OK (Django đã tự xoá sau run)
- `DROP DATABASE IF EXISTS circuit_v2_0120_b8 WITH (FORCE)` -> OK; `SELECT datname ... grep circuit|cv2` = không còn dòng nào.
- `rm -rf /tmp/wt-cv20120-b8 /tmp/wt-cv20120-b8-orig /tmp/wt-cv20120-b8-head` + script tạm -> không còn `/tmp/wt-cv20120*`.
- `docker ps -a | grep circuit|b8` -> không còn container (mọi run `--rm`). Giữ log `/tmp/b8_*.log`, `/tmp/b8h_*.log` để đối chiếu.

## 9. CHƯA CHẠY (kèm lý do)

- Full 3-app suite `market_data data_ingest service_ops` (~16 phút/lượt): CHƯA CHẠY - affected matrix + regression 17 labels + baseline HEAD cùng label set đã phủ các module bị chạm.
- AC12 post-deploy (Redis key thật `core:1:circuit:*`, KBS burst, console payload sau deploy): CHƯA CHẠY - không deploy trong audit này.
- E2E runtime staging (Rule 17 browser): CHƯA CHẠY - brief audit không yêu cầu; test runtime ở đây là integration thật với Redis + Postgres trên VPS.