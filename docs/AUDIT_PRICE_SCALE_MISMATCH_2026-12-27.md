# AUDIT — Lệch thang giá x1000 trong nến intraday (VIC/VHM và toàn thị trường)

- Ngày audit: 2026-12-27. Phạm vi: ảnh chụp chart staging `charts.edusuccess.vn` (VIC/VHM 1H) đối chiếu DB staging thật (VPS `14.225.255.47`, image `vninvest-core-api:cutover`) và code hai repo (`vninvest` @ `dbf332d07`, `vnbroker` 3.12.0 cài trong container).
- Kết luận một dòng: **lỗi không nằm ở widget** — DB chứa đồng thời hai thang giá (VND đầy đủ và nghìn đồng) trong cùng `IntradayTick`/`IntradayBar` từ 21/12/2026, và chart vẽ đúng dữ liệu hỏng đó. Phạm vi đo được: **50+ mã ở tầng bar, 100–140+ mã ở tầng tick mỗi ngày**, mọi khung intraday. Mức độ: **P0**.

## 1. Bằng chứng từ hình ảnh (đọc ảnh, đối chiếu DB ngay trong audit)

| Quan sát trên ảnh | Diễn giải | Đối chiếu DB |
|---|---|---|
| VIC 1H: header `O238 H239 L237 C237`, trục tung `400.000 / 200.000 / -200.000`, EMA(20) = `58.806,54` suy giảm từ ~235.000 sau ~22/12 | Header/trục lệch thang: giá mới nhất ở thang nghìn (237) trên trục thang VND đầy đủ; EMA là trung bình hỗn hợp hai thang nên "chảy" dần về thang nhỏ | Bar 1H VIC mới nhất: close `237.00` (`dnse_backfill`, 25/12); bar 14–22/12: `239.500–252.000`; DailyPrice 24/12 `raw_close=239100` |
| VHM 1H: header `O51 H51 L50 C51`, trục tới `80.000`, dải Bollinger dưới âm (~-35.000), EMA(20)=`13.214,05` | Dải BB âm là không thể với chuỗi giá thật → đầu vào chỉ báo là chuỗi trộn hai thang | Bar 1H VHM 23–25/12: `49,85–52,70` (`dnse_backfill`); tới 22/12: `52.300–56.200`; DailyPrice 24/12 `raw_close=50600` |
| Nến 2 mã bị bẹp thành chấm sát trục 0 từ ~22/12 (VIC) / ~18–22/12 (VHM), volume vẫn bình thường | Hàm lượng (volume) đúng, chỉ giá sai thang; autoscale theo min/max của cả hai thang làm bẹp phần dữ liệu đúng | Volume tick hai thang giống nhau theo từng lệnh (giá là trường duy nhất lệch) |
| BTCUSDT/ETHUSDT (Bybit) vẽ bình thường | Lỗi chỉ ở luồng dữ liệu chứng khoán VN, không phải engine render | — |

## 2. Định lượng phạm vi ảnh hưởng (đo thật trên staging, 27/12)

Điều kiện phát hiện (kế thừa đúng mẫu AUD-01 ngày 02/12): bar/tick có `price < 1000` trong khi `DailyPrice.raw_close >= 5000` cùng ngày (tỉ lệ ≥100 lần). Lưu ý điều kiện này **bỏ sót cổ phiếu giá dưới 5.000 VND** — phạm vi thật có thể rộng hơn số đo dưới.

### 2.1 Tầng bar (`IntradayBar`, từ 21/12)

| Ngày (ICT raw date) | Timeframe | Source | Số bar lỗi | Số mã |
|---|---|---|---:|---:|
| 21/12 | 1m / 5m / 15m / 1H / 2H / 4H | `rest` | 2545 / 850 / 386 / 168 / 147 / 81 | 51 |
| 22/12 | như trên | `rest` | 3829 / 1103 / 464 / 181 / 150 / 100 | 53 |
| 23/12 | như trên | `dnse_backfill` | 5165 / 1430 / 578 / 209 / 168 / 92 | 49 |
| 24/12 | như trên | `dnse_backfill` | 2642 / 780 / 320 / 121 / 103 / 64 | 44 |
| 25/12 | như trên | `dnse_backfill` | 13 / 13 / 13 / 12 / 11 / 7 | 5 (mới chạy một phần) |

