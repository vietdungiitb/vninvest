# B3 FINAL VERDICT (ghế 2) — CUT-DUPLICATE-LOAD-0121 (S6)

- Ngày: 2026-12-18
- Worktree: `D:\Mujoco Projects\wt\cut-duplicate-load-0121` · branch `feat/cut-duplicate-load-0121`
- HEAD khi audit: `c8fdd8aa6` (plan revision B3 vòng 3, 275 dòng); `git diff --stat a907fc9b9..c8fdd8aa6` = 1 file plan (27+/17-), code không đổi.
- Đối tượng: `docs/PLAN_CUT_DUPLICATE_LOAD_0121.md` @ `c8fdd8aa6`
- Heartbeat claim `CUT-DUPLICATE-LOAD-0121` đầu phiên: OK.
- Đã đọc verdict r3 của tôi `B3-subq-oc-r3.md` (`e916896a5`). Tôi KHÔNG đọc verdict final của ghế kia trước khi chốt file này.

## Identity

| Vai trò | Model#variant |
|---|---|
| coordinator | `opencode-go/muse-ember-1.1-free` |
| planner | `opencode-go/beam-contributor#max` |
| coder dự kiến | `opencode-go/iceman-contributor-free` (highest-variant: none-available) |
| auditor (tôi, ghế 2) | `opencode/subq-savant-1.4-free#max` |
| auditor còn lại (ghế 1) | `opencode-go/subq-savant-1.4-free#max` |

Ghi chú: cặp auditor cùng model ở 2 provider hợp lệ theo owner override 2026-12-16 trong AGENTS.md global (độc lập theo model+provider), độc lập yếu hơn cặp khác family.

## Verdict final: AGREE (kèm reservation R1, R3, N1)

**0 blocker, 0 major.** R2, R4, R5 đã đóng hẳn. R1 và R3 đóng một phần (chỉ còn mâu thuẫn văn bản, không chặn code nếu coder bám danh sách test bắt buộc). Không có lỗi mới ở mức major; các lỗi biên tập của revision 3 được liệt kê ở N1.
## Bảng đóng/mở R1-R5 (r3 → final)

| R | Nội dung | Trạng thái | Bằng chứng tôi tự đọc trong plan final |
|---|---|---|---|
| R1 | Shard wrapper dùng flag riêng TESTING-off hay legacy helper | **ĐÓNG MỘT PHẦN (minor)** | `TICKER_PREFETCH_SHARD_SESSION_ONLY` CHỈ xuất hiện ở §5:197 và §11:275. §1.2:47-60 KHÔNG định nghĩa flag này; §1.5:82 vẫn ghi legacy `TICKER_PREFETCH_SESSION_ONLY` = "scheduler/shard gate"; §6:216 rollback chỉ liệt kê 3 flag. Nếu coder hiểu §1.5 thì shard dùng legacy helper ⇒ 5 test shard `test_realtime_prefetch.py:290,372,396,405,439` đỏ ngoài phiên; nếu hiểu §5 thì phải tự đặt default production on / TESTING off cho flag mới. §4:174-179 yêu cầu 9 test xanh nên outcome bị ép, nhưng plan chưa chốt đường đi. |
| R2 | AC5b assert `ttl2<ttl1`, `count2>=count1`, rate từng key, domain intraday | **ĐÓNG** | AC5b:109 có đủ nội dung (dù có lỗi tab, xem N1); §5:202-212 assert từng key, rate từng key, 3 domain `price_board/realtime_price/intraday`, missing=0, TTL age >3000s chờ window kế, control raw, DB từ `REDIS_URL`, ghi sha + verify HEAD + code-presence `hasattr(_session_allows)`. |
| R3 | Materializer bỏ force path; caller thật; claim note 4 flag | **ĐÓNG MỘT PHẦN (minor)** | §11:275 nói "force-materializer removed", nhưng §1.6:99 vẫn "xuyên force_session_override=True ... tới gate price board/warm/materializer" và §9:245 vẫn "warm/materializer force contract". Caller manual tới materializer: chỉ gián tiếp qua `data_ingest/tasks.py:1069` từ price board task (endpoint `data_ingest/views.py:202-234`, admin+throttle `:100-108`); KHÔNG có endpoint trực tiếp tới `materialize_symbol_snapshot`. Vậy nếu bỏ force khỏi materializer thì một manual run `?force=true` vẫn bị gate live REST ở materializer (chỉ phần DailyPrice fallback chạy). Claim note vẫn ghi "MATERIALIZER" (không tồn tại) và thiếu "SHARD" (nếu flag shard được giữ). |
| R4 | AC9 có lệnh probe + contingency provider từ chối 30d | **ĐÓNG (minor)** | AC9:113-127 có lệnh Django shell dùng `_load_quote_class`/`history(start=today-30d)` đúng signature adapter (`vnbroker_adapter.py:667-672`); contingency giữ lookback cũ cho provider đó + CHƯA XÁC MINH. Lưu ý minor N4: vòng lặp probe không try/except từng provider (VCI raise ⇒ KBS không chạy), và "giữ lookback cũ cho provider đó" cần cơ chế branch theo `source` trong adapter. |
| R5 | §5 ghi sha baseline + cơ chế sha merge/deploy verify | **ĐÓNG** | §5:186,212: đo baseline trước merge, ghi sha dev baseline + sha merge, verify bằng `git -C /opt/vninvest rev-parse HEAD` + code-presence check (health không có commit). Không hardcode `a5baffd3d` (đúng: `origin/dev` hiện = `a5baffd3d` nhưng có thể tiến trước lúc đo; hardcode sẽ thành stale). |

