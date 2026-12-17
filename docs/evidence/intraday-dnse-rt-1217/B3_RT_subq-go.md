# B3 AUDIT (RT) — PLAN_INTRADAY_DNSE_RT_1217.md

> Slot auditor: `subq-go` (`opencode/subq-savant-1.4-free#max`) · Ngày 2026-12-17
> Đối tượng: `docs/PLAN_INTRADAY_DNSE_RT_1217.md` @ `ee55de861`. Worktree HEAD `dcdc7ede4`; `git diff ee55de861..HEAD -- docs/PLAN_INTRADAY_DNSE_RT_1217.md` = rỗng ⇒ nội dung đã đọc đúng là bản được giao.
> Ràng buộc thẩm định: Binding Directive của Owner (`DNSE_PRIMARY_EXECUTIVE_APPRAISAL_AND_DIRECTIVE.md` §4.2 — 3 điều kiện bắt buộc). Tham chiếu: `DNSE_PRIMARY_STRATEGY_PLAN.md` rev2 @ `dcdc7ede4`, `AUDIT_STRATEGY_subq-go.md`.
> Phương pháp: chỉ đọc; tự mở file thật. `vnbroker` 3.11.0 tại `D:\Mujoco Projects\vnbroker` (`pyproject.toml:7`).
> Không đọc verdict của slot auditor khác trước khi chốt.

## 1. Verdict

**NEED_REVISION**

O1–O3 là 3 điều kiện bắt buộc của directive chưa được đưa đủ vào AC/test (O1, O2 thiếu hẳn; O3 thiếu test bắt buộc + test log secret không có giá trị đo). O4–O6 là lỗi thiết kế test/citation phải sửa cùng lúc. m1–m6 là điểm nhỏ.

### O1 (blocker) — Thiếu điều kiện directive 1: signature chính xác + `order='desc'` + sort tăng dần

- Plan: `P:158` `frame = q.intraday(...)  # cần xác định signature realtime intraday của DNSEQuote`; `P:176-177` "câu hỏi mở"; `P:292` rủi ro 1. KHÔNG có AC/test nào ràng buộc `date=today`, `get_all=False`, `order='desc'`, hay sort tăng dần.
- Thật: `vnbroker/explorer/dnse/quote.py:386-397` đúng signature directive: `intraday(symbol=None, date=None, start=None, end=None, page_size=None, get_all=False, order="asc", show_log=None, **kwargs)`; `order` mặc định `'asc'` (`:394`) và truyền thẳng xuống `get_trades(order=order)` (`:459-466`).
- Tác động: `q.intraday(page_size=50)` (asc, get_all=False) trả 50 lệnh ĐẦU phiên 09:00 suốt ngày ⇒ tape realtime đứng ở 09:00 (directive F6).
- Sửa: AC bắt buộc mock `q.intraday` trả "trang đầu 09:00" khi `order` mặc định ⇒ test phải ĐỎ nếu code không truyền `order='desc'`; assert kwargs bắt buộc (`date=today_str`, `get_all=False`, `order='desc'`, `page_size`); ghi rõ sort tăng dần theo `time` sau khi lấy (dẫn `_normalize_intraday_trade_rows` `vnbroker_adapter.py:180-182` đã sort hạ nguồn, nhưng `order='desc'` vẫn bắt buộc).

### O2 (blocker) — Điều kiện directive 2 mâu thuẫn ngay trong pseudo-code

- Plan: `P:165` `_circuit_record_provider(symbol_upper, source, False)  # empty frame → record fail? giữ hành vi cũ: không record...` ⇒ code mẫu GỌI record fail, comment nói KHÔNG. Không có AC/test DNSE cho empty frame.
- Hiện trạng: `vnbroker_adapter.py:246-249` (N8: frame rỗng không record); test bảo vệ đã có cho VCI: `data_ingest/tests/test_tasks.py:924-949`.
- Sửa: bỏ dòng `P:165`; thêm AC: DNSEQuote mock trả frame rỗng ⇒ `_circuit_record_provider` KHÔNG được gọi với `('VNM','DNSE',False)` và fallback VCI/KBS vẫn chạy.

