# B3 r2 verdict - VN-BROKER-312-UPGRADE-1219 (auditor 1: subq-oc)

- Ngay: 2026-12-19
- Doi tuong: `docs/PLAN_VN_BROKER_312_UPGRADE_1219.md` @ `61ac37509` (revision B3 vong 1)
- Worktree: `D:\Mujoco Projects\wt\vn-broker-312-upgrade-1219`
- Nguon doi chieu: vninvest worktree tren; vnbroker worktree `D:\Mujoco Projects\wt\vnbroker-harden-0120` HEAD `580d21e` (`pyproject.toml:7` version 3.12.0, `CHANGELOG.md:5` muc v3.12.0 - khong co tag v3.12.0)
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - worker/coder du kien: `opencode/muse-ember-1.1-free#max`
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max` (khong co `none-available`).
- Da doc: r1 cua toi (`B3-subq-oc.md`, add308fac) va r1 slot kia (`B3-beam.md`, ee17d60d2). KHONG doc verdict r2 slot kia (`4d6761ca8`).

## Verdict r2

**AGREE + reservation** - 0 blocker, 0 major. Revision dong du 4 objection r1 cua toi va 2 objection + 3 reservation r1 cua slot kia, co bang chung file:line dung. Con 1 minor moi (O5) va 2 reservation (R1, R2) can xu ly khi implement.

## Bang dong/mo

| Item r1 | Nguon | Trang thai r2 | Bang chung trong plan r2 / source |
|---|---|---|---|
| O1 - watchdog data-frame 600s khong xu ly khoang lang (nghi trua/pre-open/post-ATC) | toi | **DONG** | §5.3:107-132 - watchdog chi bat trong Continuous theo bang pha khop `session_phase.py:57-62`; ngoai Continuous truot moc, khong catch-up. Nhip tick CHUA DO duoc ghi nhan o §9.9:239. |
| O2 - AC5 chua chot V2 ON + mock stub sai duong | toi | **DONG** | AC5:201-206 - lenh co `PROVIDER_ROUTING_V2_ENABLED=true`; patch `ProviderRegistry._registry` dung key `('company','dnse')`/`('financial','dnse')` (toi tu kiem `vnbroker/core/registry.py:90,140-151`, `vnbroker/base.py:109-129`, key that tu `explorer/dnse/company.py:132`, `finance.py:153`, `api/company.py:10`, `api/financial.py:11`); ghi chu legacy V2-off o :206. |
| O3 - AST gate chi bat Attribute access | toi | **DONG** | §5.6:161-167 - gate bat Attribute / getattr-setattr-hasattr-delattr literal (sau fold) / Subscript `__dict__`-`vars` / Constant string; self-test 5 mau gieo (getattr, setattr, `__dict__`, chuoi ghep, attribute) + control source sach = 0 + chay tren file that = 0 (L-V01). Gate nam trong `test_dnse_ws_stream_public_api.py`, la ham thuan `find_private_api_violations(source)` nen tu do duoc ve thiet ke. |
| O4 - prodpath:77-79 assert control frame stamp watchdog | toi | **DONG** | §5.6:158-161 + AC3:194-196 - control: `captured == []` va `_last_data_frame_ts` khong doi, bo `assertGreater(_last_frame_ts,0)`; data: tick + `_last_data_frame_ts > 0`. |
| O1 (beam) - cung van de prodpath control-frame | beam | **DONG** | Nhu tren. |
| O2 (beam) - AC4 thieu module cham vnbroker truc tiep | beam | **DONG** | AC4:197-200 bo sung `data_ingest.tests.test_tasks`, `test_backfill_tasks`, `market_data.tests.test_cafef_contract/fallback/importer`, `test_corporate_action_ingest`; toi da glob xac nhan cac module ton tai; baseline module bo sung ghi `CHUA DO` + B1 do truoc khi nang pin (§4:71, AC4:199). |
| R1/R3 (beam) - dispatcher drop / consumer lag | beam | **DONG (ghi nhan)** | §9.7:237, §9.8:238 - `CHUA DO`, defer, khong refactor. |
| R2 (beam) - AC5 legacy source='DNSE' | beam | **DONG (ghi nhan)** | AC5:206 ghi ro legacy V2-off + source='DNSE' -> facade fallback, khong phai duong production. |

## Findings moi do revision (khong chan)

### O5 (minor) - Hai test pha co khoang chay vuot bien vao Continuous, se do theo dung co che plan

§5.3:127-129: `test_watchdog_skips_preopen` (08:45 + 90 phut) va `test_watchdog_skips_lunch` (11:45 + 90 phut). Voi co che da mo ta (:123-124, mock clock tang dan), 08:45+90' = 10:15 va 11:45+90' = 13:15 deu nam trong Continuous; sau 600s khong tick trong Continuous watchdog SE ban (dung thiet ke). Test nhu viet se do hoac phai hieu la "khong disconnect trong phan thuoc pha lang". De nghi: gioi han khoang assert trong pha (vi du 08:45 -> 09:14:59; 11:45 -> 12:59:59) hoac assert "khong disconnect truoc bien pha, bat dau dem lai tu bien". `test_watchdog_skips_atc` (14:35+30') khong vuot bien nen on.

### R1 (reservation) - Fallback env cu khong duoc nhac

§5.3:125 chi noi fallback cfg key cu `watchdog_seconds` (DB row). Env cu `DNSE_WS_WATCHDOG_SECONDS` (`dnse_ws_stream.py:160`) khong co fallback: neu VPS env con set bien cu, sau deploy nguong im lang doi tu 240 sang default 600. Repo khong file nao set bien nay (da grep), nhung env VPS ngoai repo chua kiem. De nghi: doc env cu 1 vong kem log deprecation, hoac verify VPS env truoc deploy va ghi ket qua.

### R2 (reservation) - Pham vi fallback va ten attribute `_last_data_frame_ts` chua chot

Plan dung ten moi `_last_data_frame_ts` (:123, :159-160) va `data_watchdog_seconds` (:125) nhung khong noi ro: (a) fallback key cu nam o loader (`load_dnse_ws_config`) hay ca cho service doc cfg (runtime tests truyen thang `watchdog_seconds`, `test_dnse_ws_stream_runtime.py:356,587`); (b) attribute `_last_frame_ts` hien dung o nhieu noi cho metric/gap detection (`dnse_ws_stream.py:737,751-752,846,951,1065,1122,1189`) - doi ten hay giu 2 attribute? De nghi chot 1 cho doc duy nhat (loader) va 1 attribute duy nhat, cap nhat het usage.

## Da tu kiem trong r2 (file:line)

- Moc pha: `market_data/session_phase.py:57-62` khop dung bang §5.3:113-120 (ATO `9:00:00-9:14:59`, ATC `14:30:01-14:59:59`, Continuous `9:15:00-11:30:00` va `13:00:00-14:30:00`, bien 11:30:00 va 14:30:00 thuoc Continuous).
- Registry: `vnbroker/core/registry.py:90` dict, `:140-151` get; `vnbroker/base.py:109-129` instantiate tu registry.
- `_to_vn_day_bounds`: van con `vnbroker/explorer/dnse/quote.py:118` -> non-goal §3:56 dung, tape history an toan.
- AC4 labels: tat ca module ton tai (`market_data/tests/test_cafef_*.py`, `test_corporate_action_ingest.py`, `data_ingest/tests/test_tasks.py`, `test_backfill_tasks.py`).
- Dockerfile/PyPI va rollback: giu nguyen ket luan r1 (Dockerfile:22,47; layer cache theo noi dung requirements) - revision khong doi phan nay.

## CHUA DO / CHUA CHAY

- Nhip tick that theo pha - §9.9 `CHUA DO` (dung L-G02).
- Baseline cac module bo sung AC4 - §4:71 `CHUA DO`, B1 do tren VPS.
- Baseline S3 44 tests / 125 tests - van can VPS, chua chay tu checkout nay.
- `vnbroker==3.12.0` tren PyPI - local co wheel `dist/vnbroker-3.12.0-py3-none-any.whl`, PyPI chua kiem tu day (§6.1 CHUA XAC MINH - dung).

## Ghi chu

- Plan r2 con 2 loi format nho (bullet bi gop dong): `:161` (`...trong src/).- test_dnse_ws_stream_public_api.py`) va `:167` (`... file that => 0.  - Assert source...`). Chi la trinh bay.
- Khong doc verdict r2 slot kia; ket luan nay dua tren plan 61ac37509 va source 2 repo.

## Ket luan

Revision B3 vong 1 dat cong: khong con blocker/major. AGREE de dispatch coder, kem O5 (sua khoang test pha) va R1/R2 (fallback env/attribute) xu ly trong luc implement.