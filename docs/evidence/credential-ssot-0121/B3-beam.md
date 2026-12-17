# B3 verdict — CREDENTIAL-SSOT-0121 (S5a) — auditor slot `opencode-go/beam-contributor#max`

> Slice: `CREDENTIAL-SSOT-0121` · Branch `feat/credential-ssot-0121` · Worktree `D:\Mujoco Projects\wt\credential-ssot-0121`
> Plan reviewed: `docs/PLAN_CREDENTIAL_SSOT_0121.md` @ `e4462f93c` (HEAD hiện tại, khớp claim).
> Auditor: `opencode-go/beam-contributor#max` (Tier-E). Planner: `opencode/muse-ember-1.1-free#max`. Coordinator: `opencode-go/muse-ember-1.1-free`. Coder dự kiến: `opencode-go/iceman-contributor-free` (highest-variant: none-available). Auditor còn lại: `opencode-go/subq-savant-1.4-free#max`.
> Rule provider/slot (Owner 16/12): auditor độc lập tính theo **model+provider slot**, không theo family; hai auditor phải là hai slot khác nhau và khác coordinator/planner/coder; cùng model ở provider khác không tính là 1 auditor. Slot của tôi = `opencode-go/beam-contributor#max`, slot còn lại = `opencode-go/subq-savant-1.4-free#max` — khác nhau và khác muse-ember/iceman. Plan §0 khai báo auditor pair là hai subq slot; thực tế dispatch dùng beam + subq-go → coordinator phải cập nhật §0 + ledger trước B6 (R4).

## Verdict

**AGREE (with reservations R1–R5).** Plan kỹ thuật đúng, citation khớp code thật, scope/non-goals đúng claim, fail-closed nhất quán, không lấn S5b. Có 5 reservation phải đóng trước B6/deploy; không có blocker kỹ thuật nào buộc sửa plan trước khi code.

---

## 1. Bảng kiểm citation (§2 plan, đã tự mở file thật)

| # | Claim plan | File:line plan trích | Kết quả |
|---|---|---|---|
| 1 | Resolver SSOT §7.5, S5a trước S3, rollback fallback legacy | `DNSE_PRIMARY_STRATEGY_PLAN.md:177-187,:221,:48,:55` | ✓ khớp (chiến lược không nằm trong worktree này; plan tự báo nguồn) |
| 2 | Directive S5a: tạo resolver, sửa get_secrets, wire RT+backfill, AC +/-, rotation 2-key | Directive `:88,:37,:44` | ✓ khớp theo plan |
| 3 | `get_secrets()` nuốt lỗi decrypt trả `{}` | `identity_access/models.py:1000-1006` | ✓ khớp: `except Exception: return {}` |
| 4 | `SystemBrokerCredential`: 1 row/provider, Fernet JSON, allowed_purposes | `identity_access/models.py:960-987` (`:974` unique, `:977` cipher, `:978-979` purposes) | ✓ khớp |
| 5 | `get_system_broker_secrets` trả None khi chưa cấu hình/purpose/decrypt | `identity_access/models.py:1016-1034` (`secrets or None` `:1033-1034`) | ✓ khớp |
| 6 | Legacy fallback `(client_id, client_secret)` từ DNSECredential admin staff | `identity_access/models.py:1037-1056` | ✓ khớp |
| 7 | Fernet DNSE 1 key env, raise khi thiếu | `identity_access/models.py:878-896` (`_get_fernet:881-884`, decrypt `:894-896`) | ✓ khớp |
| 8 | Hệ mã hóa thứ 2 versioned SecretStore: `BROKER_SECRET_KEY` + retained `V<n>` | `vninvest_core/utils/encryption.py:23-31,:57-68`; hint `vninvest_core/checks.py:204-208` | ✓ khớp |
| 9 | `CORE_PAT_PEPPER` default dev — thuộc S5b | `identity_access/models.py:40` | ✓ khớp: `os.environ.get('CORE_PAT_PEPPER', 'dev-pat-pepper-...')` |
| 10 | `?token=` compat còn sống — thuộc S5b | `identity_access/ws_ticket.py:7,:79,:96` | ✓ khớp: `ws_ticket.py:7` + `:79` + `:91` (plan ghi `:96`; thực tế fallback `token=` ở `:91`; lệch nhỏ, không ảnh hưởng) |
| 11 | Realtime resolve duplicate, tạm purpose `backfill`, keys `client_id||api_key` | `market_data/vnbroker_adapter.py:239-263` (`:240` comment, `:252-253` keys, `:262` warning) | ✓ khớp |
| 12 | Realtime caller None = skip DNSE, không crash, không circuit | `market_data/vnbroker_adapter.py:317-320` | ✓ khớp |
| 13 | Backfill resolve duplicate riêng, abort khi None | `data_ingest/tasks.py:2687-2703` (abort `:2700-2702`), provider fail-closed `:2640-2655` | ✓ khớp |
| 14 | Migration gốc set secrets mặc định `client_id/client_secret`, `allowed_purposes=['backfill']` | `identity_access/migrations/0027_system_broker_credential.py:24-26` | ✓ khớp (run_python `_copy_system_dnse` `allowed_purposes: ['backfill']`) |
| 15 | `VALID_PURPOSES` SOC chưa có `realtime`; view reject 400 | `service_ops/domain_configs/broker.py:14`; `service_ops/views/broker.py:555-558` | ✓ khớp |
| 16 | Test hiện hữu patch `identity_access.models.*` và `_resolve_dnse_realtime_credentials` | `market_data/tests/test_vnbroker_intraday_dnse_rt.py:68-69`; `market_data/tests/test_provider_metrics.py:281,:298`; `data_ingest/tests/test_backfill_tasks.py:42-91` | ✓ khớp |
| 17 | `masked_preview()` duyệt `get_secrets().items()` — contract dict, không raise | `identity_access/models.py:1008-1013` | ✓ khớp |
| 18 | `identity_access/broker_credentials.py` chưa tồn tại | kiểm trực tiếp | ✓ khớp (file không có) |

