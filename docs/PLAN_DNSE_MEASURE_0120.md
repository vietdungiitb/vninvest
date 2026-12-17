# PLAN: DNSE-MEASURE-0120 — S0 Đo lường + Live In-Session Probe (DNSE-primary)

> Slice ID: `DNSE-MEASURE-0120` · Branch: `feat/dnse-measure-0120` · Claim: `DNSE-MEASURE-0120` (CAS in-progress).
> Tác giả rev2: planner Tier-E `opencode-go/subq-savant-1.4-free#max` (beam-contributor bị loại khỏi pool do rate limit — chọn theo pool còn lại). Chỉ planning, **KHÔNG sửa source**.
> Bối cảnh: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` (rev2) §8 slice S0; Binding Technical Directive mục 5 dòng S0; predecessor `docs/PLAN_INTRADAY_DNSE_RT_1217.md`.
> Mục tiêu: instrumentation additive + benchmark per-request + live probe trong giờ + snapshot docs DNSE; không đổi business logic, không enforce budget.
> Đối tượng sửa rev2: `docs/evidence/dnse-measure-0120/B3-muse.md` (muse-ember, commit 4eb37b883: O1-O6 + m1-m4) và `docs/evidence/dnse-measure-0120/B3-subq-go.md` (subq-savant, commit 7c745b806: O1-O4 major + O5-O13 minor). Cả hai verdict: NEED_REVISION, 0 blocker.

## 0. Phản biện B3 (rev2) — ánh xạ TẤT CẢ objection → vị trí plan

| Nhóm | Nguồn verdict | Objection (1 dòng) | Loại | Đóng ở |
|---|---|---|---|---|
| O1 | muse O1+O2, subq O2 | Benchmark nhãn DNSE thực chất đo VCI do price-board override | Major | §2 AC3, §7.3 |
| O2 | subq O1, muse m1 | Control case không fail-before; timeout không sinh latency sample; chưa chốt clock | Major | §2 AC3, §7.3 |
| O3 | muse O2, subq O3+O6+O8+O13 | AC6/key format/LLEN sai với Redis thật; TTL semantics; patch target | Major | §2 AC1+AC6, §7.1, §8.4 |
| O4 | subq O4 | Thiếu test wiring tại entrypoint | Major | §2 AC1b, §8.1 |
| O5 | muse O4, subq O5+O13 | Không AC latency hot-path, không kill-switch, log flood, Redis hang | Major | §2 AC7, §7.1, §9 |
| O6 | muse O3 | §8.1 thiếu PW/CREATE DATABASE, image lệch tiền lệ, RED wording sai thứ tự | Major | §8.1 |
| O7 | muse O5, subq O11 | Probe thiếu owner/cơ chế/scrub allowlist/quy tắc đóng khi CHƯA CHẠY | Major | §2 AC4, §7.4, DoD |
| O8 | muse O6 | Waiver push mơ hồ phạm vi, thiếu commit body theo L-M07 | Minor lớn | §8.1 bước 1, §8.3 |
| O9 | muse m1-m4 | Lessons L-T01; mâu thuẫn warm-chunk §8.3/§8.4; thiếu cổng phụ §8.2; path check-multi-agent | Minor | §6, §8.2, §8.4 |
| O10 | subq O5 | Redis treo (không chỉ down) không được bảo vệ | Minor | §7.1, §9 |
| O11 | subq O7+O9+O10+O12 | Double count entrypoint lồng nhau; enum không đóng; "7 vs 8 entrypoint"; SCOPE lẫn deny-list | Minor | §4, §7.1, §7.2 |
| O12 | subq O8+O13 | TTL fixed-window + add/incr không atomic; AC6 thiếu assert TTL | Minor | §2 AC1+AC6, §7.1 |

Bác bỏ: **không bác bỏ objection nào** — tất cả được chấp nhận và đóng trong rev2. Riêng muse m4 (check-multi-agent "nếu repo có"): đã tự kiểm `packages/web/scripts/check-multi-agent.mjs` TỒN TẠI nên rev2 chốt chạy cứng, không còn điều kiện "nếu có".

## 1. Mục tiêu + bằng chứng đã tự mở đọc

**Mục tiêu:**
1. Instrumentation additive: bộ đếm Redis `metrics:provider:{PROVIDER}:{domain}:{outcome}:{window}` (window 1m/1h), wire tại **7 entrypoint** của `vnbroker_adapter.py` (bảng §7.2), tách module `market_data/provider_metrics.py`. Hot path chỉ enqueue (không I/O Redis đồng bộ).
2. Sửa benchmark per-request p50/p95 + control case fail-before + đo DNSE qua đúng đường DNSE thật (label lấy từ source thật trả về, không từ tham số).
3. Live In-Session Probe trong giờ (evidence `docs/evidence/dnse-measure-0120/`).
4. Snapshot tài liệu DNSE chính thức (rate limits, WS) vào `DNSE_DOCS_SNAPSHOT.md`.
5. Vnbroker-side pooling/header capture là slice riêng repo vnbroker — ghi follow-up, không code trong slice này.
6. Optional: script CLI `measure_provider_load` đọc Redis.

**Bằng chứng tự mở code (HEAD đầu phiên `7c745b806`, worktree sạch):**

| # | Claim | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | fetch_daily_history entrypoint | `vnbroker_adapter.py:863` | khớp |
| 2 | _fetch_intraday_frame | `vnbroker_adapter.py:299` | khớp — trả `(frame, source)` tại :325-327 |
| 3 | fetch_price_board_snapshots_batch | `vnbroker_adapter.py:707` | khớp |
| 4 | fetch_realtime_price | `vnbroker_adapter.py:651` | khớp |
| 5 | fetch_intraday_tape_history | `vnbroker_adapter.py:1290` | khớp (đường DNSEQuote: `_dnse_quote` :232-236) |
| 6 | fetch_company_info | `vnbroker_adapter.py:1443` | khớp |
| 7 | fetch_company_financials | `vnbroker_adapter.py:1520` | khớp |
| 8 | fetch_intraday_tape | `vnbroker_adapter.py:1156` | khớp — gọi leaf `_fetch_intraday_frame` (:1181) ⇒ KHÔNG wire riêng |
| 9 | benchmark DEFAULT_PROVIDERS | `vnbroker_benchmark.py:18` | khớp (KBS,VCI; SUPPORTED :20 có DNSE) |
| 10 | cache import | `vnbroker_adapter.py:18` | khớp |
| 11 | tests benchmark | `tests/test_vnbroker_benchmark.py` | khớp |
| 12 | Price-board override về VCI | `vnbroker_adapter.py:741-754` | khớp — source ngoài {VCI,KBS} bị đổi thành `_DAILY_HISTORY_FALLBACK_SOURCE` |
| 13 | Daily history allowlist | `vnbroker_adapter.py:36-37` | khớp — `_DAILY_HISTORY_ALLOWED_SOURCES=('VCI','KBS')` |
| 14 | Daily rate-limit raise | `vnbroker_adapter.py:961-966` | khớp — raise `VnbrokerRateLimitError` |
| 15 | Benchmark đo per-run | `vnbroker_benchmark.py:117-144,151-157` | khớp — p50/p95 từ `run_latencies` |
| 16 | CACHES Redis + KEY_PREFIX | `vninvest_core/settings.py:504-511` | khớp `RedisCache`, `KEY_PREFIX='core'` |
| 17 | TESTING → LocMem | `vninvest_core/settings.py:530-535` | khớp |
| 18 | L-T01 line-ending | `docs/LESSONS/tooling-traps.md:44-64` | khớp |
| 19 | Script phụ | `scripts/check-experiment-env.mjs`, `scripts/normalize-eol.mjs` (check mặc định, `--fix` khi drift), `packages/web/scripts/check-multi-agent.mjs` | cả 3 tồn tại |
| 20 | Runbook §12.3 lệnh PW/DB/image | `docs/STAGING_VPS_RUNBOOK.md:442-471` | khớp (:453 lệnh PW, :463 image :staging) |

Nguồn ngoài repo (vnbroker): `dnse/core/http_client.py:146` không pool/không capture header; `dnse/websocket.py:482-488,672,794-796` có `rate_limit.subscriptions_max` (đã đối chiếu ở B3-subq-go bảng #16-#17).

## 2. Tiêu chí nghiệm thu (Given/When/Then)

- **AC1** Metrics unit test (key format đóng băng, patch target duy nhất):
  - Key format CUỐI CÙNG: `metrics:provider:{PROVIDER}:{domain}:{outcome}:{window}` với `window ∈ {'1m','1h'}` (TTL 60/3600). `PROVIDER` upper-case (VCI/KBS/DNSE/SSI, ngoài danh sách → `other`); `domain`/`outcome` theo enum §7.1 (ngoài enum → `other`). Key vật lý trong Redis = `core:1:` + key trên (`KEY_PREFIX='core'` + version mặc định 1, `settings.py:504-511`).
  - Given patch DUY NHẤT `market_data.provider_metrics.cache` = fake store (dict + TTL); When `record_provider_call('DNSE','intraday','success')` 1 lần rồi `flush_pending()`; Then `metrics:provider:DNSE:intraday:success:1m` = 1 VÀ `...:1h` = 1 (test dương tính counter=1, không phải 0 — L-V04); fake nhận `add(key, 0, timeout=60)`/`add(key, 0, timeout=3600)` đúng 1 lần mỗi cửa sổ; gọi lần 2 → `incr` lên 2; `add` trả False nên TTL KHÔNG bị reset.
  - Given outcome='rate_limited'/'error'/'empty'; Then key tương ứng tăng.
  - Given `record_provider_call('dnse','intraday','success')`; Then provider chuẩn hoá `DNSE`. Given domain/outcome lạ ('bogus','weird'); Then key `other`. Given provider rỗng; Then KHÔNG gọi cache (domain/outcome rỗng ⇒ `other`, không noop).
- **AC1b** Wiring tại entrypoint thật (≥2 entrypoint; chống false-green):
  - Given patch `market_data.provider_metrics.record_provider_call` (source module — adapter import lazy trong hàm); When gọi `fetch_daily_history` với quote.history mock trả DataFrame 1 dòng; Then record được gọi đúng `(provider='VCI', domain='daily', outcome='success')` — provider lấy từ source thực của attempt, không phải tham số request.
  - Given quote.history raise lỗi rate-limit; Then record `outcome='rate_limited'` VÀ `VnbrokerRateLimitError` vẫn được raise (instrumentation không đổi hành vi — `vnbroker_adapter.py:961-966`).
  - Given `_fetch_intraday_frame` chạy với DNSE frame; Then record `('DNSE','intraday','success')`; Given mọi source trả frame rỗng; Then `outcome='empty'`.
  - Given `fetch_intraday_tape` 1 lần; Then record được gọi ĐÚNG 1 lần (chỉ leaf đếm, không double count).
- **AC2** Fail-open + throttle log:
  - Given fake cache raise Exception; When `record_provider_call(...)` rồi flush; Then không raise; Given 3 lỗi liên tiếp trong cùng cửa sổ 60s; Then ĐÚNG 1 warning (throttle) chứa provider/domain/outcome/window/type lỗi và KHÔNG chứa secret.
- **AC3** Benchmark per-request (control fail-before + DNSE đúng đường + timeout):
  - (a) Control: Given mock worker trả latency per-request biết trước `[0.1,0.2,0.3,0.4,0.5]`; When `_benchmark_single_provider_concurrency(concurrency=5, runs=1)`; Then `len(request_latencies)==5`, `p50≈0.3` và `p95≈0.5` (±0.05). **RED trên code cũ:** code cũ chỉ có `run_latencies` 1 phần tử ≈ max ≈ 0.5 ⇒ p50≈0.5 ≠ 0.3 và len=1 ≠ 5 ⇒ test ĐỎ (`vnbroker_benchmark.py:117-157`).
  - (b) Timeout có sample: Given worker block trên `threading.Event` + `timeout_seconds=1, concurrency=2, runs=1`; When timeout; Then `request_latencies` có ĐÚNG 2 sample = 1.0 (timeout budget, không bias p95 thấp) và `timeout_errors=2`; sau đó release Event. Bất biến: `len(request_latencies) == runs * concurrency` trong MỌI trường hợp.
  - (c) Clock: dùng `time.monotonic` (khớp code hiện tại `:115,120,144`); test deterministic bằng mock worker, KHÔNG patch clock thật.
  - (d) DNSE label từ kết quả thật: Given mock `_fetch_intraday_frame` trả `(df, 'DNSE')`; Then leg DNSE có `label_valid=True`. Given trả `(df, 'VCI')` (DNSE bị skip do thiếu credential/fallback); Then `provider_effective='VCI'`, `label_valid=False`, KHÔNG kết luận gì về DNSE. Given trả `(empty, None)`; Then `status='CHUA_CHAY'`, `skipped_reason='no_source_available'`.
  - (e) Price-board không gán nhãn sai: Given `providers=['DNSE']`; Then row có `provider_requested='DNSE'`, `provider_effective='VCI'`, `label_valid=False` và report loại row này khỏi kết luận DNSE. Kèm integration test: patch `_load_quote_class` ghi provider được gọi thật; When `fetch_price_board_snapshots_batch([...], source='DNSE')`; Then KHÔNG hề gọi DNSE (đúng override `vnbroker_adapter.py:741-754`).
  - (f) `DEFAULT_PROVIDERS` vẫn `['KBS','VCI']`.
- **AC4** Probe evidence + snapshot + quy tắc đóng:
  - Owner probe: **coder** chạy trong cửa sổ giao dịch (09:00-15:00 ICT) trước khi đóng slice; coordinator xác nhận trong gates.md.
  - Given chạy được; Then `PROBE_REPORT.md` có kết quả (a)(b)(c) + timestamp + lệnh tái hiện. (a) header capture phụ thuộc slice vnbroker ⇒ `CHƯA XÁC MINH` + lý do + follow-up là trạng thái HỢP LỆ. (b)(c) chạy được bằng DNSE WS/quote 1 phiên ngắn.
  - Given CHƯA CHẠY; Then timestamp + lý do THẬT (không credential/không kết nối) + lệnh tái hiện + owner chạy lại phiên giao dịch kế tiếp. Khi đang trong giờ giao dịch, "ngoài giờ" KHÔNG phải lý do hợp lệ.
  - Slice được phép merge/đóng với AC4 ở trạng thái CHƯA CHẠY chỉ khi hội đủ 4 điều kiện trên (tiền lệ `ingest-vci-guard-1216/gates.md:108`).
  - `docs/evidence/dnse-measure-0120/DNSE_DOCS_SNAPSHOT.md` tồn tại với nguồn URL + ngày fetch 2026-12-17 + "chưa lưu HTML gốc".
- **AC5** Suite BE pass trên VPS Postgres + không regression baseline:
  - `market_data.tests.test_provider_metrics` (mới — gồm cả wiring AC1b)
  - `market_data.tests.test_vnbroker_benchmark`
  - `market_data.tests.test_vnbroker_adapter_circuit_fallback`
  - `market_data.tests.test_vnbroker_realtime_latest`
  - `market_data.tests.test_vnbroker_daily_history_guard`
  - Baseline pre-existing khoá thành BẢNG trong gates.md TRƯỚC khi sửa impl: `| test name | RED commit sha | exit code |` (tiền lệ `ingest-vci-guard-1216/gates.md:57-65`).
- **AC6** Verify Redis thật sau deploy:
  - `redis-cli --scan --pattern "core:1:metrics:provider:*"` (KHÔNG dùng `metrics:provider:*` — thiếu prefix); `GET core:1:metrics:provider:<P>:<domain>:<outcome>:1h`; `TTL <key>` > 0 và ≤ 3600. **CẤM `LLEN`** (counter là string ⇒ WRONGTYPE).
  - Trong giờ: gọi trực tiếp 1 entrypoint nhẹ (KHÔNG warm chunk/backfill) → metric tăng.
  - Ngoài giờ/không có Redis: ghi `CHƯA CHẠY` + lý do + timestamp + lệnh.
- **AC7** Hot path + kill-switch:
  - Given fake cache consumer block 0.5s; When 100 `record_provider_call`; Then tổng thời gian < 0.2s và không raise (caller không I/O Redis).
  - Given `PROVIDER_METRICS_ENABLED=false`; Then record không enqueue, cache không được gọi (test).
  - Given queue đầy (patch maxsize nhỏ trong test); Then put bị drop, không block, không raise.

## 3. Ước lượng thời gian

- Metrics module (queue + worker + throttle + kill-switch + enum): ~2 giờ.
- Wiring 7 entrypoint + wiring tests (AC1b): ~2 giờ.
- Benchmark refactor + control + timeout + DNSE leg: ~1.5 giờ.
- VPS RED/suite + evidence gates: ~1 giờ.
- Live probe + snapshot docs: 0.5-1 giờ (phụ thuộc phiên giao dịch).
- Tổng: ~1 ngày (không bao gồm chờ phiên probe).

## 4. SCOPE + Non-goals + LIMIT + Rollback

**SCOPE coder (được sửa):**
- `packages/core/backend/src/market_data/provider_metrics.py` (mới) — queue + worker + counter + TTL + fail-open + throttle + kill-switch.
- `packages/core/backend/src/market_data/vnbroker_adapter.py` — wiring additive tại 7 entrypoint (§7.2), không đổi logic.
- `packages/core/backend/src/market_data/vnbroker_benchmark.py` — per-request p50/p95, control, timeout sample, DNSE leg + label validity.
- `packages/core/backend/src/market_data/tests/test_provider_metrics.py` (mới) — unit AC1/AC2/AC7 + wiring AC1b.
- `packages/core/backend/src/market_data/tests/test_vnbroker_benchmark.py` — control case + timeout + label.
- `docs/evidence/dnse-measure-0120/{DNSE_DOCS_SNAPSHOT.md, PROBE_REPORT.md, gates.md, samples/}`.

**SCOPE coordinator (deny-list — CHỈ coordinator/planner, coder KHÔNG tự sửa):**
- `docs/PLAN_DNSE_MEASURE_0120.md` (file này).
- `docs/CLAIMS.md`, `docs/upgrade-standard/AUDIT_LEDGER.md`, `docs/handoffs/*`.
- Merge `--ff-only` vào `dev`, push `dev`, đóng claim.

**Optional (chỉ khi còn thời gian, không AC):**
- `packages/core/backend/src/market_data/management/commands/measure_provider_load.py` — đọc Redis pattern `core:1:metrics:provider:*` (physical key), in snapshot.

**Non-goals (KHÔNG làm):**
- Không enforce budget (S1), không circuit v2 (S2), không WS subscriber (S3), không đổi routing (S4), không đụng logic VCI/KBS.
- Không sửa vnbroker (pooling/header capture) — slice riêng repo vnbroker (directive Q4).
- Không đổi `CACHES` toàn cục (không thêm `socket_timeout` vào settings — bảo vệ hot path bằng queue, xem §7.1).
- Không backfill/warm chunk thêm; không mua gói DNSE (Q3 defer); không company/financials DNSE (F2).

**LIMIT:** tối đa 3 vòng sửa plan/code. Sau 3 vòng → blocker + dừng.

**Rollback:**
- Nhanh, không cần rebuild code: set env `PROVIDER_METRICS_ENABLED=false` cho container staging rồi restart container (kill-switch đọc mỗi call — không cần đổi code/redeploy image).
- Code: `git revert` commit instrumentation (additive, không ảnh hưởng business logic).
- Benchmark: revert `vnbroker_benchmark.py` về bản per-run cũ (không đổi hành vi runtime).
- Module: xoá file + import; Redis key tự hết hạn theo TTL (tối đa 3600s).

## 5. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/subq-savant-1.4-free#max        # rev2 — beam-contributor đã bị loại khỏi pool do rate limit
coder: opencode-go/iceman-contributor-free (highest-variant: none-available; bằng chứng model list phải ghi trong brief/ledger)
auditors: opencode/muse-ember-1.1-free#max (B3/B8), opencode/subq-savant-1.4-free#max (B3/B8) — chốt theo B4 consensus; khác slot coordinator/planner/coder
           # ràng buộc: đúng 2 slot khác nhau, khác planner (subq-savant), khác coder (iceman), không trùng slot coordinator;
           # độc lập tính theo model+provider (Owner directive 2026-12-16), không theo provider
```

Coordinator phải re-check identity thật từ system-reported trước khi chọn auditor.

## 6. Lessons áp dụng

`Lessons áp dụng: [L-002, L-M02-multi-agent, L-005, L-B01, L-B02, L-V01, L-V04, L-G02, L-M05, L-M07, L-M08, L-T01]`

Checklist tick (cite file:line):
- [ ] L-002 (`docs/LESSONS/multi-agent.md:19`): khai claim trước khi sửa — proof bằng output CAS claim thật.
- [ ] L-M02-multi-agent (`docs/LESSONS/multi-agent.md:94`): branch = `feat/dnse-measure-0120`; claim hiện có agent `dnse-measure-0120` + branch đó (điều kiện strict đạt). Claim line chỉ liệt 8 lesson → coordinator cập nhật claim khi đóng (claim là SCOPE coordinator).
- [ ] L-005 (`docs/LESSONS/multi-agent.md:55`): `git status --short` sạch + hook verify trước worktree mới.
- [ ] L-B01 (`docs/LESSONS/backend.md:6`): BE test cần Postgres thật trên VPS.
- [ ] L-B02 (`docs/LESSONS/backend.md:20`): xác nhận đường dẫn test đúng.
- [ ] L-V01 (`docs/LESSONS/verification.md:10-21`): mọi script đo phải có control case biết trước đáp án (AC3a).
- [ ] L-V04 (`docs/LESSONS/verification.md:73-86`): AC phủ định phải kèm test dương tính (AC1 ↔ AC2; AC1b wiring).
- [ ] L-G02 (`docs/LESSONS/build-gates.md:19-33`): phân biệt PASS/FAIL/CHƯA CHẠY. Plan dùng thêm `CHƯA XÁC MINH` như lớp bổ sung ngoài L-G02 (phân biệt "chưa chạy" với "chạy rồi nhưng không kết luận được" — tinh thần L-V02).
- [ ] L-M05 (`docs/LESSONS/multi-agent-2.md:6-19`): không bỏ bước test DB thật trên Docker/VPS.
- [ ] L-M07 (`docs/LESSONS/multi-agent-2.md:34-46`): waiver cần 3 đối chứng cụ thể (git ls-files --eol khớp file gốc; worktree không sửa gì thêm; dev sạch ở main tree) VÀ lý do nằm trong COMMIT BODY.
- [ ] L-M08 (`docs/LESSONS/multi-agent-2.md:48-61`): đọc runbook VPS §12 trước thí nghiệm; VPS không truy cập được → ghi CHƯA CHẠY, KHÔNG đổi sang local Docker; `docker ps` sạch sau thí nghiệm; bằng chứng VPS vào ledger.
- [ ] L-T01 (`docs/LESSONS/tooling-traps.md:44-64`): trước stage `git diff --numstat`; file append-only giữ EOL gốc; `git ls-files --eol` hỏi từng file; chạy `node scripts/normalize-eol.mjs` (+ `--fix` nếu drift) trước commit.

## 7. Cơ chế chi tiết (cho coder)

### 7.1 `market_data/provider_metrics.py` (mới) — hot-path non-blocking

Thiết kế: caller chỉ `put_nowait` vào queue bounded; MỘT daemon thread tiêu thụ và ghi Redis. Redis treo/chậm chỉ treo consumer; queue đầy thì drop metric (fail-open). Đây là cách bảo vệ hot path mà không đổi `CACHES` toàn cục.

```python
"""Redis counter metrics cho provider calls (additive, fail-open, hot-path non-blocking).

shortcut: caller chỉ enqueue (put_nowait); Redis I/O nằm ở 1 daemon thread tiêu thụ.
Queue đầy hoặc worker chết ⇒ drop metric (không block, không raise). Cần exactly-once
thì thay bằng exporter thật.
Cửa sổ = fixed window tính từ lần ghi đầu (add+incr, KHÔNG atomic, KHÔNG dóng phút);
key mồ côi không TTL có thể sống mãi (AC6 verify TTL>0 sau call đầu).
"""

import logging
import os
import queue
import threading
import time

from django.core.cache import cache

logger = logging.getLogger(__name__)

WINDOWS = (('1m', 60), ('1h', 3600))
PROVIDERS = ('VCI', 'KBS', 'DNSE', 'SSI')
DOMAINS = ('daily', 'intraday', 'intraday_tape_history', 'price_board',
           'realtime_price', 'company', 'financials')
OUTCOMES = ('success', 'empty', 'error', 'rate_limited')
_OTHER = 'other'
_QUEUE_MAX = 4096
_WARN_INTERVAL_SECONDS = 60.0

_queue: 'queue.Queue[tuple[str, str, str]]' = queue.Queue(maxsize=_QUEUE_MAX)
_worker_lock = threading.Lock()
_worker_started = False
_last_warn = 0.0


def _enabled() -> bool:
    raw = str(os.getenv('PROVIDER_METRICS_ENABLED', 'true')).strip().lower()
    return raw not in ('false', '0', 'no', 'off')


def _normalize(value, allowed) -> str:
    normalized = str(value or '').strip().lower()
    return normalized if normalized in allowed else _OTHER


def _key(provider, domain, outcome, window) -> str:
    return f'metrics:provider:{provider}:{domain}:{outcome}:{window}'


def _warn_throttled(provider, domain, outcome, window, exc) -> None:
    global _last_warn
    now = time.monotonic()
    if now - _last_warn < _WARN_INTERVAL_SECONDS:
        return
    _last_warn = now
    logger.warning(
        'provider_metrics record failed: provider=%s domain=%s outcome=%s window=%s err=%s',
        provider, domain, outcome, window, type(exc).__name__,
    )


def _write(provider, domain, outcome) -> None:
    for window, ttl in WINDOWS:
        key = _key(provider, domain, outcome, window)
        try:
            cache.add(key, 0, timeout=ttl)
            cache.incr(key)
        except Exception as exc:
            _warn_throttled(provider, domain, outcome, window, exc)


def _consume() -> None:
    while True:
        item = _queue.get()
        try:
            _write(*item)
        except Exception:
            pass  # worker không bao giờ chết
        finally:
            _queue.task_done()


def _ensure_worker() -> None:
    global _worker_started
    if _worker_started:
        return
    with _worker_lock:
        if not _worker_started:
            threading.Thread(target=_consume, name='provider-metrics', daemon=True).start()
            _worker_started = True


def record_provider_call(provider, domain, outcome) -> None:
    """Enqueue 1 sample. Không I/O, không raise, không block."""
    if not _enabled():
        return
    provider = str(provider or '').strip().upper()
    if not provider:
        return
    if provider not in PROVIDERS:
        provider = _OTHER
    domain = _normalize(domain, DOMAINS)
    outcome = _normalize(outcome, OUTCOMES)
    _ensure_worker()
    try:
        _queue.put_nowait((provider, domain, outcome))
    except queue.Full:
        pass  # drop metric, fail-open


def flush_pending(timeout: float = 2.0) -> bool:
    """Test/evidence: chờ queue rỗng. Không dùng trên hot path."""
    deadline = time.monotonic() + timeout
    while _queue.unfinished_tasks and time.monotonic() < deadline:
        time.sleep(0.01)
    return _queue.unfinished_tasks == 0
```

Ghi chú bắt buộc:
- **Key format đóng băng**: `metrics:provider:{PROVIDER}:{domain}:{outcome}:{window}`; physical Redis key = `core:1:` + key (KEY_PREFIX, version). Không còn "hoặc".
- **Patch target duy nhất**: `market_data.provider_metrics.cache`.
- **TTL semantics (O8/O12)**: fixed window từ lần ghi đầu; `incr` không reset TTL; không dóng phút/giờ; `add`+`incr` không atomic → tối đa 1 increment hiếm bị mất khi key hết hạn giữa chừng (metric-only, chấp nhận — ghi docstring). Key mồ côi không TTL: chấp nhận (shortcut comment) + AC6 assert TTL>0 sau call đầu.
- **Throttle log**: tối đa 1 warning/60s/process, không log secret.
- **Kill-switch**: `PROVIDER_METRICS_ENABLED` (default `true`), đọc mỗi call.
- **Cardinality chặn**: 5 provider × 8 domain × 5 outcome × 2 window = 400 key tối đa; TTL ngắn.

### 7.2 Wiring (additive) tại entrypoint — 7 entrypoint, leaf-only

Tại mỗi entrypoint, trong nhánh hiện có, gọi `record_provider_call` (import lazy trong hàm: `from market_data.provider_metrics import record_provider_call`). Không record ở nhánh skip (circuit open / thiếu credential = KHÔNG có call). Không đổi return/raise.

| Entrypoint | domain | provider label = | outcome mapping |
|---|---|---|---|
| `fetch_daily_history` (:863) | `daily` | `current_source` của attempt | success (rows) / empty (df rỗng) / error / rate_limited (raise `VnbrokerRateLimitError`) |
| `_fetch_intraday_frame` (:299) | `intraday` | `source` của attempt trong loop | success / empty / error / rate_limited |
| `fetch_intraday_tape_history` (:1290) | `intraday_tape_history` | `'DNSE'` (đường DNSEQuote-only) | success / empty / error / rate_limited (`DnseRateLimitError`) |
| `fetch_price_board_snapshots_batch` (:707) | `price_board` | `provider` của candidate loop (chỉ VCI/KBS) | success / empty / error / rate_limited |
| `fetch_realtime_price` (:651) | `realtime_price` | `normalized_source` | success / empty / error |
| `fetch_company_info` (:1443) | `company` | source thực | success / error |
| `fetch_company_financials` (:1520) | `financials` | source thực | success / error |

- **Coverage S0 = 7 entrypoint trên.** `fetch_intraday_tape` (:1156) KHÔNG wire riêng vì gọi leaf `_fetch_intraday_frame` (:1181) → tránh double count; domain lồng nhau KHÔNG tổng hợp được theo domain.
- Ngoài coverage S0 (không wire, ghi rõ): `fetch_intraday_ohlcv:1116`, `fetch_listing_symbols:977`, `fetch_symbol_group_members:1028`, `fetch_rss_news:1583`, `fetch_dual_write_bars:1957`, `sync_cached_symbol_groups:1826`.

### 7.3 Benchmark refactor (`vnbroker_benchmark.py`)

Hiện tại (code cũ): `run_latencies` append 1 lần/run (`:119-144`), p50/p95 tính từ `run_latencies` (`:151-157`).
Thay đổi:
1. `_timed_worker(provider, symbol, clock=time.monotonic) -> tuple[_Counter, float]`: đo quanh 1 request đơn lẻ trong `try/finally` → latency LUÔN có sample kể cả khi fetch raise (worker đã catch exception như `_run_worker_once:85-104`).
2. `_benchmark_single_provider_concurrency(..., clock=time.monotonic)`: thu `request_latencies` (mỗi future 1 sample); khi `FuturesTimeoutError`, mỗi future chưa done → append `float(timeout_seconds)` và `timeout_errors += 1`. p50/p95 CHỈ tính từ `request_latencies`; `run_latencies` giữ cho elapsed. Return dict thêm `request_latency_samples` (len).
3. Bất biến kiểm được: `len(request_latencies) == runs * concurrency` (kể cả timeout).
4. Provider label — KHÔNG lấy từ tham số:
   - Price-board: `provider_effective = requested nếu requested in _DAILY_HISTORY_ALLOWED_SOURCES (:36) else _DAILY_HISTORY_FALLBACK_SOURCE (:37)`; `label_valid = provider_effective == provider_requested`. Row `label_valid=False` bị loại khỏi mọi kết luận provider trong report.
   - Leg DNSE native: gọi `_fetch_intraday_frame(symbol, page_size)` → `(frame, source)` thật (`:299, :325-327`); `provider_effective=source`, `label_valid = (source == 'DNSE')`; `source is None` → `status='CHUA_CHAY'`, `skipped_reason='no_source_available'`. Không dùng leg này khi thiếu credential mà báo xanh: `_fetch_intraday_frame` tự skip DNSE khi thiếu credential (`:312-321`) và fallback source khác → label_valid=False.
5. Control case (L-V01): `concurrency=5, runs=1`, mock `_timed_worker` trả `[0.1,0.2,0.3,0.4,0.5]` → `len==5`, p50≈0.3, p95≈0.5 (±0.05). RED trên code cũ: `run_latencies=[~0.5]` → p50≈0.5.
6. Clock: `time.monotonic` (khớp `:115,120,144`); deterministic bằng mock worker, không patch clock thật.

### 7.4 Live In-Session Probe (evidence)

Chạy trong giờ giao dịch (09:00-15:00 ICT). Evidence `docs/evidence/dnse-measure-0120/PROBE_REPORT.md`:

- **Owner**: coder, chạy trong cửa sổ giao dịch trước khi đóng slice. Cơ chế: exec trong container staging với credential DNSE resolve từ DB qua `_resolve_dnse_realtime_credentials()` (`vnbroker_adapter.py:239-263`, không log secret) hoặc script ngắn dùng vnbroker DNSE WS/quote. Ghi lệnh chính xác + thời điểm.

(a) Quota DNSE tính theo api_key hay account/user:
- Cần capture `X-RateLimit-Limit/Remaining/Reset` phía vnbroker (`http_client.py:146` chưa capture) ⇒ phụ thuộc slice vnbroker riêng. Nếu chưa capture được: ghi `CHƯA XÁC MINH` + lý do + follow-up. Nếu raw REST probe được trong S0 (có credential, ghi snippet vào report) thì ghi 2 lần gọi liên tiếp + header; không thấy header → CHƯA XÁC MINH.
- Nếu chỉ có 1 api_key: ghi `CHƯA XÁC MINH` cho phần so 2 key.

(b) Live `auth_success.rate_limit.subscriptions_max`:
- Kết nối DNSE WS 1 phiên NGẮN (1 connection, đóng ngay sau khi lấy số; ≤10 conn/user theo strategy plan `:76`), ghi `subscriptions_max` (qua `ws.rate_limit`, vnbroker `websocket.py:794-796`) + đơn vị channel hay symbol×channel. Không chạy được → `CHƯA CHẠY` + lý do.

(c) Payload thật các kênh tick, tick_extra, top_price (qtty), ohlc, ohlc_closed, foreign, market_index, session:
- Lưu mẫu vào `docs/evidence/dnse-measure-0120/samples/` (vd `tick.sample.json`), mỗi mẫu có timestamp + channel + field list.
- **Scrub allowlist**: giữ CHỈ field market data theo channel (danh sách chính xác coder chốt từ payload đầu tiên và ghi vào PROBE_REPORT.md); XOÁ mọi field khác. Riêng `auth_success`: chỉ giữ `subscriptions_max` (số, có thể cả rate_limit numbers) — XOÁ account/session/user id.
- **Scan trước commit evidence**:
  `git diff --cached -- docs/evidence/dnse-measure-0120 | grep -Ei '(api[_-]?key|secret|token|authorization|bearer|password|session[_-]?id|account[_-]?id|user[_-]?id)'` phải rỗng (dòng mô tả allowlist trong .md được review tay và ghi lý do).

Ngoài giờ/không kết nối: `CHƯA CHẠY` + timestamp + lý do thật + lệnh tái hiện (L-G02) + owner chạy lại phiên kế tiếp. Trong giờ giao dịch, "ngoài giờ" không phải lý do hợp lệ.

### 7.5 DNSE Docs Snapshot (`docs/evidence/dnse-measure-0120/DNSE_DOCS_SNAPSHOT.md`)

Nội dung (từ strategy plan §4, coordinator fetch 2026-12-17):
- Nguồn URL: `developers.dnse.com.vn/docs/guide/ratelimits`, `developers.dnse.com.vn/docs/guide/market-data/connect`.
- Ngày fetch: 2026-12-17. Ghi rõ "chưa lưu HTML gốc".
- Rate limits: OHLC 50k/h · 100k/ngày; trades/quotes/foreign 10k/h; session/index 1k/h; working dates 100/h; instruments 1k/h; Volume profile/bid-ask/expected price 10k/h.
- Header `X-RateLimit-Limit/Remaining/Reset`; 429 rate; 403 quota ngày (OA-401).
- WS base `wss://ws-openapi.dnse.com.vn`: ≤8h conn, ping/pong 3 phút, ≤10 conn/user, subscriptions_max live báo 100 (mâu thuẫn doc 200). Kênh list.

### 7.6 Vnbroker-side follow-up (slice riêng)

Pooling `requests.Session()` + capture `X-RateLimit-*`/`Retry-After` ở `dnse/core/http_client.py:146` và heartbeat deadline + `qtty` ở `dnse/websocket.py` là slice riêng repo vnbroker, không code trong slice này. Probe (a) phụ thuộc slice này → `CHƯA XÁC MINH` nếu chưa có.

### 7.7 CLI optional `measure_provider_load`

Management command đọc pattern physical `core:1:metrics:provider:*` (hoặc dùng `cache` API nếu liệt kê được) và in snapshot provider/domain/outcome + count per window + timestamp. Không bắt buộc AC.

## 8. Task breakdown cho coder

### 8.1 Quy trình VPS staging (RED → implement → XANH)

Thứ tự BẮT BUỘC (tiền lệ `ingest-vci-guard-1216/gates.md:11-14`, `intraday-vci-first-1216/gates.md:5,10-14`): **viết test trước → commit test-only → push → RED trên VPS → mới implement**.

1. Trước khi commit bất kỳ: `node scripts/normalize-eol.mjs` (drift → `node scripts/normalize-eol.mjs --fix`) + `git diff --numstat` kiểm line-ending (L-T01).
2. Push nhánh: `git push origin feat/dnse-measure-0120`. Waiver `SKIP_PRE_PUSH_GATE=1` **CHỈ cho push nhánh** (không áp cho push merge/dev), chỉ khi pre-push đỏ do môi trường: đo 3 lần + 3 đối chứng (git ls-files --eol khớp file gốc; worktree không sửa gì thêm; dev sạch ở main tree) + **lý do trong COMMIT BODY** (L-M07); mọi gate bị bỏ qua liệt kê `CHƯA CHẠY` trong gates.md (L-G02).
3. Trên VPS:
```bash
# 3a. Worktree tạm (KHÔNG checkout đè /opt/vninvest)
cd /opt/vninvest && git fetch origin feat/dnse-measure-0120 \
  && git worktree add /tmp/wt-dnse-measure-0120 origin/feat/dnse-measure-0120

# 3b. PW (KHÔNG in ra) + DB tạm (runbook §12.3, STAGING_VPS_RUNBOOK.md:452-455)
PW=$(grep -E '^CORE_DB_PASSWORD=' /opt/vninvest/compose.staging.env | cut -d= -f2-)
docker exec vninvest-core-db psql -U vninvest -d vninvest_core -c "CREATE DATABASE dnse_measure_0120;"

# 3c. Image: xác nhận tag tồn tại trước khi chạy
docker image ls vninvest-core-api
```
4. Chạy suite (lần 1 = RED trên code cũ với test mới; lần 2 = XANH sau implement):
```bash
docker run --rm --network vninvest-staging_vninvest_network \
  -v /tmp/wt-dnse-measure-0120/packages/core/backend:/app \
  -e CORE_DATABASE_URL="postgresql://vninvest:${PW}@vninvest-core-db:5432/dnse_measure_0120" \
  -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:cutover \
  manage.py test market_data.tests.test_provider_metrics market_data.tests.test_vnbroker_benchmark market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_daily_history_guard --noinput
```
   - **Image**: `vninvest-core-api:cutover` theo tiền lệ gần nhất (`ingest-vci-guard-1216/gates.md:27` ghi rõ "(KHÔNG :staging)"; `intraday-vci-first-1216/gates.md:8`; `intraday-dnse-rt-1217/gates.md:25`). Runbook §12.3 (`STAGING_VPS_RUNBOOK.md:463`) ghi `:staging`; nếu VPS chỉ có `:staging` thì ghi lý do chuyển vào gates.md (deps không đổi — runbook `:473-475`). Tag tồn tại trên VPS: **CHƯA XÁC MINH từ checkout này** (B3 chỉ đọc) — coder xác nhận bằng `docker image ls` trước lần chạy đầu.
   - **RED** = chạy test MỚI trên code CŨ trong worktree VPS tạm (commit test-only đã push). Ghi vào gates.md BẢNG baseline TRƯỚC khi implement: `| test name | RED commit sha | exit code |`. ImportError của module mới là RED hợp lệ nhưng phải ghi từng test fail (không chỉ 1 dòng tổng).
5. Teardown (BẮT BUỘC kể cả khi test đỏ):
```bash
docker exec vninvest-core-db psql -U vninvest -d vninvest_core -c "DROP DATABASE IF EXISTS dnse_measure_0120 WITH (FORCE);"
docker exec vninvest-core-db psql -U vninvest -d vninvest_core -c "DROP DATABASE IF EXISTS test_dnse_measure_0120 WITH (FORCE);"
cd /opt/vninvest && git worktree remove --force /tmp/wt-dnse-measure-0120 && git worktree prune
docker ps -a | grep dnse_measure_0120   # phải rỗng
```
   (Django test runner tạo thêm DB `test_dnse_measure_0120`; nếu lần chạy bị cắt giữa chừng phải dọn cả hai tên.)

Test cụ thể:
- `market_data/tests/test_provider_metrics.py` (mới):
  - `test_record_provider_call_increments_both_windows` (AC1)
  - `test_record_provider_call_second_call_no_ttl_reset` (AC1)
  - `test_record_provider_call_fail_open` (AC2)
  - `test_record_provider_call_warning_throttled` (AC2)
  - `test_record_provider_call_rate_limited_outcome`, `..._empty_outcome` (AC1)
  - `test_record_provider_call_enum_normalization` (O9/O11)
  - `test_record_provider_call_empty_provider_noop` (AC1)
  - `test_kill_switch_disabled_no_cache` (AC7)
  - `test_hot_path_non_blocking` (AC7 — fake cache block bằng Event, KHÔNG sleep)
  - `test_queue_full_drops_without_raise` (AC7)
  - Wiring AC1b: `test_wiring_daily_success`, `test_wiring_daily_rate_limited_still_raises`, `test_wiring_intraday_frame_success`, `test_wiring_intraday_frame_empty`, `test_wiring_intraday_tape_no_double_count`
  - Teardown mỗi test: `flush_pending()` với fake cache lành.
- `market_data/tests/test_vnbroker_benchmark.py` (cập nhật):
  - `test_control_case_known_latency_per_request` (concurrency=5, runs=1)
  - `test_timeout_records_latency_sample`
  - `test_dnse_leg_label_from_actual_source` (DNSE / VCI / None)
  - `test_price_board_dnse_request_is_labeled_invalid`
  - Giữ `test_run_price_board_provider_benchmark_builds_cached_report`.

### 8.2 Gates
- BE suite trên VPS Postgres (§8.1) exit 0.
- `python manage.py check` exit 0.
- `makemigrations --check --dry-run` exit 0.
- `node scripts/check-experiment-env.mjs` exit 0.
- `node scripts/normalize-eol.mjs` exit 0 (drift → `--fix` rồi commit lại; không drift mới PASS).
- `node packages/web/scripts/check-multi-agent.mjs` exit 0 (đã xác nhận tồn tại).
- `git diff --numstat` sanity trước mỗi commit (L-T01).

### 8.3 Deploy sau merge
- Merge `--ff-only` vào `dev` + push `dev`: **KHÔNG áp waiver `SKIP_PRE_PUSH_GATE` cho merge push**. Nếu gate đỏ: xử lý thật; bất khả kháng thì coordinator duyệt bằng văn bản, ghi lý do trong gates.md + commit body.
- Deploy staging: `bash scripts/deploy-staging.sh` rồi `--verify`.
- Ops guardrails §5 strategy plan: không enqueue backfill thêm; kiểm in-flight trước.
- Kill-switch khi phát hiện bất thường: set `PROVIDER_METRICS_ENABLED=false` cho container staging rồi restart container (không rebuild code).

### 8.4 Verify sau deploy
- `redis-cli --scan --pattern "core:1:metrics:provider:*"` thấy key; `GET <key>` trả count; `TTL <key>` > 0 (KHÔNG `LLEN`).
- Trong giờ: gọi TRỰC TIẾP 1 entrypoint nhẹ trong container staging, ví dụ
  `docker exec <api-container> python -c "from market_data.vnbroker_adapter import fetch_realtime_price; fetch_realtime_price('HPG')"`
  → metric tăng. **KHÔNG warm chunk/backfill** (mâu thuẫn guardrail §8.3 — đã bỏ phương án warm chunk).
- Ngoài giờ: `CHƯA CHẠY` + lý do + timestamp + lệnh phân biệt.

## 9. Rủi ro / câu hỏi mở

1. Cache backend: **đã có đáp án** — `RedisCache` + `KEY_PREFIX='core'` (`settings.py:504-511`); AC6 dùng physical key `core:1:...`. `TESTING` chuyển LocMem (`:530-535`) ⇒ unit test dùng fake cache; AC6 là kiểm Redis thật DUY NHẤT.
2. vnbroker-side header capture chưa có → probe (a) `CHƯA XÁC MINH` cho đến slice vnbroker riêng.
3. WS `subscriptions_max` live báo 100 vs doc 200 → probe (b) xác nhận; không chạy được → `CHƯA CHẠY`.
4. DNSE benchmark leg (`_fetch_intraday_frame`) có thể fallback VCI khi thiếu credential → `label_valid=False`, không kết luận DNSE. Số đo DNSE chính thức vẫn ở S4.
5. Hot path: queue drop được chấp nhận (metric best-effort); Redis treo chỉ treo consumer thread, caller không bị block. Worker chết im lặng = mất metric (đã ghi shortcut comment).
6. Fixed window + add/incr không atomic: mất tối đa 1 increment khi key hết hạn giữa chừng; key mồ côi không TTL là giới hạn đã ghi nhận (AC6 kiểm TTL>0).
7. Cardinality ~400 key tối đa, TTL 60/3600s.
8. Secret handling: wrapper chỉ nhận provider/domain/outcome, không secret; log không chứa secret; probe scrub allowlist §7.4.

**Câu hỏi mở cho Owner:**
- Có cần CLI `measure_provider_load` trong slice này hay để S9?

## Definition of Done

- [ ] AC1-AC7 theo §2 (AC4 được phép CHƯA CHẠY theo quy tắc §7.4).
- [ ] RED evidence (test-only commit + bảng baseline trong gates.md) TRƯỚC khi implement.
- [ ] BE suite pass trên VPS Postgres; không regression.
- [ ] Merge `--ff-only` vào `dev`, push `dev` (không waiver cho merge push).
- [ ] Ledger entry + handoff ghi theo Rule 19.
- [ ] Evidence `docs/evidence/dnse-measure-0120/` với commit sha, exit code từng cổng, AC pass/fail (`CHƯA CHẠY` nếu chưa verify).
- [ ] Claim close (status done) sau merge.
- [ ] `DNSE_DOCS_SNAPSHOT.md` tồn tại với nguồn + ngày fetch + "chưa lưu HTML gốc".
- [ ] Probe report có kết quả hoặc `CHƯA CHẠY` đủ 4 điều kiện §7.4 (timestamp + lý do + lệnh + owner phiên sau).
- [ ] Kill-switch `PROVIDER_METRICS_ENABLED` có test; EOL normalized.