### O3 (blocker/major) — Điều kiện directive 3: test RateLimitError là "optional", test không-log-secret vô hiệu

- Plan: `P:220` nêu đúng hành vi swallow + record + fallback; nhưng `P:264` `test_dnse_realtime_rate_limit_falls_back (optional, ...)` ⇒ không bắt buộc. `P:46`/`P:263` AC3 assert `'K' not in caplog.text` và `'S' not in caplog.text` với secret 1 ký tự.
- Vấn đề: secret 1 ký tự `K`/`S` xuất hiện ngẫu nhiên trong log (`DNSE`, `KBS`, traceback...) ⇒ vừa xanh giả vừa đỏ giả, không đo được rò rỉ (L-V04). Không có test bắt buộc cho RateLimitError ⇒ coder có thể bỏ.
- Sửa: rate-limit test BẮT BUỘC: mock `DNSEQuote.intraday` raise `RateLimitError` ⇒ assert `_circuit_record_provider('VNM','DNSE',False)` được gọi, KHÔNG retry, VCI/KBS được thử tiếp (hoặc `(empty, None)` đúng thiết kế). Test log dùng chuỗi đặc trưng (`sk-test-KEY-abc123` / `ss-test-SECRET-xyz789`), assert không xuất hiện trong caplog, kèm assert dương tính credential ĐÃ được dùng (kwargs) để test không rỗng.

### O4 (major) — AC2 chưa chốt hành vi thiếu credential; một phương án bất khả thi

- Plan `P:42-44` để 2 phương án ("gọi với None (public endpoint)" HOẶC "skip"), `P:44` còn tự hỏi lại. Thật: `DNSEQuote.__init__` (`vnbroker/explorer/dnse/quote.py:287-295`) fallback env `DNSE_API_KEY/SECRET`; thiếu cả hai ⇒ raise `ValueError`. Không có "public endpoint". Nếu container có env DNSE thì `None` lại âm thầm dùng env (che nguồn credential).
- Sửa: chốt 1 hành vi (khuyến nghị: skip DNSE + log rõ lý do, không gọi constructor khi thiếu credential; hoặc gọi và coi `ValueError` là failure có log); ghi rõ `_circuit_record_provider` có/không trong nhánh này và test tương ứng.

### O5 (major) — Patch target trong AC mâu thuẫn lazy import; test âm tính có thể xanh giả

- Plan `P:40`, `P:256`: patch `market_data.vnbroker_adapter.get_system_broker_secrets`; nhưng §7.2 `P:185-188` import trong hàm từ `identity_access.models` ⇒ attribute đó KHÔNG tồn tại ở adapter module; `unittest.mock.patch` sẽ raise `AttributeError` (test không chạy) trừ khi coder import top-level (ngược mục tiêu tránh circular import `P:228-229`).
- `P:261` `test_dnse_realtime_no_credentials_no_crash`: assert có điều kiện ("nếu DNSEQuote gọi với None → assert ...") ⇒ trên code cũ DNSEQuote mock không được gọi, không raise ⇒ test XANH giả (L-V04: assert "không xảy ra" thì rỗng cũng đạt).
- Sửa: patch đúng `identity_access.models.get_system_broker_secrets` / `get_system_provider_credentials`; test âm tính assert hành vi cụ thể đã chốt ở O4 (DNSEQuote không được gọi + log, hoặc gọi với None) và VCI/KBS vẫn được thử.

### O6 (major) — Claim commit trích sai (L-002; directive nêu đúng lỗi này)

