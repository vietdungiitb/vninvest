# B3 Verdict vong 2 - DNSE-MEASURE-0120 (S0, ghe muse)

> Rule doc lap provider/slot (Owner 2026-12-16): auditor vong nay = `opencode/muse-ember-1.1-free#max`; coordinator = `opencode-go/muse-ember-1.1-free`; planner vong nay = `opencode-go/subq-savant-1.4-free#max` (beam-contributor bi Owner loai khoi pool do rate limit); coder du kien = `opencode-go/iceman-contributor-free` (highest-variant: none-available, bang chung phai ghi trong brief/ledger); auditor con lai = `opencode/subq-savant-1.4-free#max`. Doc lap tinh theo model+provider slot: moi slot khac slot coordinator/planner/coder va khac nhau; cung family o provider khac duoc chap nhan theo rule slot hien hanh.

- Doi tuong audited: `docs/PLAN_DNSE_MEASURE_0120.md` @ HEAD `f59ea648e` (plan goc `e819febb5` + revision vong 1), branch `feat/dnse-measure-0120`.
- Dau phien: `npm run claim:heartbeat -- --slice DNSE-MEASURE-0120` exit 0.
- Da doc verdict vong 1 cua chinh ghe nay (`B3-muse.md` @ `4eb37b883`: O1-O6 + m1-m4) va verdict slot kia (`B3-subq-go.md` @ `7c745b806`). KHONG doc verdict vong 2 cua slot kia truoc khi chot.
- Pham vi: chi doc + viet verdict; khong sua plan/source. Moi danh gia deu tu mo file:line trong worktree nay.

## Verdict: AGREE + reservation

Blocker: 0 - Major: 0 (theo danh muc cua ghe nay). O1-O6 + m1-m4 cua vong 1 deu da dong dung huong va du bang chung; cac objection con lai la findings MOI do revision tao ra o muc Minor/process (R1-R6), gan owner + stage dong o muc cuoi. R1 va R6 coordinator dong o B4 truoc claim/code; R2-R5 coder dong o B6, B8 re-audit verify truoc merge. Neu B8 thay R1/R4 chua dong ma van lam sai label DNSE/recommendation thi nang len Major luc do.

## Bang dong/mo tung objection vong 1 (ghe muse)

| # | Trang thai vong 2 | Bang chung plan rev2 | Bang chung code tu mo |
|---|---|---|---|
| O1 | DONG (core) + R1 | AC3(d) plan:83; AC3(e) plan:84; 7.3 plan:336-338 | Adapter override DNSE->VCI `vnbroker_adapter.py:741-754`; `_fetch_intraday_frame` tra source that `:299,325-327`, skip DNSE thieu credential `:312-321`, `(empty, None)` `:337` |
| O2 | DONG | Key dong bang plan:68,305; AC6 plan:100; patch duy nhat plan:69,306; lazy import 7.2 plan:314; TTL semantics plan:307 | `settings.py:504-511` RedisCache + `KEY_PREFIX='core'`, khong co `VERSION` trong block -> physical `core:1:`; snippet add/incr plan:251-252 |
| O3 | DONG | Thu tu RED plan:384; PW/CREATE plan:395-396; worktree plan:391-392; image `:cutover` plan:399,406,409; bang baseline plan:98,410; teardown plan:413-416 | Runbook `STAGING_VPS_RUNBOOK.md:449-455,463`; tien le `ingest-vci-guard-1216/gates.md:27,57-65,116` |
| O4 | DONG | AC7 plan:103-106; queue+worker plan:184,215,278-293; throttle plan:213,235-244; kill-switch plan:221-223,309; rollback plan:144 | `settings.py:504-511` khong co socket timeout OPTIONS -> queue bao ve caller, Redis treo chi treo consumer (plan:138,469) |
| O5 | DONG | Owner/co che plan:87,346; allowlist+scan plan:357-359; closure plan:89-90,487; probe (a) plan:88,349-350; (b) plan:353 | `_resolve_dnse_realtime_credentials` `vnbroker_adapter.py:239-263` khong log secret |
| O6 | DONG | Waiver chi push nhanh plan:387; merge khong waiver plan:451; 3 doi chung + commit body plan:387 | L-M07 `multi-agent-2.md:39-45`; tien le `ingest-vci-guard-1216/gates.md:19-20` |
| m1 | DONG + R2/R3 | Clock `time.monotonic` plan:82,340; timeout sample plan:81,334; invariant plan:335 | Clock cu `vnbroker_benchmark.py:115,120,144`; timeout cu khong sinh latency sample `:124-140` |
| m2 | DONG | L-T01 plan:164,178; L-M07 full plan:176; L-M08 full plan:177; L-M02 strict plan:168; CHUA XAC MINH la lop bo sung plan:174 | `tooling-traps.md:44-64`; `build-gates.md:26,30` (L-G02 chi 3 trang thai); `normalize-eol.mjs:20-24,122-125` exit 1 khi drift chua `--fix` |
| m3 | DONG | Goi truc tiep entrypoint plan:458-459, KHONG warm chunk plan:460; khong enqueue backfill plan:453 | Guardrail cu mau thuan o 8.4 ban goc da bi bo |
| m4 | DONG | Cong phu plan:445-448: check-experiment-env, normalize-eol, check-multi-agent cung | Ca 3 script ton tai (glob xac nhan); path dung `packages/web/scripts/check-multi-agent.mjs` (tien le `ingest-vci-guard-1216/gates.md:97` dung sai path `scripts/...`) |

