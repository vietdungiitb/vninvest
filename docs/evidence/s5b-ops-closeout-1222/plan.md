# PLAN — S5B-OPS-CLOSEOUT-1222 (Slice 5: Ops Security & Đóng Master Plan chính thức)

- **coordinator:** `opencode-go/muse-ember-1.1#max`
- **planner:** `opencode/hy4-flash-free#high`
- **coder (dự kiến sau B3):** `opencode-go/beam-contributor#max` (đã probe OK)
- **auditors B3/B8 (đúng 2 slot độc lập):** `opencode/deepseek-v4.1-flash-free#max`, `opencode/mimo-v2.6-flash-free` (`highest-variant: none-available` nếu slot này không liệt kê variant; coordinator khai báo xác nhận trước khi dispatch; cả hai khác coordinator/planner/coder)
- **Ngày lập:** 2026-12-24 · **Repo:** `vninvest` · **Base:** `origin/dev @ de9de73294b3c1e1be024be0e79e5478055c8759`
- **Worktree / branch:** `D:\Mujoco Projects\wt\vninvest-s5b-closeout-1222` / `feat/s5b-ops-closeout-1222` · Claim `S5B-OPS-CLOSEOUT-1222` agent `s5b-ops-closeout-1222` (in-progress)
- **Loại slice:** DOC-ONLY (0 dòng source). Mọi số liệu đầu vào đã đo thật bởi coordinator 2026-12-24; **planner/coder KHÔNG đo lại VPS, KHÔNG thao tác VPS**.

## EVIDENCE-START (bắt buộc)

1. **Baseline đo thật + lệnh tái hiện:**
   - Ledger `docs/CODE_CHANGE_AUDIT_LEDGER.md`: 392 heading `^## Entry`, min 384, **max 785**; trùng `782` (dòng 8, 30), `780` (15, 60), `776` (23, 89), `386` (3698, 3765 — pre-existing ngoài vùng head); `766` lệch vị trí tại dòng 119 giữa `773` (110) và `772` (128). Lệnh: `Select-String -Path docs\CODE_CHANGE_AUDIT_LEDGER.md -Pattern '^## Entry (\d+)' | ForEach-Object { [int]$_.Matches[0].Groups[1].Value }` rồi group/đếm.
   - Telemetry `ws_auth` đo 2026-12-24 ~16:18 ICT trên Redis db3 key thật `core:1:metrics:ws_auth:{ws|sse}:method:{ticket|token}:YYYYMMDD` (TTL ~14d): `ws ticket 20261222=39, 20261223=69, 20261224=4`; `ws token`, `sse ticket`, `sse token` mọi ngày 20–24 **không có key (=0)**; 20–21 không có key nào. Lệnh tái hiện hằng ngày (chỉ đọc, không in secret): xem Task 3 / Handoff mục (b).
   - Pepper rotation **đã bắt đầu thật** `2026-12-24T16:20:39+07:00` trên staging: backup `compose.staging.env.bak-20261224-pepper`, pepper mới len 96 (không ghi giá trị), `PREVIOUS`=giá trị cũ, recreate 5 core service; verify `SET / DIFFERENT / len(_pat_peppers())=2`; PAT tạm verify current PASS, previous PASS + rehash sang current PASS, `pat:pepper_legacy_verified=1`, PAT tạm đã xóa. Dormant baseline tại `ROTATION_START` = **5** (id 275, 999, 1067, 2873, 2874). `WS_ALLOW_QUERY_TOKEN_COMPAT=true` (`len=4` trong container; env file chưa có dòng override).
2. **Critical property:** `waived: <lý do>` — slice không sửa source/runtime logic nên không có critical property logic cần planted-bug test. **Bất biến tài liệu thay thế (bắt buộc):** (i) không xóa nội dung Entry nào, chỉ đổi heading/thứ tự + tối đa 1 dòng ánh xạ số cũ→mới; (ii) heading `## Entry <n>` duy nhất trong vùng `n >= 766`, thứ tự giảm dần; (iii) giữ nguyên số được tài liệu ngoài trích dẫn `776=S7`, `780=live-fix-1`, `782=S9`; (iv) 0 giá trị pepper/token/Blob `vni1.*` trong mọi file mới/sửa; (v) không tuyên bố `DEC-02 ĐẠT` hay `Master Plan CLOSED` khi chưa đủ điều kiện.
3. **Vị trí verify-ledger / gates của slice:** `docs/CODE_CHANGE_AUDIT_LEDGER.md` **Entry 787** (số mới cấp bởi plan này); `docs/evidence/s5b-ops-closeout-1222/gates.md`; handoff `docs/handoffs/HANDOFF_2026-12-24_S5B-OPS-CLOSEOUT-1222.md`; runbook `docs/evidence/credential-hardening-0122/pepper-rotation-runbook.md`; báo cáo `docs/handoffs/MASTER_PLAN_FINAL_REPORT_2026-12-22.md`; văn bản audit `docs/handoffs/HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md`.

---

## 1. Đầu vào & nguồn sự thật (không đo lại trong slice này)

| Nguồn | Nội dung đã xác minh | Ghi chú |
|---|---|---|
| `docs/handoffs/HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md` | §0 dòng 13–22, `CONTRA-7` dòng 34, `DEC-02` dòng 54, `DEC-03` dòng 55, `DEC-04` dòng 56, `DEC-05` dòng 57, §4 Slice 5 dòng 246–268, §5 điều kiện 1–7 dòng 271–281, §6 dòng 284–289 | 2 file handoff untracked có sẵn trong worktree; **không commit** file audit trong lần commit plan này |
| `docs/handoffs/MASTER_PLAN_FINAL_REPORT_2026-12-22.md` | Bản nháp 111 dòng, nhiều số liệu lỗi thời (xem §2 dưới) | Coder cập nhật tại Task 4 |
| `docs/evidence/credential-hardening-0122/pepper-rotation-runbook.md` | 56 dòng; `ROTATION_START` dòng 7 = mẫu cũ `2026-12-20T14:00:00+07:00`; `THRESHOLD` dòng 10 = `${WS_AUTH_DAILY_MIN_SUCCESS:-10}` mẫu cũ; dòng 3 ghi `CHƯA CHẠY THỰC TẾ` | Coder cập nhật tại Task 2 |
| Coordinator đo 2026-12-24 (telemetry + pepper) | Số liệu ở EVIDENCE-START, §3, §4 | Không re-measure VPS; chỉ ghi evidence |

## 2. Bản đồ ledger THẬT trên `origin/dev` và điểm CHƯA XÁC MINH trong văn bản audit

### 2.1. Bảng trùng/lệch thực tế (`grep '^## Entry'`)

