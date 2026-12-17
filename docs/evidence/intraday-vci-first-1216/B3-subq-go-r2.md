# B3 ROUND 2 AUDIT VERDICT - INTRADAY-VCI-FIRST-1216 (subq-go)

- Auditor: `opencode-go/subq-savant-1.4-free`
- Doi tuong: `docs/PLAN_INTRADAY_VCI_FIRST_1216.md` @ `b9c3a1ab1659a1ad4cce9488d8994508631256d9f` (HEAD luc audit khop dung commit nay)
- Da doc: verdict vong 1 cua minh (`B3-subq-go.md`, dfb9004da) + ghe 2 (`B3-iceman.md`, 61a0dbd49). KHONG doc `B3-iceman-r2.md` de giu doc lap trong cung vong.
- Branch `feat/intraday-vci-first-1216`; `origin/dev` = `1e112eb3d`; HEAD chua origin/dev. Claim `in-progress` (heartbeat da gui).
- Ngay: 2026-12-17
- Gioi han: BE test can VPS Postgres (L-B01) -> CHUA CHAY; moi ket luan duoi day la doc tinh tu source/test da tu mo.

## Verdict: NEED_REVISION

Nhieu objection vong 1 da duoc dong dung (O1, O2, O3, O6, O10; O5 dat cho mac dinh). Nhung con 3 MAJOR chua dong va 2 MAJOR MOI do revision tao ra:
- O4: `_circuit_open(symbol)` khong con o dau loop -> `WarmCircuitBreakerTest` van do theo pseudo-code, trong khi plan tuyen bo "giu nguyen".
- O7: `fetch_intraday_tape` giu nguyen signature nhung `_fetch_intraday_frame` can `source` -> khong co duong truyen source, co che bi dut.
- R1: cong thuc `max(2, T // N)` pha contract per-symbol timeout khi T nho (test hien co dung T=1).
- R2: tape rong gio bi tinh la failure va thu het candidates -> vo nhieu test hien co + rui ro poison circuit 24h ngoai gio giao dich.
- R3: nhanh exception van ghi key cu trong khi loop chi doc key provider -> circuit vo hieu cho nhanh loi nay.

Cong "0 blocker + 0 major" CHUA DAT.
## Bang dong/mo tung objection vong 1 (numbering cua B3-subq-go.md)

| O | Noi dung vong 1 | Trang thai vong 2 | Bang chung tu mo doc |
|---|---|---|---|
| O1 | Ops doi data_source loc sai row | DONG | `plan:271` dung `filter(is_active=True).first()`; `plan:66` AC4 "row active"; `plan:111` rollback cung selector; `plan:274` ghi chu row `default`/`Default Config`. Khop `vnbroker_adapter.py:273-276` |
| O2 | SQL sai ten bang | DONG | `plan:267,277` va `plan:66,329` deu dung `market_data_intraday_tick`; `market_data/models.py:361` db_table `market_data_intraday_tick` |
| O3 | `_circuit_record(symbol, provider, ok)` pha callsite positional | DONG | `plan:56-59,88` giu nguyen `_circuit_record(symbol, ok)`/`_circuit_open(symbol)`; `plan:163-211` them ham `_provider` rieng; `test_queue_recovery_slice_c.py:180-185` van goi positional, khong doi |
| O4 | Bo check `_circuit_open(symbol)` dau loop -> vo WarmCircuitBreakerTest | CHUA DONG (MAJOR) | `plan:218-257` pseudo-code loop KHONG co `_circuit_open(symbol)` dau loop (grep plan chi thay `:56,88,170`); `test_queue_recovery_slice_c.py:151-172` van assert `skipped_circuit == 1`, `failed_count == 0` sau 3 pass fail; `plan:312` tuyen bo "giu nguyen (WarmCircuitBreakerTest) - khong pha callsite positional" la SAI cho test hydrate nay. Xem R3 |
| O5 | Timeout per-candidate pha FR-03 (720s > 600s) | DONG cho mac dinh, MOI caveat R1 | `plan:80-81` budget `max(2, 8//N)`; N <= 4 (`vnbroker_adapter.py:110` + `:32`) => tong <= 8s/symbol => 30x8 = 240s < 600s (`tasks.py:108-114`) |
| O6 | AC3 assert `future.cancelled()/done()` bat kha thi | DONG | `plan:61-63,261,310`: da bo assert thread-cancel; fail-before la VCI fallback `warmed_up_count=1`, `sources=['VCI']`, elapsed < budget; `tasks.py:469` shutdown giu nguyen |
| O7 | Interface truyen `source` chua chot | CHUA DONG (MAJOR) | `plan:89,215` noi `fetch_intraday_tape(symbol, page_size, bypass_cache)` GIU NGUYEN, dong thoi `_fetch_intraday_frame` them `source=None`. Nhung `fetch_intraday_tape` (`vnbroker_adapter.py:1065-1106`, goi frame tai `:1090`) la duong duy nhat toi `_fetch_intraday_frame`; khong them source vao do thi source khong bao gio toi frame (thread-local/contextvar khong duoc plan dinh nghia). Bien shadow da sua (`plan:227,241` candidate_source/resolved_source) |
| O8 | AC1 assert khong on dinh / DNSE | DONG MOT PHAN (MINOR) | `plan:52-54` giai thich dung DNSE khong bi loc (`vnbroker_adapter.py:50-53`) va giu exact `['VCI','DNSE']`; nhung exact list van phu thuoc SSI key (SSI nam trong `_INTRADAY_FALLBACK_SOURCES`, `vnbroker_adapter.py:110`, chi bi loc khi thieu key `:45-53`) - test chua patch `_provider_available`/env SSI |
| O9 | Thieu buoc verify khi KBS khong co health row | CHUA DONG DU (MINOR) | `plan:280` chi ghi prose "code skip circuit chi hieu qua khi KBS da co health row"; `plan:326-330` §8.4 khong co buoc do `skipped_circuit` hay doc `VnbrokerProviderHealth` KBS |
| O10 | Test cache key chi bat dang thuc | DONG | `plan:59` AC2 assert exact `'warm:circuit:VNM:KBS'`; `plan:308` test exact equality |
| O11 | Ghi trung symbol vao timed_out/failed | CHUA DONG (MINOR) | `plan:236-237` append trong tung candidate timeout, `plan:256` append lai neu khong warm; `failed_count = len(...)` (`tasks.py:662`) dung cho IngestRun (`tasks.py:1245-1248`) |
| O12 | Citation lech nhe | DONG MOT PHAN (MINOR) | Citation import `:24-27` da bo; `plan:42` van ghi `vnbroker_provider_health.py:178-205` trong khi `is_circuit_open` o `:180-207` |
## Findings MOI do revision tao ra

