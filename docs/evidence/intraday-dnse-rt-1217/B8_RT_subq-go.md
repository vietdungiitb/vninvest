# B8 RE-AUDIT ĐỘC LẬP — INTRADAY-DNSE-RT-1217

> Slot auditor: `subq-go` (`opencode/subq-savant-1.4-free#max`) · Ngày 2026-12-17
> Đối tượng code: `2dfd8fb71` (HEAD worktree = `2dfd8fb71`, không tiến thêm; branch `feat/intraday-dnse-rt-1217`).
> Chuỗi commit: `abc918ff3` (test RED) → `3d24db35e` (impl) → `2dfd8fb71` (evidence B7).
> Vai trò: B3 auditor của slice, KHÔNG phải planner/coder. Tự đo lại toàn bộ, không tin `gates.md`.
> Ràng buộc: B4 consensus D1-D6 (`B4_RT_consensus.md`), Directive §4.2, plan `f0722317f`.
> Môi trường: VPS staging `root@14.225.255.47`, image `vninvest-core-api:cutover`, DB tạm riêng, teardown `DROP ... WITH (FORCE)`. Đầu phiên `claim:heartbeat` exit 0.

## 1. Verdict

**NEED_REVISION** — 1 major (N1), 2 minor (N2, N3), 1 reservation (N4/AC7).

Code lõi đúng kỹ thuật: D1-D6 đều đạt khi tôi tự kiểm, 3 fail-before thật sự đỏ trên code cũ, 0 regression mới. Nhưng AC3 ca thứ hai (secret nằm trong message exception) **không được test** và code hiện tại **rò thật** sentinel qua log INFO dòng cuối `_fetch_intraday_frame` — tôi đã chứng minh bằng probe chạy trên VPS, không chỉ suy luận.

## 2. Số liệu tôi tự đo vs `gates.md`

| Hạng mục | `gates.md` (B7) | Tôi tự chạy trên VPS | Khớp? |
|---|---|---|---|
| RED trên code cũ — `market_data.tests.test_vnbroker_intraday_dnse_rt` | 8 tests / 7F, 1 pass | Worktree riêng `origin/dev` = `1d5cfbcd2` + copy nguyên test file từ `2dfd8fb71`: **Ran 8 tests / FAILED (failures=7)** — đúng 7 tên: locked_signature, uses_system_credentials, no_credentials_skip, empty_frame, kill_switch, max_pages, rate_limit; pass: no_secret_in_logs | **KHỚP** |
| GREEN full suite 6 module | 71 tests / 6F + 1E, exit 1 | **Ran 71 tests in 11.787s / FAILED (failures=6, errors=1)** | **KHỚP** |
| GREEN module mới | 8/8 PASS | Không có FAIL/ERROR nào thuộc `test_vnbroker_intraday_dnse_rt` trong full run | **KHỚP** |
| `test_vnbroker_adapter_circuit_fallback` | PASS | Không có FAIL/ERROR thuộc module | **KHỚP** |
| Pre-existing failures | 7 (4 test_tasks + 3 queue_recovery) | Base `origin/dev` `1d5cfbcd2`, 5 module còn lại (63 tests): **Ran 63 / FAILED (failures=6, errors=1)** — **đúng 7 tên y hệt** full run | **KHỚP — 0 failure mới từ slice** |
| D1 grep import `DNSEQuote` | 1 import thật tại `vnbroker_adapter.py:234` | `rg -n DNSEQuote packages/core/backend/src --glob *.py` → import thật duy nhất `:234` trong `_dnse_quote` (còn lại comment/docstring/test patch string) | **KHỚP** |
| AC3 ca 2 (secret trong exception message) | gates không nêu | Probe VPS với sentinel `K-SENTINEL-1217`: **rò 1 dòng log** (xem N1) | **KHÔNG ĐẠT** |

