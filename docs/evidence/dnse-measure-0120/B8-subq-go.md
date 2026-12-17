# B8 RE-AUDIT VÒNG 3 (ghế 2) — DNSE-MEASURE-0120 (S0)

- Slot: `opencode-go/subq-savant-1.4-free#max` (highest reasoning variant khả dụng = `max`).
- Gốc audit: `e2dd8ef58` · worktree `D:\Mujoco Projects\wt\dnse-measure-0120` · branch `feat/dnse-measure-0120` (`origin/feat/dnse-measure-0120 = e2dd8ef58`, worktree sạch).
- Vòng trước: đã đọc `B8-muse.md` (83d08f9b2) và `B8-subq.md` (3cc05ad0d) để đối chiếu objection. **Chưa đọc verdict r3 của slot kia** trước khi chốt (slot kia commit `2b0b1d560` trong lúc tôi đang audit; tôi không mở file đó).
- Đầu phiên: `npm run claim:heartbeat -- --slice DNSE-MEASURE-0120` exit 0; claim CAS `in-progress` (heartbeat 2026-12-17T13:50:03Z).
- Phạm vi: chỉ đọc + tự chạy lại trên VPS + viết verdict này; không sửa source/test/plan/gates.
- Ngày: 2026-12-17 (~20:50-21:30 ICT).

## Verdict: AGREE (0 blocker, 0 major, 4 minor không chặn)

Cổng B8 "0 blocker + 0 major" **ĐẠT**: cả 2 major của r2 đã đóng, tôi tự kiểm lại bằng RED/GREEN thật trên VPS chứ không tin `gates.md`.

## 1. Bảng đóng/mở (r2 → r3)

| Nguồn | # | Severity | Finding r2 | Trạng thái r3 | Bằng chứng r3 |
|---|---|---|---|---|---|
| muse | 1 | MAJOR | Benchmark double-count khi mixed completion | **ĐÓNG** | `merged: set[int]` theo `id(future)`; test mới đỏ trên code cũ (`3 != 2`), xanh trên code mới — §2 |
| subq | MAJOR-1 | MAJOR | AC3(e) integration test false-green | **ĐÓNG** | seam thật `vnbroker_adapter._load_quote_class`; tôi đỏ-hoá được test bằng cách tắt override ở bản copy — §3 |
| muse | 2 | minor | RED dạng yếu (missing-symbol) | CHẤP NHẬN | Đã đóng băng ở B3/B4 (plan cho phép ImportError); test mixed mới là assertion-level |
| muse | 3 | minor | gates.md ghi số test cũ 4/5/7 | **ĐÓNG** | Ghi chú hiệu chỉnh 5/5/10; tôi đếm lại `def test_`: circuit 5, realtime 5, daily 10 |
| muse | 4 | minor | queue-full test không assert + race | **ĐÓNG** | `assertEqual(qsize,1)` + `add_calls==[]`; worker bị chặn bằng `_worker_started=True` nên deterministic |
| muse | 5 | minor | nhãn batch lấy từ payload đầu tiên | ĐÓNG MỘT PHẦN | Code dùng `unique_sources` + mixed → invalid; **chưa có test** cho ca mixed (M-2) |
| muse | 6 | minor | docstring `record_provider_call` hứa quá | **ĐÓNG** | "best-effort ... put_nowait (có thể drop khi queue đầy)" |
| subq | MINOR-1 | minor | waiver pre-push thiếu bằng chứng | ĐÓNG MỘT PHẦN | gates.md có mục waiver, trung thực ghi **CHƯA ĐO** artifact log đầy đủ |
| subq | MINOR-2 | minor | mojibake | **ĐÓNG** ở `provider_metrics.py` + `PROBE_REPORT.md` | Scan U+FFFD toàn diff = 0; còn hỏng ký tự điều khiển mới ở gates.md (M-1) |
| subq | MINOR-3 | minor | leg chưa wired, import thừa | **ĐÓNG** | `dnse_intraday_leg` trong report (:400); import `_load_quote_class` đã bỏ |
| subq | MINOR-4 | minor | R5/n5 isolation | **ĐÓNG** | setUp reset `_last_warn/_queue/_worker_started` ở cả 2 class; thread nền cũ còn sống (M-3) |
| subq | MINOR-5 | minor | thiếu bảng AC/baseline; sleep thật | ĐÓNG MỘT PHẦN | Bảng AC có; baseline theo test name vẫn thiếu; tolerance control vẫn ±0.1 (M-4) |
| subq | MINOR-6 | minor | plan chưa cập nhật auditors | **ĐÓNG** | `PLAN_DNSE_MEASURE_0120.md:155` = muse/subq các slot B3/B8 |