### O1 chi tiet

- DNSE leg nay lay source tu ket qua that: AC3(d) (plan:83) mock `_fetch_intraday_frame` tra `(df,'DNSE')` -> `label_valid=True`; tra `(df,'VCI')` -> `label_valid=False`, khong ket luan DNSE; tra `(empty,None)` -> `CHUA_CHAY`. Khop code: ham tra `(frame, source)` tai `vnbroker_adapter.py:325-327` khi frame khong rong, va `(DataFrame(), None)` tai `:337` khi moi source rong/loi. Nhanh DNSE bi skip khi thieu credential (`:317-320`) nen fallback VCI/KBS se tra source khac DNSE -> label_valid=False dung y nghia.
- Price-board: AC3(e) (plan:84) bat row DNSE-requested co `provider_effective='VCI'`, `label_valid=False`, bi loai khoi ket luan DNSE, kem integration test patch `_load_quote_class` (`vnbroker_adapter.py:481`, dung tai `:777`) assert DNSE khong bao gio bi goi that. Chiu trach nhiem dung objection goc: DNSE khong con bao so lieu VCI nhu DNSE.
- Reservation R1 o duoi: cong thuc `provider_effective` cho price-board o plan:337 chua phai source that trong truong hop fallback thanh cong.

### O2 chi tiet

- Key suffix da dong bang: `metrics:provider:{PROVIDER}:{domain}:{outcome}:{window}`, `window` la `1m`/`1h` (plan:68,305). Het hedge "hoac co suffix", het mot key hai TTL.
- Verify Redis that dung physical key: scan `core:1:metrics:provider:*`, GET, TTL > 0 va <= 3600, CAM `LLEN` (plan:100,457). Dung voi `KEY_PREFIX='core'` (`settings.py:509`) + version mac dinh 1. Counter la string do add/incr (plan:251-252) nen chi GET/TTL dung.
- Patch target duy nhat `market_data.provider_metrics.cache` (plan:69,306); wiring test patch o source module `record_provider_call` vi adapter import lazy trong ham (plan:73,314). TTL semantics ghi ro fixed-window tu lan ghi dau, add+incr khong atomic, mat toi da 1 increment hiem, key mo coi khong TTL la gioi han da ghi nhan (plan:307,470).

### O3 chi tiet

- Muc 8.1 gio chay duoc nhu viet: lay PW khong in (plan:395, khop runbook:453), `CREATE DATABASE` (plan:396), worktree tu origin (plan:391-392), thu tu RED test-only commit -> push -> RED tren VPS -> moi implement (plan:384,410), bang baseline `ten test | RED commit sha | exit code` ghi truoc khi implement (plan:98,410).
- Image `:cutover` theo tien le gan nhat (plan:406,409; `ingest-vci-guard-1216/gates.md:27` ghi ro "(KHONG :staging)"), kem buoc xac nhan tag bang `docker image ls` (plan:399) va duong lui `:staging` kem ly do neu VPS chi co tag do (runbook:463). Tag ton tai tren VPS la CHUA XAC MINH tu checkout nay - plan tu ghi dieu nay o plan:409, coder xac nhan truoc lan chay dau.
- Teardown ca khi do: DROP ca hai ten DB ke ca `test_...`, prune worktree, `docker ps` phai rong (plan:413-416).

