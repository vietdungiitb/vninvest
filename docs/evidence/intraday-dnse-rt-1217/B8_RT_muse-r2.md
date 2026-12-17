# B8 verdict vòng 2 (ghế 2) — INTRADAY-DNSE-RT-1217

> auditor: opencode/muse-ember-1.1-free#max | coordinator: opencode-go/muse-ember-1.1-free | planner: opencode-go/beam-contributor#max | coder: opencode-go/iceman-contributor-free (`0c3db9914`/`eaa2ff10f`/`a7dcdeabb`) | ghế còn lại: slot khác (không đọc verdict r2 của ghế kia trước khi chốt) — độc lập theo provider/slot (Owner rule 16/12): khác slot coordinator (khác provider dù cùng họ muse-ember), khác planner, khác coder.
> Gốc audit mới: `a7dcdeabb` = HEAD worktree và remote branch (tự kiểm `git ls-remote` khớp). Đã đọc B8 vòng 1 của chính auditor (`B8_RT_muse.md` @ `d303887ca`, M1–M7) và của ghế 1 (`B8_RT_subq-go.md` @ `2c1b7a72f`, N1–N4). Diff vòng fix `2dfd8fb71..a7dcdeabb` tự đọc trọn: adapter 9 dòng đổi + test +72 + gates + 2 verdict B8 r1. Đầu phiên `claim:heartbeat` exit 0. Ngày: 2026-12-17.

## Verdict B8 vòng 2: AGREE + reservation (0 blocker + 0 major)

Fix vòng 1 đóng được N1 (major rò secret của ghế 1), N2=M1, N3, M3 của ghế 2. Auditor tự chạy lại VPS @`a7dcdeabb`: 32 tests OK exit 0. Còn mở đều là minor đã ghi từ vòng 1 (M2 watcher xuyên thread, M4 công thức ceil, M5 waiver) + nợ AC7 sau deploy (M7) — không chặn merge.

## Bảng đóng/mở M1–M7 của ghế 2 (vòng 1)

| M | Trạng thái | Bằng chứng tự kiểm @`a7dcdeabb` |
|---|---|---|
| M1 MAX_PAGES phi số → ValueError → record circuit | ĐÓNG | Parse an toàn `vnbroker_adapter.py:267-272`: `try int(...) except (TypeError, ValueError)` → warning (chỉ giá trị env + symbol) + `return pd.DataFrame()` → caller đi đường empty-frame, không record, không gọi factory. Test `test_dnse_realtime_max_pages_invalid_no_circuit` (test:216) assert đúng cả ba; RED thật ghi ở gates.md phần B8-fix (`circuit_record` bị gọi 1 lần trên code cũ) |
| M2 watcher xuyên thread (logger dùng chung) | CÒN MỞ (minor, ghi nhận S3) | Code watcher không đổi trong vòng fix (diff 3 commit chỉ chạm parse MAX_PAGES + log last_error). Ảnh hưởng bị chặn bởi luồng warm tuần tự; giữ reservation như vòng 1 |
| M3 gates.md khẳng định legacy fallback PASS khi chưa có test | ĐÓNG | Test mới `test_dnse_realtime_legacy_fallback_credentials` (test:255): secrets=None → assert `get_system_provider_credentials` gọi 1 lần và factory nhận đúng `K-LEGACY/S-LEGACY`, source `DNSE`. Gates B8-fix ghi trung thực đây là test khóa (PASS cả trên code cũ), không claim fail-before |
| M4 công thức `ceil` của D6 | CÒN MỞ (minor tài liệu) | Grep `ceil` trong adapter + gates.md = 0 hit cả sau fix. Chặn quota chính vẫn là `get_all=False` 1 trang/lượt + kill-switch; thiếu sót chữ của B4 D6 không phải lỗi hành vi |
| M5 waiver `SKIP_PRE_PUSH_GATE` chưa có bằng chứng đo 3 lần | CÒN MỞ (minor quy trình) | gates.md:18 giữ nguyên một dòng waiver; cả 3 commit fix body rỗng (không ghi đo lại 3 lần L-M07/L-G08 hay lý do). Push thật đã xảy ra (`ls-remote` = `a7dcdeabb`); không còn rủi ro chất lượng, coordinator ghi waiver vào ledger B9 |
| M6 log type-only lan sang VCI/KBS | ĐÓNG (nhất quán hóa) | Fix N1 đổi luôn dòng INFO cuối `_fetch_intraday_frame` sang type-only (`vnbroker_adapter.py:336`) nên toàn bộ log lỗi của hàm này nhất quán type-only, không còn khác biệt DNSE/VCI/KBS. Trade-off mất message chi tiết giữ nguyên như đã ghi vòng 1. Lưu ý ngoài scope: `fetch_daily_history` (`:973`) vẫn log nguyên `last_error` — code cũ, không thuộc diff slice này |
| M7 AC7 CHƯA CHẠY | CÒN MỞ (nợ post-deploy, đúng kỳ vọng) | gates.md:98 giữ nguyên `CHƯA CHẠY`; phần B8-fix không claim AC7. Chỉ đóng được sau merge + deploy trong phiên giao dịch theo plan §8.4 |

## Bảng đóng/mở N1–N3 của ghế 1 (vòng 1, subq-go)