Kết luận citation: **không có citation sai materially**. Lệch nhỏ duy nhất: ws_ticket fallback `token=` ở `:91` thay vì `:96` (plan ghi `:96`); không ảnh hưởng scope.

---

## 2. Đánh giá độc lập các điểm trọng tâm

### 2.1 `get_secrets()` trả `{}` + log thay vì raise (Q2)

**Quyết định của planner: chấp nhận, có reservation.**

- Caller thật cần dict, không phải exception: `masked_preview()` duyệt `.items()` (`models.py:1010`), `get_system_broker_secrets` dùng `secrets or None` (`:1033-1034`), SOC rotate đọc `old_secrets = cred.get_secrets()` để so plaintext (`service_ops/views/broker.py:564`), SOC test-connection truyền thẳng vào `dnse_schema.test_connection(cred.get_secrets())` (`service_ops/tasks.py:1404`). Raise sẽ biến preview/rotate/test-connection thành 500/traceback — blast radius ngoài claim. Plan đúng khi giữ contract.
- Fail-closed vẫn đạt được qua `get_system_broker_secrets` → `secrets or None` → resolver → `None`; caller realtime skip, backfill abort. Không cần exception để fail-closed.
- Log mã `CREDENTIAL_DECRYPT_FAILED` + `provider` + `error_type` đủ cho vận hành cơ bản (phân biệt not-configured không log vs decrypt-fail log). **Nhưng** differentiation chỉ qua log string, không qua return/flag — caller SOC không biết decrypt fail programmatically; `old_secrets={}` có thể khiến rotate ghi đè và che mất sự cố.
- Precedent `SecretStore` raise `SecretKeyMissingError` (`encryption.py:34-40`) là đường đọc store có caller xử lý riêng; `get_secrets()` không có caller xử lý riêng → giữ contract là hợp lý trong S5a.

**Reservation R2:** AC3 nên assert thêm (a) log record level = `ERROR`, (b) đúng 1 record, (c) không có exception propagate; và runbook/SOC nên ghi rõ decrypt-fail → preview rỗng + test-connection fail. Siết chặt typed exception để lại S5b.

### 2.2 Resolver: ưu tiên system → legacy; half-override/alias; fail-closed; circular import; cache/N+1 (Q3)

