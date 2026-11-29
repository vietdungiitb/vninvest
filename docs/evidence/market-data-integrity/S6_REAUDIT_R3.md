# RE-AUDIT ĐỘC LẬP VÒNG 3 (FINAL) — S6 (2026-11-29)

- **Auditor:** Staff+ độc lập, không phải tác giả · **read-only** (không pytest/docker/build/deploy).
- **Worktree:** `D:\Mujoco Projects\wt\m06-reconciliation` · `feat/m06-reconciliation` · HEAD `6a65b493b` · base `origin/dev @ 0dc3fc116`.
- **Đối tượng:** commit `6a65b493b` (fix N1 + AuditEvent test + evidence typo) + `git diff origin/dev...HEAD` (13 file) + `S6_REAUDIT.md` (v1) + `S6_REAUDIT_R2.md` (v2) + `s6-gates.md`.
- **Vòng 2:** `NEED_REVISION` với N1/P1 (I-2 so bar hôm nay với daily hôm qua).

---

## Verdict

**AGREE (reservations)** — N1 đã được sửa đúng bằng code inspection; **không có P0/P1 mới**. Đồng ý với code ở mức implementation. reservations: 1 test xanh giả (MED), phạm vi I-2 giờ là phiên cũ hơn (LOW), evidence đếm test cũ, và các hạng mục bảo lưu từ vòng 2 (Entry/claim/deploy CHƯA CHẠY).

> `AGREE` ở đây là đồng ý **code**, không phải xác nhận B9 đã đóng — xem §Kết luận.

---

## Trả lời N1

### N1 — ĐÃ SỬA; không còn cross-date, không có residual false-positive path

Cơ chế mới:

| Bước | Code | Kiểm chứng |
|---|---|---|
| Chọn ngày tham chiếu | `reconciliation_tasks.py:52-54` — duyệt 5 `DailyPrice.date <= session_date`, mới nhất trước | Có giới hạn `[:5]` (bounded) |
| Tính bar volume **của chính ngày đó** | `:55-59` — `start` tạo từ `candidate`; filter `symbol=symbol, timeframe='1H', datetime__gte=start, __lt=start+1d`; `Sum('volume')` | **Dùng `candidate` nhất quán** cho cả 2 biên day-range. Không còn path nào lấy bar của ngày khác. |
| Lấy daily **cùng ngày đó** | `:60-63` — `paired_date = candidate` và `daily = DailyPrice.filter(date=paired_date)` | `bar_volume_daily` và `daily_price_volume` cùng trỏ `paired_date` |
| I-2 tiêu thụ cặp đã ghép | `reconciliation.py:32-34` — `bar_vol = payload.get('bar_volume_daily', payload.get('bar_volume'))`; `daily = daily_price_volume` | Fallback chỉ áp dụng khi key vắng (tương thích payload cũ/test). Production luôn có key (`:86`). |

Kết luận: phép so sánh I-2 giờ là **cùng ngày, cùng symbol, cùng timeframe 1H** — đúng định nghĩa parity. `bar_volume` của `session_date` (`:87`) vẫn được giữ cho I-1/`bar_close` nhưng **không còn đưa vào I-2**, nên không còn tái diễn false-positive dạng "today bar vs yesterday daily".

### Kiểm tra `Sum('volume')` / candidate loop — không có P0/P1

- `IntradayBar.volume` là `BigIntegerField(default=0)` (`market_data/models.py:296`) → `Sum` hợp lệ; có index `(symbol, timeframe, datetime)` (`:306`) phục vụ aggregation.
- `aggregate(...)['total'] or 0` (`:59`) xử lý đúng trường hợp không có bar → `0`, rồi `if volume:` (`:60`) bỏ qua candidate đó, không gán `paired_date`. Không có `NoneType` hay chia cho 0 (I-2 có `if daily` ở `reconciliation.py:33`).
- `timezone.make_aware(...)` với `TIME_ZONE='Asia/Ho_Chi_Minh'` (`settings.py:354`, `USE_TZ=True` `:356`) → day range ICT đúng; Django chuyển sang UTC khi query, khớp cách lưu `IntradayBar.datetime`.
- Khi có ít nhất 1 candidate có bar (trường hợp bình thường), dừng ở candidate đầu tiên → tối đa 5 aggregate/symbol. `test_soc_alert_creates_audit_event` (test `:79-86`) xác nhận `AuditEvent(resource_type='soc_alert', resource_id='VIC')` tồn tại → reservation N5 vòng 2 đã đóng.
- Evidence typo vòng 2 (N9) đã sửa: `s6-gates.md:21` giờ ghi `market_serving.reconciliation`.

### Residual (không phải false-positive)

- **False-negative có giới hạn:** nếu không có candidate nào trong 5 ngày gần nhất có đồng thời DailyPrice + bar volume, `paired_volume=0`, `daily=None` → `daily_price_volume=0` → I-2 bị skip. Không tạo cảnh báo sai, nhưng có thể bỏ sót (xem T2).
- `paired_date` có thể là phiên cũ hơn `session_date` (tối đa 5 ngày) — I-2 khi đó kiểm tra **một phiên đã hoàn chỉnh**, không phải phiên 15:15 hiện tại. Chấp nhận được về mặt toán học, nhưng cần ghi rõ trong evidence (T3).

---

## Findings mới

