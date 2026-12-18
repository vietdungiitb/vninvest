# B3 ROUND-3 VERDICT (ghế 2) — CUT-DUPLICATE-LOAD-0121 (S6)

- Ngày: 2026-12-18
- Worktree: `D:\Mujoco Projects\wt\cut-duplicate-load-0121` · branch `feat/cut-duplicate-load-0121`
- HEAD khi audit: `a907fc9b9` (plan revision B3 vòng 2, 265 dòng); `git diff --stat a6f02a951..a907fc9b9` = 1 file plan (127+/86-), code không đổi.
- Đối tượng: `docs/PLAN_CUT_DUPLICATE_LOAD_0121.md` @ `a907fc9b9`
- Heartbeat claim `CUT-DUPLICATE-LOAD-0121` đầu phiên: OK.
- Đã đọc verdict r1+r2 của tôi: `B3-subq-oc.md` (`f00cdbdfd`), `B3-subq-oc-r2.md` (`0763b1391`). Tôi KHÔNG đọc verdict r3 của ghế kia trước khi chốt file này.

## Identity

| Vai trò | Model#variant |
|---|---|
| coordinator | `opencode-go/muse-ember-1.1-free` |
| planner | `opencode-go/beam-contributor#max` |
| coder dự kiến | `opencode-go/iceman-contributor-free` (highest-variant: none-available) |
| auditor (tôi, ghế 2) | `opencode/subq-savant-1.4-free#max` |
| auditor còn lại (ghế 1) | `opencode-go/subq-savant-1.4-free#max` |

Ghi chú: cặp auditor cùng model ở 2 provider hợp lệ theo owner override 2026-12-16 trong AGENTS.md global (độc lập theo model+provider), độc lập yếu hơn cặp khác family.

## Verdict r3: AGREE (kèm reservation R1-R5)

**0 blocker, 0 major.** Toàn bộ 9 finding r2 (O14-O22) đã được xử lý đúng hướng và tôi đã tự mở lại file:line để xác nhận. 5 reservation còn lại là chi tiết phải đóng ở B4/B6/B7, không chặn việc bắt đầu code.
## Bảng đóng/mở (r2 → r3)

| r2 | Nội dung | Trạng thái r3 | Bằng chứng tôi tự đọc trong plan r3 |
|---|---|---|---|
| O14 | Công thức gate `and` trái rollback | **ĐÓNG** | plan:50 `_session_allows = (not _session_gate_enabled) or _session_window_open`; plan:56,86 rollback; plan:47 `_in_trading_session` giữ nguyên → khớp code hiện tại `realtime_prefetch.py:146-152` |
| O15 | TESTING default làm đỏ test ghim | **ĐÓNG** | plan:58 legacy giữ default on; plan:82 bảng flag; plan:160-165 liệt kê đúng 9 test (`test_realtime_prefetch.py:250-252,254-256,258-260,262-274,290,372,396,405,439`). 4 test session-gate chạy trên helper CŨ không đổi ⇒ pass; 5 test shard pass nếu shard dùng wrapper TESTING-aware (R1) |
| O16 | Planner pre-check bỏ qua flag + test phụ thuộc giờ | **ĐÓNG** | plan:94-98 pre-check flag-aware theo dataset; plan:98 status mapping; mapping khả thi sẵn: `data_ingest/tasks.py:2425` (terminal `skipped`) và `:2435-2443` (status lookup có `skipped`); TESTING flag mới off ⇒ planner test không bị skip |
| O17 | AC5b fixed-window 2 mốc | **ĐÓNG** | plan:109 AC5b + plan:188-202: 2 lần đọc cách ≥300s TRONG cùng cửa sổ, `rate/h = (count2-count1)*3600/(t2-t1)`, TTL age >3000s chờ window kế, missing = 0, key raw, control raw `SET/GET/DEL`, `redis-cli -n <db>` từ REDIS_URL |
| O18 | Deploy nhầm branch, thiếu claim staging | **ĐÓNG** | plan:171-177: baseline trước merge → merge → deploy `dev` → verify sha → đo lại; plan:174 `REPO_BRANCH=dev` + `staging-deploy` resource; `deploy-staging.sh:12-13,136-140` xác nhận default dev |
| O19 | `_pick_latest_bar` mơ hồ | **ĐÓNG** | plan:67-70 algorithm rõ (parse được → idxmax; không parse → so chuỗi thô đầu/cuối; không cột → iloc[0] khớp test ghim `test_vnbroker_realtime_latest.py:26-32`); matrix plan:154 có file test |
| O20 | Claim/matrix thiếu | **ĐÓNG** | claim `origin/vnsc-claims:CUT-DUPLICATE-LOAD-0121.json` hiện có 9 files GỒM `packages/core/backend/src/market_serving/**` (tôi tự fetch đọc); plan:127; admin_ops đã ra khỏi SCOPE (410 GONE thật: `vninvest_core/urls.py:75-76`); matrix plan:146 thêm `test_queue_recovery_snapshot_bulk.py`, :154 thêm `test_vnbroker_realtime_latest.py` |
| O21 | Probe 30-day không AC; M6 không ghi | **ĐÓNG** | plan:113 AC9 probe VCI+KBS, fail ⇒ CHƯA XÁC MINH; plan:233 §9; plan:238 continuation residual |
| O22 | Wording AC1/AC5b | **ĐÓNG** | plan:104 AC1 mock `_session_window_open` (không env false) + patch target; plan:201 control raw, không cache.get/set |
| r1 O8 | Trùng hydrate-leg trong phiên | **ĐÓNG (defer)** | plan:237 |
| r1 O11 | 30-day range | **ĐÓNG** | plan:113,233 |

