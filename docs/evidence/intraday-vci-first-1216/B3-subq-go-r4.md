# B3 ROUND 4 (Owner waiver) AUDIT VERDICT - INTRADAY-VCI-FIRST-1216 (subq-go)

- Auditor: `opencode-go/subq-savant-1.4-free`
- Doi tuong: `docs/PLAN_INTRADAY_VCI_FIRST_1216.md` @ `dde9fd22e8009d3430a1fc079d1ae4bfa89ce03e` (HEAD luc audit khop dung commit nay)
- Da doc: `B3-subq-go-r3.md` (118cdf40b) + plan revision vong 4. KHONG doc verdict ghe 2 vong 4 de giu doc lap.
- Branch `feat/intraday-vci-first-1216`; `origin/dev` = `1e112eb3d`; claim `in-progress` (heartbeat da gui).
- Ngay: 2026-12-17
- Gioi han: BE test can VPS Postgres (L-B01) -> CHUA CHAY; ket luan la doc tinh tu source/test da tu mo.

## Verdict: NEED_REVISION

N1, N3, N4 da dong dung. N2 moi dong mot phan (consumer co trong pseudo-code + test, nhung import path chua duoc chot va consumer ghi failure khi frame rong -> N7, N8 MOI, deu MAJOR). N5, N6 van mo (minor). Cong "0 blocker + 0 major" CHUA DAT.

## Bang dong/mo N1-N6

| Muc | Trang thai | Bang chung tu mo doc |
|---|---|---|
| N1 AC3 "cung attempt" | DONG (co ghi chu) | `plan:66-68` bo "cung attempt", mock KBS fail nhanh; `plan:338` test `test_hydrate_vci_fallback_on_kbs_fail`. Ghi chu: day la regression guard, KHONG phai fail-before hanh vi moi - VCI fallback khi KBS raise da co trong `_fetch_intraday_frame` hien tai (`vnbroker_adapter.py:234-242`), nen test xanh tren origin/dev neu mock o tang tape/quote; chi do neu patch symbol moi (AttributeError). Khong con khang dinh sai nhu vong 3. |
| N2 consumer runtime provider circuit | DONG MOT PHAN -> N7, N8 | `plan:101,267-285` co `_circuit_open_provider` truoc attempt + `_circuit_record_provider` sau fetch; `plan:342` co consumer test. Nhung import path chua chot (N7) va `plan:279` ghi failure khi frame rong (N8). |
| N3 lenh verify health | DONG | `plan:74,296` dung `docker exec -w /app/src vninvest-core-api python manage.py shell -c ...`; `/app/src` dung path trong container (cung dang lenh tai `docs/handoffs/HANDOFF_2026-12-16_INGEST-REDUCE-1216.md:23`). |
| N4 per_symbol_timeout dead code | DONG | `plan:236` `per_symbol_timeout = per_symbol_timeout_seconds` (khong doc plan_item); khop `tasks.py:233-254` khong tao key nay. |
| N5 text 'UNKNOWN' vs pseudo-code | CHUA DONG (MINOR) | `plan:99` van viet `_circuit_record_provider(symbol, resolved_source or 'UNKNOWN', False)`, trong khi pseudo-code `plan:261-264` fallback `_circuit_record(symbol, False)` khi resolved_source rong. Bang `plan:17` bao da sua nhung chua. |
| N6 test exception provider-key | CHUA DONG DU (MINOR) | `plan:340` van "mock exception -> assert `_circuit_record_provider(symbol, provider, False)`" nhung khong chot exception xay ra SAU khi co `resolved_source`; neu mock `_fetch_tape_with_timeout` raise thi `resolved_source=''` (`plan:237`) -> nhanh provider khong chay (`plan:263-264`). |
## Findings MOI (vong 4)

