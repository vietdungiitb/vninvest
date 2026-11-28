# RE-AUDIT ĐỘC LẬP — S6 / REQ-BE-M09+10 (2026-11-29)

- **Vai trò:** Staff+ auditor độc lập, **KHÔNG phải tác giả slice**. Chỉ đọc (read-only); không chạy pytest/docker/build/deploy.
- **Worktree:** `D:\Mujoco Projects\wt\m06-reconciliation` · branch `feat/m06-reconciliation` · HEAD `6f05b8523` · base `origin/dev @ 0dc3fc116`.
- **Phạm vi:** `docs/PLAN_MARKET_DATA_INTEGRITY_1127.md` §S6 (`:129-132`), `docs/evidence/market-data-integrity/CONSENSUS_1127.md` (đặc biệt G-3b `:93`, Q4 `:19/:82`, M09 `:148`), `git diff origin/dev...HEAD` (9 file), mã thật + model/setting liên quan.
- **Phương pháp:** đọc diff → trace từng invariant từ payload → hàm thuần → task → beat → model field → writer/Django timezone config; đối chiếu plan/RFC; mô phỏng pytime bằng `python -c` (không chạy test); chạy 2 gate read-only. Mọi khẳng định kèm `file:line`.
- **Lessons áp dụng:** L-003 (re-verify sau rebase), L-007 (không báo PASS giả), L-B01 (BE test cần Postgres), L-V04 (không tin exit 0 gate khi chưa inject lỗi).

---

## Verdict

**NEED_REVISION** — 5 mục bắt buộc sửa (R1–R5) trước khi xét B9. Không REJECT: hàm `check_invariants` thuần đúng công thức và test unit của nó có nghĩa; nhưng **3/6 invariant chết ở đường production (I-2, I-3, I-4)** và **dữ liệu thiếu bị báo `verified`**. AC plan `:131` "6/6 invariant có assert" chỉ đạt ở mức hàm thuần, không đạt ở mức task chạy thật.

| Mục | Mức | Tóm tắt |
|---|---|---|
| R1 | P0 | I-3: pre-filter dùng `.hour` UTC, triệt tiêu mọi row ATC thật → I-3 không bao giờ cháy |
| R2 | P0 | I-2: beat 15:15 ICT chạy trước khi `DailyPrice` ngày đó tồn tại (17:05) → I-2 luôn bị skip |
| R3 | P1 | I-4: `sell_ratios_5d` hard-code `[]` → canary 5 phiên chết |
| R4 | P1 | Payload rỗng/thiếu → `violations=[]` → `data_quality='verified'` (fail-open) |
| R5 | P1 | Không có serializer/endpoint tiêu thụ kết quả; `degraded` vô hình với API/widget |

---

## Kiểm chứng I-1..I-6 (file:line)

| Invariant | RFC/user | Code | Đánh giá |
|---|---|---|---|
| **I-1** whale ≤ market ≤ bar×1.02 | `whale<=market<=bar*1.02` | `reconciliation.py:23-28` — `whale > market or market > bar_turnover*1.02+1` | Đúng công thức; `+1` là dung sai 1 VND (vô hại ở đơn vị tỷ). ⚠ `bar_turnover` lấy `bars[0]['close']` (`:41` tasks) nhân với **tổng** volume cả ngày (`:42`) — sai nếu các bar 1H có close khác nhau. LOW. |
| **I-2** daily parity ±5% | `abs(bar-daily)/daily <= 0.05` | `reconciliation.py:31-34` | Công thức đúng **nhưng có `if daily`** → `daily=0` thì skip. Kết hợp R2: production luôn `daily=0` lúc 15:15 ⇒ **I-2 chết**. |
| **I-3** 0 aggressor trong ATC | 0 row buy/sell 14:30:01–14:59:59 ICT | `reconciliation.py:13-17,37-39` đúng ICT (UTC+7); **nhưng** `reconciliation_tasks.py:48-51` lọc trước bằng `14 <= r['executed_at'].hour <= 15` | **SAI (R1).** Xem bằng chứng tái tạo dưới đây. |
| **I-4** trung bình 5 phiên ≤85% | `avg(sell_ratios_5d) <= 0.85` | `reconciliation.py:42-44` đúng (`len==5`); `reconciliation_tasks.py:52` luôn trả `[]` | **Chết (R3)** — điều kiện `len(ratios)==5` không bao giờ thỏa mãn ở production. |
| **I-5** matched/(price×volume) ±1% | `<=1%` | `reconciliation.py:46-51`, `_VN_OFFSET_TOL=0.01` (`:10`) | Đúng. Nguồn `whale_rows` (`tasks.py:53-55`) lấy mọi row whale đã qua guard `signal_intelligence/tasks.py:281-282`; hợp lý. |
| **I-6** không zero-fill trước `coverage_from` | — | `reconciliation.py:54-59` so sánh `bucket_date < coverage_from` | Công thức OK cho phần date, **nhưng** (a) `.date()` trên datetime UTC-aware (`tasks.py:57,59`) trả **UTC date**, lệch 1 ngày với ICT gần nửa đêm (LOW); (b) không có phần "idempotency" nào được assert — task chỉ overwrite `detail` (`tasks.py:83-87`), không có guard hay test idempotency. ⚠ cần làm rõ với RFC. |