- **Tổng: 21.745 bar lỗi, hợp nhất 58 mã**: AAA, ABW, ACB, AVG, BFC, BID, CAR, CMF, CTG, DGC, DIG, DNW, DPR, DXG, FPT, FRT, GAS, GEX, GVR, HAM, HAS, HBH, HFB, HPG, HSG, KDH, MBB, MIG, MSH, MWG, NLG, NTL, NTW, PDR, PND, PNJ, POB, QNS, REE, SJM, SSI, STB, TCB, TCH, TDS, THP, TMB, TVN, VBB, VCB, VCI, VHM, VIC, VNM, VNZ, VPB, VRE, WSB.
- Trước 21/12: **0 bar lỗi** trong cửa sổ kiểm tra từ 01/12. Điểm gãy đúng **21/12/2026**.
- Cùng một ngày/mã có thể tồn tại bar hai thang: ví dụ VIC 22/12 có 5 bar 1H `dnse_backfill` ở thang VND đầy đủ (239.500–243.500) và 4 bar `rest` ở thang nghìn (239,5–243,5) — API/trình vẽ lấy theo bucket sẽ tạo chuỗi hỗn hợp.

### 2.2 Tầng tick (`IntradayTick`, join DailyPrice cùng ngày)

| Ngày | Source thang nghìn | Số tick | Số mã |
|---|---|---:|---:|
| 21/12 | `rest` | 123.098 | 140 |
| 22/12 | `rest` | 184.472 | 141 |
| 22/12 | `dnse_ws` | 2.298 | 3 |
| 23/12 | `rest_dnse` | 234.392 | 114 |
| 23/12 | `dnse_ws` | 9.780 | 3 |
| 24/12 | `rest_dnse` | 143.595 | 108 |
| 24/12 | `dnse_ws` | 146.439 | 30 |
| 25/12 | `rest_dnse` | 17* | 5* |

\* 25/12 bị giới hạn bởi join DailyPrice cùng ngày (daily 25/12 chưa đủ dòng); số thật cao hơn. Mẫu VIC/VHM/VNM xác nhận hai thang cùng tồn tại: `dnse_system`/`vnbroker_intraday` luôn ở thang VND đầy đủ; `rest`/`rest_dnse`/`dnse_ws` luôn ở thang nghìn, từ đúng 21/12 (riêng `dnse_ws`: VNM 22/12, VN30 từ 24/12). Lưu ý nguồn `rest_vci` (FPT 23/12: 2.034 tick) ở thang VND đầy đủ — phát biểu "thang nghìn" chỉ đúng cho các source nêu tên ở trên, không phải mọi `rest_*`.

### 2.3 Không bị ảnh hưởng

- `DailyPrice` (nến ngày): `open/raw_close/adj_close` ở thang VND đầy đủ mọi ngày 18–24/12 đã kiểm (VIC 239.100 ngày 24/12) → khung 1D không sai thang.
- Volume của tick/bar: đúng ở cả hai thang.
- Depth chart: hash `vninvest:depth:*` lưu giá thang nghìn theo thiết kế WS `top_price`, là quy ước riêng của đường depth (không thuộc lỗi này).

## 3. Nguyên nhân gốc (chuỗi file:line, điểm lệch đầu tiên)

Giá thô DNSE (REST tape `matchPrice` và WS `trade_extra`) ở **thang nghìn đồng**; contract của DB nội bộ là **VND đầy đủ** (DailyPrice + các đường ghi cũ). Từ AUD-01 (02/12) repo đã có guard chuẩn hoá ở một số đường ghi, nhưng các đường mới từ S3/live-fix không qua guard:

