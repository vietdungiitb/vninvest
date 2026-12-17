# B8 RE-AUDIT VÒNG 2 — INTRADAY-DNSE-RT-1217

> Slot auditor: `subq-go` (`opencode/subq-savant-1.4-free#max`) · Ngày 2026-12-17
> Gốc audit mới: `a7dcdeabb` (HEAD worktree = `a7dcdeabb`, đã push `origin/feat/intraday-dnse-rt-1217`, không tiến thêm).
> Chuỗi fix: `0c3db9914` (test RED) → `eaa2ff10f` (impl) → `a7dcdeabb` (evidence).
> Đã đọc verdict vòng 1 cả 2 slot: của tôi `B8_RT_subq-go.md` @ `2c1b7a72f`, slot kia `B8_RT_muse.md` @ `d303887ca`.
> Tự đo lại toàn bộ trên VPS `root@14.225.255.47`, image `vninvest-core-api:cutover`, DB tạm riêng, teardown `DROP ... WITH (FORCE)`. `claim:heartbeat` đầu phiên exit 0.

## 1. Verdict

**AGREE + reservation** — **0 blocker + 0 major**. N1 (major vòng 1), N2, N3 và M3 của slot kia đã ĐÓNG bằng code/test đã kiểm độc lập. Reservation còn lại: AC7 E2E staging (nợ post-deploy, không thể PASS trong phiên) + 2 ghi chú nhỏ về hình thức test.

## 2. Bảng đóng/mở từng item vòng 1

| Item | Nội dung vòng 1 | Trạng thái vòng 2 | Vị trí code/test | Bằng chứng tôi tự kiểm |
|---|---|---|---|---|
| **N1** (major, của tôi) | AC3 ca 2 không test; log INFO in nguyên `last_error` → rò sentinel | **ĐÓNG** | `vnbroker_adapter.py:336` log `type(last_error).__name__`; warning `:334` type-only; test mới `test_vnbroker_intraday_dnse_rt.py` `test_dnse_realtime_exception_message_no_secret_leak` | Probe độc lập trên VPS (mount `a7dcdeabb`, mock `q.intraday` raise `RuntimeError('upstream auth error K-SENTINEL-1217')`): `PROBE lines_with_sentinel=0`; log adapter chỉ `['Intraday fetch failed for VNM via DNSE: RuntimeError', 'Intraday fetch exhausted all sources for VNM: RuntimeError']`. Trước fix tôi đã đo `lines_with_sentinel=1` (B8 vòng 1) — RED của coder đáng tin. |
| **N2** (minor, của tôi) / **M1** (muse) | `MAX_PAGES` không phải số → `ValueError` → record circuit False | **ĐÓNG** | `:267-272` try/except `(TypeError, ValueError)` → warn `:271` + return empty (skip), không gọi DNSE, không record | Test `test_dnse_realtime_max_pages_invalid_no_circuit` PASS trong suite tôi chạy; đọc code xác nhận parse lỗi thoát TRƯỚC `_dnse_quote` |
| **N3** (minor, của tôi) | AC4 chưa có ca raise `RateLimitError` trực tiếp | **ĐÓNG** | test `test_dnse_realtime_direct_rate_limit_error_no_retry` | Assert `quote_obj.intraday.call_count == 1`, `_circuit_record_provider('VNM','DNSE',False)` đúng 1 lần, frame empty, source None, không sentinel trong log. PASS trong suite |
| **M3** (muse) | gates khẳng định "legacy fallback" PASS nhưng không có test | **ĐÓNG** | test `test_dnse_realtime_legacy_fallback_credentials` | Patch secrets None + legacy `('K-LEGACY','S-LEGACY')` → `_dnse_quote` nhận đúng cặp legacy. PASS |
| **N4** (reservation, của tôi) / **M7** (muse) | AC7 E2E staging `CHƯA CHẠY` | **CÒN MỞ (post-deploy)** | `gates.md:98` trung thực | Không có cửa sổ in-market trong phiên; B8 không PASS AC7. Bắt buộc verify trong phiên đầu tiên sau deploy (plan §8.4, candidates `['DNSE']`, không đổi `data_source`) |
| M2 (muse) | watcher trên logger `vnbroker` dùng chung → rủi ro kích chéo giữa thread | Không đổi (minor, ngoài slice) | `:279-293` | Chấp nhận như muse; để S3/observability |
| M6 (muse) | log type-only áp cho cả VCI/KBS → mất chi tiết lỗi khi debug | Không đổi (minor) | `:334` | Chấp nhận: cần cho no-secret; ghi nhận |

## 3. Số liệu tôi tự đo vs `gates.md` (B8-fix)

