# B3 AUDIT (RT) VÒNG 2 — PLAN_INTRADAY_DNSE_RT_1217.md @ f0722317f

> Slot auditor: `subq-go` (`opencode/subq-savant-1.4-free#max`) · Ngày 2026-12-17
> Đối tượng: `docs/PLAN_INTRADAY_DNSE_RT_1217.md` @ `f0722317f` (revision vòng 1: "dong blocker O1-O13"); worktree HEAD = `f0722317f`.
> Đã đọc verdict vòng 1 của cả 2 slot: của tôi `B3_RT_subq-go.md` @ `a9afd9e25`, của slot kia `B3_RT_muse.md` @ `3adcc6f3f` (vòng 2 mới được phép đọc chéo).
> Ràng buộc: Binding Directive §4.2 (3 điều kiện), `DNSE_PRIMARY_STRATEGY_PLAN.md` rev2, `AUDIT_STRATEGY_subq-go.md`. `vnbroker` 3.11.0 tại `D:\Mujoco Projects\vnbroker`.
> Chỉ đọc; không sửa plan/source. Đầu phiên `claim:heartbeat` exit 0.

## 1. Verdict

**AGREE** — kèm 5 reservation R1-R5 (không blocker, không major). Cả 3 điều kiện bắt buộc của Directive §4.2 đã được khóa thành AC/test đo được; toàn bộ objection vòng 1 của tôi (O1-O6, m1-m6) và của slot kia (O1-O9) đã được đóng bằng nội dung mới trong plan.

## 2. Bảng đóng từng objection VÒNG 1 của tôi (tự mở file:line đối chiếu)

| O | Nội dung vòng 1 | Trạng thái vòng 2 | Vị trí đóng trong plan (rev) | Bằng chứng tôi tự kiểm |
|---|---|---|---|---|
| O1 | Signature `DNSEQuote.intraday` khóa + `order='desc'` + sort asc | **ĐÓNG** | §7.1 `:213-222` helper; `:225-229` khóa signature; AC1 `:56`; test `test_dnse_realtime_locked_signature_order_desc` `:332-334` | `vnbroker/explorer/dnse/quote.py:386-397` đúng signature; `order="asc"` default `:394`; `get_trades(order=order)` `:459-466`; `get_all=False` dừng 1 trang `:496`. Plan đã gọi đủ `symbol/date/page_size/get_all=False/order='desc'` và sort `time` asc. |
| O2 | Empty frame KHÔNG record `(...False)` | **ĐÓNG** | Pseudocode `:197` (comment, không còn call); AC5 `:67-68`; test `test_dnse_realtime_empty_frame_no_circuit_record` `:345-346` | Guard thật `vnbroker_adapter.py:246-249` (N8); test VCI sẵn có `data_ingest/tests/test_tasks.py:924-949`. |
| O3 | RateLimit test bắt buộc + test log secret có giá trị | **ĐÓNG** (kèm R2) | AC4 `:64-66`; test bắt buộc `:343-344`; sentinel đặc trưng AC1/AC3 `:56,60-63`; test log `:341-342` | `RateLimitError` canonical `vnbroker/core/exceptions.py:292`, re-import `quote.py:18`, raise `quote.py:467-469`; `_RateLimitWatcher` `vnbroker_adapter.py:1252-1255,1268-1269`. |
| O4 | AC2 chưa chốt; "public endpoint" bất khả thi | **ĐÓNG** | AC2 `:58-59` chốt 1 hành vi: skip DNSE, không record circuit, log sentinel, VCI/KBS vẫn chạy; pseudocode `:183-187`; test `:339-340` | `DNSEQuote.__init__` `quote.py:287-295` (env fallback → `ValueError`) — plan đã ghi đúng và bỏ phương án public endpoint. |
| O5 | Patch target mâu thuẫn lazy import; test âm tính xanh giả | **ĐÓNG** | Patch `identity_access.models...` AC1 `:56`, `:333`, `:336`; test `:339-340` assert not called + log + no circuit + VCI/KBS | §7.2 `:247` import lazy trong helper; không còn patch attr không tồn tại trên adapter. |
| O6 | Claim commit `1d5cfbcd2` sai | **ĐÓNG** | Header `:3` (không còn claim commit sai); §0-O6 `:17` dẫn CAS claim thật; `:127`, `:135` | `origin/vnsc-claims:INTRADAY-DNSE-RT-1217.json`: agent `intraday-dnse-rt-1217`, startedAt `2026-12-17T03:33:57.559Z`; `git log -1 1d5cfbcd2` = closeout INTRADAY-VCI-FIRST-1216. |
| m1 | Import RateLimitError | **ĐÓNG** | `:280` dùng `_is_rate_limited_exception` (`vnbroker_adapter.py:74-97`), canonical `vnbroker/core/exceptions.py:292` | khớp |
| m2 | Purpose `backfill` dùng chung + allowed_purposes | **ĐÓNG** | `:244-245` comment, `:366` verify `allowed_purposes` | `SystemBrokerCredential.provider unique=True` `identity_access/models.py:973-976`; `get_system_broker_secrets` check purpose `:1030-1032` |
| m3 | `get_secrets()` nuốt lỗi decrypt | **ĐÓNG** | `:271` ghi rõ + log cảnh báo không secret, đẩy fix sang S5a | `identity_access/models.py:1000-1006` |
| m4 | Bảng khảo sát sai semantics + follow-up trái directive | **ĐÓNG** | §9.2 `:388-423` (cột semantics F1/F2); §9.3 `:430-439` | Đối chiếu Directive F1/F2: `price_depth` DNSE security_definition, KBS NotImplemented, VCI volume-by-price; company/financial DNSE stub — bảng rev khớp. |
| m5 | Mô tả backfill path | **ĐÓNG** | `:25` (bảng §0) dẫn đúng `_fetch_dnse_raw_trades` `:1173-1207` + fallback `:1259-1261`; câu mô tả sai cũ đã bị xóa | khớp code |
| m6 | Identity variant | **ĐÓNG** | `:123-124`: coder `none-available` + bằng chứng; auditors `opencode/subq-savant-1.4-free#max, opencode/muse-ember-1.1-free#max` | khớp HARD RULE highest-variant |

