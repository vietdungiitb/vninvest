# PLAN: ROUTING-BY-STRENGTH-0121 — S4 Routing theo the manh provider (DNSE-primary)

> Slice ID: `ROUTING-BY-STRENGTH-0121` · Branch: `feat/routing-by-strength-0121` · Claim: `ROUTING-BY-STRENGTH-0121` (CAS in-progress, heartbeat dau phien).
> Tac gia plan: planner Tier-E `opencode-go/beam-contributor#max`. Chi planning, **KHONG sua source**.
> Boi canh: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` rev2 §7.4, §8 dong 225, §9.1 O6; predecessor `docs/PLAN_CIRCUIT_V2_0120.md` (S2), `docs/PLAN_PROVIDER_BUDGET_0120.md` (S1), `docs/PLAN_CUT_DUPLICATE_LOAD_0121.md` (S6).
> Muc tieu: SSOT bang `DOMAIN_PROVIDER_ROUTING` 7 domain, wire moi entrypoint REST qua bang, bat bien DNSE cam company/financials/daily, corporate_actions chi VCI, listing VCI/KBS->DNSE, fail-closed config tay sai, tuong thich `preferred_provider`, circuit/budget theo dung domain key.
> **KHONG lam**: WS S3, daily DNSE S10, sua budget/circuit/gate S6, thay doi schema DB, engine/widget.

## 0. Pham vi & bang chung da tu mo doc

**HEAD dau phien:** worktree `D:\Mujoco Projects\wt\routing-by-strength-0121`, branch `feat/routing-by-strength-0121`, commit `5b10f733d` (claim in-progress).

| # | Claim | File:line da tu doc | Ket qua |
|---|---|---|---|
| 1 | Intraday source candidates + fallback | `packages/core/backend/src/market_data/vnbroker_adapter.py:199-210` | `_build_intraday_source_candidates(preferred)` currently `[preferred] + VCI/KBS/DNSE/SSI` |
| 2 | Intraday realtime entrypoint | `vnbroker_adapter.py:320-394` | circuit domain `realtime`, budget domain `intraday`, metrics `intraday` |
| 3 | Realtime price entrypoint | `vnbroker_adapter.py:712-772` | circuit `realtime_price`, budget `realtime_price`, metrics `realtime_price` |
| 4 | Price board entrypoint | `vnbroker_adapter.py:796-942` | circuit `price_board`, budget `price_board`, metrics `price_board` |
| 5 | Daily history entrypoint | `vnbroker_adapter.py:975-1116` | circuit `daily`, budget `daily`, metrics `daily`; DNSE hard-disabled |
| 6 | Listing entrypoint | `vnbroker_adapter.py:1118-1161` | resolves realtime source, no circuit/budget currently |
| 7 | Company info entrypoint | `vnbroker_adapter.py:1637-1759` | source default `KBS`; no chain currently |
| 8 | Company financials entrypoint | `vnbroker_adapter.py:1760-1864` | source default `KBS`; no chain currently |
| 9 | Corporate actions ingest | `packages/core/backend/src/market_data/corporate_actions/ingest.py:152-225` | VCI only, `VCICompany` |
| 10 | DNSE sub-bucket mapping | `packages/core/backend/src/market_data/provider_budget.py:37-53` | `company/financials/meta`, `daily/ohlc`, `intraday/trades` |
| 11 | Budget acquire | `provider_budget.py:338-401` | `_bucket_name(provider, domain)`; non-DNSE bucket = provider |
| 12 | Circuit state key | `packages/core/backend/src/market_data/vnbroker_provider_health.py:194-200` | `{prefix}:circuit:{provider}:{domain}` |
| 13 | acquire_probe/is_circuit_open | `vnbroker_provider_health.py:1068-1179` | domain-aware, no transition in `is_circuit_open` |
| 14 | SOC config schema | `packages/core/backend/src/service_ops/domain_configs/vnbroker.py:158-275` | `preferred_provider`, `fallback_providers`, per-provider config |
| 15 | Provider catalog | `packages/core/backend/src/service_ops/provider_catalog.py:8-36` | `vci`, `kbs`, `dnse`, `ssi` |
| 16 | Provider metrics domains | `packages/core/backend/src/market_data/provider_metrics.py:19-23` | `daily,intraday,...,company,financials` |
| 17 | Strategy routing table | `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md:160-176,225` | S4 dependency S1/S2; 7 business domains |

**SCOPE (file se cham trong B6):**
- `packages/core/backend/src/market_data/provider_routing.py` (moi) — SSOT bang + helper.
- `packages/core/backend/src/market_data/vnbroker_adapter.py` — wire chain vao 6 entrypoint hien co.
- `packages/core/backend/src/market_data/corporate_actions/ingest.py` — guard VCI-only + circuit domain.
- `packages/core/backend/src/market_data/provider_metrics.py` — them domain `corporate_actions`, `listing` (additive) neu can.
- Tests moi/cap nhat trong `packages/core/backend/src/market_data/tests/` va `data_ingest/tests/`.

**Shared-file DENY LIST:** khong sua `AGENTS.md`, `AUDIT_LEDGER.md`, `plans/**`, budget, `package.json`, beat schedule trong `settings.py` (chi doc). Neu can ghi ledger, di qua `npm run ledger:pending/flush`.

**Non-goals:** WS S3, daily DNSE S10, sua budget/circuit/gate S6, thay doi schema DB, engine/widget, fake data.

## 1. Muc tieu + AC

- **AC1 (SSOT 7 domain):** Given `DOMAIN_PROVIDER_ROUTING` duoc import, When doc 7 key, Then dung thu tu:
  - `intraday = ['DNSE','VCI','KBS']`
  - `daily = ['VCI','KBS']`
  - `price_board = ['VCI','KBS']`
  - `company = ['KBS','VCI']`
  - `financials = ['KBS','VCI']`
  - `corporate_actions = ['VCI']`
  - `listing = ['VCI','KBS','DNSE']`
  Test doc bang dung thu tu tung domain (L-V04 duong tinh).
- **AC2 (wire entrypoint):** Given mock provider dau fail hoac circuit-open, When goi entrypoint, Then provider ke tiep duoc goi; dem call tung provider; provider ngoai bang khong bao gio duoc goi.
- **AC3 (DNSE cam domain):** Given domain `company`, `financials`, `daily`, When config tay/preferred/source dat DNSE dau hoac trong fallback, Then DNSE khong duoc goi; provider hop le dau bang chay; test am tinh DNSE call count = 0 + duong tinh provider hop le call count > 0.
- **AC4 (corporate_actions VCI only):** Given VCI fail, When sync corporate actions, Then dung sach, khong goi KBS/DNSE; tra rong/loi da classify.
- **AC5 (listing order):** Given VCI/KBS fail, When fetch listing, Then thu tu VCI -> KBS -> DNSE; seed fallback chi source cuoi cung trong chain.
- **AC6 (domain isolation):** Given provider bi circuit-open o domain A, When goi domain B, Then B khong bi chan; budget key theo domain dung (`budget:{provider}:{domain}` / circuit `{prefix}:circuit:{provider}:{domain}`).
- **AC7 (regression):** Given baseline pin commit `5b10f733d`, When chay regression matrix, Then khong do moi (pre-existing fail phai ghi ten + ly do).
- **AC8 (post-deploy):** Verify routing tren staging bang metrics theo provider/domain sau deploy; neu chua deploy ghi `CHUA CHAY` (khong suy dien PASS).
- **AC9 (config tay sai):** Given SOC/config tay dat DNSE o domain cam hoac provider la/unknown, When resolve chain, Then fail-closed ve provider hop le dau bang + log `PROVIDER_ROUTING_CONFIG_IGNORED` hoac `PROVIDER_ROUTING_DNSE_FORBIDDEN` / `PROVIDER_ROUTING_UNSUPPORTED`; test.

## 2. Kien truc & API contract

### 2.1 Vi tri bang + quyet dinh seed DB vs constant

**Quyet dinh:** bang la **constant code-level** trong module moi `packages/core/backend/src/market_data/provider_routing.py`, khong seed DB/SOC.

Ly do:
1. Bang chua **bat bien an toan** (DNSE cam company/financials/daily; corporate_actions chi VCI). Neu dat trong SOC/DB, operator hoac config tay co the pha bat bien va lam route sai.
2. SOC (`ServiceConfig`) la noi operator thay threshold/budget/circuit an toan; chain provider la policy san pham, phai review code + PR.
3. Constant import-time giup test doc bang deterministic, khong phu thuoc DB/Redis; AC1 khong can DB.
4. SOC config van co the **thu hep** chain (chi provider hop le trong bang) nhung khong the **mo rong/them** provider hoac doi thu tu bat bien.

API de xuat (planning, coder implement toi thieu):
```python
DOMAIN_PROVIDER_ROUTING: dict[str, tuple[str, ...]] = {
    'intraday': ('DNSE', 'VCI', 'KBS'),
    'daily': ('VCI', 'KBS'),
    'price_board': ('VCI', 'KBS'),
    'company': ('KBS', 'VCI'),
    'financials': ('KBS', 'VCI'),
    'corporate_actions': ('VCI',),
    'listing': ('VCI', 'KBS', 'DNSE'),
}

def get_provider_chain(domain: str, *, preferred: str | None = None, soc_config: dict | None = None) -> list[str]:
    """Tra chain da sanitize; table wins, config chi co the thu hep/thu tu hop le."""
```

Quy tac sanitize (fail-closed):
- domain khong co trong bang => tra `[]` + log `PROVIDER_ROUTING_UNKNOWN_DOMAIN` (caller fail-closed, khong goi provider).
- provider tu `preferred`/SOC/legacy chi duoc giu neu nam trong chain bang cua domain.
- DNSE bi loai khoi `daily`, `company`, `financials` ke ca khi config tay dat DNSE; log `PROVIDER_ROUTING_DNSE_FORBIDDEN`.
- provider khong thuoc `_SUPPORTED_PROVIDER_SOURCES` hoac khong available (SSI thieu key) bi loai; log `PROVIDER_ROUTING_UNAVAILABLE`.
- Neu sau sanitize rong => tra `[chain[0]]` (provider hop le dau bang) + log `PROVIDER_ROUTING_FAIL_CLOSED`.
- `corporate_actions` luon `[VCI]` (khong fallback).
- `listing` luon ket thuc bang DNSE neu VCI/KBS fail.

### 2.2 Mapping entrypoint -> domain key -> circuit/budget/metrics

| Entrypoint | Routing domain | Circuit domain | Budget domain | Metrics domain | Ghi chu |
|---|---|---|---|---|---|
| `_fetch_intraday_frame` (REST tape realtime) | `intraday` | `realtime` | `intraday` | `intraday` | DNSE->VCI->KBS |
| `fetch_intraday_tape_history` (backfill) | `intraday` | `intraday_history` | `intraday_tape_history` | `intraday_tape_history` | DNSE primary, fail-closed neu thieu cred |
| `fetch_daily_history` | `daily` | `daily` | `daily` | `daily` | VCI->KBS, DNSE cam |
| `fetch_price_board_snapshots_batch` | `price_board` | `price_board` | `price_board` | `price_board` | VCI->KBS |
| `fetch_price_board_snapshot` | `price_board` | `price_board` | `price_board` | `price_board` | wrapper |
| `fetch_realtime_price` | `price_board` | `realtime_price` | `realtime_price` | `realtime_price` | live price snapshot, VCI->KBS |
| `fetch_company_info` | `company` | `company` | `company` | `company` | KBS->VCI, DNSE cam |
| `fetch_company_financials` / `get_company_financials_response` | `financials` | `financials` | `financials` | `financials` | KBS->VCI, DNSE cam |
| `market_data.corporate_actions.ingest.fetch_corporate_actions` | `corporate_actions` | `corporate_actions` | `corporate_actions` | `corporate_actions` (additive) | VCI only |
| `fetch_listing_symbols` / `fetch_symbol_group_members` | `listing` | `listing` | `listing` | `listing` (additive) | VCI/KBS->DNSE |

Ghi chu domain isolation: routing domain co the gop nhieu circuit domain (vd `intraday` gop `realtime` + `intraday_history`), nhung circuit/budget van theo domain da dung o S2; provider bi circuit-open o `realtime` khong chan `daily`/`company`. AC6 kiem theo circuit domain hien huu.

### 2.3 Tuong thich `preferred_provider` / runtime config

**Quyet dinh:** **bang thang**, config chi advisory.

Hien trang:
- `VnbrokerRuntimeConfig.data_source` (DB) va SOC `preferred_provider` dang drive `_normalize_supported_source` (`vnbroker_adapter.py:446-485`).
- SOC `fallback_providers` drive `fetch_daily_history` fallback (`vnbroker_adapter.py:995-1011`).

Migration path S4:
1. Giu field cu de khong pha console/operator; khong xoa schema.
2. `_normalize_supported_source` va cac candidate builder chuyen sang goi `get_provider_chain(domain, preferred=..., soc_config=...)`.
3. `preferred_provider` neu hop le trong chain cua domain => chi co the giu provider do neu no da nam trong chain; **khong** duoc day DNSE len dau domain cam. Neu `preferred_provider` khong nam trong chain => bo qua + log `PROVIDER_ROUTING_CONFIG_IGNORED`.
4. SOC `fallback_providers` duoc loc theo chain; provider ngoai chain bi loai + log.
5. Env kill-switch `PROVIDER_ROUTING_V2_ENABLED`:
   - production default `true`
   - TESTING default `false` tru khi env set tuong minh `true` (pattern S1/S2)
   - `false` => giu behavior cu (`_normalize_supported_source` legacy) de rollback that.

### 2.4 KBS IP-block tu VPS

Routing khong loai KBS khoi chain du KBS bi IP-block tu VPS. KBS van dung cuoi chain theo the manh; circuit S2 se mo sau failure va cooldown/backoff. Khong special-case KBS trong S4. Hanh vi ky vong:
- KBS call fail => circuit domain tuong ung mo => cac call sau skip KBS trong cooldown => roi ve DNSE (listing) hoac empty (company/financials neu KBS primary fail va VCI fallback).
- Khi KBS phuc hoi, circuit half-open probe duy nhat (S2) dong lai.

### 2.5 Corporate actions / listing wiring

- `corporate_actions`: chain chi `VCI`; neu VCI fail => return `[]` + record failure domain `corporate_actions`; khong fallback KBS/DNSE. `DNSE_NOTE` hien tai da neu DNSE khong dung lam nguon thi truong.
- `listing`: chain `VCI -> KBS -> DNSE`; neu VCI/KBS fail thi DNSE; seed rows source = provider cuoi cung thanh cong. Neu tat ca fail => seed rows source = `VCI` (hanh vi hien tai `_build_listing_seed_rows(normalized_source)` voi source cuoi cung; neu chain rong thi `VCI`).

## 3. Wiring entrypoint (thay doi du kien)

### 3.1 Intraday realtime
File: `vnbroker_adapter.py:320-394`
- Thay `_build_intraday_source_candidates(preferred_source)` bang `get_provider_chain('intraday', preferred=preferred_source, soc_config=get_soc_vnbroker_config())`.
- Circuit check hien co `is_circuit_open(source, domain='realtime')` giu nguyen.
- Budget `acquire_provider_budget(source, domain='intraday')` giu nguyen.
- Metrics `record_provider_call(source, 'intraday', ...)` giu nguyen.
- DNSE handling hien tai (env disable, credential missing) giu nguyen; DNSE chi duoc goi neu chain chua DNSE.

### 3.2 Daily history
File: `vnbroker_adapter.py:975-1116`
- Primary source resolve qua `get_provider_chain('daily', ...)` thay vi `_resolve_daily_history_source`.
- Fallback chain dung chain bang da sanitize; SOC `fallback_providers` chi loc theo chain.
- DNSE hard-disable hien tai (`_resolve_daily_history_source` tra `''` khi DNSE) duoc thay bang sanitizer: DNSE khong co trong chain => khong the resolve; neu config tay DNSE => fail-closed VCI + log.
- Budget/circuit domain `daily` giu nguyen.

### 3.3 Price board
File: `vnbroker_adapter.py:796-942`, `946-972`
- `primary` resolve qua `get_provider_chain('price_board', preferred=source, ...)`.
- Fallback chi KBS.
- `_resolve_realtime_source` legacy cho price board duoc thay bang chain `price_board`.
- Budget/circuit domain `price_board` giu nguyen.

### 3.4 Realtime price
File: `vnbroker_adapter.py:712-772`
- Source resolve qua `get_provider_chain('price_board', preferred=source, ...)` (live price snapshot, VCI->KBS).
- Circuit domain `realtime_price`, budget `realtime_price` giu nguyen.
- Khong goi DNSE o duong nay (hien tai da override VCI/KBS).

### 3.5 Company info
File: `vnbroker_adapter.py:1637-1759`
- Thay `source: str = 'KBS'` default bang chain `company` (`KBS -> VCI`).
- Them circuit check `is_circuit_open(source, domain='company')` va record outcome theo S2 pattern (success/failure/empty) neu chua co.
- DNSE bi loai; neu caller truyen `source='DNSE'`, fail-closed KBS + log.

### 3.6 Company financials
File: `vnbroker_adapter.py:1760-1864`, `1961+`
- Chain `financials` (`KBS -> VCI`).
- Circuit domain `financials`, budget `financials`.
- DNSE bi loai.

### 3.7 Corporate actions
File: `market_data/corporate_actions/ingest.py:152-225`
- Giu VCI only; them guard: neu provider param/env yeu cau KBS/DNSE => fail-closed VCI + log `CORPORATE_ACTIONS_PROVIDER_FORCED_VCI`.
- Circuit domain `corporate_actions` (additive) neu wire; neu khong wire circuit hien tai thi ghi `CHUA WIRE` trong plan va test chi provider order.
- Khong fallback.

### 3.8 Listing
File: `vnbroker_adapter.py:1118-1161`, `1169+`
- Chain `listing` (`VCI -> KBS -> DNSE`).
- Neu provider dau fail, thu ke tiep; seed rows source = provider thanh cong cuoi.
- Neu tat ca fail => seed rows source = `VCI` (hien tai).

## 4. Test plan & regression

### 4.1 Unit/contract
1. `test_domain_provider_routing_has_seven_domains_and_exact_order` (AC1).
2. `test_get_provider_chain_filters_unknown_and_unavailable` (AC9).
3. `test_dnse_forbidden_in_daily_company_financials` (AC3).
4. `test_corporate_actions_chain_only_vci` (AC4).
5. `test_listing_chain_order_vci_kbs_dnse` (AC5).
6. `test_entrypoint_respects_chain_order` cho 6 entrypoint (AC2) — mock provider dau raise/circuit-open => assert provider ke duoc goi, call count.
7. `test_domain_isolation_circuit` (AC6) — circuit-open `realtime` khong chan `daily`.
8. `test_config_wrong_dnse_fail_closed_and_log` (AC9).
9. `test_preferred_provider_legacy_compat` — preferred hop le giu; preferred DNSE o domain cam bi loai.

### 4.2 Regression matrix (VPS/baseline `5b10f733d`)
- `market_data/tests/test_circuit_v2.py`
- `market_data/tests/test_provider_budget.py`
- `market_data/tests/test_provider_metrics.py`
- `market_data/tests/test_vnbroker_daily_history_guard.py`
- `market_data/tests/test_vnbroker_adapter_circuit_fallback.py`
- `market_data/tests/test_vnbroker_intraday_dnse_rt.py`
- `market_data/tests/test_corporate_action_ingest.py`
- `market_data/tests/test_corporate_action_sync_task.py`
- `data_ingest/tests/test_tasks.py`
- `service_ops/tests/test_soc_api_domain.py`
- `service_ops/tests/test_soc_api_integration.py`

Pre-existing fail phai ghi ten + ly do; khong coi la pass.

### 4.3 Post-deploy verify (AC8)
Neu chua deploy: ghi `CHUA CHAY`, khong suy dien PASS. Neu deploy:
1. Verify commit dang chay khop sha merge (`git -C /opt/vninvest rev-parse HEAD`).
2. Code presence: `docker exec vninvest-core-api python -c "import market_data.provider_routing as m; print(m.DOMAIN_PROVIDER_ROUTING)"`.
3. Redis metrics theo key:
   - `core:1:metrics:provider:{provider}:{domain}:{outcome}:1h`
   - domain ∈ `{intraday,daily,price_board,company,financials,corporate_actions,listing}`
   - provider ∈ `{VCI,KBS,DNSE,SSI}`
4. Circuit keys:
   - `core:1:circuit:{provider}:{domain}`
   - domain isolation: provider open o `company` khong lam open o `daily`.
5. Log kiem:
   - grep `PROVIDER_ROUTING_DNSE_FORBIDDEN`, `PROVIDER_ROUTING_CONFIG_IGNORED`, `PROVIDER_ROUTING_FAIL_CLOSED` trong backend log (khong chua secret).
6. Neu KBS bi IP-block tu VPS, ky vong circuit KBS mo o domain tuong ung va fallback chain chay.

## 5. Lenh VPS / Runbook

- Doc runbook VPS §12 truoc chay; don container/image/worktree tam sau (L-M08).
- Unit test routing (khi implement):
  ```bash
  cd packages/core/backend
  python manage.py test market_data.tests.test_provider_routing -v 2
  ```
- Regression:
  ```bash
  python manage.py test market_data data_ingest service_ops -v 2
  ```
- Deploy verify:
  ```bash
  curl -s http://127.0.0.1:8080/api/core/v1/health
  git -C /opt/vninvest rev-parse HEAD
  ```
- Redis inspect (DB lay tu `REDIS_URL`, khong hardcode):
  ```bash
  redis-cli -n <db> --scan --pattern 'core:1:circuit:*'
  redis-cli -n <db> --scan --pattern 'core:1:metrics:provider:*:1h'
  ```

## 6. Rollback

- Set `PROVIDER_ROUTING_V2_ENABLED=false` => ve behavior cu (`preferred_provider` + fallback hien huu).
- Restart worker/beat sau doi env.
- Bang constant van ton tai nhung khong drive candidate; khong xoa code (rollback logic only).
- Neu config tay da tao state circuit sai, xoa key `core:1:circuit:*` va probe; read-through seed lai tu DB (S2 runbook).
- Khong thay doi budget/circuit schema.

## 7. Identity

```text
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/beam-contributor#max
coder: opencode-go/subq-savant-1.4-free#max
auditors: opencode-go/iceman-contributor-free, opencode/subq-savant-1.4-free#max
```

## 8. Lessons ap dung

`[L-002 (multi-agent.md:19), L-M02 (multi-agent.md:94), L-005, L-B01, L-B02, L-V01 (verification.md:10-21), L-V04 (verification.md:73-84), L-G02 (build-gates.md:19-33), L-M08 (multi-agent-2.md:48-61)]`

- L-V01: moi so do routing phai co control case biet truoc dap an.
- L-V04: claim fail-closed phai co test duong tinh provider hop le.
- L-G02: ghi `CHUA CHAY`/`CHUA DO` thay vi suy dien.
- L-M08: don container/worktree/DB tam sau test staging.

## 9. LIMIT

Toi da 3 vong audit B3/B8 cho loi plan/code. Loi ngoai canh (rate-limit/model unavailable/context exhausted) khong tinh va doi model theo pool.

## 10. CHUA XAC MINH / can do

- Baseline req/h thuc te theo provider/domain (S0 chua co trong evidence nay).
- Muc giam % sau deploy (can cua so do >=1 phien).
- Whether KBS IP-block tu VPS da mo circuit o domain nao (can deploy verify).
- Corporate actions circuit domain moi (`corporate_actions`) chua co test integration Redis; co the map sang `company` neu auditor yeu cau toi gian.
- Listing circuit/budget hien chua wire; S4 co the wire hoac de `default` tuy auditor.

## 11. Phan bien B3 (anh xa objection -> muc plan)

| Objection du kien | Muc plan da dong |
|---|---|
| Placement bang sai (SOC vs constant) | §2.1 quyet dinh constant + ly do |
| DNSE lot domain cam qua config | §2.1 sanitize + AC3/AC9 |
| corporate_actions fallback KBS/DNSE | §2.5 + AC4 |
| listing order sai | §2.5 + AC5 |
| domain isolation fail | §2.2 mapping + AC6 |
| config tay sai khong fail-closed | §2.1 + AC9 |
| preferred_provider bi bo hoan toan | §2.3 migration path |
| KBS IP-block bi loai khoi chain | §2.4 |
| post-deploy khong verify | §4.3 + AC8 |
| regression khong pin baseline | §4.2 pin `5b10f733d` |

## 12. GBrain writeback

GBrain writeback: none (planning slice, khong co durable fact moi ngoai plan).
