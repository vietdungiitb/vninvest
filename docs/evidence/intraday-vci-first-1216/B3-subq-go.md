# B3 AUDIT VERDICT - INTRADAY-VCI-FIRST-1216 (subq-go)

- Auditor: `opencode-go/subq-savant-1.4-free`
- Doi tuong audit: `docs/PLAN_INTRADAY_VCI_FIRST_1216.md`
- Commit: `26f63f9fc3fb66ca4ede8042ad2c490c3e209fe4` (HEAD luc audit khop dung commit nay)
- Branch: `feat/intraday-vci-first-1216` - `origin/dev` = `1e112eb3d` - HEAD chua origin/dev (`git merge-base --is-ancestor` exit 0)
- Claim: `origin/vnsc-claims:INTRADAY-VCI-FIRST-1216.json` -> `"status": "in-progress"`, branch + worktree khop
- Ngay: 2026-12-17 (bat dau 16/12, server restart giua phien)

## Verdict: NEED_REVISION

Plan dung huong, trung thuc ve rui ro (S9), nhung con O1-O12: 2 lenh ops se no-op hoac sai bang, 1 signature pha test hien co, 1 thay doi semantics khong duoc AC phu, vi pham bound FR-03, va AC3 assert dieu bat kha thi tren ThreadPool. Cần planner sua plan roi audit lai.

## Bang kiem chung citation (tu mo doc)

| # | Plan noi | File:line that | Ket qua |
|---|---|---|---|
| 1 | `_build_intraday_source_candidates` `:156-167`, preferred first + fallback | `market_data/vnbroker_adapter.py:156-167` | KHOP (chua co `is_circuit_open` hom nay) |
| 2 | `_fetch_intraday_frame` swallow exception, khong record failure | `market_data/vnbroker_adapter.py:226-246` | KHOP (khong `record_provider_failure`) |
| 3 | `_fetch_tape_with_timeout` `:449-471`, shutdown `cancel_futures=True` | `data_ingest/tasks.py:449-470` (shutdown `:469`) | KHOP |
| 4 | `_DEFAULT_WARM_PER_SYMBOL_TIMEOUT_SECONDS=8` | `data_ingest/tasks.py:114` | KHOP |
| 5 | warm circuit per symbol, skip 24h | `data_ingest/tasks.py:128-159` | KHOP |
| 6 | `_hydrate_intraday_symbols` skip circuit + record fail on timeout | `data_ingest/tasks.py:491-506` | KHOP (`_circuit_open :496`, record `:505`) |
| 7 | FR-03 bound 600s | `data_ingest/tasks.py:108-114` | KHOP |
| 8 | global planner intraday path | `market_data/global_symbol_planner.py:215-260` (`run :232`) | KHOP |
| 9 | `is_circuit_open` `:178-205` | `market_data/vnbroker_provider_health.py:180-207` | LECH NHE 2 dong (O12) |
| 10 | import da co `:24-27` | `market_data/vnbroker_adapter.py:23-28` | LECH NHE 1 dong (O12) |
| 11 | VCI standalone 100 rows/1.0s, IntradayTick max 03/12, warm chunk do duoc | khong co trong repo | CHUA DO tu repo - la so do staging; plan tu khai `plan:24-26` (dung L-G02) |
| 12 | 8 lessons `L-002/L-M02/L-005/L-B01/L-B02/L-V01/L-V04/L-G02` | `docs/LESSONS/{multi-agent.md:19,94,55, backend.md:6,20, verification.md:10,73, build-gates.md:19}` | KHOP (du heading; console mojibake khong anh huong) |
| 13 | S5 Identity du 4 dong | `plan:86-93` | CO DU; auditor pair theo slot model+provider dua tren owner override 2026-12-16 ghi trong AGENTS.md toan cuc (khong tu verify duoc directive goc) |
## Diem plan dung can giu