| Heading hiện tại (`file:line`) | Nội dung | Trích dẫn ngoài | Quyết định xử lý | Số cuối | Ghi chú ánh xạ bắt buộc |
|---|---|---|---|---|---|
| `## Entry 785` (1) | `DNSE-LIVE-SOAK-1224` Slice 2 | `HANDOFF_2026-12-24_DNSE-LIVE-SOAK-1224.md:5` | Giữ nguyên, vị trí dưới entry mới | `785` | — |
| `## Entry 782` (8) + `## Entry 782` (30) | Cùng slice `S9-QUEUE-ALLOWLIST-REROUTE-1222` (bản 23/12 chi tiết gates + bản 22/12 có PR #750 `810db78ce`/deploy) | `HANDOFF_2026-12-22_S9-QUEUE-ALLOWLIST-REROUTE-1222.md:5`; `HANDOFF_2026-12-24_DNSE-LIVE-SOAK-1224.md:12` | **Gộp thành một Entry 782** (giữ số để bảo toàn trích dẫn), đặt sau `783`; hợp nhất toàn bộ chi tiết của 2 bản (plan `@9f78241ed`, B4, RED/GREEN/mutation, PR #750, deploy, AC6 treo) — **0 nội dung bị xóa** | `782` | `> Gộp 2 bản Entry 782 trùng (cùng Slice 3 / S9-QUEUE-ALLOWLIST-REROUTE-1222); giữ số 782.` |
| `## Entry 780` (15) | `DNSE-WS-LIVE-FIX-1221 live-fix-2` — XADD tick mang `source/leader_fence` | Không có trích dẫn ngoài trực tiếp số 780 cho bản này | **Đổi số sang `786`** (số mới chưa dùng, cao nhất kế tiếp sau 785), đặt ngay dưới entry mới của slice này | `786` | `> Ánh xạ: Entry 780 (live-fix-2, 2026-12-22) → Entry 786; giữ 780 cho live-fix-1 để bảo toàn trích dẫn PR #747.` |
| `## Entry 776` (23) + `## Entry 776` (89) | Cùng slice `DEPTH-CHART-0122` (S7), bản dài có plan `@999ce507e`/B4/gates 68 test + bản ngắn có B8/PR #742 `1d57e8fb6`/deploy | `MASTER_PLAN_FINAL_REPORT_2026-12-22.md:43`; `HANDOFF_2026-12-19_DEPTH-CHART-0122.md:5` | **Gộp thành một Entry 776** tại vị trí chuẩn sau `777`; hợp nhất toàn bộ chi tiết 2 bản | `776` | `> Gộp 2 bản Entry 776 trùng (cùng S7 / DEPTH-CHART-0122); giữ số 776 (PR #742).` |
| `## Entry 780` (60) | `DNSE-WS-LIVE-FIX-1221` live-fix-1 — bridge expire 10s + mapping + source | `MASTER_PLAN_FINAL_REPORT_2026-12-22.md:64`; `HANDOFF_2026-12-22_DNSE-WS-LIVE-FIX-1221.md:5` | Giữ nguyên `780`, đặt sau `781` | `780` | — |
| `## Entry 766` (119) | `INTRADAY-VCI-FIRST-1216` | `HANDOFF_2026-12-17_INTRADAY-VCI-FIRST-1216.md:8`; `docs/evidence/intraday-dnse-rt-1217/B3_RT_subq-go.md:47` | **Chỉ chuyển vị trí** từ giữa `773`/`772` sang giữa `767` và `765`; giữ nguyên số và nội dung | `766` | — |
| *(mới)* | `S5B-OPS-CLOSEOUT-1222` Slice 5 closeout | — | **Cấp số mới `787`**, đặt dòng 1 | `787` | — |
| `## Entry 386` (3698, 3765) | VNBroker console vòng 2 / B-1..B-6 | N/A | **KHÔNG ĐỤNG** (pre-existing ngoài vùng head ≥766); ghi rõ trong `gates.md` là duplicate đã biết để slice sau xử lý, không tuyên bố "0 duplicate toàn file" | `386` ×2 | — |

**Số mới được cấp:** `786` = live-fix-2 (tách khỏi `780`), `787` = entry của `S5B-OPS-CLOSEOUT-1222`. `788+` để dành. Không tái sử dụng `781` (đã thuộc `DNSE-WS-PROVENANCE-FIX-1222`, Slice 1).

**Thứ tự head bắt buộc sau sửa ( Nghiêm ngặt giảm dần, không trùng):** `787, 786, 785, 784, 783, 782, 781, 780, 779, 778, 777, 776, 775, 774, 773, 772, 771, 770, 769, 768, 767, 766, 765, ...`. Lưu ý: toàn file có out-of-order lịch sử từ `Entry 733` (dòng 346) trở xuống → **cổng chỉ kiểm vùng `n >= 766`**, không đòi hỏi sắp xếp lại toàn lịch sử 392 entry.

### 2.2. Điểm CHƯA XÁC MINH / mâu thuẫn giữa văn bản audit & repo thật (coder phải ghi vào `gates.md`)

| Văn bản audit / nháp `file:line` | Nêu | Sự thật trên `origin/dev` / đo 24/12 | Hệ quả cho plan |
|---|---|---|---|
| Audit `:22`, `:34` | Trùng `780`×2, `776`×2, lệch `766`; ngụ ý chỉ 3 lỗi | Còn trùng **`782`×2** (dòng 8, 30) và **`386`×2** (3698, 3765); max heading = **785** | Bổ sung `782` vào phạm vi sửa; ghi `386` là pre-existing ngoài scope |
| Audit `:265` | `live-fix-2 → Entry 781`, `live-fix-1 → 780` | `Entry 781` **đã có** (`DNSE-WS-PROVENANCE-FIX-1222`, dòng 52) | Cấp `786` cho live-fix-2; văn bản audit ghi nhận là proposal lỗi thời, không sửa văn bản audit |
| Audit `:7`, FINAL_REPORT `:106` | Ledger "Entry 768–780" | Đã có `781–785` | Cập nhật FINAL_REPORT §7 thành vùng `766–787` |
| Audit `:280` (điều kiện 6) | Gỡ `PREVIOUS` khi `dormant == 0` | Coordinator 24/12 quyết định **giữ PREVIOUS qua soak ≥7 ngày (≥2026-12-31) HOẶC dormant==0**, và revoke tường minh dormant nội bộ còn lại trước khi gỡ | Runbook + gates + handoff ghi quyết định mới; **không gỡ PREVIOUS hôm nay** |
| FINAL_REPORT nháp `:40`, `:66` | "đã verify lại live 22/12: 2.585 tick `dnse_ws`" | `CONTRA-1` (:28) bác: nhãn giả từ REST cache-miss; Entry 781 dọn 287 row trùng, 2.298 row còn lại vẫn ô nhiễm | FINAL_REPORT sửa thành trung thực: không dùng 2.585 làm bằng chứng AC3; AC3 sạch chứng minh bởi Entry 785 (24/12, 146.439 tick thật, dedup=0) |
| FINAL_REPORT nháp `:49`, `:55`, `:92`, `:96–:100` | FE slice chưa mở; allowlist 49; AC2/AC12 soak treo; ngưỡng chốt sau | DEC-01 = 24 task (Entry 782); DEC-03 = 5/20; AC2/AC12/AC9/AC10/CONTRA-5 đã đóng Entry 785; Slice 4A ship Entry 784 (4B cần đối chiếu repo widget) | Cập nhật toàn bộ mục này; không kế thừa số liệu cũ |
| Audit `:21` | Compose thiếu `DEPTH_CHART_*` / `QUEUE_ROUTING_SPLIT_ENABLED` | Đã sửa ở Slice 1 (Entry 781, compose `4c429e5a2`) | Không lặp lại như việc cần làm |
---

## 3. Task list cho coder `opencode-go/beam-contributor#max` (theo thứ tự)

> **Quy tắc chung:** docs-only, không `src/**`, không chạy VPS, không in giá trị pepper/token. Mọi verify chỉ in số lượng/đếm. Trước mỗi task: `git status --short` phải thấy đúng 2 file untracked có sẵn (`HANDOFF_DNSE_MASTER_PLAN_AUDIT_...md`, `MASTER_PLAN_FINAL_REPORT_2026-12-22.md`) và không có thay đổi source. `git diff --numstat` sau mỗi task để chắc không đổi line-ending hàng loạt.

### Task 1 — Sửa `docs/CODE_CHANGE_AUDIT_LEDGER.md` (CONTRA-7 + Entry 787)

- **File chạm:** `docs/CODE_CHANGE_AUDIT_LEDGER.md` (duy nhất).
- **Given:**.head hiện tại có `782`×2, `780`×2, `776`×2, `766` lệch giữa `773`/`772`; max 785.
- **When:** Áp dụng đúng bảng §2.1: gộp `776`→1 entry giữ số `776`; gộp `782`→1 entry giữ số `782`; đổi `live-fix-2` từ `780`→`786` với 1 dòng ánh xạ; giữ `live-fix-1`=`780`; chuyển `766` sang giữa `767` và `765`; thêm `## Entry 787: S5B-OPS-CLOSEOUT-1222 ...` ở dòng 1.
- **Then:** Vùng `n >= 766` có 22 heading duy nhất giảm dần `787..766`, 0 nội dung Entry bị xóa (chỉ gộp bản trùng + đổi heading/thứ tự + dòng ánh xạ), Entry 787 khai báo roles/coordinator/planner/coder/auditors, nội dung doc-only, DEC-02 `CHƯA ĐẠT`, pepper rotation `ĐÃ BẮT ĐẦU / chờ soak`, 7 điều kiện đóng chưa đầy đủ, không tuyên bố CLOSED.
- **Lệnh verify:**
```powershell
$nums = Select-String -Path 'docs\CODE_CHANGE_AUDIT_LEDGER.md' -Pattern '^## Entry (\d+)' | ForEach-Object { [int]$_.Matches[0].Groups[1].Value }
$head = @($nums | Where-Object { $_ -ge 766 })
$dups = @($head | Group-Object | Where-Object Count -gt 1)
$desc = ($head -join ',') -eq (($head | Sort-Object -Descending) -join ',')
"head=$($head.Count) unique=$($head.Count - $dups.Count) descending=$desc max=$($nums | Measure-Object -Maximum).Maximum"
# Kỳ vọng: head=22 unique=22 descending=True max=787
git diff --numstat docs/CODE_CHANGE_AUDIT_LEDGER.md
Select-String -Path 'docs\CODE_CHANGE_AUDIT_LEDGER.md' -Pattern '^## Entry (776|780|782|786|787):' | ForEach-Object { "$($_.LineNumber): $($_.Line)" }
# Bảo toàn UNION khi gộp 776/782: đọc block từ dòng '^## Entry <n>:' đến dòng '^## Entry ' tiếp theo
$l = Get-Content 'docs\CODE_CHANGE_AUDIT_LEDGER.md'
function Get-EntryBlock([int]$n) {
  $s = ($l | Select-String -Pattern "^## Entry $n:" | Select-Object -First 1).LineNumber - 1
  $e = ($l | Select-String -Pattern '^## Entry ' | Where-Object { $_.LineNumber -gt $s + 1 } | Select-Object -First 1).LineNumber - 1
  return ($l[$s..($e - 1)] -join "`n")
}
$b782 = Get-EntryBlock 782; $b776 = Get-EntryBlock 776
"e782_plan=$(@([regex]::Matches($b782,'9f78241ed')).Count) e782_pr=$(@([regex]::Matches($b782,'810db78ce')).Count)"   # >=1, >=1
"e776_plan=$(@([regex]::Matches($b776,'999ce507e')).Count) e776_pr=$(@([regex]::Matches($b776,'1d57e8fb6')).Count)"   # >=1, >=1
```
- **Bổ sung nội dung Entry 787 (tóm tắt bắt buộc):** `Slice/Branch: S5B-OPS-CLOSEOUT-1222 / feat/s5b-ops-closeout-1222 từ origin/dev @ de9de7329`, roles theo header plan, SCAN `docs` + runbook `DEC-03` + gates telemetry + FINAL_REPORT + handoff; `CHƯA CHẠY / KHÔNG LÀM`: không sửa source, không gỡ `CORE_PAT_PEPPER_PREVIOUS`, không đặt `WS_ALLOW_QUERY_TOKEN_COMPAT=false`, không revoke PAT, không thao tác VPS; DEC-02 CHƯA ĐẠT (0 ngày liên tiếp), pepper rotation bắt đầu `2026-12-24T16:20:39+07:00` chờ soak ≥31/12 hoặc dormant==0; Entry 386 duplicate là pre-existing ngoài scope.

### Task 2 — Sửa `docs/evidence/credential-hardening-0122/pepper-rotation-runbook.md` (DEC-03 / CONTRA-4)

- **File chạm:** `docs/evidence/credential-hardening-0122/pepper-rotation-runbook.md` (duy nhất).
- **Given:** dòng 3 ghi `CHƯA CHẠY THỰC TẾ`; dòng 7 `ROTATION_START="2026-12-20T14:00:00+07:00"`; dòng 10 `THRESHOLD="${WS_AUTH_DAILY_MIN_SUCCESS:-10}"` (mẫu cũ, sai DEC-03); không có snippet AC4 7 ngày.
- **When:** Cập nhật đúng các mục dưới, **không in/ghi bất kỳ giá trị pepper hay token thật**:
  1. Dòng 3: đổi trạng thái thành `ĐÃ BẮT ĐẦU ROTATION THẬT 2026-12-24T16:20:39+07:00; chờ soak, CHƯA GỠ PREVIOUS. Không in giá trị pepper/token...`.
  2. Dòng 7: `export ROTATION_START="2026-12-24T16:20:39+07:00"   # ISO8601 ICT, mốc rotation thật`.
  3. Dòng 10: thay mẫu cũ bằng **ngưỡng DEC-03 nguyên văn**, **một nguồn ngưỡng duy nhất** (không tạo alias/biến trùng): `export STAGING_WS_AUTH_DAILY_MIN_SUCCESS=5   # DEC-03 staging: ws>=3 VA sse>=2 (tong >=5/ngay)` và `export PROD_WS_AUTH_DAILY_MIN_SUCCESS=20   # DEC-03 prod: ws>=10 VA sse>=10 (tong >=20/ngay)`. Xóa hoàn toàn `THRESHOLD="${WS_AUTH_DAILY_MIN_SUCCESS:-10}"`; **không** định nghĩa lại `THRESHOLD` hay `WS_AUTH_DAILY_MIN_SUCCESS` ở dòng khác để tránh hai nguồn ngưỡng mâu thuẫn.
  4. Thêm mục **"Ngưỡng chính thức DEC-03 (nguyên văn từ văn bản audit :55)"**: trích nguyên văn `**Staging = 5/ngày (bắt buộc ws >= 3 VÀ sse >= 2). Production = 20/ngày (bắt buộc ws >= 10 VÀ sse >= 10). Bổ sung script kiểm AC4 dùng đúng key thật vào docs/evidence/credential-hardening-0122/pepper-rotation-runbook.md (Slice 5).**` kèm link audit.
  5. Thêm mục **"AC4 — script kiểm 7 ngày liên tiếp (key thật, TZ ICT)"** với snippet (chỉ đọc, không in secret):