### O4/O5/O6 chi tiet

- O4: AC7 do latency hot-path bang fake cache block 0.5s ma 100 lan record phai < 0.2s (plan:104) - chung minh cau truc queue (caller chi `put_nowait`, plan:184,290-293); kill-switch `PROVIDER_METRICS_ENABLED` doc moi call co test (plan:105,221-223; rollback plan:144 set env khong can rebuild code); throttle toi da 1 warning/60s chi chua provider/domain/outcome/window/loai loi, khong secret (plan:78,235-244,425).
- O5: probe co owner ro - coder chay trong gio giao dich, coordinator xac nhan trong gates.md (plan:87,346); co che exec trong container staging voi credential resolve tu DB (plan:346) hoac script WS/quote ngan; scrub allowlist theo kenh + scan secret tren `git diff --cached` truoc commit (plan:357-359); closure rule du 4 dieu kien timestamp + ly do that + lenh tai hien + owner phien sau, trong gio thi "ngoai gio" khong phai ly do hop le, merge kem CHUA CHAY chi khi du ca 4 (plan:89-90,487).
- O6: waiver chi cho push nhanh, do 3 lan + 3 doi chung + ly do trong COMMIT BODY theo L-M07, gate bi bo qua liet ke CHUA CHAY (plan:387); merge push khong ap waiver, bat kha khang thi coordinator duyet bang van ban + gates.md + commit body (plan:451).

## Kiem rieng control case benchmark (brief)

- Code cu: `run_latencies` append dung 1 lan moi run (`vnbroker_benchmark.py:144`), p50/p95 tinh tu `run_latencies` (`:151-157`). Voi `concurrency=5, runs=1`, danh sach chi co 1 phan tu la elapsed cua ca run - tuc gan bang max cac latency per-request, khoang 0.5 voi bo [0.1..0.5] da biet.
- Plan: AC3(a) plan:80 va plan:339 chot control `concurrency=5, runs=1`, mock tra [0.1,0.2,0.3,0.4,0.5] -> `len(request_latencies)==5`, p50 khoang 0.3, p95 khoang 0.5 (dung sai +/-0.05).
- Ket luan: control THAT SU phan biet ban cu va ban moi - tren code cu p50 khoang 0.5 (khac 0.3 qua nguong dung sai) va khong co `request_latencies` do dai 5. Day la RED hop le ve mat hop dong/so hoc.
- Luu y ghi dung dang RED (R2): neu test patch ham `_timed_worker` (ham moi, code cu chi co `_run_worker_once` o `vnbroker_benchmark.py:85`) thi RED lan dau se la loi patch/missing-symbol chu khong phai assertion p50. Plan:410 da cho phep dang RED nay nhung bat ghi trung thuc tung test trong bang baseline; coder khong duoc chep nguyen cau "p50 cu = 0.5" neu chua chay duong do. Cach manh hon: mock o `fetch_price_board_snapshot` (ton tai o ca hai ban, `vnbroker_benchmark.py:13,89`).

## Findings moi do revision tao ra (reservations)

### R1 [Minor] Price-board `provider_effective` theo cong thuc chua phai source that + chua co test recommendation

- Plan:337 dinh nghia `provider_effective = requested neu requested trong allowed, nguoc lai fallback`, roi `label_valid = (effective == requested)`. Nhung adapter loop candidates that (`vnbroker_adapter.py:758`) va tra payload voi `'source': provider` cua candidate thanh cong (`:822`), duoc truyen tiep qua `fetch_price_board_snapshot` (`:856`). Truong hop requested VCI nhung VCI circuit mo/rong roi KBS thanh cong se bi cong thuc tren gan nhan VCI + `label_valid=True` - sai o chinh kieu O1, chi con o nhanh fallback cua VCI/KBS (nhanh DNSE da duoc chan boi `label_valid=False`).
- Lien quan: `build_runtime_recommendation` nhom theo field `provider` (`vnbroker_benchmark.py:194-195`) va chot `primary_provider` tu entry thang (`:228`, kem `runtime_patch` `:234-236`). Plan:337 noi row `label_valid=False` bi loai khoi moi ket luan provider, nhung danh sach test plan:434-439 khong co test nao assert recommendation khong chon DNSE tu row invalid.
- Dong: coordinator errata o B4 (effective lay tu payload `source` khi co payload; them AC assert recommendation). Coder viet test o B6 (`providers=['DNSE']` -> `primary_provider != 'DNSE'` va khong co DNSE trong runtime_patch). B8 verify.

