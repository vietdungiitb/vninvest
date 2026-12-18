# B3 Verdict - ROUTING-BY-STRENGTH-0121 (iceman-go)

## Identity
- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode-go/beam-contributor#max`
- coder (du kien): `opencode-go/subq-savant-1.4-free#max`
- auditor (toi): `opencode-go/iceman-contributor-free` (highest-variant: none-available)
- auditor con lai: `opencode/subq-savant-1.4-free#max`
- scope: doc-only review plan `docs/PLAN_ROUTING_BY_STRENGTH_0121.md` @ `42587e77a`
- worktree: `D:\Mujoco Projects\wt\routing-by-strength-0121`

## Verdict
**NEED_REVISION** (O1-O5). Plan co khung dung huong nhung chua du chac de implement khong doi semantics/khong bo sot entrypoint.

## Bang kiem citation / entrypoint / mapping

| Hang muc | Evidence code | Danh gia |
|---|---|---|
| Intraday RT candidates | `vnbroker_adapter.py:199-210` (`_build_intraday_source_candidates` = preferred + VCI/KBS/DNSE/SSI, filter availability) | Dung voi plan sec 0.1. |
| Intraday RT entrypoint | `vnbroker_adapter.py:320-394` loop candidates; circuit domain `realtime` (332/359/367/379); budget `intraday` (347/352); metrics `intraday` (362/370/383); empty continues; exception records failure then continues | Plan 2.2/3.1 khop ten domain. Nhung semantics fallback chua duoc dac ta (xem O2). |
| Realtime price | `vnbroker_adapter.py:712-772` single-source `_resolve_realtime_source` (721), circuit/budget/metrics `realtime_price` (725/737/741/750/760/771) | Plan map routing domain `price_board` nhung giu circuit/budget/metrics `realtime_price` la hop ly. Can noi ro sanitize explicit `source`. |
| Price board batch | `vnbroker_adapter.py:796-943` resolve realtime source (832), hard restrict DNSE/SSI -> VCI (833-838), candidates primary+KBS (839-844), circuit/budget/metrics `price_board` (851/863/868/894/899/927/930/934/937) | Plan 2.2/3.3 khop. Hien co hanh vi override DNSE/SSI; plan phai bao toan/lam ro khi routing V2 bat. |
| Daily history | `vnbroker_adapter.py:975-1116` resolve by `_resolve_daily_history_source` (988), SOC fallback_providers merged (995-1011), DNSE hard-disabled (505-535), circuit/budget/metrics `daily` (1026/1034/1051/1078/1097-1108); **rate_limited => raise `VnbrokerRateLimitError` (1106-1108), cac loi khac continue (1109-1110), empty continue (1048-1057)** | Plan 3.2 dung huong. O2/O3: can matrix stop-vs-fallback ro rang. |
| Listing | `vnbroker_adapter.py:1118-1161` chi 1 source `_resolve_realtime_source` (1124), no circuit/budget, fallback seed rows (1160); symbol-group members `1169-1208` also direct resolve, no circuit/budget | Plan cover fetch_listing_symbols nhung **bo sot `fetch_symbol_group_members`** (O3). |
| Company info | `vnbroker_adapter.py:1637-1759` default `source='KBS'` (1637), circuit/budget/metrics `company` (1645/1656/1704/1720/1728/1735/1742/1747/1757), no source chain | Plan 3.5 dung. Caller view hardcode KBS (`stock_mgmt_native_views.py:1918`) va function nhan source tu caller -> can sanitize ro (O3). |
| Company financials | `vnbroker_adapter.py:1760-1864` default KBS, circuit/budget/metrics `financials` (1769/1780/1811/1828/1837/1848/1853/1862); `get_company_financials_response` hardcodes `source='KBS'` (1984) | Plan 3.6 co nhac ca 2 ham nhung chua neu hardcode can thay doi/cach giu backward compat (O3). |
| Corporate actions ingest | `corporate_actions/ingest.py:152-225` VCI only (`VCICompany`, no fallback, no circuit/budget) | Khop AC4/plan 2.5. Chua co metrics/circuit domain. |
| Provider budget mapping | `provider_budget.py:37-53` DNSE sub-bucket map (`company/financials/meta`, `daily/ohlc`, `intraday/trades` only); `_bucket_name` fallback DNSE->`dnse` else provider (231-241) | Domain key company/financials/daily/intraday/intraday_tape_history khop mapping hien huu. `price_board/corporate_actions/listing` se roi vao default bucket (acceptable) nhung plan nen ghi ro. |
| Circuit | `vnbroker_provider_health.py:142,1068,1145,1218` domain-aware state key `{provider}:{domain}` / acquire/is_open/record_outcome; `classify_provider_error` treats empty/rate_limited/auth/quota/timeout/transport distinctly (224-294) | Khop plan 2.2 isolation key. Nhung fallback semantics phai bam classify + hanh vi caller (O2). |
| Metrics domains | `provider_metrics.py:21-22` DOMAINS = daily,intraday,intraday_tape_history,price_board,realtime_price,company,financials (khong co `corporate_actions`,`listing`) | Mau thuan nhe voi AC8 neu khong them domain (O4). |
| SOC/preferred config | `service_ops/domain_configs/vnbroker.py:170-275` co `preferred_provider`, `fallback_providers`, validation; `vnbroker_adapter.py:446-485` `_normalize_supported_source` doc SOC preferred + runtime `data_source` | Plan 2.3 dung huong "bang thang, config advisory" nhung can chi ro switch point/legacy mode (O5). |
| Callers ngoai adapter | `data_ingest/tasks.py:773-794,921,1448,2795,2949` goi daily/listing/intraday_tape_history; `stock_mgmt_native_views.py:1536-1542,1887-1918,3649-3659,3952-4109` goi listing/company/financials/group members; `management/commands/*` goi daily truc tiep voi source='VCI' | Adapter-level wiring bao phu da so, nhung explicit-source callers la bypass risk neu khong sanitize nhat quan (O3). |