### N7 [MAJOR] Import path cho consumer `_circuit_open_provider` trong adapter chua duoc chot/chung minh - nguy co circular import
- Bang chung: helpers duoc dinh nghia o `data_ingest/tasks.py` (`plan:96`, code `plan:175-221`), consumer lai o `market_data/vnbroker_adapter.py` (`plan:101,267-285`). Nhung `data_ingest/tasks.py:27-31` import tu `market_data.vnbroker_adapter` -> neu adapter import nguoc tu tasks o module level thi circular ImportError ngay.
- Plan chua chung minh: `plan:285` chi viet "(Neu `_circuit_open_provider` import duoc trong adapter; neu khong, expose qua `data_ingest.tasks` import.)" - khong chot cach nao. Chieu dung thi provider_health KHONG import adapter (da tu kiem: `vnbroker_provider_health.py:26-34` chi django + `:88-91` lazy `.models`) -> dat helpers trong `market_data/vnbroker_provider_health.py` la sach, khong cycle (adapter da import module do `vnbroker_adapter.py:23-28`).
- Tac dong: coder co the chon import module-level -> vo toan bo adapter tests; hoac lazy import -> layering inversion ma plan khong ghi.
- De xuat: chot: chuyen `_circuit_key_provider/_circuit_open_provider/_circuit_record_provider` sang `market_data/vnbroker_provider_health.py`, re-export tu `data_ingest.tasks` de AC2 test giu API; hoac ghi ro function-local import + ly do.

### N8 [MAJOR] Consumer ghi provider failure khi frame RONG - nguoc R2, co the poison circuit 24h
- Bang chung: `plan:276-279`: `if frame is not None and not frame.empty: record True; return` roi `_circuit_record_provider(symbol_upper, source, False)` cho MOI truong hop con lai, ke ca frame rong binh thuong. Trong khi cung plan `plan:247-248` quy dinh rong KHONG phai failure (khop `tasks.py:550-551`).
- Tac dong: `_CIRCUIT_SKIP_TIMEOUT_SECONDS = 24h` (`tasks.py:131-132,207,219`); warm beat 300s chay 24/7, khong co guard gio giao dich (`vninvest_core/settings.py:778-782`, `tasks.py:1136-1199`). Sau 3 pass rong (~15 phut), key (symbol,provider) mo 24h; khi giao dich tro lai, provider bi skip -> co the mat gan tron 1 phien intraday - dung kich ban blackout slice nay dang sua. Khong co test cho nhanh nay (`plan:339` test rong o tang hydrate, adapter consumer khong chay).
- De xuat: chi `_circuit_record_provider(..., False)` trong nhanh `except` (loi that), khong ghi khi frame rong; them test consumer voi frame rong -> not called.

## Rang buoc O4/O7 co bi pha khong?

- O4: KHONG - `plan:231-234` van giu `_circuit_open(symbol)` dau loop + `skipped_circuit += 1` per-symbol.
- O7: KHONG - `plan:98,239` van giu signature `fetch_intraday_tape(symbol, page_size, bypass_cache)`; consumer nam trong `_fetch_intraday_frame` (khong doi signature cua ham nay), provider chon o vong candidate co san (`vnbroker_adapter.py:234`).
- Node them: consumer nam trong adapter nen moi caller `fetch_intraday_tape`/`warm_up_intraday_symbols` (`vnbroker_adapter.py:249-266`) cung ghi warm-circuit key; khong co trong scope plan nhung khong doi signature.

## Diem plan dung can giu (vong 4)

- `plan:66-68` AC3 da trung thuc, khong con hua "cung attempt"; giu.
- `plan:74,296` lenh health dung `/app/src`; giu.
- `plan:231-234,243-248` giu circuit cu + rong khong poison o hydrate; giu (va ap dung nguyen tac nay cho adapter, N8).
- `plan:236` timeout T tu caller; giu.
- `plan:267-285` co consumer runtime that + test `plan:342` (dung huong N2); chi can chot import va bo record rong.

## Ghi chu

- CHUA CHAY: toan bo BE test (can VPS Postgres, L-B01) va cac so do staging (IntradayTick max, warm chunk, VCI standalone) - plan tu khai `plan:50-52`; AC6 phai verify sau deploy.
- Quy trinh: harness van bao attestation mismatch cho `.planning/INTRADAY-VCI-FIRST-1216/task_plan.md`; coordinator can re-attest truoc khi qua cong.

## Ket luan

**NEED_REVISION** - N1, N3, N4: DONG. N2: consumer co nhung con N7 (import path) va N8 (record frame rong) - ca hai deu co the dong bang sua plan nho (khong phai blocker vinh vien): N7 chuyen helpers sang `vnbroker_provider_health.py`, N8 chi record khi except. N5, N6 minor. Owner waiver da dung o vong nay; neu khong con vong sua, de xuat coordinator waiver 2 dieu kien tren cho coder dong o B6 (kem test consumer + test frame rong) hoac dung slice.