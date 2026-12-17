# B8 RE-AUDIT VERDICT - INTRADAY-VCI-FIRST-1216 (subq-go, ghe 1)

- Auditor: `opencode-go/subq-savant-1.4-free` (B3 auditor cua slice, khong phai planner/coder)
- Goc audit code: `ab27bbeab314e0c7bdc998466038cf859301231f` (= HEAD luc audit, branch `feat/intraday-vci-first-1216`)
- Coder: `opencode-go/iceman-contributor-free` (commits 67e69032a test RED, 61bba0d4c impl, ab27bbeab B7 gates)
- Base so sanh: `origin/dev` = `1e112eb3d` (merge-base cua nhanh)
- Khong doc verdict B8 ghe 2 truoc khi chot (khong co trong workspace luc audit).
- Ngay: 2026-12-17
- Moi so lieu duoi day do toi tu chay tren VPS staging bang container mot-lan `vninvest-core-api:cutover`, DB tam `b8_subq_1216` (da DROP WITH (FORCE)) va worktree tam `/tmp/wt-b8-*` (da remove/prune). Khong tin gates.md.

## Verdict: AGREE (kem reservation)

Khong con blocker/major. Source diff dong dung N7/N8 va khong pha O4/O7/T/key. So lieu do lai khop gates.md tung dong. Reservation con lai deu ngoai pham vi code B8 (ops AC4/AC6 + vai minor test-hygiene), ghi ro ai dong o dau.

## Bang so lieu TU DO vs gates.md

| Run | Commit | Lenh | Ket qua toi do | gates.md | Khop |
|---|---|---|---|---|---|
| RED | `67e69032a` | 5 module (§8.1) | `Ran 96 tests` / `FAILED (failures=9, errors=8)` exit 1 | 96 / 9F+8E exit 1 | DUNG |
| GREEN | `ab27bbeab` | 5 module (§8.1) | `Ran 96 tests` / `FAILED (failures=7, errors=1)` exit 1 | 96 / 7F+1E exit 1 | DUNG |
| DEV baseline | `1e112eb3d` | 5 module (§8.1) | `Ran 85 tests` / `FAILED (failures=7, errors=1)` exit 1 - dung 8 ten test nhu GREEN | (handoff cu: 82 / 5F) | Xem muc baseline |
| Focused new | `ab27bbeab` | 2 class contract moi | `Ran 11 tests` / `OK` exit 0 | "9 contract moi xanh" | Xem M1 |
| Import smoke | `ab27bbeab` | `django.setup(); import data_ingest.tasks, market_data.vnbroker_adapter` | `IMPORT-OK market_data.vnbroker_provider_health True` exit 0 | N7 claim | DUNG |

Lenh focused: `manage.py test --noinput -v 2 data_ingest.tests.test_tasks.IntradayVciFirstCircuitTests market_data.tests.test_vnbroker_daily_history_guard.IntradayCandidateOrderCircuitTests`.
Lenh import smoke: `python -c "import os,django; os.environ.setdefault('DJANGO_SETTINGS_MODULE','vninvest_core.settings'); django.setup(); import data_ingest.tasks, market_data.vnbroker_adapter; from data_ingest.tasks import _circuit_open_provider; from market_data.vnbroker_adapter import _circuit_open_provider as _p2; print('IMPORT-OK', _circuit_open_provider.__module__, _p2 is _circuit_open_provider)"` -> `True` (cung mot object).
## Kiem chung trong tam (tu mo file:line + tu chay)

| # | Yeu cau | Ket qua | Bang chung |
|---|---|---|---|
| 1 | N7: helpers o provider_health + re-export, khong circular | DUNG | Dinh nghia `vnbroker_provider_health.py:292-293,307-329`; adapter import tu `.vnbroker_provider_health` `vnbroker_adapter.py:24-25` (module da import san `:23-28`); tasks re-export `tasks.py:163-167`. `vnbroker_provider_health.py` khong import adapter/tasks (chi django `:26-34` + lazy `.models :88-91`; block moi chi lazy `import os`). Import smoke: IMPORT-OK, adapter va tasks dung CUNG object. |
| 2 | N8: frame rong KHONG record; exception CO record | DUNG | `vnbroker_adapter.py:247` record True khi co frame; `:249` comment guard frame rong (khong record); `:252` record False trong `except`. Test `test_intraday_frame_empty_does_not_record_provider_failure` + `test_intraday_frame_exception_records_provider_failure` PASS trong focused run. |
| 3 | Giu `_circuit_open(symbol)` dau loop + skipped_circuit | DUNG | `tasks.py:504-506` giu check + `skipped_circuit += 1`; `WarmCircuitBreakerTest` khong nam trong failing set cua GREEN run. |
| 4 | Signature `fetch_intraday_tape` khong doi | DUNG | `vnbroker_adapter.py:1076` van `(symbol, page_size=50, bypass_cache=False)`; `git diff origin/dev...ab27bbeab` khong cham dong nay. |
| 5 | Timeout T tu caller giu nguyen | DUNG | `tasks.py:508` `per_symbol_timeout = per_symbol_timeout_seconds`, `:511` truyen vao; `_fetch_tape_with_timeout` (`tasks.py:449-470`) khong bi sua trong diff. |
| 6 | Key `warm:circuit:{symbol}:{provider}` exact | DUNG | `vnbroker_provider_health.py:307-308`; `test_circuit_key_provider_exact_equality` PASS (assertEqual `'warm:circuit:VNM:KBS'`). |
| 7 | O8 empty-tape guard o hydrate | DUNG | `tasks.py:559-561` empty -> `continue` (khong record/khong failed); test `test_hydrate_empty_tape_no_circuit_poison` PASS. |
| 8 | Exception provider-key | DUNG | `tasks.py:664-667`: co `resolved_source` -> provider key, khong thi key cu; test `test_hydrate_exception_records_provider_key` PASS (called once `('VNM','VCI',False)`). |

