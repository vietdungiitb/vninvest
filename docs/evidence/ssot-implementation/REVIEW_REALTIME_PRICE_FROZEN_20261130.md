# REVIEW — Phản biện độc lập DIAG_REALTIME_PRICE_FROZEN_20261130

- **Scope/ngày**: 2026-11-30 · review điều tra `docs/evidence/ssot-implementation/DIAG_REALTIME_PRICE_FROZEN_20261130.md` (hiện chỉ nằm ở worktree `wt/price-rebase-s2`, **chưa có trên cây chính**).
- **Vai trò**: auditor độc lập, **chỉ đọc + probe read-only**, không sửa code runtime.
- **Verdict**: **AGREE phần root cause + NEED_REVISION phần phương án**. Đồng ý nguyên nhân "circuit KBS mở → `live=0` → DailyPrice → ghi `stale=False`"; **không đồng ý thứ tự ưu tiên** P0 fallback trước P1 lọc symbol, và có 5 citation sai cần đính chính trước khi giao đội code.
- **Baseline**: main tree `D:\Mujoco Projects\vninvest` @ `feat/broker-config-r1` / `a90abb5fd`, đang có WIP (`docs/CODE_CHANGE_AUDIT_LEDGER.md`, `SocBrokerPanel.tsx`, 6 docs chưa track) ⇒ **không mở slice từ cây này** (L-001/L-002/L-005). `node packages/web/scripts/check-multi-agent.mjs` → `0 lỗi, 0 trùng số migration — PASS` (kèm ~120 cảnh báo claim stale cũ, baseline noise).

## 0. Năm finding nghiêm trọng nhất (đọc đầu tiên)

**(1)** Root cause đúng nhưng **ưu tiên bị đảo**: log staging cho thấy **3/3 batch 1.942 mã đều fail** (`Invalid derivative or bond symbol`) và **2/2 batch 1.400 mã đều thành công** (`live=600`, `live=620`). Lọc symbol là sửa gốc; fallback VCI chỉ là giảm nhẹ và **chưa được chứng minh** chạy được với đúng 1.942 mã đó — đẩy P0 fallback lên trước có nguy cơ **mở circuit VCI** (F-1). **(2)** `stale=False` là bug trung thực dữ liệu lớn hơn DIAG nghĩ: ngay batch 1.400 "thành công" cũng chỉ có 600–620/1.400 live ⇒ ~56% mã vẫn lấy DailyPrice mà báo realtime; FE đã có badge sẵn nên sửa BE là đủ (F-2). **(3)** DIAG chép "fallback tương tự `_resolve_daily_history_source`" — hàm đó **chỉ đổi chuỗi source**, không có cơ chế thử provider thứ hai; P0 là cơ chế mới, phải thiết kế + test riêng (F-3). **(4)** 5 `file:line` trong DIAG trỏ sai chỗ (FE realtime, header, stale, daily fallback) ⇒ đội code có thể sửa nhầm (F-7). **(5)** `fetched_at` không phải tín hiệu freshness sau khi sửa (materializer không ghi field này, `auto_now` vẫn cập nhật dù dùng DailyPrice) ⇒ tiêu chí "fetched_at cập nhật" của DIAG là false-green (F-5).

## 1. Bằng chứng tự mở đọc (không tin citation của DIAG)

