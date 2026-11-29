# Kế hoạch slice A: thêm `raw_close`, chuẩn bị xoá cột `DailyPrice.close` (2026-11-29)

**Lessons áp dụng: [L-001, L-002, L-007, L-V01, L-V02, L-V04]** · Tiếp nối Entry 690 (3 vòng audit cũ đã cạn) · Branch `feat/drop-close-inventory`.

## 1. Inventory có lệnh tái hiện

```
pwsh -File /tmp/scan_close.ps1 -Root <repo> -OutFile docs/evidence/ssot-implementation/CLOSE_USAGE_INVENTORY_20261129.txt
regex = values\('close'|values_list\([^)]*'close'|\.close\b|['"]close['"]
```

**Tổng 322 hits / ~60 file.** Phân loại bằng grep trên artifact:

| Nhóm | Số hit | Xử lý khi drop |
|---|---:|---|
| `market_data/pricing.py` (`rebase_base_close:61`, `effective_close:79`, `effective_ohlc:94`, field constants) | 6 | Đổi sang `raw_close`; vẫn là điểm fallback duy nhất |
| Payload alias `'close':` / `"close":` | 80 | **Giữ nguyên key** (FE contract), giá trị lấy từ `adj_close` |
| `IntradayBar`/`Quote`/`bar.close` (model khác) | 6 | Không đụng |
| Writer/ops/runtime: `data_ingest/tasks.py:3704`, `cafef/rebase.py:77`, `anchor_a_relabel.py:51`, `backfill_adj_close_legacy.py:44,47`, `models.py:115` (`__str__`), **`market_data/admin.py:53` (`list_display`), `market_data/serializers.py:23` (`fields`), `seed_qa_user_dataset.py:161` (`.values("symbol","close")`)** | ~13 | Phải đổi sang `raw_close` / bỏ field |
| Test fixtures | ~220 | Cập nhật khi chạy suite |

**Khẳng định chính xác**: PR #625 đã đưa mọi *đường giá hiển thị* sang `adj_close`/`effective_close`, nhưng **vẫn còn runtime đọc `close`** ở `admin.py:53`, `models.py:115`, `serializers.py:23`, `seed_qa_user_dataset.py:161` và các writer/ops nêu trên. Đây là lý do không drop ngay (lặp lại objection Entry 689/690 nếu bỏ sót).

## 2. Blocker dữ liệu trước khi drop — đo thật, không suy

Sau backfill (Entry 703) vẫn còn **64.251 dòng / 53 mã** `vnbroker_legacy` có `adj_close=NULL` (bị loại do provider lệch >0,5%). Đây là **quyết định basis**, không phải chắc chắn mất giá: `raw_close` (từ `CafefDailyPrice.close_raw`) có thể làm fallback. Đo trên staging 2026-11-29:

```
sample 2000 dòng thuộc 53 mã đó → có CafeF close_raw cùng symbol+ngày: 297 dòng; thiếu 1703 dòng (~85%)
```

⇒ raw fallback chỉ phủ ~15% cohort. Phần còn lại cần Owner chọn: fetch provider basis khác hay chấp nhận không hiển thị. **Không tự quyết trong slice A.**

## 3. Trình tự đề xuất (không làm big-bang)

- **A — raw_close (slice NÀY)**: `makemigrations` thêm `DailyPrice.raw_close` (nullable). Writer (`data_ingest/tasks.py`, `cafef/rebase.py`, ops commands) ghi raw vào `raw_close`; `admin.py:53`, `models.py:115`, `serializers.py:23`, `seed_qa_user_dataset.py:161` đổi sang field/phái sinh mới; `pricing.rebase_base_close`/`effective_ohlc` suy factor từ `raw_close`; FE `chartAdapter.js:54` dùng `p.raw_close` khi có. **Giữ nguyên cột `close` để rollback.**
- **B — backfill raw (slice sau)**: từ `CafefDailyPrice.close_raw` (~2,3M dòng phủ), phần thiếu để NULL theo Owner; verify không đổi giá hiển thị.
- **C — 64.251 dòng còn lại (slice sau)**: **cần Owner chốt** — (i) fetch provider với basis riêng cho 53 mã, hay (ii) chấp nhận không hiển thị. Đây là điều kiện để mở slice D, **không chặn slice A**.
- **D — drop (slice sau)**: chỉ sau A+B+C xong; backup bảng + `makemigrations RemoveField` + deploy riêng.

## 4. AC (cho slice hiện tại: A + inventory, KHÔNG drop)

- AC1: model có `raw_close` nullable; `makemigrations --check` sạch; migration do lệnh sinh (không tự đặt số).
- AC2: writer không còn ghi `close`; `admin.py:53`, `models.py:115`, `serializers.py:23`, `seed_qa_user_dataset.py:161` không còn đọc `close`. **Lệnh tái tạo value-preserving của riêng slice A**: `python -m pytest packages/core/backend/src/market_data/tests/test_raw_close_contract.py -q` — test `test_effective_close_value_preserved_with_raw_close` so `effective_close(row)` trước/khi có `raw_close` (assert cùng số), và `test_admin_serializer_seed_no_longer_read_close` quét 4 file trên; FE: `cd packages/web && npx vitest run src/adapters/__tests__/chartAdapter.adjusted.component.test.ts`. Không dùng kết quả Entry 703 làm bằng chứng cho slice này.
- AC3: FE `chartAdapter.js` lấy base factor từ `raw_close`/`adj_factor`, không dùng `p.close` làm nguồn giá.
- AC4: chạy lại lệnh inventory ở §1 — `pricing.py` chỉ đọc `raw_close`/`adj_close`; payload key `close` vẫn giữ; số hit runtime giảm đúng nhóm đã đổi.
- AC5: TDD fail-before; gate; B8 audit.
- **Non-goal**: KHÔNG drop cột `close`, KHÔNG backfill raw, KHÔNG quyết 64.251 dòng trong slice này. Chỉ mở slice B/C/D sau khi A xong.

## 5. SCOPE / LIMIT / rollback

~12 file BE + 1 FE + migration (do `makemigrations` sinh) + test. Rollback: migration reverse (`raw_close` nullable, không mất dữ liệu; cột `close` vẫn còn). LIMIT 3 vòng audit; STOP nếu test value-preserving đỏ hoặc inventory sau đổi vẫn còn runtime đọc `close` ngoài backup/ops được miễn. Mục C chỉ là điều kiện mở slice D, **không** chặn slice A.
