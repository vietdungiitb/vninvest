# VERIFY S7 — Vệ sinh registry (RA-F6 / QĐ-1)

- **Phạm vi:** doc-only. Chỉ đụng `docs/CLAIMS.md`, `docs/MASTER_TRACKING_2026Q4.md`, `docs/evidence/market-data-integrity/D4_D5_VERIFICATION_20261129.md`, `docs/CODE_CHANGE_AUDIT_LEDGER.md` (Entry mới) + file evidence này.
- **Ngày:** 2026-11-30 · **Branch:** `feat/s7-registry` · **Worktree:** `D:/Mujoco Projects/wt/s7-registry` · **Mốc commit:** `39ff1aa68` (claim `in-progress`, **không commit** các thay đổi trong slice này).
- **Cấm:** runtime code, migration, `package.json`, `AGENTS.md`, `.env*`, worktree/main tree khác, `npm/pip install`, Docker/local, staging.

## 1. Phân loại stale — tự kiểm chứng bằng 2 tiêu chí máy (KHÔNG dùng tiến độ)

Quy tắc (khớp `check-multi-agent.mjs` + bài học `uiux-w9-stale-claims`):

1. Đọc bytes `docs/CLAIMS.md` bằng Node `utf8`, `split(/(?<=\n)/)` để giữ nguyên terminator; chỉ xét dòng khớp `^\|\s*`?[a-z0-9_-]+`?\s*\|`.
2. `l.split("|").map(trim)` → `c[2]` = branch (bỏ backtick và ` -> dev`), `c[5]` = status; lấy `c[5].toLowerCase() === "in-progress"`. **Bắt buộc `.map(trim)`** — bỏ trim thì trả về 0 dòng đổi mà vẫn exit 0.
3. **STALE** nếu `git rev-parse --verify refs/remotes/origin/<branch>` thất bại (branch không còn trên remote) **HOẶC** `git merge-base --is-ancestor <sha> origin/dev` exit 0 (đã merge vào dev). Ngược lại **GIỮ NGUYÊN** — branch còn trên remote và chưa merge thì không phải stale dù tiến độ có vẻ "xong".

Lệnh tái tạo: script Node tạm `s7_classify.mjs` dùng `spawnSync("git", ["-C", REPO, ...args])` với `args = ["rev-parse","--verify","refs/remotes/origin/"+branch]` rồi `["merge-base","--is-ancestor",sha,"origin/dev"]`; đếm theo nhãn `MISSING_BRANCH` / `MERGED` / `LIVE`.

### Kết quả thật

| Chỉ số | Giá trị |
|---|---|
| `IN_PROGRESS_EXCL_SELF` | **39** |
| `MISSING_BRANCH` | **12** |
| `MERGED` | **26** |
| `STALE` (12 + 26) | **38** |
| `LIVE` | **1** |

Khớp kỳ vọng audit RA-F6 (39 → 12 mất branch + 26 đã merge = 38 stale, 1 live). Số thô ban đầu là **40** dòng `in-progress`; dòng thứ 40 là **claim của chính slice S7** (`s7-registry`, branch `feat/s7-registry`, dòng 2171) — branch chưa push nên bị tiêu chí 1 phân loại nhầm; **loại khỏi tập stale và giữ nguyên `in-progress`**.

**1 claim live được GIỮ NGUYÊN:** dòng 2022 · agent `stock-slow-load` · branch `docs/allsymbols-close-claims` · SHA `54119a128d5a0794bd35e75cc8a34d7bd94f38a5` — branch còn trên remote VÀ chưa merge vào `origin/dev`.

38 dòng đổi (1-based): `40, 1610, 1616, 1623, 1673, 1679, 1872, 1879, 1883, 1884, 1885, 1887, 1888, 1996, 1999, 2015, 2016, 2019, 2031, 2045, 2068, 2069, 2082, 2103, 2104, 2105, 2106, 2108, 2112, 2114, 2115, 2117, 2120, 2122, 2123, 2124, 2126, 2128`.

Chỉ đổi **1 từ** ở `cell[5]`: `in-progress` → `superseded`. Không xoá dòng, không sửa nội dung khác.

## 2. Kiểm chứng byte-level

- Script `s7_apply.mjs` đọc `Buffer`, giữ nguyên từng terminator, assert `CHANGED_LINES=38`, `SEGMENTS_BEFORE=2171 AFTER=2171`, EOL drift = 0; abort nếu classification lệch `39/12/26/38`.
- Coordinator tự kiểm chứng lại bằng Node byte-level: **2172 → 2172 dòng**, **38 dòng đổi**, **38 status-only**, **0 dòng bad**. (2172 = `split(/\r?\n/)` gồm phần tử rỗng cuối; 2171 segment có terminator — cùng một file, hai cách đếm.)
- `git diff --numstat -- docs/CLAIMS.md` = **`38  38  docs/CLAIMS.md`** (mỗi dòng 1 đổi).

