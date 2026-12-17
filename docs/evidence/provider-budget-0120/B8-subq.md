# B8 RE-AUDIT VERDICT - PROVIDER-BUDGET-0120 (subq, seat 2)

**Rule provider/slot:** một slot dispatch = `provider/model`; gắn `#<variant>` không tạo slot mới. Độc lập auditor tính theo **model+provider slot** (AGENTS.md HARD RULE, owner override 2026-12-16) - cùng family ở 2 provider vẫn là 2 ghế. Ghế của tôi: `opencode/subq-savant-1.4-free#max`. Ghế còn lại: `opencode-go/subq-savant-1.4-free#max`. Coder: `opencode-go/iceman-contributor-free` (highest-variant: none-available). Coordinator: `opencode-go/muse-ember-1.1-free`.

- Gốc audit: `b27470fe3` - HEAD worktree đúng commit này.
- Đã đọc vòng trước: `B3-subq-r3.md`, `B3-subq-go-r3.md` (qua `B4-consensus.md`), `gates.md`, `B4-consensus.md`.
- Không có verdict B8 nào trong `docs/evidence/provider-budget-0120/` khi tôi chốt; không đọc verdict B8 ghế còn lại.
- Claim `PROVIDER-BUDGET-0120` in-progress · heartbeat exit 0 đầu phiên · Ngày 2026-12-18.

## Verdict: NEED_REVISION

**0 blocker · 1 major (B8-O1) · 11 minor (B8-O2..B8-O12).**

Phần lớn slice đạt: diff đúng scope claim, GREEN 29/29 tôi chạy lại độc lập trên VPS đúng code `b27470fe3`, M1 waiver thật trong Lua (`EXPIRE` rate key mỗi call), quota day đúng (INCR khi grant, TTL set-on-create), testing override đúng precedence. Nhưng **seed command không chạy được ở nhánh ghi** - đã chứng minh bằng lần chạy thật trên VPS - và test seed chỉ là `hasattr(Command,'handle')`, nên B7 deploy bước 3 (`seed_provider_budget --force`) sẽ crash.

## Bảng đối chiếu gates.md vs tôi đo

| Claim trong gates.md | Tôi đo lại | Kết quả |
|---|---|---|
| RED (8837f890d) = ImportError, exit 1 (`gates.md:24-29`) | `red-vps.txt` (UTF-16, decode) = `Found 1 test(s)` / `ImportError: Failed to import test module: test_provider_budget` | **KHỚP** - nhưng RED chỉ là ImportError tầm thường (B8-O8) |
| GREEN 29/29, exit 0 (`gates.md:31-34`) | Tự chạy VPS: worktree `/tmp/wt-b8-subq` @ b27470fe3, image `vninvest-core-api:cutover` (f3f3bedc6b59), DB `b8_subq_0120`, Redis db14, `PROVIDER_BUDGET_ENABLED=true` → `Ran 29 tests in 0.652s` `OK`, exit 0 | **KHỚP** (độc lập) |
| Regression feat 1088 (42F+15E) vs baseline 1059 (36F+15E), +6 env-pollution (`gates.md:36-61`) | Không chạy lại full suite (mỗi lượt ~16 phút). 6 test mới đỏ được giải trình là do env `PROVIDER_BUDGET_ENABLED=true` + redis db15 dùng chung; rerun 19 test không forced env = OK (`gates.md:57-59`) | **KHỚP TÀI LIỆU** - reservation B8-O9 (không có full run sạch) |
| Image `:cutover` (`gates.md:17`) | `docker images` VPS: `vninvest-core-api:cutover f3f3bedc6b59` | **KHỚP** |
| DB tạm + teardown (`gates.md:18,22`) | Tự tạo/dọn `b8_subq_0120` (DROP WITH FORCE); `test_b8_subq_0120` không tồn tại sau run | **KHỚP** |
| Redis db15 (`gates.md:19`) | Tôi dùng **db14** (guard của test cho phép `('15','14')`, `test_provider_budget.py:19-23`) để không FLUSHDB chung với ghế auditor đang chạy song song trên cùng VPS | **KHÁC CÓ LÝ DO** - ghi rõ |
| Waiver push L-M07 (`gates.md:69`) | Mọi commit body chứa `Waiver SKIP_PRE_PUSH_GATE=1 L-M07` | **KHỚP** |

## Bằng chứng VPS phiên này (tự chạy)

