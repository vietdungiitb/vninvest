# Quyết định điều phối — hoàn tất vnsc-coord-template (coordinator, 2026-12-02)

Bối cảnh: adopt v2 xong trên `dev` (PR #711, #712). Slice `coord-ship` đóng 3 việc tồn đọng
(C16 AGENTS.md, plugin global C5b/C8, env openapi VPS). Owner ủy quyền "làm hết" (session này).

## D1 — Plugin write-time (C5b): LOG + tripwire, KHÔNG deny qua execute.before

- Bằng chứng kỹ thuật (docs OpenCode V2 `build/plugins/server`, runtime v2.4.3):
  `ctx.tool.hook("execute.before")` tồn tại và nhận event, nhưng hợp đồng đáp trả
  KHÔNG document cơ chế deny (callback trả về `void`). `throw`/đổi input để chặn là
  hành vi không document — rủi ro brick mọi session > lợi ích (pre-commit đã fail-closed
  và đã chặn thật, vd 3 lần trong slice adopt).
- Quyết định: hook gọi guard thật (`coord-registry` + `coord-guard` của repo), log verdict
  (`deny-list` / `covered + holder` / `unclaimed` / `fail-open`) + probe file; KHÔNG throw,
  KHÔNG mutate input. Tự kiểm chứng: self-test 9/9 PASS (fail-before đỏ 3 case do
  fixture sai đường dẫn, đã sửa → xanh) + live-fire trên `opencode run` fixture
  (`setup called` + `V2 HOOK FIRED: context` + `execute.before ... verdict=unclaimed`).

## D2 — Permission hook (C8): deny HẸP có điều kiện, còn lại allow + log

- V2 document `event.effect = "deny"` + `event.message` — cơ chế deny tồn tại và rõ ràng.
- Chỉ deny khi TẤT CẢ đúng: (a) lệnh chứa `rm -rf`/`rm -r`, (b) chuỗi lệnh chứa protected
  path (từ `coord.json` `vps.protectedPaths`, mặc định `/opt/vninvest`), (c) không có
  `staging-deploy` hold active nào (registry local; remote không check — fail-open nếu
  không đọc được). Mọi trường hợp khác: allow (+ log tripwire khi khớp mẫu).
- KHÔNG deny `git push --no-verify` (là đường thoát hợp lệ của coordinator khi có lý do).
- Bảo vệ thật vẫn ở phía server (user/quyền riêng, F-05) — client chỉ là tripwire.

## D3 — Đăng ký plugin global: tên file `server.js` + khai báo `plugins`

- Quy ước loader V2 (đã kiểm chứng bằng server log runtime v2.4.3): entrypoint là
  `server` (hoặc `index`); file `vnsc-coord.js` KHÔNG được load (0 dòng log cho nó,
  trong khi `server.js` load + hot-reload bình thường). Template sửa:
  `global-plugin/vnsc-coord.js` → `global-plugin/server.js`, INSTALL/README cập nhật
  (copy + thêm `"plugins": ["C:/Users/<you>/.config/opencode/plugins/vnsc-coord"]`
  vào global `opencode.json`).
- Fail-open: ngoài repo adopted (không có `.opencode/coord.json`) plugin im lặng (C3).

## D4 — Env openapi/system-design trên VPS: DỪNG ở SKIP đúng thiết kế

- Đã thử tối đa hợp lý: symlink `python→python3`, pip `dj-database-url/channels/
  channels-redis/pandas/virtualenv`, deploy `tools/opencode-global`, venv đúng spec.
- Chặn cuối: system Django **6.1.2** vs spec dự án `Django>=5.2,<6.0` (admin vỡ);
  venv đầy đủ cần apt dev headers + build toolchain trên staging (vượt giới hạn).
  Gate `openapi-budget` SKIP khi thiếu runtime là hành vi ĐƯỢC THIẾT KẾ (probe
  `import django`), không phải lỗi. Control pristine `origin/dev` FAIL y hệt.
- Full gate VPS cuối: **35 PASS / 1 SKIP / 0 FAIL** → cho phép push. Không bypass.

## D5 — C16 AGENTS.md: đã xong (PR #713), không nhắc `slice:finish`/`coord:sweep`

- Template AGENTS-SNIPPET nhắc 2 script không tồn tại trong bộ 5 script đã adopt ở
  vninvest → section AGENTS.md viết adapt vninvest-thật (4 bước với script đã cài,
  baseBranch `dev`, legacy song song, coord-gates.yml dormant). Không copy mù (L-V02).