### R1 [MAJOR] Cong thuc budget `max(2, T // N)` pha contract per-symbol timeout khi T nho
- Bang chung: `plan:225` dat `per_candidate_timeout = max(2, (per_symbol_timeout_seconds or _DEFAULT_WARM_PER_SYMBOL_TIMEOUT_SECONDS) // max(1, len(candidates)))`. Voi N=3 va T=1 (test hien co `test_queue_recovery_slice_c.py:101-122` truyen `per_symbol_timeout_seconds=1`), moi candidate bi 2s -> tong 6s > T=1. Test assert `elapsed < 5` -> DO.
- Dong thoi `(per_symbol_timeout_seconds or default)` bien `None` (timeout disabled) thanh 8s: `test_no_timeout_when_disabled` (`test_queue_recovery_slice_c.py:124-131`) khong con chay nhanh "khong timeout".
- Tac dong: plan tu mau thuan voi AC5 (module `test_queue_recovery_slice_c` phai pass) va voi contract "per_symbol_timeout_seconds" cua caller.
- De xuat: dung deadline chung (remaining = deadline - elapsed, `max(1, remaining)`), khong dat san 2s; hoac ghi ro `max(2, ...)` chi dung khi T >= 2N va cap nhat test.

### R2 [MAJOR] Tape rong gio bi tinh la failure va thu het candidates
- Bang chung: `plan:242-244` `if not raw_trades: _circuit_record_provider(...False); continue` + `plan:255-256` append failed khi khong warm. Hien tai `tasks.py:550-551` `if not normalized_trades: continue` KHONG ghi circuit, KHONG danh failed.
- Vo test hien co (neu dang xanh baseline):
  - `data_ingest/tests/test_tasks.py:602-604` assert `fetch_intraday_tape` call_count == 2 voi tape rong -> thanh 6 (3 candidates x 2 symbols).
  - `test_tasks.py:674` assert call_count == 2 -> ACB 1 call + FPT 3 calls = 4.
  - `test_tasks.py:753-755` assert call_count == 2 voi tape rong -> 6.
  - `test_queue_recovery_slice_c.py:124-131` assert `failed_count == 0` voi tape rong -> thanh 1.
- Rui ro production: ngoai gio giao dich / ma khong co giao dich, tape rong la binh thuong. Moi pass +1 cho ca 3 provider -> sau 3 pass MOI symbol bi skip 24h (`tasks.py:131-132,139-146`). Day la thay doi nguy hiem ma plan khong neu trong Non-goals/§9.
- De xuat: phan biet "rong" (khong record circuit, khong danh failed) voi "loi/timeout" (record); hoac gioi han chi record khi co exception/timeout; cap nhat test call_count theo hanh vi moi neu co y do, va them ghi chu rui ro.