## 3. Bảng đóng objection của slot kia (muse O1-O9) + finding mới

| O (muse) | Nội dung | Trạng thái | Vị trí đóng (rev) | Ghi chú của tôi |
|---|---|---|---|---|
| O1 | Signature khóa | ĐÓNG | `:213-229`, `:56`, `:332-334` | xem R1 về seam test |
| O2 | Empty frame circuit | ĐÓNG | `:197`, `:67-68`, `:345-346` | |
| O3 | Rate-limit optional/log/frame cụt | ĐÓNG một phần | `:64-66`, `:280-282`, `:343-344` | watcher còn để mở — xem R2 |
| O4 | Quota tạm trước S1 | ĐÓNG | §3 `:86-87` (công thức calls/h, trần 10k/h, guardrail in-flight, kill-switch, `CHƯA ĐO`) | đúng hướng, số hot symbol vẫn `CHƯA ĐO` |
| O5 | SSOT 2 điểm import | ĐÓNG theo phương án (b) | `:232`, SCOPE `:94` | xem §4 |
| O6 | Lessons §6 | ĐÓNG | `:131-145`: L-002 CAS, L-V01 control case, thêm L-M05/L-M07/L-M08 | |
| O7 | Runbook VPS + baseline | ĐÓNG | `:297-327` (PW, CREATE DB, image pre-check, DROP FORCE, baseline sha + tên failure) | |
| O8 | Rollback/timeout/cache | ĐÓNG | `:84-85`, `:112-117`, `:273-276`, `:349-350` | |
| O9 | AC2/sentinel/AC5/identity | ĐÓNG | `:58-63`, `:76-78`, `:123-124` | |

## 4. Câu hỏi SSOT (bắt buộc trả lời ĐỒNG Ý/KHÔNG)

**ĐỒNG Ý bác bỏ hướng "mở rộng `fetch_intraday_tape_history`".** Lý do đã kiểm trong code: hàm đó trả `list[dict]` đã normalize, gắn source label `dnse_system` (`vnbroker_adapter.py:1329`) và query `DailyPrice`/`effective_close` cho ref_close (`:1285-1296`); realtime tape cần DataFrame thô để đi qua `_normalize_intraday_trade_rows` (`:175-205`) và không được thêm query DB mỗi lượt warm. Gộp mode realtime vào hàm history sẽ phải union kiểu trả về + kéo ref_close query vào realtime ⇒ nhiều phức tạp hơn, không tối thiểu hơn.

**KHÔNG đồng ý ở một điểm về SSOT:** câu chữ comment `vnbroker_adapter.py:1121-1125` ("Tuyệt đối cấm import DNSEQuote từ bất kỳ nơi nào khác ngoài hàm này") và docstring `:1221-1222` đang cấm đúng điểm import thứ hai mà plan tạo ra. Plan xử lý bằng cách thu hẹp comment + gate grep đếm 2 import (`:94`, `:232`) — đây là phương án (b) của muse O5, có tuyên bố chủ đích nên chấp nhận được. Nhưng có phương án tối thiểu hơn về mặt bất biến: một factory nội bộ duy nhất `_dnse_quote(...)` (hoặc `_DNSEQuote` lazy-load 1 chỗ) được cả `fetch_intraday_tape_history` lẫn `_fetch_dnse_realtime_frame` gọi → vẫn đúng 1 điểm import, comment SSOT giữ nguyên hiệu lực, gate đơn giản hơn (đếm 1). Nếu giữ 2 điểm import, bắt buộc trong cùng commit: sửa comment/docstring có chủ đích (ghi lý do realtime ≠ history contract) + gate grep đúng 2 import statement `from vnbroker.explorer.dnse.quote import DNSEQuote` (hiện có đúng 1 tại `:1244` trong source; test patch bằng chuỗi nên không tính).

