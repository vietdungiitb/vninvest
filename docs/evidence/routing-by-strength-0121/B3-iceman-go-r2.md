# B3 Verdict r2 - ROUTING-BY-STRENGTH-0121 (iceman-go)

## Identity
- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode-go/beam-contributor#max`
- coder (du kien): `opencode-go/subq-savant-1.4-free#max`
- auditor (toi): `opencode-go/iceman-contributor-free` (highest-variant: none-available)
- auditor con lai: `opencode/subq-savant-1.4-free#max`
- scope: doc-only B3 round 2 review `docs/PLAN_ROUTING_BY_STRENGTH_0121.md` @ `1fc42cad5`
- da doc r1: `docs/evidence/routing-by-strength-0121/B3-iceman-go.md` (6156335d5), `docs/evidence/routing-by-strength-0121/B3-subq-oc.md` (ae2906f9e)
- worktree: `D:\Mujoco Projects\wt\routing-by-strength-0121`

## Verdict r2
**NEED_REVISION** (0 blocker, 1 major, 3 minor). O1/O2/O3/O5 da dong du huong; O4 con 1 sai lech factual ve budget sub-bucket cua `intraday_tape_history`.

## Bang dong/mo O1-O5

| O (r1) | Trang thai r2 | Evidence |
|---|---|---|
| O1 tape-history gop intraday | **DONG** | Plan 1 AC1/2.1/2.3/3.3 tach `intraday_tape_history=['DNSE']` rieng realtime. Code khop: tape history DNSE-only `vnbroker_adapter.py:1433-1555`, circuit `intraday_history` (1471/1507/1515/1596/1598/1610/1619), budget `intraday_tape_history` (1486), metrics `intraday_tape_history` (1591/1604/1613). |
| O2 ma tran fallthrough/stop | **DONG** | Plan 2.2 co ma tran 8 lop loi x 2 nhom domain. Khop semantics hien tai: daily rate-limit raise `vnbroker_adapter.py:1106-1108`; daily empty/other continue `1048-1057,1109-1110`; budget/circuit skip continue `1029-1036`; intraday realtime continue empty/exception `366-394`; price board continue `891-943`; empty khong mo circuit S2 (`_record_empty` 42-53, circuit classify 224-294). |
| O3 sanitizer explicit-source + bypass | **DONG (huong)** | Plan 3.1 liet ke 10 call site resolve/normalize + bypass (`_fetch_intraday_frame` 324-325, company default 1637, financials default 1760, get_company_financials_response 1984, view hardcode `stock_mgmt_native_views.py:1918`, symbol_group_members 1169-1208). Quy tac fail-closed ro: source ngoai chain => provider hop le dau bang + log. Preferred_provider nghia chot **FILTER, khong reorder** (2.4 rule 3) nhat quan. |
| O4 asserted key names / metrics domains | **MO 1 PHAN (major N1)** | Plan 2.3 da pin circuit/budget/metrics domain names va neu them metrics `corporate_actions`,`listing` additive (khop thieu hien tai `provider_metrics.py:21-22`). Nhung 2.3 ghi sai budget sub-bucket tape history la "dnse (default, no new sub-bucket)"; thuc te `_DNSE_SUB_BUCKET` map `intraday_tape_history -> trades` (`provider_budget.py:41-42`) va runtime dung `domain='intraday_tape_history'` (`vnbroker_adapter.py:1486`) => bucket thuc te la `dnse:trades` (cung bucket intraday realtime). Can sua de AC6/AC8 assert dung key. |
| O5 flag rollback / TESTING default | **DONG (co reservation nho)** | Plan 2.4 + AC10 co flag `PROVIDER_ROUTING_V2_ENABLED`, production default true, TESTING default false tru env explicit true; test case `test_flag_kill_switch_legacy_path` (4.1.12). Van chua liet ke tung diem moc ham (builder/resolve/wrapper) nhu mong muon r1, nhung du huong de coder khong bo sot; coi la minor reservation N3. |

## Findings moi / con sot

### N1 (major) - asserted budget sub-bucket cho `intraday_tape_history` sai
- Plan 2.3: `intraday_tape_history | ... | intraday_tape_history / dnse (default, no new sub-bucket) | intraday_tape_history`.
- Code that: `provider_budget.py:37-53` co `'intraday_tape_history': 'trades'` (line 41) va `_bucket_name` tra `dnse:{sub}` => `dnse:trades`.
- Runtime that: `vnbroker_adapter.py:1486` goi `acquire_provider_budget('DNSE', domain='intraday_tape_history', priority='backfill')`.
- He qua: neu coder/test theo plan se assert sai bucket/key cho AC6/AC8 va hieu nham isolation voi realtime trades.
- Sua plan: doi thanh `intraday_tape_history / dnse:trades (existing DNSE trades sub-bucket, shared with intraday realtime)`.

### N2 (minor) - stale instruction "them circuit check..." cho company/financials
- Plan 3.7/3.8 van noi "Them circuit check..." / "Circuit domain financials..." nhu chua co.
- Code da co: company `acquire_probe(..., domain='company')` + record/outcome (`vnbroker_adapter.py:1645-1757`); financials tuong tu (`1769-1862`).
- Khong chan implement nhung de gay patch trung; nen doi thanh "giu/ngoa circuit check hien co, them chain + sanitize".

### N3 (minor) - flag rollback chua gan ro diem moc ham
- AC10/2.4 da du y tuong, nhung chua neu ro ham nao check flag (vd `_build_intraday_source_candidates`, `_resolve_realtime_source`, `_resolve_daily_history_source`, entrypoint wrappers). Test legacy dang patch cac ham nay (`test_vnbroker_intraday_dnse_rt.py:38-47`, `test_circuit_v2.py`, `test_vnbroker_daily_history_guard.py`, data_ingest tests) nen can rule "legacy path giu ten ham/behavior cu".

### N4 (minor) - AC8/metrics cho `corporate_actions`,`listing` can noi ro wiring
- Plan 2.3/4.3 yeu cau metrics domain `corporate_actions`,`listing`; 3.9 noi "circuit domain ... neu wire; neu khong wire ... CHUA WIRE" nhung khong neu metrics recording.
- Code hien tai: ingest corporate_actions khong goi provider_metrics (`corporate_actions/ingest.py:152-225`); listing khong co circuit/budget/metrics (`vnbroker_adapter.py:1118-1208`).
- Can chot: metrics bat buoc hay optional cho 2 domain nay de AC8 khong mo ho.

## Diem dung can giu
- 8 domain split (intraday vs intraday_tape_history) la sua dung va khop code.
- Ma tran fallthrough/stop ro, giu daily rate-limit raise va empty-no-circuit invariant.
- Explicit-source sanitizer + filter (khong reorder) giai quyet dung huong bypass/config precedence.
- Rollback flag co default/test intent ro hon r1.

## Dieu kien PASS
- Sua N1 trong 2.3 (va bat ky cho nao lap lai) de asserted key names dung that.
- Lam ro N4 (metrics bat buoc cho corporate_actions/listing hay cap nhat AC8).
- N2/N3 la cleanup nho, co the sua cung lan.

Ket luan r2: **NEED_REVISION** (0 blocker, 1 major, 3 minor).