1. **Bridge ghi tick không chuẩn hoá (điểm lệch đầu tiên phía WS/REST stream):** `market_data/dnse_ws_stream.py:579-623` — `_build_tick_row_from_stream` lấy thẳng `price = fields.get('price')` (`:588`) và ghi vào `IntradayTick` (`:617`), không hề đối chiếu thang.
2. **Đường REST realtime không qua guard:** `market_data/vnbroker_adapter.py:230-260` (`_normalize_intraday_trade_rows`, giá ở `:253` giữ nguyên), được `fetch_intraday_tape` dùng và publish stream với nhãn `rest_dnse` (`:1521-1533`). Trong khi đó đường backfill có guard đúng: `fetch_intraday_tape_history` (`vnbroker_adapter.py:1719-1775`) và `data_ingest/tasks.py:356-370` nhân ×1000 khi `ref_close>=5000 ∧ price<1000 ∧ tỉ lệ>=100`.
3. **Tổng hợp bar từ tick trộn thang không chuẩn hoá:** warm path dùng `data_ingest/intraday_bar_recompute.py:48-53` (giá ghi thẳng, không guard) rồi ghi đè bar (`data_ingest/tasks.py:616-660`); nhãn nguồn suy ra từ tick (`intraday_bar_recompute.py:21-27`) nên bar thang nghìn bị mang nhãn `rest`/`dnse_backfill` gây khó truy vết. Đường synthesize (`data_ingest/tasks.py:3268-3336`) chỉ cứu khi còn tick `dnse_system` và guard trong `_build_intraday_bar_payloads` (`:403-430`) phụ thuộc dòng DailyPrice tới hạn — không bảo vệ được đường warm/recompute. (Chi tiết từng bucket ngày 23/12 — VIC có tick `dnse_system` thang VND đầy đủ nhưng bar `dnse_backfill` lại thang nghìn — phụ thuộc thời điểm warm chạy so với backfill nạp tick; cơ chế theo bucket chưa pin hết, nhưng phù hợp với đường ghi không guard ở trên và không đổi kết luận.)
4. **Kích hoạt đúng 21/12:** commit `215a0f723` (11:16 ICT 21/12, DNSE-WS-LIVE-FIX-1221) sửa expire 10s của bridge — trước đó tick stream thang nghìn bị discard hết hạn nên không vào DB; sau sửa, bridge persist chúng xuống `IntradayTick` từ 21/12 (`rest` 123k tick ngày đầu tiên; tick `rest` xấu đầu tiên khoảng 16:00 ICT 21/12, sau commit). Nhánh WS thật (`dnse_ws`) xuất hiện muộn hơn một ngày (22/12, 3 mã) rồi phình theo VN30 từ 24/12 (30 mã).
5. **Giả thuyết bị bác:** (a) vnbroker 3.12 đổi đơn vị — env `vnbroker_PRICE_UNIT` UNSET ở cả api/worker, `normalize_intraday_prices` mặc định target VND nên no-op; giá thô DNSE vốn luôn thang nghìn. (b) DailyPrice sai thang — đo trực tiếp: đầy đủ mọi ngày. (c) Widget render sai — widget vẽ đúng dữ liệu DB hỗn hợp; sửa ở widget chỉ che triệu chứng.

## 4. Tác động hạ nguồn

- **Chart intraday mọi mã thuộc universe tape/WS** (đo được 58 mã tầng bar; universe tick 140+ mã/ngày): nến bẹp, EMA/BB/R-multiple… tính trên chuỗi hỗn hợp đều sai từ lúc trộn thang.
- **Session facts/CVD/whale:** giá trị giao dịch = giá × khối lượng — tick thang nghìn làm giá trị nhỏ đi 1000 lần trong các cửa sổ chứa chúng; đã thấy cảnh báo phủ sóng C1 (`raw_ratio 1.500`) khi materialize 14/12. Các bucket 21–25/12 của mã ảnh hưởng cần tính lại sau sửa tick.
- **Hung thần tái phát:** backfill/synthesize chạy lại từ tick thang nghìn sẽ tiếp tục sinh bar sai cho tới khi sửa ingest; chạy sóng backfill mới trước khi sửa sẽ phình phạm vi.

