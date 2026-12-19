# B8 VERDICT — DNSE-WS-REALTIME-0121 (S3) — ghế thay thế nemotron

- Slice: `DNSE-WS-REALTIME-0121` · Branch: `feat/dnse-ws-realtime-0121`
- Repo: `vninvest` (BE only; twin với `vninvestcharts-widget`)
- Worktree: `D:\Mujoco Projects\wt\dnse-ws-realtime-0121` (HEAD `0902fa79a`)
- Ngày: 2026-12-19 (thứ Bảy)
- Chế độ: CHỈ ĐỌC + chạy kiểm chứng, KHÔNG sửa source. Không commit source.

## 1. Identity

- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode-go/beam-contributor#max`
- coder: `opencode-go/iceman-contributor-free` (highest-variant: none-available)
- B8 ghế 2 (tôi, thay thế): `opencode/nemotron-3.5-super-vl-free#xhigh`
- B8 auditor còn lại (slot kia, ĐANG CHẠY): `opencode-go/subq-savant-1.4-free#max` — KHÔNG đọc verdict của slot này trước khi chốt.

## 2. Tài liệu đã đọc (file:line đã xác minh tồn tại)

- `docs/PLAN_DNSE_WS_REALTIME_0121.md` @ `ed2b1f1d1` (305 dòng, revision B3 vong 3 cuoi)
- `docs/evidence/dnse-ws-realtime-0121/B4-consensus.md` (6 rang buoc)
- `docs/evidence/dnse-ws-realtime-0121/gates.md` (evidence coder, VPS 2026-12-19)
- `docs/evidence/dnse-ws-realtime-0121/B3-hy4-final.md` (B3 final, ghế hy4 — KHÁC slot kia)
- KHÔNG đọc: `B3-subq-go-*.md` (slot kia subq-savant) — tuân thủ quy tắc "không đọc verdict slot kia trước khi chốt".

## 3. Phạm vi kiểm chứng (read-only)

- Không sửa source, không sửa compose/entrypoint, không sửa settings (ngoài cái đã commit ở HEAD).
- Chạy local (Python 3.13.14, Django 6.0.8, SQLite mặc định). VPS `14.225.255.47` KHÔNG tiếp được từ sandbox → các item cần VPS đánh `CHƯA CHẠY` (xem §9).

## 4. Số liệu tự chạy local

### 4.1 3 module mới, 37 test — GREEN

Lệnh: `cd packages/core/backend && python manage.py test market_data.tests.test_dnse_ws_stream_dedup market_data.tests.test_dnse_ws_stream_config_session market_data.tests.test_dnse_ws_stream_runtime --noinput` (DJANGO_DEBUG=true)

Kết quả: `Ran 37 tests in 3.714s — OK` (exit 0). Gộp 3 file mới:
- `test_dnse_ws_stream_dedup.py` (8 test)
- `test_dnse_ws_stream_config_session.py`
- `test_dnse_ws_stream_runtime.py`

Gộp với VPS gates.md: `Ran 37 tests in 0.099s — OK — REMOTE-RC:0` (commit `04b592069`). Kết quả local gộp VPS.

### 4.2 manage.py check

Kết quả: `System check identified no issues (0 silenced).` (PASS)

### 4.3 makemigrations --check --dry-run

Kết quả: `No changes detected` (PASS)

### 4.4 settings.py sạch

- Kích thước 54172 bytes, 0 null byte, đầu file `"""\n` (UTF-8). Không bị lỗi UTF-16LE (commit `1b1f1f6b2` đã khôi phục).

### 4.5 Diff không chạm compose/entrypoint

- `git status` toàn bộ worktree sạch (ke `B3-deepseek-r2.md` untracked theo lệnh). Scope commit không có `docker-compose*.yml` hay `entrypoint`. Compose/entrypoint ở trạng thái baseline, không có thay đổi mới.

## 5. Kiểm 6 ràng buộc B4 (code + test, file:line)

| # | Ràng buộc | Bắt ở (file:line) | Kết quả |
|---|-----------|-------------------|---------|
| B4-1 | Dedup WS `ws:{symbol}:{entry}` | `tick_dedup.py:59-61` `build_ws_dedup_key` → `f"ws:{symbol}:{stream_entry_id}"` (có symbol); test `test_dnse_ws_stream_dedup.py` | PASS |
| B4-2 | Config DB `extra['dnse_ws']`, mặc định tắt; không qua env-file/compose | `dnse_ws_stream.py:44-45` DEFAULTS `enabled=False`; `:109-179` `load_dnse_ws_config()` DB-first qua `get_active_config().extra['dnse_ws']`, env override thứ cấp | PASS |
| B4-3 | Consumer group XGROUP/XREADGROUP/XACK/XAUTOCLAIM; không XREAD+last_id song song | `dnse_ws_stream.py:433-439` `xgroup_create(..., id='0', mkstream=True)`; `:552` `xautoclaim` (+ fallback `:562-567`); `:577` `xreadgroup`; `:611` `xack` sau upsert; không có `.xread(` plain | PASS |
| B4-4 | Dedupe xuyên nguồn prefix `rest:` + overlap đã đo | `tick_dedup.py:64-86` `build_rest_dedup_key` → `f"rest:{digest[:59]}"`; `:125` `assign_rest_dedup_keys`; overlap measured gates.md `ws:...` vs `rest:...` khác key → overlap 1 row/tick | PASS |
| B4-5 | Session gate tự tính, fail-closed, không gọi `_in_trading_session()` | `dnse_ws_stream.py:180-203` `ws_session_window_open` (try/except ⇒ False); `:206-209` `ws_session_allows`; không có `_in_trading_session()` | PASS |
| B4-6 | AC2/AC7 lệnh cụ thể trong evidence; phần live hoãn thứ Hai | gates.md AC bảng + §9 B9 lệnh; tick thực CHƯA CHẠY đã khai | ĐÃ KHAI CHƯA CHẠY |