## Objections (NEED_REVISION)

### O1 (major) - `intraday_tape_history` khong tuong thich chain intraday VCI/KBS
- Evidence: `vnbroker_adapter.py:1433-1555` `fetch_intraday_tape_history(...)` chi khoi tao DNSE (`_dnse_quote`, `q.intraday`, DNSE raw trades), default `source='dnse'` (1439), khong co nhanh VCI/KBS.
- Plan: 2.2/3.1 dat `fetch_intraday_tape_history` vao routing domain `intraday = DNSE,VCI,KBS`.
- Yeu cau sua plan: tach ro "intraday realtime" vs "intraday tape history (DNSE-only historical)" hoac dinh nghia ro chain thuc thi duoc. Neu giu DNSE-only, ghi ro domain/chain la `[DNSE]` cho tape history va neu ro fallback nao KHONG ton tai.

### O2 (major) - Fallback/stop semantics chua duoc dac ta, co nguy co doi hanh vi an toan
- Evidence: daily history empty => tiep (`vnbroker_adapter.py:1048-1057`), rate_limited => `raise VnbrokerRateLimitError` dung fallback (`1106-1108`), loi khac => continue (`1109-1110`), budget denied/circuit gate skip => continue (`1029-1036`). Intraday realtime continue tren empty/exception (`366-394`). Price board continue tren exception/empty (`891-943`).
- Plan: AC2/sec 2.1 noi chung "fail hoac circuit-open..." va "timeout ... xuong provider ke" nhung khong neu ro rate-limit/auth/quota/empty/transport.
- Yeu cau sua plan: them ma tran ro cho tung domain: `circuit_open/budget_denied/empty/timeout/transport/auth/quota_exhausted/rate_limited => fallthrough hay stop` + ly do (giu invariant S2: empty khong mo circuit; va hanh vi rate-limit hien tai cua daily).

