# B3 AUDIT VERDICT - CREDENTIAL-SSOT-0121 (subq-go)

**Rule provider/slot:** một slot dispatch = `provider/model`; gắn `#<variant>` không tạo slot mới. Độc lập auditor tính theo **model+provider slot** (AGENTS.md HARD RULE, owner override 2026-12-16) — cùng family ở 2 provider vẫn là 2 ghế; text cũ trong skill workflow-dev-loop ("khác family, độc lập theo model/family không theo provider") đã bị override đó thay thế. Ghế của tôi: `opencode-go/subq-savant-1.4-free#max` (seat 2).

- Đối tượng: `docs/PLAN_CREDENTIAL_SSOT_0121.md` @ `e4462f93c` (HEAD worktree = đúng commit plan, không lệch)
- Branch `feat/credential-ssot-0121` · Claim `CREDENTIAL-SSOT-0121` in-progress (heartbeat exit 0 đầu phiên)
- Ngày 2026-12-17 · Chế độ: chỉ đọc + ghi verdict; không chạy test (chưa có code mới)
- Không đọc verdict ghế còn lại trước khi chốt (evidence dir chưa có B3 nào khác)
- Danh sách ghế: plan §0 khai seat 1 = `opencode/subq-savant-1.4-free#max`; brief dispatch ghi `opencode-go/beam-contributor#max` → **coordinator phải đối soát, chốt một danh sách trong task_plan/ledger** trước khi công nhận vòng B3 (mismatch khai báo, không phải lỗi nội dung plan). Coder dự kiến `opencode-go/iceman-contributor-free` (highest-variant none-available); planner `opencode/muse-ember-1.1-free#max`.

## Verdict: AGREE (kèm reservation R1-R9)

0 blocker · 0 major · 9 minor. Hướng plan đúng và khả thi: resolver SSOT additive, fail-closed, test âm tính luôn kèm dương tính (L-V01/L-V04), baseline khóa trước khi sửa, teardown đầy đủ, phần post-deploy ghi `CHƯA CHẠY` đúng L-G02. Các reservation đóng được ở B6/B7 hoặc bằng một dòng sửa plan; không cần kiến trúc lại.

## Bảng đối chiếu Lessons (brief bắt buộc)

| Lesson | Plan trích | Heading thật | Kết luận |
|---|---|---|---|
| L-V01 | `verification.md:10` | `## L-V01` dòng 10 - "phép đo sai vẫn trông hợp lý, control" | KHỚP; plan áp dụng đúng (AC1 dương tính là control, RED thật ở :287) |
| L-V04 | `verification.md:73` | `## L-V04` dòng 73 - assert giá trị thật + test dương tính | KHỚP; AC1-AC3 assertEqual giá trị thật + roundtrip dương tính (:243,:257) |
| L-G02 | `build-gates.md:19` | `## L-G02` dòng 19 - KHÔNG báo PASS cho thứ chưa chạy | KHỚP; §7 CHƯA CHẠY + DoD :378 |
| L-M08 | `multi-agent-2.md:48` | `## L-M08` dòng 48 - đọc runbook §12 trước thí nghiệm | KHỚP; đọc §12 trước (:277), teardown (:322-329) |
| L-B01 | `backend.md:6` | `## L-B01` dòng 6 - BE test phải Postgres | KHỚP; DB tạm Postgres + CHƯA CHẠY nếu thiếu env |
| L-M05 | KHÔNG trích | `multi-agent-2.md:6` - Docker chết chặn `new-agent.ps1`; slice BE không được "skip DB" | Không vi phạm (plan chạy BE test VPS Postgres); nên thêm vào checklist R8 |
| L-M07 | chỉ nhắc ở `:281,:333` | `multi-agent-2.md:34` - gate byte-sensitive đỏ mọi worktree, đo 3 lần trước `--no-verify` | Thực chất ĐÚNG (:281 "đo gate đỏ đủ 3 lần + lý do"), nhưng KHÔNG nằm trong "Lessons áp dụng" :19 |
| L-T01 | KHÔNG trích | `tooling-traps.md:44` - ghi file = đổi line-ending, `numstat` trước stage | Nên thêm: evidence md mới do coder ghi; pre-commit `normalize-eol` sẽ bắt |