Chi tiết lệnh GREEN: `manage.py test market_data.tests.test_vnbroker_intraday_dnse_rt market_data.tests.test_vnbroker_daily_history_guard market_data.tests.test_vnbroker_realtime_latest market_data.tests.test_vnbroker_adapter_circuit_fallback data_ingest.tests.test_tasks data_ingest.tests.test_queue_recovery_slice_c --noinput` trong container `--rm`, mount `/tmp/wt-b8-rt-1217/packages/core/backend:/app`, `CORE_DATABASE_URL=...b8_rt_1217`, `CORE_DB_CONN_MAX_AGE=0`, `DJANGO_DEBUG=1`.

## 3. Kiểm từng dòng D1-D6 (tự đọc diff `git diff origin/dev...2dfd8fb71 -- packages/core/backend/src`)

| # | Yêu cầu B4 | Code thật tại `2dfd8fb71` | Kết luận |
|---|---|---|---|
| D1 | Factory `_dnse_quote` 1 điểm import; history + realtime cùng dùng; comment SSOT cập nhật | `_dnse_quote` `vnbroker_adapter.py:232-236` (import `:234`); `_fetch_dnse_realtime_frame` gọi `:274`; `fetch_intraday_tape_history` gọi `:1324`; banner SSOT `:1197-1200` + docstring `:1295-1297` đã sửa đúng sự thật mới | **ĐẠT** |
| D2 | `_RateLimitWatcher` cho realtime; triggered → xử lý như rate-limit (record fail + fallback, không retry, không log secret) | `:275-289`: add handler, `try/finally` remove, `if _watcher.triggered: raise DnseRateLimitError('...symbol=... date=...')`; outer catch `:326-329` record False + log type only. Test `test_dnse_realtime_rate_limit_falls_back_no_retry`: call count 1, record False 1 lần, fallback empty | **ĐẠT** |
| D3 | Seam test duy nhất `_dnse_quote`; assert `quote_obj.intraday(order='desc', get_all=False, date=today)` | Test file `test_vnbroker_intraday_dnse_rt.py:67,94,107,125,147,162,174,187` đều patch `market_data.vnbroker_adapter._dnse_quote` (một seam); `:73-79` assert đúng kwargs. Không patch 2 nơi khác nhau trong cùng AC | **ĐẠT** |
| D4 | `today_str = timezone.localdate().isoformat()`; kill-switch default true; test đọc flag | `:273` `today_str = timezone.localdate().isoformat()`; `TIME_ZONE='Asia/Ho_Chi_Minh'` `vninvest_core/settings.py:354`; `:308` `os.getenv('INTRADAY_DNSE_RT_ENABLED','true')`; test kill-switch `:171-182` | **ĐẠT** |
| D5 | Chỉ 3 test signature/credential/skip là fail-before; guard empty-frame/rate-limit ghi nhận đúng | Docstring test `:1-5` + gates.md `:41-47`; tôi tự chạy lại RED: đúng 3 test đó đỏ vì assertion hành vi (không phải ERROR do patch thiếu); 4 guard đỏ vì path cũ khác, được ghi đúng là guard | **ĐẠT** |
| D6 | `MAX_PAGES` default 20; `<1` skip + log + không DNSE call/không circuit; có trong code + test | `:267-271`; test `:184-197`. `get_all=False` nên không pagination loop | **ĐẠT** (edge N2) |

Kiểm thêm theo 3 điều kiện Directive §4.2:
- **Điều kiện 1:** `:276-283` gọi `q.intraday(symbol=symbol_upper, date=today_str, page_size=page_size, get_all=False, order='desc')`; `:285-286` sort `time` tăng dần. `vnbroker/explorer/dnse/quote.py:394` default `'asc'`, `:496` dừng sau trang đầu ⇒ bẫy thật đã được chặn. **ĐẠT.**
- **Điều kiện 2:** frame rỗng ⇒ không vào nhánh record True; không có record False ngoài `except` ⇒ **ĐẠT**; test `:157-169` ghim.
- **Điều kiện 3:** RateLimitError/watcher ⇒ record False 1 lần, không retry, fallback; warning log chỉ `type(exc).__name__` `:327-329`. Riêng log INFO dòng cuối còn in exception — **CHƯA ĐẠT** (N1).