### O3 (major) - Entrypoint/bypass va explicit-source callers chua duoc khoa het
- Evidence: `fetch_symbol_group_members` dung `_resolve_realtime_source` truc tiep, khong chain/circuit/budget (`vnbroker_adapter.py:1169-1208`), duoc goi boi view sync groups (`stock_mgmt_native_views.py:3952,4045,4055,4109`). `get_company_financials_response` hardcode `source='KBS'` (`vnbroker_adapter.py:1984`); view company info hardcode KBS (`stock_mgmt_native_views.py:1918`). Commands pin source `VCI` (`market_data/management/commands/reanchor_provider_cohort.py:43`, `fill_missing_adj_close.py:35`, `backfill_adj_close_legacy.py:107`, `reanchor_all_to_provider.py:55`).
- Plan: da cover 6 entrypoint chinh + listing/company/financials/corporate_actions, nhung chua liet ke `fetch_symbol_group_members` va chua quy tac cho explicit-source callers.
- Yeu cau sua plan: bo sung entrypoint `fetch_symbol_group_members` (hoac neu ro ngoai scope vi sao an toan), va quy tac "explicit source arg" di qua sanitizer/table-wins (DNSE cam domain van bi chan) + cach xu ly command pin-source (giu/override/flag).

### O4 (major) - Metrics/circuit-budget domain naming can "pin" de AC6/AC8 do duoc
- Evidence: `provider_metrics.py:21-22` chua co `corporate_actions`, `listing`. Budget DNSE sub-bucket chi co trades/ohlc/meta (`provider_budget.py:37-53`); domain moi se map ve bucket mac dinh. Circuit/budget/metrics keys hien lech ten hop le nhung de nham (`realtime` vs `intraday`, `intraday_history` vs `intraday_tape_history`).
- Plan: 2.2 co bang mapping nhung AC8/AC6 chua pin du ten key thuc se assert (metric domain string, circuit domain string, budget domain string).
- Yeu cau sua plan: them bang "asserted key names" cho test AC6/AC8; neu them metric domain thi liet ke ro; neu khong them thi sua AC8/2.2 cho dung kha nang do.

### O5 (minor-major) - Rollback flag chua co diem moc code/test
- Evidence: khong co `PROVIDER_ROUTING_V2_ENABLED` trong codebase (`rg` khong thay). Nhieu test dang patch `_build_intraday_source_candidates` / `_resolve_*` / `get_soc_vnbroker_config` (`tests/test_vnbroker_intraday_dnse_rt.py:38-47`, `test_circuit_v2.py`, `test_vnbroker_daily_history_guard.py`, data_ingest tests).
- Plan: 2.3 neu flag default true prod / false test, false => legacy.
- Yeu cau sua plan: ghi ro cac ham/entrypoint se check flag (builder/resolve/wrapper), va chien luoc test: test legacy giu nguyen path cu; test V2 bat flag tuong minh.

## Diem dung can giu
- Bang 7 domain va thu tu trong plan khop DNSE_PRIMARY_STRATEGY_PLAN (sec 2.1/AC1).
- Chon **constant code-level** cho bang la dung cho bat bien an toan (AC9/DNSE-forbidden) - SOC khong nen la nguon mo rong chain.
- Giu domain isolation theo circuit/budget key hien huu (2.2) la dung voi S2 architecture.
- Corporate actions VCI-only va listing co DNSE cuoi chain la dung intent.
- Co nhac rollback flag, post-deploy CHUA CHAY, va L-V04/L-G02.

## Dieu kien de PASS/AGREE
- Giai quyet O1-O4 bang sua plan cu the (mapping + semantics + entrypoint/bypass + asserted keys).
- O5 can neu ro diem moc flag/test de coder khong pha regression matrix.

Ket luan: **NEED_REVISION**.
