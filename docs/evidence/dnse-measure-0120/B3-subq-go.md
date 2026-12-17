# B3 AUDIT VERDICT - DNSE-MEASURE-0120 (subq-go)

- Auditor: `opencode-go/subq-savant-1.4-free` (slot khai trong plan §5: `opencode/subq-savant-1.4-free#max` - provider label lech voi provider he thong bao; coordinator phai re-check identity that)
- Doi tuong audit: `docs/PLAN_DNSE_MEASURE_0120.md` @ `e819febb5` (commit plan). HEAD luc audit: `4eb37b883` (branch da co them commit verdict cua slot auditor kia - KHONG doc noi dung)
- Branch: `feat/dnse-measure-0120` · Claim: `DNSE-MEASURE-0120` in-progress (claim:heartbeat exit 0 dau phien)
- Ngay: 2026-12-17, ~14:5x ICT (trong gio giao dich 09:00-15:00)
- Che do: chi doc + viet verdict. Khong chay test (chua co code moi).

## Verdict: NEED_REVISION

Plan dung huong tong the (instrumentation additive, probe trung thuc, snapshot co nguon), nhung con **O1-O4 [MAJOR]** va **O5-O13 [MINOR]**: control case benchmark khong fail-before, nhan DNSE trong benchmark do nham provider, lenh verify AC6 khong the khop key that, va khong co test cho phan wiring. Can planner sua plan roi audit lai.

Blocker: 0 · Major: 4 · Minor: 9.

## Bang kiem chung citation (tu mo doc tai HEAD audit)

| # | Plan noi | File:line that | Ket qua |
|---|---|---|---|
| 1 | fetch_daily_history entrypoint | `market_data/vnbroker_adapter.py:863` | KHOP |
| 2 | _fetch_intraday_frame | `vnbroker_adapter.py:299` | KHOP |
| 3 | fetch_price_board_snapshots_batch | `vnbroker_adapter.py:707` | KHOP |
| 4 | fetch_realtime_price | `vnbroker_adapter.py:651` | KHOP |
| 5 | fetch_intraday_tape_history | `vnbroker_adapter.py:1290` | KHOP |
| 6 | fetch_company_info | `vnbroker_adapter.py:1443` | KHOP |
| 7 | fetch_company_financials | `vnbroker_adapter.py:1520` | KHOP |
| 8 | fetch_intraday_tape | `vnbroker_adapter.py:1156` | KHOP |
| 9 | benchmark DEFAULT_PROVIDERS = KBS,VCI | `vnbroker_benchmark.py:18` | KHOP |
| 10 | cache import | `vnbroker_adapter.py:18` (`from django.core.cache import cache`) | KHOP |
| 11 | tests benchmark | `market_data/tests/test_vnbroker_benchmark.py` | KHOP (ton tai) |
| 12 | latency do per-run (batch) `:119-145` | `vnbroker_benchmark.py:117,119-144`; p50/p95 tinh tu `run_latencies` `:151-157` | KHOP |
| 13 | pattern try/except `:303-319` | `vnbroker_benchmark.py:303-319` (get/set latest report) | KHOP |
| 14 | SUPPORTED_PROVIDERS co DNSE | `vnbroker_benchmark.py:20` | KHOP |
| 15 | 11 lesson IDs | `docs/LESSONS/{multi-agent.md:19,55,94; backend.md:6,20; verification.md:10,73; build-gates.md:19; multi-agent-2.md:6,34,48}` | KHOP (dung heading tung muc) |
| 16 | vnbroker `dnse/core/http_client.py:146` | `vnbroker/connector/dnse/core/http_client.py:146` (`requests.request`, khong pool, khong bat header response) | KHOP (path viet tat, file that) |
| 17 | `auth_success.rate_limit.subscriptions_max` | vnbroker `connector/dnse/websocket.py:482-488` (luu `_rate_limit`), `:672` (dung limit), property `:794-796` | KHOP - probe (b) kha thi qua `ws.rate_limit` |
| 18 | PLAN_INTRADAY_DNSE_RT_1217 §2 AC7 pattern | `docs/PLAN_INTRADAY_DNSE_RT_1217.md:76-78` | KHOP |
| 19 | runbook §12.3 | `docs/STAGING_VPS_RUNBOOK.md:442-471`; lenh §8.1 khop mount/entrypoint/DB URL `--noinput` | KHOP |
| 20 | snapshot tu strategy plan §4 | `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md:62-76` (so lieu 50k/h, 10k/h, 1k/h, header, WS) | KHOP |
| 21 | Cache backend staging co phai Redis? (§9.1) | `vninvest_core/settings.py:504-511` = `django.core.cache.backends.redis.RedisCache`, `KEY_PREFIX='core'`; TESTING → LocMem `:530-535` | DA CO DAP AN trong code - nhung KEY_PREFIX lam AC6 sai (O3) |
| 22 | `packages/web/scripts/check-multi-agent.mjs` "neu repo co" | ton tai | KHOP |
| 23 | AC5 test labels | ca 4 file cu ton tai trong `market_data/tests/` + `test_provider_metrics` la file moi | KHOP |