| File:line (tự mở) | Nội dung thật |
|---|---|
| `packages/web/src/features/stock-detail/components/StockDetailHeader.js:43` | `current_price ?? price ?? close_price` — đúng như DIAG |
| `StockDetailHeader.js:87` | badge `snapshot?.stale && t(tk("stale"))` **đã có sẵn** |
| `packages/web/src/i18n/locales/{vi,en}/stockDetail.js:310` | key `stale` có cả 2 locale |
| `packages/web/src/features/stock-detail/components/StockSessionWitness.js:14-22` | chỉ đọc `selectedSession` để hiển thị — đúng |
| `packages/web/src/features/stock-detail/hooks/useStockDetailPageModel.js:361-382` | `handleRealtimeSnapshot` + throttle **250 ms** |
| `useStockDetailPageModel.js:384-396` | subscription `quotesBySymbol[symbol]` → forward (nơi DIAG ghi `:416-421` là **sai**, đó là `advisoryFallbackFlags`) |
| `packages/web/src/pages/StockDetailPage.tsx:385-394` | truyền `snapshot` thẳng cho header (DIAG ghi `:409-412` là **sai**, đó là `WorkstationLayout`) |
| `stock_mgmt_native_views.py:572-642` | `_build_price_change_map`; `:613` fallback `_to_float(latest_daily.get('close'))` (không phải `effective_close`); `:617` `stale`; `:640` payload có `stale` |
| `vnbroker_adapter.py:31,49-52` | roster `VCI/KBS/DNSE/SSI`; `_provider_available` chỉ chặn SSI thiếu key |
| `vnbroker_adapter.py:264-303` | SOC `preferred_provider` → config `data_source` → VCI |
| `vnbroker_adapter.py:578-583` | circuit mở ⇒ `return {}` — đúng |
| `vnbroker_adapter.py:615-618,643-646` | exception ⇒ `record_provider_failure`; rỗng ⇒ failure; có kết quả ⇒ success |
| `vnbroker_provider_health.py:143-175` | failure tăng `consecutive_failures`, ≥ threshold ⇒ `OPEN` |
| `vnbroker_provider_health.py:178-205` | hết cooldown ⇒ **ghi `HALF_OPEN` rồi trả False** (side effect, :201-204) |
| `vnbroker_adapter.py:323-353` | `_resolve_daily_history_source` **chỉ trả chuỗi source** (DNSE→VCI), không retry runtime |
| `vnbroker_adapter.py:526-557` | `fetch_realtime_price` cũng `return None` khi circuit mở |
| `vnbroker_materializer.py:16-30` | `_SNAPSHOT_COMPARE_FIELDS` **có `stale`** (`:29`) ⇒ sửa stale sẽ update row cũ |
| `vnbroker_materializer.py:184-185,200-211` | batch call → `live_prices`; log `live=N/M` |
| `vnbroker_materializer.py:224-240` | `elif today_db_price:` fallback DailyPrice |
| `vnbroker_materializer.py:257-271` | `stale: False` cứng ở **`:270`** (DIAG ghi `:274-288` — lệch) |

### Probe read-only trên staging (lệnh tái tạo)

```bash
# file script: C:\Users\Pham Viet Dung\AppData\Local\Temp\opencode\probe_price_frozen{,2,3,4,5}.sh
$b64 = [Convert]::ToBase64String([IO.File]::ReadAllBytes('<script>'))
ssh -i "$HOME/.ssh/id_ed25519" root@14.225.255.47 "echo $b64 | base64 -d | bash"
```

Kết quả (đo 2026-11-30 ~10:39 local):

- `market_data_stockprofile`: **1.400** active, **toàn bộ symbol dài 3 ký tự**, chỉ `NT2` có chữ số ⇒ **không có mã phái sinh/trái phiếu trong StockProfile**.
- `market_data_vnstockruntimeconfig`: `1|KBS|t`.
- `market_data_vnbrokerproviderhealth`: `kbs|unhealthy|open|6|1554446|567307|Dữ liệu trống cho mã CMWG2613 với interval 1D.`; `vci|healthy|closed|0|316138|21282|`.
- `market_serving_symbolsnapshot` TPB: `12150.00|f|vnbroker_native|2026-11-30 02:17:16.59827+00`.
- `docker logs vninvest-core-worker`, lọc `Fetching batch price board snapshot` + `live_prices fetched via adapter`, cùng ngày:

| Thời gian | Universe | Kết quả |
|---|---|---|
| 10:16:10 → 10:16:35 | **1.942** | `ERROR Invalid derivative or bond symbol` → `live=0/1942` |
| 10:18:11 → 10:18:59 | 1.400 | `live=600/1400` |
| 10:21:33 → 10:21:59 | **1.942** | `ERROR ...` → `live=0/1942` |
| 10:34:56 → 10:35:48 | 1.400 | `live=620/1400` |
| 10:36:44 → 10:37:11 | **1.942** | `ERROR ...` → `live=0/1942` |

- Log thư viện cùng lúc: `vnbroker.explorer.kbs.quote ... Symbol conversion skipped for 41B5G9000: Unknown underlying asset ... Supported prefixes: VN30, VN100, GB05, GB10` ⇒ bằng chứng trực tiếp có mã phái sinh trong universe 1.942.
- Worker `realtime-prefetch`: `realtime price empty for CMWG2613 / CMWG2602 / BAB124026 ... via KBS after lookback` ⇒ **đường per-symbol cũng đang fail** (xem F-4).
- `1.942` đến từ `run_market_data_queue_tier_scheduler` (`bootstrap.active_symbols: 1942`), **không phải** 1.400 StockProfile — DIAG ghi đúng số nhưng không nói rõ nguồn.

## 2. Luồng dữ liệu đã trace

`KBS circuit open` → `vnbroker_adapter.py:578` `return {}` → `vnbroker_materializer.py:202` `live=None` → `:232` dùng `DailyPrice` → `:270` ghi `stale=False` → `:291-301` bulk upsert → `stock_mgmt_native_views.py:613,617,640` trả `current_price` + `stale:false` → `StockDetailPage.tsx:385` → `StockDetailHeader.js:43,87`. Banner `StockSessionWitness` nằm ở `:396`, **không nằm trên đường giá** — DIAG loại trừ đúng.

## 3. CONTRADICTIONS (DIAG ↔ thực tế)

| DIAG | Thực tế | Tác động |
|---|---|---|
| `useStockDetailPageModel.js:416-421` forward realtime | `:384-396` + `:361-382` (`416-421` là advisory fallback) | Sửa nhầm chỗ; test fail-before vô tác dụng |
| `StockDetailPage.tsx:409-412` truyền snapshot | `packages/web/src/pages/StockDetailPage.tsx:385-394` (đường dẫn + dòng đều sai) | Citation không tái hiện được |
| `vnbroker_materializer.py:274-288` ghi stale | `:270` | Test nên target đúng dòng |
| `effective_close(latest_daily)` | `:613` `_to_float(latest_daily.get('close'))` | Sai tên hàm |
| "fallback tương tự `_resolve_daily_history_source`" | `:323-353` chỉ đổi chuỗi source, không retry | P0 là cơ chế mới, không copy được |
| "P0 fallback, P1 lọc symbol" | A/B: lọc symbol là nguyên nhân gốc, fallback chưa probe được | Ưu tiên sai; rủi ro lan circuit sang VCI |
| "fetched_at cập nhật" là validation | materializer không ghi `fetched_at` (`auto_now`) | False-green |
| Doc nằm ở `docs/evidence/ssot-implementation/` | **chỉ có trong `wt/price-rebase-s2`**, vắng trên cây chính | Evidence chưa land |

## 4. Findings

