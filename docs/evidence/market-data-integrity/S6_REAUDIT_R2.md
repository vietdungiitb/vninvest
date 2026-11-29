# RE-AUDIT ĐỘC LẬP VÒNG 2 — S6 (2026-11-29)

- **Auditor:** Staff+ độc lập, không phải tác giả; **read-only** (không pytest/docker/build/deploy).
- **Worktree:** `D:\Mujoco Projects\wt\m06-reconciliation` · `feat/m06-reconciliation` · HEAD `6f8627fcf` · base `origin/dev @ 0dc3fc116`.
- **Đối tượng:** commit fix `6f8627fcf` (R1–R5) + `git diff origin/dev...HEAD` (10 file) + `docs/evidence/market-data-integrity/s6-gates.md` (mới, untracked) + `S6_REAUDIT.md` vòng 1.
- **Kết luận vòng 1:** `NEED_REVISION` (R1 P0, R2 P0, R3/R4/R5 P1).

---

## Verdict

**NEED_REVISION** — 1 blocker mới (N1/P1, hệ quả trực tiếp của cách sửa R2) + 7 reservation. Không REJECT: R1, R3, R4, R5 đã sửa thật bằng code inspection. Không PASS: cách sửa R2 tạo **false I-2 gần như cho mọi phiên**, làm `data_quality='degraded'` toàn sàn, spam `soc_alert` và đẩy `coverage_ratio=0.0` — phải sửa trước merge.

| Mục vòng 1 | Trạng thái vòng 2 |
|---|---|
| R1 I-3 UTC hour | **ĐÃ SỬA** (dùng chung `_atc_window`) |
| R2 I-2 bị skip | **SAI THEO HƯỚNG KHÁC** → N1 (blocker) |
| R3 I-4 hard-code `[]` | **ĐÃ SỬA** (có reservation) |
| R4 empty → verified | **ĐÃ SỬA** (có reservation) |
| R5 API/SOC dead | **ĐÃ SỬA** (có reservation) |

---

## Trả lời R1..R5

### R1 — I-3: ĐÃ SỬA, không còn mismatch

`reconciliation_tasks.py:33` import `_atc_window` từ `market_serving.reconciliation`; `check_invariants` dùng chính hàm module-global đó tại `reconciliation.py:37`. **Cùng một function object** — chỉ có 1 định nghĩa tại `reconciliation.py:13-17`, convert UTC→ICT (UTC+7) rồi so `14:30:01..14:59:59`. Pre-filter `14<=hour<=15` đã bị xoá; `_build_payload` đưa thẳng `r['executed_at']` (ORM UTC-aware) vào helper (`:75-78`). Không còn giao-rỗng như vòng 1.

⚠ Reservation N2: **không có test đi qua `_build_payload`** — test I-3 vẫn tự dựng payload (`test:42-45`), task test patch `_build_payload` (`test:64-66`). Một regression dòng `:77` sẽ không bị bắt.

### R2 — I-2: KHÔNG đúng; blocker N1

`reconciliation_tasks.py:50`: `DailyPrice.objects.filter(symbol, date__lte=session_date).order_by('-date').first()`.

- Caller production `:135` truyền `session_date = timezone.localdate()` = **hôm nay D**, lúc 15:15 ICT.
- Writer `DailyPrice` duy nhất là backfill 17:05 (`settings.py:784-789`, `data_ingest/tasks.py:845`); `market_serving/materializers.py:80,128` chỉ **đọc**. Vì vậy tại 15:15, `date__lte=D` luôn resolve sang **D-1** (hoặc cũ hơn nếu backfill hỏng).
- `bar_volume` (`:68`) là volume của **D** (bars lọc theo D tại `:37-40`); `daily_price_volume` (`:73`) là volume của **D-1**. I-2 (`reconciliation.py:33`) so sánh 2 ngày **khác nhau** với ngưỡng 5%.
- I-2 được định nghĩa là parity **cùng ngày** (plan `:126`; user RFC "daily parity ±5%"). So sánh liên ngày vi phạm định nghĩa, và biến động volume day-over-day >5% là chuyện thường ⇒ **gần như mọi phiên đều cháy I-2**.

Hệ quả dây chuyền: `data_quality='degraded'` (`:102`) cho hầu hết symbol mỗi ngày → `_notify_soc` (`:111`) ghi 1 `AuditEvent/soc_alert` mỗi symbol → `detail['coverage_ratio']=0.0` (`:118`) → `_reconciliation_quality` (`views.py:97-104`) đẩy `'degraded'` ra API CVD công khai (`views.py:553-556,697-700`). Đây là false-alarm thường trực, tệ hơn cả việc skip im lặng vòng 1.

**Cách sửa R2 đúng:** dời beat sang sau 17:05 (vd 17:30 ICT) rồi query `date=session_date` **chính xác**; hoặc nếu giữ 15:15 thì chỉ chạy I-2 khi `daily.date == session_date`, còn lại trả trạng thái `unverified` riêng (không phải `verified`, không phải `degraded` giả). Không nên dùng "nearest ≤ date" cho parity cùng ngày.