## Diem plan dung can giu

1. Instrumentation additive + rollback cu the (`plan:105-108`): revert wrapper la xong, khong doi routing/business logic.
2. AC2 fail-open co assert warning log khong secret; AC1 kem test duong tinh (L-V04).
3. Control case benchmark co chu dich (L-V01) va §7.3 tach `_timed_worker` de test deterministic - dung huong, chi can sua de that su phan biet (O1).
4. Probe xu ly ngoai gio bang `CHUA CHAY` + timestamp + lenh phan biet (`plan:229`) - dung L-G02.
5. Snapshot docs co URL + ngay fetch + "chua luu HTML goc" (`plan:231-239`).
6. Non-goals dung: khong lan S1/S2/S3/S4, khong sua vnbroker (`plan:97-101`).
7. Identity du 4 dong (§5) + lessons checklist tro dung file that (§6).
8. §8.1 lenh VPS khop runbook §12.3 tung tham so (network, mount, entrypoint, DB tam, teardown).

## Tra loi cau hoi trong tam

1. **Citation co khop khong?** Khop 100% tai HEAD audit - ke ca file ngoai repo vnbroker (`http_client.py:146`) va `subscriptions_max` (`websocket.py:482-488,672,794`). Xem bang tren.
2. **Thiet ke counter:** race `add`+`incr` khong lam mat tang thong thuong (O8 - chi mat 1 increment hiem khi key het han giua chung); TTL 60s/3600s dung cua so nhung la fixed-window tu lan ghi dau, khong troi, khong dong phut; cardinality dong trong thuc te vi call site dung literal (~256 key toi da) nhung khong validate enum (O9); fail-open che exception tot, nhung khong bao ve Redis treo (O5); khong doi business logic - kha thi, nhung thieu test wiring (O4).
3. **Benchmark per-request:** sua dung cho (`_run_worker_once:85-104`, `_benchmark_single_provider_concurrency:107-175`), nhung control `concurrency=1` khong fail-before (O1); DNSE khong can credential vi bi override sang VCI - do nham provider (O2); timeout khong vao percentile (O1).
4. **Live probe:** kha thi - (b) `ws.rate_limit` co that (vnbroker `websocket.py:794-796`), (c) moi channel alias deu ton tai (`:110-125`), can credential qua `_resolve_dnse_realtime_credentials` (`vnbroker_adapter.py:239-263`, khong log secret); (a) header capture chua co (vnbroker `http_client.py:146-152`) - `CHUA XAC MINH` dung tinh than. **Bay gio la 14:5x ICT trong gio giao dich**, nen "CHUA CHAY vi ngoai gio" KHONG con la ly do hop le trong phien nay; neu khong chay duoc phai ghi ly do that (khong ket noi/khong credential). Scrub mau can allowlist (O11).
5. **AC1-AC6 do duoc?** AC1/AC2 do duoc (nhung key format mo ho O6, khong test wiring O4); AC3 do duoc nhung control khong do (O1) va nhan DNSE sai (O2); AC4 do duoc (trong gio); AC5 do duoc (runbook §12.3); AC6 lenh sai (O3), thieu TTL (O13). Fail-before: AC1/AC2 that su DO tren code cu (module moi → ImportError), AC3 KHONG DO voi concurrency=1 (O1).
6. **SCOPE/non-goals:** dung huong, khong lan S1/S2/S3/S4; lessons checklist tro dung 11 file:line that; claim line `docs/CLAIMS.md:2203` chi liet 8 lessons (plan §6 co 11 - thieu L-M05/L-M07/L-M08, nho). SCOPE shared file can tach coordinator (O12).

## Objections