| Hạng mục | `gates.md` | Tôi tự chạy trên VPS `a7dcdeabb` | Khớp? |
|---|---|---|---|
| Full 6-module suite | 75 tests / 6F+1E, exit 1 | **Ran 75 tests in 12.031s / FAILED (failures=6, errors=1)** — đúng 7 tên pre-existing (4 `DataIngestBackfillTaskTests` + 3 `test_queue_recovery_slice_c`), 0 failure từ module mới | **KHỚP** |
| Module mới (12 test) | PASS toàn bộ | Không có FAIL/ERROR nào thuộc `test_vnbroker_intraday_dnse_rt` | **KHỚP** |
| 4 test B8-fix trên code cũ `2dfd8fb71` + test mới | `Ran 4 / FAILED (failures=3)`, M3 pass | **Ran 4 tests / FAILED (failures=3)** — đúng 3 tên N1/N2/N3, M3 pass | **KHỚP** |
| N1 sentinel probe | chứng minh bằng RED log coder | **0 dòng chứa sentinel** trên code mới (vòng 1 cùng probe: 1 dòng) | **KHỚP** |
| D1 grep import `DNSEQuote` | 1 import | `rg "from vnbroker.explorer.dnse.quote import DNSEQuote"` = đúng 1 tại `vnbroker_adapter.py:234` | **KHỚP** |

Baseline pre-existing giữ nguyên: 4 `DataIngestBackfillTaskTests` trùng tên baseline vci-guard (`docs/evidence/ingest-vci-guard-1216/gates.md:87-90`) + 3 `queue_recovery_slice_c` đã chứng minh pre-existing trên `origin/dev` ở B8 vòng 1 (và muse cũng độc lập xác nhận). **0 regression mới.**

## 4. Findings mới

Không có blocker/major mới. Ghi chú nhỏ:

- **n1 (shape of test, minor):** `test_dnse_realtime_direct_rate_limit_error_no_retry` định nghĩa `class RateLimitError(Exception)` cục bộ thay vì dùng canonical `vnbroker.core.exceptions.RateLimitError`. Hành vi code không phân nhánh theo class (mọi exception đi generic except) nên test vẫn có giá trị; nếu muốn đúng câu chữ AC4 thì import class canonical. Không chặn.
- **n2 (positive control, minor):** `test_dnse_realtime_exception_message_no_secret_leak` tự nó không assert `_dnse_quote` đã được gọi, nên nếu nhánh DNSE bị skip vì lý do khác thì test vẫn xanh. Positive control hiện nằm ở `test_dnse_realtime_uses_system_credentials` (đúng như plan AC3 đã ghi). Chấp nhận được.
- **n3 (ngoài slice, ghi nhận):** `vnbroker_adapter.py:973` (đường daily history, pre-existing, KHÔNG thuộc diff slice) vẫn log `Last error: %s` nguyên exception. Nếu sau này muốn áp quy tắc no-secret toàn adapter thì cần slice riêng; B8 này không tính vì ngoài scope.

## 5. Điểm đúng cần giữ

- D1: đúng 1 điểm import `DNSEQuote` (`:234`), factory dùng chung history + realtime; comment SSOT `:1198-1200`, `:1296-1297` đúng sự thật mới.
- Bẫy `order='asc'` khóa bằng code (`:276-283` order desc/get_all=False/date today) + test side_effect desc/asc + sort asc.
- Empty frame không record; exception record đúng 1 lần; RateLimit/watcher swallow + fallback + không retry; không log secret ở mọi đường (đã probe).
- Thiếu credential → skip + log + không circuit + không crash; kill-switch default true; `MAX_PAGES` default 20 và invalid → skip an toàn.
- VCI/KBS path không đổi; chỉ log type-only là điểm chạm chung (chấp nhận, M6).

## 6. Phương pháp

- Đọc: diff `2dfd8fb71..a7dcdeabb` (source + test + gates), test file hiện tại, `gates.md` B8-fix, 2 verdict vòng 1, plan `f0722317f`, `B4_RT_consensus.md`.
- Chạy VPS độc lập (container một lần, DB tạm riêng): (1) full 6-module suite trên `a7dcdeabb`; (2) 4 test B8-fix trên worktree `2dfd8fb71` + test mới; (3) probe log-sentinel bằng `manage.py shell` (không sửa file repo; probe ở `/tmp` và đã xoá).
- Teardown bắt buộc: DROP `b8r2_cur`, `b8r2_pre` WITH (FORCE); `git worktree remove --force` 2 worktree; prune; `git worktree list` còn đúng `/opt/vninvest`; 0 container còn lại.
- Không sửa source/test/plan/gates. Không đọc verdict B8 r2 của slot khác trước khi chốt.