- Plan `P:3` và `P:107` ghi claim commit `1d5cfbcd2`. Thật: `git log -1 1d5cfbcd2` = "docs(closeout): INTRADAY-VCI-FIRST-1216 ledger Entry 766 + handoff + claim done (post-deploy ops)" ⇒ commit closeout của slice TRƯỚC, không phải claim slice này. Claim thật là CAS JSON trên `origin/vnsc-claims` (`INTRADAY-DNSE-RT-1217.json`: agent `intraday-dnse-rt-1217`, startedAt 2026-12-17T03:33:57Z).
- Sửa: thay bằng output CAS thật (`npm run claim:sync` / `git show origin/vnsc-claims:INTRADAY-DNSE-RT-1217.json`).

### Điểm nhỏ (m1–m6)

- **m1 (import RateLimitError):** `P:219` gợi ý import từ `vnbroker.explorer.dnse.quote`; class gốc ở `vnbroker/core/exceptions.py:292` (quote.py:18 chỉ re-import). Nên dùng `_is_rate_limited_exception` (`vnbroker_adapter.py:74-97`) thay vì so tên class.
- **m2 (purpose dùng chung):** Plan query `get_system_broker_secrets('dnse','backfill')` cho realtime (`P:14`, `P:193`). `provider` unique=True (`identity_access/models.py:973-976`) ⇒ chỉ 1 row; Q1 directive yêu cầu `allowed_purposes=['backfill','realtime']`, còn `P:280` chỉ "verify presence". Ghi rõ ops step + lý do dùng purpose `backfill` tạm thời tới resolver S5a; nếu allowed_purposes bị thu còn `realtime` thì nhánh này trả None.
- **m3 (decrypt nuốt lỗi):** `get_secrets()` trả `{}` khi lỗi giải mã (`identity_access/models.py:1000-1006`) ⇒ helper `P:185-206` không phân biệt "chưa cấu hình" vs "lỗi giải mã", âm thầm rơi về credential legacy admin. Ghi rõ hành vi + log cảnh báo không secret.
- **m4 (bảng khảo sát):** §9.2 `P:303-334` đánh dấu capability chỉ theo tên method; directive F1/F2 đã chứng minh `price_depth` KBS raise `NotImplementedError`, DNSE chỉ trả security_definition, VCI là volume-by-price; `DNSECompany`/`DNSEFinancial` là stub rỗng. Follow-up `P:342` ("Depth chart dùng price_depth") và `P:345` (mở rộng company info DNSE) trái directive Q5/Q6. Phải sửa bảng + follow-up (không chặn patch realtime, nhưng AC6 không thể PASS với bảng sai).
- **m5 (backfill path):** `P:176` nói backfill dùng `q.intraday(date=..., get_all=True, page_size=1000)`; thực tế đường chính là `_fetch_dnse_raw_trades` (`vnbroker_adapter.py:1173-1207`, order='asc' + nextPageToken), `q.intraday(get_all=True)` chỉ là fallback khi `_market.get_trades` không có (`:1259-1261`).
- **m6 (identity):** `P:96` `opencode/iceman-free` không kèm variant / `highest-variant: none-available`; HARD RULE yêu cầu khai rõ nếu model không có variant.

## 2. Bảng kiểm chứng citation (tự mở file thật)