## 4. Findings

### N1 (MAJOR) — AC3 ca 2 không có test và code rò secret qua log INFO; đã chứng minh bằng probe

- Plan AC3 (`PLAN_INTRADAY_DNSE_RT_1217.md` @ `f0722317f` dòng 62) yêu cầu: "Given mock `q.intraday` raise `Exception` với message chứa sentinel secret, Then caplog không chứa sentinel; log chỉ symbol/source/loại lỗi."
- Code: `vnbroker_adapter.py:331` `logger.info('Intraday fetch exhausted all sources for %s: %s', symbol_upper, last_error)` in nguyên exception. Warning ngay trên `:327-329` đã sửa còn type-only, nhưng dòng INFO này thì không.
- Test: `test_vnbroker_intraday_dnse_rt.py` không có ca exception-message-chứa-sentinel (chỉ ca thành công `:120-135`).
- Probe độc lập trên VPS (container `:cutover`, mount code `2dfd8fb71`, mock `q.intraday` raise `RuntimeError('upstream auth error K-SENTINEL-1217')`): kết quả
  `LEAK: Intraday fetch exhausted all sources for VNM: upstream auth error K-SENTINEL-1217`
  ⇒ AC3 ca 2 sẽ ĐỎ nếu được viết; đây không phải suy đoán.
- Sửa tối thiểu: log `type(last_error).__name__` (như warning) hoặc bỏ `last_error` khỏi log; thêm test ca 2 với sentinel đặc trưng.

### N2 (MINOR) — `INTRADAY_DNSE_RT_MAX_PAGES` không phải số ⇒ bị coi là provider failure

- `:267` `int(os.getenv(...))` ném `ValueError` với giá trị rác ⇒ rơi vào `except` `:326-329` ⇒ `_circuit_record_provider('VNM','DNSE',False)`. Theo tinh thần D6 (lỗi cấu hình = skip, không record circuit như thiếu credential), giá trị không hợp lệ nên skip + log thay vì poison circuit. Không có test.

### N3 (MINOR) — AC4 chưa test đúng "raise RateLimitError" theo câu chữ

- AC4 Given nói mock raise `RateLimitError`; test hiện chỉ chạy đường watcher (log 'rate limit' + frame trả về). Hành vi cuối giống nhau (helper raise `DnseRateLimitError`), nhưng ca exception thật (`vnbroker.core.exceptions.RateLimitError` tại `quote.py:467-469`) không được ghim riêng. Thêm 1 test raise trực tiếp là đủ.

### N4 (RESERVATION) — AC7 E2E staging CHƯA CHẠY

- `gates.md:98` đã ghi trung thực `CHƯA CHẠY` (ngoài giờ giao dịch). B8 không thể PASS AC7; phải verify trong phiên giao dịch đầu tiên sau deploy theo plan §8.4 (gọi trực tiếp `_fetch_intraday_frame('VNM')` với candidates `['DNSE']`, không đổi `data_source`).

## 5. Fail-before vs guard (tự đối chiếu, không tin nhãn của coder)

Trên code cũ (`origin/dev` `1d5cfbcd2` + test mới) tôi tự chạy: 8 tests, 7 FAIL. Phân loại theo đúng lý do đỏ:

| Test | Trên code cũ | Có phải fail-before thật? |
|---|---|---|
| `test_dnse_realtime_locked_signature_order_desc` | FAIL — `_dnse_quote` 0 lần gọi / không có order desc | **CÓ** (assertion hành vi) |
| `test_dnse_realtime_uses_system_credentials` | FAIL — `get_system_broker_secrets` 0 lần gọi | **CÓ** |
| `test_dnse_realtime_no_credentials_skip_no_crash` | FAIL — code cũ record circuit `('VNM','DNSE',False)` | **CÓ** |
| `test_dnse_realtime_empty_frame_no_circuit_record` | FAIL — code cũ record circuit | KHÔNG (guard, đúng nhãn) |
| `test_dnse_realtime_kill_switch_disabled_skips_dnse` | FAIL — code cũ record circuit | KHÔNG (guard) |
| `test_dnse_realtime_max_pages_cap_blocks_call` | FAIL — code cũ record circuit | KHÔNG (guard) |
| `test_dnse_realtime_rate_limit_falls_back_no_retry` | FAIL — `0 != 1` (intraday không được gọi trên path cũ) | KHÔNG (guard) |
| `test_dnse_realtime_no_secret_in_logs` | PASS | KHÔNG (guard) |

Đúng 3 fail-before hợp lệ như D5 tuyên bố; không có test guard nào bị báo nhầm là fail-before.

## 6. Pre-existing failures

Toàn bộ 7 failure/error còn lại của full suite tái hiện y hệt trên `origin/dev` (`1d5cfbcd2`, cùng image, cùng lệnh 5 module): 4 `data_ingest.tests.test_tasks.DataIngestBackfillTaskTests.*` + `test_queue_recovery_slice_c` (`WarmChunkingTest.test_explicit_hot_only_false_restores_full_registry` ERROR, `WarmPerSymbolTimeoutTest.test_no_timeout_when_disabled`, `test_slow_symbol_skipped_without_blocking_chunk`). 4 test_tasks trùng tên baseline vci-guard `docs/evidence/ingest-vci-guard-1216/gates.md:87-90`; 3 queue_recovery không nằm trong baseline đó nhưng **pre-existing thật** trên dev. **0 failure mới do slice.**

## 7. Điểm đúng cần giữ

- D1: đúng 1 điểm import `DNSEQuote` (`:234`), history + realtime dùng chung factory, comment SSOT được cập nhật có chủ đích.
- Bẫy `order='asc'` được khóa bằng cả code (`order='desc'`, `get_all=False`, `date=today`) lẫn test side_effect desc/asc + assert sort tăng dần.
- Empty frame không record circuit; exception mới record; RateLimit qua watcher không retry và fallback.
- Thiếu credential ⇒ skip + log sentinel + không circuit + không crash; kill-switch default true; MAX_PAGES default 20.
- VCI/KBS path không đổi (diff chỉ chạm nhánh `if source == 'DNSE'` + helper + log type-only); không secret trong constructor/intraday kwargs.
- `timezone.localdate()` đúng vì `TIME_ZONE='Asia/Ho_Chi_Minh'` (`settings.py:354`).

## 8. Phương pháp

- Đọc trọn: diff source `origin/dev...2dfd8fb71` (chỉ `market_data/vnbroker_adapter.py` + `market_data/tests/test_vnbroker_intraday_dnse_rt.py`), test file 197 dòng, `gates.md`, `B4_RT_consensus.md`, plan `f0722317f`, baseline `ingest-vci-guard-1216/gates.md`, runbook §12.3.
- Chạy trên VPS (tự làm, container một lần, DB tạm riêng): (1) full 6-module suite trên `2dfd8fb71`; (2) RED reproduction trên worktree `origin/dev` `1d5cfbcd2` + test mới; (3) baseline 5-module trên `origin/dev`; (4) probe log-secret bằng `manage.py shell` với mock (không sửa file repo; probe đặt ở `/tmp/b8_probe.py` và đã xoá).
- Teardown bắt buộc đã làm: DROP `b8_rt_1217`, `b8_rt_1217_base` WITH (FORCE); `git worktree remove --force` 2 worktree `/tmp/wt-b8-rt-1217*`; `git worktree prune`; xoá probe; `git worktree list` còn đúng `/opt/vninvest`; 0 container còn lại.
- Không sửa source/test/plan/gates. Không đọc verdict B8 của slot khác trước khi chốt.