## Baseline 7F+1E vs handoff 5F/82 - co regression khong?

KHONG. Toi chay dung 5 module tren `origin/dev` = `1e112eb3d`: `Ran 85 tests`, `FAILED (failures=7, errors=1)`, dung CUNG 8 ten test voi GREEN run tren slice. Vi vay slice khong tao failure moi; chenh lech so voi handoff cu (82/5F) la do pham vi module/luot chay khac nhau, khong so truc tiep duoc:
- 3 failure them so voi 5F nam trong `test_queue_recovery_slice_c` (module vua duoc dua vao AC5): `WarmChunkingTest.test_explicit_hot_only_false_restores_full_registry` (ERROR), `WarmPerSymbolTimeoutTest.test_no_timeout_when_disabled`, `test_slow_symbol_skipped_without_blocking_chunk`.
- 2 test sau la do mock cu khong nhan `bypass_cache`: `test_queue_recovery_slice_c.py:21` (`_empty_tape(symbol, page_size=50)`) va `:104` (`_slow(symbol, page_size=50)`) trong khi `tasks.py:457,460` luon truyen `bypass_cache=`. Loi co san tren dev, khong lien quan diff slice.
- Ket luan: baseline dung cho slice nay la 8 failure pre-existing (7F+1E), co ten; con so 5F cua handoff cu thuoc mot luot chay khac.
## Findings (khong co blocker/major)

- **M1 [MINOR] gates.md ghi "9 contract moi" nhung thuc te 11 test moi.** `IntradayVciFirstCircuitTests` co 10 + `IntradayCandidateOrderCircuitTests` 1 = 11. Trong do 9 la fail-before that (co trong RED failing set), 2 test `test_hydrate_vci_fallback_on_kbs_fail` va `test_hydrate_timeout_keeps_old_circuit_key` xanh ngay truoc impl (khong phu thuoc API moi). Khong phai loi code; nen ghi du "11 moi, 9 fail-before".
- **M2 [MINOR] `test_hydrate_vci_fallback_on_kbs_fail` khong mo phong KBS fail.** `_fake_fetch` tra thang VCI success cho moi call, khong co mock KBS raise; ten test hua qua so voi assert (L-V04). De xuat doi ten thanh `test_hydrate_warms_vci_source` hoac drive KBS that qua adapter.
- **M3 [MINOR] Hang so warm-circuit bi lap.** `tasks.py:131-132` (`_CIRCUIT_FAIL_THRESHOLD`, `_CIRCUIT_SKIP_TIMEOUT_SECONDS`) va `vnbroker_provider_health.py:292-293` (`WARM_CIRCUIT_FAIL_THRESHOLD`, `WARM_CIRCUIT_SKIP_TIMEOUT_SECONDS`) cung gia tri; threshold doc chung env nhung timeout khong. Drift neu mot noi doi.
- **M4 [MINOR] Re-export giua module.** `tasks.py:163-167` import kem `# noqa: E402` sau cac dinh nghia ham. Chay dung (import smoke OK) nhung nen dat o dau file.
- **M5 [MINOR] Hai test empty-frame co fail-before yeu.** RED cua `test_hydrate_empty_tape_no_circuit_poison` va `test_intraday_frame_empty_does_not_record_provider_failure` den tu `AttributeError` khi patch symbol moi, khong tu assert hanh vi (hanh vi empty-no-record da dung tren dev). Gia tri that nam o viec khoa hanh vi sau impl; ghi nhan, khong chan.

## Reservation (ai dong, o dau)

- **RES-1 (coordinator/ops, B9 deploy):** AC4/AC6 CHUA CHAY - can thuc thi §7.5 tren VPS trong cua so giao dich (`data_source=VCI` cho row active, xoa `warm:circuit:*`, verify `market_data_intraday_tick` max tang, warm chunk `warmed_up_count>0`). Ngoai gio = CHUA CHAY, khong PASS (L-G02).
- **RES-2 (coder, B9 - khong chan merge):** M1-M4 cleanup neu con lua; uu tien M2 (ten test trung thuc) va M3 (gop hang so).
- **RES-3 (coordinator):** harness bao attestation mismatch `.planning/INTRADAY-VCI-FIRST-1216/task_plan.md` - re-attest truoc khi qua cong.

## Ghi chu

- Khong chay duoc: AC4/AC6 (ops/deploy), cac so do staging ve VCI standalone/tick max - CHUA CHAY tu repo (plan tu khai `plan:50-52`).
- Khong doc verdict B8 ghe 2 de giu doc lap.
- Tai nguyen VPS tam da don: `git worktree list` chi con `/opt/vninvest`; DB `b8_subq_1216` da DROP WITH (FORCE).

## Ket luan

**AGREE** - code tai `ab27bbeab` dong N7/N8, khong pha O4/O7/T/key, 0 blocker + 0 major, so lieu RED/GREEN khop gates.md va baseline dev chung minh 0 regression. Cac reservation la ops AC4/AC6 (B9) va test-hygiene minor.