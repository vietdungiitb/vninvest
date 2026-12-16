# B3 verdict — INGEST-VCI-GUARD-1216 (subq)

- Slice: `INGEST-VCI-GUARD-1216` (branch `feat/ingest-vci-guard-1216`)
- Đối tượng audit: `docs/PLAN_INGEST_VCI_GUARD_1216.md` @ `76a18a658a58fc53a43cce406106caff000b51f8`.
  HEAD lúc audit: `54eea18bf` (đã có verdict của auditor slot kia) — `git diff 76a18a658..HEAD` chỉ thêm
  `docs/evidence/ingest-vci-guard-1216/B3-subq-go.md`; plan không đổi nên audit vẫn đúng trên bản plan gốc.
- Auditor: `opencode/subq-savant-1.4-free#max` (B3, độc lập, chỉ đọc)
- Ngày: 2026-12-16
- Phạm vi: chỉ đọc + ghi đúng file verdict này; không sửa source/test/plan. Đã chạy
  `npm run claim:heartbeat -- --slice INGEST-VCI-GUARD-1216` đầu phiên.
- Môi trường: worktree Windows; VPS staging `root@14.225.255.47` chỉ dùng lệnh ĐỌC khi cần đo lại bối cảnh.
  BE test/gates **CHƯA CHẠY** (brief B3 chỉ cho đọc; không có Postgres local và cấm local Docker).

## VERDICT: NEED_REVISION

Hướng làm đúng: raise ở đúng tầng adapter, backoff dài ở tầng retry, circuit fix đúng logic, scope kỷ luật và bảng
citation trung thực. Nhưng plan chưa thi hành được như văn bản ở 5 chỗ lớn: môi trường VPS (image/teardown) đã biết
lỗi từ slice trước, AC5 không đo được (thiếu baseline + thiếu module test mới trong lệnh), 1 khẳng định sai về
caller thứ 4, worst-case thời lượng/failure mode chưa phân tích, và gate `pre-push-gate` exit 0 không khả thi trong
worktree này. Không REJECT vì không có lỗi kiến trúc.

| ID | Mức | Tóm tắt | Vị trí plan |
|---|---|---|---|
| O1 | Major | VPS: `vninvest-core-api:staging` không tồn tại (chỉ có `:cutover`); teardown DB tạm đã biết race | PLAN:230-242 |
| O2 | Major | AC5 bất khả thi như văn bản: thiếu baseline pre-existing + lệnh test thiếu module AC4 | PLAN:55-62, :240 |
| O3 | Major | Khẳng định "cả 4 management command wrap try/except" sai: `backfill_adj_close_legacy` không wrap | PLAN:31, :221-224 |
| O4 | Major | Worst-case backoff chưa định lượng; SoftTimeLimit bị nuốt; circuit cascade; ước lượng CN mâu thuẫn nguồn cũ | PLAN:65-72 |
| O5 | Major | `pre-push-gate` exit 0 không khả thi trong worktree (thiếu tsc, drift có sẵn); thiếu L-M07/L-T01 | PLAN:124, :260-262 |
| O6 | Minor | AC6 không falsifiable nếu không có 418/429 thật; thiếu verify ngoài `health.json`; DoD thiếu AC6 + claim close | PLAN:63, :273-278, :290-298 |
| O7 | Minor | Rollback chưa tính state runtime DB (circuit row, counter) | PLAN:103-109 |
| O8 | Minor | Classifier match số trần `'429'/'418'` trong message → false positive (đúng lớp lỗi plan tự bác) | PLAN:38, :180 |

## Chi tiết objections

### O1 (Major) — Môi trường VPS: image `:staging` không tồn tại; teardown DB tạm đã biết race

- Plan §8.1 bước 4 (PLAN:236-240) dùng `--entrypoint python vninvest-core-api:staging` theo runbook
  (`docs/STAGING_VPS_RUNBOOK.md:463`). Đo read-only trên VPS 16/12: `docker images vninvest-core-api` chỉ có
  `vninvest-core-api:cutover` — **không có tag `:staging`**.
- Slice trước đã gặp đúng lỗi này và phải ghi deviation sang `:cutover`
  (`docs/evidence/ingest-reduce-1216/gates.md:28`, lặp lại `:61`). Plan mới lặp lại y nguyên lệnh cũ mà không kế thừa bài học.