```bash
# Key thật theo identity_access/ws_auth_metrics.py (timezone.localdate() = Asia/Ho_Chi_Minh, TTL ~14d)
# Ngưỡng lấy từ $STAGING_WS_AUTH_DAILY_MIN_SUCCESS (=5) / prod $PROD_WS_AUTH_DAILY_MIN_SUCCESS (=20), DEC-03; không định nghĩa lại THRESHOLD
# Ngày hợp lệ (DEC-02 + DEC-03 staging): ws_token==0 AND sse_token==0 AND ws_ticket>=3 AND sse_ticket>=2
export TZ=Asia/Ho_Chi_Minh
for d in $(seq 0 6); do
  DAY=$(date -d "-$d day" +%Y%m%d)
  WT=$(docker exec vninvest-core-redis redis-cli -n 3 GET "core:1:metrics:ws_auth:ws:method:ticket:$DAY" || true)
  WK=$(docker exec vninvest-core-redis redis-cli -n 3 GET "core:1:metrics:ws_auth:ws:method:token:$DAY" || true)
  ST=$(docker exec vninvest-core-redis redis-cli -n 3 GET "core:1:metrics:ws_auth:sse:method:ticket:$DAY" || true)
  SK=$(docker exec vninvest-core-redis redis-cli -n 3 GET "core:1:metrics:ws_auth:sse:method:token:$DAY" || true)
  echo "$DAY ws(ticket=${WT:-0},token=${WK:-0}) sse(ticket=${ST:-0},token=${SK:-0})"
done
```
     Kèm **lưu ý bắt buộc**: `date -u` KHÔNG dùng vì key theo `timezone.localdate()` = `Asia/Ho_Chi_Minh`; chạy `TZ=Asia/Ho_Chi_Minh` (audit :262). Không có key = 0; SSE có 4 call-site instrumentation thật (`signal_intelligence/views.py:857` + `service_ops/views/{signals,overview,dataops}_stream.py`), nên `sse=0` là thật (không có viewer SSE/staging), không phải thiếu instrument.
  6. Thêm mục **"Ghi nhận rotation thật 2026-12-24"**: backup `compose.staging.env.bak-20261224-pepper`; sinh pepper mới trên VPS len 96 (không ghi giá trị); `CORE_PAT_PEPPER_PREVIOUS`=giá trị cũ; recreate 5 core service; verify `SET` cho 2 pepper, `DIFFERENT`, `len(_pat_peppers())=2`; PAT tạm verify current PASS / previous PASS + rehash sang current PASS, `core:1:metrics:pat:pepper_legacy_verified=1`, PAT tạm đã xóa; dormant baseline tại `ROTATION_START` = **5** (id 275 `personal:vninivestchart` never-used/no-expiry; 999 `charts-demo-public-data` used 2026-11-19/no-expiry; 1067 `charts-demo-ws-20261120` last_used 2026-12-24 14:00 ICT/expires 2027-11-20; 2873+2874 `login:testuser` created 2026-12-24/expires 2026-12-25 03:27 ICT); `2553/2558` PAT `status=active` thực chất đã hết hạn. **Quyết định vận hành:** KHÔNG revoke hôm nay; giữ `CORE_PAT_PEPPER_PREVIOUS` qua soak ≥7 ngày tới **≥2026-12-31** HOẶC dormant==0; gỡ `PREVIOUS` tại mốc đó **sau khi revoke tường minh các dormant nội bộ còn lại nếu cần** và verify `len(_pat_peppers())==1`; giữ nguyên 8 bước gốc, bước 7 dormant check giữ nguyên query read-only.