### O1 [MAJOR] Control case benchmark khong phan biet per-request vs per-batch (khong fail-before)
- Bang chung: `vnbroker_benchmark.py:107-157` - `run_latencies` append 1 lan/run (`:144`), p50/p95 tinh tu `run_latencies` (`:151-157`). Plan AC3 (`plan:59`) dung `concurrency=1, runs=5` voi latency [0.1..0.5]: moi run chi co 1 request nen run-latency == request-latency → test p50≈0.3/p95≈0.5 se XANH tren code CU, khong chung minh thay doi (L-V01/L-V04, `docs/LESSONS/verification.md:10-21,73-86`).
- Phu: future timeout/exception khong sinh latency sample (chi merge counter `:124-140`) → p95 tinh tren mau thieu (bias thap) khi co timeout.
- De xuat: control dung `concurrency=5, runs=1` (multiset [0.1..0.5] → p50=0.3; code cu chi co 1 run-latency ≈ 0.5 → p50=0.5 → DO). Assert them `len(request_latencies)==runs*concurrency` va dinh nghia timeout co vao percentile (hoac ghi ro loai).

### O2 [MAJOR] Benchmark provider='DNSE' do nham VCI/KBS nhung bao cao nhan DNSE
- Bang chung: `fetch_price_board_snapshot` (`vnbroker_adapter.py:834-860`) → `fetch_price_board_snapshots_batch`; tai `:741-754` realtime price board chi VCI/KBS, source DNSE bi override ve `_DAILY_HISTORY_FALLBACK_SOURCE` (VCI), candidates = [VCI, KBS]. `_SUPPORTED_PROVIDER_SOURCES` co DNSE (`:35`) nen `_resolve_realtime_source('DNSE')` tra DNSE (`:431-445`) roi bi override. Plan §7.3 muc 3 (`plan:212`) noi "se fail gracefully" - sai: no chay VCI binh thuong va tra so lieu VCI. AC3 (`plan:61`) "DNSE xuat hien trong results" xanh gia vi result gan nhan `provider` tu tham so, khong tu provider thuc goi.
- Tac dong: so do DNSE la so VCI - dung loai loi L-V01 "phep do sai van trong hop ly".
- De xuat: (a) ghi `effective_source`/`skipped_reason` vao result va AC assert no; hoac (b) bo DNSE khoi benchmark S0 voi ly do ro rang (price board khong dung DNSE - `:741-749`) va do DNSE o ban do khac khi co key (intraday); khong duoc de nhan DNSE tren so lieu VCI.

### O3 [MAJOR] Lenh verify AC6 khong the khop key that + LLEN sai kieu du lieu
- Bang chung: `vninvest_core/settings.py:504-511` `CACHES.default.KEY_PREFIX='core'` (Django RedisCache con them version mac dinh 1) → key that dang `core:1:metrics:provider:...`; `plan:73` va `plan:292` dung `redis-cli --scan --pattern "metrics:provider:*"` → khong bao gio match. Counter la string integer (`cache.incr`) → `LLEN` bao WRONGTYPE, chi `GET`/`TTL` dung.
- Tac dong: AC6 co the bi ket luan "khong co metric" gia hoac phai mo pattern rong moi thay - khong trung thuc.
- De xuat: pattern `*metrics:provider:*` (hoac `core:1:metrics:provider:*`), verify bang `GET` + `TTL`; dong luon cau hoi mo §9.1 (backend la RedisCache, da doc trong code) va ghi prefix vao evidence.

### O4 [MAJOR] Khong co test cho phan wiring tai entrypoint - chi test wrapper
- Bang chung: AC1 (`plan:52-55`) va danh sach test §8.1 (`plan:270-275`) deu goi truc tiep `record_provider_call(...)`; khong test nao chung minh `vnbroker_adapter.py` that su goi wrapper o cac nhanh success/empty/error/rate_limited. Coder co the khong wire gi ma van xanh het test.
- Tac dong: S0 la slice do luong; metric rong ma suite xanh la false green (L-V04).
- De xuat: them ≥1 test wiring cho moi ho outcome (mock quote/history raise 429 → assert record `rate_limited`; tra rong → `empty`; co du lieu → `success`) va 1 test khang dinh instrumentation khong doi return/raise (vi du fetch_daily_history rate-limited van raise VnbrokerRateLimitError nhu `vnbroker_adapter.py:963-966`).

### O5 [MINOR] Fail-open chi che exception, khong che Redis cham/treo; log co the flood
- Bang chung: `plan:165-175` goi dong bo `cache.add`/`cache.incr` tren hot path; `CACHES` khong co `OPTIONS` socket timeout (`vninvest_core/settings.py:504-511`, redis-py mac dinh socket_timeout=None). Plan chi ghi risk latency >5% (`plan:302`).
- Tac dong: Redis treo (khong phai down) co the giu request lau; moi failure log 2 warning/request.
- De xuat: ghi ro gioi han "fail-open = khong raise, khong bao gio la zero-latency"; can nhac `OPTIONS {'socket_timeout': 0.2, 'socket_connect_timeout': 0.2}` hoac do overhead trong benchmark; throttle warning neu Redis down lau.