- Ưu tiên system rồi legacy: đúng §3.1; pseudocode khớp.
- Half-override: nếu chỉ một nửa override thì bỏ override, dùng cặp mặc định — đúng, tránh ghép nửa. ✓
- Alias keys `client_id||api_key` và `client_secret||api_secret`: khớp 2 caller hiện tại (backfill chỉ `client_*`, adapter cả hai). ✓
- Fail-closed `None`: mọi nhánh (invalid purpose, import fail, system fail, legacy fail, no creds) trả `None`, không raise. ✓
- Circular import: dynamic `from identity_access import models as _models` trong thân hàm; `models.py` không import `broker_credentials`; `apps.py` không import nó. ✓
- Cache: không cache, resolve mỗi lần — đúng như hiện tại; nhưng resolver có thể được gọi mỗi symbol/request (realtime `_fetch_intraday_frame` `vnbroker_adapter.py:317`, backfill task `tasks.py:2687`) → repeated DB query system+legacy. Plan thừa nhận latency CHƯA ĐO. **Reservation R3:** ghi rõ N+1 trong evidence; nếu đo thấy vấn đề, follow-up cache có invalidation (không thêm trong S5a).

### 2.3 `VALID_PURPOSES` thiếu `realtime` (Q4)

- Plan không tự sửa `service_ops/**` (đúng claim) và đề xuất 2 đường: Django shell ở deploy HOẶC amend claim trước B6. ✓ đúng quy trình.
- Shell path hiện mới tham chiếu §4.2, **chưa có lệnh exact + verify + rollback** trong §7 (chỉ "cập nhật theo §4.2"). Nếu coordinator chọn shell, phải bổ sung lệnh exact + verify `allowed_purposes` + masked preview + rollback (revert purposes) trước deploy.
- **Recommendation (R1):** amend claim thêm `service_ops/domain_configs/broker.py` (và view validation nếu dùng chung hằng số) trước B6 là đường sạch hơn, vì shell bypass SOC audit và không để lại trace. Nếu không amend, shell phải có exact command + verify + rollback.

### 2.4 Rotation runbook Hệ A/B (Q5)

- §5 tách bạch Hệ A (versioned SecretStore) vs Hệ B (Fernet đơn key), backup ciphertext, re-encrypt in-process, đổi env + restart, verify (masked tail + `source_store` + không `CREDENTIAL_DECRYPT_FAILED` + SOC test-connection), rollback, và ghi rõ Hệ B overlap là follow-up. ✓
- AC7 kiểm bằng grep markers. ✓
- Bước re-encrypt in-process (đổi env trong phiên shell) chưa từng thực thi trên staging — plan tự ghi `CHƯA XÁC MINH`. ✓ trung thực.
- Khả thi trên staging: `_get_fernet()` đọc env mỗi lần (`models.py:881`) nên đổi `os.environ` trong cùng phiên shell có hiệu lực; single-threaded shell OK. ✓

### 2.5 AC1–AC7 đo được? Fail-before thật sự đỏ? Thiếu AC? (Q6)

- AC1–AC4, AC6 có Given/When/Then với assertEqual giá trị thật (K/S sentinel) — đo được. ✓
- AC5 baseline pre-existing khóa trước khi sửa code, labels đầy đủ. ✓
- AC7 grep markers. ✓
- Fail-before đỏ trên code cũ: `broker_credentials` chưa tồn tại → import error RED; `get_secrets` decrypt test RED vì code cũ nuốt lỗi không log. Plan ghi rõ RED không chỉ import (AC3 log test đỏ thật). ✓ L-V04 có dương tính roundtrip.
- **Thiếu/đề xuất thêm (minor, R5):** (a) AC6 nên assert kết quả trả về (giá trị thật) khi exception chứa secret — plan có ghi nhưng test list chưa đặt tên rõ; (b) AC1 override chỉ hỗ trợ `*_client_id/*_client_secret`, không hỗ trợ `*_api_key/*_api_secret` override — cân nhắc hỗ trợ cả hai cho nhất quán alias; (c) không có AC cho "resolver không gọi get_secrets quá nhiều lần" — không bắt buộc, nhưng N+1 (R3) nên có smoke count.

