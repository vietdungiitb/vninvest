# B3 AUDIT VERDICT r2 — DEPTH-CHART-0122 (S7)

- Auditor: `opencode/hy4-flash-free#high` — doc lap, CHI DOC + kiem chung; KHONG sua source. Vong 2.
- Identity khai (theo brief): coordinator `opencode-go/muse-ember-1.1-free` · planner `opencode/subq-savant-1.4-free#max` · coder du kien `opencode-go/subq-savant-1.4-free#max` · seat nay `opencode/hy4-flash-free#high` · seat kia `opencode/deepseek-v4.1-flash-free#max`.
- Da doc verdict r1 cua CHAIN SEAT (`B3-hy4.md` @ `1305ab050`, AGREE + R-A/R-B/R-C) VA r1 cua seat kia (`B3-deepseek.md` @ `9bc1e2b10`, NEED_REVISION O1-O8). KHONG doc verdict r2 cua seat kia truoc khi chot file nay.
- Object: `docs/PLAN_DEPTH_CHART_0122.md` @ HEAD `999ce507ece55e8c26e32dcc74ea82e63e227f0b` (worktree `D:\Mujoco Projects\wt\depth-chart-0122`, branch `feat/depth-chart-0122`, sach). Rev1 `9f4d379b5` -> rev2 `999ce507e`: 169 them / 100 xoa.
- Ngay: 2026-12-19. Heartbeat dau phien: `node scripts/coord-claim.cjs heartbeat --slice DEPTH-CHART-0122` => RC 0.

## Verdict r2: AGREE + reservation

0 blocker + 0 major. Tat ca O1-O8 (r1 deepseek) va R-A/R-B/R-C (r1 hy4) da duoc dong o cap plan bang citation tu mo, trong do O1 (blocker) duoc kiem chung truc tiep tren tarball pin `vninvestcharts-widget-0.4.7-ent.tgz`. Khong co loi MOI do revision tao ra o muc blocker/major. Cho phep tiep tuc B5/B6.

Reservation con lai: **R-A van mo ve mat su that** (schema/nhip `top_price` live chua do, ngoai phien) — revision da them triage AC9 + lenh cam tuyen bo, nhung chi duoc dong thuc su sau AC9 trong phien Monday 2026-12-21 09:00 ICT. Day la reservation hien huu, khong phai loi plan; khong chuan merge code nhung cam claim production correctness.

## Bang dong / mo (tu mo file:line, khong tin plan tu khai)

| Id | Muc r1 | Trang thai r2 | Bang chung tu kiem (file:line that) |
|---|---|---|---|
| O1 | BLOCKER — level `{price, volume}` phá widget đòi `size` | **DONG** | Tar `packages/web/vendor/vninvestcharts-widget-0.4.7-ent.tgz` pin tai `packages/web/package.json:107`. Giai nen: `dist/dts/widget/adapters/depthChartClient.d.ts:1-4` = `OrderbookDepthLevel {price:number; size:number}`; `:5-12` `OrderbookDepthResponse` co `data_quality?/note?`. `dist/adapters-reference/index.cjs`: `function Je(t){...typeof e.price=="number"&&typeof e.size=="number"}` + `Xe()` `!Je(i.bids)||!Je(i.asks)?null:o` — level thieu `size` bi coi unavailable. Twin source `D:\Mujoco Projects\vninvestcharts-widget\src\widget\adapters\depthChartClient.ts:17-20,32-37,55` khop chinh xac plan `:91`. Panel `.../OrderbookDomPanel.tsx:19-33` render `level.price` + `level.size` (`:28-29`), `snapshot.timestamp/bids/asks` (`:57-62`) => them `size` la du, khong can sua consumer. Plan dong: §1.3 `:86-91`, §5.2 `:208-215`, D9 `:261`, AC1 `:116`, AC7 `:154-155`, test `test_level_carries_size_equal_volume` `:154,286`. 7 khoa top-level giu nguyen (`:154`, `:215`). |
| O2 | Major — host binding che unavailable | **DONG (known limitation)** | `chartEnterpriseBinding.js:13-21,32-43` map luon truthy — xac nhan lai. Plan ghi ro limitation `:93,217`, §10 R9 `:369`, va AC7 `:156` **KHONG** assert FE binding. Dung dang (a) cua yeu cau O2. |
| O3 | Major — VPS §9.2 thieu env integration | **DONG** | Plan `:329-330` co `-e REDIS_URL=redis://core-redis:6379/3 -e DEPTH_CHART_REDIS_INTEGRATION=1`; `:335` bat doc output `... ok` khong skip; `:117,291` goi `reset_redis_client()`; teardown `:336-341`. Network `vninvest-staging_vninvest_network` hop le: `docker-compose.staging.yml:35 name: vninvest-staging` + `docker-compose.yml:249-250 networks: vninvest_network`. |
| O4 | Major — baseline c6010a51b thieu module S3 | **DONG** | `git rev-parse origin/dev` = `e4b23a932e7...` = HEAD baseline moi; `git cat-file -e e4b23a932:.../dnse_ws_stream.py` exit 0 va `.../test_dnse_ws_stream_prodpath.py` exit 0; `c6010a51b` exit 128. Plan `:8,157-159,342` da doi. |
| O5 | Major/medium — qty key la + triage S3 gap vs S7 gap | **DONG** | `dnse_ws_stream.py:819` that co fallback `volume -> qtty -> matchQtty -> q`. Plan `:77,246` them `_QTY_KEYS=('qtty','quantity','q')`, D4 `:256`, D10 `:262`, AC9 triage 4 nhanh `:162`. |
| O6 | Medium — partial/empty-book/bool/volume:0 | **DONG** | §5.3 bang `:231-239` chot 3 gia tri, thu tu quyet dinh `:239`; AC4 `:138-139` bool skip, `:143` empty-book unavailable, `:144-147` assert `data_quality`, D3 `:255` ghi ly do khong nhan 0. |
| O7 | Minor — trade-off stale 60s/TTL 300 | **DONG** | D2 `:254` ghi trade-off chap nhan + env tuoi; AC3 `:122-124` test 59s/61s + override 5s. |
| O8 | Minor — teardown chi comment | **DONG** | Plan `:336-341` 3 lenh ssh rieng, chay ca khi test do, co `git worktree list` cuoi. |
| R-A (hy4 r1) | Reservation cao — schema/nhip chua do | **DONG cap plan / CON MO su that** | AC9 `:162-163` triage + `:163,351` cam tuyen bo production correctness; §10 R1/R2 `:361-362`; `CHUA XAC MINH` `:371`. |
| R-B (hy4 r1) | Reservation nho — partial 1 gia tri + assert | **DONG** | §5.3 `:231-239`, AC4 `:144-146` assert `data_quality` cho partial/realtime. |
| R-C (hy4 r1) | Reservation nho — test am tinh nested non-literal | **DONG** | AC4 `:140` case `"[{'price':100000,'qtty':nan}]"` + `test_nested_non_literal_unavailable` `:283`; D5 `:257`. |
## Findings MOI do revision tao ra (deu KHONG phai blocker/major)

