# B3 verdict vòng 3 — ROUTING-BY-STRENGTH-0121 (ghế 2)

> Ngày: 2026-12-18 · Worktree: `D:\Mujoco Projects\wt\routing-by-strength-0121` · Branch `feat/routing-by-strength-0121`
> Đối tượng: `docs/PLAN_ROUTING_BY_STRENGTH_0121.md` @ `948d0848a` (revision B3 vòng 2)
> Đã đọc: verdict r2 của tôi `B3-subq-oc-r2.md` (0e09584b2) + slot kia `B3-iceman-go-r2.md` (1804df514). KHÔNG đọc verdict r3 slot kia trước khi chốt.
> Phạm vi: chỉ đọc code/plan + viết verdict. KHÔNG chạy test mới, KHÔNG sửa source. Heartbeat claim `ROUTING-BY-STRENGTH-0121` đã chạy đầu phiên.

**Identity (theo brief):**
- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode-go/beam-contributor#max`
- coder dự kiến: `opencode-go/subq-savant-1.4-free#max`
- auditor ghế 2 (tôi): `opencode/subq-savant-1.4-free#max`
- auditor còn lại: `opencode-go/iceman-contributor-free` (highest-variant: none-available)

## 1. Verdict r3

**AGREE + reservation** — 0 blocker · 0 major · 8 minor/reservation (R1-R8).

O1r và O5r đã đóng đủ theo nghĩa contract: `§2.4:151-185` thêm tham số `domain` vào 3 hàm + bảng gán domain cho toàn bộ call site (tôi tự grep lại adapter, khớp 100%); `§4.3:360-382` có bảng key → kỳ vọng → lệnh đo, gồm `realtime_price`, budget key literal và domain `intraday_tape_history`/`corporate_actions`/`listing`. Các reservation còn lại là chi tiết lệnh/key và 2 câu văn, không chặn code.

## 2. Bảng đóng/mở

| Mục | Nội dung | r3 | Bằng chứng |
|---|---|---|---|
| O1r (r2) | domain từng call site | **ĐÓNG** | `§2.4:156-158` signature có `domain`; `§2.4:163-181` bảng 17 dòng; tự grep `_resolve_realtime_source`/`_normalize_supported_source` trong `vnbroker_adapter.py` = 199,446,489,496,506,721,832,951,988,1124,1170,2150 + bypass 324,1637,1760,1984 + view 1918 + commands — đều có trong bảng. Test `§4.1:336` `test_call_site_domain_assignment`. |
| O5r (r2) | AC8 đo được | **ĐÓNG (reservation R1/R2)** | `§4.3:366-380` bảng 13 key có kỳ vọng PASS/FAIL; `realtime_price` ở `:380`; budget literal `§2.3:146`/`§4.3:364`; `intraday_tape_history` ở `:373`. Còn lỗi cú pháp lệnh đo (R1) + thiếu prefix metrics (R2). |
| N1 (iceman r2) | bucket tape-history sai | **ĐÓNG** | `§2.3:135` `dnse:trades (shared with intraday realtime)`; `§3.3:268`; khớp `provider_budget.py:42`. |
| N2 (iceman r2) | stale "thêm circuit check" company/financials | **ĐÓNG** | `§3.7:295`, `§3.8:302` "giu nguyen; S4 chi them chain + sanitize". |
| N3 (iceman r2) | flag hook điểm móc | **ĐÓNG** | `§2.4:183-185` + bảng `§2.4:163-181` + `§4.1:334` test 12. |
| N4 (iceman r2) | metrics wiring corporate/listing | **ĐÓNG** | `§2.7:222,224`, `§3.9:308`, `§3.10:315`, `§2.3:149`, `§4.3` domain set. |
| r2 minor | empty → failure (`§3.3:231`) | **ĐÓNG** | `§3.3:267` empty ⇒ outcome empty, exception ⇒ failure + re-raise. |
| r2 minor | SOC max_retries (`§2.5:173`) | **ĐÓNG** | `§2.5:209` timeout/retry lấy từ `vnbroker/config.py`, không phải SOC. |
| r2 minor | mâu thuẫn `§2.6:183` | **ĐÓNG** | `§2.6:216` đã sửa thành "provider tiếp theo trong chain (listing -> DNSE) hoặc VCI fallback". |
| r2 minor | 4 command pin VCI | **ĐÓNG một phần** | `§3.1:249` liệt kê đủ 4; line `:55`/`:107` lệch so với code thật (R6). |
| r2 minor | citation circuit/catalog | **ĐÓNG** | `§0#16-17:30-31`, `§3.2:257`, `§3.7:295`. |
| r2 minor | matrix 2 chế độ / "6 entrypoint" | **ĐÓNG** | `§4.2:355-357` legacy + v2; `§4.1:329` "theo §2.4". |

## 3. Reservations (minor, không chặn B6)