1. **Chan doan goc dung**: timeout 8s boc TOAN BO chuoi nguon trong mot future (`tasks.py:458-463`), nen KBS treo giet luon luot VCI trong cung attempt (`vnbroker_adapter.py:234-246`).
2. **Khong co circular import**: `is_circuit_open` da import san o adapter `:23-28`; `vnbroker_provider_health` khong import adapter (chi import django + `.models` lazy `:88-91`). De xuat skip provider cua plan kha thi ve mat import.
3. **Pham vi `_circuit_*` gon**: toan bo callsite nam trong `_hydrate_intraday_symbols` (`tasks.py:496,505,554,651`) -> doi scope per-provider khong anh huong consumer khac trong file.
4. **Backward-compat `_circuit_key(symbol)`** giu key cu (`plan:135-141`) - dung huong, mien `provider` cua `_circuit_record` la keyword-only (xem O3).
5. **AC6 co CHUA CHAY + cach phan biet ngoai gio giao dich** (`plan:47`) - dung L-G02, giu nguyen.
6. **Ops mitigation `data_source=VCI` la don bay that**: `get_active_config()` doc live moi call, khong cache (`vnbroker_adapter.py:268-280`) -> giu, chi sua selector (O1) va cau verify (O2).
7. **S9 trung thuc**: thread khong huy duoc (`plan:244`), DNSE thieu key (`plan:243`), KBS health row co the khong co (`plan:247`) - giu, nang thanh buoc verify.
8. **Rollback cu the** ca code lan runtime (`plan:79-82`).

## Tra loi cau hoi trong tam (kem file:line tu mo doc)

1. **Circular import adapter <-> provider_health?** KHONG. Adapter import provider_health o top (`vnbroker_adapter.py:23-28`); provider_health chi import `django.utils.timezone` va lazy `.models` trong `_get_model()` (`vnbroker_provider_health.py:26-34,88-91`), khong import adapter. Goi `is_circuit_open` trong `_build_intraday_source_candidates` hop le.
2. **Warm circuit per-(symbol,provider) co pha hanh vi hien tai?** CO. Toan bo callsite: `tasks.py:496` (open), `:505` (record timeout), `:554` (record success), `:651` (record exception ngoai cung). Test dang phu thuoc: `test_queue_recovery_slice_c.py:151-172` va `:174-185` -> O3, O4.
3. **ThreadPool semantics khi cancel future?** `cancel_futures=True` chi cancel future CHUA chay; thread KBS dang connect KHONG bi giet (`Future.cancel()` tra False khi da chay). `shutdown(wait=False, cancel_futures=True)` da co tu truoc (`tasks.py:469`) -> AC3 hien tai vua bat kha thi vua khong fail-before (O6).
4. **KBS co health row trong duong intraday?** KHONG co record nao o `_fetch_intraday_frame` (`vnbroker_adapter.py:226-246`) hay `fetch_intraday_tape` (`:1065-1106`). `is_circuit_open('KBS')` chi mo neu duong khac da record (daily `:842`, price-board `:708`). Plan S9.5 (`plan:247`) biet dieu nay nhung khong co AC/buoc verify phat hien (O9).
5. **DNSE thieu key?** `_provider_available` chi loc SSI (`vnbroker_adapter.py:50-53`) -> DNSE van vao candidates va fail luc fetch. Non-goal `plan:75` giu nguyen la nhat quan, nhung AC1 `plan:31` lai gia dinh `['VCI']` neu DNSE thieu key - dieu khong the xay ra (O8).
6. **Fail-before co that su DO -> XANH?** AC1, AC2, AC3-phan-VCI-fallback: DO duoc tren code hien tai. AC3-phan-thread: KHONG DO (da pass san) -> O6. Test cache key moi chi assert bat dang thuc, chua assert dung chuoi (O10).
7. **AC co do duoc?** AC6 do duoc. AC1 khong on dinh (O8); AC3 phan thread bat kha thi (O6); AC4 lenh sai (O1, O2); thieu AC cho FR-03 per-candidate (O5) va KBS health (O9).
## Objections (danh so, kem file:line)

### O1 [MAJOR] Lenh ops doi data_source co the no-op vi loc theo name khong phai row active
- Bang chung: `plan:190` dung `filter(name='default')`. Nhung `get_active_config()` chon `filter(is_active=True).first()` (`vnbroker_adapter.py:273`) va co the tao row ten `'Default Config'` (`:275-276`); row ten `'default'` chi duoc tao boi admin_ops (`vninvest_core/contracts/admin_ops/views.py:544-565`, ten o `:557`). `VnbrokerRuntimeConfig.name` la unique (`market_data/models.py:276`).
- Tac dong: neu row active ten `'Default Config'` thi update 0 dong, print ra danh sach rong, nhung ops de doc nham la da doi -> adapter van doc KBS -> AC4 khong dat ma lenh khong bao loi.
- De xuat: `filter(is_active=True)` (SSOT selector) + verify doc lai dung row ma adapter se doc; sua AC4 "row default" -> "row active".