## 5. Đề xuất sửa (slice riêng P0, chưa thực hiện trong audit này)

1. **Chuẩn hoá tại biên ingest (một helper dùng chung, đúng mẫu guard AUD-01):** áp dụng ở (i) bridge `_build_tick_row_from_stream`, (ii) `_normalize_intraday_trade_rows`, (iii) `recompute_bar_payloads_from_ticks` (điểm vá chính phía bar; `_synthesize_bars_from_db_ticks` vốn đã đi qua guard của `_build_intraday_bar_payloads` nên chỉ cần phòng thủ bổ sung nếu muốn). Guard: `ref = effective_close(DailyPrice mới nhất ≤ ngày tick)`; nếu `ref>=5000 ∧ 0<price<1000 ∧ ref/price>=100` thì `price×1000`. Cache ref theo (symbol,date) trong tiến trình để không N+1.
2. **Regression lock:** test RED với VIC giá 237/ref 239100 cho cả 3 đường ghi; mutation bỏ guard phải đỏ. Chạy trên VPS staging (DB tạm + teardown `DROP ... WITH (FORCE)`) theo quy ước repo.
3. **Sửa dữ liệu (sau khi code chặn xong, có backup bảng trước):** (a) chuẩn hoá tick thang nghìn ×1000 theo đúng điều kiện guard, báo cáo số dòng theo ngày/source — ref lấy theo `effective_close(DailyPrice mới nhất ≤ ngày tick)` như guard trong code, **không** join cùng ngày (DailyPrice 25/12 hiện chỉ có 8 dòng, VIC còn thiếu); (b) **tính lại `dedup_key` cho mọi tick bị sửa giá** (key REST được băm từ tuple gồm giá nên key cũ theo thang nghìn sẽ stale sau ×1000 — chỉ UPDATE giá mà giữ key cũ sẽ phá dedup của ingest tương lai; key `ws:` băm theo entry ID nên không đổi), rồi khử trùng phát sinh theo `dedup`/nội dung như tiền lệ Slice 1; (c) tính lại toàn bộ `IntradayBar` cho các (symbol,date) bị ảnh hưởng (21/12→nay) từ tick đã sửa; (d) chạy lại materialize facts/whale cho các cặp đó; (e) verify truy vấn §2 trả 0 bar lỗi và 0 tick lỗi (kể cả mẫu cổ phiếu <5.000 bằng tỉ lệ với ref thay vì ngưỡng cứng khi ref tồn tại).
4. **Chặn tái phát:** thêm assertion lúc ghi tick/bar (log + metric khi phát hiện lệch ≥100 lần so với ref) và một cổng kiểm định đêm chạy truy vấn §2.

## 6. Kiểm chứng cho slice sửa

- Truy vấn §2.1/§2.2 (join DailyPrice) trả 0 trên staging sau sửa + repair.
- VIC/VHM 1H trên staging liền mạch một thang (header, trục, EMA/BB hợp lý), ảnh chụp đối chứng.
- Test suite liên quan: `test_auction_isolation`, `test_intraday_bar_no_partial_overwrite`, stream runtime tests + test mới cho bridge/recompute.
- Re-audit độc lập 2 ghế trước merge (đúng cổng repo).

## 7. Bước tiếp theo / chủ sở hữu

- Owner slice sửa: coordinator phiên kế (mở slice P0 riêng từ `origin/dev`, gồm cả phần sửa dữ liệu có backup). Ưu tiên: **P0** — dừng mọi sóng backfill intraday mới cho tới khi chặn ingest xong.
- Ghi chú vận hành phụ phát hiện khi đo: ổ đĩa gốc VPS dùng 88% (còn ~14G); một số truy vấn join lớn gặp lỗi hết shared-memory PostgreSQL — theo dõi dung lượng khi chạy repair.