**R1 [B7] Lệnh đo budget trong AC8 sai kiểu dữ liệu (GET trên hash).**
- `§4.3:368-371` dùng `redis-cli GET core:1:budget:dnse:trades` (và `:dnse`, `:vci`, `:kbs`, `:dnse:meta`). Thực tế key là hash: Lua `HSET KEYS[1] tokens/last` (`provider_budget.py:102`), key `{prefix}:budget:{bucket}` + `:day` (`:301-307`). `GET` hash ⇒ `WRONGTYPE`.
- Kỳ vọng đúng nên đo bằng `HGET core:1:budget:dnse:trades tokens` (còn lại) hoặc `GET core:1:budget:dnse:trades:day` (đếm grant trong ngày); key absent kiểm bằng `EXISTS`. Sửa trước khi B7 đo.

**R2 [B7] Metrics key trong AC8 thiếu prefix `core:1:`.**
- `§4.3:364` định nghĩa metrics key `metrics:provider:...` không prefix, và các dòng `:372-380` dùng dạng đó. Default cache có `KEY_PREFIX='core'`, VERSION mặc định 1 (`vninvest_core/settings.py:504-510`), `provider_metrics` ghi qua `cache.add/incr` (`provider_metrics.py:60-67`) ⇒ key thật là `core:1:metrics:provider:{PROVIDER}:{domain}:{outcome}:{window}`.
- Nếu B7 `GET` thiếu prefix sẽ thấy nil và kết luận sai là "không có traffic". Thống nhất dùng prefix ở mọi dòng.

**R3 [B6] `§2.3:145` "S1 reserve da xu ly priority" không đúng với code.**
- `_fetch_intraday_frame` dùng `priority='normal'` (`vnbroker_adapter.py:347,352`), tape history dùng `'backfill'` (`:1486`); `PROTECTED_PRIORITIES = {'realtime','catchup','catch-up','high'}` (`provider_budget.py:34`) ⇒ cả hai KHÔNG thuộc nhóm được reserve bảo vệ. Reserve không phân biệt realtime vs backfill trên cùng bucket `dnse:trades`.
- Cần: hoặc đổi priority đường realtime thành `realtime` (có lý do), hoặc bỏ câu này và ghi rõ hai đường cạnh tranh cùng bucket.

**R4 [B6] `§2.3:138` ghi "`realtime_price` (resolver domain for `fetch_realtime_price`)" mâu thuẫn `§2.4:170` và `§3.6:287`.**
- `§2.4:170` gán domain `price_board` cho `fetch_realtime_price`; `§3.6:287` gọi `get_provider_chain('price_board', ...)`. `realtime_price` chỉ là circuit/budget/metrics domain (`§2.3:138` các cột sau). Cần sửa nhãn routing domain thành `price_board` để bảng asserted key names không tự mâu thuẫn.

**R5 [B6] Signature mới bắt buộc `domain` phá caller trực tiếp ở chế độ legacy.**
- `§2.4:156` `def _normalize_supported_source(source, *, domain, fallback_to_config=True)`. Khi flag false (`§2.4:184`) vẫn là hàm này, nhưng `service_ops/tests/test_vnbroker_console.py:82` gọi `_normalize_supported_source(None)` không domain ⇒ `TypeError` ngay ở legacy mode (matrix `§4.2:355-357` có file này). Cần default domain cho legacy hoặc ghi rõ test sẽ được cập nhật với domain nào.

**R6 [B6] `§3.1:249` (và `§0#22:36`) sai line number 2 command.**
- Thực tế: `reanchor_all_to_provider.py:56`, `backfill_adj_close_legacy.py:111` (tôi grep lại) — plan ghi `:55`, `:107`.

**R7 [B6] AC12 giả định resolver strict trong khi `§10:446` để "CHUA XAC MINH" và resolver hiện fallback common key.**
- `resolve_dnse_credentials` dùng `cred.get_secrets()` dù purpose không nằm `allowed_purposes`, chỉ warn (R1, `broker_credentials.py:51-69`; `models.py:1044-1046`). AC12 (`:72`) nói "neu chua cau hinh, skip + log" chỉ đúng nếu S4 làm resolver strict cho `listing`. Cần chốt strict hay R1 và sửa AC12/§10 tương ứng.

**R8 [B6] `§10:443` còn quyết định "tuy auditor" cho corporate_actions circuit, trái `§2.7:222`.**
- `§2.7:222` nay attach circuit domain `corporate_actions`; `§10:443` vẫn "co the map sang company neu auditor yeu cau". Xóa/cập nhật để khỏi mâu thuẫn.

## 4. CHUA CHAY
- Test suite: `CHUA CHAY` — B3 r3 chỉ đọc plan/code; chưa có code mới của S4.
- Deploy/staging verify + p95 company (AC11): `CHUA CHAY` — thuộc B7.
- Đo KBS reachability từ VPS: `CHUA CHAY` — cần container staging.

## 5. Kết luận
AGREE + reservation (0 blocker · 0 major · 8 minor). Plan đủ contract để vào B6; R1/R2 phải sửa trước khi B7 đo AC8, R3-R8 đóng ở B6 hoặc ghi trong consensus.