## 2. MAJOR-1 (muse) — kiểm lại độc lập

### 2.1. Logic merged set (`vnbroker_benchmark.py:176-221`)
- `merged.add(id(future))` là dòng đầu tiên trong body `as_completed` (:179) → mọi future được yield đều được đánh dấu TRƯỚC khi xử lý.
- Timeout-handler (:197-221) `continue` nếu `id(future) in merged` → mỗi future đúng 1 lần: hoặc xử lý ở as_completed, hoặc ở handler (done → kết quả thật, not-done → timeout sample).
- `id(future)` an toàn: list `futures` giữ reference suốt vòng run nên id không thể tái sử dụng; `merged` được tạo mới mỗi run (:176) nên không rò giữa các run.
- Invariant `len(request_latencies) == runs * concurrency` giữ trong mọi nhánh: mỗi future đóng góp đúng 1 latency (kể cả nhánh exception ghi 0.001 và timeout ghi timeout budget).

### 2.2. Race còn lại?
- Future xong giữa lúc `as_completed` raise timeout và lúc handler kiểm `future.done()`: `done()` = True → được tính bằng kết quả thật. Không double count.
- Future xong SAU `done()` = False: bị tính timeout sample (censored lower bound) và counter của nó không merge — đây là race benign vốn có của mọi timeout accounting, invariant vẫn giữ; không phải lỗi.
- Không còn nhánh nào có thể merge 2 lần hoặc bỏ sót 1 future.

### 2.3. RED thật + GREEN (tự chạy VPS)
- RED: code cũ `b97eb4264` + test mới (tôi copy đúng file test hiện tại vào bản code cũ) → `AssertionError: 3 != 2` tại `test_vnbroker_benchmark.py:120`, `Ran 1 test in 3.010s — FAILED (failures=1)`, EXIT 1. Khớp proof của coder (`3 != 2` @b97eb4264).
- GREEN: 43/43 OK trên `e2dd8ef58` (§4).

## 3. MAJOR-2 (subq) — kiểm lại độc lập

- **Seam thật**: `fetch_price_board_snapshots_batch` gọi `_load_quote_class(provider)` tại `vnbroker_adapter.py:810`; `_load_quote_class` là hàm module-level 1 tham số `(source)` (:497) → `_load(source)` trong test khớp signature.
- **staticmethod đúng cách gọi**: adapter gọi class-level `quote_class.fetch_multiple(symbols=..., interval=...)` (:815-822); `_Quote.fetch_multiple(**kwargs)` là `@staticmethod` (7f3c2d7a9) → mirror đúng. Ở c896f6de0 nó là instance method nên đỏ `TypeError missing 'self'` — gates.md ghi trung thực lỗi test này.
- **Đường đi thật, không vacuous**: `_resolve_realtime_source('DNSE')` trả `DNSE` (DNSE ∈ `_SUPPORTED_PROVIDER_SOURCES` :35, `_provider_available` patch True) → batch đi qua override DNSE→VCI tại :776-782 → candidates VCI/KBS. Test assert `'VNM' in out` và `source == 'VCI'`: nếu seam không được gọi thì `out = {}` → đỏ.
- **Đỏ-hoá thật**: tôi tắt override (`if primary not in ...` → `if False:`) trên bản COPY trên VPS → test đỏ đúng tại `vnbroker_adapter.py:810` với `AssertionError: DNSE quote class must not be called`, EXIT 1. Vậy assertion thực sự chứng minh DNSE không được dùng cho price-board.

## 4. Tự chạy lại trên VPS (không tin gates.md)

Container một-lần, image `vninvest-core-api:cutover` (`6f2672b90cf5`), network `vninvest-staging_vninvest_network`, DB tạm riêng (`b8r3_green`/`b8r3_red`/`b8r3_ac3e` + DB test Django), workdir = bản backend tại `e2dd8ef58`:

```
docker run --rm --network vninvest-staging_vninvest_network -v /tmp/wt-b8r3/backend:/app \
  -e CORE_DATABASE_URL=postgresql://vninvest:<PW>@vninvest-core-db:5432/b8r3_green -e DJANGO_DEBUG=1 \
  --entrypoint python vninvest-core-api:cutover manage.py test \
  market_data.tests.test_provider_metrics market_data.tests.test_vnbroker_benchmark \
  market_data.tests.test_vnbroker_adapter_circuit_fallback market_data.tests.test_vnbroker_realtime_latest \
  market_data.tests.test_vnbroker_daily_history_guard --noinput
→ Ran 43 tests in 7.235s — OK, EXIT 0
```

