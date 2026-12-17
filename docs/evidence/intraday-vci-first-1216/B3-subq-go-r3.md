# B3 ROUND 3 (CUOI) AUDIT VERDICT - INTRADAY-VCI-FIRST-1216 (subq-go)

- Auditor: `opencode-go/subq-savant-1.4-free`
- Doi tuong: `docs/PLAN_INTRADAY_VCI_FIRST_1216.md` @ `3df0a8db28b854333715f473c7fe21145f54551f` (HEAD luc audit khop dung commit nay)
- Da doc: `B3-subq-go.md` (dfb9004da), `B3-iceman.md` (61a0dbd49), `B3-subq-go-r2.md` (249d8e7b7) va plan revision. KHONG doc `B3-iceman-r2.md` de giu doc lap cung vong.
- Branch `feat/intraday-vci-first-1216`; `origin/dev` = `1e112eb3d`; HEAD chua origin/dev. Claim `in-progress` (heartbeat da gui).
- Ngay: 2026-12-17
- Gioi han: BE test can VPS Postgres (L-B01) -> CHUA CHAY; moi ket luan la doc tinh tu source/test da tu mo.

## Verdict: NEED_REVISION

6 blocker vong 2 duoc yeu cau (O4, O7, R1, R2, R3, O1-baseline/R4) deu da duoc dong dung bang file:line. Tuy nhien revision vong 3 tao ra 2 MAJOR moi (N1, N2) + 4 minor (N3-N6), nen cong "0 blocker + 0 major" CHUA DAT.

## Bang dong/mo tung blocker vong 2

| Blocker vong 2 | Trang thai | Bang chung tu mo doc |
|---|---|---|
| O4: `_circuit_open(symbol)` dau loop + `skipped_circuit` per-symbol | DONG | `plan:227-230` giu check dau loop + `skipped_circuit += 1`; `plan:60,94`; `test_queue_recovery_slice_c.py:151-172` van xanh vi timeout/exception ghi key cu (`plan:241,262`) → pass 4 skip dung 1 |
| O7: `fetch_intraday_tape` signature khong doi, khong truyen `source=` | DONG (ve signature) | `plan:95,237` giu `fetch_intraday_tape(symbol, page_size, bypass_cache)`; grep plan khong con `source=None`/`_fetch_intraday_frame(source=...)`; provider chon trong adapter `vnbroker_adapter.py:234` (loop co san). He qua chuc nang: xem N2 |
| R1: bo `max(2, T//N)`, giu T | DONG | `plan:66,265` T=1->1s, None->khong timeout khop `tasks.py:456-457`; `plan:232-234` truyen T; khong con cong thuc `max(2,...)` trong plan |
| R2: tape rong khong failure/circuit | DONG | `plan:245-249` rong -> `continue` (khong record, khong failed), khop `tasks.py:550-551`; test de xuat `plan:320`. Ba test warm `test_tasks.py:602,674,753` la baseline RED da co ten (`docs/evidence/ingest-vci-guard-1216/gates.md:62-64,88-90`) nen khong con la regression moi; `test_queue_recovery_slice_c.py:124-131` xanh lai |
| R3: nhanh exception ghi provider key moi | DONG (co ghi chu) | `plan:256-262`: exception sau khi co `resolved_source` -> `_circuit_record_provider(...)`; exception luc fetch (resolved_source='') -> key cu `plan:262`, nhung `_circuit_open(symbol)` van doc key cu o dau loop `plan:228` nen circuit cho exception van hoat dong. Provider key chi ghi, khong doc -> N2 |
| O1(iceman)+R4: baseline ten test + SHA, AC3 patch preferred=KBS | DONG | `plan:79` cite `gates.md:61-65,85-93` + handoff §(f) + base `1e112eb3d`; da tu doc 5 ten test tai `gates.md:61-65,87-91` va count tai handoff:40-41; `plan:65,319` patch preferred=KBS. Caveat: AC3 van khong test duoc -> N1 |
| O8: exact list phu thuoc SSI key | DONG | `plan:55` AC1 patch `_provider_available` False cho SSI; `vnbroker_adapter.py:50-53,110`. Minor: §8.1 `plan:316` khong nhac patch nay |
| O9: verify KBS health row | DONG | `plan:71` AC4 + `plan:276` baseline `get_provider_health('KBS')` (ham co tai `vnbroker_provider_health.py:98-101`). Minor: lenh thieu docker exec -> N3 |
| O11: append trung symbol | DONG | `plan:223-263` mot attempt/symbol (khong loop candidate) -> moi danh sach append 1 lan |
| O12: citation | DONG | `plan:42` da dung `vnbroker_provider_health.py:180-207` |
## Findings MOI do revision vong 3 tao ra

