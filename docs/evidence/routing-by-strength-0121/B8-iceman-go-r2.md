# B8 r2 Verdict - ROUTING-BY-STRENGTH-0121 (iceman-go)

## Identity
- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode-go/beam-contributor#max`
- coder: `opencode-go/subq-savant-1.4-free#max`
- auditor (toi): `opencode-go/iceman-contributor-free` (highest-variant: none-available)
- auditor con lai: `opencode/subq-savant-1.4-free#max`
- scope: B8 round 2, HEAD `60960ce11` (`fix(routing): B8 F1 company/financials fallback KBS->VCI + F6 listing credential before budget`)
- da doc: `B8-subq-oc.md` (F1 major), `gates.md` §10, diff 88604c233..60960ce11
- khong doc verdict B8 r2 slot kia truoc khi chot

## Verdict r2
**PASS** (0 blocker, 0 major). F1 dong bang bang chung tu chay.

## F1 (company/financials missing KBS->VCI fallback) - DONG
- Fix dung huong: `_company_domain_chain(source, domain)` (`vnbroker_adapter.py:1829`) lay chain tu SSOT `get_provider_chain(domain, preferred=source, soc_config=get_soc_vnbroker_config())` khi v2; legacy flag=false tra `[_resolve_realtime_source(source)]` (1 provider nhu cu).
- `fetch_company_info` / `fetch_company_financials` lap chain, thu provider ke khi per-provider tra `None` (`vnbroker_adapter.py:1844-1850`, `1977-1983`). Het chain tra contract rong cu: company `{'overview':{},'officers':[],'shareholders':[],'events':[]}`; financials `{'ratio':[],'income_statement':[],'balance_sheet':[]}`.
- Per-provider (`_fetch_company_info_from_provider`/`_fetch_company_financials_from_provider`): circuit gate skip -> None; budget/exception -> record failure + None; empty -> record empty + None; success co du lieu -> dict. Phu hop fallthrough multi-provider (kể cả rate_limited/auth/timeout/transport) cho domain company/financials.
- Explicit DNSE van fail-closed: chain di qua `get_provider_chain` (DNSE cam `company/financials` trong `provider_routing.py:37,80-85`) => DNSE khong vao chain.

## F6 (listing credential truoc budget) - DONG (theo test xanh)
- `_acquire_listing_gate` check `_resolve_dnse_listing_credentials()` truoc `acquire_probe`/budget cho DNSE (`vnbroker_adapter.py:1217-1227`).
- Test `test_listing_gate_checks_dnse_credential_before_budget` (:537) PASS trong suite 45.

## So lieu tu chay (VPS staging 14.225.255.47, image vninvest-core-api:cutover, DB tam RIENG moi lan, teardown DROP WITH (FORCE))
- Targeted 2 file, legacy: `Ran 45 tests in 0.501s, OK, RC=0`.
- Targeted 2 file, v2 explicit: `Ran 45 tests in 0.598s, OK, RC=0` (khop gates §10).
- F1 tests cu the (v2): `test_company_falls_back_to_vci_when_kbs_fails` + `test_financials_falls_back_to_vci_when_kbs_fails` PASS.

## Mutation (F1)
- Mutate `_company_domain_chain` de chi tra provider dau (`[:1]`) khi v2.
- Ket qua: 2 test F1 **FAILED (failures=2)** (`AssertionError: [] != [{'roe': 1.0}]` cho financials; company tuong tu) => fallback that su bi test bat.
- Restore code goc: 2 test **PASS (Ran 2, OK)**.

## Regression nhanh (pham vi da chay, khong phai full 304)
- v2 explicit: `market_data.tests.test_provider_budget test_vnbroker_daily_history_guard test_vnbroker_adapter_circuit_fallback test_provider_metrics test_circuit_v2` => `Ran 112 tests in 1.157s, OK (skipped=39), RC=0`.
- Chua chay full matrix 14 module/304 trong vong nay (noi ro pham vi). Gates §10 da ghi full matrix 304/12F/39skip ca 2 che do khong regression.

## Teardown
- Da xoa `/tmp/b8-slice /tmp/b8-base /tmp/b8-overlay*.tar /tmp/b8-base-backend.tar.gz /tmp/b8-run.sh /tmp/b8-run3.sh /tmp/b8-mut*.py /tmp/b8-out.txt /tmp/pr_orig.py /tmp/adapter_orig.py` tren VPS (TEARDOWN_OK). DB tam tao theo timestamp va script drop WITH (FORCE) sau moi lan chay.

## Gioi han / khong chay
- Khong chay full 304 matrix lan nua (chi focused 112 + targeted 45). 
- AC8/AC11/AC12 ops: CHUA CHAY (deploy/B9).
- Khong doc verdict r2 slot kia.

Ket luan r2: **PASS**.