> Lưu ý công bằng: cách này **đúng cho replay/backfill ngày cũ** (khi DailyPrice của D đã tồn tại). Nó sai đúng trên đường chạy production 15:15 — chính là đường đang xét.

### R3 — I-4: ĐÃ SỬA (có reservation)

`reconciliation_tasks.py:54-64`: lấy tối đa 5 `session_date` distinct có whale data (`<= session_date`), đếm buy/sell bằng `Count`, ratio = sell/(buy+sell), truyền vào `sell_ratios_5d` (`:79`). I-4 (`reconciliation.py:42-44`) giờ có dữ liệu thật. `.distinct()` + `order_by('-session_date')[:5]` là SQL hợp lệ; `reversed()` giữ thứ tự thời gian (dù phép trung bình không phụ thuộc thứ tự). Reservation N3: khi có <5 phiên lịch sử thì `len(ratios)!=5` ⇒ I-4 vẫn ngủ — chấp nhận được nhưng phải ghi rõ trong evidence.

### R4 — Empty payload: ĐÃ SỬA; `coverage_ratio` = **0.0** ✔

`has_data = bool(bars or buckets or whale_rows)` (`:88`). Khi rỗng, task append `I-0` (`:100-101`) ⇒ `violations` không rỗng ⇒ `data_quality='degraded'` (`:102`), `_notify_soc` được gọi (`:110-111`), và **`coverage_ratio = 0.0 if violations else 1.0` (`:118`) → 0.0**. Trả lời đúng câu hỏi: có, empty payload được ghi `coverage_ratio=0.0`. Test `test_empty_payload_is_not_verified` (`test:74-79`) chạy thật `_build_payload` + `_notify_soc` nên cũng là kiểm tra gián tiếp `AuditEvent.objects.create` không lỗi. Reservation N4: `has_data` là kiểm tra "có ít nhất 1 nguồn", không phải completeness — payload chỉ có `bars` vẫn có thể ra `verified` nếu I-2 tình cờ khớp.

### R5 — API + SOC: ĐÃ SỬA (có reservation)

- `_reconciliation_quality(symbol, fallback)` (`views.py:97-104`) đọc `GlobalSymbolCoverage.detail['data_quality']`; được dùng ở cả 2 site (`views.py:553-556`, `:697-700`). Không còn hard-code tuyệt đối.
- `_notify_soc` (`reconciliation_tasks.py:12-20`) tạo `ops_audit.AuditEvent(resource_type='soc_alert', action=UPDATE, actor_label='reconciliation', metadata={source, violations})`. Đã đối chiếu model thật `ops_audit/models.py:11-31`: `ActionChoices.UPDATE='update'` (`:14`), `resource_type` CharField(64) không giới hạn choices (`:25`), `metadata` JSONField (`:30`), mọi field còn lại có default/null ⇒ `objects.create` hợp lệ, không lỗi runtime.
- Reservation N5: **không có assert nào về AuditEvent** (`resource_type`, metadata). Task test patch `_notify_soc` nên không chạm đường này; chỉ test empty-payload chạy thật nhưng không kiểm tra row. Chấp nhận nếu dùng mock, nhưng nên thêm 1 assert.
- Reservation N6: contract drift — với `metric='whale'` (default theo Q9), fallback `'derived_from_whale_alerts'` bị thay bằng `'verified'/'degraded'` ngay khi tồn tại coverage row; không có test nào ghim giá trị cũ (`test_dot2_honest_contract.py:88` chỉ ghim `'unavailable'`).

---

## Findings mới