### N1 [MAJOR] AC3 "VCI fallback sau KBS timeout trong cung attempt" mau thuan voi §3 va khong the la fail-before
- Bang chung: `plan:65` Given KBS timeout -> Then `warmed_up_count=1`, `sources=['VCI']`, `elapsed < budget`. Nhung `plan:85` tu ghi: "timeout outer `_fetch_tape_with_timeout` van la T=8 cho toan fetch (KBS burn 8s roi fail fast, VCI khong kip)". Voi mot attempt/symbol (`plan:237`), khi future timeout thi ham return `_timed_out` (`tasks.py:462-470`) va `continue` (`plan:238-242`) - khong co lan goi VCI thu hai trong cung symbol.
- Khong co cach implement test red->green: mock `fetch_intraday_tape` tra VCI success -> xanh ngay tren code hien tai (khong phai fail-before, L-V04 `docs/LESSONS/verification.md:73`); cho KBS treo >T -> do ca truoc lan sau; mock `_fetch_tape_with_timeout` timeout roi success -> chi 1 lan goi/symbol nen side_effect thu 2 khong duoc dung.
- Tac dong: AC3 khai bao mot bang chung khong ton tai; coder se hoac viet test xanh gia, hoac bi ket khi lam fail-before that.
- De xuat: doi AC3 thanh test exception-fast (KBS raise nhanh -> adapter fallback VCI) va ghi ro day la hanh vi co san; hoac chuyen "VCI fallback sau timeout" sang follow-up can per-source timeout. Khong assert `_timed_out` khong ton tai khi Given la timeout.

### N2 [MAJOR] `_circuit_open_provider` khong co consumer runtime -> per-provider circuit chi ghi, khong bao gio doc; muc tieu warm-circuit deadlock khong duoc code giai quyet
- Bang chung: grep plan - `_circuit_open_provider` chi xuat hien o AC2 (`plan:61-62`), SCOPE (`plan:93`), dinh nghia (`plan:186`), test (`plan:318`). Trong pseudo-code hydrate (`plan:222-263`) khong co lan goi nao; chi co `_circuit_open(symbol)` (`plan:228`) doc key cu, `_circuit_record_provider` ghi key moi (`plan:253,260`).
- He qua: sau 3 timeout, `plan:241` van ghi key cu -> `plan:228` skip 24h - dung deadlock cu ma slice muon sua. Provider key khong bao gio gate, nen "circuit per-(symbol,provider)" khong co hieu luc rao; chi ops doi `data_source=VCI` moi pha duoc (va do la nhanh duoc AC4 phu).
- Tac dong: muc tieu o `plan:1,7,28` (warm circuit deadlock) khong duoc dong boi code; AC2 chi test helper doc lap (L-V04).
- De xuat: hoac them consumer that (can lai vong candidate + source-forcing, hoac truyen danh sach source da loc), hoac ha scope/title: ghi ro provider circuit la "record-only, gating o follow-up" va coordinator waive.

### N3 [MINOR] Lenh verify KBS health row khong chay duoc nhu viet
- Bang chung: `plan:276` la `python -c "from market_data.vnbroker_provider_health import ..."` tran, khong co `docker exec vninvest-core-api ... manage.py shell -c`. Tren VPS host khong co Django env (cac buoc khac deu dung `docker exec ... manage.py shell`, `plan:280-281`).
- De xuat: sua thanh `docker exec vninvest-core-api python manage.py shell -c "from market_data.vnbroker_provider_health import get_provider_health; print(get_provider_health('KBS'))"`.

