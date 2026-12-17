# B8 RE-AUDIT (ghế 2) — CREDENTIAL-SSOT-0121 (S5a)

> Ngày: 2026-12-17 · Repo: `vninvest` (vietdungiitb/vninvest) · Worktree: `D:\Mujoco Projects\wt\credential-ssot-0121`
> Gốc audit: `b51c95f23` (= `origin/feat/credential-ssot-0121`, fetch xác nhận) · So sánh baseline: `origin/dev` = `92d3126a5`
> Claim CAS: `git show origin/vnsc-claims:CREDENTIAL-SSOT-0121.json` → `in-progress`, heartbeat `2026-12-17T15:18:37Z`, TTL 480m → còn hiệu lực tại thời điểm audit (~15:50Z).
> Verdict ghế B8 còn lại: **KHÔNG đọc** trước khi chốt (giữ độc lập).

## 0. Identity (rule provider/slot)

| Vai | Model#variant |
|---|---|
| Coordinator (khai trong plan/B4) | `opencode-go/muse-ember-1.1-free` |
| Planner | `opencode/muse-ember-1.1-free#max` |
| Coder | `opencode-go/iceman-contributor-free` (highest-variant: none-available) |
| B8 auditor ghế 2 (file này) | `opencode-go/subq-savant-1.4-free#max` |

Độc lập: auditor khác coordinator + khác family coordinator; 2 ghế B8 là 2 slot model+provider khác nhau; không đọc verdict ghế kia trước khi chốt.

## 1. VERDICT

**AGREE + reservation** — 0 blocker, 0 major, 7 minor (§7). Không chặn merge; minor chuyển B9 ledger/handoff theo dõi.

## 2. Scope & claim integrity (brief #1)

Diff `origin/dev...b51c95f23` = 13 file, đối chiếu claim CAS `CREDENTIAL-SSOT-0121.json`:

| File trong diff | Thuộc claim glob |
|---|---|
| `identity_access/broker_credentials.py` (mới), `models.py`, `tests/test_broker_credentials.py` | `packages/core/backend/src/identity_access/**` ✅ |
| `data_ingest/tasks.py` | ✅ |
| `market_data/vnbroker_adapter.py`, `tests/test_vnbroker_intraday_dnse_rt.py` | ✅ |
| `docs/PLAN_CREDENTIAL_SSOT_0121.md`, `docs/evidence/credential-ssot-0121/**`, `docs/CLAIMS.md` | ✅ |

- **Không** có `service_ops/**` (đặc biệt `service_ops/domain_configs/broker.py`) trong diff — đúng non-goal plan §8; R1 xử lý trong resolver thay vì sửa config.
- **Không** đụng `ws_ticket.py`/`?token=` compat, **không** đổi `CORE_PAT_PEPPER`, **không** đụng widget: diff `models.py` chỉ gồm `import logging` + `logger` + `get_secrets()` (`models.py:1003-1020`).
- Commit ngoài branch: 4 commit slice chỉ nằm trên `feat/credential-ssot-0121`; các commit `chore(claim): heartbeat` chỉ nằm trên `origin/vnsc-claims` (CAS); không có commit slice nào trên `dev` hay branch khác (`git branch -a --contains`).
- `b51c95f23` là đúng head của `origin/feat/credential-ssot-0121` (`git ls-remote`); worktree sạch trước và sau audit.

## 3. gates.md vs đo lại độc lập (brief #2)

| Hạng mục | gates.md | Tôi đo lại | Khớp |
|---|---|---|---|
| Baseline sha | `origin/dev = 92d3126a5` (`gates.md:9`) | `git rev-parse origin/dev` = `92d3126a5` | ✅ |
| Image VPS | `vninvest-core-api:cutover` id `f3d63644aed6` (`:17`) | VPS `docker images` = `cutover f3d63644aed6` | ✅ |
| Baseline 12 labels @ `92d3126a5` | Ran 113, failures=6 (`:26`) | Ran 113 in 12.961s, `FAILED (failures=6)`, đúng 6 tên như gates.md | ✅ |
| RED @ `c585aed50`, 13 labels | Ran 130, failures=9, errors=14 (`:37`) | Ran 130 in 13.614s, `FAILED (failures=9, errors=14)`; đúng 9 FAIL / 14 ERROR đã liệt kê | ✅ |
| GREEN @ `b51c95f23`, 13 labels | Ran 130, failures=6 (`:49`, chạy ở `3d10b3c19`) | Ran 130 in 13.183s, `FAILED (failures=6)`, 0 error, cùng 6 tên baseline | ✅ |
| `manage.py check` + `makemigrations --check` | exit 0 (`:54-55`) | exit 0: "System check identified no issues", "No changes detected" | ✅ |
| DB tạm + teardown | DB `credential_ssot_0121`/`test_...`, DROP `WITH (FORCE)`, worktree prune, 0 container (`:18-21`) | Tái lập cùng quy trình; sau dọn: 0 container `b8-*`, 0 DB khớp `%b8_cred%` | ✅ |
| Waiver push L-M07 | commit body có lý do; gates.md không có mục waiver (`:76` chỉ nhắc R8) | `c585aed50` body: "Waiver SKIP_PRE_PUSH_GATE=1 pre-approved ... (L-M07 evidence in gates.md)" | ⚠ minor B8-4 |
| Số test delta | "+14 new ... + 4 wiring - 1? = net +17" (`:51`) | Thực tế 13 test mới (`test_broker_credentials.py`) + 4 wiring = +17 → 113+17=130 | ⚠ minor B8-3 |