## Kiểm trọng tâm theo brief

| # | Trọng tâm | Tôi tự kiểm bằng file:line | Kết quả |
|---|---|---|---|
| 1 | R1 | §1.2:47-60, §1.4:73-76, §1.5:78-88, §5:197, §6:214-219, §11:275; `test_realtime_prefetch.py:250-274,290-439` | Một phần — xem R1 |
| 2 | R2 | AC5b:109, §5:201-212; `provider_metrics.py:19,60-67` | Đạt |
| 3 | R3 | §1.6:99, §9:245, §11:275; `data_ingest/tasks.py:1069`, `data_ingest/views.py:202-234`; claim CAS | Một phần — xem R3 |
| 4 | R4 | AC9:113-127; `vnbroker_adapter.py:667-672` | Đạt (minor) |
| 5 | R5 | §5:186-190,212 | Đạt |
| 6 | Lỗi mới | toàn plan | Không major; biên tập N1 |
## Findings mới (revision 3 tạo ra)

### N1 [Minor] Lỗi biên tập/escape trong plan final

- §9:247 chứa literal `\n- Parent status mapping...` trong cùng bullet, và từ "failed" bị cắt còn "ailed" (ký tự control chèn vào). Nội dung đọc được nhưng không sạch.
- §11:275 chứa literal `\n| ...` làm 5 hàng bảng bị nhét vào 1 cell.
- AC5b:109 có tab chèn giữa chữ: "assert 	tl2 < ttl1" và "	ealtime_price" (đúng phải là `ttl2`, `realtime_price`; §5:202-207 viết đúng nên không mất thông tin).
- Header §1 vẫn "revision B3 vòng 2"; §0:9 vẫn "HEAD audit a6f02a951"; AC5b:109 còn "bước (c) §5" trong khi §5:191 dùng "bước 5".
- **Đóng bởi:** planner/coordinator trước B6 (sửa văn bản, không đổi quyết định).

### N2 [Minor] Flag thứ 4 chưa vào nguồn sự thật của flag

- §1.5:80-84 (bảng flag) và §6:216 (rollback) chỉ có 3 flag; §5:197 liệt kê 4. Nếu `TICKER_PREFETCH_SHARD_SESSION_ONLY` là thật thì phải thêm vào bảng (default production on, TESTING off) và rollback; nếu không thì bỏ khỏi §5/§11. Trùng R1.

### N3 [Minor] Claim note lệch flag

- `origin/vnsc-claims:CUT-DUPLICATE-LOAD-0121.json` note ghi "PRICE_BOARD/WARM/MATERIALIZER/TICKER_PREFETCH_SESSION_ONLY": "MATERIALIZER" không có trong plan (materializer dùng chung `PRICE_BOARD_SESSION_ONLY`, §1.1:43/§1.5:83) và thiếu "SHARD" nếu flag shard được giữ. Không ảnh hưởng code, nhưng dễ gây hiểu nhầm có flag thứ 5. **Đóng bởi:** coordinator.

### N4 [Minor] AC9 probe chưa bền

- Vòng `for source in ('VCI','KBS')` không try/except: VCI ném exception ⇒ KBS không được probe, trái mục đích "mỗi provider". Bọc từng provider và in `EXC <type>`.
- Contingency "giữ lookback cũ cho provider đó" cần cơ chế thật: `_fetch_realtime_price_with_quote_class` nhận `source`, nên cần branch theo `source` (ví dụ set env/no-retry allowlist) — plan chưa nói cách.

## Lessons

- **L-V01:** ĐẠT — control raw `SET/GET/DEL`, missing=0 (§5:211,204).
- **L-V04:** ĐẠT — AC1 có test dương tính gate-on (:104); AC3 Case A dương tính (:106).
- **L-G02:** ĐẠT — AC5b/AC8/AC9 có `CHƯA CHẠY`/`CHƯA XÁC MINH` khi chưa có bằng chứng (:109,112,113,127).
- **L-M08:** ĐẠT — teardown §5:199.

## CHƯA XÁC MINH / CHƯA CHẠY trong phiên audit này

- `CHƯA CHẠY`: toàn bộ test/gate runtime (revision chỉ đổi docs, chưa có code).
- `CHƯA ĐO`: req/h staging, TTL cửa sổ metric thật, probe 30 ngày VCI/KBS (không có provider/staging access trong phiên).
- "Test sẽ xanh/đỏ" là suy ra từ source, không phải kết quả chạy.
- Không đánh giá các M1-M8 của ghế 1 ở vòng 3 vì tôi không đọc verdict r3 của họ; tôi chỉ tự kiểm nội dung plan.

## Kết luận

Plan đã ở trạng thái code được: công thức gate đúng, 3 đường 24/7 đều có gate, materializer chỉ gate live REST và giữ fallback EOD, AC3/AC5a có fail-before thật, AC5b có protocol đọc được với control, deploy sau merge có sha verify, claim đã phủ SCOPE. **AGREE** để chuyển B4/B5/B6; ba reservation R1, R3, N1 nên được đóng trong vòng B4 hoặc ngay đầu B6. Tôi không đọc verdict final của ghế 1 để giữ độc lập.