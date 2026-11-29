# Báo cáo Giám sát Độc lập — S5 (`feat/m05-market-cvd`) Đối chiếu Ground-Truth Staging

- **Ngày giám sát:** 2026-11-28 · **Vai trò:** Giám sát & Phản biện kỹ thuật (read-only trên worktree `m05-market-cvd`, KHÔNG sửa code của agent khác)
- **Đối tượng giám sát:** Worktree `D:/Mujoco Projects/wt/m05-market-cvd`, branch `feat/m05-market-cvd` (snapshot code production tại `5f04afcf5`, HEAD mới nhất `f7bbf8acc` thêm 2 commit test trên `test_session_facts_api.py`, base `a468cc2c2`)
- **Tài liệu đối chiếu:** `PLAN_MARKET_DATA_INTEGRITY_1127.md` REV.3 (§S5), `CONSENSUS_1127.md` (Q5/Q9/G-1), `S5_REAUDIT_R2.md`, và dữ liệu staging DB `14.225.255.47`

---

## 1. Tóm tắt Đánh giá

Nhánh `feat/m05-market-cvd` (`5f04afcf5`) đã triển khai đúng lõi kiến trúc của S5 theo kế hoạch (`SessionFactsBucket` 8 field additive, migration `0008` nối sau `0007`, tách đường `market_tick_aggregate` dùng `IntradayTick` vs `whale_aggregate`, giữ `metric=whale` mặc định theo Q9, cache key `v5`/`v3` chứa `metric`, retention `365` ngày, và đã đóng các lỗi F1..F5/N1..N5 từ 2 vòng re-audit trước).

Tuy nhiên, khi **đối chiếu trực tiếp với dữ liệu thật trên VPS Staging DB** (`5.405.992` ticks), có **4 vấn đề thực địa (`SR-01..SR-04`)** cần kiểm soát chặt trước/ngay sau khi S5 merge và mở khóa S4:

| ID | Mức | Vị trí trên `feat/m05-market-cvd` | Tóm tắt vấn đề | Hướng xử lý |
|---|---|---|---|---|
| **SR-01** | **P0/P1 thực địa** | `market_serving/session_facts_engine.py:407-408`, `market_serving/views.py:546-551,688-690` | `coverage_ratio` hardcode `1.0 if total else 0.0` và `cvd_source = 'full_tick'` mọi lúc có tick, trong khi staging thật VHM chỉ phủ **5,5–63,2%** và VIC **25,6%** `DailyPrice.volume` ⇒ gắn nhãn `verified` + `100%` sai sự thật (vi phạm Rule 15) | Khuyến nghị sửa thành `tick_shares / DailyPrice.volume` ngay ở **Slice C1** hậu S5 (hoặc fix trong S5 nếu Coordinator chốt) |
| **SR-02** | **P1** | `market_serving/session_facts_engine.py:352-357` vs `signal_intelligence/order_flow_engine.py:86-90` | `_load_intraday_tick_values` lọc `timestamp__gte=datetime.combine(session_date, time.min)` (naive datetime) trong khi `USE_TZ=True`, `TIME_ZONE='Asia/Ho_Chi_Minh'` (`settings.py:354-356`) | Bọc `django.utils.timezone.make_aware(...)` ở **Slice C1** (cũng kiểm tra đồng bộ cùng `_load_session_rows` / `session_date`) |
| **SR-03** | **P2** | `market_serving/views.py:548-554,689-693` | Top-level history & single-session lấy `buckets[0].get('coverage_ratio')`, `cvd_source`, `trade_count` (chỉ đại diện bucket đầu tiên/ngày cũ nhất) thay vì tổng/trung bình cả khoảng | Fix ở **Slice C1**: `trade_count = sum(...)`, `coverage_ratio = avg(tick_days)` (chốt tại `PLAN_CVD_PHASE2` REV.2), `cvd_source` tổng hợp toàn khoảng |
| **SR-04** | **P2** | Staging DB `market_data_intraday_tick` (`55.401` rows `price < 1000`) | 1,02% tick đang có `price < 1.000` (`min = 3,30`). Cần phân biệt cổ phiếu penny thật (`price ~3.300` bị chia 1000 vs mã giá thật 3.300?) trước khi S4/S5 nhân `price * volume` | Probe đọc bảng giá penny theo mã trước khi mở khóa S4 backfill; thêm guard chuẩn hóa ở **Slice C1** |

---

## 2. Chi tiết Bằng chứng Giám sát (Verified `file:line` trên `feat/m05-market-cvd @ 5f04afcf5`)