Đã kiểm thêm các lesson plan có trích: L-002 (`multi-agent.md:19`), L-M02 (`:94`), L-005 (`:55`), L-B02 (`backend.md:20`) — tất cả khớp đúng heading/dòng thật.
## Bảng kiểm chứng citation nguồn (tự mở đọc tại e4462f93c)

| # | Plan nói | Thực tế tại HEAD audit | Kết quả |
|---|---|---|---|
| 1 | `SystemBrokerCredential` 1 row/provider, unique | `identity_access/models.py:960-987`, `unique=True` :974 | KHỚP |
| 2 | `get_secrets()` nuốt lỗi giải mã trả `{}` | `models.py:1000-1006` (`except Exception: return {}`) | KHỚP |
| 3 | `get_system_broker_secrets` gate purpose theo `allowed_purposes` | `models.py:1016-1034` (gate :1030-1032) | KHỚP |
| 4 | legacy fallback trả tuple admin staff | `models.py:1037-1056` | KHỚP |
| 5 | `_get_fernet` 1 key env duy nhất, raise khi thiếu | `models.py:878-884` (đọc env mỗi lần, `RuntimeError` :883) | KHỚP |
| 6 | Migration 0027 set `allowed_purposes=['backfill']` | `identity_access/migrations/0027_system_broker_credential.py:26` | KHỚP |
| 7 | Realtime duplicate logic, purpose tạm `backfill` | `market_data/vnbroker_adapter.py:239-263` (:240,:248) | KHỚP |
| 8 | Realtime caller None = skip, không record circuit | `vnbroker_adapter.py:317-320` | KHỚP |
| 9 | Backfill duplicate logic + abort dict | `data_ingest/tasks.py:2687-2703` (abort :2700-2702) | KHỚP |
| 10 | Provider resolve fail-closed về dnse | `tasks.py:2640-2655` | KHỚP |
| 11 | SOC `VALID_PURPOSES` chưa có `realtime` | `service_ops/domain_configs/broker.py:14` = `('backfill','snapshot','signal')` | KHỚP |
| 12 | SOC view reject purpose lạ 400 | `service_ops/views/broker.py:555-558` | KHỚP |
| 13 | SOC rotate đọc `get_secrets()` | `service_ops/views/broker.py:564` | KHỚP |
| 14 | Patch-point test hiện hữu | `market_data/tests/test_vnbroker_intraday_dnse_rt.py:68-69`; `test_provider_metrics.py:281,:298`; `data_ingest/tests/test_backfill_tasks.py:42-91` | KHỚP |
| 15 | Mẫu `patch.dict` Fernet key | `identity_access/tests/test_dnse_credential.py:36` | KHỚP |
| 16 | `models.py` chưa có logger module-level | grep `logger =`/`import logging`: 0 hit | KHỚP |
| 17 | Strategy plan §7.5/Q1/Q8/S5a | `DNSE_PRIMARY_STRATEGY_PLAN.md:48` (Q1), `:55` (Q8), `:221` (S5a) | KHỚP |
| 18 | Runbook §12.3 | `docs/STAGING_VPS_RUNBOOK.md:442-471` | KHỚP về bản chất; khác: image `:cutover` (có pre-check) thay `:staging`, create DB qua `-d postgres`, thêm `CORE_DB_CONN_MAX_AGE=0` |
| 19 | Baseline format từ `dnse-measure-0120/gates.md` | file tồn tại, có bảng test + sha + exit + teardown | KHỚP |
| 20 | 13 labels AC5 tồn tại | tất cả file test có mặt dưới `packages/core/backend/src/<app>/tests/` | KHỚP |
| 21 | Directive `DNSE_PRIMARY_EXECUTIVE_APPRAISAL_AND_DIRECTIVE.md` `:37/:44/:88` | **KHÔNG TỒN TẠI** trong worktree lẫn main checkout (glob toàn `D:\Mujoco Projects`); GBrain `search_exact` complete=true, 0 hit | **KHÔNG KIỂM CHỨNG ĐƯỢC** (R1) |
| 22 | `node scripts/check-multi-agent.mjs` "nếu tồn tại" | Không có ở `scripts/`; thật ra `packages/web/scripts/check-multi-agent.mjs` | LỆCH ĐƯỜNG DẪN (đã có hedge verify, R9) |
| 23 | Baseline `origin/dev@38f0e429a` | `38f0e429a` KHÔNG nằm trên remote branch nào; `origin/dev` = `92d3126a5` (merge-base) | **SAI SHA** (R2) |
| 24 | Baseline "cùng labels AC5" | gồm `identity_access.tests.test_broker_credentials` chưa tồn tại ở baseline | sẽ `ModuleNotFoundError` (R3) |
| 25 | Không nêu | `test_vnbroker_intraday_dnse_rt.py:99` và `:265` assert `get_system_broker_secrets` được gọi với purpose `'backfill'` → sau đổi sang `'realtime'` sẽ ĐỎ | Thiếu trong plan (R4) |
## Trả lời 6 trọng tâm