### R3 [MAJOR] Nhanh exception van ghi key cu, loop chi doc key provider -> circuit vo hieu
- Bang chung: `plan:218-257` khong co try/except tung candidate; exception tu `_fetch_tape_with_timeout` (khong phai timeout) thoat ra handler ngoai cung `tasks.py:648-651` van goi `_circuit_record(symbol, False)` (key cu, giu nguyen theo `plan:187-198`). Loop chi re-check `_circuit_open_provider` (`plan:228`) -> key cu khong bao gio duoc doc lai.
- He qua: symbol fail bang exception se bi retry vo han (khac hien tai `tasks.py:496` skip sau 3 lan), va key cu phinh vo dung. `test_three_fails_then_skip` do dung o day.
- De xuat: quyet dinh ro - hoac giu `_circuit_open(symbol)`/`_circuit_record(symbol, ...)` o dau/cuoi loop song song provider key, hoac bat exception tung candidate va record provider key, hoac bo han key cu (kem cap nhat test). Phai nhat quan voi AC5.

### R4 [MINOR] Test VCI fallback chua chot preferred=KBS nen candidate dau la VCI
- Bang chung: `plan:310` mo ta "mock KBS block > budget -> VCI success; assert sources==['VCI']" nhung mac dinh config test la VCI (`vnbroker_adapter.py:279`), nen candidate dau la VCI; side_effect [timeout, success] se cho VCI timeout truoc roi KBS success -> `sources==['KBS']`, assertion sai. AC1 thi da patch preferred=KBS (`plan:53`), AC3 thi chua.
- De xuat: ghi ro phai patch preferred=KBS (hoac side_effect theo source) trong test AC3.

## Checklist coordinator yeu cau (dong/mo)

| Hoi | Ket qua |
|---|---|
| `_circuit_record(symbol, ok)` positional callsite giu nguyen that? | CO - `test_queue_recovery_slice_c.py:180-185` khong doi, `plan:187-198` giu ham cu |
| `_circuit_open(symbol)` van dau loop? | KHONG - `plan:218-257` khong co; xem O4/R3 |
| `_circuit_record_provider/_circuit_open_provider` key dung `warm:circuit:{symbol}:{provider}`? | CO - `plan:167-168`, AC2 exact assert `plan:59` |
| Budget 8s/symbol x 30 = 240s <= 600s? | CO cho mac dinh T=8, N<=4 (`plan:80-81`, `tasks.py:108-114`); nhung floor 2s sai khi T=1 -> R1 |
| AC3 khong con `future.cancelled`, fail-before = VCI rows>0/sources=['VCI']? | CO - `plan:61-63,261,310`; test can patch preferred=KBS -> R4 |
| `fetch_intraday_tape` signature khong doi? | CO theo `plan:89,215`, nhung source khong toi duoc `_fetch_intraday_frame` -> O7 |
| SQL dung `market_data_intraday_tick`? | CO - `plan:267,277,329`; `models.py:361` |
| Ops `filter(is_active=True)` + verify cua so? | CO - `plan:271,66,275-279` |

## Diem plan dung can giu (revision)

- Giu nguyen ham circuit cu + them ham `_provider` rieng: dong O3 sach, khong pha callsite positional (`plan:88,163-211`).
- AC2 assert exact key `warm:circuit:VNM:KBS` (`plan:59`): dung L-V04.
- AC3 bo assert thread-cancel, chuyen sang bang chung nguoi dung (VCI fallback, sources, elapsed) (`plan:61-63`): dung.
- AC4/§7.5 da co baseline capture, cua so giao dich, CHUA CHAY ngoai gio, selector `is_active` (`plan:64-66,267-279`).
- AC5 da bo sung `test_queue_recovery_slice_c` va baseline pre-existing (`plan:67-74`).

## Ghi chu

- CHUA CHAY: toan bo BE test (can VPS Postgres, L-B01) va cac so do staging (IntradayTick max, warm chunk, VCI standalone) - plan tu khai `plan:46-48`; AC6 phai verify sau deploy.
- Quy trinh: harness van bao attestation mismatch cho `.planning/INTRADAY-VCI-FIRST-1216/task_plan.md`; coordinator can `node scripts/slice-attest.cjs --slice INTRADAY-VCI-FIRST-1216` truoc khi qua cong.

## Ket luan

**NEED_REVISION** - can dong O4, O7 va R1, R2, R3 (kem O8/O9/O11/O12/R4) roi re-audit. Huong sua tong the (VCI-first, skip provider circuit, circuit per-provider, ops data_source) van dung va nen giu.