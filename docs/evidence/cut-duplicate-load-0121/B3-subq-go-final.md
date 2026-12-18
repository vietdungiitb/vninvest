# B3 FINAL VERDICT — CUT-DUPLICATE-LOAD-0121 (auditor: subq-go)

> Slice `CUT-DUPLICATE-LOAD-0121` · branch `feat/cut-duplicate-load-0121` · worktree `D:\Mujoco Projects\wt\cut-duplicate-load-0121`
> Đối tượng: `docs/PLAN_CUT_DUPLICATE_LOAD_0121.md` @ `c8fdd8aa6` (revision B3 vòng 3; trước `a907fc9b9`, `a6f02a951`, `ccc29ad5e`)
> Đã đọc lại verdict của tôi: `B3-subq-go.md` (`ad6ff49c0`), `B3-subq-go-r2.md` (`a824ae5b6`), `B3-subq-go-r3.md` (`8adac05a0`).
> Ngày: 2026-12-18 · Chế độ: chỉ đọc + viết verdict (không sửa source, không chạy test/gate, không SSH staging)

## Identity

| Vai trò | Model |
|---|---|
| coordinator | `opencode-go/muse-ember-1.1-free` |
| planner (tác giả plan) | `opencode-go/beam-contributor#max` |
| coder dự kiến | `opencode-go/iceman-contributor-free` (highest-variant: none-available) |
| auditor này | `opencode-go/subq-savant-1.4-free#max` |
| auditor còn lại | `opencode/subq-savant-1.4-free#max` |

## VERDICT: NEED_REVISION

**1 major còn lại (O1-final)** + 9 điểm nhỏ. O1-final là lỗi **áp revision chưa đủ** (append-only): flag shard mới chỉ xuất hiện ở §5/§11, chưa vào §1.2/§1.5/§6 và truth table; không phải lỗi thiết kế. Coordinator có thể chọn waiver kèm brief cố định hành vi shard, hoặc sửa plan 10-15 phút.

---

## 1. Bảng đóng / mở

| Nguồn | Objection | Trạng thái final |
|---|---|---|
| go O1-r3 / R1 | Shard gate helper TESTING-aware | **MỞ (O1-final)** — `TICKER_PREFETCH_SHARD_SESSION_ONLY` chỉ có ở plan:197 (§5) và plan:275 (§11); KHÔNG có ở §1.2 (52-55), §1.5 table (82-84), §6 rollback (216), §4 truth table (147). §1.2:58/§1.5:82 vẫn ghi shard dùng `TICKER_PREFETCH_SESSION_ONLY` default on ở TESTING. §11:275 tự nhận "§1.2 env ..., §1.4, §1.5" nhưng thực tế chưa sửa. |
| go O2-r2 | Manual bypass | **ĐÓNG** — `data_ingest/views.py:218-234`, `IsAdminUser` (`views.py:107`), force kwarg (plan:99,131), admin-ops ngoài SCOPE/non-goals (plan:35,141) |
| go O3-r2 | Planner pre-check | **ĐÓNG** — flag-aware (plan:94-96); mapping khớp `data_ingest/tasks.py:2435-2445`; thêm case failed ở plan:247 |
| go O4-r2 | Claim | **ĐÓNG** — claim 9 files gồm `market_serving/**`, không `admin_ops`; plan:141 khớp |
| go O5-r2 / R4 | Deploy/đo staging | **ĐÓNG** — baseline → merge → deploy `dev` → verify sha + code-presence (plan:212) → đo lại; resource `staging-deploy` (`coord.json:26-27,45`); baseline/merge sha ghi vào evidence |
| go O1-r2 | Công thức gate | **ĐÓNG** — `_session_allows = (not enabled) or window` (plan:50,56,86,216); `_in_trading_session` giữ nguyên (plan:47) |
| oc O14/O15/O16/O17/O19/O21/O22 | Các objection r2 ghế kia | ĐÓNG phần lớn; O15 còn dư ở O1-final; O21 contingency đã có (plan:127) nhưng chưa có task/test (M9-final) |
| go M1-r3 | Verify commit khi deploy | **ĐÓNG** — `git -C /opt/vninvest rev-parse HEAD` + code-presence check (plan:212) |
| go M2-r3 | AC9 contingency | **ĐÓNG** (plan:127) — còn M9-final |
| go M6-r3 | Mapping failed | **ĐÓNG** (plan:247, dù bị lỗi ký tự — M2-final) |
| go M7-r3 | Patch target import | **CHƯA ĐÓNG** (M5-final) — plan:104 vẫn "nếu import lazy, hoặc top-level" |
| go M8-r3 | Nhân đôi logic thời gian | **CHƯA ĐÓNG** (M6-final) — plan:47/51 chưa chốt extraction |
| go M4-r3 | §11 traceability | **CHƯA ĐÓNG** (M8-final) — plan:258 vẫn gán "subq-go O1" cho materializer |
| go M5-r3 | Claim note flag list | **CHƯA ĐÓNG** (M4-final) — note vẫn "PRICE_BOARD/WARM/MATERIALIZER/TICKER_PREFETCH" |