### O2 [MAJOR] Cau verify SQL sai ten bang
- Bang chung: `plan:199` dung `market_data_intradaytick`; bang that la `market_data_intraday_tick` (`market_data/models.py:361`), cot `timestamp` o `:346`.
- Tac dong: psql bao relation does not exist -> buoc verify AC4 khong chay duoc.
- De xuat: sua ten bang; nen verify bang shell ORM giong buoc 1-2 de nhat quan.

### O3 [MAJOR] `_circuit_record(symbol, provider, ok)` pha callsite positional va pha chinh tuyen bo backward-compat
- Bang chung: `plan:142` dat `provider` o vi tri thu 2. Callsite hien co: `test_queue_recovery_slice_c.py:180-182` va `:184` goi `_circuit_record('X01', False)` / `('X01', True)`. Neu provider dung thu 2 thi `False`/`True` bi hieu la provider -> key `'warm:circuit:X01'` (prov rong) va `ok` mac dinh -> test `:174-185` vo.
- Tac dong: vo test hien co (khong nam trong AC5) va de coder implement sai.
- De xuat: `def _circuit_record(symbol, ok, *, provider=None)` (giu thu tu cu) hoac provider keyword-only; cap nhat vi du AC2 (`plan:34-35`) theo signature da chot.

### O4 [MAJOR] Bo check `_circuit_open(symbol)` dau loop lam doi semantics va vo `WarmCircuitBreakerTest`
- Bang chung: `plan:147-177` khong con check dau loop `tasks.py:496`; handler exception ngoai cung `tasks.py:648-651` khong duoc plan mo ta; `skipped_circuit` doi tu dem theo symbol sang dem theo candidate. `test_queue_recovery_slice_c.py:151-172` assert sau 3 pass fail: `skipped_circuit == 1` va `failed_count == 0` -> se fail (skipped = 3-4 neu dem per-candidate, hoac 0 neu chi key None duoc record). Module nay KHONG nam trong AC5 (`plan:41-46`).
- Tac dong: regression test hien co + circuit co the vo hieu voi nhanh exception.
- De xuat: quyet dinh ro semantics (goi y: giu 1 failure/symbol/pass cho nhanh exception; `skipped_circuit` dem theo symbol khi tat ca candidate bi skip), cap nhat test va them `data_ingest.tests.test_queue_recovery_slice_c` vao AC5.

### O5 [MAJOR] Timeout per-candidate vi pham bound FR-03 (600s)
- Bang chung: `tasks.py:108-114` tinh bound `30 x 8 = 240s` cho MOT attempt/symbol. `plan:156` dat `_fetch_tape_with_timeout` trong loop candidate -> worst case `30 x 8 x N`. N >= 3 khi KBS khong circuit-open (KBS,VCI,DNSE - DNSE khong bao gio bi loc: `vnbroker_adapter.py:50-53`) => 720s > 600s. Test bound hien tai chi kiem hang so (`test_queue_recovery_slice_c.py:95-98`).
- Tac dong: chunk warm co the vuot FR-03 khi provider treo - dung kich ban slice nay dang sua.
- De xuat: deadline chung cho ca symbol (truyen remaining = deadline - elapsed cho tung candidate) hoac giam timeout/candidate; them test bound theo worst case that (so candidate x timeout).

### O6 [MAJOR] AC3 assert dieu bat kha thi va phan shutdown khong phai fail-before
- Bang chung: `plan:38` assert `future.cancelled() or future.done()`. Voi future dang chay, ca hai deu False; `cancel_futures=True` chi cancel future chua chay; `shutdown(wait=False, cancel_futures=True)` da co san o `tasks.py:469` => assert mock `shutdown(..., cancel_futures=True)` se XANH truoc khi sua (L-V04, `docs/LESSONS/verification.md:73`). Muc tieu `plan:5` "huy thread khi timeout" la qua loi - `plan:244` tu thua nhan khong huy duoc.
- Tac dong: test xanh gia, khong chung minh thay doi; de tin sai rang thread da duoc huy.
- De xuat: bo assert thread-cancel; AC3 chi giu "VCI fallback hoan thanh trong cung attempt + sources=['VCI'] + circuit record dung", ghi ro thread leak la gioi han da biet; doi wording muc tieu thanh "gioi han thread leak".