## 6. Mutation test (tầng thật, bỏ sang khôi phục)

- Mutate `tick_dedup.py:61`: `build_ws_dedup_key` bỏ symbol → `f"ws:{stream_entry_id}"`.
- Chạy `test_dnse_ws_stream_dedup`: `FAILED (failures=2)`:
  - `test_two_symbols_same_entry_id_do_not_collide`: `'ws:1766123456789-0' == 'ws:1766123456789-0'` (va chạm chéo symbol = lỗi mất dữ liệu N1) → ĐỎ
  - `test_ws_key_includes_symbol_and_entry_id`: `'ws:1766123456789-0' != 'ws:VNM:1766123456789-0'` → ĐỎ
- Khôi phục: `git checkout -- tick_dedup.py` (line 61 quay lại gốc).
- Chạy lại: `Ran 8 tests ... OK` (8/8 GREEN).
- Kết quả: mutation bị bắt lỗi đúng; source không còn thay đổi (`git status` sạch). ĐÃ XONG.

## 7. Regression AC10 (subset đã xác định) + manage.py check

- AC10 regression lệnh (plan §8): `market_data.tests.test_vnbroker_realtime_latest ... market_data.tests.test_circuit_v2` — **KHÔNG chạy được local**: SQLite mặc định không hỗ trợ Postgres-only `array_agg` trong migration `identity_access/migrations/9000_auth_user_email_ci_unique.py:60` (`no such function: array_agg`). Hạn chế môi trường, không phải lỗi code.
- Cơ sở VPS (gates.md): `Ran 125 tests in 19.220s — OK (skipped=7) — REMOTE-RC:0`. Không test mới đỏ.
- `manage.py check`: PASS local (0 silenced). `makemigrations --check`: PASS local.
- Đánh giá: phần code mới không làm regression mở rộng.

## 8. Runbook VPS §12.3 (DB tạm RIÊNG, teardown WITH (FORCE))

- VPS `14.225.255.47` KHÔNG tiếp được từ sandbox (không có SSH/được phép) → không chạy được `run_vps_ws0121.sh` red/green, không tạo DB tạm `dnse_ws_0121`/`dnse_ws_0121r`, không teardown `WITH (FORCE)`.
- Cơ sở đã có (gates.md, coder chạy VPS 2026-12-19): RED lúc đầu (lỗi import đã sửa), GREEN 37/37 (`04b592069`), regression 125 OK, manage.py check PASS, makemigrations PASS, settings đã sửa UTF-16LE.
- Item còn lại CHƯA CHẠY (đã khai ở plan §6 + gates.md "Known gaps"): AC2 đơn vị trần, AC3 tick thực, AC9 key runtime, AC11 post-deploy, AC12 guard/retention soak, gap có ngắt thực. Hẹn: thứ Hai 2026-12-21 09:00 ICT (coordinator).
- Teardown: không có container/DB/worktree tạm nào được tạo local → không cần teardown. Trên VPS: chưa chạy → chưa có tài nguyên tạm cần xóa.

## 9. Phân biệt chưa chạy / lỗi hạ tầng

- Không có lỗi quota (không dispatch subagent). Lỗi hạ tầng: VPS `14.225.255.47` KHÔNG tiếp được từ sandbox → tất cả item cần VPS đánh `CHƯA CHẠY` lý do: "không tiếp được VPS staging (runbook §12.3)". Không dùng `|| true` để mười lỗi.

## 10. Verdict (B8, kết luận độc lập, KHÔNG đọc slot kia)

**PASS** — 0 blocker + 0 major trên phần code mới được merge.

- Code mới (3 module + 37 test + dedup/config/session/bridge): tất cả chạy GREEN local, tất cả 6 ràng buộc B4 có ở code (file:line), mutation bắt lỗi đúng, settings/compose sạch, manage.py check PASS.
- Item cần VPS (tick thực, AC2/AC3/AC9/AC11/AC12, regression trên Postgres, DB teardown): `CHƯA CHẠY` đã khai ở plan §6 + gates.md "Known gaps" (thứ Hai 2026-12-21 09:00 ICT). Không là blocker phần code (theo gate: "live thứ Hai CHƯA CHẠY đã khai").
- Bước tiếp theo: B8 auditor còn lại (subq-savant) chốt verdict của mình; coordinator tổng hợp 2 B8 verdict; nếu 0 blocker + 0 major → merge `feat/dnse-ws-realtime-0121` vào `dev` (`--ff-only`), đóng claim/slice, handoff.

## 11. Teardown

- Local: không tạo DB tạm, container, hay file rút gọn ngoài `docs/evidence/dnse-ws-realtime-0121/B8-nemotron.md` (file này). Không cần dọn.
- VPS: chưa chạy → chưa có tài nguyên tạm cần xóa; khi chạy runbook §12.3 sẽ `DROP DATABASE dnse_ws_0121 dnse_ws_0121r WITH (FORCE)` + `docker compose ... down` container tạm.

---
Ghi vào `docs/evidence/dnse-ws-realtime-0121/B8-nemotron.md`. Commit sau: `docs(evidence): B8 verdict DNSE-WS-REALTIME-0121 (nemotron thay thế)`.