| ID | Mức | file:line | Thực tế | Tác động | Đề xuất |
|---|---|---|---|---|---|
| **T1** | MED | `test:42-45`; `reconciliation.py:32-34` | `test_i2_uses_paired_bar_volume_not_today_bar` set `bar_volume=1000`, `bar_volume_daily=1000`, `daily_price_volume=1000` — **ba giá trị bằng nhau**. Test vẫn xanh nếu code cũ dùng `bar_volume`. Bằng chứng mô phỏng read-only: payload test → `old_bug=False, new_fix=False`; ca thật `bar_volume=2000, bar_volume_daily=1000, daily_price_volume=1000` → `old_bug=True, new_fix=False` | Test không phòng vệ được regression N1 (xanh giả) | Đổi fixture thành `bar_volume=2000, bar_volume_daily=1000, daily_price_volume=1000` rồi assert `[]`; thêm assert `bar_volume_daily=1100` → I-2 cháy |
| T2 | LOW | `reconciliation_tasks.py:52-63`; `reconciliation.py:33` | Không có cặp bar+daily trong 5 ngày → I-2 skip im lặng; `has_data` (`:93`) vẫn có thể True từ bars/whale/buckets | Có thể `verified` mà không kiểm tra I-2 | Thêm trạng thái `unverified` riêng khi `paired_date is None`, hoặc ghi rõ giới hạn |
| T3 | LOW | `reconciliation_tasks.py:52-63` | I-2 kiểm tra phiên `paired_date` (có thể cũ hơn `session_date` tới 5 ngày) | Không phát hiện lỗi parity của phiên hiện tại lúc 15:15 | Ghi rõ trong `s6-gates.md`; muốn parity phiên hiện tại thì dời beat sau 17:05 |
| T4 | LOW | `s6-gates.md:15,22` | Vẫn ghi "test mới 9 case" / "Ran 9 tests", thực tế file test có **11** method (thêm 2 ở v2/v3) | Evidence lệch số liệu | Cập nhật thành 11 |
| T5 | MED (protocol) | `docs/CLAIMS.md:2135`; ledger head `origin/dev` = Entry 697 | Claim vẫn `in-progress`; **Entry 698 chưa có**; chưa handoff | B9 chưa đóng hình thức | Append Entry 698 + index, handoff, claim `done` |
| T6 | LOW (carried) | `test:42-51`; `reconciliation_tasks.py:80-83` | Reservation N2 vòng 2 vẫn mở: chưa có test tích hợp qua `_build_payload` cho I-3 ATC | Regression `_atc_window` ở payload không bị bắt | Thêm test DB có `WhaleAlertCanonical` UTC 07:45 |

**Không có finding P0/P1 nào mới.** R1, R3, R4, R5, N1 đều ở trạng thái đã sửa về mặt code.

---

## Cổng đã chạy / CHƯA CHẠY

**Đã chạy (auditor, read-only):**

| Lệnh | Kết quả thật |
|---|---|
| `git status --short` | **sạch** (audit files v1/v2 đã được commit vào branch) |
| `git log --oneline origin/dev..HEAD` | 7 commit; fix cuối `6a65b493b`; claim `412d3f6d9` trước code ✓ |
| `git diff --stat origin/dev...HEAD` | 13 file; **0 migration**, **0 deploy/staging script** |
| `node packages/web/scripts/check-multi-agent.mjs` | **exit 0** — "0 lỗi, 0 trùng số migration — PASS" |
| `node docs/system-design/_meta/tools/check-system-design.mjs --check` | **exit 0** — SACH (44 file, 220 citation, 6 claims, 1438 route, 122 model) |
| `git show origin/dev:docs/CODE_CHANGE_AUDIT_LEDGER.md` | head = **Entry 697** ⇒ **698 còn trống**; `git show HEAD:... | grep Entry 698` → không có |
| `python -c ...` (mô phỏng I-2 cũ/mới) | `test payload: old=False new=False`; `real N1 case: old=True new=False` → chứng minh T1 |

**CHƯA CHẠY (đúng phạm vi read-only, không suy diễn thành PASS):**
- BE pytest 11 case — `s6-gates.md:22,42` báo "9/9 OK, VPS DB tạm"; auditor **không tự chạy**, số liệu của agent chưa được xác nhận (L-007).
- `pre-push-gate` (evidence báo 36 PASS), `py_compile`, `makemigrations --check`, `npm run build`/`tsc` — **CHƯA CHẠY**.
- Deploy staging / chạy beat 15:15 thật / ghi SOC thật / probe VN30 — **CHƯA CHẠY, bị Q2 khóa** (`CONSENSUS_1127.md:29,80`).

---

## Kết luận (B9 readiness + Entry)

**Verdict: `AGREE (reservations)`** — N1 đúng, không còn P0/P1. Về mặt kỹ thuật code, S6 **sẵn sàng để merge** sau khi xử lý T1 (test phòng vệ) và T4 (evidence), không cần sửa logic I-2.

**B9 chưa đóng hình thức:** cần (1) sửa fixture test T1 + cập nhật số test T4, (2) append **Entry 698** (head `origin/dev` = 697, còn trống) + dòng index, (3) handoff, (4) chuyển claim `m06-reconciliation` từ `in-progress` → `done`. Các hạng mục deploy/staging/beat thật vẫn `CHƯA CHẠY` chờ Owner (Q2/Q8) — không được báo PASS cho những thứ này.

**Tổng kết chuỗi 3 vòng:** v1 phát hiện R1–R5 (trong đó 2 P0); v2 xác nhận 4/5 sửa được nhưng R2 tạo N1/P1; v3 xác nhận N1 đóng đúng bằng cặp `(DailyPrice, bar volume)` cùng `candidate`. Điểm còn yếu không nằm ở logic mà ở **chất lượng test phòng vệ** (T1/T6) và **thủ tục evidence** (T4/T5) — không chặn merge nhưng phải đóng trước khi coi phiên hoàn tất.