1. **Rà lessons:** plan KHÔNG vi phạm nội dung của 8 lesson brief nêu; mọi lesson được trích đều đúng heading/dòng thật (bảng trên). Thiếu khai báo L-M05/L-M07/L-T01 trong danh sách "Lessons áp dụng" (:19) dù L-M07 đã được áp dụng đúng thực chất ở :281/:333 → R8, không phải blocker.
2. **Bảo mật/vận hành:**
   - Log decrypt: chỉ `provider` + `type(exc).__name__`, không ciphertext/`str(exc)`/traceback; AC3/AC6 assert caplog sạch sentinel KÈM cặp dương tính → không thấy đường lộ thông tin mới.
   - Fallback legacy che lỗi: §3.1.8 khai trung thực; ERROR `CREDENTIAL_DECRYPT_FAILED` phát trước WARNING fallback nên phát hiện được. Residual: `get_system_broker_secrets` vẫn nuốt exception DB (`models.py:1024-1027`) nên DB lỗi và "chưa cấu hình" không phân biệt được từ resolver; chỉ còn WARNING fallback. Chấp nhận được, siết ở S5b đúng ranh giới Directive.
   - Không cache: đúng hành vi hiện tại (adapter/tasks cũ cũng query mỗi lần gọi). Trong warm loop ~1498 mã, sau khi row có purpose `realtime` = 1 query system/mã như cũ (không regression); TRƯỚC khi cập nhật `allowed_purposes` = thêm 1 query legacy + 1 WARNING/mã/lần gọi → nên cập nhật purpose TRƯỚC khi bật code realtime và ghi log-volume vào evidence. Latency CHƯA ĐO đúng L-G02 (không đặt ngưỡng bịa).
   - Rotation Hệ A/B: Hệ A đã có overlap versioned; Hệ B single-key chưa có previous-key → plan nói đúng và chỉ tài liệu hóa, không xoay key thật trong slice. Runbook Hệ B thiếu bước quiesce và ma trận rollback chưa rõ (R7) → nếu ai làm theo ngay có nguy cơ làm chết credential đang chạy khi có worker ghi xen giữa backup và đổi env.