| Hạng mục | gates.md (coder) | Tôi tự đo | Kết luận |
|---|---|---|---|
| GREEN 5 modules | 43 tests OK, 7.200s, EXIT 0 | **43 tests OK, 7.235s, EXIT 0** | KHỚP |
| RED mixed-completion | `3 != 2`, EXIT 1 | **`3 != 2` tại test:120, FAILED, EXIT 1** | KHỚP |
| AC3(e) đỏ-hoá | (chỉ ghi lỗi staticmethod) | **override tắt → AssertionError tại adapter:810, EXIT 1** | XÁC NHẬN test có khả năng đỏ |
| Số test từng module | đã hiệu chỉnh 5/5/10 | đếm `def test_`: 16+7+5+5+10 = 43 | KHỚP |
| Teardown | DROP WITH (FORCE), NO_CONTAINERS | DROP 6 DB WITH (FORCE); `NO_DB_RESIDUE`, `NO_CONTAINERS`, `NO_TMP_DIRS` | KHỚP |
| EOL | normalize-eol 0 | `git ls-files --eol` 7 file đổi: `i/lf w/lf` | KHỚP |
| Claim | in-progress | origin/vnsc-claims `in-progress`, heartbeat mới; mọi file đổi nằm trong `files` claim | KHỚP |

## 5. Findings mới (minor, không chặn)

### M-1 MINOR — gates.md mục B8-fix bị hỏng ký tự điều khiển
- `gates.md` mục B8-fix chứa VT ×2, BS ×2 và nhiều TAB do escape `\v`, `\b`, `\t` không được thoát khi ghi: "nbroker_benchmark.py", "8mix_red", "97eb4264", "nvest-core-api:cutover", "est_mixed_completion...", "eat/dnse-measure-0120". Cùng lớp lỗi với MINOR-2 (mojibake) nhưng ở file khác. Chỉ ảnh hưởng đọc evidence; sửa khi B9.

### M-2 MINOR — label_valid mixed-batch chưa có test
- `vnbroker_benchmark.py:242-252` đã sửa đúng hướng (mixed → `label_valid=False`, `provider_effective` = source khác requested đầu tiên) nhưng không có test cho ca một batch trộn source. Edge còn lại: worker trả payload không source không được phản ánh vào `unique_sources` (batch VCI + unknown vẫn valid). Ghi nợ test ở B9.

### M-3 MINOR — consumer thread cũ không bị kill khi setUp đổi queue
- `_consume` (:70-78) đọc `_queue` mỗi vòng; setUp thay `_queue` + `_worker_started=False` nên thread cũ vẫn sống, thường kẹt vĩnh viễn trên queue cũ (không drain queue mới). Rò thread daemon theo từng test là chấp nhận được; race lý thuyết chỉ còn nếu thread đang đúng giữa 2 vòng lặp lúc setUp swap. Không ảnh hưởng kết quả test đã chạy.

### M-4 MINOR — AC5 baseline theo test name vẫn thiếu; control case tolerance ±0.1
- Plan AC5 (:98) đòi bảng `| test name | RED commit sha | exit code |`; gates.md vẫn nhóm theo class. Control case sleep thật [0.1..0.5] với delta ±0.1 (plan ghi ±0.05) — tolerance rộng hơn plan nên ít flaky hơn nhưng lệch spec; đã pass 3 lần độc lập trên VPS.

## 6. Không regression
- 43/43 gồm 21 test guard cũ (circuit_fallback 5, realtime_latest 5, daily_history_guard 10) + benchmark cũ 1 → xanh cùng batch trên VPS.
- `vnbroker_adapter.py` không đổi trong vòng này; thay đổi source chỉ ở `vnbroker_benchmark.py` + docstring `provider_metrics.py`.

## 7. Kết luận
- Code/runtime: đạt. Cả 2 major r2 đóng bằng bằng chứng tái lập độc lập (RED đỏ thật, GREEN 43/43, AC3(e) đỏ-hoá được).
- 4 minor còn lại là tài liệu/test-gap, đóng ở B9 hoặc ghi nợ có lý do.
- **AGREE** với reservation M-1..M-4 (0 blocker, 0 major). Không chặn merge.