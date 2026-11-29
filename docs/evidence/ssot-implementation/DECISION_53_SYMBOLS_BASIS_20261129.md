# Quyết định chuyên môn độc lập — basis cho 53 mã `adj_close=NULL` (2026-11-29)

**Vai trò**: chuyên gia công nghệ được Owner thuê để audit/phản biện độc lập, thay mặt Owner chốt quyết định cho đội code.
**Phạm vi**: step 3 — mở slice C/D của kế hoạch xoá `DailyPrice.close` (`PLAN_DROP_CLOSE_INVENTORY_20261129.md:34-39`).
**Verdict**: **CHỌN Option 2** (không hiển thị, fail-closed có nhãn). **Option 1 BỊ BÁC.** Kèm 5 điều kiện bắt buộc ở §D.

## 0. Tóm tắt 5 phát hiện nghiêm trọng nhất

1. **Option 1 tự mâu thuẫn với dữ liệu đã đo.** 53 mã bị loại chính vì verifier thấy provider lệch > 0,5% (`LEGACY_ADJUSTED_ORACLE_20261129.md:28-30`; `PLAN_ADJ_CLOSE_BACKFILL_20261129.md:30`). Gọi lại **cùng provider** rồi ghi vào `adj_close` không phán xét được bên nào đúng (SMA 2010-10-19: DB `5995.23` vs VCI `5595.35`, lệch 7,15%) — đó là đoán, vi phạm Nguyên tắc 6.
2. **Option 1 tái tạo đúng violation đang có.** 854 mã đã gán `adj_close=close`, `adj_factor=1`, `adj_basis='vnbroker_legacy_relabel'` (`BACKFILL_IMPLEMENTATION_EVIDENCE_20261129.md:86-89`). Cho 53 mã lấy giá provider (basis khác, factor ≠ 1) — nếu chỉ fetch ngày lệch thì cùng 1 mã có 2 basis ⇒ đúng `mixed_basis_symbol` (hiện **109** ca, `:50,90`).
3. **"Không hiển thị" CHƯA được implement.** `pricing.py:79` vẫn `return _dec(_field(row, 'close'))`; `chartAdapter.js:48` vẫn `Number(p.adj_close ?? p.close)`. FE sẽ render `close` như thể `adj_close` — ngược lại hoàn toàn với ý đồ Option 2.
4. **Chốt 53 mã CHƯA ĐỦ để mở slice D.** Còn blocker raw price cho trần/sàn + hệ số sự kiện (`AUDIT_DROP_CLOSE_20261128.md:9-13`) và fallback contract (§C-3).
5. **Tỷ lệ lợi ích quá thấp**: 64.251 / 4.608.523 dòng = **1,4%**; 53 / 907 mã legacy = **5,8%**. Không đáng mở thêm luồng provider + oracle + rate-limit + deploy window.

## A. Bản đồ kiến trúc (đã đọc trực tiếp, không suy)

| File | Line | Trách nhiệm | Ghi chú |
|---|---:|---|---|
| `packages/core/backend/src/market_data/pricing.py` | 1-13, 55-62, 65-79, 82-113 | `effective_close`/`effective_ohlc`/`rebase_base_close` | `close` là **fallback duy nhất** (`:11,79`); `unmapped_cafef` → `None` (`:74-75`) |
| `packages/web/src/adapters/chartAdapter.js` | 42-68 | map payload → bar cho widget | Comment `:44-45` nói "không còn nhánh raw close", code `:48,54` vẫn đọc `p.close` |
| `.../market_data/admin.py` | 53 | `list_display` | đọc `close` |
| `.../market_data/models.py` | 115 | `__str__` | đọc `close` |
| `.../market_data/serializers.py` | 23 | `fields` | đọc `close` |
| `.../user_workspace/management/commands/seed_qa_user_dataset.py` | 161 | `.values("symbol","close")` | đọc `close` |
| `.../market_data/stock_mgmt_native_views.py` | 4558-4590 (theo evidence) | `/bars/` trả `adjusted` + `note` | contract trung thực đã có |
| `docs/evidence/ssot-implementation/*_20261129.md` | — | bằng chứng deploy/backfill/oracle/inventory | đã đọc toàn bộ 5 file liên quan |

## B. Luồng dữ liệu đã trace (trường hợp 1 mã trong 53)

