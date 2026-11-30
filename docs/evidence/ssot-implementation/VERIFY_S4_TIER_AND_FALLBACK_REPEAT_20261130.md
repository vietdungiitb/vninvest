# S4 tier probing + fallback lặp (2026-11-30)

## 1. S4 — queue tier: KHÔNG phải bug selector

Probe DB staging (read-only):

| Tier | datasets | count | sample |
|---|---|---:|---|
| hot_user_demand | 5 | 79 | FPT, HPG, VCB, VCI, VIC |
| warm_liquid_market | 3 | 1863 | HDB, PLX, TPB, VIB, VJC |
| cold_full_market | 1 (daily_prices) | **0** | [] |
| recovery_backlog | 5 | **0** | [] |

`GlobalSymbolRegistry(is_active=True)` = 1942, phân bổ `hot=79, warm=1863, cold=0`; `GlobalSymbolCoverage` có đủ 1942 dòng cho cả 5 dataset. ⇒ `cold=no_symbols` là **đúng semantics** (không có mã cold & coverage đã đầy), không phải lỗi code.

Nguyên nhân log `skipping dispatch ... queue=realtime_prefetch depth=138 > max=20` là **backpressure** (worker chậm/tồn đọng), guard chạy đúng thiết kế. Không đổi code trong slice này; nếu muốn tăng throughput là ticket ops riêng (tăng consumer/depth hoặc dọn backlog), cần Owner chốt.

## 2. Fallback lặp 3 lần (S3)

Giả KBS circuit mở, gọi adapter batch 3 symbol:

| Lần | kết quả | latency |
|---|---:|---:|
| 1 | 3 | 2.59s |
| 2 | 3 | 0.51s |
| 3 | 3 | 0.51s |

Provider health sau: `vci closed/0`, `kbs closed/0` — không mở circuit dây chuyền. Đây là **short-run**, không phải long-run quota test.

## 3. CHƯA CHẠY

- So sánh giá TPB trước/sau 5 phút **trong giờ giao dịch** (probe ngoài giờ).
- Long-run quota (hàng chục fallback/giờ) — không suy ra từ 3 lần.
- Không đổi code/runtime trong slice doc này.