### 2.1. Các hạng mục S5 đã đạt đúng cam kết
1. **Schema additive & Migration an toàn (`market_serving/models.py:136-144`):** 8 field (`market_buy_value`, `market_sell_value`, `auction_value`, `trade_count`, `whale_buy_value`, `whale_sell_value`, `cvd_source`, `coverage_ratio`) đều có default an toàn (`0`, `'whale_fallback_only'`, `0.0`). Migration `0008_sessionfactsbucket_auction_value_and_more.py` đặt đúng sau `0007`.
2. **Cách ly đường cũ & Q5/Q9 (`market_serving/views.py:606-612`, `signal_intelligence/order_flow_engine.py:145-155`):** `?metric=whale` giữ mặc định để không phá caller cũ; `?metric=market` opt-in. `compute_cvd_buckets_df` vẫn nguyên vẹn cho caller `OrderFlowEvent`.
3. **Cache key có `metric` (`market_serving/views.py:424-427,648-651`):** `core:cvd_series:v5:...:{self._metric}:...` (history) và `core:cvd_series:v3:...:{self._metric}:...` (single-session).
4. **Retention 365 ngày (`service_ops/domain_configs/signals.py:36,60-61`):** nâng `90 → 365` và ép `validate()` `>= 365`.
5. **Recompute theo từng window (`market_serving/session_facts_engine.py:258-262,361-385`):** `_build_bucket_rows` tính `_aggregate_market_from_rows(tick_rows, bucket_minutes)` cho đủ 6 window (`5m, 15m, 30m, 1h, 4h, 1D`), không còn kẹt ở 15m.

### 2.2. Bốn phát hiện thực địa cần giám sát (`SR-01..SR-04`)

#### `SR-01` — `coverage_ratio` và `cvd_source` đang báo `1.0 / full_tick / verified` giả khi tick bị thiếu 40–95%
- **Bằng chứng code (`feat/m05-market-cvd`):**
  - `packages/core/backend/src/market_serving/session_facts_engine.py:399-409`:
    ```python
    total = total_buy + total_sell + total_auction
    return {
        ...
        'cvd_source': 'full_tick',
        'coverage_ratio': 1.0 if total else 0.0,
        ...
    }
    ```
  - `packages/core/backend/src/market_serving/views.py:546`: `'data_quality': 'verified' if self._metric == 'market' else 'derived_from_whale_alerts'` (và `:688`).
- **Bằng chứng staging thật (`14.225.255.47`):**
  - `VHM` ngày `2026-10-21`: `IntradayTick` chỉ có `767.700` CP / `DailyPrice.volume = 13.847.400` CP → **coverage thực tế = `5,5%`**.
  - `VHM` ngày `2026-11-27`: `651.700 / 3.123.700` → **`20,9%`**.
  - `VIC` ngày `2026-11-27`: `300.300 / 1.171.600` → **`25,6%`**.
- **Tác động:** Nếu chỉ có 5,5% khối lượng khớp lệnh trong ngày, hệ thống vẫn gắn `cvd_source='full_tick'`, `coverage_ratio=1.0`, `data_quality='verified'`. Người dùng cuối và AI Advisory sẽ tin nhầm đây là CVD 100% toàn thị trường, vi phạm nguyên tắc minh bạch dữ liệu (Rule 15).
- **Ghi chú biên phạm vi:** Đây là lỗ hổng thiết kế kế thừa từ yêu cầu ban đầu (chỉ kiểm tra `total > 0`), không phải lỗi tác giả S5 bỏ sót AC. Xử lý bằng **Slice C1** ngay sau khi S5+S4 hoàn tất (hoặc bổ sung ở S6 reconciliation).

#### `SR-02` — Naive `datetime.combine` trong `_load_intraday_tick_values`
- **Bằng chứng code:** `packages/core/backend/src/market_serving/session_facts_engine.py:352-357`:
  ```python
  start = datetime.combine(session_date, time.min)
  end = start + timedelta(days=1)
  return list(IntradayTick.objects.filter(symbol=symbol.upper(), timestamp__gte=start, timestamp__lt=end)...)
  ```
  Trong khi `packages/core/backend/src/vninvest_core/settings.py:354-356` bật `TIME_ZONE = 'Asia/Ho_Chi_Minh'`, `USE_TZ = True`, và `signal_intelligence/order_flow_engine.py:86-87` đã dùng `django_timezone.make_aware(datetime.combine(session_date, time.min))`.
- **Tác động:** Tạo `RuntimeWarning: DateTimeField IntradayTick.timestamp received a naive datetime` khi chạy và phụ thuộc timezone mặc định của Django thread.