## 5. Reservation cho coder (không đổi verdict)

- **R1 (seam test AC1):** `:56` và `:333` viết "patch helper `_fetch_dnse_realtime_frame` (hoặc `DNSEQuote`)" nhưng `:334` lại assert `q.intraday` được gọi với `order='desc'`. Nếu patch helper thì `q.intraday` không tồn tại ⇒ test không thể thỏa chính nó. Phải khóa MỘT seam: patch `vnbroker.explorer.dnse.quote.DNSEQuote` (class) để quan sát constructor kwargs + `q.intraday` kwargs + side_effect bẫy; nếu muốn kiểm helper call args thì viết assertion riêng, không dùng "hoặc". Chỉ seam này mới giữ được fail-before thật trên code cũ (code cũ đi `Vnbroker()` → `DNSEQuote` với api_key None → assert đỏ).
- **R2 (`_RateLimitWatcher`):** `:66`, `:236`, `:282` vẫn để "gắn ... hoặc ghi giải trình rõ". Đường tín hiệu không-raise là thật: `DNSERateLimitError` (`vnbroker/connector/dnse/core/errors.py:31,59-60`) KHÔNG phải `RateLimitError` core nên rơi vào generic except `quote.py:470-479`; nếu message không khớp marker `quote.py:126-147` thì vnbroker log warning rồi trả frame cụt/rỗng như "thành công". Quyết định phải nằm TRONG plan trước B6 (khuyến nghị: gắn watcher như backfill + test watcher-triggered → record False + fallback), không để "explain later".
- **R3 (SSOT):** xem §4 — nếu giữ 2 điểm import thì phải sửa comment trong cùng commit và gate đếm đúng.
- **R4 (pseudo-code còn `...`):** `:212` `today_str = ...` chưa cụ thể; khóa bằng `datetime.now(_VN_TZ).strftime('%Y-%m-%d')` (adapter đã có `_VN_TZ` `:12`). Env `INTRADAY_DNSE_RT_ENABLED` `:87` chưa ghi default (khuyến nghị default true để không đổi hành vi im lặng, kill-switch chỉ khi false).
- **R5 (RED evidence):** không phải test mới nào cũng đỏ được trên code cũ. `test_dnse_realtime_empty_frame_no_circuit_record` và `test_dnse_realtime_rate_limit_falls_back` có thể XANH trên code cũ (hành vi hiện tại đã record fail khi exception, đã không record khi rỗng) ⇒ chỉ dùng các test thật sự đỏ (`locked_signature`, `uses_system_credentials`, `no_credentials_skip`) làm bằng chứng fail-before `:327`, các test còn lại là guard hồi quy. AC5 `:67-68`/`:345-346` cần nói rõ candidates trong test (`['DNSE','VCI']`) để "fallback VCI/KBS vẫn chạy" là quan sát được.

## 6. Bảng kiểm chứng citation MỚI của revision (tự mở file thật)