## Kiểm trọng tâm theo brief

| # | Trọng tâm | Tôi tự kiểm bằng file:line | Kết quả |
|---|---|---|---|
| 1 | O14: công thức `not enabled OR window`; wrapper từng flag; prefetch legacy giữ nguyên | plan:47-60,80-88; `realtime_prefetch.py:138-166,146-152` | **ĐẠT**: formula đúng, rollback từng flag đúng (`_session_gate_enabled` per flag), legacy helper không đổi. |
| 2 | O15: defaults TESTING legacy on / flag mới off; 9 test ghim | plan:57-59,82-84,160-165; `test_realtime_prefetch.py:250-274,290-439` | **ĐẠT** cho 4 test session-gate; 5 test shard phụ thuộc R1. |
| 3 | O16: planner flag-aware; test không phụ thuộc giờ; parent status mapping | plan:94-98; `global_symbol_planner.py:186-236,316-333,385`; `data_ingest/tasks.py:2425,2435-2443` | **ĐẠT**: TESTING flag mới off ⇒ không skip; status `skipped/partial/success` map được (đã có hạ tầng). |
| 4 | O17: delta cùng cửa sổ, rate formula, control raw, TTL>3000 chờ window kế | plan:109,188-202; `provider_metrics.py:19,60-67` | **ĐẠT** (còn R2 chi tiết). |
| 5 | O18: baseline → merge → deploy dev → đo; staging-deploy; không deploy branch slice mặc định | plan:171-177,180-185; `deploy-staging.sh:12-13,136-140`; `.opencode/coord.json:26-28` | **ĐẠT**. |
| 6 | O19-O22 | plan:67-70,127,144-165,113,104,201 | **ĐẠT** (chi tiết ở bảng đóng/mở). |
| 7 | Lỗi MỚI: wrapper riêng cho materializer; manual force xuyên materializer | plan:52-55,94-100,235; `data_ingest/views.py:100-108` | **THIẾT KẾ ĐÚNG**: materializer dùng chung `PRICE_BOARD_SESSION_ONLY` (không cần wrapper riêng, đã ghi plan:83); manual trigger thật là `data_ingest/views.py:199-234` thuộc `DataIngestAdminViewSet` (IsAdminUser + throttle `:100-108`) nên `?force=true` không mở cho user thường. Force tới materializer hiện không có caller (R3). |
## Reservations (phải đóng, kèm người đóng + bước)

### R1 [Cần đóng — mâu thuẫn nhỏ] Shard fail-fast dùng flag/helper nào chưa được nói

- Plan:58 nói `TICKER_PREFETCH_SESSION_ONLY` "giữ default hiện tại (không TESTING-aware)" để 5 test shard xanh; nhưng `_in_trading_session()` không TESTING-aware thì ngoài 08:30-15:30 shard sẽ skip và 5 test `test_realtime_prefetch.py:290,372,396,405,439` ĐỎ (đúng O1 của subq-go r1). Để chúng xanh, shard phải gọi `_session_allows('TICKER_PREFETCH_SESSION_ONLY')` với TESTING-off, trong khi `_in_trading_session` (scheduler + 4 test cũ) giữ legacy on.
- **Người đóng:** planner tại B4 (ghi 1 dòng rõ), coder B6 xác nhận bằng test. Không đóng thì coder phải tự chọn giữa 2 semantics.