---

## 2. Objection còn lại

### O1-final [Major, cơ học] Revision 3 chưa đưa `TICKER_PREFETCH_SHARD_SESSION_ONLY` vào các mục quy phạm và truth table

- Bằng chứng plan hiện tại:
  - §1.2:52-55 liệt kê 3 gate mới (price board, warm, materializer) — **không có shard**.
  - §1.2:58 vẫn nói `TICKER_PREFETCH_SESSION_ONLY` "không TESTING-aware" và 5 test shard (`:290,372,396,405,439`) xanh.
  - §1.5:82-84 bảng chỉ có 3 flag; dòng `TICKER_PREFETCH_SESSION_ONLY` semantics ghi "scheduler/shard gate".
  - §6:216 rollback chỉ 3 flag.
  - §4:147 truth table "8 tổ hợp" (3 flag); nếu 4 flag thì là 16 (hoặc chốt tối thiểu 8 tổ hợp chính của 4 flag).
  - §5:197 lại yêu cầu đọc **4 flag** gồm `TICKER_PREFETCH_SHARD_SESSION_ONLY`; §11:275 nói flag này đã được đưa vào §1.2/§1.4/§1.5.
- Hệ quả: coder đọc §1.2/§1.4/§1.5 sẽ gắn shard với legacy `TICKER_PREFETCH_SESSION_ONLY` (default on ở TESTING) ⇒ shard `.run()` ngoài phiên skip ⇒ 5 test shard đỏ; hoặc dùng flag mới nhưng không có row rollback/truth table. Hai nhánh đều có nghĩa là plan chưa tự nhất quán.
- **Sửa tối thiểu (cơ học):** thêm 1 row `TICKER_PREFETCH_SHARD_SESSION_ONLY` (production on, TESTING off) vào §1.5; thêm shard vào danh sách gate §1.2 và ghi rõ shard dùng `_session_allows('TICKER_PREFETCH_SHARD_SESSION_ONLY')`; cập nhật §1.2:58 (bỏ lý do sai, nói đúng 5 test xanh nhờ flag shard TESTING-off); thêm flag vào §6 rollback và §4 truth table (chốt 8 tổ hợp nào).
- Phân loại: **major theo luật "spec mâu thuẫn làm đỏ test"**, nhưng bản chất chỉ là độ hoàn tất văn bản. Nếu coordinator chọn waiver, brief cho coder PHẢI ghi: shard gate dùng `_session_allows('TICKER_PREFETCH_SHARD_SESSION_ONLY')`, TESTING default off, legacy `_in_trading_session`/`TICKER_PREFETCH_SESSION_ONLY` chỉ cho scheduler.

---

## 3. Điểm nhỏ mới / còn lại