| ID | Mức | File:line | Thực tế / Tác động | Đề xuất |
|---|---|---|---|---|
| F-1 | **P0** | `vnbroker_adapter.py:591,600-607` + worker log | Universe 1.942 (từ scheduler) chứa `41B5G9000`, `CMWG*`, `BAB*` → 3/3 batch fail; 1.400 sạch → 2/2 success. Đây là **nguyên nhân gốc**, không phải fallback. | Lọc symbol **trước** `fetch_multiple` (defense-in-depth: sửa universebuilder + guard trong adapter). Fail-before test với đúng symbol đã capture. |
| F-2 | **P0** | `vnbroker_materializer.py:225-240,270` | `stale=False` dù `live=0`; ngay batch tốt cũng 780/1400 rơi fallback. UI tưởng realtime. | `stale = not bool(live)`; cân nhắc `market_status='open'` (`:268`) cũng phải trung thực. Không cần sửa FE — badge đã có ở `StockDetailHeader.js:87`. |
| F-3 | P1 | `vnbroker_adapter.py:560-647`, `vnbroker_provider_health.py:201-204` | Fallback runtime chưa tồn tại; `is_circuit_open()` **có side effect** đổi `OPEN→HALF_OPEN`. | Nếu làm: candidate list rõ, `_provider_available`, không gọi cùng provider 2 lần, `record_provider_success/failure` đúng, xử lý "tất cả mở circuit". Probe VCI với đúng 1.942 mã **trước khi** cam kết. |
| F-4 | P1 | `vnbroker_adapter.py:526-557` + prefetch log | `fetch_realtime_price` cũng `return None` on circuit; prefetch worker fail hàng loạt cho mã CMWG/41*. Liệu realtime feed có bị ảnh hưởng hay không: **CHƯA XÁC MINH** (chưa trace tới consumer cuối của `RealtimeContext`). | Traces tiếp trước khi sửa; nếu feed dùng path này thì P0 batch-only **không đủ** để header nháy giá. |
| F-5 | P2 | `vnbroker_materializer.py:291-301` | `fetched_at` là `auto_now`, cập nhật cả khi dùng DailyPrice. | Bỏ tiêu chí "fetched_at cập nhật"; dùng `stale` + `source` để nghiệm thu. |
| F-6 | P1 | main tree `git status` | Cây đang ở branch/WIP của agent khác; `CLAIMS.md` có nhiễu EOL cũ. | Worktree mới từ `origin/dev`, branch `feat/<agent>` **đúng tên** (L-M02), claim trước dòng code, `agent-install-hooks.sh`. |
| F-7 | P2 | DIAG §2-§6 | 5 citation sai + doc chưa land. | Đính chính trong slice, copy DIAG + review vào branch mới. |

## 5. Quyết định / chỉ đạo đội code

**KHÔNG mở slice theo thứ tự P0(fallback)+P1(lọc)+P1(stale) như DIAG đề xuất.** Mở 1 slice BE theo thứ tự sau (tất cả chạy `workflow-dev-loop`, fail-before, test trên VPS staging — cấm local Docker):

1. **S1 — P0, gốc**: lọc mã phái sinh/trái phiếu khỏi universe 1.942 trước `fetch_multiple`. Scope: universe builder (`service_ops`/`data_ingest`) + guard trong `fetch_price_board_snapshots_batch`. AC: với `['TPB','41B5G9000','CMWG2613','BAB122032']` chỉ `TPB` tới provider; control dương tính: list toàn mã hợp lệ không bị cắt.
2. **S2 — P0, trung thực**: `stale = not bool(live)` trong materializer. AC: `live=0` + có DailyPrice ⇒ `SymbolSnapshot.stale=True` và bulk upsert **update được row cũ** (compare fields đã có `stale`); control: `live` có giá ⇒ `stale=False`.
3. **S3 — P1, resilience (có điều kiện)**: fallback provider khi circuit mở. **Chỉ làm sau S1**, và chỉ sau probe VCI với đúng universe 1.942 trả kết quả thật. Nếu probe fail ⇒ ghi `CHƯA XÁC MINH`, không ship.
4. **S4 — P2, tách ticket riêng**: hot/warm/cold tier — scheduler hiện `active_symbols=1942` nhưng `groups=[]`, `cold_full_market=no_symbols`; cần điều tra riêng, không gộp vào slice này.
5. **FE**: **không đổi code** cho S1–S3. Badge stale + i18n đã có; chỉ thêm 1 test component regression nếu muốn.