Kết luận: mọi con số đo được của gates.md đều khớp; 2 điểm lệch chỉ là ghi chép (số delta, waiver evidence), không phải kết quả test.

## 4. R assignments B4 (brief #3)

| R | Yêu cầu | Bằng chứng | Kết luận |
|---|---|---|---|
| R4 | 2 assert cũ ghim `'backfill'` cho realtime phải thành `'realtime'` | `test_vnbroker_intraday_dnse_rt.py:99,:265` `assert_called_once_with('dnse','realtime')`; 2 test này đỏ thật ở RED | ✅ CLOSED |
| R2 | Log record thật (không chỉ string) + roundtrip dương tính | `test_broker_credentials.py:152-166` đọc `cm.records`, đếm đúng 1 record `CREDENTIAL_DECRYPT_FAILED`; roundtrip `:168-171`; đỏ thật ở RED | ✅ CLOSED |
| R5/R6 | Caplog sạch mọi nhánh; resolver gọi đúng 1 lần/symbol | Exception `:127-139`; fallback `:82-92`; wiring `assert_called_once_with` `test_vnbroker_intraday_dnse_rt.py:279,:287,:302,:319` | ⚠ Đạt mục tiêu no-leak; thiếu test nhánh throttle (B8-1) |
| R7 | Runbook quiesce + rollback matrix | `rotation-runbook.md:17,:25` (quiesce); `:33-36` ma trận rollback (a/b/c) | ✅ CLOSED |
| R9 | Rollback = revert code (không migration, không flag) | `gates.md:72`; plan §8 rollback | ✅ CLOSED |

Test "xanh vô điều kiện": chỉ 2 control `test_get_secrets_empty_cipher_no_error_log` và `test_get_secrets_roundtrip_exact` xanh trên code cũ (đúng thiết kế positive control L-V04). Toàn bộ test resolver/wiring còn lại đều RED thật (`ModuleNotFoundError`) và 3 test đỏ bằng assertion thật (decrypt log + 2 realtime purpose).

## 5. Chất lượng test / logger (brief #4)