### O7 [MAJOR] Interface truyen `source` chua duoc quyet dinh trong plan (S7.3)
- Bang chung: `plan:179` con cau hoi mo ("Need `_fetch_intraday_frame` accept source? ... Plan de xuat refactor ..."). Test hien co assert call chinh xac vao `fetch_intraday_tape`: `test_tasks.py:603-604`, `:625` (`_fetch_side_effect(symbol, page_size=50)`), `:754-755` -> them kwarg `source=` la vo.
- Tac dong: coder co the implement nhieu bien the khac nhau; plan thieu "Produces/Consumes" theo chuan writing-plans.
- De xuat: chot signature cu the (vi du `_fetch_intraday_frame(symbol, page_size, source=None)` va `fetch_intraday_tape(..., source=None)`), liet ke test can cap nhat vao SCOPE.
### O8 [MINOR] AC1 khong on dinh va co nhanh gia dinh sai ve DNSE
- Bang chung: `plan:31` assert `== ['VCI', 'DNSE']` hoac `['VCI']` neu DNSE thieu key. Thuc te `_INTRADAY_FALLBACK_SOURCES` gom ca SSI (`vnbroker_adapter.py:110`) va `_provider_available` chi loc SSI (`:50-53`) -> neu co key SSI thi list la `['VCI','DNSE','SSI']`; neu thieu key DNSE thi DNSE VAN co mat.
- Tac dong: AC1 do duoc nhung phu thuoc moi truong va co the sai ngay tren may co SSI key.
- De xuat: assert `candidates[0] == 'VCI'` va `'KBS' not in candidates`; them case KBS closed -> `candidates[0] == 'KBS'`.

### O9 [MINOR] Khong co AC/buoc verify phat hien truong hop code-skip vo hieu (KBS khong co health row)
- Bang chung: `plan:247` (§9.5) thua nhan `_fetch_intraday_frame` khong record provider failure (`vnbroker_adapter.py:226-246`) nen `is_circuit_open('KBS')` co the luon False; nhung §8.4 (`plan:235-239`) khong co buoc quan sat `skipped_circuit` hay health row.
- Tac dong: sau deploy co the "xanh" nho ops doi data_source, trong khi phan code-skip khong bao gio chung minh duoc la co tac dung.
- De xuat: them vao §8.4/AC6: doc `skipped_circuit` va row `VnbrokerProviderHealth` cua KBS truoc/sau ops; neu khong co row thi ghi ro code-skip vo hieu, ops la mitigation duy nhat.

### O10 [MINOR] Test cache key moi chua assert dung chuoi
- Bang chung: `plan:214` chi assert `_circuit_key('VNM','KBS') != _circuit_key('VNM','VCI')` va key cu; AC2 (`plan:33-36`) khong assert `warm:circuit:VNM:KBS` ton tai trong cache.
- De xuat: assert exact string cho tung provider va `cache.get(key)` sau `_circuit_record`.

### O11 [MINOR] Loop moi co the ghi trung symbol vao timed_out/failed
- Bang chung: `plan:158-160` append moi candidate timeout, `plan:176` append lai neu khong warm duoc. `failed_count = len(failed_symbols)` (`tasks.py:662`) duoc dung de quyet dinh IngestRun FAILED (`:1245-1248`).
- De xuat: dedupe (set) hoac chi append 1 lan/symbol sau vong candidate.

### O12 [MINOR] Citation lech nhe
- Bang chung: `plan:23` ghi `vnbroker_provider_health.py:178-205`, ham that o `:180-207`; `plan:59` ghi import `:24-27`, that o `vnbroker_adapter.py:23-28`.
- De xuat: sua citation khi plan duoc revise.

## Ghi chu CHUA DO

- Khong tu do duoc tren may audit: IntradayTick max = 03/12, warm chunk `warmed_up_count=0/sources=[]`, cache VNM=4, VCI standalone 100 rows/1.0s - day la so do staging. Plan da tu khai CHUA XAC MINH (`plan:24-26`) -> dung L-G02; AC6 phai verify lai sau deploy.

## Ghi chu quy trinh

- Harness bao attestation mismatch cho `.planning/INTRADAY-VCI-FIRST-1216/task_plan.md`: coordinator can chay `node scripts/slice-attest.cjs --slice INTRADAY-VCI-FIRST-1216` truoc khi qua cong. Khong nam trong pham vi verdict plan nay.

## Ket luan

**NEED_REVISION** - planner can sua toi thieu O1-O7 va bo sung O8-O12, roi re-audit voi 2 auditor doc lap truoc khi cho code. Cac diem plan dang dung (chan doan goc, khong circular import, pham vi circuit gon, AC6 CHUA CHAY, ops data_source) phai giu nguyen.