**Điều kiện trước dòng code đầu tiên**: worktree mới từ `origin/dev` · claim `feat/<agent>` khớp tên · nạp `project-lessons` · `check-multi-agent` PASS trên cây mới · test RED chạy trên code cũ · đăng DIAG (đã đính chính 5 citation) vào branch.

## 6. Tests/validation bắt buộc

- `market_data/tests/test_vnbroker_batch_symbol_filter.py` (mới) — fail-before với symbol thật đã capture.
- `service_ops/tests/test_vnbroker_console.py` — mở rộng circuit tests (`is_circuit_open` half-open side effect).
- `market_serving/tests/test_queue_recovery_snapshot_bulk.py` — thêm case `batch={}` ⇒ `stale=True` + case dương tính.
- `market_data/tests/test_vnbroker_adapter_circuit_fallback.py` (mới, nếu làm S3) — assert VCI được gọi, không gọi trùng provider, `record_provider_success('VCI')`.
- Staging: so sánh `price` TPB trước/sau 5 phút trong giờ giao dịch; **đọc `stale`/`source`, không đọc `fetched_at`**.
- Gate: `node packages/web/scripts/check-multi-agent.mjs` · `node scripts/pre-push-gate.mjs` · BE suite trên VPS (DB riêng) · `npx tsc --noEmit` (dù FE không đổi).

## 7. Quality gates của chính review này

`check-multi-agent` **PASS** (0 lỗi) trên cây chính — baseline có nhiều warning claim stale cũ. **CHƯA CHẠY**: BE/FE test, build, E2E — review này không đổi code runtime. Mọi số liệu ở §1 đều có lệnh tái tạo. Không báo PASS cho phương án đề xuất.

## 8. Câu hỏi cần Owner

1. Probe VCI với đúng universe 1.942: có trả live thật không? (quyết định S3 có ship không)
2. Có sửa luôn đường `fetch_realtime_price` per-symbol (F-4) trong slice này không, hay tách riêng?
3. `market_status='open'` ghi cứng khi fallback DailyPrice có được tính là "bịa dữ liệu" cần sửa trong S2 không?

## 9. Đánh giá tổng thể

**Implementable có điều kiện.** Root cause đúng và đã có bằng chứng A/B mạnh hơn cả DIAG gốc. Blocker không nằm ở hiểu biết kỹ thuật mà ở **(a)** thứ tự ưu tiên, **(b)** chưa probe VCI, **(c)** cây làm việc đang có WIP của agent khác. Sau khi chốt 3 câu hỏi trên, S1+S2 đủ để giá TPB/trang workstation trung thực; S3 là resilience, không phải fix giá đứng im.

## 10. Lessons áp dụng + checklist

`Lessons áp dụng: [L-V01, L-V02, L-V04, L-001, L-002, L-005, L-007, L-M02]` · FILES READ: `docs/LESSONS/verification.md`, `docs/LESSONS/multi-agent.md`.

- [x] Mọi số kèm lệnh tái tạo (script probe + lệnh ssh ở §1) — L-V01.
- [x] Root cause kế thừa có phản chứng: A/B 1.942 vs 1.400 từ log thật + đọc source thư viện — L-V02.
- [x] Assert có control dương tính (mã hợp lệ vẫn tới provider; `live` có giá ⇒ `stale=False`) — L-V04.
- [x] Không commit file shared / không sửa cây đang WIP; worktree + claim trước code — L-001/L-002/L-005.
- [x] Không có môi trường ⇒ ghi `CHƯA CHẠY` (FE/BE test của review này) — L-007.
- [x] Tên branch `feat/<agent>` khớp claim — L-M02.
- [ ] **GHI LESSON MỚI**: bắt buộc nếu trong lúc implement S1–S3 mắc lỗi citation/EOL/false-green đã tốn thời gian — ghi ngay theo Step 6 của skill.
