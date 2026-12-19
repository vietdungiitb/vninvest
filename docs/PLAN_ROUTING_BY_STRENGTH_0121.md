# PLAN: ROUTING-BY-STRENGTH-0121 — S4 Routing theo the manh provider (DNSE-primary) — revision B3 vong 2

> Slice ID: `ROUTING-BY-STRENGTH-0121` · Branch: `feat/routing-by-strength-0121` · Claim: `ROUTING-BY-STRENGTH-0121` (CAS in-progress, heartbeat dau phien).
> Tac gia plan: planner Tier-E `opencode-go/beam-contributor#max`. Chi planning, **KHONG sua source**.
> Boi canh: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` rev2 §7.4, §8 dong 225, §9.1 O6; predecessor `docs/PLAN_CIRCUIT_V2_0120.md` (S2), `docs/PLAN_PROVIDER_BUDGET_0120.md` (S1), `docs/PLAN_CUT_DUPLICATE_LOAD_0121.md` (S6); B3 r2 verdicts `docs/evidence/routing-by-strength-0121/B3-iceman-go-r2.md` (1804df514), `docs/evidence/routing-by-strength-0121/B3-subq-oc-r2.md` (0e09584b2).
> Muc tieu: SSOT bang `DOMAIN_PROVIDER_ROUTING` 8 domain, wire moi entrypoint REST qua bang, bat bien DNSE cam company/financials/daily, corporate_actions chi VCI, listing VCI/KBS->DNSE, fail-closed config tay sai, tuong thich `preferred_provider`, circuit/budget theo dung domain key.
> **KHONG lam**: WS S3, daily DNSE S10, sua budget/circuit/gate S6, thay doi schema DB, engine/widget.

## 0. Pham vi & bang chung da tu mo doc

**HEAD dau phien:** worktree `D:\Mujoco Projects\wt\routing-by-strength-0121`, branch `feat/routing-by-strength-0121`, commit `5b10f733d` (claim in-progress). Plan commit truoc revision: `1fc42cad5`.

| # | Claim | File:line da tu doc | Ket qua |
|---|---|---|---|
| 1 | Intraday source candidates + fallback | `packages/core/backend/src/market_data/vnbroker_adapter.py:199-210` | `_build_intraday_source_candidates(preferred)` currently `[preferred] + VCI/KBS/DNSE/SSI` |
| 2 | Intraday realtime entrypoint | `vnbroker_adapter.py:320-394` | circuit domain `realtime`, budget domain `intraday`, metrics `intraday` |
| 3 | Intraday tape history entrypoint | `vnbroker_adapter.py:1433-1555` | DNSE-only system credential, nuot exception, returns [] |
| 4 | Realtime price entrypoint | `vnbroker_adapter.py:712-772` | circuit `realtime_price`, budget `realtime_price`, metrics `realtime_price` |
| 5 | Price board entrypoint | `vnbroker_adapter.py:796-942` | circuit `price_board`, budget `price_board`, metrics `price_board` |
| 6 | Daily history entrypoint | `vnbroker_adapter.py:975-1116` | circuit `daily`, budget `daily`, metrics `daily`; DNSE hard-disabled; rate-limit raise at `:1106-1108` |
| 7 | Listing entrypoint | `vnbroker_adapter.py:1118-1161` | `_resolve_realtime_source`, no circuit/budget currently |
| 8 | Symbol group members | `vnbroker_adapter.py:1169-1208` | `_resolve_realtime_source`, custom group path |
| 9 | Company info entrypoint | `vnbroker_adapter.py:1637-1759` | source default `KBS`; view hardcode `stock_mgmt_native_views.py:1918`; circuit already exists `:1645-1757` |
| 10 | Company financials entrypoint | `vnbroker_adapter.py:1760-1864` | source default `KBS`; `get_company_financials_response` hardcode `:1984`; circuit already exists `:1769-1862` |
| 11 | Corporate actions ingest | `packages/core/backend/src/market_data/corporate_actions/ingest.py:152-225` | VCI only, `VCICompany`; no metrics/circuit currently |
| 12 | DNSE sub-bucket mapping | `packages/core/backend/src/market_data/provider_budget.py:37-53` | `intraday_tape_history -> trades`, `company/financials -> meta`, `daily -> ohlc` |
| 13 | Budget acquire | `provider_budget.py:338-401` | `_bucket_name(provider, domain)`; non-DNSE bucket = provider |
| 14 | Circuit state key | `packages/core/backend/src/market_data/vnbroker_provider_health.py:194-200` | `{prefix}:circuit:{provider}:{domain}` |
| 15 | acquire_probe/is_circuit_open | `vnbroker_provider_health.py:1068-1179` | domain-aware, no transition in `is_circuit_open` |
| 16 | SOC config schema | `packages/core/backend/src/service_ops/domain_configs/vnbroker.py:158-275` | `preferred_provider`, `fallback_providers`, per-provider config; `max_retries` no consumer in adapter |
| 17 | Provider catalog | `packages/core/backend/src/service_ops/provider_catalog.py:8-36` | `vci`, `kbs`, `dnse` (no `ssi`) |
| 18 | Provider metrics domains | `packages/core/backend/src/market_data/provider_metrics.py:19-23` | `daily,intraday,...,company,financials`; missing `corporate_actions`,`listing` |
| 19 | Credential SSOT | `packages/core/backend/src/identity_access/broker_credentials.py:12-94` | `_VALID_PURPOSES=('realtime','backfill')`; listing not supported yet; fallback common key possible |
| 20 | DNSE listing endpoint | `D:\Mujoco Projects\vnbroker\vnbroker\connector\dnse\client.py:704-735`, `explorer/dnse/listing.py` | `get_instruments` real; `DNSEListing` accepts api_key/api_secret |
| 21 | Strategy routing table | `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md:160-176,225` | S4 dependency S1/S2; 8 routing domains after tape-history split |
| 22 | Management commands pin VCI | `packages/core/backend/src/market_data/management/commands/reanchor_provider_cohort.py:43`, `reanchor_all_to_provider.py:55`, `fill_missing_adj_close.py:35`, `backfill_adj_close_legacy.py:107` | all call `fetch_daily_history(source='VCI')` |

**SCOPE (file se cham trong B6):**
- `packages/core/backend/src/market_data/provider_routing.py` (moi) — SSOT bang + helper.
- `packages/core/backend/src/market_data/vnbroker_adapter.py` — wire chain vao entrypoint hien co.
- `packages/core/backend/src/market_data/corporate_actions/ingest.py` — guard VCI-only + attach circuit/metrics.
- `packages/core/backend/src/market_data/provider_metrics.py` — them domain `corporate_actions`, `listing` (additive).
- `packages/core/backend/src/identity_access/broker_credentials.py` — them purpose `listing` (S4 scope, ops bat allowed_purposes khi deploy).
- Tests moi/cap nhat trong `packages/core/backend/src/market_data/tests/`, `data_ingest/tests/`, `service_ops/tests/`.

**Shared-file DENY LIST:** khong sua `AGENTS.md`, `AUDIT_LEDGER.md`, `plans/**`, budget, `package.json`, beat schedule trong `settings.py` (chi doc). Neu can ghi ledger, di qua `npm run ledger:pending/flush`.

**Non-goals:** WS S3, daily DNSE S10, sua budget/circuit/gate S6, thay doi schema DB, engine/widget, fake data.

## 1. Muc tieu + AC

- **AC1 (SSOT 8 domain):** Given `DOMAIN_PROVIDER_ROUTING` duoc import, When doc 8 key, Then dung thu tu:
  - `intraday = ['DNSE','VCI','KBS']`
  - `intraday_tape_history = ['DNSE']`
  - `daily = ['VCI','KBS']`
  - `price_board = ['VCI','KBS']`
  - `company = ['KBS','VCI']`
  - `financials = ['KBS','VCI']`
  - `corporate_actions = ['VCI']`
  - `listing = ['VCI','KBS','DNSE']`
  Test doc bang dung thu tu tung domain (L-V04 duong tinh).
- **AC2 (wire entrypoint):** Given mock provider dau fail hoac circuit-open, When goi entrypoint, Then provider ke tiep duoc goi; dem call tung provider; provider ngoai bang khong bao gio duoc goi. Case budget-denied cung phai roi provider ke tiep (tru single-provider domain).
- **AC3 (DNSE cam domain):** Given domain `company`, `financials`, `daily`, When config tay/preferred/source dat DNSE dau hoac trong fallback, Then DNSE khong duoc goi; provider hop le dau bang chay; test am tinh DNSE call count = 0 + duong tinh provider hop le call count > 0.
- **AC4 (corporate_actions VCI only):** Given VCI fail, When sync corporate actions, Then dung sach, khong goi KBS/DNSE; tra rong/loi da classify.
- **AC5 (listing order):** Given VCI/KBS fail, When fetch listing, Then thu tu VCI -> KBS -> DNSE; DNSE leg dung `resolve_dnse_credentials('listing')` + `DNSEListing`; neu credential DNSE thieu, skip DNSE leg + log, khong fail toan chain.
- **AC6 (domain isolation):** Given provider bi circuit-open o domain A, When goi domain B, Then B khong bi chan; budget/circuit key theo domain dung.
- **AC7 (regression):** Given baseline pin commit `5b10f733d` (code-identical parent cua plan commit), When chay regression matrix, Then khong do moi (pre-existing fail phai ghi ten + ly do).
- **AC8 (post-deploy do duoc):** Verify routing tren staging bang metrics/budget/circuit sau deploy; neu chua deploy ghi `CHUA CHAY` (khong suy dien PASS). B7 phai ket luan duoc PASS/FAIL theo bang ky vong §4.3.
- **AC9 (config tay sai):** Given SOC/config tay dat DNSE o domain cam hoac provider la/unknown, When resolve chain, Then fail-closed ve provider hop le dau bang + log `PROVIDER_ROUTING_CONFIG_IGNORED` hoac `PROVIDER_ROUTING_DNSE_FORBIDDEN` / `PROVIDER_ROUTING_UNSUPPORTED`; test.
- **AC10 (flag kill-switch):** Given `PROVIDER_ROUTING_V2_ENABLED=false`, When resolve chain, Then hanh vi legacy `preferred_provider`; production default on, TESTING default false tru env explicit true; test v2 explicit bat flag de tranh false-green TESTING.
- **AC11 (KBS-first company latency):** Given KBS timeout 30s x retry, When company endpoint cham KBS, Then circuit `KBS:company` mo sau threshold roi roi VCI; do p95 company endpoint sau deploy hoac ghi `CHUA CHAY`.
- **AC12 (DNSE listing credential):** Given ops them `listing` vao allowed_purposes khi deploy, When fetch listing DNSE leg, Then credential resolve thanh cong; neu chua cau hinh, skip DNSE leg + log, khong crash.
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
    'intraday_tape_history': ('DNSE',),
    'daily': ('VCI', 'KBS'),
    'price_board': ('VCI', 'KBS'),
    'company': ('KBS', 'VCI'),
    'financials': ('KBS', 'VCI'),
    'corporate_actions': ('VCI',),
    'listing': ('VCI', 'KBS', 'DNSE'),
}

def get_provider_chain(domain: str, *, preferred: str | None = None, soc_config: dict | None = None) -> list[str]:
    """Tra chain da sanitize; table wins, config chi co the thu hep provider (filter), khong doi thu tu."""
```

Quy tac sanitize (fail-closed):
- domain khong co trong bang => tra `[]` + log `PROVIDER_ROUTING_UNKNOWN_DOMAIN` (caller fail-closed, khong goi provider).
- provider tu `preferred`/SOC/legacy chi duoc giu neu nam trong chain bang cua domain.
- DNSE bi loai khoi `daily`, `company`, `financials` ke ca khi config tay dat DNSE; log `PROVIDER_ROUTING_DNSE_FORBIDDEN`.
- provider khong thuoc `_SUPPORTED_PROVIDER_SOURCES` hoac khong available (SSI thieu key) bi loai; log `PROVIDER_ROUTING_UNAVAILABLE`.
- Neu sau sanitize rong => tra `[chain[0]]` (provider hop le dau bang) + log `PROVIDER_ROUTING_FAIL_CLOSED`.
- `intraday_tape_history` va `corporate_actions` luon single-provider, khong fallback.
- `listing` luon ket thuc bang DNSE neu VCI/KBS fail va credential DNSE san sang.

### 2.2 Ma tran fallthrough / stop theo lop loi x domain

| Outcome / lop loi | Multi-provider domain (`intraday`, `daily`, `price_board`, `company`, `financials`, `listing`) | Single-provider domain (`intraday_tape_history`, `corporate_actions`) |
|---|---|---|
| `circuit_open` | skip, thu provider ke tiep | stop, tra rong/None |
| `budget_denied` | skip, thu provider ke tiep | stop, tra rong/None |
| `empty` | thu provider ke tiep (empty khong mo circuit) | stop, tra rong/None |
| `timeout` | thu provider ke tiep | stop, tra rong/None |
| `transport` | thu provider ke tiep | stop, tra rong/None |
| `auth` (401/non-quota) | thu provider ke tiep (auth provider-specific) | stop, tra rong/None |
| `quota_exhausted` (403 + marker) | thu provider ke tiep | stop, tra rong/None |
| `rate_limited` | `daily`: raise `VnbrokerRateLimitError`, stop; domain khac: thu provider ke tiep | stop, tra rong/None |

Ly do:
- Giu semantics hien tai da kiem chung: daily rate-limit raise dung (`vnbroker_adapter.py:1106-1108`); empty continue o intraday/price_board.
- Empty khong bao gio mo circuit (S2 `_record_empty`).
- Auth fail o provider dau roi provider ke tiep vi credential/provider-specific; circuit van ghi auth.
- Single-provider domain khong fallback de tranh goi provider ngoai bang.

### 2.3 Asserted key names (routing ↔ budget ↔ circuit ↔ metrics)

| Routing domain | Circuit domain | Budget domain / sub-bucket | Metrics domain | Ghi chu |
|---|---|---|---|---|
| `intraday` | `realtime` | `intraday` / `dnse:trades` | `intraday` | DNSE->VCI->KBS |
| `intraday_tape_history` | `intraday_history` | `intraday_tape_history` / `dnse:trades` (shared with intraday realtime) | `intraday_tape_history` | DNSE only, system credential |
| `daily` | `daily` | `daily` / `dnse:ohlc` (DNSE khong dung) | `daily` | VCI->KBS, DNSE cam |
| `price_board` | `price_board` | `price_board` / provider | `price_board` | VCI->KBS |
| `realtime_price` (resolver domain for `fetch_realtime_price`) | `realtime_price` | `realtime_price` / provider | `realtime_price` | VCI->KBS, no DNSE |
| `company` | `company` | `company` / `dnse:meta` (DNSE khong dung) | `company` | KBS->VCI, DNSE cam |
| `financials` | `financials` | `financials` / `dnse:meta` (DNSE khong dung) | `financials` | KBS->VCI, DNSE cam |
| `corporate_actions` | `corporate_actions` | `corporate_actions` / provider | `corporate_actions` (additive) | VCI only |
| `listing` | `listing` | `listing` / `dnse` (default, no new sub-bucket) | `listing` (additive) | VCI/KBS->DNSE |

Ghi chu:
- `intraday_tape_history` dung chung sub-bucket `dnse:trades` voi intraday realtime; budget deny o trades anh huong ca backfill va realtime. S1 reserve da xu ly priority.
- Budget key literal: `{prefix}:budget:{bucket}` voi `{prefix}` lay tu settings (mac dinh `core:1`).
- Circuit key literal: `{prefix}:circuit:{provider}:{circuit_domain}`.
- Metrics key literal: `metrics:provider:{PROVIDER}:{metrics_domain}:{outcome}:{window}` (provider uppercase).
- `provider_metrics.DOMAINS` can them `corporate_actions` va `listing` (additive, khong doi schema).

### 2.4 Gan domain cho tung call site (O1r)

`_normalize_supported_source` hien tai khong co tham so domain (`vnbroker_adapter.py:446`); S4 phai them `domain` de contract khong doan:

```python
def _normalize_supported_source(source, *, domain, fallback_to_config=True): ...
def _resolve_realtime_source(source, *, domain): ...
def _resolve_daily_history_source(source, *, domain): ...
```

Bang gan domain:

| Call site | Ham | Domain truyen | Chain ky vong |
|---|---|---|---|
| `vnbroker_adapter.py:199-210` | `_build_intraday_source_candidates` | `intraday` | DNSE,VCI,KBS |
| `vnbroker_adapter.py:324-325` | `_fetch_intraday_frame` (bypass) | `intraday` | DNSE,VCI,KBS |
| `vnbroker_adapter.py:446` | `_normalize_supported_source` definition | caller-supplied | theo domain caller |
| `vnbroker_adapter.py:488-502` | `_resolve_realtime_source` | caller-supplied | theo domain caller |
| `vnbroker_adapter.py:505-535` | `_resolve_daily_history_source` | `daily` | VCI,KBS |
| `vnbroker_adapter.py:721` | `fetch_realtime_price` | `price_board` | VCI,KBS |
| `vnbroker_adapter.py:832` | `fetch_price_board_snapshots_batch` | `price_board` | VCI,KBS |
| `vnbroker_adapter.py:951` | `fetch_price_board_snapshot` | `price_board` | VCI,KBS |
| `vnbroker_adapter.py:988` | `fetch_daily_history` | `daily` | VCI,KBS |
| `vnbroker_adapter.py:1124` | `fetch_listing_symbols` | `listing` | VCI,KBS,DNSE |
| `vnbroker_adapter.py:1170` | `fetch_symbol_group_members` | `listing` | VCI,KBS,DNSE |
| `vnbroker_adapter.py:2150` | global symbol planner | `listing` | VCI,KBS,DNSE |
| `vnbroker_adapter.py:1637` | `fetch_company_info` default KBS | `company` | KBS,VCI |
| `vnbroker_adapter.py:1760` | `fetch_company_financials` default KBS | `financials` | KBS,VCI |
| `vnbroker_adapter.py:1984` | `get_company_financials_response` hardcode KBS | `financials` | KBS,VCI |
| `stock_mgmt_native_views.py:1918` | view hardcode KBS | `company` | KBS,VCI |
| management commands `:43,:55,:35,:107` | command pin VCI | `daily` | VCI,KBS (VCI la dau chain, filter khong doi hanh vi) |

Flag hook `PROVIDER_ROUTING_V2_ENABLED` duoc kiem tai moi ham resolve/wrapper/builder:
- flag false => giu behavior legacy hien tai (khong doi ten ham).
- flag true => goi `get_provider_chain(domain, preferred=..., soc_config=...)`.

### 2.5 Tuong thich `preferred_provider` / runtime config

**Quyet dinh:** **bang thang**, `preferred_provider` la **FILTER**, khong reorder.

Hien trang:
- `VnbrokerRuntimeConfig.data_source` (DB) va SOC `preferred_provider` dang drive `_normalize_supported_source` (`vnbroker_adapter.py:446-485`).
- SOC `fallback_providers` drive `fetch_daily_history` fallback (`vnbroker_adapter.py:995-1011`).

Migration path S4:
1. Giu field cu de khong pha console/operator; khong xoa schema.
2. `_normalize_supported_source` va cac candidate builder chuyen sang goi `get_provider_chain(domain, preferred=..., soc_config=...)`.
3. `preferred_provider` neu hop le trong chain cua domain => giu; neu khong nam trong chain => bo qua + log `PROVIDER_ROUTING_CONFIG_IGNORED`.
4. SOC `fallback_providers` duoc loc theo chain; provider ngoai chain bi loai + log.
5. Env kill-switch `PROVIDER_ROUTING_V2_ENABLED`:
   - production default `true`
   - TESTING default `false` tru khi env set tuong minh `true` (pattern S1/S2)
   - `false` => giu behavior cu (`_normalize_supported_source` legacy) de rollback that.

Blast radius: SOC config khong con kha nang doi thu tu chain; chi co the thu hep provider. Cac view hardcode KBS va command pin VCI se duoc sanitize (§3.1).

KBS-first company/financials:
- KBS van la primary de giu capability coverage.
- Timeout/retry lay tu cau hinh vnbroker that (`vnbroker/config.py`), khong phai SOC `max_retries` (SOC khong co consumer trong adapter).
- Worst-case KBS timeout co the cham; circuit `KBS:company`/`KBS:financials` mo sau threshold roi roi VCI.
- AC11 do p95 company endpoint sau deploy hoac ghi `CHUA CHAY`.

### 2.6 KBS IP-block tu VPS

Routing khong loai KBS khoi chain du KBS bi IP-block tu VPS. KBS van dung cuoi chain theo the manh; circuit S2 se mo sau failure va cooldown/backoff. Khong special-case KBS trong S4. Hanh vi ky vong:
- KBS call fail => circuit domain tuong ung mo => cac call sau skip KBS trong cooldown => roi ve provider tiep theo trong chain (listing -> DNSE) hoac VCI fallback (company/financials).
- Khi KBS phuc hoi, circuit half-open probe duy nhat (S2) dong lai.

### 2.7 Corporate actions / listing wiring

- `corporate_actions`: chain chi `VCI`; neu VCI fail => return `[]` + record failure domain `corporate_actions`; khong fallback KBS/DNSE. `DNSE_NOTE` hien tai da neu DNSE khong dung lam nguon thi truong.
- S4 attach toi thieu cho `corporate_actions`: `is_circuit_open('VCI', domain='corporate_actions')`, record success/empty/failure, metrics `corporate_actions`; khong thay doi schema.
- `listing`: chain `VCI -> KBS -> DNSE`; DNSE leg dung `resolve_dnse_credentials('listing')` + `DNSEListing.all_symbols/symbols_by_exchange`.
- S4 attach toi thieu cho `listing`: circuit/budget/metrics theo tung provider trong chain; budget DNSE dung bucket default `dnse`.
- Neu credential DNSE thieu, skip DNSE leg + log `DNSE_LISTING_CREDENTIAL_UNAVAILABLE`, khong fail toan chain. Resolver hien co the fallback common key (R1), nen AC12 phai assert constructor args va behavior strict/neu chua cau hinh.
## 3. Wiring entrypoint + explicit-source sanitizer

### 3.1 Explicit-source sanitizer

Moi source truyen tay deu qua sanitizer cua bang. Call site hien co:
1. `vnbroker_adapter.py:199-210` `_build_intraday_source_candidates` (`_normalize_supported_source(preferred, fallback_to_config=False)`)
2. `vnbroker_adapter.py:446` `_normalize_supported_source` (definition)
3. `vnbroker_adapter.py:488-502` `_resolve_realtime_source`
4. `vnbroker_adapter.py:505-535` `_resolve_daily_history_source`
5. `vnbroker_adapter.py:721` `fetch_realtime_price` (`_resolve_realtime_source`)
6. `vnbroker_adapter.py:832` `fetch_price_board_snapshots_batch` (`_resolve_realtime_source`)
7. `vnbroker_adapter.py:951` `fetch_price_board_snapshot` (`_resolve_realtime_source`)
8. `vnbroker_adapter.py:988` `fetch_daily_history` (`_resolve_daily_history_source`)
9. `vnbroker_adapter.py:1124` `fetch_listing_symbols` (`_resolve_realtime_source`)
10. `vnbroker_adapter.py:1170` `fetch_symbol_group_members` (`_resolve_realtime_source`)
11. `vnbroker_adapter.py:2150` global symbol planner (`_resolve_realtime_source(prov)`)

Entrypoint bypass hien co:
- `vnbroker_adapter.py:324-325` `_fetch_intraday_frame` doc `get_active_config().data_source` truc tiep.
- `vnbroker_adapter.py:1637` `fetch_company_info(symbol, source='KBS')`.
- `vnbroker_adapter.py:1760` `fetch_company_financials(symbol, source='KBS')`.
- `vnbroker_adapter.py:1984` `get_company_financials_response` hardcode `source='KBS'`.
- `stock_mgmt_native_views.py:1918` hardcode `source='KBS'`.
- 4 management command pin VCI: `reanchor_provider_cohort.py:43`, `reanchor_all_to_provider.py:55`, `fill_missing_adj_close.py:35`, `backfill_adj_close_legacy.py:107`.
- view/command pin VCI trong tests/views (neu co, cung sanitize).

S4: tat ca cac diem tren goi `get_provider_chain(domain, preferred=source, soc_config=...)`; source khong nam trong chain => fail-closed ve provider hop le dau bang + log.

### 3.2 Intraday realtime
File: `vnbroker_adapter.py:320-394`
- Thay `_build_intraday_source_candidates(preferred_source)` bang `get_provider_chain('intraday', preferred=preferred_source, soc_config=get_soc_vnbroker_config())`.
- Circuit check hien co `_circuit_open_provider` (`:329`) + `acquire_probe` (`:332`) giu nguyen.
- Budget `acquire_provider_budget(source, domain='intraday')` giu nguyen.
- Metrics `record_provider_call(source, 'intraday', ...)` giu nguyen.
- DNSE handling hien tai (env disable, credential missing) giu nguyen; DNSE chi duoc goi neu chain chua DNSE.

### 3.3 Intraday tape history
File: `vnbroker_adapter.py:1433-1555`
- Domain rieng `intraday_tape_history`, chain `[DNSE]`.
- Khong fallback VCI/KBS.
- Credential DNSE system (`resolve_dnse_credentials('realtime')` hien tai hoac purpose moi `intraday_tape_history` neu ops them).
- Empty => record outcome empty (khong failure, khong mo circuit); exception => classify + record failure + re-raise normalized error.
- Budget domain `intraday_tape_history` (bucket `dnse:trades`, shared with realtime).

### 3.4 Daily history
File: `vnbroker_adapter.py:975-1116`
- Primary source resolve qua `get_provider_chain('daily', ...)`.
- Fallback chain dung chain bang da sanitize; SOC `fallback_providers` chi loc theo chain.
- DNSE hard-disable hien tai duoc thay bang sanitizer: DNSE khong co trong chain.
- Rate-limit raise dung (`vnbroker_adapter.py:1106-1108`).
- Budget/circuit domain `daily` giu nguyen.

### 3.5 Price board
File: `vnbroker_adapter.py:796-942`, `946-972`
- `primary` resolve qua `get_provider_chain('price_board', preferred=source, ...)`.
- Fallback chi KBS.
- `_resolve_realtime_source` legacy cho price board duoc thay bang chain `price_board`.
- Budget/circuit domain `price_board` giu nguyen.

### 3.6 Realtime price
File: `vnbroker_adapter.py:712-772`
- Source resolve qua `get_provider_chain('price_board', preferred=source, ...)`.
- Circuit domain `realtime_price`, budget `realtime_price` giu nguyen.
- Khong goi DNSE o duong nay.
- `fetch_realtime_price` hien khong loop fallback; S4 giu hanh vi nay va chi sanitize source.

### 3.7 Company info
File: `vnbroker_adapter.py:1637-1759`; view `stock_mgmt_native_views.py:1918`
- Chain `company` (`KBS -> VCI`).
- Circuit check hien co `acquire_probe(..., domain='company')` (`:1645-1757`) giu nguyen; S4 chi them chain + sanitize.
- DNSE bi loai; neu caller truyen `source='DNSE'`, fail-closed KBS + log.
- KBS-first latency theo AC11.

### 3.8 Company financials
File: `vnbroker_adapter.py:1760-1864`, `1961+`, `1984`
- Chain `financials` (`KBS -> VCI`).
- Circuit check hien co `acquire_probe(..., domain='financials')` (`:1769-1862`) giu nguyen; S4 chi them chain + sanitize.
- Hardcode `source='KBS'` duoc sanitize.

### 3.9 Corporate actions
File: `market_data/corporate_actions/ingest.py:152-225`
- Giu VCI only; them guard: neu provider param/env yeu cau KBS/DNSE => fail-closed VCI + log `CORPORATE_ACTIONS_PROVIDER_FORCED_VCI`.
- Attach toi thieu circuit/metrics domain `corporate_actions` (khong thay doi schema).
- Empty => record outcome empty; exception => classify + record failure + re-raise normalized error.
- Khong fallback.

### 3.10 Listing
File: `vnbroker_adapter.py:1118-1161`, `1169-1208`
- Chain `listing` (`VCI -> KBS -> DNSE`).
- Attach toi thieu circuit/budget/metrics domain `listing` (khong thay doi schema).
- DNSE leg dung `resolve_dnse_credentials('listing')` + `DNSEListing.all_symbols/symbols_by_exchange`.
- Constructor `Listing`/`DNSEListing` phai nhan api_key/api_secret tu resolver; neu resolver tra None, skip DNSE leg + log `DNSE_LISTING_CREDENTIAL_UNAVAILABLE`.
- Neu provider dau fail, thu ke tiep; seed rows source = provider thanh cong cuoi.
- Neu tat ca fail => seed rows source = `VCI`.
## 4. Test plan & regression

### 4.1 Unit/contract
1. `test_domain_provider_routing_has_eight_domains_and_exact_order` (AC1).
2. `test_get_provider_chain_filters_unknown_and_unavailable` (AC9).
3. `test_dnse_forbidden_in_daily_company_financials` (AC3).
4. `test_intraday_tape_history_single_dnse` (AC1).
5. `test_corporate_actions_chain_only_vci` (AC4).
6. `test_listing_chain_order_vci_kbs_dnse` (AC5).
7. `test_entrypoint_respects_chain_order` cho entrypoint theo §2.4 (AC2) — mock provider dau raise/circuit-open/budget-denied => assert provider ke duoc goi, call count.
8. `test_domain_isolation_circuit` (AC6).
9. `test_config_wrong_dnse_fail_closed_and_log` (AC9).
10. `test_preferred_provider_legacy_compat` — preferred hop le giu; preferred DNSE o domain cam bi loai.
11. `test_fallthrough_matrix_by_error_class` (§2.2).
12. `test_flag_kill_switch_legacy_path` (AC10).
13. `test_explicit_source_sanitizer` cho view hardcode KBS va `get_company_financials_response`.
14. `test_call_site_domain_assignment` (O1r) theo bang §2.4.
15. `test_empty_does_not_open_circuit` (S2 invariant).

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
- `service_ops/tests/test_soc_tasks.py`
- `service_ops/tests/test_vnbroker_console.py`
- `service_ops/tests/test_vnbroker_batch_symbol_filter.py`
- `service_ops/tests/test_soc_api_domain.py`
- `service_ops/tests/test_soc_api_integration.py`

Chay matrix o hai che do:
- Legacy: `PROVIDER_ROUTING_V2_ENABLED=false` (giu behavior cu).
- V2: `PROVIDER_ROUTING_V2_ENABLED=true` (duong moi).
Pre-existing fail phai ghi ten + ly do; khong coi la pass.

### 4.3 Post-deploy verify (AC8) — do duoc

Neu chua deploy: ghi `CHUA CHAY`, khong suy dien PASS. Neu deploy, B7 ket luan PASS/FAIL theo bang duoi.

Prefix mac dinh: `{prefix}=core:1` (settings CACHES default KEY_PREFIX=`core`, VERSION=1), budget key `{prefix}:budget:{bucket}`, circuit key `{prefix}:circuit:{provider}:{domain}`, metrics key `metrics:provider:{PROVIDER}:{domain}:{outcome}:{window}`.

| Key / domain | Ky vong PASS | Lenh do |
|---|---|---|
| `core:1:budget:dnse:trades` | counter > 0 trong cua so phien (intraday + tape history dung chung) | `redis-cli -n <db> GET core:1:budget:dnse:trades` (hoac HGET tokens) |
| `core:1:budget:dnse` | > 0 chi khi listing DNSE leg chay | `redis-cli -n <db> GET core:1:budget:dnse` |
| `core:1:budget:vci`, `core:1:budget:kbs` | > 0 neu fallback/listing chay | `redis-cli -n <db> GET ...` |
| `core:1:budget:dnse:meta` | absent hoac 0 (DNSE cam company/financials) | `redis-cli -n <db> GET core:1:budget:dnse:meta` |
| `metrics:provider:DNSE:intraday:success:1h` | >= 1 neu DNSE circuit dong | `redis-cli -n <db> GET ...` |
| `metrics:provider:DNSE:intraday_tape_history:success:1h` | >= 1, chi DNSE | `redis-cli -n <db> GET ...` |
| `metrics:provider:DNSE:company:*:1h`, `metrics:provider:DNSE:financials:*:1h` | absent hoac 0 | `redis-cli -n <db> --scan --pattern 'metrics:provider:DNSE:company:*'` |
| `metrics:provider:VCI:daily:success:1h`, `metrics:provider:KBS:daily:*:1h` | VCI > 0; KBS co the >0 neu fallback | `redis-cli -n <db> GET ...` |
| `metrics:provider:KBS:company:error:1h` hoac `rate_limited:1h` | > 0 neu KBS bi block | `redis-cli -n <db> GET ...` |
| `core:1:circuit:kbs:company` | state `open` neu KBS bi block | `redis-cli -n <db> HGET core:1:circuit:kbs:company state` |
| `metrics:provider:VCI:company:success:1h` | > 0 sau khi KBS circuit mo | `redis-cli -n <db> GET ...` |
| `metrics:provider:DNSE:listing:success:1h` | > 0 chi khi credential listing san sang | `redis-cli -n <db> GET ...` |
| `metrics:provider:VCI:realtime_price:success:1h` | > 0 | `redis-cli -n <db> GET ...` |

Neu KBS bi IP-block tu VPS, ky vong circuit KBS mo o domain tuong ung va fallback chain chay.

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
  redis-cli -n <db> --scan --pattern 'core:1:budget:*'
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
- Corporate actions circuit domain moi (`corporate_actions`) chua co test integration Redis.
- Listing DNSE leg can ops them `listing` vao allowed_purposes va parity endpoint.
- Company endpoint p95 voi KBS-first.
- Resolver strictness cho listing (common key fallback vs strict).

## 11. Phan bien B3 (anh xa objection -> muc plan)

| Objection | Muc plan da dong |
|---|---|
| r1 iceman O1: tape-history gop intraday | §1 AC1, §2.1, §3.3 |
| r1 iceman O2: ma tran fallthrough/stop | §2.2 |
| r1 iceman O3 + subq-oc O1: explicit-source sanitizer | §3.1, AC9 |
| r1 iceman O4 + subq-oc O5: asserted key names | §2.3, §4.1 |
| r1 subq-oc O3: DNSE listing credential/endpoint | §2.7, §3.10, AC5/AC12 |
| r1 subq-oc O4: KBS-first latency | §2.5, AC11 |
| r1 subq-oc O2/O6 + iceman O5: flag kill-switch + matrix | §2.4, AC10, §4.2 |
| r2 iceman N1: bucket tape-history sai | §2.3, §3.3 |
| r2 subq-oc O1r: domain tung call site | §2.4, §4.1.14 |
| r2 subq-oc O5r: AC8 do duoc | §4.3 |
| r2 subq-oc minors: empty, SOC max_retries, contradiction, management commands | §3.3, §2.5, §2.6, §3.1 |
| r2 iceman N2/N3/N4: circuit existing, flag hook, metrics wiring | §3.7, §3.8, §3.9, §3.10, AC10 |
| Minor citation/domain count | §0, §5, §2.3 |

## 12. GBrain writeback

GBrain writeback: none (planning slice, khong co durable fact moi ngoai plan).