| Id | Muc | Chi tiet | Xu ly |
|---|---|---|---|
| N1 | nho (MOI) | `test_partial_side_served` duoc two AC4 rows tham chieu voi 2 Given khac nhau: `:141` (1 phia non-literal) va `:144` (1 side hong noi chung). §8.1 `:283` chi liet ke ten mot lan. Mot test duy nhat co the cover ca 2 bang subTest, nhung neu coder chi viet 1 case thi case kia khong co test rieng. | Coder: gom 2 Given vao 1 test voi `subTest`, hoac doi ten 1 case. B8 verify. Khong chan merge. |
| N2 | nho (MOI, quan sat) | Gia tri `data_quality='partial'` moi khong duoc tarball xu ly dac biet: `getOrderbookDepthWithNote` trong `dist/adapters-reference/index.cjs` chi co nhanh `data_quality==="unavailable" || (bids.length===0&&asks.length===0)` => `partial` van render snapshot; `StockOrderBookWidget.jsx:154-161` cung chi badge khi `'unavailable'`. Nghia la FE khong hien thi dau hieu "partial". Plan khong tuyen bo nguoc lai (`:156` gioi han AC7 o BE), nen day la hanh vi chap nhan, khong sai. | Ghi nhan trong handoff neu Owner muon badge partial; khong sua trong slice nay. |
| N3 | nho (MOI, quan sat) | AC9 triage nhanh (i) `:162` yeu cau "hash rong/EXISTS 0 **trong khi** ticks con" — truong hop ca hash lan ticks deu rong (S3 khong chay/ngoai phien) khong co nhanh rieng. | Coder/coordinator them 1 dong khi chay AC9: ca 2 rong = kiem status service/leader truoc. Khong chan merge. |

Khong co loi MOI o cap blocker/major. Cac diem r1 da khong bi lam sai boi revision: repr decode (`ast.literal_eval`, `:244,257`) — da probe that o r1 va giu nguyen; side/qtty (`bid/offer` + `qtty/quantity/q`, `:243-247`) van khop `market_service.py:204-206` va `dnse_ws_stream.py:819`; stale 60s (`settings.py:491`, D2 `:254`); taxonomy 4 loai HTTP 200 (D6 `:258`, `native_views.py:979-987`); Redis db3 (`docker-compose.yml:75,116,151`, `docker-compose.prod.yml:94,148`, D7 `:259`).

## Kiem chung doc lap da chay trong phien r2

- `git rev-parse HEAD` = `999ce507ece55e8c26e32dcc74ea82e63e227f0b`; `git status --short --branch` = `## feat/depth-chart-0122` (sach); heartbeat RC 0.
- Giai nen tarball that vao temp ngoai repo (`wt047-r2`), doc d.ts + cjs, xoa temp sau (`TEMP_CLEAN:True`). Khong ghi de source/worktree; chi file verdict nay.
- `git cat-file -e` 3 lan (e4b23a932 module/test = 0; c6010a51b = 128) + `git rev-parse origin/dev` = `e4b23a932e776...`.
- Grep xac nhan khong co `OrderbookDomPanelHost.tsx` source trong `packages/web/src` (chi `chartEnterpriseBinding.js` + test parity) — plan `:90` noi dung dung.
- Doc `identity_access/permissions.py:39-52`: `require_pat_scopes_or_human_session` return som cho auth khong phai `CorePATCredential` => view test dung `force_authenticate` thuong la du; khong phai blocker (ghi de coder biet, khong phai loi moi).

## Ket luan r2

**AGREE + reservation** — 0 blocker + 0 major, cho phep code (B5/B6). R-A chi dong that sau AC9 Monday 2026-12-21 (hoac phien gan nhat); trong moi ghi chep cua slice cam tuyen bo production correctness truoc do. N1-N2-N3 la minor, khong chan merge. Khong doc verdict r2 cua slot `opencode/deepseek-v4.1-flash-free#max` truoc khi chot file nay.