| ID | Mức | file:line | Thực tế | Tác động | Đề xuất |
|---|---|---|---|---|---|
| **N1** | **P1 — BLOCKER** | `reconciliation_tasks.py:50,68,73` + `reconciliation.py:33` + `settings.py:784-789` | So `bar_volume` ngày D với `daily.volume` ngày D-1 qua ngưỡng 5% | Gần như mọi phiên → I-2 giả → degraded toàn sàn + AuditEvent flood + coverage_ratio=0 + API CVD đỏ | Dời beat sau 17:05 rồi lọc `date=session_date`; hoặc skip I-2 có trạng thái `unverified` riêng khi không có DailyPrice cùng ngày. **Sửa trước merge.** |
| N2 | MED | `test:42-45,64-66`; `reconciliation_tasks.py:75-78` | R1 đúng nhưng không có test tích hợp qua `_build_payload` | Regression ATC không bị bắt | Thêm test tạo `WhaleAlertCanonical` UTC 07:45 rồi assert `auction_aggressor_rows` + I-3 cháy |
| N3 | LOW | `reconciliation_tasks.py:79`; `reconciliation.py:43` | <5 phiên → I-4 im lặng | Canary chưa hoạt động đầu lịch sử | Ghi rõ trong `s6-gates.md` là "cần ≥5 phiên" |
| N4 | LOW | `reconciliation_tasks.py:88` | `has_data` = OR của 3 nguồn | Partial data vẫn có thể `verified` | Đổi thành completeness check (bars **và** buckets **và** daily) hoặc thêm trạng thái `partial` |
| N5 | MED | `test:60-70`; `reconciliation_tasks.py:12-20` | Không assert AuditEvent | Không chứng minh `resource_type='soc_alert'`/metadata đúng | Thêm 1 assert (hoặc ghi rõ reservation mock trong evidence) |
| N6 | MED | `views.py:553-556,697-700` | Ghi đè `derived_from_whale_alerts` cho metric=whale | Lệch contract ngược (Q9) với widget cũ | Giữ fallback cho legacy metric hoặc xác nhận cutover với widget |
| N7 | MED (carried) | `reconciliation_tasks.py:51,114`; `views.py:101`; `market_data/models.py:484-505` | `.filter(registry__symbol=...).first()` vẫn không lọc `dataset`; `coverage_ratio` vẫn nhị phân (`:118`) | Chọn tuỳ dataset; va chạm ngữ nghĩa `coverage_ratio` liên tục (`market_serving/models.py:144`, `session_facts_engine.py:412`). (`.first()` order-by-pk nên task/API cùng trỏ 1 row — nhất quán nhưng vẫn tuỳ ý) | Lọc `dataset=...`; đổi key thành `reconciliation_clean` |
| N8 | MED (protocol) | `docs/CLAIMS.md:2135`; ledger head `origin/dev:1` = Entry 697 | Claim vẫn `in-progress`; **Entry 698 chưa có**; chưa handoff. (`s6-gates.md` đã tồn tại → reservation F9 vòng 1 đã đóng) | B9 chưa đóng được | Append Entry 698 + index, handoff, chuyển claim `done` sau khi N1 xong |
| N9 | LOW | `s6-gates.md:21` | Fail-before ghi `market_data.reconciliation`, module thật là `market_serving.reconciliation` | Sai tên module trong evidence | Sửa lại dòng này |

**Không có P0 mới.** R1/R3/R4/R5 không tái phạm.

---

## Cổng đã chạy / CHƯA CHẠY

**Đã chạy (auditor, read-only):**

| Lệnh | Kết quả thật |
|---|---|
| `git status --short` | 2 file untracked: `S6_REAUDIT.md` (auditor v1), `s6-gates.md` (agent); **không có thay đổi code từ auditor** |
| `git log --oneline origin/dev..HEAD` | 6 commit; fix `6f8627fcf` là commit cuối; claim vẫn trước code ✓ |
| `git diff --stat origin/dev...HEAD` | 10 file; **0 migration**, **0 deploy/staging script** |
| `node packages/web/scripts/check-multi-agent.mjs` | **exit 0** — "0 lỗi, 0 trùng số migration — PASS" |
| `node docs/system-design/_meta/tools/check-system-design.mjs --check` | **exit 0** — SACH (44 file, 220 citation, 6 claims, 1438 route, 122 model) |
| `git show origin/dev:docs/CODE_CHANGE_AUDIT_LEDGER.md` | head = **Entry 697** ⇒ Entry **698 còn trống** |
| Kiểm tra model `ops_audit/models.py:11-31` | `AuditEvent` create hợp lệ với các field dùng |

**CHƯA CHẠY (đúng phạm vi read-only):**
- BE pytest 9 case — `s6-gates.md:22,42` báo "9/9 OK, VPS DB tạm"; **auditor không tự chạy**, không xác nhận (L-007).
- `pre-push-gate` (evidence báo 36 PASS) — **CHƯA CHẠY** bởi auditor.
- `py_compile`, `makemigrations --check`, `npm run build`/`tsc` — **CHƯA CHẠY**.
- Probe staging / chạy beat 15:15 thật / ghi SOC thật — **CHƯA CHẠY, bị Q2 khóa** (`CONSENSUS_1127.md:29,80`).
- Đo tần suất false I-2 trên số liệu thật — **CHƯA CHẠY** (N1 kết luận bằng phân tích luồng dữ liệu + định nghĩa invariant, không bằng số liệu staging).

---

## Kết luận (B9 readiness + Entry)

**B9 KHÔNG SẴN.** R1, R3, R4, R5 đã đóng bằng code inspection; R2 chuyển thành **N1/P1 blocker** — phải sửa trước merge. Sau N1, đóng N2–N7 (reservation), rồi N8 (Entry + claim + handoff), rồi re-audit vòng 3.

**Entry:** `origin/dev` ledger head = **Entry 697** (S4). S6 dùng **Entry 698** (còn trống) — hiện **chưa có Entry nào** trong diff. Không báo PASS khi Entry/gates evidence thiếu.

**Đánh giá tổng thể:** chất lượng fix vòng 2 tốt (helper dùng chung, fail-closed, có API consumer thật, AuditEvent hợp lệ), nhưng việc chọn "DailyPrice gần nhất ≤ ngày" để né skip I-2 đã đổi một lỗi im lặng thành một lỗi ồn ào có hệ thống — deploy sẽ phát SOC alert sai cho gần như toàn bộ active symbols mỗi ngày. Đây là dạng "test xanh / vận hành đỏ" cần chặn ở B9.