### R2 [Minor] Dang ghi RED cua control case phai trung thuc

- Xem muc kiem rieng o tren. Dong: coder o B6 ghi dung dang RED that (assertion p50 khong mai patch AttributeError) vao bang baseline plan:410. B8 doi chieu.

### R3 [Minor] Timeout drain lam invariant "moi truong hop" qua manh

- Plan:334 chi append timeout sample cho future chua done; future da done nhung chua kip consume khi `FuturesTimeoutError` ban ra (code cu `vnbroker_benchmark.py:125-140`) co the mat sample, nen tuyen bo invariant dung trong moi truong hop o plan:335 chua du chat. AC3(b) plan:81 khong bat duoc vi ca hai worker deu block tren Event.
- Dong: coder o B6 drain cac future da done de lay sample truoc khi append timeout, hoac thu hep wording invariant trong gates. B8 verify.

### R4 [Minor] DNSE native leg chua co interface duoc chot

- Plan:338 mo ta leg goi `_fetch_intraday_frame` nhung khong dat ten ham moi, khong chot output row di vao dau trong report. Coder se phai tu tao ham; rui ro la tron leg intraday vao `results` price-board roi recommendation dung no de chon `price_board_source` (xem `vnbroker_benchmark.py:234-241`).
- Dong: coder o B6 chot ten ham leg + fields, ghi vao gates, leg tach khoi recommendation price-board. B8 verify.

### R5 [Minor] Hai diem coder phai chot khi wire

- `fetch_company_info`/`fetch_company_financials` goi nhieu subcall, moi subcall tu bat loi rieng roi tra `{}` (`vnbroker_adapter.py:1453-1495,1531-1567`), trong khi bang wiring plan:323-324 chi ghi outcome `success`/`error` ma chua dinh nghia diem record va tieu chuan success. Coder chot 1 lan record/entrypoint + dinh nghia success, ghi vao gates o B6.
- Module metrics co state toan cuc `_last_warn`, `_queue`, `_worker_started` (plan:213-218) song xuyen cac test; teardown plan:433 chi noi `flush_pending()`. Test throttle (plan:425) co the bi anh huong boi lan warn cua test truoc trong 60s, va test queue-full (plan:106) khong the "patch maxsize" tren queue da tao o plan:215. Coder reset state trong setup/teardown test o B6.

### R6 [Minor/process] Identity auditors trong plan chua dien

- Plan:155 van ghi `auditors: CHO COORDINATOR CHOT` du vong audit nay da bat dau; plan:156-157 chi ghi rang buoc chung. Brief dispatch cua coordinator da khai du nhung plan/ledger phai dien truoc claim theo HARD RULE.
- Dong: coordinator dien du 2 slot auditors + `coordinator actual identity` tu system-reported vao plan/ledger o B4, truoc claim.

## Gioi han cua lan audit nay (CHUA CHAY)

- CHUA CHAY: khong chay test/benchmark/VPS trong vong B3 read-only nay; khong xac minh truc tiep image `:cutover` co tren VPS khong (plan:409 tu ghi CHUA XAC MINH, la dung tinh than).
- CHUA XAC MINH: hanh vi TTL chinh xac cua Django RedisCache `incr` tren ban dang dung; plan ghi ro semantics + AC6 verify Redis that (plan:100,465) la cach xu ly dung, B3 chi doi chieu `settings.py:504-511`.
- Khong danh gia dung/sai kien truc S1-S4; pham vi la S0 nhu brief.

## Ket luan cong

0 blocker + 0 major tu ghe nay. Verdict: AGREE + reservation R1-R6 nhu tren (R1+R6 dong o B4 boi coordinator truoc claim/code; R2-R5 dong o B6 boi coder, B8 re-audit verify truoc merge).
