# Verify slice S3 — fallback provider khi circuit mở (2026-11-30)

Branch `feat/realtime-s3-fallback` · Plan `PLAN_REALTIME_S3_20261130.md` · Entry 740/742.

## 1. Điều kiện ship đã probe

- Trước S1: VCI với 1.942 symbol fail `Invalid derivative or bond symbol` ⇒ **không ship**.
- Sau S1: `fetch_price_board_snapshots_batch(filtered_1498, source='VCI')` ⇒ **1497/1498** kết quả, TPB có giá, health `vci/kbs` vẫn `closed`; HTTP `/core/v1/realtime/ticker/TPB/` và `/tickers/?symbols=TPB` trả 200 (`stale=false`, `market_status=open`). ⇒ S3 XÁC MINH, được phép ship.

## 2. Fail-before

`pytest .../test_vnbroker_adapter_circuit_fallback.py::CircuitFallbackTests -q` trên code cũ: **2 failed / 2 passed** — `test_falls_back_to_vci_when_primary_circuit_open` (`'TPB' not in {}`) và `test_dnse_primary_is_overridden_to_vci`.

## 3. Fix (1 file production)

`market_data/vnbroker_adapter.py::fetch_price_board_snapshots_batch`:
- Realtime chỉ VCI/KBS; primary DNSE/SSI → override VCI.
- Candidate tối đa 2 (primary + 1 fallback); `is_circuit_open` gọi đúng 1 lần/provider (side effect `OPEN→HALF_OPEN` tại `vnbroker_provider_health.py:201-204`).
- Provider bị skip do circuit **không** `record_provider_failure` (tránh mở circuit dây chuyền F-1); exception/empty → record 1 lần rồi thử kế; success → `record_provider_success` + trả results; tất cả mở/rỗng → `{}` + log `fallback_exhausted`.
- Giữ nguyên filter `fullmatch` của S1, shape payload, signature.

## 4. Gate

| Lệnh | Kết quả |
|---|---|
| `pytest .../test_vnbroker_adapter_circuit_fallback.py::CircuitFallbackTests -q` | **4 passed** (primary healthy, KBS mở→VCI, cả 2 mở→{}, DNSE override) |
| `pytest .../::HalfOpenTransitionTests -q --nomigrations` (SQLite) | **1 passed** — B8 phát hiện row `provider='VCI'` bị `_normalize()` thành `'vci'`, đã sửa thành `'vci'`; HALF_OPEN thật xanh |
| `pre-push-gate` | **36 PASS / 0 FAIL** |
| `check-multi-agent` | 0 lỗi, 0 trùng migration |
| `py_compile` | exit 0 |

## 5. Sau deploy staging (PR #686)

- Patch `is_circuit_open` để KBS trả `True` (giả circuit mở), gọi `fetch_price_board_snapshots_batch(['TPB'], source='KBS')`: **`S3_PROBE 1 VCI 12050.0 2.29`** — fallback sang VCI, 1 kết quả, nguồn `VCI`, latency 2.29s (giá provider lúc probe là 12050).
- HALF_OPEN đã chạy local bằng SQLite `--nomigrations` (1/1), không cần chờ staging.
- **CHƯA CHẠY**: đo quota budget dài hạn / nhiều lần fallback liên tiếp — chỉ đo 1 attempt thật, không suy ra "ổn định dài hạn". Không báo PASS cho điều chưa đo.