### N4 [MINOR] `per_symbol_timeout_seconds` lay tu plan_item la dead code
- Bang chung: `plan:232-234` doc `plan_item.get('per_symbol_timeout_seconds')`, nhung `_build_intraday_symbol_plan` chi tao `symbol` + `page_size` (`tasks.py:233-254`) -> luon None. Khong sai hanh vi, chi gay nhieu.
- De xuat: bo, dung truc tiep tham so caller.

### N5 [MINOR] Plan text va pseudo-code lech nhau o nhanh exception
- Bang chung: `plan:96` viet `_circuit_record_provider(symbol, resolved_source or 'UNKNOWN', False)`, nhung pseudo-code `plan:259-262` fallback ve `_circuit_record(symbol, False)` chu khong dung 'UNKNOWN'.
- De xuat: chot mot hanh vi (de xuat: nhu pseudo-code) va sua text.

### N6 [MINOR] Test exception chua chot exception xay ra o dau
- Bang chung: `plan:321` "mock exception -> assert `_circuit_record_provider(symbol, resolved_source, False)`". Neu mock `_fetch_tape_with_timeout` raise thi `resolved_source=''` (`plan:235`) -> nhanh provider KHONG chay (`plan:262`). Muon test nhanh R3 phai raise SAU khi tape thanh cong (vd. trong normalize).
- De xuat: ghi ro diem raise trong test.
## Gioi han LIMIT 3/3 - blocker nao khong the dong bang sua plan

- **N2 KHONG THE dong bang mot sua plan thuan tuy**: de provider circuit co consumer that phai hoac (a) dua lai vong candidate + source-forcing (mo lai cau truc da bi O7/O4 vong 2 bac), hoac (b) descope/doi title-AC. Day la quyet dinh cua Owner/coordinator: de xuat **waiver co ghi chu "provider circuit record-only, gating o follow-up"** hoac dung slice de mo slice moi.
- **N1 co the dong bang sua AC3** (mot dong: doi Given sang exception-fast hoac bo Then VCI-fallback), nhung da het LIMIT 3 -> coordinator quyet nhan sua nho o B6 hay waiver AC3.
- Cac blocker con lai cua vong 2 da dong; khong yeu cau vong 4.

## Diem plan dung can giu (vong 3)

- Giu nguyen toan bo ham circuit cu + them `_provider`: `plan:93,168-218` - khong pha callsite positional (`test_queue_recovery_slice_c.py:180-185`).
- Giu `_circuit_open(symbol)` dau loop: `plan:227-230` - tuong thich WarmCircuitBreakerTest.
- Khong doi signature `fetch_intraday_tape`: `plan:95,237` - provider chon trong adapter (`vnbroker_adapter.py:234`).
- Rong -> continue, khong poison circuit: `plan:245-249`.
- Ops da co baseline, cua so giao dich, CHUA CHAY ngoai gio, selector `is_active`: `plan:68-71,273-292`.
- Baseline 5 failure co ten test + sha: `plan:79`; da kiem lai `gates.md:61-65,87-91`.

## Ghi chu

- CHUA CHAY: toan bo BE test (can VPS Postgres, L-B01); cac so do staging (IntradayTick max, warm chunk, VCI standalone) plan tu khai `plan:48-50` - AC6 phai verify sau deploy.
- Quy trinh: harness van bao attestation mismatch cho `.planning/INTRADAY-VCI-FIRST-1216/task_plan.md`; coordinator can re-attest truoc khi qua cong.

## Ket luan

**NEED_REVISION** (vong 3/3). 6 blocker vong 2: DONG. Con N1, N2 (MAJOR) + N3-N6 (MINOR). Theo LIMIT, de xuat coordinator: waiver/descope N2 va quyet dinh cho N1 (sua nho AC3 o B6 hoac waiver), hoac dung slice; khong mo vong 4.