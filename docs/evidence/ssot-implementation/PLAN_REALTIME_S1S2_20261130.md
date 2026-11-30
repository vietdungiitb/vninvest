# Slice S1+S2 — sửa gốc realtime price + stale trung thực (2026-11-30)

**Lessons áp dụng: [L-V01, L-V02, L-V04, L-001, L-002, L-007, L-M02]** · Branch `feat/realtime-price-s1s2` · Entry 740 · **KHÔNG làm S3 fallback**.

## 1. Baseline có lệnh tái tạo

- Universe 1.942 (`GlobalSymbolRegistry(is_active=True)`) → `VCI.fetch_multiple` fail `Invalid derivative or bond symbol`, 0 kết quả. Chứa `41B5G9000`, `CMWG2613`, `BAB122032`.
- Universe 1.413 (lọc `re.fullmatch(r'[A-Z]{2,3}[0-9]{0,2}', s)`) → `1412/1413` kết quả. Probe staging: 1.942 → giữ 1.498 / bỏ 444, **0 mã StockProfile bị cắt**, `NT2` giữ; `41B5G9000`, `CMWG2613`, `BAB122032` đều bị loại. `re.match`/`re.search` KHÔNG dùng (sẽ lọt `CMWG2613` → `CMW`).
- Worker log: 3/3 batch 1.942 fail, 2/2 batch 1.400 success (`live=600/620`).
- TPB snapshot: `price=12150`, `stale=f`, `source=vnbroker_native` dù `live=0`.

## 2. Scope

**S1 (P0)** — lọc symbol trước `fetch_multiple`:
- Pure helper `filter_fetchable_symbols(symbols)` trong `market_data/vnbroker_adapter.py`: giữ equity bằng **`re.fullmatch(r'[A-Z]{2,3}[0-9]{0,2}', s)`**; log số symbol bị bỏ; control dương tính TPB/NT2 vẫn đi qua.
- Guard trong `fetch_price_board_snapshots_batch` (`vnbroker_adapter.py:589-591`): dùng helper sau khi `cleaned_symbols`; nếu rỗng → `{}`. Đây là SSOT chặn mọi caller.
- Các call-site nguồn symbol cũng dùng helper để không đưa mã phái sinh vào batch ngay từ đầu: `data_ingest/tasks.py:162-170` (price board), `service_ops/tasks.py:1124` → **`service_ops/dataops_market_data.py:243`** (selector thật; `:364-372` chỉ là parity-window sample), **`service_ops/tasks.py:364-372` → `fetch_price_board_snapshot`**, `market_serving/realtime_prefetch.py:184-222` (`_collect_universe_symbols`), `market_serving/vnbroker_materializer.py:33-40` (`_normalize_target_symbols` fallback StockProfile). Nếu call-site nào không sửa được trong slice ⇒ ghi rõ guard adapter `:589-591` vẫn chặn (SSOT), không khẳng định "sạch từ đầu".

**S2 (P0)** — stale/trạng thái trung thực trong `market_serving/vnbroker_materializer.py`:
- `stale = live is None` thay vì `False` cứng (giá trị thật tại **`:287`**; `:270` chỉ là comment — bản review ghi `:270` đã lệch).
- `market_status = SymbolSnapshot.MarketStatusChoices.OPEN if live else SymbolSnapshot.MarketStatusChoices.CLOSED` (`:285`); module chỉ import `SymbolSnapshot` tại `:149`, **không có `MarketStatusChoices` ở module scope**.
- `_SNAPSHOT_COMPARE_FIELDS` đã có `stale` + `market_status` (`:16-30`) ⇒ bulk upsert update row cũ.
- **Không đổi FE** (badge tại `StockDetailHeader.js:87`, i18n 2 locale).
- Control hệ quả: `signal_intelligence/materializers.py:392` lọc `SymbolSnapshot.objects.filter(stale=True)` → sau S2 số stale tăng (~56%.batch 1400). `materialize_stale_quote_alerts` dedup theo `source_ref=stale_quote:{symbol}:{session_date}` (`:398-411`) nên không flood bản ghi mới; vẫn phải chạy 2 lần liên tiếp trên staging và assert số `UnifiedAlert` mới **không tăng** ở lần 2. Không sửa logic alert trong slice này — chỉ đo + ghi evidence.

## 3. AC

- **AC1**: `pytest .../test_vnbroker_batch_symbol_filter.py -q` — fail-before: với `['TPB','41B5G9000','CMWG2613','BAB122032','NT2']`, provider chỉ nhận `['NT2','TPB']` (dùng `fullmatch`, không `match`); control: list toàn mã hợp lệ (lấy 1.400 StockProfile thật) không bị cắt.
- **AC2**: `pytest .../test_queue_recovery_snapshot_bulk.py -q` — `live=0` + DailyPrice ⇒ `stale=True`, `market_status='closed'`; control `live` có giá ⇒ `stale=False`, `'open'`. Thêm case gọi `materialize_stale_quote_alerts` 2 lần ⇒ lần 2 không tạo alert mới (dedup `source_ref`).
- **AC3**: staging probe sau deploy: snapshot TPB `stale`/`source` phản ánh đúng có live hay fallback; **KHÔNG dùng `fetched_at`** (auto_now).
- **AC4**: `check-multi-agent`, `pre-push-gate`, `makemigrations --check`, BE suite trên VPS DB riêng, `tsc --noEmit`.
- **AC5**: `git diff --stat` không có file FE, không migration/schema/flag; S3 fallback **không đụng**.

## 4. SCOPE / LIMIT / STOP

~5 file BE + 2 file test + evidence/ledger. LIMIT 3 vòng audit. STOP nếu test cũ phản đối không có rationale trung thực, hoặc probe staging cho thấy lọc symbol cắt mã hợp lệ (>5% universe 1400).