```
docker run --rm --network vninvest-staging_vninvest_network \
  -v /tmp/wt-b8-subq/packages/core/backend:/app \
  -e CORE_DATABASE_URL=postgresql://vninvest:***@vninvest-core-db:5432/b8_subq_0120 \
  -e DJANGO_DEBUG=1 -e PROVIDER_BUDGET_ENABLED=true \
  -e REDIS_URL=redis://vninvest-core-redis:6379/14 \
  --entrypoint python vninvest-core-api:cutover \
  manage.py test market_data.tests.test_provider_budget --noinput -v 1
=> Ran 29 tests in 0.652s / OK / EXIT=0
```
Chứng minh seed bug (cùng image/code, không ghi DB):
```
manage.py shell -c "from service_ops.models import ServiceConfig; ServiceConfig(updated_by=None)"
=> TypeError: ServiceConfig() got unexpected keyword arguments: 'updated_by'
```
Dọn dẹp: `b8_subq_0120` + `test_b8_subq_0120` đã DROP WITH (FORCE); `/tmp/wt-b8-subq` removed + pruned; Redis db14 `DBSIZE` = 0; không có container `--rm` còn lại của tôi. Worktree `/tmp/wt-b8-pb0120` của ghế kia được giữ nguyên (không chạm).
## Findings

### B8-O1 [MAJOR] Seed command crash ở nhánh ghi - `updated_by` không tồn tại; `ServiceRegistry` không tồn tại; test seed rỗng
- `packages/core/backend/src/market_data/management/commands/seed_provider_budget.py:102-108` gọi `ServiceConfig.objects.create(..., updated_by=None, ...)`. `ServiceConfig` (`service_ops/models.py:59-98`) không có field `updated_by` (grep toàn backend = 0). Đã chạy thật trên VPS với image/code b27470fe3: `TypeError: ServiceConfig() got unexpected keyword arguments: 'updated_by'`.
- Cùng file `:97` import `ServiceRegistry` - model không tồn tại trong `service_ops.models` (grep toàn backend chỉ có trong chính file này). Nếu chưa có current config thì nhánh này nổ trước cả lỗi trên.
- Test duy nhất: `market_data/tests/test_provider_budget.py:519-522` `assertTrue(hasattr(Command,'handle'))` - KHÔNG test dry-run/force/idempotent như plan §7 test 14 và B4 O9.
- Hệ quả: B7 bước 3 `seed_provider_budget --force` (`plan:196`) không chạy được ⇒ không seed được SOC config ⇒ rollout O4 bị chặn; `gates.md` không nhắc seed nên lỗi lọt qua.
- Fix: bỏ `updated_by` (dùng `applied_by` đã có), thay bằng `ServiceDefinition`/`get_registered_service('vnbroker_quote')`, thêm test `--dry-run` mặc định không ghi / `--force` tạo current mới / chạy 2 lần idempotent.

### B8-O2 [MINOR] gates.md khai quá coverage AC5 wiring
- `gates.md:34` khai "AC5 wiring (daily/intraday/price-board/realtime/tape/company/financials)". Grep test file: KHÔNG có test nào cho `_fetch_intraday_frame` hay `fetch_price_board_snapshots_batch` (`price_board` = 0 hit). Plan §7 test 9-10 chưa làm. Sửa gates.md và bổ sung 2 test.

### B8-O3 [MINOR] Test M1 waiver không chứng minh M1
- `test_provider_budget.py:318-347` patch `RATE_TTL_SECONDS=2` nhưng không chờ/inject TIME > TTL; với bản set-on-create cũ test vẫn xanh. Code đúng (`provider_budget.py:104-105` `EXPIRE` mỗi call) nhưng waiver B4 "kèm test bắt buộc" chưa đạt nội dung.

### B8-O4 [MINOR] Test R4 retry quá yếu
- `test_provider_budget.py:493-516`: `assertRaises(Exception)` + `assertFalse(isinstance(exc, dict))` - pass với mọi exception, không assert `celery.exceptions.Retry`. Code `data_ingest/tasks.py:2765-2774` đúng hướng (retry theo backoff) nhưng test không khoá được regression.

### B8-O5 [MINOR] `probe_provider` bị budget làm nhiễu tín hiệu health
- `vnbroker_provider_health.py:350` dùng chung `_fetch_realtime_price_with_quote_class`; khi budget deny, hàm trả `None` (`vnbroker_adapter.py:633-636`) ⇒ `probe_provider` ghi `record_provider_failure(key, 'Provider trả về rỗng.')` (`:367-369`) và trả status error. Nút "Thử nghiệm kết nối" có thể báo provider lỗi/mở circuit vì hết budget. Nên acquire ở `fetch_realtime_price` hoặc bỏ qua record failure khi deny.