| # | Citation trong plan | Vị trí thật đã mở | Kết quả |
|---|---|---|---|
| 1 | `P:22` `vnbroker_adapter.py:231-257` `_fetch_intraday_frame` | Đúng hàm `:231-257` | KHỚP khoảng; ngữ nghĩa "DNSE qua credential hệ thống" là ĐÍCH ĐẾN: hiện `:244` `Vnbroker().stock(...)`, `vnbroker/common/client.py:127-133` chỉ truyền key cho SSI; DNSE nhận None ⇒ env fallback/ValueError |
| 2 | `P:23` `tasks.py:2658-2775` `backfill_intraday_tick_system` | Khai báo `:2658-2665`, credential `:2687-2703`, fetch `:2761-2765` | KHỚP |
| 3 | `P:24` `Vnbroker().stock` signature `(symbol=None, source=None)` | `vnbroker/common/client.py:88-90` | KHỚP |
| 4 | `P:25` `DNSEQuote(symbol, api_key=None, api_secret=None, show_log=False, **kwargs)` | `vnbroker/explorer/dnse/quote.py:275-282` | KHỚP signature; bổ sung hành vi `:287-295` (env fallback + ValueError) — xem O4 |
| 5 | `P:26` `fetch_intraday_tape_history` gọi DNSEQuote | `vnbroker_adapter.py:1244-1251` | KHỚP |
| 6 | `P:27` `_build_intraday_source_candidates` | `vnbroker_adapter.py:158-172` | KHỚP |
| 7 | `P:28` `get_system_broker_secrets` | `identity_access/models.py:1016-1034` (plan ghi 1016-1035) | KHỚP, lệch 1 dòng cuối |
| 8 | `P:29` `get_system_provider_credentials` | `identity_access/models.py:1037-1056` (plan ghi 1037-1057) | KHỚP, lệch 1 dòng cuối |
| 9 | `P:30` `RealtimeDepthChartView` trả rỗng | `market_serving/native_views.py:967-987` | KHỚP |
| 10 | `P:31` `fetch_company_info` dùng overview/officers/shareholders/events | `vnbroker_adapter.py:1370-1444` (plan ghi 1370-1440), đúng 4 method | KHỚP |
| 11 | `P:32` contract tests slice VCI-FIRST | `market_data/tests/test_vnbroker_daily_history_guard.py`, `test_vnbroker_adapter_circuit_fallback.py`, `test_vnbroker_realtime_latest.py`, `data_ingest/tests/test_tasks.py`, `test_queue_recovery_slice_c.py` — tất cả tồn tại | KHỚP |
| 12 | `P:33` `_load_quote_class` mapping | `vnbroker_adapter.py:401-416` | KHỚP |
| 13 | Directive: `DNSEQuote.intraday` signature | `vnbroker/explorer/dnse/quote.py:386-397`, `order` default `'asc'` `:394`, truyền xuống `get_trades(order=order)` `:459-466` | KHỚP directive §4.2(1); plan CHƯA dùng (O1) |
| 14 | `SystemBrokerCredential.provider unique=True` | `identity_access/models.py:973-976` | KHỚP (1 row/provider; purpose nằm trong JSON `allowed_purposes` + secrets) |
| 15 | Circular import adapter ⇄ identity_access | grep `from market_data|import market_data|vnbroker_adapter` trong `identity_access/` = 0; adapter đã import circuit functions `vnbroker_adapter.py:23-30` | KHÔNG circular — thiết kế lazy import đúng |
| 16 | Bất biến empty-frame hiện tại | `vnbroker_adapter.py:246-249`; test `data_ingest/tests/test_tasks.py:924-949` | KHỚP (N8) |
| 17 | Sort theo `time` hạ nguồn | `vnbroker_adapter.py:180-182` | KHỚP |
| 18 | `P:3`, `P:107` "claim commit `1d5cfbcd2`" | `git log -1 1d5cfbcd2` = closeout INTRADAY-VCI-FIRST-1216 | SAI — O6 |

