# B3 r2 verdict — VN-BROKER-312-UPGRADE-1219 (beam, ghế 2)

**Slice:** `VN-BROKER-312-UPGRADE-1219` · **Plan:** `docs/PLAN_VN_BROKER_312_UPGRADE_1219.md` @ `61ac37509` · **Worktree HEAD:** `61ac37509` · **Ngày audit:** 2026-12-19.
**Verdict r1 của tôi:** `B3-beam.md` @ `ee17d60d2` · **Verdict r1 slot kia:** `B3-subq-oc.md` @ `add308fac` (đọc trước khi chốt r2).

## Identity

- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode-go/subq-savant-1.4-free#max`
- coder/worker dự kiến: `opencode/muse-ember-1.1-free#max`
- auditor 1 (ghế 1): `opencode/subq-savant-1.4-free#max`
- auditor 2 (bản này): `opencode-go/beam-contributor#max`
- Nguồn kiểm: code thật `vninvest` (worktree) + `vnbroker` worktree `D:\Mujoco Projects\wt\vnbroker-harden-0120` (3.12.0). Không đọc verdict r2 slot kia (chưa có).

## Verdict r2

**AGREE + reservation (minor)** — 0 blocker, 0 major. Mọi objection r1 (O1/O2 beam; O1-O3 subq-oc) đã được plan đóng; chỉ còn minor implementation notes (M1-M3) không chặn.

## Bảng đóng / mở

| ID | Nguồn | Nội dung | Trạng thái r2 | Bằng chứng plan |
|---|---|---|---|---|
| O1 | beam r1 | Prodpath control (captured rỗng, stamp không đổi) vs data (tick+stamp) | **ĐÓNG** | §5.6:158-160, AC3:196 |
| O2 | beam r1 | AC4 bổ sung module chạm vnbroker (data_ingest/cafef/corporate_actions) | **ĐÓNG** | AC4:198 (file thật tồn tại đủ — đã `Test-Path` 6/6 OK) |
| O1 | subq-oc r1 | Watchdog theo pha khớp `session_phase.py` thật; 5 test pha + biên nghỉ trưa; env rename + fallback cfg | **ĐÓNG** | §5.3:107-132; control case biên khớp `resolve_session_phase` (08:59 UNKNOWN, 09:00/09:14:59 ATO, 09:15 CONTINUOUS, 11:30 CONTINUOUS, 11:30:01 UNKNOWN, 13:00 CONTINUOUS, 14:30 CONTINUOUS, 14:30:01 ATC, 15:00 UNKNOWN) |
| O2 | subq-oc r1 | AC5 routing V2 ON + patch `ProviderRegistry` đúng chỗ | **ĐÓNG** | AC5:201-206; registry `_registry` dict `vnbroker/core/registry.py:90`, `get` `:122-151`, keys `("company","dnse")`/`("financial","dnse")` đã verify register thật `explorer/dnse/company.py:132`, `finance.py:153` |
| O3 | subq-oc r1 | AST gate mạnh: getattr/setattr/`__dict__`/vars/chuỗi ghép + self-test gieo vi phạm | **ĐÓNG** | §5.6:162-167 |
| R1 | beam r1 | Dispatcher drop chỉ log warning, defer S9 có ghi rõ | **ĐÓNG** | §9.7:237 (log warning + CHƯA ĐO) |
| R2 | beam r1 | AC5 legacy mode source='DNSE' ghi nhận | **ĐÓNG** | AC5:206 (ghi nhận không mở scope) |
| R3 | beam r1 | `_on_message` enqueue non-blocking có bằng chứng | **ĐÓNG** | §9.8:238; `StreamWriter.enqueue_tick` `queue.put_nowait` (`dnse_ws_stream.py:335-343`), XADD trong writer thread (`:386`) |

## Findings mới (minor, không chặn)

### M1 [MINOR] AST gate cần xử lý `BinOp(Add)` của hằng chuỗi, không chỉ `Constant`

- Plan §5.6:166 nói bắt `'_message' + '_handler'` "sau fold", và self-test gieo mẫu `'_message' + '_handler'` (§5.6:167). Nhưng danh sách FAIL chỉ liệt kê `Constant` string; một AST walker chỉ kiểm `ast.Constant` sẽ **không** bắt biểu thức `BinOp(left=Constant('_message'), op=Add, right=Constant('_handler'))` vì node gốc là `BinOp`, không phải `Constant`.
- Yêu cầu cho coder: gate phải fold `BinOp(Add)` của các `Constant` str và kiểm kết quả ghép; hoặc ghi rõ trong plan. Không chặn vì self-test control case sẽ bắt thiếu sót này (L-V01).

### M2 [MINOR] Plan §5.6 có lỗi ghép dòng (markdown) giữa bullet prodpath và bullet public_api

- Dòng §5.6:161 kết thúc "...AC2 chỉ cấm private trong `src/`)." rồi nối trực tiếp "- `test_dnse_ws_stream_public_api.py` (MỚI):" trên cùng dòng. Chỉ là formatting; không ảnh hưởng semantics. Nên tách dòng khi commit code/test.

### M3 [MINOR] Plan chưa nêu rõ đổi tên thuộc tính nội bộ `_last_frame_ts` → `_last_data_frame_ts`

- §5.3 và tests (AC3:196, §5.6:159-160) dùng `_last_data_frame_ts`, nhưng code hiện tại dùng `_last_frame_ts` ở nhiều nơi (`dnse_ws_stream.py:737,751,752,845,951,1065,1066,1122,1123,1189,1193`) và env/cfg rename đã ghi rõ (§5.3:125). Coder phải đổi tên thuộc tính nội bộ toàn bộ để khớp test; nên ghi thêm 1 dòng trong §5.3 để tránh sót. Không chặn.

## Đánh giá AC r2

- AC1: khả thi (không đổi).
- AC2: khả thi; AST gate + self-test control (M1 nhắc coder).
- AC3: khả thi; control/data frame tách rõ (O1 đóng).
- AC4: khả thi; module bổ sung đã verify tồn tại (O2 đóng); baseline các module này **CHƯA ĐO** (line 71/199) — trung thực, không suy diễn PASS.
- AC5: khả thi; V2 ON + patch registry đúng chỗ (O2 subq đóng).
- AC6: khả thi (không đổi).
- AC7: khả thi (không đổi).

## Kết luận r2

Plan r2 (`61ac37509`) đã đóng toàn bộ objection r1 (beam O1/O2, subq-oc O1-O3) và reservations R1-R3. Chỉ còn minor notes M1-M3 cho coder. **Không còn blocker/major.** Có thể dispatch coder; B8 re-audit sẽ kiểm M1-M3 cùng các AC.

---

*Auditor ghế 2 — `opencode-go/beam-contributor#max` — chỉ đọc + viết verdict, không sửa src/plan.*
