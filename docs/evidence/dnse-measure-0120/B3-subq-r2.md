# B3 AUDIT VERDICT (vòng 2) — DNSE-MEASURE-0120 (subq)

- Auditor slot: `opencode/subq-savant-1.4-free#max` (model identity do hệ thống báo trong phiên: `opencode/subq-savant-1.4-free`).
- Rule độc lập provider/slot (Owner 2026-12-16): planner vòng này `opencode-go/subq-savant-1.4-free#max` — cùng family nhưng khác provider/slot so với auditor này; độc lập tính theo model+provider slot, KHÔNG theo family. Coordinator `opencode-go/muse-ember-1.1-free`; coder dự kiến `opencode-go/iceman-contributor-free` (highest-variant: none-available); auditor còn lại `opencode/muse-ember-1.1-free#max`.
- Đối tượng: `docs/PLAN_DNSE_MEASURE_0120.md` @ `f59ea648e` (HEAD worktree lúc audit; diff `e819febb5..f59ea648e` chỉ docs: plan + 2 verdict vòng 1).
- Claim `DNSE-MEASURE-0120`: in-progress; `npm run claim:heartbeat -- --slice DNSE-MEASURE-0120` exit 0 đầu phiên.
- Ngày: 2026-12-17. Chế độ: chỉ đọc + viết verdict; không chạy test (chưa có code mới).
- Đã đọc 2 verdict vòng 1 (`B3-subq-go.md` 7c745b806 của tôi, `B3-muse.md` 4eb37b883 của slot kia); KHÔNG đọc verdict r2 của slot kia trước khi chốt.

## Verdict: AGREE (kèm reservation)

0 blocker · 0 major · 0 objection vòng 1 còn mở · 6 minor mới (n1-n6, coder đóng ở B6, xác nhận ở B8).

Toàn bộ 13 objection vòng 1 của tôi (O1-O4 major + O5-O13 minor) đã được rev2 đóng bằng AC/cơ chế cụ thể, đúng hướng, không đổi scope S0. Các reservation còn lại là chi tiết test-determinism/isolation, không cần sửa plan thêm.

## Bảng đóng/mở (13 objection vòng 1 của tôi)

| # | Vòng 1 | Trạng thái r2 | Bằng chứng trong rev2 (tự mở đối chiếu) |
|---|---|---|---|
| O1 | Control case không fail-before; timeout không sinh latency | ĐÓNG | AC3(a): control `concurrency=5, runs=1`, `[0.1..0.5]` → `len==5, p50≈0.3, p95≈0.5`; RED trên code cũ. AC3(b): timeout → ĐÚNG 2 sample = 1.0, `timeout_errors=2`; bất biến `len == runs*concurrency`. §7.3.1-3. Đối chiếu code cũ: `vnbroker_benchmark.py:144` append 1 run-latency/run; `:151-157` p50/p95 từ `run_latencies`; nhánh timeout `:135-140` chỉ tăng counter, không có latency sample. |
| O2 | Benchmark nhãn DNSE nhưng đo VCI/KBS | ĐÓNG | AC3(d): leg DNSE lấy `(frame, source)` thật từ `_fetch_intraday_frame`, `label_valid=(source=='DNSE')`, None → `CHUA_CHAY/no_source_available`. AC3(e): `provider_requested='DNSE'` → `provider_effective='VCI'`, `label_valid=False`, loại khỏi kết luận + integration test patch `_load_quote_class` phải rỗng DNSE. §7.3.4. Đối chiếu code: override `vnbroker_adapter.py:741-754`; allowlist/fallback `:36-37`; `_fetch_intraday_frame` trả source `:325-327`; `_load_quote_class` tồn tại `:481`, dùng `:777`. |
| O3 | AC6 key/LLEN sai với Redis thật | ĐÓNG | AC1 + AC6: key đóng băng `metrics:provider:...:{window}`, physical = `core:1:` + key; verify `--scan "core:1:metrics:provider:*"`, `GET`, `TTL >0 & ≤3600`, CẤM `LLEN`. §7.1 ghi chú + §8.4 + §9.1 đã giải. Đối chiếu: `settings.py:504-511` `KEY_PREFIX='core'`; `requirements.txt` Django>=5.2,<6.0 (key version mặc định 1). |
| O4 | Thiếu test wiring tại entrypoint | ĐÓNG | AC1b: daily success (provider từ source thực), daily rate-limit vẫn raise `VnbrokerRateLimitError`, intraday frame success/empty, tape đếm ĐÚNG 1 lần; test list §8.1. Đối chiếu: raise `vnbroker_adapter.py:961-966`; tape gọi leaf `:1181`. |
| O5 | Redis treo/log flood không được che | ĐÓNG (design) | §7.1: queue bounded + 1 daemon consumer (hot path chỉ `put_nowait`), throttle 1 warning/60s, shortcut comment; AC7 test hot-path/kill-switch/queue-full. Reservation test-isolation → n5. |
| O6 | AC1 key format mâu thuẫn §7.1 | ĐÓNG | Key format đóng băng kèm window ở AC1 + §7.1. |
| O7 | Double count entrypoint lồng nhau | ĐÓNG | §7.2 leaf-only: `fetch_intraday_tape` không wire riêng; AC1b `test_wiring_intraday_tape_no_double_count`. |
| O8 | TTL fixed-window + add/incr không atomic | ĐÓNG | Docstring §7.1 + ghi chú TTL semantics; AC1 assert `add` trả False không reset TTL. |
| O9 | Enum không đóng | ĐÓNG | `PROVIDERS/DOMAINS/OUTCOMES` + normalize về `other` (§7.1); AC1 test enum. |
| O10 | 7 vs 8 entrypoint | ĐÓNG | Nhất quán 7 + danh sách entrypoint ngoài coverage §7.2. |
| O11 | Probe thiếu allowlist/scan secret | ĐÓNG | §7.4 scrub allowlist + lệnh scan `git diff --cached | grep -Ei ...` phải rỗng. |
| O12 | SCOPE lẫn deny-list | ĐÓNG | §4 tách SCOPE coder vs SCOPE coordinator. |
| O13 | Thiếu AC TTL/overhead | ĐÓNG | AC6 assert TTL; AC7 đo overhead + kill-switch. |