### R2 [Cần đóng — đo đạc] AC5b cần chống reset cửa sổ và bổ sung domain còn thiếu

- Với `rate/h = (count2-count1)*3600/(t2-t1)`, phải assert sau lần đọc 2: `ttl2 < ttl1` (cùng cửa sổ; nếu ttl2 > ttl1 là đã reset ⇒ bỏ số) và `count2 >= count1`. Plan chưa có 2 assert này.
- Mỗi outcome key có fixed-window riêng (`cache.add(key,0,ttl)` từng key, `provider_metrics.py:60-67`) nên phải đọc TTL/rate THEO TỪNG KEY rồi mới sum, không dùng 1 "tuổi cửa sổ" chung.
- Thiếu domain `intraday` (warm gate ghi qua `fetch_intraday_tape`, `vnbroker_adapter.py:362`): §5 chỉ liệt kê `price_board` + `realtime_price`, nên hiệu ứng gate warm không được đo. Thêm `core:1:metrics:provider:{provider}:intraday:{outcome}:1h`.
- Nên ghi expected ngoài phiên sau gate: 0 cho cả 3 domain, để 0 không bị nhầm là "đo hỏng".
- **Người đóng:** coder B6 (protocol §5 + evidence).

### R3 [Cần đóng — YAGNI/nhất quán] Force tới materializer chưa có caller; claim note lệch flag

- Plan:99,235 định nghĩa `force_session_override` cho materializer nhưng không có endpoint/caller nào tới materializer; thêm tham số chết. Hoặc xóa, hoặc ghi rõ "contract cho caller tương lai" (đã ghi §9) và test đúng mức.
- Claim note của `CUT-DUPLICATE-LOAD-0121` ghi "PRICE_BOARD/WARM/MATERIALIZER/TICKER_PREFETCH_SESSION_ONLY" — plan chỉ có 3 flag (materializer dùng chung PRICE_BOARD, plan:83). Coordinator nên đồng bộ note để khỏi hiểu nhầm có flag thứ 4.
- **Người đóng:** coordinator B4/B5.

### R4 [Cần đóng — bằng chứng] AC9 chưa có lệnh probe

- Plan:113 yêu cầu probe VCI+KBS nhưng không có lệnh tái hiện. Bổ sung 1 lệnh Django shell/script (giống §5) để AC9 có thể PASS/CHƯA CHẠY một cách kiểm chứng được.
- **Người đóng:** coder B6.

### R5 [Cần đóng — đo đạc] §5 nên ghi cả sha baseline và sha merge

- Plan:172 đo baseline trên dev hiện tại, plan:173-175 merge + deploy; giữa 2 mốc dev có thể có commit khác. Ghi sha dev lúc baseline, sha merge, và cách verify commit đang chạy (plan:175 nói verify nhưng không nêu lệnh) để delta không bị quy nhầm cho slice này.
- **Người đóng:** coordinator B5 (giữ staging-deploy) + coder B6.

## Findings mới [Major/Blocker]

Không có. Revision không tạo mâu thuẫn nội bộ mới ở mức chặn; các điểm còn lại là reservation R1-R5.

## Lessons

- **L-V01:** ĐẠT — control key raw `SET/GET/DEL` (plan:201), missing=0, không `cache.get` double-prefix.
- **L-V04:** ĐẠT — AC1 có test dương tính gate-on (plan:104); AC3 Case A dương tính (plan:106).
- **L-G02:** ĐẠT — AC5b/AC8/AC9 có nhãn `CHƯA CHẠY`/`CHƯA XÁC MINH` khi chưa có bằng chứng (plan:109,112,113).
- **L-M08:** ĐẠT — teardown §5 (plan:185).

## CHƯA XÁC MINH / CHƯA CHẠY trong phiên audit này

- `CHƯA CHẠY`: toàn bộ test/gate runtime (revision này chỉ đổi docs, chưa có code).
- `CHƯA ĐO`: req/h staging, TTL cửa sổ metric thật, probe 30 ngày VCI/KBS (không có provider/staging access trong phiên).
- "Test sẽ xanh/đỏ" là suy ra từ source, không phải kết quả chạy.

## Kết luận

Revision vòng 2 đóng hết 9 finding r2 và giữ đúng hướng của các objection r1: gate 3 đường 24/7, wrapper flag-aware với công thức rollback đúng, AC đo được ở mức unit, protocol staging có control, deploy sau merge. **AGREE** để tiếp tục; trước B6/B7 cần đóng R1-R5 (R1 và R2 quan trọng nhất). Tôi không đọc verdict r3 của ghế 1 để giữ độc lập.