Tổng: 12/12 citation code của plan mở được, không citation nào trỏ file không tồn tại; 2 lệch dòng cuối không đáng kể (#7, #8), 1 sai citation claim (#18), 1 ngữ nghĩa đích-đến (#1, plan đã ghi đúng ở mục tiêu `P:14`).

## 3. Đối chiếu 3 điều kiện bắt buộc (directive §4.2)

| Điều kiện | Plan hiện tại | Kết luận |
|---|---|---|
| 1. Đúng signature + `order='desc'` + sort tăng dần theo `time` | `P:158` `q.intraday(...)`; `P:176-177` mở; `P:292` rủi ro; không AC/test | **THIẾU → O1** |
| 2. Empty frame KHÔNG gọi `_circuit_record_provider(..., False)` | `P:165` gọi record False, mâu thuẫn comment cùng dòng; không AC DNSE | **MÂU THUẪN → O2** |
| 3. RateLimitError realtime: swallow + record + fallback ngay, không retry, không log api_key/api_secret | `P:220` đúng hành vi; test `optional` `P:264`; test log secret vô hiệu `P:46`/`P:263` | **THIẾU TEST → O3** |

## 4. Fail-before (L-V04) & nguy cơ xanh giả

- `test_dnse_realtime_uses_system_credentials` (AC1): đạt yêu cầu NẾU mock frame có `.empty=False` (`P:257`) và patch đúng target (O5). Trên code cũ DNSEQuote mock không được gọi ⇒ ĐỎ thật. **GIỮ.**
- `test_dnse_realtime_no_credentials_no_crash` (`P:260-261`): có thể XANH trên code cũ (không gọi DNSEQuote ⇒ không raise) ⇒ không chứng minh gì. Phải assert hành vi cụ thể (O4/O5).
- `test_dnse_realtime_no_secret_in_logs` (`P:262-263`): secret 1 ký tự `K`/`S` ⇒ không đo được rò rỉ; phải dùng chuỗi đặc trưng + bảo đảm có log để soát (O3).
- `test_dnse_realtime_rate_limit_falls_back` (`P:264`): `optional` ⇒ phải bắt buộc.
- Không test nào mô phỏng bẫy `order='asc'` ⇒ không có fail-before cho O1.

## 5. Scope check

- Không hứa sửa proxy KBS, không đổi budget, không đổi `_build_intraday_source_candidates`, không thêm beat/queue: non-goals `P:73-81` rõ, follow-up tách `§9.3`. **ĐẠT.**
- Nhưng `§9.3` `P:342`/`P:345` đề xuất follow-up trái directive Q5/Q6 (depth REST `price_depth`, company info DNSE) — xem m4: phải sửa danh sách follow-up, không nằm trong scope slice này.

## 6. Điểm đúng cần giữ

- Chẩn đoán gốc đúng: `Vnbroker().stock()` không truyền được DNSE credential (`vnbroker/common/client.py:88-90,127-133`) ⇒ phải gọi `DNSEQuote` trực tiếp.
- Nguồn credential đúng: `get_system_broker_secrets('dnse','backfill')` → fallback `get_system_provider_credentials()` (`identity_access/models.py:1016-1056`; `data_ingest/tasks.py:2693-2703`), key `client_id/client_secret` (`tasks.py:2695-2696`) + fallback `api_key/api_secret` hợp lý.
- Lazy import tránh circular import: đúng, `identity_access` không import `market_data` (grep 0). Giữ.
- Tái dùng `_is_rate_limited_exception` (`vnbroker_adapter.py:74-97`): giữ (m1 chỉnh nhẹ).
- Không cache credential (`P:214`, YAGNI): hợp lý cho slice này.
- Nhãn `CHƯA XÁC MINH` trung thực (L-G02), AC4 regression list đúng suite, non-goals rõ.
- Quy trình fail-before trên VPS (`P:235-250`) theo precedent slice trước: giữ.

## 7. Mapping sửa → vị trí plan

| Objection | Sửa ở |
|---|---|
| O1 | `P:145-173`, `P:254-267` + AC mới (order/date/get_all/sort) |
| O2 | `P:165` + AC empty-frame DNSE |
| O3 | `P:264` (bắt buộc), `P:46`/`P:262-263` (secret đặc trưng) |
| O4 | `P:42-44` (chốt 1 hành vi) |
| O5 | `P:40`, `P:256`, `P:260-261` |
| O6 | `P:3`, `P:107` (CAS output thật) |
| m4 | `P:303-334`, `P:342-350` |

## 8. Số đo / chưa đo

- vnbroker version xác minh tại chỗ: `D:\Mujoco Projects\vnbroker\pyproject.toml:7` = 3.11.0.
- **CHƯA CHẠY** suite BE (audit chỉ đọc, không có Postgres VPS trong phiên này) — verdict dựa trên đọc code + plan (L-G02).