### Bằng chứng tái tạo R1 (chạy read-only, không phải test)

```powershell
python -c "from datetime import datetime,time,timezone,timedelta; f=timezone(timedelta(hours=7)); r=datetime(2026,11,25,7,45,tzinfo=timezone.utc); print(r.hour, 14<=r.hour<=15, r.astimezone(f).time(), time(14,30,1)<=r.astimezone(f).timetz().replace(tzinfo=None)<=time(14,59,59)); rows=[datetime(2026,11,25,h,45,tzinfo=timezone.utc) for h in range(24)]; print('prefilter',len([x for x in rows if 14<=x.hour<=15]),'survive both',len([x for x in rows if 14<=x.hour<=15 and time(14,30,1)<=x.astimezone(f).timetz().replace(tzinfo=None)<=time(14,59,59)]))"
```

Kết quả thật: `7 False 14:45:00 True` · `prefilter 2 survive both 0`.

Giải thích: `USE_TZ=True` (`vninvest_core/settings.py:356`), ORM `.values()` trả datetime **UTC-aware** ⇒ `.hour` là giờ UTC. Row ATC thật là **UTC 07:30–07:59 = ICT 14:30–14:59** (đúng như G-3b `CONSENSUS_1127.md:93` và S4 `recover_whale_auction_canonical.py:13,91-96`, nơi dùng `astimezone(_VN)`). Pre-filter `14<=hour<=15` chọn UTC 14:00–15:59 = ICT 21:00–22:59 — **loại sạch row ATC thật**; sau đó `_atc_window` lại loại nốt 2 nhóm giờ còn lại. Giao của 2 bộ lọc = ∅ ⇒ `auction_aggressor_rows` luôn rỗng ⇒ I-3 **không thể cháy dù có aggressor ATC thật**.

### Day range — phần này ĐÚNG

`reconciliation_tasks.py:25` `timezone.make_aware(datetime.combine(session_date, min.time()))` dùng current timezone = `TIME_ZONE='Asia/Ho_Chi_Minh'` (`settings.py:354`) ⇒ nửa đêm ICT; Django chuyển sang UTC khi query. Filter `datetime__gte=day_start, __lt=day_start+1d` (`:26-29`) chọn đúng phiên ICT. Không có lỗi ở đây.

---

## Chống xanh giả

1. **Fail-before yếu:** commit `34a7a813c` chỉ thêm file test import module chưa tồn tại ⇒ fail = `ModuleNotFoundError`, **không có invariant nào bị bẻ gãy để chứng minh đỏ**. Không có bằng chứng mutation (sửa công thức → test đỏ).
2. **Pass-after 8/8: CHƯA CHẠY bởi auditor.** Người viết báo 8/8; tôi không chạy pytest theo phạm vi read-only. Không tin con số này thay cho việc tự chạy.
3. **Test I-3 là tautology ở mức tích hợp:** `test_i3_auction_aggressor_row` (test `:42-45`) tự dựng `datetime(...,7,45,UTC)` và **đưa thẳng vào `check_invariants`**, đi tắt `_build_payload` — tức là đi tắt chính chỗ đang lỗi (R1). Test xanh trong khi production I-3 chết.
4. **Test I-4 tương tự:** test `:47-49` tự truyền 5 ratio; production không bao giờ sinh ra 5 ratio (R3).
5. **Task test patch đúng mục tiêu:** `patch('market_serving.reconciliation.check_invariants')` (test `:64`) khớp lookup tại `reconciliation_tasks.py:65` (import **bên trong hàm**, nên lấy attribute đã patch) ✓. `patch('market_serving.reconciliation_tasks._notify_soc')` (test `:65`) khớp global name tại `:78` ✓. Tuy nhiên test **không tạo `GlobalSymbolCoverage`** ⇒ đường ghi `data_quality`/`coverage_ratio` (`:80-87`) **không được assert**; và patch `check_invariants` khiến `_build_payload` chạy trên DB rỗng mà vẫn trả `verified` — chính là R4, bị test hợp thức hoá.
6. **Positive control có thật:** `test_clean_payload_has_no_violation` (`:31-32`) là control hợp lệ cho hàm thuần. Giữ lại.

