# B3 Verdict r3 - ROUTING-BY-STRENGTH-0121 (iceman-go)

## Identity
- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode-go/beam-contributor#max`
- coder (du kien): `opencode-go/subq-savant-1.4-free#max`
- auditor (toi): `opencode-go/iceman-contributor-free` (highest-variant: none-available)
- auditor con lai: `opencode/subq-savant-1.4-free#max`
- scope: doc-only B3 round 3 review `docs/PLAN_ROUTING_BY_STRENGTH_0121.md` @ `948d0848a`
- da doc r2: `docs/evidence/routing-by-strength-0121/B3-iceman-go-r2.md` (1804df514), `docs/evidence/routing-by-strength-0121/B3-subq-oc-r2.md` (0e09584b2)
- worktree: `D:\Mujoco Projects\wt\routing-by-strength-0121`

## Verdict r3
**AGREE + reservation (minor).** 0 blocker, 0 major. Plan da dong cac diem r2/r1 da yeu cau; con 2 minor can coder chu y khi implement.

## Bang dong/mo

| Item | Trang thai r3 | Evidence |
|---|---|---|
| N1 bucket tape-history | **DONG** | Plan 2.3: `intraday_tape_history ... dnse:trades (shared with intraday realtime)`; 3.3: "bucket dnse:trades, shared with realtime"; 4.3 ky vong `core:1:budget:dnse:trades` dung chung. Khop code: `_DNSE_SUB_BUCKET['intraday_tape_history']='trades'` (`provider_budget.py:41-42`), runtime `acquire_provider_budget('DNSE', domain='intraday_tape_history')` (`vnbroker_adapter.py:1486`). |
| N2 stale "them circuit check" company/financials | **DONG** | Plan 3.7/3.8 ghi ro "Circuit check hien co acquire_probe..." giu nguyen, S4 chi them chain+sanitize. Khop code: company `acquire_probe(...,'company')` (`vnbroker_adapter.py:1645-1757`), financials (`1769-1862`). |
| N3 flag hook pin | **DONG (du huong)** | Plan 2.4/2.5: "Flag hook ... kiem tai moi ham resolve/wrapper/builder; flag false => giu behavior legacy hien tai (khong doi ten ham); flag true => goi get_provider_chain...". AC10 + test 4.1.12 + matrix 2 che do 4.2. |
| N4 metrics/circuit/budget wiring corporate_actions + listing | **DONG** | Plan 3.9: attach circuit/metrics domain `corporate_actions`, empty=>outcome empty, exception=>classify+record failure+re-raise normalized error, no fallback. 3.10: attach circuit/budget/metrics domain `listing`, DNSE credential skip+log, seed source = provider thanh cong cuoi / VCI neu fail het. Khop kha nang code: ingest hien VCI-only khong metrics (`corporate_actions/ingest.py:152-225`) co the them record; listing (`vnbroker_adapter.py:1118-1208`) co the them circuit/budget/metrics. |
| O1r call-site domain table | **DONG** | Plan 2.4 bang gan domain gom du 721/832/951/1124/1170/2150 + normalize:446 + bypass/hardcodes/4 management commands (`reanchor_provider_cohort.py:43`, `reanchor_all_to_provider.py:55`, `fill_missing_adj_close.py:35`, `backfill_adj_close_legacy.py:107`). Signature de xuat them `domain` cho `_normalize_supported_source`/`_resolve_*` khop nhu cau (code hien khong co domain: `vnbroker_adapter.py:446,488`). |
| O5r AC8 do duoc | **DONG** | Plan 4.3 co bang PASS/FAIL voi budget key literal (`core:1:budget:dnse:trades`, `dnse:meta` absent/0, vci/kbs), circuit key, metrics keys gom `realtime_price` (`metrics:provider:VCI:realtime_price:success:1h`) + tape history + company/financials/listing; co ky vong PASS ro va lenh do. |

## Minor con lai (khong chan)

### M1 (minor) - `realtime_price` row trong 2.3 de gay nham "routing domain" thu 9
- Plan 2.3 co dong `realtime_price (resolver domain for fetch_realtime_price)` nhung AC1/2.1 constant chi dinh 8 routing domain.
- Y dung da ro o bang (chain price_board, keys realtime_price rieng), nhung coder co the hieu nham can them vao `DOMAIN_PROVIDER_ROUTING`.
- Goi y implement: giu 8 key trong constant; map entrypoint realtime_price -> routing domain `price_board`, telemetry/circuit/budget dung key `realtime_price` nhu 2.3.

### M2 (minor) - 3.9 "re-raise normalized error" can giu nguyen contract hien tai
- `corporate_actions/ingest.py:177-178` hien normalize + raise `normalize_provider_error(exc)`.
- Plan 3.9 noi "re-raise normalized error" (ok) nhung coder can khong doi thanh swallow sau khi da them circuit/metrics; can dam bao log/metric ghi truoc khi raise.

## Kiem tra loi moi do revision 2
- Khong thay major/blocker moi. Cac sua N1/N2/N3/N4/O1r/O5r deu nhat quan voi code da doc.

Ket luan r3: **AGREE + reservation (M1, M2 minor).** Du dieu kien 0 blocker + 0 major.