### O6 [MINOR] AC1 key format mau thuan voi §7.1
- Bang chung: AC1 (`plan:53`) assert key `metrics:provider:DNSE:intraday:success`, §7.1 (`plan:155-156`) lai co suffix `:1m`/`:1h`, va `plan:179` noi chap nhan ca hai. Test viet theo AC1 se do du code dung.
- De xuat: chot 1 format (khuyen nghi co suffix cua so) va sua AC1 theo.

### O7 [MINOR] Double count giua entrypoint long nhau
- Bang chung: `fetch_intraday_tape` (`vnbroker_adapter.py:1156-1197`) goi `_fetch_intraday_frame` (`:1181`); ca hai deu nam trong bang wiring (`plan:195-196`) → 1 request upstream tang ca `intraday` va `intraday_tape`. Tong theo domain khong cong duoc.
- De xuat: chi wire o muc la thap nhat (leaf) hoac ghi ro "domain long nhau, khong tong hop".

### O8 [MINOR] TTL cua so la fixed-window tu lan ghi dau; add+incr khong atomic
- Bang chung: `plan:169-172` `add(key,0,ttl)` + `incr` - TTL khong troi, khong dong phut; neu key ton tai khong TTL (du lieu cu/Redis persistence) thi `add` tra False va TTL khong bao gio duoc dat lai → key song mai. Race: key het han giua add va incr → mat 1 increment + warning.
- De xuat: ghi ro y nghia cua so; `cache.touch(key, ttl)` hoac set TTL khi incr dau; chap nhan mat increment (metric) nhung ghi trong docstring.

### O9 [MINOR] Enum domain/outcome khong dong, provider khong validate
- Bang chung: `plan:160-163` chi strip/upper/lower; khong co hang so enum. Hien tai call site dung literal nen cardinality dong (~4 provider x 8 domain x 4 outcome x 2 = 256), nhung typo 1 lan la sinh key moi vinh vien (cho toi TTL).
- De xuat: constants tuple `DOMAINS`, `OUTCOMES` + normalize ve gia tri ngoai le.

### O10 [MINOR] So entrypoint khong nhat quan + coverage la subset chua khai
- Bang chung: §1 liet ke 8 (ke ca company/financials), §3 (`plan:77`) noi "7 entrypoint", bang §7.2 co 8 dong. Adapter con entrypoint khac khong duoc wire: `fetch_intraday_ohlcv:1116`, `fetch_listing_symbols:977`, `fetch_symbol_group_members:1028`, `fetch_rss_news:1583`, `fetch_dual_write_bars:1957`, `sync_cached_symbol_groups:1826`.
- De xuat: sua "7" thanh 8 va ghi ro "coverage S0 = 8 entrypoint nay; cac entrypoint khac khong dem" (hoac bo sung).

### O11 [MINOR] Probe samples: chua co allowlist field / buoc quet truoc commit
- Bang chung: `plan:227` noi "JSON scrubbed, khong token/api key" nhung khong dinh nghia field nao duoc phep, khong co lenh scan. Payload WS that co the chua account/session id.
- De xuat: allowlist field theo channel (vi du tick: T, symbol, price, volume, time...), cat moi field khac; chay scan secret tren `git diff --cached` truoc commit evidence.

### O12 [MINOR] SCOPE liet ke file shared deny-list khong ghi ro chi coordinator
- Bang chung: `plan:92` co `docs/CLAIMS.md`, `AUDIT_LEDGER.md`, handoff trong SCOPE; theo AGENTS cac file nay la deny-list chi coordinator. Coder doc SCOPE co the tu sua.
- De xuat: tach "SCOPE coder" vs "SCOPE coordinator".

### O13 [MINOR] Thieu AC cho TTL va overhead
- Bang chung: AC6 chi GET/LLEN (`plan:73`), khong assert TTL >0; khong AC do overhead instrumentation (metrics tru tren hot path - `plan:302` chi la risk).
- De xuat: them assert `TTL` sau call dau; neu muon chan regression latency thi them 1 phep do overhead trong evidence (khong bat buoc neu Owner waive).

## Gates

Khong chay test/benchmark/gate trong vong B3 nay: day la audit plan read-only, chua co code moi. Trang thai: **CHUA CHAY** - ly do: audit plan, khong implement (L-G02). Khi coder xong, AC5 phai chay tren VPS Postgres theo runbook §12.3 va `gate:slice` phai exit 0 truoc khi merge.