#### `SR-03` — Top-level `trade_count`, `coverage_ratio`, `cvd_source` lấy từ phần tử đầu tiên `buckets[0]`
- **Bằng chứng code:** `packages/core/backend/src/market_serving/views.py:547-554` (history) và `:689-693` (single-session):
  - History: `buckets[0]` là **bucket cũ nhất** trong khoảng 1M–1Y! Nếu 29 ngày trước bị `0.0 / whale_fallback_only` còn 5 ngày gần đây có tick đầy đủ (hoặc ngược lại), top-level sẽ báo sai toàn bộ dải.
  - Single-session (`:693`): `'trade_count': bucket_rows[0].get('trade_count')` chỉ là số lệnh của nến 09:00 thay vì tổng số lệnh cả phiên.

#### `SR-04` — 55.401 rows `IntradayTick` có `price < 1000` (đã probe tách biệt penny/CW vs lỗi đơn vị)
- **Bằng chứng staging thật:** Trong 5.405.992 rows (`source='vnbroker_intraday'`), có `55.401` rows (`1,02%`) có `price < 1000` (`min = 3,30`). Kết quả query đối chiếu `DailyPrice.close` ngày `2026-11-28`:
  - **`55.386` rows (`99,97%`)** khớp với `DailyPrice.close` — là cổ phiếu penny (`ATA` 300–500, `PVR` 900) và chứng quyền (`CHPG*`, `CFPT*`, `CMBB*`, `CMSN*` 10–840).
  - **`15` rows / `5` mã** có `tick.price < 1.000` trong khi `DailyPrice.close >= 5.000`.
- **Tác động & kết luận:** Nếu nhân mù `1000×` cho `price < 1000` sẽ phá hỏng `55.386` tick hợp lệ. Guard ở **Slice C1** phải đối chiếu theo tỷ lệ với unadjusted `DailyPrice.close` (`close >= 5000` và `close / price >= 100`), không dùng ngưỡng cứng `< 1000`.

*(Ghi chú bổ sung trên `feat/m05-market-cvd`: `session_facts_engine.py:54` vẫn còn hằng `_WHALE_THRESHOLD_VND = 200_000_000` trong khi `:388` hardcode `500_000_000`; và `:507` gọi thừa `_aggregate_market_from_rows(tick_rows, 15)` trùng với `:468`, tuy không query DB lần 2 — đã ghi vào checklist trước merge bên dưới.)*

---

## 3. Điều kiện Nghiệm thu Giám sát (Coordinator Checklist)

### Trước khi merge `feat/m05-market-cvd` (S5)
1. [ ] Kiểm tra S5 đã đóng N1..N5 + F1..F5 và đạt verdict `AGREE` từ re-audit vòng 3 (`S5_REAUDIT_R3`).
2. [ ] Kiểm tra `feat/m05-market-cvd` đã rebase lên `origin/dev` mới nhất (đã gồm S1/S2/S3 và `012fa38f0`) và chạy lại **full pytest + `makemigrations --check --dry-run` + `check-multi-agent` + `pre-push-gate`** *sau rebase* (L-003).
3. [ ] Đảm bảo `_WHALE_THRESHOLD_VND` đồng bộ `500_000_000` (từ S2), không còn hardcode `200_000_000` lẫn `500_000_000`.
4. [ ] Số Entry ledger khi merge S5 phải kiểm tra lại đầu `docs/CODE_CHANGE_AUDIT_LEDGER.md` sau rebase (hiện `origin/dev` đang ở **Entry 683**).

### Trước khi mở khóa S4 (Backfill staging) và triển khai Phase 2 (`C1..C4`)
1. [x] Chạy query read-only kiểm tra `55.401` rows `price < 1000` trên staging (`2026-11-28`: xác nhận `55.386` penny/CW khớp `DailyPrice.close`, chỉ `15` rows/`5` mã lỗi đơn vị → chốt tỷ lệ guard `close >= 5000 & close/price >= 100` ở C1).
2. [ ] Thực hiện đúng trình tự Q2 đã ký trong `CONSENSUS_1127.md`: Snapshot 4 bảng → `--dry-run` → canary `VIC/FPT/VNM` → kiểm tra `coverage_ratio` của canary tăng từ ~20–25% lên ≥95% so với `DailyPrice.volume` → mới mở rộng VN30/toàn sàn.
3. [ ] Triển khai **Slice C1** (sửa `SR-01..SR-03` về coverage thật so với `DailyPrice.volume`) trước hoặc gộp vào gating S6 trước khi bật `enableCVD` mặc định cho người dùng cuối.