| Citation trong rev | Vị trí thật đã mở | Kết quả |
|---|---|---|
| `vnbroker/explorer/dnse/quote.py:386-397` + `:394` + `:459-466` (`:12`) | signature `:386-397`; `order="asc"` `:394`; `get_trades(order=order)` `:459-466` | KHỚP |
| `quote.py:450-451` page size/cap, `:496` dừng sau trang đầu | `:448-451` page mặc định 100/1000 + cap 1000; `:496-497` `if not get_all or not records: break` | KHỚP |
| `quote.py:467-479` rate-limit raise + generic except | `:467-469` `except RateLimitError: raise`; `:470-479` generic → `_raise_for_failover` → log warning → break | KHỚP |
| `vnbroker_adapter.py:1121-1125`, `:1221-1222` SSOT | banner `:1120-1125`; docstring `:1221-1222` | KHỚP |
| `vnbroker_adapter.py:1244` import DNSEQuote duy nhất trong source | grep `DNSEQuote` toàn `src`: chỉ `:1244` là import (còn lại comment + test patch chuỗi) | KHỚP |
| `vnbroker_adapter.py:1252-1269` watcher | `:1252-1255` addHandler; `:1268-1269` raise DnseRateLimitError khi triggered | KHỚP |
| `vnbroker_adapter.py:74-97` `_is_rate_limited_exception` | `:74-97` | KHỚP |
| `vnbroker_adapter.py:1173-1207`, `:1259-1261` backfill path | `:1173-1207` `_fetch_dnse_raw_trades` (order asc + nextPageToken); `:1259-1261` fallback `q.intraday(get_all=True, page_size=1000)` | KHỚP |
| `identity_access/models.py:973-976`, `:1000-1006`, `:1016-1034`, `:1037-1056` | đúng các khối tương ứng | KHỚP |
| `data_ingest/tasks.py:114`, `:457-478`, `:1222`, `:2635`, `:2662`, `:2687-2703`, `:2766-2774` | timeout 8s `:114`; `_fetch_tape_with_timeout` `:457-478`; env read `:1222`; `_DNSE_TASK_RATE_LIMIT='20/m'` `:2635`; `rate_limit=` `:2662`; credential lazy import `:2687-2703`; retry DnseRateLimitError `:2766-2774` | KHỚP |
| `vnbroker_provider_health.py:292-293` | `WARM_CIRCUIT_FAIL_THRESHOLD=3`, `WARM_CIRCUIT_SKIP_TIMEOUT_SECONDS=24*3600` | KHỚP |
| `settings.py:778-782` beat warm-intraday | `:778-782` đúng block beat 300s | KHỚP |
| `STAGING_VPS_RUNBOOK.md:445-470` | §12.3 `:442-470` (push, worktree, DB tạm, container, DROP) | KHỚP (lệch 3 dòng đầu) |
| `docs/evidence/ingest-vci-guard-1216/gates.md:87-91` | tồn tại; danh sách 5 failure pre-existing có cả `service_ops.tests.test_soc_tasks` | KHỚP |
| `PLAN_INTRADAY_VCI_FIRST_1216.md:119-122` | rollback runtime đổi `data_source` + xóa circuit cache | KHỚP |
| `docs/LESSONS/multi-agent-2.md` L-M05/L-M07/L-M08 | heading `:6`, `:34`, `:48` | KHỚP |
| `vnbroker_adapter.py:188` (lazy import trong helper, bảng §0-O5 `:16`) | Dòng 188 hiện tại là code `_normalize_intraday_trade_rows`, KHÔNG phải import identity_access (helper chưa tồn tại) | CHƯA ĐÚNG — cite dòng tương lai, nên dẫn §7.2 thay vì số dòng |

## 7. Điểm đúng cần giữ

- Chẩn đoán gốc: `Vnbroker().stock()` chỉ truyền key cho SSI (`vnbroker/common/client.py:88-90,127-133`) ⇒ realtime DNSE bắt buộc gọi `DNSEQuote` trực tiếp với system credential.
- Nguồn credential: `get_system_broker_secrets('dnse','backfill')` → fallback `get_system_provider_credentials()`, lazy import, không cache, không log (`:243-271`) khớp mẫu backfill `tasks.py:2692-2703`.
- 3 điều kiện Directive đã thành AC/test bắt buộc: signature khóa + sort (`AC1`), empty-frame no circuit (`AC5`), RateLimitError không retry + fallback + sentinel log (`AC4`, `AC3`).
- Quota tạm/kill-switch/guardrail in-flight (`:86-87`) và rollback runtime + circuit cache (`:112-117`) là bổ sung đúng, không scope creep.
- Non-goals rõ; bảng khảo sát đã gắn semantics F1/F2 và follow-up không còn dụ routing DNSE cho company/financials.
- Nhãn `CHƯA XÁC MINH`/`CHƯA CHẠY` trung thực (L-G02); baseline pre-existing khóa bằng tên test + sha; L-V01 có control case.

## 8. Phạm vi/phương pháp

- Đã đọc: plan rev `f0722317f` trọn; 2 verdict vòng 1; Directive trọn; strategy plan rev2; code thật `vnbroker_adapter.py`, `identity_access/models.py`, `data_ingest/tasks.py`, `vnbroker_provider_health.py`, `settings.py`, runbook §12.3, gates/plan tiền nhiệm, LESSONS liên quan; vnbroker sibling `explorer/dnse/quote.py`, `common/client.py`, `common/data.py`, `core/exceptions.py`, `connector/dnse/core/errors.py`.
- **CHƯA CHẠY:** không chạy suite/test trên VPS Postgres, không introspect container, không đo quota/symbol-hot thật (audit chỉ đọc). Mọi số liệu dẫn từ file:line đã đọc, không tự đo.
- Giới hạn: vnbroker đối chiếu trên checkout local `D:\Mujoco Projects\vnbroker` (3.11.0) — bước introspect container VPS vẫn là xác nhận lại, không thay thế việc khóa trong plan.