3. **VALID_PURPOSES `realtime`:** trách nhiệm = coordinator ở B7.3 (plan §7), thời điểm = sau deploy trước smoke; verify = in `allowed_purposes` + masked_preview + resolver smoke có `source_store` (B7.4) + không `CREDENTIAL_DECRYPT_FAILED` (B7.5). Vấn đề: §4.2 hứa "lệnh mẫu trong §7" nhưng §7 KHÔNG có lệnh shell cụ thể và chưa có mẫu evidence → R5. Nếu dùng Django shell, phải dán nguyên lệnh + output đã mask vào `gates.md` (không in secret), kèm trạng thái row trước/sau.
4. **Test VPS §12.3:** đạt chuẩn runbook (worktree tạm, DB tạm, image mount `/app` + `--entrypoint python`, `CORE_DATABASE_URL` + `DJANGO_DEBUG=1`, teardown `DROP ... WITH (FORCE)` cả DB thường và DB test, remove worktree, prune, dọn container). Baseline có khóa tên test + sha + exit theo mẫu `dnse-measure-0120/gates.md`. Còn lệch: sha baseline sai (R2), labels baseline gồm test chưa tồn tại (R3); danh sách failure pre-existing của 13 labels phải chạy thật ở B6 mới khóa được.
5. **Rollback:** fallback legacy KHÔNG vô hiệu hóa resolver mới (resolver vẫn ưu tiên system trước legacy) và KHÔNG có feature flag tắt resolver. Rollback đúng = revert commit code, đủ vì slice không migration và contract `get_secrets()` giữ nguyên. `INTRADAY_DNSE_RT_ENABLED` chỉ tắt nhánh realtime caller (có sẵn). Câu "Rollback = giữ fallback legacy" ở §1.4 (:42) gây hiểu nhầm → R6.
6. **DoD/handoff:** DoD có merge `--ff-only` + push, ledger + handoff Rule 19, claim đóng `done` trên CAS (:377), và deploy verify với `CHƯA CHẠY` (:378). AC post-deploy = B7.3 `allowed_purposes`, B7.4 smoke resolver thật trong warm/backfill, B7.5 log sau deploy — ghi `CHƯA CHẠY` kèm timestamp + lệnh phân biệt đúng L-G02 khi ngoài phiên/không chứng kiến. Không thiếu AC post-deploy; chỉ thiếu lệnh mẫu (R5).
## Reservations (minor, có owner + stage đóng)

### R1 [MINOR] Directive nguồn chỉ đạo không tồn tại trong repo
- Bằng chứng: `docs/PLAN_CREDENTIAL_SSOT_0121.md:5` dẫn `DNSE_PRIMARY_EXECUTIVE_APPRAISAL_AND_DIRECTIVE.md`, các dòng :39,:43,:50 dẫn `:37/:44/:88`.
- Thực tế: glob `D:\Mujoco Projects` = 0 file; GBrain `search_exact` complete=true, 0 hit.
- Đề xuất: commit Directive vào `docs/` (hoặc nơi quy ước) hoặc ghi `CHƯA XÁC MINH` và dẫn nguồn thay thế đã kiểm được (`DNSE_PRIMARY_STRATEGY_PLAN.md:48,:55,:221`).
- Owner: planner/coordinator · Stage: trước B6.

### R2 [MINOR] Baseline ghim sai sha
- Bằng chứng: `plan:266,:287,:334` ghi `origin/dev@38f0e429a`.
- Thực tế: `38f0e429a` là commit claim trên `feat/credential-ssot-0121`, KHÔNG nằm trên remote branch nào; `origin/dev` = `92d3126a5` (merge-base).
- Đề xuất: ghim `92d3126a5` (hoặc `git merge-base origin/dev HEAD`) và ghi sha thật + timestamp vào `gates.md`.
- Owner: coder · Stage: B6 (Bước 1.7).

### R3 [MINOR] Lệnh baseline gồm label test chưa tồn tại
- Bằng chứng: `plan:265-266` dùng "cùng labels AC5", trong đó có `identity_access.tests.test_broker_credentials` (file mới, chỉ tạo ở Bước 2).
- Hệ quả: baseline chạy sẽ `ModuleNotFoundError`, làm nhiễu so sánh.
- Đề xuất: baseline chạy 12 label hiện hữu; label mới chỉ chạy ở RED Bước 1.8 (ghi trung thực RED kiểu import).
- Owner: coder · Stage: B6.

### R4 [MINOR] Hai assert purpose `'backfill'` ở realtime sẽ ĐỎ sau khi đổi sang `'realtime'`
- Bằng chứng: `market_data/tests/test_vnbroker_intraday_dnse_rt.py:99` và `:265` assert `get_system_broker_secrets` called với `('dnse','backfill')`.
- Hệ quả: nếu không cập nhật, AC5 có failure mới; nếu "sửa" bằng giữ purpose backfill cho realtime thì sai mục tiêu S5a.
- Đề xuất: cập nhật 2 assert thành `'realtime'` (file trong claim `market_data/tests/**`), ghi vào evidence.
- Owner: coder · Stage: B6.