- Teardown: slice trước gặp `database is being accessed by other users` khi drop test DB
  (`docs/evidence/ingest-reduce-1216/gates.md:25`); cách xử lý đã ghi là `-e CORE_DB_CONN_MAX_AGE=0` +
  `DROP DATABASE ... WITH (FORCE)` (`docs/evidence/cvd-1d-history/RE_AUDIT.md:90`). Plan §8.1 bước 5 chỉ ghi
  “Dọn DB tạm + worktree (bắt buộc kể cả khi đỏ)” (PLAN:242) mà không nêu race này.
- **Cần sửa:** ghi rõ tag dùng thật (`:cutover`, hoặc luật “staging nếu có, không thì cutover” + ghi evidence);
  thêm `-e CORE_DB_CONN_MAX_AGE=0` và lệnh `DROP DATABASE ... WITH (FORCE)` (hoặc terminate backends trước);
  giữ dọn worktree `/tmp/wt-*` + `git worktree prune`.

### O2 (Major) — AC5 không đo được như văn bản: thiếu baseline và thiếu module test mới

- Lệnh duy nhất trong §8.1 (PLAN:240) chạy 5 label và **không có** `market_data.tests.test_vnbroker_provider_health`
  — đúng module mà AC5 (PLAN:61) và §8.1 (PLAN:255-256) yêu cầu tạo mới cho AC4. Test circuit refresh sẽ không bao giờ được chạy
  bởi lệnh của plan.
- AC5 (PLAN:55-62) đòi các module “pass”, nhưng chính các module này đã có failure pre-existing:
  slice trước ghi nhận 4 failure trong `data_ingest.tests.test_tasks` trên `origin/dev`
  (`docs/evidence/ingest-reduce-1216/gates.md:32-37`, `:50-54`, đối chứng base `:67-71`). Không có baseline thì coder hoặc
  phải sửa test ngoài scope, hoặc dễ báo xanh giả (L-G02 `docs/LESSONS/build-gates.md:26`, L-V04 `docs/LESSONS/verification.md:78`).
- **Cần sửa:** chạy baseline từng module trên `origin/dev` cùng image/DB, lưu log; định nghĩa AC5 = “0 failure MỚI so baseline”
  + liệt kê đích danh test cho AC1-AC4; thêm module provider-health vào lệnh.

### O3 (Major) — Caller `backfill_adj_close_legacy` KHÔNG bọc try/except; plan khẳng định “tất cả wrap”