## 3. Các file khác

| File | Thay đổi | numstat |
|---|---|---|
| `docs/CLAIMS.md` | 38 dòng status-only | `38 38` |
| `docs/CODE_CHANGE_AUDIT_LEDGER.md` | Prepend **Entry 749** | `8 0` |
| `docs/MASTER_TRACKING_2026Q4.md` | Thêm 1 dòng snapshot pointer (không xoá mốc `dev @ 91bad0440`) tới `HANDOFF_2026-11-30_SESSION_CLOSE.md` + `PROGRESS_FOLLOWUP_20261130.md` | `1 0` |
| `D4_D5_VERIFICATION_20261129.md` | Thay 1 chuỗi `U+00E2 U+0080 U+0094` (mojibake của em-dash) bằng `U+2014` ở dòng 15 | `1 1` |

**Ledger 749 (transfer số):** `node docs/audit-uiux/scripts/check-ledger-entry.mjs --next-entry` trả **748** lúc đo; coordinator chuyển Entry của slice này sang **749** vì nhánh `docs/independent-audit-followup-1130` đã chiếm 748 (giữ 748 cho audit được ban hành trước). **Giữ nguyên 749**, không đổi lại 748. `check-ledger-entry` sau đó PASS với `max=749`.

⚠ Đường dẫn gate trong brief `packages/web/scripts/check-ledger-entry.mjs` **KHÔNG TỒN TẠI**; dùng đường dẫn thật `docs/audit-uiux/scripts/check-ledger-entry.mjs`.

## 4. Gates — output thật + exit code

Chạy trên worktree `D:/Mujoco Projects/wt/s7-registry`, sau mọi thay đổi, qua Node `spawnSync` (không đọc `$LASTEXITCODE` sau pipeline).

| Gate | Exit | Output (trích nguyên văn) |
|---|---|---|
| `node packages/web/scripts/check-multi-agent.mjs` | **0** | `0 lỗi, 0 trùng số migration — PASS` (296 dòng stdout; phần lớn là warning stale path của các claim cũ khác — chấp nhận theo brief, **0 ERROR**) |
| `node docs/audit-uiux/scripts/check-ledger-entry.mjs` | **0** | `— Ledger Entry — baseline 2026-11-13: 1 so trung, hien tai 352 header / 351 so khac nhau / max=749` / `✓ check-ledger-entry — PASS (0 trung moi; 1 so trung co san van nguyen danh)` |
| `node scripts/normalize-eol.mjs` | **0** | `normalize-eol — OK (4 file thay doi, tat ca khop dang blob goc)` — sau khi chạy `--fix` cho 2 file lệch `HEAD=lf / worktree=crlf` (`MASTER_TRACKING`, `D4_D5...`); numstat không phình |
| `node scripts/check-lessons.mjs` | **0** | `check-lessons: 14 file \| 60/60 lesson \| ... - sach.` |
| `git diff --check` | **0** | không có output (chỉ 3 warning `LF will be replaced by CRLF the next time Git touches it` do `core.autocrlf=true`, không phải lỗi) |

Trước khi `--fix`, `normalize-eol` exit **1** với `2 file lech dang` — đã sửa và kiểm lại numstat không đổi.

## 5. CHƯA CHẠY

- `npx tsc --noEmit`, `npm run build`, `npm run test` / `test:components`, BE test, E2E/Playwright, deploy staging: **CHƯA CHẠY** — slice doc-only, không đụng runtime; quy định repo cấm local Docker và không yêu cầu staging cho slice này. Không suy ra "chắc là được".
- `git commit` / PR: **KHÔNG thực hiện** theo lệnh coordinator (worktree giữ nguyên các thay đổi chưa commit).
- Gate `packages/web/scripts/check-ledger-entry.mjs`: **KHÔNG TỒN TẠI** → đã chạy đường dẫn thật ở mục 4.

## 6. Kết luận

S7 hoàn thành phạm vi doc-only: 38 claim stale bị `superseded` đúng 1 từ, 1 claim live + claim của chính slice được giữ nguyên, tracker có pointer snapshot, encoding D4/D5 sạch, ledger Entry 749. Mọi gate được yêu cầu đều chạy thật và exit 0. Không commit.
