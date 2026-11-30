# Probe trong giờ giao dịch — lan truyen gia TPB (2026-11-30)

Thoi diem: VPS `14:42 ICT` den `14:54 ICT`, Monday (phien chieu). Lenh: `manage.py shell < /tmp/market_hours_probe.py` (xem bien seed trong evidence).

| Thoi diem | Snapshot DB | HTTP `/core/v1/realtime/ticker/TPB/` | Provider truc tiep |
|---|---|---|---|
| T0 truoc | 12250 / stale=false | 12250 / false | 12200 (VCI & KBS) |
| T0 sau `materialize_symbol_snapshot_from_vnbroker(['TPB'])` (`updated=1`) | **12200** / false | **12200** / false | 12200 |
| T0 + 4 phut (khong goi thu cong) | 12200 / false | 12200 / false | 12200 |

Ket luan: khi gia provider doi (12250 -> 12200), luong `materializer -> SymbolSnapshot -> HTTP` truyen gia that trong cung mot lan ap; FE doc `StockDetailHeader.js:43` doc tu snapshot. **Khong khang dinh worker tu cap nhat trong 4 phut** vi gia provider van 12200 trong khoang do — khong co su thay doi de quan sat.

`fetched_at` van `02:17:16Z` (materializer khong ghi field, bulk upsert khong cap nhat) ⇒ dung ket luan cua review: khong dung `fetched_at` lam tin hieu freshness; dung `stale`/`source` + so sanh `price`.

## CHUA CHAY / gioi han
- Khong quan sat duoc mot lan worker tu doi price vi provider dung gia 4 phut.
- Long-run quota fallback van CHUA CHAY (chi 3 lan short-run tai Entry 745).
- Khong doi code/runtime trong slice doc nay.