- PLAN:31 (bảng citation #12) và PLAN:221-224 nói cả 4 command wrap `try/except Exception` → `rows=[]`.
- Tự mở đọc: 3 command đầu đúng (`reanchor_provider_cohort.py:42-45`, `reanchor_all_to_provider.py:54-59`,
  `fill_missing_adj_close.py:34-37`), nhưng `market_data/management/commands/backfill_adj_close_legacy.py:100-112`
  (`_fetcher_for.fetch`) gọi `fetch_daily_history` **không có** try/except; grep cả file chỉ có `_run_verification` định nghĩa
  `:177` và gọi `:231`, `:261` — **không có `except` nào**.
- Hệ quả: khi adapter raise `VnbrokerRateLimitError`, command thứ 4 abort bằng traceback giữa chừng, không “skip symbol”.
- **Cần sửa:** hoặc wrap trong `_fetcher_for`/`classify_symbol` (thuộc SCOPE), hoặc ghi rõ “abort là hành vi chấp nhận” kèm lý do;
  bỏ câu “tất cả wrap”.

### O4 (Major) — Thời lượng/worst case, SoftTimeLimit bị nuốt, circuit cascade chưa phân tích

- **Worst-case chưa định lượng:** PLAN:67-72 chỉ nói “có thể vượt 10800s”. Với 1498 mã × backoff (10+20)s = ~12,5h chỉ riêng sleep
  (chưa kể HTTP/DB), cần công thức và decision rule rõ (dừng/escalate/cắt retry ở đâu), không chỉ “ghi blocker”.
- **Ước lượng CN mâu thuẫn nguồn cũ:** slice trước ước lượng job sâu CN 1825 mã ở delay 0.5 là **5.000-15.000s**
  (`docs/PLAN_INGEST_REDUCE_1216.md:192`, tức đã có thể vượt 10800s). Nay delay 1.5 (sàn +1498s) mà plan ước lượng
  3.500-9.000s “dưới 10800” (PLAN:70) — upper bound không có công thức và thấp hơn ước lượng cũ. Ngoài ra
  `service_ops/scheduler_catalog.py:117` khai `max_expected_run_seconds: 28800` cho job này, mâu thuẫn trần 10800s;
  plan không nêu.
- **SoftTimeLimit bị nuốt:** `SoftTimeLimitExceeded` kế thừa `Exception` (đã kiểm trong container staging: MRO
  `(SoftTimeLimitExceeded, Exception, BaseException, object)`) nên bị `except Exception` ở `tasks.py:931-934` (per-symbol)
  và `:2115-2116` (thread) bắt lại. Vì vậy giả định “nếu xảy ra SoftTimeLimitExceeded → escalate” (PLAN:71) có thể
  **không bao giờ thấy** exception; thay vào đó `time_limit=11400` (`tasks.py:2214-2215`) kill process. Cần định nghĩa
  metric phát hiện (BackfillExecutionRun/ServiceRunLog, trạng thái partial) thay vì trông vào exception.
- **Circuit cascade:** 5 failure liên tiếp mở circuit (threshold mặc định 5). Retry kế tiếp sẽ skip VCI và thử KBS
  (`_DAILY_HISTORY_ALLOWED_SOURCES=('VCI','KBS')`, `vnbroker_adapter.py:33`); khi cả 2 circuit mở,
  `fetch_daily_history` trả `[]` (`vnbroker_adapter.py:841-843`) → symbol được tính “empty” chứ không “failed”
  (`tasks.py:894-897`) → run có thể kết thúc “success” với gần 0 dòng. AC2 mock ở tầng tasks nên không thấy chuỗi này.
- **Queue backlog:** đo live 16/12: `enrichment_eod` = 6107, `enrichment_offhours` = 15211 message (redis db3) → task có thể
  bắt đầu muộn; mọi kết luận thời lượng phải đo từ `BackfillExecutionRun.started_at`, không từ giờ beat. Plan không nhắc.
- **Cần sửa:** kịch bản worst-case có công thức; metric theo dõi (inserted rows, circuit state, run duration, queue wait);
  đối chiếu catalog 28800 vs soft 10800; nêu rõ hành vi mong đợi khi backoff diện rộng.

### O5 (Major) — `pre-push-gate` exit 0 không khả thi trong worktree hiện tại; thiếu L-M07/L-T01

- §8.2 (PLAN:261) đòi `node scripts/pre-push-gate.mjs` exit 0. Worktree này **không có**
  `packages/web/node_modules/typescript/bin/tsc` (đã kiểm `Test-Path` = false) nên bước tsc của gate không chạy được;
  slice trước còn ghi 3 lỗi môi trường khi chạy gate trên worktree: system-design drift pre-existing, thiếu tsc,
  i18n self-test fail (`docs/evidence/ingest-reduce-1216/gates.md:14-18`) và phải dùng `SKIP_PRE_PUSH_GATE=1`
  có coordinator duyệt (`:10-13`).
- Lessons checklist §6 (PLAN:124-135) thiếu **L-M07** (`docs/LESSONS/multi-agent-2.md:34` — gate byte-sensitive đỏ ở mọi
  worktree, phải đo 3 lần trước khi kết luận) và **L-T01** (`docs/LESSONS/tooling-traps.md:44` — ghi file đổi line-ending;
  chính file plan hiện là `w/mixed` theo `git ls-files --eol`).
- **Cần sửa:** ghi quy trình L-M07 (đối chiếu `git ls-files --eol`, worktree không sửa gì chạy cùng gate, `dev` sạch ở main tree),
  nơi chạy gate có đủ môi trường, và ai duyệt waiver; thêm L-M07/L-T01 vào lessons.

### O6 (Minor) — AC6/verify ops không falsifiable; thiếu verify ngoài `health.json`; DoD thiếu AC6 + claim close

- AC6 (PLAN:63) “rate_limited_requests bắt đầu được ghi khi gặp 418/429”: nếu không có 418/429 thật thì số vẫn 0 và
  **không phân biệt được** “chưa gặp rate-limit” với “code chưa ghi”. Phải quy định: không có biến cố thật ⇒ ghi
  `CHƯA CHẠY` + lý do, KHÔNG báo PASS (L-G02 `docs/LESSONS/build-gates.md:26`); kèm URL endpoint đầy đủ và điều kiện quyết định.
- Rule 17 (AGENTS.md): sau deploy phải xác minh từ NGOÀI bằng `curl -4 https://charts.edusuccess.vn/health.json` và so `commit`;
  §8.3-8.4 (PLAN:266-278) không có bước này.
- DoD (PLAN:290-298) không nhắc AC6 và không có bước đóng claim (`claim:close` / `slice:finish`) dù Rule 19 bắt buộc.
- **Cần sửa:** thêm AC6 vào DoD với trạng thái mặc định `CHƯA CHẠY`; thêm verify `health.json`; thêm dòng đóng claim.

### O7 (Minor) — Rollback chưa tính state runtime trong DB

- PLAN:109 ghi “Ops: không có thay đổi PT kwargs → không cần rollback DB” — đúng với PT kwargs nhưng bỏ qua state mà chính slice
  sẽ đổi: `circuit_opened_at` (bị refresh), `circuit_state` (OPEN/HALF_OPEN), `rate_limited_requests` (tăng),
  `consecutive_failures`. Revert code không xoá các giá trị này.
- Thực tế chúng tự lành (cooldown 300s; `record_provider_success` reset `circuit_opened_at=None`,
  `vnbroker_provider_health.py:131-134`) nhưng plan nên ghi rõ điều đó + tuỳ chọn reset tay qua SOC console.
  Revert delay `1.5 → 0.5` đã có (PLAN:105).

### O8 (Minor) — `_is_rate_limited_exception` match số trần `'429'/'418'` trong message → false positive

- PLAN:180: `any(tok in msg for tok in ('rate limit', 'too many requests', '429', '418'))`. Đây đúng lớp lỗi plan tự bác ở
  PLAN:38 (đếm “418/429” bằng grep log là false-positive vì mili-giây timestamp). `Exception('timeout after 429ms')`,
  port `4290`, dòng `4182`… đều match → ghi `rate_limited=True` sai, raise, sleep 10/20s và mất fallback.
- **Cần sửa:** bỏ token số trần khỏi message; giữ `status_code`/`status`/`code`/`response.status_code`, class name chứa
  `ratelimit`, phrase `'rate limit'`/`'too many requests'` hoặc regex có ngữ cảnh; thêm test âm. Lưu ý đã có helper cùng lớp
  `_is_rate_limited_error` ở `market_data/vnbroker_benchmark.py:80-82` (cũng match `'429'` trần) — nếu sửa nên thống nhất.

## Bảng kiểm chứng citation (tự mở đọc từng file:line)

| # | Plan nói | Plan trích | Thực tế tự đọc | Kết quả |
|---|---|---|---|---|
| 1 | `_HISTORY_PROVIDERS=['VCI']` | tasks.py:78-80 | comment 78-79; hằng số dòng 80 | khớp |
| 2 | delay VCI 0.5/KBS 0.12/default 0.12; retry 3/0.5/2.0 | tasks.py:83-90 | `:84` VCI 0.5, `:85` KBS 0.12, `:87` default, `:88-90` retry | khớp |
| 3 | `_fetch_daily_history_with_retry` chỉ retry khi raise | tasks.py:750-782 | except `:773` → sleep `:776-780`; return rows `:772` | khớp |
| 4 | swallow mọi exception, không rate_limited | adapter.py:737-843, đặc biệt :807,:837 | `:807` empty DF; `:835-838` except → record không rate_limited; `:841-843` trả [] | khớp |
| 5 | `_DAILY_HISTORY_ALLOWED_SOURCES=('VCI','KBS')` | adapter.py:33 | đúng | khớp |
| 6 | `record_provider_failure` có param rate_limited | provider_health.py:143-176 | signature `:143-147`; cộng counter `:161-162` | khớp |
| 7 | Bug circuit: opened_at chỉ set khi None | provider_health.py:167-170 | đúng | khớp |
| 8 | `is_circuit_open` half-open sau cooldown | provider_health.py:197-205 | đúng (hàm `:178-205`) | khớp |
| 9 | `_RateLimitWatcher` intraday | adapter.py:63-73, :1201-1218 | class `:63-73`; attach/remove `:1202-1218` | khớp |
| 10 | `DnseRateLimitError` precedent | adapter.py:59-61 | đúng | khớp |
| 11 | Caller data_ingest | tasks.py:770 | `rows = fetch_daily_history(symbol, **history_kwargs)` | khớp |
| 12 | 4 management command wrap try/except | 4 file :43/:55/:35/:102 | 3/4 wrap; `backfill_adj_close_legacy.py:100-112` KHÔNG wrap | **CHÊNH** (O3) |
| 13 | SOC test dùng source KBS | test_soc_tasks.py:1216-1230 | `:1215-1230` đúng | khớp |
| 14 | soft_time_limit 10800 / time_limit 11400 | tasks.py:2211-2217 | range đúng; riêng PLAN:69 trích `tasks.py:2216` lệch 1 dòng (`time_limit` `:2214`, `soft_time_limit` `:2215`, `:2216` là dấu `)`) | khớp range / trích lẻ lệch |
| 15 | universe ~1498 | PLAN_INGEST_REDUCE §1 dòng 11; ledger Entry 208 | thực tế là **bảng row 11** ở `docs/PLAN_INGEST_REDUCE_1216.md:28` và `docs/CODE_CHANGE_AUDIT_LEDGER.md:208` (dòng file, không phải “Entry 208”) | nguồn đúng ý, trích sai hình thức; plan tự ghi CHƯA XÁC MINH |
| 16 | delay dùng cho daily backfill | tasks.py:2022, :2058 | `:2022` serial, `:2058` ThreadPool | khớp |
| 17 | tests hiện có | test_tasks.py:68-92; guard; circuit_fallback; soc_tasks; dataops fixes:119 | tất cả tồn tại; `test_vnbroker_provider_health.py` KHÔNG tồn tại (plan ghi “nếu có”/tạo mới) | khớp |
| 18 | Lessons checklist | multi-agent.md:19,55,94; backend.md:6,20; verification.md:10,73; build-gates.md:19 | L-002:19, L-005:55, L-M02:94, L-B01:6, L-B02:20, L-V01:10, L-V04:73, L-G02:19 — đúng cả 8 | khớp |
| 19 | Staging §12.3 | STAGING_VPS_RUNBOOK §12.3 | heading §12 `:421`, §12.3 `:442`; cấu trúc plan bám đúng quy trình | khớp (trừ O1) |
| 20 | Gates tồn tại | PLAN:260-262 | `packages/web/scripts/check-multi-agent.mjs`, `scripts/pre-push-gate.mjs`, `scripts/check-experiment-env.mjs`, `scripts/deploy-staging.sh` đều có; deploy có `--verify` (`deploy-staging.sh:6,20,133`) | khớp |

## Đo lại bối cảnh runtime (read-only trên VPS staging, 2026-12-16)

| Đo | Lệnh (read-only) | Kết quả |
|---|---|---|
| Provider health | `docker exec vninvest-core-db psql -U vninvest -d vninvest_core -c "SELECT provider, circuit_state, consecutive_failures, rate_limited_requests, circuit_opened_at, last_success_at FROM market_data_vnbrokerproviderhealth ORDER BY provider;"` | `kbs`: **open**, failures **40559**, rate_limited **0**, opened_at **2026-12-04 01:36:56Z**, last_success **2026-12-04 01:34:55Z** · `vci`: **closed**, failures 0, rate_limited 0, opened_at NULL, last_success **2026-12-16 07:47:59Z** |
| Queue backlog | `docker exec vninvest-core-redis redis-cli -n 3 LLEN enrichment_eod` / `... enrichment_offhours` | **6107** / **15211** (redis db3) |
| Image tag | `docker images --format '{{.Repository}}:{{.Tag}}' vninvest-core-api` | chỉ `vninvest-core-api:cutover` |
| SoftTimeLimit MRO | `docker exec -i vninvest-core-api python` (stdin: `from billiard.exceptions import SoftTimeLimitExceeded as S; print(S.__mro__)`) | `(SoftTimeLimitExceeded, Exception, BaseException, object)` |

Ghi chú trung thực: KBS lúc đo là `open` (không phải `half_open` như brief); `circuit_opened_at` đã cũ 12 ngày dù state
đang open — chính là bằng chứng sống của bug mà §7.3 sửa (mỗi lần `is_circuit_open` lại chuyển half-open và gọi KBS tiếp).
Con số failures đã tăng từ 40.532 (brief) lên 40.559. VCI đúng là healthy/circuit closed và `rate_limited_requests` = 0.

## Điểm plan đúng cần giữ

1. **Raise ở đúng tầng**: `VnbrokerRateLimitError` phát từ outer `except` của `fetch_daily_history` (`vnbroker_adapter.py:835-838`);
   inner `except (KeyError, TypeError, ValueError)` (`:824`) chỉ bắt lỗi parse row nên không nuốt rate-limit.
   `_fetch_daily_history_with_retry` (`tasks.py:773-780`) retry đúng khi raise, và `_fetch_and_upsert_bucket`
   (`tasks.py:931-934`) bắt cuối nên task không nổ.
2. **Circuit fix đúng logic**: `is_circuit_open` (`vnbroker_provider_health.py:197-205`) chuyển OPEN→HALF_OPEN khi hết cooldown;
   failure kế tiếp phải refresh `opened_at` để cooldown tính lại. `record_provider_success` (`:122-140`) reset về None nên không phá.
3. **Delay 1.5s đúng một điểm**: hằng số chỉ đọc ở `tasks.py:2022` (serial) và `:2058` (ThreadPool); KBS/default giữ 0.12.
4. **Không mở rộng scope**: Non-goals rõ (PLAN:90-99); không đưa 403 vào classifier khi chưa có bằng chứng (PLAN:98, :282).
5. **Không dùng `_RateLimitWatcher` cho daily**: tránh race handler global đa thread (watcher hiện chỉ dùng intraday `:1201-1218`).
6. **Bảng citation trung thực**: 15/17 khớp, row 15 tự ghi CHƯA XÁC MINH; lưu ý trung thực về grep log false-positive (PLAN:38).
7. **Lessons checklist trích đúng cả 8 file:line** (đã đối chiếu từng mục), chỉ thiếu L-M07/L-T01 (O5).
8. **Bám §12.3**: container dùng-một-lần, DB tạm, mount code nhánh, không local Docker (đúng Rule 17/AGENT_PROTOCOL §12).

## Ghi chú quy trình (ngoài nội dung kỹ thuật, không đổi verdict)

- PLAN:117 khai cặp auditors `opencode/subq-savant-1.4-free#max, opencode-go/subq-savant-1.4-free#max`.
  HARD RULE hiện hành trong AGENTS.md (global) ghi 2 auditor phải khác family và “cùng model ở 2 provider tính là MỘT family”;
  plan lập luận theo “provider/slot rule” của Owner 16/12 (được ghi ở ledger Entry 764). Coordinator nên trích dẫn quyết định
  16/12 đó trực tiếp trong plan (hoặc dùng 2 family khác) để không đọc thành mâu thuẫn HARD RULE. Mục này coordinator quyết.

## Giới hạn của audit này

- **CHƯA CHẠY**: không chạy BE test/gates/verify-p3 trong phiên B3 (brief chỉ cho đọc; không có Postgres local, cấm local Docker).
  Mọi kết luận về test là đọc code + hằng số, không phải kết quả chạy.
- **CHƯA XÁC MINH**: universe 1498 (plan tự ghi CHƯA XÁC MINH); hành vi thật của thư viện `vnbroker` khi 418/429
  (exception type/message) nằm ngoài repo nên O8 dựa trên khả năng message chứa số, chưa chứng minh false positive xảy ra thực tế.
- Đã đo read-only trên VPS staging (provider health, queue, image tag, MRO); không chạy lệnh nào thay đổi state.
- Twin repo: slice thuần backend Python (ingest/vnbroker), không có coupling engine/widget cần đối chiếu.