- **M1-final (force/materializer)** — Plan:99 vẫn nói force xuyên tới "price board/warm/materializer"; §11:277 nói đã bỏ force-materializer; §9:245 nói contract cho caller tương lai. Ba câu không thống nhất. Test #10 chỉ kiểm enqueue, không kiểm materializer. Chốt: force chỉ ở price board task, hay có `force_session_override` tới materializer; nếu có thì thêm test.
- **M2-final (ký tự điều khiển trong plan)** — File plan chứa 1 TAB, 2 CR đơn, 1 FF (đã kiểm bằng đếm raw: CR=2, CR_no_LF=2, FF=1, TAB=1). Hệ quả đọc được: plan:109 "assert \ttl2..." và "ate/h", "ealtime_price" bị cắt chữ; plan:247 "ailed" (mất f); plan:275 dính literal "\n" giữa các row bảng. Cần ghi lại các dòng này dạng plain text (không escape).
- **M3-final (metadata stale)** — Plan:1 vẫn "revision B3 vòng 2", plan:6 "plan trước a6f02a951", plan:9 "HEAD audit a6f02a951" trong khi lineage thật tới `c8fdd8aa6`.
- **M4-final (claim note)** — Note `origin/vnsc-claims` ghi 4 flag `PRICE_BOARD/WARM/MATERIALIZER/TICKER_PREFETCH`; thực tế plan §5:197 là `TICKER_PREFETCH/SHARD/PRICE_BOARD/WARM` (không có MATERIALIZER). Coordinator sửa note hoặc xác nhận tên.
- **M5-final (patch target)** — Plan:104 vẫn để ngỏ "nếu import lazy, hoặc top-level". Chốt lazy import để tránh vòng import `market_serving ↔ data_ingest` và ghi patch target chính xác.
- **M6-final (logic thời gian)** — Plan:47 giữ `_in_trading_session` nguyên vẹn, plan:51 tách `_session_window_open` khỏi nó ⇒ dễ copy logic. Chốt `_in_trading_session` gọi lại `_session_window_open` (giữ fail-open + behavior cũ) thay vì nhân đôi.
- **M7-final (AC5b)** — `ttl2 < ttl1` không định nghĩa cho key missing ở t1 (missing key = 0 nhưng TTL không tồn tại). Ghi rõ chỉ assert TTL cho key tồn tại; thêm domain `intraday_tape_history` (DNSE warm tape ghi domain này, `vnbroker_adapter.py:1590-1623`) bên cạnh `intraday`.
- **M8-final (traceability)** — §11:258 vẫn gán "subq-go O1 + subq-oc O1" cho đường materializer; O1 vòng 1 của tôi là shard/TESTING. Sửa nhãn để coordinator đối chiếu đúng.
- **M9-final (AC9 contingency)** — Plan:127 nói giữ lookback cũ "cho provider đó" nếu probe fail, nhưng §3 SCOPE/§4 test plan không có task/test cho nhánh per-provider này. Thêm task + test (provider fallback) hoặc ghi rõ defer.

## 4. Điểm đúng cần giữ

- Công thức `_session_allows = (not _session_gate_enabled) or _session_window_open` đúng và nhất quán; `_in_trading_session` legacy giữ nguyên nghĩa cho scheduler.
- Materializer gate chỉ live REST, giữ DailyPrice fallback EOD (`vnbroker_materializer.py:196-197` vs `:245-257`).
- Manual trigger ở đường reachable `data_ingest/views.py:218-234` (admin-only), admin-ops 410 bị loại khỏi scope.
- Planner pre-check flag-aware + mapping status khớp code thật; skip trước child log để không sinh `queued` giả.
- Protocol staging đúng thứ tự baseline → merge → deploy dev → verify sha/code-presence → đo lại; AC5b assert window, rate per key, control raw, 4 provider, TTL age; AC9 có lệnh probe + contingency.
- AC3 A/B/C (fail-before thật), `_pick_latest_bar` algorithm concrete, regression matrix 14 file pin baseline `a6f02a951` (code-identical `c6a6dfa67`, đã tự kiểm).
- Claim đã amend đủ `market_serving/**`; resource `staging-deploy` được khai báo và bảo vệ `/opt/vninvest`.

## 5. Giới hạn của audit này

- B3 chỉ đọc: KHÔNG chạy test/gate, KHÔNG SSH staging, KHÔNG gọi provider.
- Không đọc verdict final của ghế còn lại trước khi chốt verdict này.
- Claim JSON đọc từ `origin/vnsc-claims` tại thời điểm audit.

## 6. Kết luận

**NEED_REVISION** vì O1-final. Đây là objection cuối cùng: nếu coordinator muốn dừng vòng audit, có thể **waive O1-final** với điều kiện brief cho coder ghi rõ hành vi shard flag (`TICKER_PREFETCH_SHARD_SESSION_ONLY`, TESTING off) và test list 9 test giữ nguyên; các M1-final…M9-final có thể defer trừ M2-final (ký tự điều khiển) nên sửa vì làm hỏng văn bản AC.