---

## Findings

| ID | Mức | file:line | Thực tế | Tác động | Đề xuất |
|---|---|---|---|---|---|
| **F1 / R1** | P0 | `reconciliation_tasks.py:48-51` vs `reconciliation.py:13-17` | `.hour` UTC 14–15; ATC thật = UTC 07:30–07:59 | I-3 vĩnh viễn không cháy, sai PR M02/I-3 | Import/dùng chung `_atc_window` ở `_build_payload`, hoặc `timezone.localtime(executed_at)` rồi so `14:30:01..14:59:59`; thêm test **đi qua `_build_payload`** với row UTC 07:45 |
| **F2 / R2** | P0 | `settings.py:668-672` (15:15) vs `settings.py:784-789` (17:05) + `reconciliation_tasks.py:37,47` + `reconciliation.py:33` | `DailyPrice` ngày hiện tại chưa tồn tại lúc 15:15; `materializers.py:80,128` chỉ **đọc** DailyPrice, `data_ingest/tasks.py:845` là writer duy nhất chạy 17:05 | I-2 luôn skip; báo `verified` dù rollup ngày không đối soát được | Dời beat sang sau 17:05 (vd 17:30 ICT) **hoặc** dùng phiên đã hoàn tất (`localdate() - 1`); kèm test có `DailyPrice` thật |
| **F3 / R3** | P1 | `reconciliation_tasks.py:52` + `reconciliation.py:43` | `sell_ratios_5d` hard-code `[]` | I-4 (canary 5 phiên) chết; AC `:131` "6/6" sai | Tính từ 5 phiên `SessionFactsBucket`/sell ratio, hoặc sửa plan ghi rõ I-4 defer và bỏ khỏi AC |
| **F4 / R4** | P1 | `reconciliation.py:20-61` (mọi guard `if`/`len==5`) + `reconciliation_tasks.py:68-69` | Payload rỗng/thiếu ⇒ `violations=[]` ⇒ `data_quality='verified'`, `coverage_ratio=1.0` | Fail-open: mất dữ liệu vẫn báo xanh; nghiêm trọng hơn cả "không ghi" | Thêm completeness gate (`bars`/`buckets`/`daily` phải có) ⇒ `unverified`/`insufficient_data`; test payload rỗng phải KHÔNG ra `verified` |
| **F5 / R5** | P1 | plan `:130` (`market_serving/serializers.py`) không có trong diff; `views.py:546,551,688-689`; `reconciliation_tasks.py:12-14,80-87` | Kết quả chỉ ghi vào `GlobalSymbolCoverage.detail`; API vẫn trả `data_quality` hard-code; SOC hook chỉ `logger.warning` | `degraded` vô hình với SOC/widget; task là dead-logger | Thêm serializer/endpoint hoặc ghi vào `SessionFactsBucket.data_quality/coverage_ratio` (`models.py:144`) và wire `views.py`; thay stub bằng emitter có thật hoặc ghi rõ "mock" trong evidence |
| **F6** | MED | `reconciliation_tasks.py:38,81`; `market_data/models.py:484-505` | `GlobalSymbolCoverage` là **per dataset**; `.filter(registry__symbol=...).first()` lấy tuỳ ý 1 dataset | `coverage_from`/`detail` có thể đến từ dataset sai | Lọc `dataset=...` (vd `intraday_bars`/`session_facts`) |
| **F7** | MED | `reconciliation_tasks.py:85`; `market_serving/models.py:144`, `session_facts_engine.py:412` | Ghi `coverage_ratio` = 0.0/1.0 nhị phân, trong khi `coverage_ratio` hiện là tỉ lệ liên tục | Va chạm ngữ nghĩa khi wire API sau này | Đổi key thành `reconciliation_clean` hoặc tính ratio thật |
| **F8** | LOW | `reconciliation_tasks.py:57,59` | `.date()` trên datetime UTC-aware | Lệch 1 ngày quanh 00:00 ICT cho I-6 | Dùng `timezone.localdate(value)` |
| **F9** | MED (protocol) | `docs/CLAIMS.md` dòng cuối; `docs/CODE_CHANGE_AUDIT_LEDGER.md:1` (head = Entry 697) | Claim vẫn `in-progress`; `s6-gates.md` được claim nhưng **KHÔNG TỒN TẠI**; không handoff; chưa có Entry S6 | B9 chưa đóng được; gate `check-multi-agent` chỉ cảnh báo (không chặn) | Tạo `s6-gates.md`, handoff, append **Entry 698**, chuyển claim `done` |
| **F10** | LOW | commit `34a7a813c` → `6f05b8523` | Fail-before = ModuleNotFoundError; sau đó đổi pytest → Django TestCase | Không có bằng chứng đỏ thật cho từng invariant | Thêm mutation check (bẻ I-1..I-6 từng cái → test đỏ) vào `s6-gates.md` |