### B8-O6 [MINOR] Priority vẫn hardcode, không caller-controlled
- `vnbroker_adapter.py:326,331,823,988` = `normal`; `:633` = `realtime`; không caller nào truyền priority. Plan §5 (`plan:207-216`) và §6 (`plan:229-239`) vẫn là 2 bảng lệch nhau (B3 r3 R3 chưa đóng trong code).

### B8-O7 [MINOR] Post-deploy verify chưa được ghi `CHƯA CHẠY`
- Plan §4 bước 6 (`plan:199`) yêu cầu verify Redis key thật `core:1:budget:*` + sub-bucket + priority thật. `gates.md` không có mục này (cả "Not run" `:71-74`). Ledger entry chưa có (đúng B9 debt, nhưng post-deploy verify phải vào evidence B7/B9).

### B8-O8 [MINOR] RED chỉ ImportError
- `red-vps.txt` = ImportError module; không chứng minh từng test hành vi đỏ đúng lý do trên code cũ. GREEN ghi tại f9d8c18e0 trước commit f345a5172 (self-enable) - rerun của tôi tại b27470fe3 xác nhận GREEN hiện tại.

### B8-O9 [MINOR] Full suite chưa rerun sạch
- `gates.md:73` thừa nhận không rerun full 3-app suite không forced env sau f345a5172. AC7 dựa trên full-forced + rerun 19 test của 2 class. Chấp nhận được nhưng chưa phải "toàn bộ suite pass" theo nghĩa đen.

### B8-O10 [MINOR] `--dry-run --force` cùng lúc sẽ GHI
- `seed_provider_budget.py:61,89`: `dry_run=True` nhưng `force=True` ⇒ điều kiện `dry_run and not force` false ⇒ ghi. Hai cờ mâu thuẫn; nên ưu tiên `--dry-run` hoặc cảnh báo.

### B8-O11 [MINOR] Thiếu test schema SOC
- Claim có `service_ops/tests/**` nhưng diff không thêm test nào cho round-trip `sub_buckets`/`quota_per_day`, validate 0..100, backward-compat (`service_ops/domain_configs/vnbroker.py:74-160`). Đây là R6 còn mở từ B3 r3.

### B8-O12 [MINOR] `window_seconds` docs lệch code
- Plan `:131` vẫn ghi `max(120, 2*window_seconds)` chưa định nghĩa; code có `RATE_WINDOW_SECONDS=60` (`provider_budget.py:28-29`) ⇒ TTL 120. Cập nhật plan hoặc bỏ biến.

## Tuân thủ: diff vs claim CAS + plan §4

- `git diff --name-status origin/dev...b27470fe3` = 17 file: `docs/CLAIMS.md`, `docs/PLAN_PROVIDER_BUDGET_0120.md`, 9 file evidence (6 B3 verdict, B4-consensus, gates.md, red-vps.txt), `data_ingest/tasks.py`, `market_data/management/commands/seed_provider_budget.py`, `market_data/provider_budget.py`, `market_data/tests/test_provider_budget.py`, `market_data/vnbroker_adapter.py`, `service_ops/domain_configs/vnbroker.py`.
- Đối chiếu `git show origin/vnsc-claims:PROVIDER-BUDGET-0120.json`: **KHÔNG có file ngoài claim**; không chạm `settings.py`, widget/engine, vnbroker package, `?token=`.
- Không có commit ngoài branch `feat/provider-budget-0120` (branch trên origin = b27470fe3); claim `in-progress` đúng (B9 chưa đóng).
- `docs/CODE_CHANGE_AUDIT_LEDGER.md` + `docs/handoffs/**` chưa có trong diff - đúng lịch B9, nhưng phải nhớ trước merge (Rule 4 + Rule 19).

## CHƯA ĐO / CHƯA CHẠY trong phiên

- Full 3-app suite sạch (không forced env): **CHƯA CHẠY** (chỉ chạy lại 1 module 29 test).
- AC10 p95 latency: **CHƯA CHẠY** (`gates.md:72` đã ghi đúng L-G02).
- Số HTTP thật trong SDK (`fetch_multiple`, VCI intraday): **CHƯA ĐO**.
- maxmemory-policy Redis staging: **CHƯA ĐO**.
- Không đọc verdict B8 của ghế còn lại trước khi chốt.