### 2.6 SCOPE/non-goals đúng, lessons checklist đúng file thật (Q7)

- SCOPE khớp CAS claim (`packages/core/backend/src/identity_access/**`, tasks.py khối credential, vnbroker_adapter `_resolve...`, market_data tests, evidence). ✓
- Non-goals đúng: không tắt `?token=`, không đổi pepper, không sửa service_ops, không migration, không cache, không previous-key, không widget, không S3. ✓
- Lessons checklist: L-002 `multi-agent.md:19`, L-M02 `:94`, L-005 `:55`, L-B01 `backend.md:6`, L-B02 `:20`, L-V01 `verification.md:10`, L-V04 `:73`, L-G02 `build-gates.md:19`, L-M08 `multi-agent-2.md:48` — đã tự mở, đúng nội dung. ✓

---

## 3. Điểm đúng cần giữ (coder không được làm lệch)

1. **Dynamic module call** `from identity_access import models as _models` trong thân hàm (§3.1.3) — khóa patch-point và tránh circular import; import tĩnh sẽ làm suite hiện hữu xanh giả/đỏ giả.
2. **Fail-closed `None` + không raise** vào caller; caller giữ semantics realtime skip / backfill abort.
3. **Không log secret/ciphertext/`str(exc)`** ở mọi đường; chỉ `type(exc).__name__` + provider/purpose.
4. **Half-override không ghép nửa** (thiếu một nửa → dùng cặp mặc định).
5. **Alias keys** `client_id||api_key`, `client_secret||api_secret`.
6. **Invalid purpose** không gọi system/legacy, chỉ log độ dài.
7. **Không migration, không cache, không sửa service_ops** trong S5a.
8. **Rollback = revert code** (contract `get_secrets()` trả `{}` không đổi) — giữ fallback legacy trong resolver.
9. **AC3 dương tính roundtrip** `set_secrets` → `get_secrets` assertEqual (khóa L-V04).
10. **Rotation runbook tách Hệ A/Hệ B**, ghi rõ Hệ B overlap là follow-up chưa triển khai (không mô tả như đã có).

---

## 4. Reservations (phải đóng trước B6/deploy)

- **R1 — `VALID_PURPOSES` thiếu `realtime`** (`service_ops/domain_configs/broker.py:14`, view reject `:555-558`). Plan cho 2 đường. Khuyến nghị: amend claim thêm `service_ops/domain_configs/broker.py` (+ view nếu dùng chung hằng số) trước B6 (sạch, có audit). Nếu chọn shell: bổ sung lệnh exact + verify + rollback vào §7 trước deploy. Coordinator quyết định và ghi evidence.
- **R2 — `get_secrets()` chỉ phân biệt trạng thái qua log.** AC3 nên assert log level ERROR + đúng 1 record + không propagate exception. SOC rotate/test-connection khi decrypt fail (`old_secrets={}`) phải được ghi nhận trong runbook; typed exception để lại S5b.
- **R3 — Hiệu năng/N+1.** Resolver không cache (như hiện tại); đo latency/count trên staging, ghi evidence; nếu có vấn đề, follow-up cache có invalidation, không thêm trong S5a.
- **R4 — Identity block §0.** Plan khai auditor pair là hai subq slot, thực tế dispatch dùng `opencode-go/beam-contributor#max` + `opencode-go/subq-savant-1.4-free#max`. Coordinator cập nhật §0 + ledger với slot thật trước B6; đảm bảo khác coordinator/planner/coder family.
- **R5 — AC minor.** (a) AC6 assert kết quả trả về khi exception chứa secret; (b) cân nhắc override alias `*_api_key/*_api_secret` cho nhất quán; (c) smoke count `get_secrets` calls nếu audit hiệu năng.

## 5. Kết luận cho coordinator

Plan `CREDENTIAL-SSOT-0121` đủ điều kiện vào B5 (claim + code) sau khi coordinator đóng R1 và R4. R2/R3/R5 có thể đóng trong coder step/evidence mà không chặn plan. Không có NEED_REVISION kỹ thuật.

---
*Auditor: `opencode-go/beam-contributor#max` · B3 independent · không đọc verdict slot kia trước khi chốt.*