Ghi chú tổng hợp: các major vòng 1 của slot muse cũng được rev2 trỏ đúng chỗ (O1→AC3, O2→AC1/AC6, O3→§8.1, O4→AC7, O5→AC4, O6→§8.3).

## Kiểm 7 điểm trọng tâm (tự mở file:line)

1. **Control `concurrency=5, runs=1` thật sự đỏ trên code cũ**: CÓ. Code cũ `run_latencies` 1 phần tử/run (`vnbroker_benchmark.py:144`, runs=1 ⇒ 1 phần tử ≈ max ≈ 0.5 khi worker sleep song song) → p50 = 0.5 ≠ 0.3; và `request_latency_samples` không tồn tại ở code cũ ⇒ RED. Độ ổn định ±0.05 → n2.
2. **Nhãn DNSE lấy từ source thật**: ĐÚNG. AC3(d)(e) + §7.3.4 dùng giá trị trả về thật của `_fetch_intraday_frame`/`_load_quote_class`; row invalid bị loại. Còn 1 chỗ lọt recommendation → n3.
3. **Timeout sinh latency sample**: ĐÚNG. AC3(b) + §7.3.2; code cũ `:135-140` không sample nên đây là thay đổi thật. Convention sample → n6.
4. **Key metrics/verify**: ĐÚNG. `core:1:metrics:provider:*` khớp KEY_PREFIX 'core' + version 1; `GET`/`TTL`, cấm `LLEN`; patch target duy nhất `market_data.provider_metrics.cache` (AC1 + §7.1).
5. **Wiring test tại entrypoint thật**: ĐÚNG, thực chất 3 entrypoint (daily, intraday frame, tape). Assert rate-limit vẫn raise (`:961-966`) và tape không double-count (`:1181`).
6. **Async queue bounded**: ĐÚNG thiết kế. Caller không I/O Redis; Redis treo chỉ treo consumer; queue đầy drop; AC7 kiểm bằng fake cache block 0.5s (<0.2s cho 100 call), kill-switch, queue-full.
7. **Patch target duy nhất**: ĐÚNG `market_data.provider_metrics.cache`.

## Findings mới do revision tạo ra (minor, không chặn)

- **n1 [minor] AC3(b) bất biến có race ở ranh giới timeout.** `as_completed` có thể raise `FuturesTimeoutError` khi còn future đã done nhưng chưa được yield; nhánh `if not future.done(): append timeout` sẽ bỏ qua future đó (không merge result, không sample) ⇒ `len(request_latencies) < runs*concurrency`. Đề xuất: nhánh timeout xử lý MỌI future — done → merge result + append latency thật; not done → append `timeout_seconds`.
- **n2 [minor] AC3(a) tolerance ±0.05 dựa trên sleep thật.** Nếu mock worker sleep [0.1..0.5] để có RED đúng cơ chế đã mô tả thì trên VPS tải cao p50/p95 có thể lệch >0.05 (flaky). Đề xuất: ghi rõ mock worker là sleep hay inject latency, và nới tolerance/log lý do đo.
- **n3 [minor] Row `label_valid=False` vẫn lọt vào `build_runtime_recommendation`** (`vnbroker_benchmark.py:191-243`): row DNSE-mang-số-VCI vẫn được xếp hạng và có thể thành `primary_provider`. §7.3.4 nói "mọi kết luận provider trong report" nhưng không nêu recommendation. Đề xuất: lọc row invalid trước khi build recommendation (hoặc assert recommendation không chứa DNSE khi mọi row DNSE invalid).
- **n4 [minor] AC1b/AC3(e) chưa pin source.** `_resolve_daily_history_source`/`_resolve_realtime_source` đọc runtime config (`vnbroker_adapter.py:448-478`, `:431-445`); assertion cụ thể 'VCI' có thể trượt nếu config khác. Đề xuất: test truyền `source='VCI'`/`source='DNSE'` tường minh hoặc patch config.
- **n5 [minor] Test isolation cho state module-level.** `_last_warn` (throttle AC2) phải reset trong setup test; fake cache bị block của AC7 phải release trước teardown, vì consumer thread là singleton — nếu còn block thì `flush_pending()` của các test sau timeout.
- **n6 [minor] Convention sample timeout cần ghi rõ.** Sample ghi `float(timeout_seconds)` trong khi thời gian chờ thật của `as_completed` là `max(timeout_seconds,1)+2` (`vnbroker_benchmark.py:125`). Ghi chú đây là censored lower bound trong docstring/report để người đọc p95 không hiểu nhầm.
- **n7 [nit]** §0 row O1 trích "muse O1+O2" trong khi muse O2 (key format) đã nằm ở row O3 → nên sửa thành muse O1. §5 `auditors: CHỜ COORDINATOR CHỐT` nên được điền slot cuối cùng khi đóng slice để đủ provenance.

## Gates

CHƯA CHẠY — B3 là audit plan read-only, chưa có code mới. Khi coder xong: §8.1 (VPS Postgres, RED→XANH) + §8.2 gates + `npm run gate:slice -- --slice DNSE-MEASURE-0120` phải exit 0 trước khi merge.