- **Then:** 0 cụm `:-10`, đủ ngưỡng DEC-03 + AC4 snippet + mốc rotation + điều kiện gỡ PREVIOUS; 0 secret value.
- **Lệnh verify:**
```powershell
$f = 'docs\evidence\credential-hardening-0122\pepper-rotation-runbook.md'
"old_threshold=$(@(Select-String -Path $f -Pattern 'WS_AUTH_DAILY_MIN_SUCCESS:-10|export THRESHOLD=').Count)" # 0
"single_source=$(@(Select-String -Path $f -Pattern 'STAGING_WS_AUTH_DAILY_MIN_SUCCESS=5').Count)"   # 1
"dec03=$(@(Select-String -Path $f -Pattern 'ws >= 3|sse >= 2|ws >= 10|sse >= 10').Count)"           # >=4
"ac4_keys=$(@(Select-String -Path $f -Pattern 'core:1:metrics:ws_auth:ws:method:ticket').Count)"     # >=1
"tz=$(@(Select-String -Path $f -Pattern 'TZ=Asia/Ho_Chi_Minh').Count)"                              # >=1
"rotation_ts=$(@(Select-String -Path $f -Pattern '2026-12-24T16:20:39\+07:00').Count)"              # >=1
"prepop=$(@(Select-String -Path $f -Pattern '2026-12-31').Count)"                                   # >=1
```

