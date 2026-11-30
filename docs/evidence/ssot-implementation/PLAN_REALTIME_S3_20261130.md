# Slice S3 — fallback provider khi circuit mở (2026-11-30)

**Lessons áp dụng: [L-V01, L-V02, L-V04, L-001, L-002, L-007]** · Branch `feat/realtime-s3-fallback` · Entry 740/741/742.

## 1. Điều kiện đã thỏa (probe thật)

- VCI với đúng 1.942 mã chưa lọc ⇒ fail `Invalid derivative or bond symbol`, 0 kết quả (không ship fallback lúc đó).
- Sau S1: adapter `fetch_price_board_snapshots_batch(filtered_1498, source='VCI')` ⇒ **1497/1498** kết quả, TPB có giá, `vci/kbs` circuit vẫn `closed` ⇒ S3 **đã XÁC MINH**, được phép ship.

## 2. Scope (CHỈ 1 file production)

`market_data/vnbroker_adapter.py::fetch_price_board_snapshots_batch`:
- Realtime price-board **chỉ dùng `VCI`/`KBS`** (roster hẹp, không DNSE/SSI). Nếu `_resolve_realtime_source` trả `DNSE`/`SSI` ⇒ override về `VCI` và log cảnh báo (AC2 thi hành được bằng code, không chỉ lời nói).
- Xây **candidate list tối đa 2**: primary (sau override) + **1** provider khác trong `VCI/KBS`; lọc `_provider_available`; mỗi provider gọi `is_circuit_open` **đúng 1 lần** (hàm có side effect `OPEN→HALF_OPEN` tại `vnbroker_provider_health.py:201-204`).
- Thử lần lượt: provider circuit mở → **bỏ qua, KHÔNG gọi `record_provider_failure`** (không đẩy `consecutive_failures` tại `:163-172`); exception/empty → `record_provider_failure` 1 lần rồi thử provider kế; có kết quả → `record_provider_success` + trả results.
- **Runtime cap**: tối đa **2 attempt**, mỗi attempt `max_concurrency=8` như hiện tại; total attempts >2 ⇒ halt, `{}`, log `fallback_exhausted`. Không retry cùng provider, không gọi `record_provider_failure` cho provider đã thất bại trong cùng lệnh thêm lần nữa (tránh mở circuit dây chuyền F-1).
- Giữ nguyên filter symbol `fullmatch` của S1; không đổi signature/return shape.

## 3. AC

- **AC1**: `pytest .../test_vnbroker_adapter_circuit_fallback.py -q` (file mới) — fail-before: code cũ `return {}` khi primary circuit mở. Sau fix:
  - KBS mở + VCI healthy ⇒ VCI được gọi, KBS không gọi lại, `record_provider_success('VCI')`, results có TPB; **provider bị skip không bị `record_provider_failure`** (assert call count).
  - **Control dương tính**: primary closed ⇒ vẫn dùng primary, không fallback (chống regression).
  - **HALF_OPEN thật**: tạo `VnbrokerProviderHealth` row trong test DB với `circuit_state=OPEN` + `circuit_opened_at` cũ hơn cooldown ⇒ gọi hàm thật (không mock `is_circuit_open`) ⇒ assert row chuyển `HALF_OPEN` và provider được thử.
  - Cả 2 circuit mở ⇒ `{}`, tổng attempt ≤2, không lỗi, không mark failure cho provider skip.
- **AC2**: provider availability — DNSE/SSI bị loại khỏi candidate realtime; test với `_resolve_realtime_source` trả `DNSE` ⇒ vẫn gọi VCI/KBS, không gọi DNSE; SSI thiếu key không vào candidate.
- **AC3**: `git diff --stat` chỉ file adapter + test + docs; **không đụng FE**, không migration/flag, không sửa `vnbroker_provider_health.py`.
- **AC4**: gate `check-multi-agent`, `pre-push-gate`, BE unit, staging probe (KBS mở giả ⇒ fallback VCI trả TPB trong ≤2 attempt, latency/log đo được) + verify integrity không đổi. Không đoán quota budget — ghi số attempt thật từ log.

## 4. LIMIT / STOP

LIMIT 3 vòng audit. STOP nếu test cũ phản đối hoặc probe staging fallback trả rỗng — ghi `CHƯA XÁC MINH`, revert, không báo PASS.