---

## Cổng đã chạy / CHƯA CHẠY

**Đã chạy (auditor, read-only):**

| Lệnh | Kết quả thật |
|---|---|
| `git -C <wt> status --short` | sạch (không có file uncommitted) |
| `git -C <wt> log --oneline origin/dev..HEAD` | 5 commit; claim `412d3f6d9` **trước** fail-before `34a7a813c` → đúng protocol |
| `git -C <wt> diff --stat origin/dev...HEAD` | 9 file; **0 migration**; **0 script deploy/staging** |
| `node packages/web/scripts/check-multi-agent.mjs` | **exit 0**, "0 lỗi, 0 trùng số migration — PASS"; có warning stale, trong đó warning `s6-gates.md (new)` không tồn tại (khớp F9) |
| `node docs/system-design/_meta/tools/check-system-design.mjs --check` | **exit 0**, "SACH": inventory 44 file, 220 citation, 6 claims, 1438 route, 122 model khớp |
| `python -c ...` mô phỏng 2 bộ lọc ATC | `prefilter 2 / survive both 0` (xem lệnh tái tạo ở trên) |

**CHƯA CHẠY (không vi phạm phạm vi read-only):**
- BE pytest / `test_reconciliation_invariants.py` (cần Postgres riêng — L-B01) — **CHƯA CHẠY**. Con số "8/8" là của tác giả, auditor không xác nhận.
- `makemigrations --check`, `npm run build` / `tsc --noEmit` — **CHƯA CHẠY** (không đổi model/FE).
- Probe staging đọc, deploy, chạy beat thật, lành SOC alert — **CHƯA CHẠY / bị Q2 khóa** (`CONSENSUS_1127.md:29,80`).
- Mutation test fail-before cho I-1..I-6 — **CHƯA CHẠY** (F10).

**Protocol khác:** branch `feat/m06-reconciliation` khớp tên agent trong claim ✓ · migration không tự đặt số ✓ · `settings.py` là file cấu hình dùng chung, đã ghi rõ trong claim + báo coordinator ✓ (không nằm trong deny-list; `check-multi-agent` exit 0) · claim ghi "Không deploy staging, không chạy beat/ghi staging thật" ✓ · không có thao tác ghi staging nào trong diff ✓.

---

## Kết luận (B9 readiness + Entry)

**B9 KHÔNG SẴN.** `NEED_REVISION` với 5 mục R1–R5. Thứ tự sửa đề xuất: R1 + R2 (cùng 1 commit, bổ sung test đi qua `_build_payload` và có `DailyPrice`) → R3 + R4 (completeness gate + canary 5 phiên) → R5 (điểm tiêu thụ kết quả) → F6–F8 → F9/F10 (evidence, Entry 698, claim `done`, handoff).

**Entry:** ledger hiện head = **Entry 697** (`CODE_CHANGE_AUDIT_LEDGER.md:1`, S4). Slice S6 **chưa có Entry**; khi đạt B9 phải append **Entry 698** (không sửa Entry 697) + 1 dòng index, kèm `s6-gates.md` và handoff theo quy ước repo. Không được báo PASS khi Entry/gates evidence còn thiếu (L-007).

**Đánh giá tổng thể:** hàm thuần thiết kế tốt, patch target đúng, day-range đúng, gate read-only sạch — nhưng giá trị production của 3/6 invariant bằng không và trạng thái "verified" có thể là giả khi thiếu dữ liệu. Đây là lỗi thuộc dạng "test xanh / feature chết" mà các vòng audit trước đã từng trả giá; không nên merge PR này trước khi R1–R5 được sửa và re-audit.