### Task 3 — Tạo `docs/evidence/s5b-ops-closeout-1222/gates.md` (mới)

- **File chạm:** `docs/evidence/s5b-ops-closeout-1222/gates.md`.
- **Given:** Số liệu telemetry 20–24/12 và rotation 24/12 do coordinator đo thật (EVIDENCE-START); audit §5 7 điều kiện.
- **When:** Ghi đủ các bảng/kết luận sau (không tuyên bố CLOSED):
  1. **Bảng telemetry `ws_auth` 20–24/12** (key thật, Redis db3, TTL ~14d, đo ~16:18 ICT 24/12): **đúng 5 dòng ngày, định dạng cột cố định `| YYYY-MM-DD | ws_ticket | ws_token | sse_ticket | sse_token | hợp lệ? |`**: `| 2026-12-20 | 0 | 0 | 0 | 0 | KHÔNG |`; `| 2026-12-21 | 0 | 0 | 0 | 0 | KHÔNG |`; `| 2026-12-22 | 39 | 0 | 0 | 0 | KHÔNG |`; `| 2026-12-23 | 69 | 0 | 0 | 0 | KHÔNG |`; `| 2026-12-24 | 4 | 0 | 0 | 0 | KHÔNG |`. Ghi chú: 20–21 và mọi ô token/sse không có key = 0; `22` KHÔNG vì `sse<2`; SSE có 4 call-site record thật (`signal_intelligence/views.py:857`, `service_ops/views/{signals,overview,dataops}_stream.py`) ⇒ `sse=0` phản ánh thật không có viewer SSE trên staging, **không phải thiếu instrumentation**.
  2. **Cổng DEC-02 = CHƯA ĐẠT**: ngày hợp lệ theo `token==0 ∧ ws_ticket>=3 ∧ sse_ticket>=2` (DEC-03 staging) = **0 ngày liên tiếp** (yêu cầu 7 ngày liên tiếp); `WS_ALLOW_QUERY_TOKEN_COMPAT` giữ **true** (len=4 trong container, env file chưa có dòng override); **đặt false sớm nhất sau 7 ngày hợp lệ liên tiếp** + đủ 3 cổng AND của DEC-02 (cả 2 slice FE/Mobile ship).
  3. **Pepper rotation = ĐÃ BẮT ĐẦU / chờ soak**: `2026-12-24T16:20:39+07:00`, các kết quả verify đếm theo số (len 96, SET/DIFFERENT, `len(_pat_peppers())=2`, current PASS / previous PASS + rehash PASS, legacy metric=1, PAT tạm đã xóa), dormant baseline 5, không revoke hôm nay, giữ `PREVIOUS` tới **≥2026-12-31** hoặc `dormant==0`, gỡ sau revoke tường minh dormant nội bộ còn lại. Không in giá trị pepper.
  4. **Bảng 7 điều kiện đóng master plan (audit §5 :271–281)** với trạng thái từng điều kiện kèm bằng chứng:
     | # | Điều kiện | Trạng thái | Bằng chứng / lý do |
     |---|---|---|---|
     | 1 | Provenance & Dedup sạch (Slice 1) | **PASS** | Entry 781 / PR #748 (`15ab612f0` + compose `4c429e5a2`): gỡ nhãn giả, RED→GREEN 9/9 + regression 125, mutation đỏ, xóa 287 row trùng, dọn 25.131 consumer; env trong container đúng mẫu. Lưu ý: 2.298 dòng `dnse_ws` ngày 22/12 còn lại sau dọn vẫn mang nhãn ô nhiễm theo CONTRA-1 → **KHÔNG dùng làm bằng chứng AC3** (Entry 781). |
     | 2 | WS Live thật & Soak (Slice 2) | **PASS** | Entry 785 / `docs/evidence/dnse-live-soak-1224/gates.md`: `frames_trade` +147992, 146.439 tick `dnse_ws`/VN30, dedup=0, AC2 `subscriptions_max=100`, AC12 soak trọn phiên, AC10 p95 0,447ms |
     | 3 | Depth Chart AC9 (Slice 2) | **PASS** | Entry 785: `DEPTH_CHART_WS_ENABLED=true`, khớp hash trong phiên, fail-closed ngoài phiên |
     | 4 | Backfill 14–18/12 SSOT & Enrichment | **PASS** | Entry 785 / CONTRA-5 đóng: SQL SSOT 304827/294875/323096/306268(+17)/342202(+1); bars 1H đủ 5 ngày; whale 1579/1359/1396/1110/1613; facts 4111/4274 cặp, 163 cặp thiếu đã liệt kê (lớp skip của `session_facts_engine`) |
     | 5 | Queue Allowlist S9 (Slice 3) | **PASS** | Entry 782 / PR #750 (`810db78ce`): 24 task `OWNER_APPROVED`, 25 task chuyển 5 queue, 0 UNCLASSIFIED, deploy + verify consumer |
     | 6 | Auth Hardening S5b (Slice 4 & 5) | **CHƯA ĐỦ — thiếu 2/3 phần tử cuối** | Slice 4A mobile ship (Entry 784 / PR #752); Slice 4B widget SSE ticket-only cần đối chiếu riêng repo widget (không khẳng định đã ship trong repo này); pepper **đã rotate nhưng CHƯA gỡ `PREVIOUS`** (chờ soak ≥31/12 hoặc dormant==0); `WS_ALLOW_QUERY_TOKEN_COMPAT` vẫn `true` (DEC-02 0 ngày hợp lệ liên tiếp) |
     | 7 | Ledger & Closeout PR (Slice 5) | **ĐANG THỰC THI (PR này)** | Entry 787 + gộp/sửa `776/780/782/786/766` + FINAL_REPORT + 2 file handoff; chưa merge |
  5. Dòng kết luận đậm: **Master Plan CHƯA `CLOSED`** (5/7 PASS, điều kiện 6 CHƯA ĐỦ, điều kiện 7 chưa merge); không được tuyên bố đóng toàn master plan trong PR này.
  6. Mục **CHƯA CHẠY / ngoài scope**: Entry 386 duplicate pre-existing; AC4 rolling 7 ngày; gỡ PREVIOUS; flip compat; VPS/revoke PAT.
  7. **Phạm vi sắp xếp ledger (trích dẫn plan §2.1):** chỉ region `Entry >= 766` (head 22 entry, đã khử trùng `776/780/782` và đưa `766` về đúng chỗ); out-of-order lịch sử từ khoảng `Entry 733` (hiện tại `docs/CODE_CHANGE_AUDIT_LEDGER.md:346`, audit `:22/:34`) trở xuống **ngoài phạm vi**, không sắp xếp lại.
- **Then:** đủ bảng telemetry (5 dòng ngày), DEC-02 CHƯA ĐẠT, pepper ĐÃ BẮT ĐẦU, đúng 7 dòng điều kiện, không CLOSED, 0 secret.
- **Lệnh verify:**
```powershell
$f = 'docs\evidence\s5b-ops-closeout-1222\gates.md'
"telemetry_days=$(@(Select-String -Path $f -Pattern '^\|\s*2026-12-(20|21|22|23|24)\s*\|').Count)"   # 5
"conditions=$(@(Select-String -Path $f -Pattern '^\|\s*[1-7]\s*\|').Count)"                         # 7
"dec02=$(@(Select-String -Path $f -Pattern 'CHƯA ĐẠT').Count)"                                      # >=1
"rotation=$(@(Select-String -Path $f -Pattern 'ĐÃ BẮT ĐẦU').Count)"                                 # >=1
"not_closed=$(@(Select-String -Path $f -Pattern 'CHƯA `CLOSED`').Count)"                            # >=1
"prepop=$(@(Select-String -Path $f -Pattern '2026-12-31').Count)"                                   # >=1
"scope_note=$(@(Select-String -Path $f -Pattern 'Entry >= 766|Entry 733').Count)"                   # >=1
```
  + secret-scan chung §4 (= 0 hit).

### Task 4 — Cập nhật `docs/handoffs/MASTER_PLAN_FINAL_REPORT_2026-12-22.md`

- **File chạm:** `docs/handoffs/MASTER_PLAN_FINAL_REPORT_2026-12-22.md` (file untracked có sẵn trong worktree; **giữ nguyên nội dung có giá trị, sửa phần lỗi thời**).
- **Given:** bản nháp 111 dòng có số liệu lỗi thời (§2.2); audit `:17` nhắc bổ sung PR #746 (và sau đó #747/#748/#750/#751/#752/#755). Tip `origin/dev de9de7329` = merge **PR #755**; FINAL_REPORT `:105` còn ghi range lỗi thời `PR #735…#747`.
- **When:** Cập nhật:
  1. §1 kết luận một dòng: bỏ khẳng định "đã chảy xuống DB thật trong phiên 22/12" (bị CONTRA-1 bác), thay bằng chuỗi bằng chứng sạch 24/12 (Entry 785) + trạng thái **CONDITIONAL / CHƯA CLOSED** do DEC-02 chưa đạt.
  2. §2 bổ sung kết quả **Slice 1–4** của văn bản audit kèm PR/Entry: Slice 1 `DNSE-WS-PROVENANCE-FIX-1222` PR #748 / Entry 781 (+ compose `4c429e5a2`); Slice 2 `DNSE-LIVE-SOAK-1224` **PR #755** / Entry 785 (+ nêu rõ `DNSE-WS-LIVE-FIX-1221` vòng 2 PR #746 `1d8f96ba2`, live-fix PR #747 `dd706d35e`, vòng 3 PR #751 `11a86503b` / Entry 783); Slice 3 `S9-QUEUE-ALLOWLIST-REROUTE-1222` PR #750 `810db78ce` / Entry 782; Slice 4A `MOBILE-WS-TICKET-1222` PR #752 `90ee2c764` / Entry 784 (+ ghi Slice 4B widget cần đối chiếu repo widget). Sửa dòng 64 bỏ "2.585 tick" làm bằng chứng AC3, ghi rõ bị ô nhiễm bởi PR #747 và đã dọn 287 row / 25.131 consumer (2.298 dòng 22/12 còn lại không dùng làm bằng chứng AC3).
  3. §3 bảng **SSOT backfill 14–18/12** duy nhất từ Entry 785: `14/12 304827 · 15/12 294875 · 16/12 323096 · 17/12 306268 (+17) · 18/12 342202 (+1)`; bars 1H đủ 5 ngày; whale `1579/1359/1396/1110/1613`; facts `4111/4274` cặp, 163 cặp thiếu (lớp skip, đã liệt kê ở `dnse-live-soak-1224/gates.md §7.3`); bỏ mâu thuẫn "~128k/ngày" của handoff cũ.
  4. Ghi rõ **S10 = `NO-GO`** chính thức (DEC-05, giữ `VCI → KBS`, điều kiện mở lại ≥5 phiên thỏa 3 cổng).
  5. Bảng **trạng thái 7 điều kiện đóng** copy từ gates.md Task 3 (1–5 PASS, 6 CHƯA ĐỦ, 7 PR này), khẳng định **CHƯA CLOSED**.
  6. Liên kết tới văn bản audit `docs/handoffs/HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md` và DEC-01..DEC-09; thay §6 "6 điểm chờ Owner" bằng bảng DEC-01..DEC-09 đã chốt + phần còn treo (DEC-02/DEC-04 soak, KBS IP).
  7. §7 đổi "Đọc Entry 768–780" thành "vùng Entry 766–787 (đã khử trùng `776/780/782`, `live-fix-2 → 786`, entry slice này = 787)"; **đồng thời đổi range `PR #735…#747` ở dòng 105 thành `PR #735…#755`** cho khớp tip `origin/dev de9de7329` = merge PR #755.
- **Then:** không còn "2.585 tick" làm bằng chứng, không còn "49 task"/"AC2/AC12 soak còn treo"/"chốt sau số đo đầu tiên", có PR #746 và **PR #755**, range §7 cập nhật `#735…#755`, DEC-05 NO-GO, 7 điều kiện, link audit.
- **Lệnh verify:**
```powershell
$f = 'docs\handoffs\MASTER_PLAN_FINAL_REPORT_2026-12-22.md'
"PR746=$(@(Select-String -Path $f -Pattern 'PR #746').Count)"                    # >=1
"PR755=$(@(Select-String -Path $f -Pattern 'PR #755').Count)"                    # >=1
"pr_range_new=$(@(Select-String -Path $f -Pattern 'PR #735.{0,3}#755').Count)"   # >=1
"stale_pr_range=$(@(Select-String -Path $f -Pattern 'PR #735.{0,3}#747').Count)" # 0
"DEC05=$(@(Select-String -Path $f -Pattern 'DEC-05|NO-GO').Count)"               # >=1
"audit_link=$(@(Select-String -Path $f -Pattern 'HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22\.md').Count)" # >=1
"ssot_14_18=$(@(Select-String -Path $f -Pattern '304827|294875|323096|306268|342202').Count)" # >=5
"stale_2585_as_proof=$(@(Select-String -Path $f -Pattern '2\.585 tick `dnse_ws`').Count)" # 0 (nếu còn nhắc thì phải có chữ "bị ô nhiễm/không dùng làm bằng chứng")
"stale_49=$(@(Select-String -Path $f -Pattern '49 task').Count)"                 # 0
"stale_ac2_ac12=$(@(Select-String -Path $f -Pattern 'AC2/AC12 soak còn treo|AC12 soak một phiên trọn|đo ở các phiên tới').Count)" # 0
"stale_threshold=$(@(Select-String -Path $f -Pattern 'chốt sau số đo đầu tiên').Count)" # 0
```

### Task 5 — Tạo `docs/handoffs/HANDOFF_2026-12-24_S5B-OPS-CLOSEOUT-1222.md` (đủ 6 mục Rule 19)

- **File chạm:** `docs/handoffs/HANDOFF_2026-12-24_S5B-OPS-CLOSEOUT-1222.md` (mới).
- **Given:** trạng thái thực tế 24/12 + kết quả Task 1–4.
- **When:** 6 mục bắt buộc:
  - **(a) Trạng thái đạt được:** commit sha cuối cùng của PR/branch này, Entry 787, số đo telemetry 20–24, rotation bắt đầu `2026-12-24T16:20:39+07:00` + dormant baseline 5,(decision) DEC-02 CHƯA ĐẠT; nêu rõ cái CHƯA xong.
  - **(b) Việc dang dở + lệnh tái hiện (copy-paste được):**
    - Lệnh kiểm telemetry **hằng ngày** (chỉ đọc, `TZ=Asia/Ho_Chi_Minh`, key thật, không in secret) — trùng snippet AC4 Task 2 + công thức ngày hợp lệ `ws_token==0 ∧ sse_token==0 ∧ ws_ticket>=3 ∧ sse_ticket>=2` (staging DEC-03; prod `ws>=10 ∧ sse>=10`, tổng `>=20`).
    - **Mốc ≥2026-12-31:** sau soak ≥7 ngày (hoặc dormant==0), chạy lại dormant query trong runbook bước 7; nếu còn PAT dormant nội bộ → revoke tường minh từng cái + ghi evidence; chỉ sau đó gỡ `CORE_PAT_PEPPER_PREVIOUS`, recreate, verify `len(_pat_peppers())==1` (không in giá trị pepper).
    - **Điều kiện đặt `WS_ALLOW_QUERY_TOKEN_COMPAT=false`:** đủ 3 cổng AND DEC-02 (cả 2 slice FE/Mobile ship + 7 ngày liên tiếp `token==0` trên cả `ws` và `sse` bằng key thật + mỗi ngày đạt ngưỡng DEC-03); sau đó set false trong `/opt/vninvest/compose.staging.env`, recreate `core-api`, verify `?token=` bị từ chối (`401`/`403`) còn `?ticket=` thông (`200`/`101`).
  - **(c) Blocker cần Owner:** điều kiện 6 chưa đủ (PREVIOUS còn, compat còn true); xác nhận ship Slice 4B widget (repo widget) và revoke 5 dormant PAT nội bộ; KBS chặn IP VPS `14.225.255.47` (DEC-09, không làm proxy).
  - **(d) Bài học / lesson:** mọi env mới phải có compose passthrough + verify bằng phép đếm SET/len không lộ secret; tên key telemetry trong handoff cũ sai → phải đọc `ws_auth_metrics.py` key thật; `source='dnse_ws'` không được tin khi chưa trace call-path; ledger đánh số theo max thực tế (`785`) chứ không theo proposal cũ; không tuyên bố CLOSED khi AC/CONTRA còn treo.
  - **(e) Danh sách file/branch/worktree còn lại + trạng thái claim:** liệt kê 6 file doc chạm, branch `feat/s5b-ops-closeout-1222`, worktree path, claim `S5B-OPS-CLOSEOUT-1222` (đóng sau merge bởi coordinator), 2 file untracked gốc (audit + FINAL_REPORT) đã được xử lý trong PR này.
  - **(f) Cổng đã chạy với exit code:** bảng từng lệnh verify (P/FAIL/CHƯA CHẠY + exit code + lý do), B3 2 auditor `deepseek#max` + `mimo` (khai báo trước vòng), B8 2 auditor độc lập; ghi rõ `CHƯA CHẠY: VPS telemetry/rotation/PAT revoke (ngoài scope, theo lịch)`; `GBrain writeback: none` nếu không có durable fact mới.
- **Then:** đủ 6 mục + 3 lệnh tái hiện + 0 secret.
- **Lệnh verify:**
```powershell
$f = 'docs\handoffs\HANDOFF_2026-12-24_S5B-OPS-CLOSEOUT-1222.md'
"sections=$(@(Select-String -Path $f -Pattern '^\s*-\s+\*\*\([a-f]\)').Count)"                 # 6
"repro_cmds=$(@(Select-String -Path $f -Pattern 'TZ=Asia/Ho_Chi_Minh|2026-12-31|WS_ALLOW_QUERY_TOKEN_COMPAT=false').Count)" # >=3
"secret_like=$(@(Select-String -Path $f -Pattern 'vni1\.[A-Za-z0-9_-]{20,}|(?i)bearer\s+[A-Za-z0-9._-]{30,}|CORE_PAT_PEPPER(_PREVIOUS)?=\$?[A-Za-z0-9_-]{16,}').Count)" # 0 (secret-scan §4)
```
  (Trong đó 3 lệnh tái hiện bắt buộc: kiểm telemetry hằng ngày, mốc ≥2026-12-31 gỡ PREVIOUS, điều kiện đặt `WS_ALLOW_QUERY_TOKEN_COMPAT=false`.)

### Task 6 — B3/B8 audit + commit/đóng (coordinator chỉ đạo, coder không push)

- Trước khi commit: chạy `npm run claim:sync` (kiểm `origin/vnsc-claims:S5B-OPS-CLOSEOUT-1222.json` còn active đúng agent), đặt `$env:VNSC_AGENT='s5b-ops-closeout-1222'`; nếu lease stale thì báo coordinator renew, không commit ngoài claim/worktree.
- B3 trước code: 2 auditor `opencode/deepseek-v4.1-flash-free#max` + `opencode/mimo-v2.6-flash-free` (không trùng coordinator/planner/coder), cả hai `PASS`/`AGREE` mới cho code. B8 trên revision cuối: lại đúng 2 auditor độc lập, 0 blocker + 0 major; tự kiểm lại mọi số liệu bằng `file:line`.
- Coder nộp: `git diff --stat`, exit code từng verify, AC pass/fail từng dòng, `CHƯA CHẠY` kèm lý do. Không push, không merge (coordinator xử lý sau B8).
---

## 4. Ma trận cổng & lệnh secret-scan an toàn (chỉ in số lượng)

| Cổng | Lệnh | Kỳ vọng |
|---|---|---|
| Scope docs-only | `git diff --name-only` | Chỉ 6 file trong `docs/`; `git diff --name-only \| Select-String -NotMatch '^docs/'` → **0 dòng** |
| Heading duy nhất + giảm dần vùng head | Xem lệnh Task 1 | `head=22 unique=22 descending=True max=787` |
| Ngưỡng DEC-03 / AC4 / mốc | Xem lệnh Task 2 | `old_threshold=0`, `dec03>=4`, `ac4_keys>=1`, `tz>=1`, `rotation_ts>=1`, `prepop>=1` |
| FINAL_REPORT không lỗi thời | Xem lệnh Task 4 | `PR746>=1`, `PR755>=1`, `pr_range_new>=1`, `stale_pr_range=0`, `DEC05>=1`, `audit_link>=1`, `ssot_14_18>=5`, `stale_49=0`, `stale_ac2_ac12=0`, `stale_threshold=0` |
| Handoff đủ 6 mục + 3 lệnh tái hiện | Xem lệnh Task 5 | `sections=6`, `repro_cmds>=3`, `secret_like=0` |
| **Secret-scan mẫu an toàn (không in giá trị pepper/token)** | Xem lệnh dưới | `secret_like_hits=0` |
| VPS / rotate / revoke / flip compat | — | **CHƯA CHẠY** (ngoài scope; không suy diễn PASS) |

```powershell
# Chỉ in SỐ LƯỢNG dòng khớp, KHÔNG in nội dung (không echo giá trị pepper/token/Blob vni1.*)
$files = @(
  'docs\evidence\s5b-ops-closeout-1222\plan.md',
  'docs\evidence\s5b-ops-closeout-1222\gates.md',
  'docs\evidence\credential-hardening-0122\pepper-rotation-runbook.md',
  'docs\handoffs\HANDOFF_2026-12-24_S5B-OPS-CLOSEOUT-1222.md',
  'docs\handoffs\MASTER_PLAN_FINAL_REPORT_2026-12-22.md'
)
$hits = Select-String -Path $files -Pattern 'vni1\.[A-Za-z0-9_-]{20,}|(?i)bearer\s+[A-Za-z0-9._-]{30,}|CORE_PAT_PEPPER(_PREVIOUS)?=\$?[A-Za-z0-9_-]{16,}'
"secret_like_hits=$($hits.Count)"   # Kỳ vọng: 0
```

## 5. Non-goals / Cấm trong slice này

1. **Không sửa source code** (`src/**`, `packages/**`, `docker-compose*.yml`, `settings.py`): 0 dòng code.
2. **Không gỡ `CORE_PAT_PEPPER_PREVIOUS`** — giữ qua soak ≥7 ngày tới ≥2026-12-31 hoặc dormant==0.
3. **Không đặt `WS_ALLOW_QUERY_TOKEN_COMPAT=false`** — DEC-02 CHƯA ĐẠT (0 ngày hợp lệ liên tiếp).
4. **Không revoke PAT nào** (kể cả 5 dormant nội bộ; chỉ ghi điều kiện/hướng dẫn).
5. **Không thao tác VPS**, không đo lại telemetry, không chạy lại rotation, không mint PAT, không in giá trị pepper/token.
6. **Không sửa Entry 386** (duplicate pre-existing ngoài vùng head ≥766), **không sắp xếp lại toàn bộ 392 entry**, **không sửa văn bản audit 22/12** (chỉ trích dẫn/đối chiếu), **không tuyên bố `Master Plan CLOSED`**.
7. **Không commit 2 file handoff untracked có sẵn trong lần commit plan này** (coordinator xử lý cùng PR closeout của coder).

## 6. Rủi ro tự nhận diện & cách giảm thiểu

| # | Rủi ro | Tác động | Giảm thiểu |
|---|---|---|---|
| 1 | **Đánh số lại ledger phá trích dẫn chéo** (audit `:265` đề xuất `781` đã bị chiếm; FINAL_REPORT/HANDOFF cũ trích `776`, `780`, `782`) | Tài liệu tham chiếu sai Entry, audit không đối chiếu được | Giữ `776=S7`, `780=live-fix-1`, `782=S9`; chỉ tách `live-fix-2 → 786` + 1 dòng ánh xạ; grep lại mọi `Entry (766\|776\|780\|782\|786\|787)` trong `docs/` sau sửa; B8 xác nhận 0 trích dẫn gãy |
| 2 | **Claim lease hết hạn giữa chừng** (claim `S5B-OPS-CLOSEOUT-1222` in-progress từ trước khi planner chạy) | Commit/worktree bị hook chặn hoặc bị agent khác thu hồi | Trước commit: `npm run claim:sync` + kiểm `origin/vnsc-claims:S5B-OPS-CLOSEOUT-1222.json` còn active đúng agent; nếu stale → báo coordinator renew, **không** commit ngoài claim/worktree |
| 3 | **2 file untracked copy nhầm phiên bản** (audit + FINAL_REPORT chép từ checkout chính) | Ghi đè nhầm nội dung đã cập nhật trên `origin/dev` hoặc mất đoạn audit | Trước Task 4: `git status --short`, đối chiếu 2 file untracked với `git show origin/dev:<path>` (nếu tồn tại) và với SHA/base ghi trong văn bản; chỉ cập nhật trên bản trong worktree này, không copy lại từ checkout chính |
| 4 | **Sai TZ / sai key khi viết snippet AC4** (`date -u` như bản audit `:254`, hoặc tên key cũ trong handoff S5b) | Kết luận DEC-02 sai ngày, tắt compat sớm | Dùng `TZ=Asia/Ho_Chi_Minh` + key thật `core:1:metrics:ws_auth:{ws\|sse}:method:{ticket\|token}:{YYYYMMDD}`; ghi rõ không có key = 0; B8 đối chiếu `identity_access/ws_auth_metrics.py` |
| 5 | **Lộ secret qua evidence/verify** | Lộ pepper/PAT/Blob | Mọi lệnh verify chỉ in số (`Count`, `len=`), không `echo`/`printenv` trần; chạy secret-scan §4 trước B8 |

## 7. Rollback

- Chỉ docs: `git revert <commit>` trên branch `feat/s5b-ops-closeout-1222` hoặc checkout lại từ `de9de7329` cho các file docs đã sửa; **không** chạm 5 dormant PAT / pepper / compat flag (không có thay đổi vận hành nào trong slice này).
- Nếu B3/B8 từ chối bản gộp ledger: giữ nguyên 2 file untracked, tách riêng commit ledger fix để giảm diện tích diff, không ép xanh quá 3 vòng.

---
*Plan lập 2026-12-24 bởi `opencode/hy4-flash-free#high` (planner) từ số liệu đo thật của coordinator, không đo lại VPS. Mọi quyết định vận hành (không revoke, giữ PREVIOUS ≥31/12, giữ compat=true) thuộc coordinator/audit 22/12.*