1. Dòng `vnbroker_legacy`, `adj_close IS NULL`, `close` có giá → `pricing.py:76-79`: `adj_close` None ⇒ trả `close` (fallback im lặng).
2. BE `/bars/` đóng gói `close` + thiếu `adj_close` → FE `chartAdapter.js:48`: `?? p.close` lấy giá, `:53-56` suy factor từ `p.close`, `:62-65` scale O/H/L.
3. Widget nhận nến **không có nhãn "chưa điều chỉnh"** → người dùng thấy giá bình thường. ⇒ Option 2 hiện **không xảy ra**; phải sửa luồng này.

## C. CONTRADICTIONS (plan/doc vs code)

| # | Plan/doc | Thực tế | Tác động |
|---|---|---|---|
| C-1 | `chartAdapter.js:44-45` + `PLAN_DROP_CLOSE_INVENTORY:45`: "KHÔNG dùng `p.close` làm nguồn giá" | `:48` `p.adj_close ?? p.close`, `:54` `base = Number(p.close)` | 53 mã vẫn hiển thị giá cũ; AC3 chưa đạt |
| C-2 | `PLAN_DROP_CLOSE_INVENTORY:32`: "raw fallback chỉ phủ ~15%" | `LEGACY_ADJUSTED_ORACLE:41-44`: sample 2000 → có raw 297, thiếu 1703 | Đúng; nhưng plan không nói rõ 85% còn lại trả gì ⇒ để NULL + nhãn (quyết định này bổ sung) |
| C-3 | Handoff `:17`: "`close` hiện là fallback duy nhất trong `pricing.py`" | `pricing.py:79` xác nhận; `:61` `rebase_base_close` cũng ưu tiên `close` | Drop cột mà không đổi helper ⇒ `_field` trả None ⇒ mất giá âm thầm |
| C-4 | `CLOSE_NULL_CONTRACT:66-68`: Owner chốt `close` "KHÔNG dùng nữa… chỉ tồn tại tạm để rollback" | 4 runtime read vẫn còn (`admin.py:53`, `models.py:115`, `serializers.py:23`, `seed_qa_user_dataset.py:161`) | Đã nằm trong plan slice A (`:19,44`); **không phải blocker mới**, nhưng phải xong trước slice D |

## D. Findings & quyết định

**QĐ-01 (chốt) — Chọn Option 2, bác Option 1.** Mức: P0. Evidence: `LEGACY_ADJUSTED_ORACLE:28-30,38-46`; `PLAN_ADJ_CLOSE_BACKFILL:30`; `BACKFILL_IMPLEMENTATION_EVIDENCE:86-90`.
- Lý do: Option 1 không có oracle thứ ba để phán xét độ lệch 7,15%; fetch cùng provider = chọn phía không có bằng chứng. Provider còn trả 400 cho 2025/2026 (`AUDIT_DIVIDEND_PRICE_HANDLING_20261126.md:160`). Option 2 khớp contract trung thực đã có (`pricing.py:7-8,74-75`; `/bars/` `adjusted`+`note`).
- **Không** dùng `raw_close` CafeF làm fallback cho 53 mã (phủ 15% — `LEGACY_ADJUSTED_ORACLE:43`); để NULL là hành vi đúng, không phải thiếu sót.

**QĐ-02 (điều kiện) — Sửa fallback trong slice A/C trước khi drop.** Mức: P0. Evidence: `pricing.py:61,79`; `chartAdapter.js:48,54`.
- `effective_close`/`effective_ohlc`: khi thiếu cả `adj_close` lẫn `raw_close` → trả `None` + consumer fail-closed (bỏ dòng, KHÔNG ép 0/kế thừa giá cũ).
- `chartAdapter.js`: bỏ `?? p.close` cho nhánh daily; thiếu `adj_close` → bỏ nến + nhãn `missing_adjusted` (đúng `CLOSE_NULL_CONTRACT:49`); factor lấy từ `adj_factor`/`raw_close`, không suy từ `p.close`.
- **Test bắt buộc**: `test_effective_close_value_preserved_with_raw_close` (so giá trước/sau) + test FE assert nến bị bỏ khi payload thiếu `adj_close`.