- Sentinel đủ dài: K/S 35 ký tự (`test_broker_credentials.py:18-19`), ciphertext sentinel 35 ký tự (`:154`) → `assertNotIn` có ý nghĩa.
- Nhánh logger **chưa được test**: throttle `_warn_purpose_not_allowed` (`broker_credentials.py:16-24,:61-69`) và warning half-override (`:76-78`) không có assertion nào.
- Nhánh row-lookup bổ sung (`broker_credentials.py:55-69`) không thực sự được cover: trong `SimpleTestCase` mọi query bị chặn → `DatabaseOperationForbidden` bị `except Exception` nuốt + log ERROR; test xanh nhưng nhánh chưa chạy đúng.
- Log trùng tiềm năng: khi purpose chưa nằm trong `allowed_purposes` **và** decrypt lỗi → `get_system_broker_secrets` gọi `get_secrets()` (log #1), nhánh bổ sung gọi `get_secrets()` lần nữa (log #2) → 2 record `CREDENTIAL_DECRYPT_FAILED` (không lộ secret, chỉ nhiễu log).
- Không có secret/ciphertext/`str(exc)`/`exc_info` trong bất kỳ `logger.*` nào của `broker_credentials.py` (kiểm từng dòng) và `get_secrets()` chỉ log `provider` + `type(exc).__name__`.
## 6. Chạy lại độc lập trên VPS (brief #6)

Môi trường: worktree tạm `/tmp/wt-b8-{cred,base,red}` trên `root@14.225.255.47` (`/opt/vninvest`), image `vninvest-core-api:cutover`, network `vninvest-staging_vninvest_network`, DB tạm `b8_cred_0121` (`CORE_DB_PASSWORD` đọc từ `compose.staging.env`, không in), dummy Fernet key (không phải secret thật), `--entrypoint python manage.py test <labels> --noinput`.

| Lần chạy | Revision | Labels | Kết quả |
|---|---|---|---|
| GREEN | `b51c95f23` | 13 (12 cũ + `identity_access.tests.test_broker_credentials`) | `Ran 130`, `FAILED (failures=6)`, exit 1 |
| AUX | `b51c95f23` | `manage.py check && makemigrations --check --dry-run` | exit 0 |
| BASELINE | `92d3126a5` | 12 cũ | `Ran 113`, `FAILED (failures=6)`, exit 1 |
| RED | `c585aed50` | 13 | `Ran 130`, `FAILED (failures=9, errors=14)`, exit 1 |

6 failure baseline trùng tên y hệt ở cả 3 lần (data_ingest: `test_tasks` 4, `test_backfill_tasks` 1, `test_backfill_integration` 1) → không có regression mới. Teardown: worktree removed + pruned, DB `DROP ... WITH (FORCE)`, `CONTAINERS_LEFT=0`, `SELECT count(*) ... LIKE '%b8_cred%'` = 0.

## 7. Findings (7 minor, 0 major, 0 blocker)

**B8-1 [MINOR] Nhánh throttle/row-lookup mới không có test.** `broker_credentials.py:16-24,:61-69` được B4 R1 yêu cầu (warn 1 lần/phiên) nhưng không test nào chạm; trong `SimpleTestCase` nhánh này còn bị `DatabaseOperationForbidden` nuốt. Impact: nhánh chạy trên đường realtime thật (khi row thiếu `realtime`) mà không có lưới. Đề xuất: 1 `TestCase` với row thật + assert warning 1 lần, ở slice follow-up. Owner: coordinator/B9.

**B8-2 [MINOR] `CREDENTIAL_DECRYPT_FAILED` có thể log 2 lần.** `get_system_broker_secrets` (`models.py:1044-1047`) gọi `get_secrets()` (log #1) trả None, rồi nhánh bổ sung `broker_credentials.py:62-69` gọi `get_secrets()` lần nữa (log #2) khi purpose chưa có trong `allowed_purposes`. Impact: nhiễu log/alert, không lộ secret. Đề xuất: tái dùng kết quả decrypt hoặc bỏ lần đọc thứ hai.

**B8-3 [MINOR] gates.md ghi sai số test delta.** `gates.md:51` viết "+14 new ... + 4 wiring - 1? = net +17"; thực tế `test_broker_credentials.py` có 13 test (10 resolver + 3 get_secrets) + 4 wiring = +17. Impact: chỉ ghi chép. Đề xuất: sửa dòng này ở B9.

**B8-4 [MINOR] Waiver push L-M07 thiếu evidence trong gates.md.** Commit `c585aed50` body ghi "L-M07 evidence in gates.md" nhưng gates.md không có mục waiver/3 lần đo đỏ. Lý do waiver có trong commit body (đúng yêu cầu brief), nhưng evidence được trỏ tới không tồn tại. Impact: quy trình. Đề xuất: bổ sung mục waiver vào gates.md hoặc sửa câu trỏ tới.

**B8-5 [MINOR] Plan §4.2 ("purpose gate giữ nguyên, không bypass") bị B4 R1 đảo.** Code `broker_credentials.py:52-69` đọc thẳng `cred.get_secrets()` khi purpose thiếu trong `allowed_purposes` → `allowed_purposes` trở thành advisory cho DNSE. B4-consensus:18 là quyết định hợp lệ sau 2 AGREE, nhưng plan chưa được cập nhật để phản ánh. Impact: thay đổi kiểm soát bảo mật phải hiện diện trong ledger. Đề xuất: coordinator ghi rõ quyết định B4 trong ledger/B9 và ops vẫn cập nhật `allowed_purposes` đúng hạn.

**B8-6 [MINOR] `bytes()` ra ngoài `try` trong `get_secrets()`.** `models.py:1005` `cipher = bytes(self.secrets_cipher or b'')` giờ chạy trước `try`; nếu giá trị không phải bytes-like (vd str do dữ liệu hỏng) sẽ raise thay vì trả `{}` như contract "không raise". Với `BinaryField` thật (bytes/memoryview) không xảy ra. Đề xuất: đưa vào trong try ở slice sau.

**B8-7 [MINOR] `rotation-runbook.md` mất dấu tiếng Việt.** Nội dung là ASCII thay dấu ("H? A", "H? B"). AC7 vẫn đạt: có `CREDENTIAL_DECRYPT_FAILED` (`:30`), `masked` (`:28`), rollback matrix (`:33-36`), quiesce (`:17,:25`), tách Hệ A/Hệ B, ghi overlap là follow-up (`:38-40`). Đề xuất: sửa encoding ở lần chạm kế tiếp.

## 8. Nợ trước/sau merge (brief #5)

- Ops thêm `realtime` vào `allowed_purposes`: ghi `CHƯA CHẠY` (`gates.md:66,:88`) ✅ đúng (không suy diễn PASS).
- Post-deploy smoke/verify §7: `CHƯA CHẠY` (`gates.md:89`) ✅ đúng (coordinator).
- Ledger/`CODE_CHANGE_AUDIT_LEDGER.md`/handoff/claim-close: chưa làm, claim còn `in-progress` ✅ thuộc B9.

## 9. Kết luận

Code làm đúng B4 + plan ở các điểm khóa (resolver SSOT, fail-closed, không log secret, 2 wiring đúng purpose, get_secrets phân biệt 2 trạng thái); scope sạch; mọi con số gates.md tái lập được độc lập trên VPS; không có blocker/major. AGREE + reservation với 7 minor ở §7 (không đòi sửa trước merge, theo dõi ở B9).