### R5 [MINOR] Lệnh mẫu cập nhật `allowed_purposes` bị thiếu
- Bằng chứng: `plan:220` hứa "lệnh mẫu trong §7", nhưng §7 Bước 7 không có lệnh Django shell cụ thể; chỉ nói "ghi evidence".
- Đề xuất: chèn lệnh cụ thể (in `allowed_purposes`, `masked_preview`, `source_store`; không in secret) + mẫu output mask vào plan/`gates.md`.
- Owner: coordinator · Stage: B7.3.

### R6 [MINOR] Câu rollback gây hiểu nhầm "giữ fallback legacy = rollback"
- Bằng chứng: `plan:42` ("Rollback = giữ fallback legacy ... revert code là rollback đủ").
- Thực tế: fallback legacy không vô hiệu hóa resolver mới; không có flag tắt resolver. `plan:358` nói đúng hơn (revert commit).
- Đề xuất: sửa thành "không có flag; rollback = revert code (không migration); fallback legacy chỉ là degraded path; `INTRADAY_DNSE_RT_ENABLED` chỉ tắt realtime caller".
- Owner: planner · Stage: 1 dòng sửa plan.

### R7 [MINOR] Runbook rotation Hệ B thiếu bước quiesce + ma trận rollback
- Bằng chứng: `plan:229-237` (Hệ B single-key, quy trình in-process re-encrypt, rollback :235).
- Rủi ro: worker/beat ghi credential mới bằng K_old sau backup → đổi env sang K_new làm row đó decrypt lỗi (`get_secrets` chỉ log rồi trả `{}`; `UserDNSECredential` raise). Rollback "chỉ khi chưa re-encrypt" nhập nhằng khi đã re-encrypt một phần.
- Đề xuất: thêm bước dừng api/worker/beat (hoặc maintenance) trước backup + re-encrypt; ma trận rollback: (a) chưa re-encrypt → restore backup + K_old; (b) đã re-encrypt toàn bộ → giữ K_new hoặc chạy lại quy trình đích K_old; (c) partial → restore backup TOÀN BỘ + K_old, cấm restore khi có row mới sau backup (phải chụp lại). Ghi rõ trong `rotation-runbook.md`.
- Owner: coder · Stage: B6 (AC7), verify bằng grep mốc trong file.

### R8 [MINOR] Danh sách Lessons thiếu L-M05/L-M07/L-T01
- Bằng chứng: `plan:19`; L-M07 đã áp dụng ở `:281,:333`.
- Đề xuất: thêm 3 lesson vào danh sách (và checklist ngắn tương ứng).
- Owner: planner · Stage: 1 dòng sửa plan.

### R9 [MINOR] Đường dẫn `scripts/check-multi-agent.mjs` không tồn tại
- Bằng chứng: `plan:320`; thực tế `packages/web/scripts/check-multi-agent.mjs`.
- Đề xuất: ghi đúng path hoặc `CHƯA CHẠY` + lý do (plan đã hedge "verify đường dẫn thật").
- Owner: coder · Stage: B6.

### Ghi chú [INFO] `npm run audit:fat-files`
AGENTS.md hard rule 9 nhắc gate này, nhưng `package.json` ở `origin/dev@92d3126a5` KHÔNG có script `audit:fat-files` (chỉ coord scripts) → plan bỏ trắng là hiểu được. Đề nghị ghi một dòng `CHƯA CHẠY (script không tồn tại ở dev@92d3126a5)` trong `gates.md` thay vì bỏ trắng. Không phải blocker.

## CHƯA XÁC MINH (không suy diễn PASS)

- Key names thật trên row staging (`client_id` vs `api_key`) và `allowed_purposes` hiện tại của row `dnse`.
- Latency resolver trong warm loop (không cache) — chưa đo.
- Quy trình rotate Hệ B chưa từng chạy trên staging.
- `.planning/CREDENTIAL-SSOT-0121/task_plan.md` không có trong worktree → chỉ kiểm được declaration ở brief + plan §0 (không kiểm được bản trong task_plan).
- Danh sách failure pre-existing của 13 labels AC5: chưa chạy (đúng là bước B6 với DB VPS).