**QĐ-03 (điều kiện) — Không fetch đại trà; mở ops ticket theo dõi 53 mã.** Mức: P1.
- Chỉ re-backfill khi có **giải thích bằng chứng** cho độ lệch (ví dụ corporate action chưa ghi nhận giải thích SMA 2010-10-19) VÀ áp cho **toàn bộ lịch sử mã**, không từng ngày — nếu không sẽ tái tạo `mixed_basis_symbol`. Re-backfill phải có `adj_basis` mới + verify full-scan.

**QĐ-04 (phạm vi) — Slice A/B triển khai ngay, không chờ 53 mã.** Mức: P0. Evidence: `PLAN_DROP_CLOSE_INVENTORY:38,48,52`.
- A: `raw_close` nullable, đổi 4 runtime read + writer, giữ `close`. B: backfill raw từ CafeF, phần thiếu để NULL. C: quyết định này. D: chỉ sau A+B+C + QĐ-02.

**QĐ-05 (cảnh báo) — Chốt 53 mã là điều kiện CẦN, chưa phải ĐỦ cho slice D.** Mức: P1. Evidence: `AUDIT_DROP_CLOSE_20261128.md:9-13` (raw cho trần/sàn `vnbroker_materializer.py:97,104`, hệ số `corporate_actions/adjustment.py:23-27,176,233`).
- Phải chứng minh các consumer raw đó có nguồn (`raw_close`) hoặc được định nghĩa lại theo adjusted price có phản chứng thị trường. Không drop cột khi còn 2,3M dòng không có raw (`CLOSE_NULL_CONTRACT:31`).

## E. Quality gates audit

| Gate | Trạng thái |
|---|---|
| Đọc/tồn tại evidence 5 file + handoff + code 6 file | ✅ Đã xác minh (nằm trên branch `docs/handoff-ssot-20261129` / worktree `price-rebase-s2`, KHÔNG có trong working tree `feat/broker-config-r1` hiện tại) |
| Ledger Entry 700/701/702/703/704/705 trên `origin/dev` | ✅ Xác nhận tồn tại |
| `npm run lint` / `npm run build` / `npx tsc --noEmit` | **CHƯA CHẠY** (audit doc-only, không đổi code) |
| `npm run test` / `test:components` / BE pytest | **CHƯA CHẠY** (dùng kết quả Entry 700/703 làm bằng chứng, không tự nhận) |
| Deploy staging re-verify / integrity full-scan | **CHƯA CHẠY** lại bởi auditor (dùng evidence Entry 703) |

## F. Câu hỏi cần làm rõ (không chặn quyết định)

1. Với 53 mã, sản phẩm muốn hiển thị nhãn "Không có dữ liệu giá điều chỉnh" hay ẩn hẳn mã khỏi screener/NAV? (Khuyến nghị: ẩn khỏi NAV, hiển thị nhãn trên chart.)
2. `raw_close` có được backfill từ `CafefDailyPrice.close_raw` cho ~2,3M dòng còn lại không, hay chấp nhận NULL cho trần/sàn? (Cần Owner chốt trước slice D — QĐ-05.)

## G. Đánh giá tổng thể

- **Implementable?** Có — Option 2 là lựa chọn duy nhất không tạo thêm rủi ro basis. Slice A/B có thể chạy ngay.
- **Blocker?** Slice D bị chặn bởi QĐ-02 + QĐ-05, **không** bị chặn bởi câu hỏi 53 mã nữa (đã chốt).
- **Ưu tiên sửa**: QĐ-02 (P0) → QĐ-04 (P0) → QĐ-05 (P1) → QĐ-03 (P1, ops ticket).
- **Không làm**: không fetch provider basis riêng; không dùng `close` làm fallback sau drop; không drop big-bang; không tự sửa migration `0016` của agent khác.

## Next steps / owner

| Việc | Owner | Điều kiện |
|---|---|---|
| Triển khai slice A (raw_close + 4 runtime read + FE fallback) | đội code | ngay, không chờ 53 mã |
| Viết test value-preserving + FE missing-adj_close | đội code | fail-before trước khi sửa |
| Mở ops ticket theo dõi 53 mã | coordinator | định kỳ retry provider, có bằng chứng mới mới re-backfill |
| Chốt câu hỏi F1/F2 | Owner | trước slice D |
| Slice D (drop `close`) | đội code | sau A+B+C + QĐ-02 + QĐ-05 + backup/rollback |
