# CODEBASE-VERIFY — Rule 20 cho mọi repo áp dụng template

> BẮT BUỘC trước khi tin báo cáo/handoff/claim của phiên trước, hoặc trước khi quyết định merge/cherry-pick.
> Nguồn gốc: bài học 2026-12-02 tại `vninvestcharts-widget` (agent báo sai "fix chưa vào dev" dù fix đã merge).

## 0. Nguyên tắc

CODEBASE THẬT là SSOT. Handoff/báo cáo/claim cũ chỉ là giả thuyết, không phải bằng chứng.
Mọi khẳng định "ĐÃ xong / CHƯA xong / fix có trong branch" phải tự suy ra lại từ:
git log trên `origin/<branch>` (sau fetch) + diff commit + claim JSON trên origin + source thật.

## 1. Quy trình 7 bước (chạy hết, ghi lệnh + exit)

### Bước 0 — FETCH + SO SÁNH SHA (bắt buộc, làm đầu tiên)

```bash
git fetch origin <branch>
git rev-parse HEAD                 # local đang đứng ở đâu
git rev-parse origin/<branch>      # remote đang ở đâu
git status --short --branch        # behind/ahead bao nhiêu
```

**Cổng:** nếu `HEAD != origin/<branch>` hoặc `behind > 0`, local là **lỗi thời**. Mọi kết luận rút ra từ checkout local hiện tại **KHÔNG có giá trị** — phải đọc từ `origin/<branch>` (`git show origin/<branch>:<path>`) hoặc fetch/reset trước.

> Lỗi thực tế 2026-12-02: agent đọc checkout `edfde346` (behind 131 commit), báo "fix chưa vào dev". Sau fetch, `dev = origin/dev = 8adf821b` và fix đã có từ lâu.

### Bước 1 — GIT LOG TRÊN ORIGIN (không phải local)

```bash
git log --oneline origin/<branch> --grep "<TÊN_SLICE|TÊN_FIX>"
```

Xác nhận commit tồn tại **trên origin**, không chỉ trong object database local (`git log --all` có thể thấy commit rơi rụng chưa merge/push).

### Bước 2 — DIFF COMMIT THỰTẾ

```bash
git show <SHA> --stat
```

Phân biệt: commit đổi **code nguồn** (`.ts/.tsx/.cjs`) hay chỉ **docs/claim**. Docs sửa không chứng minh code đã fix. Đọc diff của file nguồn (`git show <SHA> -- path/to/file.ts`), không tin message commit.

### Bước 3 — XÁC NHẬN FIX NẰM TRONG BRANCH ĐÍCH (merge-base)

```bash
git merge-base --is-ancestor <SHA> origin/<branch>; echo $?
# exit 0 = fix ĐÃ có trong origin/<branch>; exit 1 = CHƯA có
```

Bước này quan trọng hơn Bước 1: commit có thể tồn tại (trong `--all`) nhưng chưa merge vào branch đích. Chỉ `merge-base --is-ancestor` trả lời dứt khoát câu hỏi "có trong dev chưa".

### Bước 4 — CLAIM STATUS TRÊN ORIGIN

```bash
git show origin/<branch>:docs/claims/<ID>.json
```

Kiểm tra `"status": "done"` / `"in-progress"`, kèm `heartbeat`, `ttlMinutes`. Claim stale/quá TTL không tính active. Không đọc file claim trên disk nếu disk lỗi thời (xem Bước 0).

### Bước 5 — ĐỌC SOURCE THẬT

Mở file nguồn liên quan từ `origin/<branch>` (hoặc working tree đã sync). Kiểm tra:
- hàm/symbol fix có hiện diện không (grep tên hàm cụ thể, không tin comment);
- test còn `describe.skip` / `it.skip` không (skip = chưa đóng);
- đoạn code đúng là đoạn commit fix mô tả (không phải fix khác trùng tên).

### Bước 6 — SỐ LIỆU GẮN COMMIT + LỆNH TÁI TẠO

Mọi con số (pass/fail, tỷ lệ parity, mismatch, cells) phải kèm:
- commit SHA cụ thể đã chạy;
- timestamp;
- lệnh copy-paste tái tạo.

KHÔNG tái dùng số từ handoff/evidence cũ nếu chưa chạy lại trên commit hiện tại. Phân biệt **measurement tier** (vd: foundation scaffold vs oracle thật) — số của tier này không áp cho tier kia.

### Bước 7 — DỪNG TRƯỚC KHI CAN THIỆP (chống cherry-pick/merge thừa)

Nếu Bước 3 cho `exit 0` (fix đã có trong branch đích): **DỪNG**. Không cherry-pick, không merge, không tạo slice/claim/worktree mới. Việc can thiệp thừa tạo ra artifact mồ côi (worktree, branch, claim, `.planning/current` pointer) phải dọn sạch:

```bash
git worktree remove <wt> --force
git branch -D <branch-thua>
# xoá claim thừa + reset .planning/current pointer
```

Nếu đã lỡ tạo artifact, dọn trước khi báo cáo. Ghi rõ trong báo cáo các artifact đã dọn.

## 2. Ví dụ thật (2026-12-02, vninvestcharts-widget)

| Bước | Giá trị thực tế |
|------|-----------------|
| Handoff cũ ghi | "B2 custom median BLOCKED, fix chưa vào dev" |
| Bước 0 sau fetch | `dev = origin/dev = 8adf821b`, local checkout cũ `edfde346` behind 131 commit |
| Bước 1 | `git log origin/dev --grep "UDF isolation"` → `9f2577f3 ...` |
| Bước 2 | `git show 819642b3 --stat` → đổi `pineUdfBlock.ts`, `pineConstants.ts`, `compile.ts` (code thật, không chỉ docs) |
| Bước 3 | `git merge-base --is-ancestor 819642b3 origin/dev` → exit 0 (fix ĐÃ có, merge qua PR #192 `8b85d4df`) |
| Bước 4 | `git show origin/dev:docs/claims/PINE-PARITY-B1-CUSTOM-MEDIAN-1129.json` → `"status": "done"` |
| Bước 5 | `pineConstants.ts:322` có `getScopeIfState`; `pineUdfBlock.ts:40-79` có `copySeries/persistVarState` |
| Bước 6 | 24/24 script, tail `652,285/652,285`, mismatch 0 — gắn commit `8adf821b` + lệnh `run-broad-oracle.cjs` |
| Bước 7 | Không cần merge; dọn worktree/branch/claim thừa đã tạo |

**Kết luận đúng:** fix đã có trên `dev`; agent báo sai vì đọc checkout local lỗi thời thay vì fetch `origin/dev`.

## 3. Tích hợp

- Copy file này vào `<repo>/docs/CODEBASE-VERIFY.md` khi adopt template.
- `AGENT-PROMPT.md`: thêm bước verify codebase trước khi tin báo cáo.
- `CHECKLIST.md`: thêm cổng C10/C11/C12 (xem file đó).
- Mọi re-audit/handoff-close phải chạy lại 7 bước và ghi lệnh + exit.

## 4. CHƯA CHẠY là hợp lệ

Nếu một bước không chạy được (thiếu credential, repo không có origin, v.v.), ghi `CHƯA CHẠY` + lý do + lệnh tái tạo. Cấm suy diễn PASS.