| N | Trạng thái | Bằng chứng |
|---|---|---|
| N1 (MAJOR) secret trong exception message rò qua log INFO `last_error` | ĐÓNG | Code: `vnbroker_adapter.py:336` đổi sang `type(last_error).__name__` (cùng mẫu warning `:328`-ish). Test AC3 ca 2 thật `test_dnse_realtime_exception_message_no_secret_leak` (test:199): mock raise `RuntimeError` chứa sentinel, assertLogs INFO, sentinel không xuất hiện. RED của coder trong gates.md tái hiện đúng leak cũ ở dòng INFO — khớp probe độc lập của ghế 1. Auditor không phát hiện đường log exception nào khác trong `_fetch_intraday_frame` còn in message: kill-switch/skip không log exc, watcher raise chỉ symbol/date, resolver không log exc |
| N2 (MINOR) MAX_PAGES phi số bị tính provider failure | ĐÓNG | Cùng M1 ở trên (`:267-272` + test:216) |
| N3 (MINOR) chưa test direct raise `RateLimitError` | ĐÓNG CHỨC NĂNG (minor reservation) | Test mới `test_dnse_realtime_direct_rate_limit_error_no_retry` (test:232): raise trực tiếp → assert call count 1, record False đúng 1 lần, fallback empty, caplog không sentinel. Hạn chế: class dùng là stand-in định nghĩa trong test (`class RateLimitError(Exception)`), không phải canonical `vnbroker.core.exceptions.RateLimitError`; vì `_fetch_intraday_frame` catch generic `Exception` (không isinstance-check riêng) nên hành vi được ghim là tương đương — nhưng nếu code tương lai thêm nhánh riêng cho canonical class, test này sẽ không bắt. Không nâng major |
| N4/AC7 | CÒN MỞ | Như M7 |

## Tự chạy lại VPS của auditor @`a7dcdeabb`

- Worktree tạm `/tmp/wt-b8-muse-r2-1217` từ `origin/feat/intraday-dnse-rt-1217` (HEAD tự xác minh `a7dcdeabb...`), DB tạm `b8_muse_r2` trên `vninvest-core-db` (DROP WITH (FORCE) trước/sau), image `vninvest-core-api:cutover`, network staging, `CORE_DB_CONN_MAX_AGE=0`, `DJANGO_DEBUG=1` — đúng runbook §12.3.
- Modules: `market_data.tests.test_vnbroker_daily_history_guard` + `market_data.tests.test_vnbroker_intraday_dnse_rt` + `market_data.tests.test_auction_isolation` → **Ran 32 tests, OK, exit 0** (28 của vòng 1 + 4 test fix mới; khớp số học với GREEN 75 tests/6F+1E của coder ở gates phần B8-fix).
- Teardown của auditor đã xong: DB `b8_muse_r2` DROP, worktree `/tmp/wt-b8-muse-r2-1217` removed + prune, không còn container của phiên này. (Tại thời điểm kiểm, `git worktree list` trên VPS còn `/tmp/wt-b8r2-cur` và `/tmp/wt-b8r2-pre` — worktree của phiên auditor song song khác, không đụng vào.)
## Findings mới (minor — không tạo lỗi mới trong diff fix)

- F1: Warning MAX_PAGES mới in `%r` của giá trị env (`vnbroker_adapter.py:271`). Giá trị này là cấu hình ops do chính máy đặt, không phải secret từ provider/user — chấp nhận được; chỉ lưu ý không mở rộng mẫu log-raw-value này sang dữ liệu ngoài.
- F2: Test exception-message (test:199) chưa assert `_circuit_record_provider` được gọi (chỉ assert frame rỗng/source None/no-sentinel); đường record False đã được ghim bởi test direct-rate-limit (test:232) qua cùng khối except, nên không thiếu phủ thực chất.
- F3: Thứ tự commit fix đúng TDD (test `0c3db9914` trước fix `eaa2ff10f`), RED của coder trung thực kể cả ca legacy PASS-trên-code-cũ (ghi rõ trong gates) — không có claim fail-before giả trong vòng này. Phạm vi diff vòng fix đúng như gates.md phần B8-fix tuyên bố: adapter + test + evidence, ngoài ra chỉ gồm 2 file verdict B8 vòng 1 (trong claim `docs/evidence/intraday-dnse-rt-1217/**`).

## Nợ còn lại trước/sau merge (giữ nguyên từ vòng 1)

- B9: ledger entry + handoff + `claim:close` sau commit + dọn worktree/branch — chưa có trong diff `2dfd8fb71..a7dcdeabb` (chỉ plan? không: chỉ adapter/test/gates/verdicts), đúng kỳ vọng thuộc B9.
- AC7 post-deploy (M7/N4): verify trong phiên giao dịch đầu tiên sau deploy theo plan §8.4, ghi evidence bổ sung; B8 vòng 2 này không đóng thay.
- M2 (watcher xuyên thread) và M4 (chữ công thức ceil của D6): chuyển thành ghi nhận kỹ thuật cho S1/S3, không chặn merge.

## Phạm vi/phương pháp

- Đã đọc: diff trọn `2dfd8fb71..a7dcdeabb` (code 2 hunk, test +72 dòng, gates phần B8-fix), verdict B8 r1 của cả hai ghế, code hiện tại quanh `_fetch_dnse_realtime_frame`/`_fetch_intraday_frame` (`vnbroker_adapter.py:266-336`), grep `ceil`/waiver/commit bodies.
- Tự chạy VPS 1 lượt như trên. CHƯA CHẠY: full suite 75 tests của coder không chạy lại toàn bộ (chỉ 32 tests/3 module); AC7 chưa chạy (nợ post-deploy).
- Cổng B8 vòng 2: 0 blocker + 0 major. Đóng: M1, M3, M6, N1, N2, N3 (chức năng). Còn mở minor: M2, M4, M5. Còn nợ đúng kỳ vọng: M7/AC7 + B9.