# PLAN: CREDENTIAL-SSOT-0121 — S5a resolver SSOT + phân biệt lỗi giải mã credential

> Slice ID: `CREDENTIAL-SSOT-0121` (S5a của chiến lược DNSE-primary) · Branch: `feat/credential-ssot-0121` · Worktree: `D:\Mujoco Projects\wt\credential-ssot-0121` · HEAD khi lập plan: `38f0e429a7f57af9ef6feb703a6cea61091ef66b`.
> Tác giả plan: planner Tier-E (opencode/muse-ember-1.1-free#max). Chỉ planning + file plan này, **KHÔNG sửa source**.
> Nguồn chỉ đạo: strategy rev2 `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` (§7.5, mục S5a); Binding Directive Owner `DNSE_PRIMARY_EXECUTIVE_APPRAISAL_AND_DIRECTIVE.md` (Q1, Q8, S5a/S5b); plan tiền nhiệm cùng pattern `docs/PLAN_INTRADAY_DNSE_RT_1217.md`.

## 0. Identity (bắt buộc, khai trước vòng audit)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode/muse-ember-1.1-free#max
coder: opencode-go/iceman-contributor-free (highest-variant: none-available)
auditors: opencode-go/subq-savant-1.4-free#max, opencode/subq-savant-1.4-free#max
```

- Auditor độc lập theo model+provider slot; coordinator phải re-check identity thật từ system-reported trước khi dispatch và ghi vào brief/ledger. Thiếu 1 trong 2 auditor đủ điều kiện => ghi `CHƯA CHẠY` + blocker, không chạy 1 auditor.
- Claim slice này dẫn chứng bằng CAS thật: `git show origin/vnsc-claims:CREDENTIAL-SSOT-0121.json` (agent `credential-ssot-0121`, branch `feat/credential-ssot-0121`, status `in-progress` tại thời điểm lập plan), không trích commit closeout slice cũ.

`Lessons áp dụng: [L-002, L-M02-multi-agent, L-005, L-B01, L-B02, L-V01, L-V04, L-G02, L-M08]`

Checklist (nội dung đúng file thật, kèm citation):

- [ ] L-002 (`docs/LESSONS/multi-agent.md:19`): khai claim TRƯỚC khi sửa dòng đầu tiên — proof bằng CAS claim thật (`claim:sync` / `git show origin/vnsc-claims:<ID>.json`), không có ngoại lệ theo ngữ cảnh.
- [ ] L-M02-multi-agent (`docs/LESSONS/multi-agent.md:94`): tên branch phải là `feat/<tên-agent>` đúng y ký tự — slice này `feat/credential-ssot-0121` khớp agent `credential-ssot-0121` trong CAS claim; lệch 1 chữ là preflight chặn commit của chính mình.
- [ ] L-005 (`docs/LESSONS/multi-agent.md:55`): không tạo worktree mới khi hook chưa commit thay đổi — `git status --short` sạch + hook verify trước worktree mới.
- [ ] L-B01 (`docs/LESSONS/backend.md:6`): BE test KHÔNG chạy trên SQLite — migration dùng tính năng Postgres (`array_agg`, `identity_access/9000_auth_user_email_ci_unique.py:60`); phải Postgres + DB riêng, thiếu env ghi `CHƯA CHẠY`.
- [ ] L-B02 (`docs/LESSONS/backend.md:20`): test của cùng 1 slice có thể nằm ở 2 thư mục khác nhau — xác nhận đường dẫn đúng (`packages/core/backend/src/<app>/tests/`) trước khi kết luận lỗi code khi gặp `ModuleNotFoundError`.
- [ ] L-V01 (`docs/LESSONS/verification.md:10`): phép đo sai vẫn trông hợp lý — mọi script đo phải có control biết trước đáp án; control hỏng => cả lô số vô giá trị. Áp dụng cho RED/GREEN: test dương tính AC1 là control của các assert âm tính.
- [ ] L-V04 (`docs/LESSONS/verification.md:73`): test "XANH" vì fixture sai — assert giá trị THẬT đi tới chỗ cần kiểm và mỗi khẳng định phủ định (None/skip/không secret) phải có test dương tính đi kèm.
- [ ] L-G02 (`docs/LESSONS/build-gates.md:19`): KHÔNG báo "PASS" cho thứ chưa chạy — ghi `CHƯA CHẠY` kèm lý do; phân biệt PASS/FAIL/CHƯA CHẠY xuyên suốt.
- [ ] L-M08 (`docs/LESSONS/multi-agent-2.md:48`): đọc `docs/STAGING_VPS_RUNBOOK.md` §12 TRƯỚC mọi thí nghiệm; BE test chạy VPS staging, cấm Docker local; kết thúc dọn DB tạm (`DROP DATABASE ... WITH (FORCE)`), worktree tạm, container tạm kể cả khi test đỏ.

## 1. Mục tiêu + nguyên tắc

**Mục tiêu (đo được):** một resolver SSOT duy nhất `resolve_dnse_credentials(purpose)` cho DNSE realtime + backfill, ưu tiên `SystemBrokerCredential(provider='dnse')`, fallback legacy `get_system_provider_credentials()` có WARNING; `get_secrets()` phân biệt "chưa cấu hình" vs "lỗi giải mã" bằng log mã `CREDENTIAL_DECRYPT_FAILED`; hai caller hiện tại (realtime tape + backfill) dùng chung resolver; fail-closed (thiếu/decrypt lỗi => `None`, caller quyết skip/abort như hiện tại); không log secret/ciphertext; rotation 2-key overlap được tài liệu hóa (không đổi key thật trong slice này).

**Nguyên tắc:**

1. Fail-closed cho credential (strategy §7.5 `DNSE_PRIMARY_STRATEGY_PLAN.md:177-187`, Directive Q1/S5a `:37,:88`): resolver KHÔNG raise vào caller; trả `None` + log mã lỗi. Caller giữ nguyên semantics hiện tại (realtime: skip DNSE không record circuit; backfill: abort `no_system_credentials`).
2. Không log secret/ciphertext/traceback chứa chúng ở bất kỳ đường nào (kể cả khi exception message chứa sentinel — chỉ log `type(exc).__name__`).
3. Q1 giữ 1 row hệ thống: `SystemBrokerCredential.provider unique=True` (`identity_access/models.py:973-976`) — S5a KHÔNG đổi schema; per-purpose override nằm trong JSON secrets của row hiện hữu.
4. Rollback = giữ fallback legacy (Directive S5a rollback `:88`): không migration DB trong slice này nên revert code là rollback đủ.
5. Tách S5b rõ ràng (Q8): KHÔNG tắt `?token=` compat, KHÔNG đổi `CORE_PAT_PEPPER` trong slice này.

## 2. Bằng chứng đã tự mở đọc (HEAD `38f0e429a`)

| # | Claim | File:line đã tự đọc | Kết quả |
|---|---|---|---|
| 1 | Resolver SSOT là kiến trúc đích §7.5; S5a bắt buộc trước S3; rollback giữ fallback legacy | `DNSE_PRIMARY_STRATEGY_PLAN.md:177-187` (§7.5), `:221` (S5a), `:48` (Q1), `:55` (Q8) | khớp |
| 2 | Directive chốt S5a: tạo `broker_credentials.py::resolve_dnse_credentials`, sửa `get_secrets()`, wire RT-1217 + backfill, AC dương tính + âm tính L-V04, tài liệu rotation 2-key | Directive `:88` (S5a), `:37` (Q1 một key chung), `:44` (Q8 tách S5a/S5b) | khớp |
| 3 | `get_secrets()` nuốt lỗi giải mã trả `{}` — không phân biệt chưa cấu hình vs decrypt lỗi | `identity_access/models.py:1000-1006` | khớp: `except Exception: return {}` |
| 4 | `SystemBrokerCredential`: 1 row/provider, secrets Fernet JSON, `allowed_purposes` JSON | `identity_access/models.py:960-987` (unique `:974`, cipher `:977`, purposes `:978-979`) | khớp |
| 5 | `get_system_broker_secrets(provider, purpose)` trả None khi chưa cấu hình / purpose không được phép / decrypt lỗi (qua `{}`) | `identity_access/models.py:1016-1034` (`secrets or None` `:1033-1034`) | khớp |
| 6 | Legacy fallback trả `(client_id, client_secret)` từ DNSECredential admin staff | `identity_access/models.py:1037-1056` | khớp |
| 7 | Fernet DNSE dùng 1 key env duy nhất, raise khi thiếu key | `identity_access/models.py:878-896` (`_get_fernet:881-884`, decrypt `:894-896`) | khớp: chưa có MultiFernet/previous-key |
| 8 | Hệ mã hóa thứ 2 (versioned) đã có cho SecretStore: `BROKER_SECRET_KEY` + retained `BROKER_SECRET_KEY_V<n>` | `vninvest_core/utils/encryption.py:23-31,:57-68`; hint rotate `vninvest_core/checks.py:204-208` | khớp: 2 hệ mã hóa song song, rotation khác nhau (xem §5) |
| 9 | `CORE_PAT_PEPPER` có default dev — thuộc S5b, KHÔNG đụng slice này | `identity_access/models.py:40` | khớp |
| 10 | `?token=` compat còn sống — thuộc S5b, KHÔNG tắt slice này | `identity_access/ws_ticket.py:7,:79,:96` | khớp |
| 11 | Realtime resolve hiện tại: duplicate logic, tạm dùng purpose `backfill` tới S5a, keys `client_id||api_key` | `market_data/vnbroker_adapter.py:239-263` (comment `:240`, lấy keys `:252-253`, warning `:262`) | khớp |
| 12 | Realtime caller xử lý None = skip DNSE, không crash, không record circuit | `market_data/vnbroker_adapter.py:317-320` | khớp |
| 13 | Backfill resolve hiện tại: duplicate logic riêng (chỉ `client_id/client_secret`), fallback legacy, abort khi None | `data_ingest/tasks.py:2687-2703` (abort dict `:2700-2702`), provider resolve fail-closed về dnse `:2640-2655` | khớp |
| 14 | Migration gốc set secrets mặc định `client_id/client_secret`, `allowed_purposes=['backfill']` | `identity_access/migrations/0027_system_broker_credential.py:24-26` | khớp |
| 15 | VALID_PURPOSES của SOC chưa có `realtime` — set `realtime` qua SOC view sẽ bị reject 400 | `service_ops/domain_configs/broker.py:14`; `service_ops/views/broker.py:555-558` | **lệch với Q1** — xử lý ở §4.3 |
| 16 | Test hiện hữu patch vào `identity_access.models.*` (RT + backfill suites) và patch `_resolve_dnse_realtime_credentials` trên adapter | `market_data/tests/test_vnbroker_intraday_dnse_rt.py:68-69`; `market_data/tests/test_provider_metrics.py:281,:298`; `data_ingest/tests/test_backfill_tasks.py:42-91` | khớp: giữ patch-point này (§4.1) |
| 17 | `masked_preview()` duyệt `get_secrets().items()` — contract dict, không được raise | `identity_access/models.py:1008-1013` | khớp |
| 18 | File `identity_access/broker_credentials.py` chưa tồn tại | kiểm trực tiếp trên worktree | khớp: tạo mới trong S5a |

**CHƯA XÁC MINH** (ghi rõ, không suy diễn): key names thật trên row staging (plan hỗ trợ cả hai họ tên ở §3.1); `allowed_purposes` hiện tại trên staging; latency resolver (không cache, 1–2 query/lần gọi như hiện tại); quy trình rotate `DNSE_CREDENTIAL_FERNET_KEY` chưa từng thực thi trên staging (chỉ tài liệu ở §5).

## 3. Thiết kế chi tiết (cho coder)

### 3.1 File mới `identity_access/broker_credentials.py` — `resolve_dnse_credentials(purpose)`

Signature khóa (Directive S5a `:88`):

```python
def resolve_dnse_credentials(purpose: str) -> tuple[str, str, str] | None:
    """Trả (api_key, api_secret, source_store) hoặc None fail-closed.
    source_store: 'system_broker' | 'legacy_admin'. Không raise, không log secret.
    """
```

Luật cứng:

1. **Purpose validation trước mọi lookup:** `p = str(purpose or '').strip().lower()`; chỉ chấp nhận `p in ('realtime', 'backfill')` (Q1 + 2 caller duy nhất của S5a). Sai/thiếu purpose => `logger.warning` (chỉ ghi độ dài/loại, không ghi giá trị purpose thô nếu nó có thể là sentinel) + trả `None` ngay — KHÔNG gọi system, KHÔNG fallback legacy (khóa AC âm tính "sai purpose").
2. **Không cache:** resolve mỗi lần gọi (rotation hiệu lực ngay lượt sau), giống hành vi hiện tại ở adapter `vnbroker_adapter.py:239-263` và tasks `tasks.py:2687-2703`.
3. **Dynamic module call (khóa patch-point):** trong thân hàm, `from identity_access import models as _models` rồi gọi `_models.get_system_broker_secrets(...)` / `_models.get_system_provider_credentials()` tại thời điểm chạy — KHÔNG `from identity_access.models import get_...` ở top-level. Lý do: các suite hiện hữu patch `identity_access.models.*` (`test_vnbroker_intraday_dnse_rt.py:68-69`, backfill suites) và một số test gán trực tiếp thuộc tính module; import top-level sẽ đóng băng reference cũ và làm các test đó xanh giả/đỏ giả. Import lazy trong hàm cũng tránh circular import (identity_access không import adapter/tasks).
4. **Ưu tiên system:** `secrets = _models.get_system_broker_secrets('dnse', p)` trong try/except — exception chỉ log `type(exc).__name__`, coi như `secrets = None` rồi đi tiếp fallback (không raise). Nếu `secrets` là dict:
   - **Per-purpose override (thiết kế mới, khóa format):** nếu CẢ HAI `f'{p}_client_id'` và `f'{p}_client_secret'` đều là str không rỗng => dùng cặp override này. Override thiếu một nửa => bỏ qua override, dùng cặp mặc định (không ghép nửa override với nửa mặc định).
   - **Cặp mặc định:** `api_key = secrets.get('client_id') or secrets.get('api_key')`, `api_secret = secrets.get('client_secret') or secrets.get('api_secret')` (hợp nhất hai họ tên đang dùng lệch nhau: backfill chỉ đọc `client_*` ở `tasks.py:2695-2696`, adapter đọc cả hai ở `vnbroker_adapter.py:252-253`).
   - Đủ cả hai không rỗng => `return (api_key, api_secret, 'system_broker')`. Thiếu một trong hai => coi như system unavailable, xuống bước 5.
5. **Fallback legacy (chỉ khi system unavailable vì chưa cấu hình/thiếu purpose/giải mã lỗi/thiếu key):** `logger.warning('DNSE system credential unavailable purpose=%s; falling back to legacy admin credential', p)` (không secret), rồi `creds = _models.get_system_provider_credentials()` trong try/except (chỉ log type). Có đủ cặp => `return (creds[0], creds[1], 'legacy_admin')`.
6. **Fail-closed cuối:** cả hai nguồn đều không có => `logger.warning('DNSE credentials unavailable purpose=%s: no system or legacy credential', p)` + `return None`. Không raise.
7. Logger: `logging.getLogger(__name__)` trong module mới. Cấm format chứa biến secret/ciphertext/`str(exc)`/`exc_info`.
8. Giới hạn đã biết (ghi trung thực để auditor xét): khi system row tồn tại nhưng decrypt lỗi, `get_secrets()` trả `{}` nên resolver đi xuống fallback legacy kèm WARNING — lỗi decrypt vẫn hiện qua ERROR `CREDENTIAL_DECRYPT_FAILED` ở `get_secrets()` (§3.2) ngay trước đó, không im lặng. Việc chặn fallback khi decrypt lỗi là siết chặt follow-up (S5b), ngoài S5a vì Directive chốt rollback = giữ fallback.

Pseudocode chuẩn:

```python
_VALID_PURPOSES = ('realtime', 'backfill')

def resolve_dnse_credentials(purpose):
    p = str(purpose or '').strip().lower()
    if p not in _VALID_PURPOSES:
        logger.warning('DNSE credential resolve skipped: invalid purpose (len=%s)', len(str(purpose or '')))
        return None
    try:
        from identity_access import models as _models
    except Exception as exc:
        logger.error('DNSE credential unavailable purpose=%s: import failed error_type=%s', p, type(exc).__name__)
        return None
    secrets = None
    try:
        secrets = _models.get_system_broker_secrets('dnse', p)
    except Exception as exc:
        logger.error('DNSE system credential lookup failed purpose=%s error_type=%s', p, type(exc).__name__)
    if isinstance(secrets, dict) and secrets:
        ov_k = secrets.get(f'{p}_client_id')
        ov_s = secrets.get(f'{p}_client_secret')
        if ov_k and ov_s:
            return (str(ov_k), str(ov_s), 'system_broker')
        api_key = secrets.get('client_id') or secrets.get('api_key')
        api_secret = secrets.get('client_secret') or secrets.get('api_secret')
        if api_key and api_secret:
            return (str(api_key), str(api_secret), 'system_broker')
    logger.warning('DNSE system credential unavailable purpose=%s; falling back to legacy admin credential', p)
    try:
        creds = _models.get_system_provider_credentials()
    except Exception as exc:
        logger.error('DNSE legacy credential lookup failed purpose=%s error_type=%s', p, type(exc).__name__)
        return None
    if creds and creds[0] and creds[1]:
        return (str(creds[0]), str(creds[1]), 'legacy_admin')
    logger.warning('DNSE credentials unavailable purpose=%s: no system or legacy credential', p)
    return None
```

### 3.2 Sửa `SystemBrokerCredential.get_secrets()` (`identity_access/models.py:1000-1006`)

**Quyết định của planner: `return {}` + log mã lỗi — KHÔNG raise.** Lý do (đã đối chiếu mọi caller thật):

1. Contract hiện tại là dict ở mọi caller: `masked_preview()` duyệt `.items()` (`models.py:1010`), `get_system_broker_secrets` dùng `secrets or None` (`models.py:1033-1034`), SOC rotate đọc `old_secrets = cred.get_secrets()` để so plaintext (`service_ops/views/broker.py:562-566`), SOC test-connection truyền thẳng vào schema test (`service_ops/tasks.py:1404`). Raise sẽ biến các đường SOC preview/rotate/test-connection (ngoài claim S5a) thành 500 + traceback — blast radius ngoài phạm vi và ngoài claim.
2. Phân biệt hai trạng thái đạt được bằng log thay vì exception: trạng thái "chưa cấu hình" (cipher rỗng) vs "lỗi giải mã" (cipher không rỗng nhưng decrypt/parse hỏng). Resolver ở trên vẫn fail-closed theo `None`.
3. Precedent cùng repo nghiêng về không nuốt im lặng nhưng cũng không tự raise tràn: `SecretStore` raise `SecretKeyMissingError` có chủ đích cho đường đọc secret store (`encryption.py:34-40,:67-68`) — nhưng đường đó có caller xử lý riêng; `get_secrets()` thì không, và đổi contract raise là breaking change cần slice riêng chạm mọi caller SOC. S5a chọn giữ contract, chỉ hết "nuốt im lặng".

Hành vi mới khóa:

```python
def get_secrets(self) -> dict:
    import json
    cipher = bytes(self.secrets_cipher or b'')
    if not cipher:
        return {}  # chưa cấu hình: không log lỗi
    try:
        data = json.loads(_decrypt_credential(cipher))
    except Exception as exc:
        logger.error('CREDENTIAL_DECRYPT_FAILED provider=%s error_type=%s',
                     self.provider, type(exc).__name__)
        return {}
    if not isinstance(data, dict):
        logger.error('CREDENTIAL_DECRYPT_FAILED provider=%s error_type=NonDictPayload',
                     self.provider)
        return {}
    return data
```

- Bổ sung `import logging` + `logger = logging.getLogger(__name__)` ở đầu `identity_access/models.py` (file hiện chưa có logger module-level — đã kiểm).
- Cấm `logger.exception(...)`, cấm ghi `str(exc)`/ciphertext: message của một số exception parse có thể chứa fragment plaintext; chỉ ghi `type(exc).__name__` + `provider`.
- KHÔNG đổi signature/contract của `get_system_broker_secrets()` (`models.py:1016-1034`) và `masked_preview()`.

### 3.3 Wire realtime — `market_data/vnbroker_adapter.py::_resolve_dnse_realtime_credentials`

Thay thân hàm hiện tại (`vnbroker_adapter.py:239-263`, logic duplicate + purpose tạm `backfill` ở `:240,:248`) bằng wrapper mỏng giữ nguyên tên/signature (để `test_provider_metrics.py:281,:298` patch `va._resolve_dnse_realtime_credentials` vẫn trúng):

```python
def _resolve_dnse_realtime_credentials() -> tuple[str | None, str | None]:
    try:
        from identity_access.broker_credentials import resolve_dnse_credentials
    except Exception:
        return None, None
    resolved = resolve_dnse_credentials('realtime')
    if resolved is None:
        return None, None
    return resolved[0], resolved[1]
```

- Caller `_fetch_intraday_frame` (`vnbroker_adapter.py:317-320`) giữ nguyên: None => skip DNSE + warning, không record circuit, VCI/KBS chạy tiếp.
- Import lazy trong hàm (mẫu pattern tasks `:2687-2690` + ghi chú circular-import plan tiền nhiệm §7.2) để patch `identity_access.broker_credentials.resolve_dnse_credentials` trúng ở wiring test và tránh circular import.
- Ý nghĩa purpose đổi `backfill` (tạm) -> `realtime`: xem prerequisite ops ở §4.3 — nếu row staging chưa thêm `realtime`, resolver trả legacy kèm WARNING (đường nhận biết được), không im lặng.

### 3.4 Wire backfill — `data_ingest/tasks.py::backfill_intraday_tick_system`

Thay khối đọc credential hiện tại (`tasks.py:2687-2703`) bằng resolver, giữ nguyên dict abort:

```python
    from identity_access.broker_credentials import resolve_dnse_credentials

    resolved = resolve_dnse_credentials('backfill')
    if resolved is None:
        logger.warning('backfill_intraday_tick_system: no system provider credentials — abort. symbol=%s date=%s',
                       symbol_upper, trade_date)
        return {'status': 'aborted', 'reason': 'no_system_credentials', 'symbol': symbol_upper, 'date': trade_date}
    api_key, api_secret, _source_store = resolved  # không log
```

- Giữ nguyên `_resolve_system_backfill_provider()` (`tasks.py:2640-2655`): resolver DNSE-specific (Directive S5a) nên provider luôn `dnse`; hàm này còn consumer/test khác (`service_ops/tests/test_broker_runtime.py:77` dùng gián tiếp qua runtime) — không xóa trong S5a.
- Abort dict shape giữ nguyên y hệt (`tasks.py:2700-2702`) để không phá caller/test hiện hữu.

## 4. Purpose `realtime` và `allowed_purposes` — prerequisite ops (điểm auditor phải xét)

### 4.1 Hiện trạng lệch (đã tự đọc)

- Row gốc chỉ được cấp `allowed_purposes=['backfill']` (`migrations/0027_system_broker_credential.py:26`); verbose_name model liệt kê `backfill/snapshot/signal` (`models.py:978-979`).
- SOC VALID_PURPOSES = `('backfill', 'snapshot', 'signal')` (`service_ops/domain_configs/broker.py:14`); SOC view reject purpose ngoài danh sách bằng 400 (`service_ops/views/broker.py:555-558`). => Coder KHÔNG set được `realtime` qua SOC UI trong claim hiện tại.
- Directive Q1 yêu cầu row hiện hữu có `allowed_purposes=['backfill','realtime']` (Directive `:37`).

### 4.2 Quyết định trong S5a (không tự mở rộng claim)

1. Resolver dùng purpose hợp lệ `('realtime','backfill')` cho DNSE (§3.1) và gọi `get_system_broker_secrets('dnse', p)` đúng purpose đó — purpose gate giữ nguyên, không bypass.
2. Deploy/verify (§7 Bước 7) bắt buộc kiểm tra + cập nhật row staging thêm `realtime` bằng Django shell trên VPS (lệnh mẫu trong §7, chỉ in `allowed_purposes` + masked preview, không in secret) HOẶC coordinator amend claim thêm `service_ops/domain_configs/broker.py` (+ view validation dùng chung hằng số) trước B6 nếu ops không cho phép shell. Coder KHÔNG tự sửa file ngoài claim; vướng thì dừng ở blocker ghi rõ trong evidence.
3. Nếu row chưa chứa `realtime` tại thời điểm deploy: realtime rơi xuống legacy kèm WARNING `source_store='legacy_admin'` — hành vi này phải xuất hiện trong evidence verify (không coi là PASS im lặng), backfill (purpose `backfill`) không bị ảnh hưởng.

## 5. Tài liệu rotation 2-key overlap (ghi trong plan này + coder chép vào evidence)

Hai hệ mã hóa đang song song — runbook phải tách bạch, không trộn:

**Hệ A — `BROKER_SECRET_KEY` versioned (SecretStore cho UserBrokerConfig):** đã có overlap thật: key cũ giữ ở `BROKER_SECRET_KEY_V<n>` chỉ-đọc, key mới ở `BROKER_SECRET_KEY` + `BROKER_SECRET_VERSION`, re-encrypt bằng `SecretStore.reencrypt()`, rồi mới promotion/drop key cũ (`encryption.py:28-31`, hint `checks.py:204-208`).

**Hệ B — `DNSE_CREDENTIAL_FERNET_KEY` (UserDNSECredential + SystemBrokerCredential):** hiện chỉ 1 Fernet key, `_get_fernet()` đọc env mỗi lần (`models.py:878-896`), chưa có previous-key/MultiFernet. Quy trình an toàn HIỆN NAY (không có overlap đọc được):

1. Backup ciphertext các row (`secrets_cipher`, `api_key_encrypted`, `api_secret_encrypted`) + chụp `masked_preview()` — cấm backup/export plaintext ra file/git/log.
2. Tạo K_new (Fernet key). In-process trong 1 phiên Django shell trên VPS: đọc plaintext bằng env K_old (giữ nguyên trong phiên, không print), đặt `os.environ['DNSE_CREDENTIAL_FERNET_KEY']=K_new`, gọi lại `set_secrets()/set_credentials()` + `save()` từng row (atomic theo row), restore env; plaintext chỉ nằm trong RAM của phiên shell, kết thúc phiên là mất.
3. Đổi env deployment sang K_new, restart api/worker/beat.
4. **Verify (bắt buộc, AC7):** (a) `masked_preview()` + `resolve_dnse_credentials('realtime'/'backfill')` trả đúng `source_store` và cặp key có tail khớp masked (chỉ so tail/length, không in full secret); (b) `caplog`/log container 5 phút đầu không có `CREDENTIAL_DECRYPT_FAILED`; (c) SOC test-connection cho provider dnse OK; (d) backfill 1 symbol `dry_run`/thử nghiệm 1 cặp trên staging theo Ops Guardrails (không enqueue trùng).
5. Rollback: khôi phục env K_old + ciphertext backup (chỉ khi chưa re-encrypt lại bằng K_new); nếu đã re-encrypt toàn bộ thì rollback = quay lại quy trình với K_old làm đích.

**Thiết kế overlap cho Hệ B (follow-up, KHÔNG code trong S5a):** thêm `DNSE_CREDENTIAL_FERNET_KEY_PREVIOUS` dùng `MultiFernet([new, previous])` trong `_get_fernet()` (mẫu Hệ A `encryption.py:62-65`), hoặc migrate `SystemBrokerCredential` sang SecretStore versioned — slice riêng có migration/re-encrypt test. Ghi rõ trong runbook evidence là "chưa triển khai", không mô tả như đã có.

S5a chỉ tài liệu hóa quy trình trên (file `docs/evidence/credential-ssot-0121/rotation-runbook.md` do coder tạo ở bước 7) — **không thực thi rotate key thật** trong slice này.

## 6. Tiêu chí nghiệm thu (Given/When/Then) — AC1–AC7

Sentinel bắt buộc trong test (dài, không trùng dữ liệu thật): `K = 'K-SENTINEL-0121-LONG-0123456789ABCDEF'`, `S = 'S-SENTINEL-0121-LONG-FEDCBA9876543210'`, legacy `K_LEGACY/S_LEGACY` cùng độ dài. Mọi assert âm tính đều kèm assert dương tính giá trị thật (L-V01/L-V04).

- **AC1 — Resolver ưu tiên system, đúng tuple + đúng store:**
  - Given mock `identity_access.models.get_system_broker_secrets` trả `{'client_id': K, 'client_secret': S}` và `get_system_provider_credentials` trả `(K_LEGACY, S_LEGACY)`; When `resolve_dnse_credentials('realtime')`; Then `assertEqual((K, S, 'system_broker'), result)` — giá trị thật, không chỉ assertIsNotNone.
  - Biến thể backfill: cùng mock, `resolve_dnse_credentials('backfill') == (K, S, 'system_broker')`.
  - Override: secrets `{'client_id': K_DEF, 'client_secret': S_DEF, 'realtime_client_id': K, 'realtime_client_secret': S}` => realtime trả `(K, S, 'system_broker')`, backfill trả `(K_DEF, S_DEF, 'system_broker')` (assertEqual cả hai).
  - Half-override: chỉ có `realtime_client_id` (thiếu secret) => dùng cặp mặc định (assertEqual cặp mặc định).
  - Alias: secrets dùng `api_key/api_secret` => trả đúng cặp đó với `system_broker`.
- **AC2 — Fallback legacy có WARNING, không secret:**
  - Given system mock trả None, legacy mock trả `(K_LEGACY, S_LEGACY)`; When resolve `purpose='backfill'`; Then `assertEqual((K_LEGACY, S_LEGACY, 'legacy_admin'), result)` VÀ caplog chứa WARNING fallback (`falling back to legacy`) VÀ caplog không chứa `K_LEGACY/S_LEGACY` (dương tính = tuple thật).
  - Thiếu một nửa key ở system (chỉ `client_id`) => rơi xuống legacy đúng tuple trên.
- **AC3 — `get_secrets()` phân biệt hai trạng thái:**
  - Chưa cấu hình: `SystemBrokerCredential(secrets_cipher=b'')` => `get_secrets() == {}` VÀ caplog KHÔNG chứa `CREDENTIAL_DECRYPT_FAILED`.
  - Lỗi giải mã: đặt `secrets_cipher = b'CIPHERTEXT-SENTINEL-0121-LONG-XXXX'` (không phải Fernet token, env có Fernet key test hợp lệ qua `patch.dict(os.environ, {'DNSE_CREDENTIAL_FERNET_KEY': <key test>})` theo mẫu `test_dnse_credential.py:36`); When `get_secrets()`; Then kết quả `== {}` VÀ caplog chứa `CREDENTIAL_DECRYPT_FAILED` + `provider=dnse` VÀ caplog không chứa ciphertext sentinel VÀ không chứa `Traceback`.
  - Dương tính kèm cặp: roundtrip `set_secrets({'client_id': K, 'client_secret': S})` => `get_secrets()` trả đúng dict gốc (assertEqual) — khóa L-V04 (không xanh giả khi luôn trả `{}`).
- **AC4 — Realtime + backfill dùng chung resolver (wiring):**
  - Realtime: patch `identity_access.broker_credentials.resolve_dnse_credentials` trả `(K, S, 'system_broker')`; When `_resolve_dnse_realtime_credentials()`; Then kết quả `== (K, S)` VÀ resolver mock được gọi đúng 1 lần với `args == ('realtime',)`.
  - Realtime None: resolver mock trả None => wrapper trả `(None, None)` (caller skip như hiện tại ở `vnbroker_adapter.py:318-320`).
  - Backfill: patch resolver trả `(K, S, 'system_broker')`, patch `fetch_intraday_tape_history` (nơi tasks import nội bộ) trả `[]`; When gọi `backfill_intraday_tick_system(symbol='VNM', trade_date=<ngày hợp lệ>)` với DB presence mock theo mẫu test backfill hiện hữu; Then resolver được gọi với `('backfill',)`, fetch kwargs `api_key == K, api_secret == S, source == 'dnse_system'`, kết quả `{'status': 'empty', ...}`.
  - Backfill abort: resolver mock trả None => kết quả đúng dict abort hiện hữu `{'status': 'aborted', 'reason': 'no_system_credentials', ...}` VÀ `fetch_intraday_tape_history` không được gọi.
  - Đặt wiring test ở `market_data/tests/test_vnbroker_intraday_dnse_rt.py` (trong claim) — KHÔNG sửa `data_ingest/tests/**` (ngoài claim); nếu B8 thấy bắt buộc sửa ngoài claim thì coordinator amend claim trước, coder không tự ý.
- **AC5 — Suite pass trên VPS Postgres, không regression baseline:**
  - Labels (đường dẫn `packages/core/backend/src/<app>/tests/`, L-B02): `identity_access.tests.test_broker_credentials` (mới), `identity_access.tests.test_system_broker_credential`, `identity_access.tests.test_dnse_credential`, `identity_access.tests.test_dnse_credential_integration`, `market_data.tests.test_vnbroker_intraday_dnse_rt`, `market_data.tests.test_vnbroker_realtime_latest`, `market_data.tests.test_vnbroker_adapter_circuit_fallback`, `market_data.tests.test_vnbroker_daily_history_guard`, `data_ingest.tests.test_tasks`, `data_ingest.tests.test_backfill_tasks`, `data_ingest.tests.test_backfill_integration`, `data_ingest.tests.test_backfill_partial_tick_unlock`, `service_ops.tests.test_broker_config_r1` (guard contract `get_secrets()` ở luồng rotate SOC — chỉ chạy, không sửa).
  - Baseline pre-existing khóa TRƯỚC khi sửa code: chạy cùng labels trên `origin/dev@38f0e429a` tại VPS, ghi tên từng test fail + số lượng vào evidence; sau fix phải không có failure mới ngoài danh sách baseline (khớp tên + chữ ký lỗi).
  - Cổng phụ exit 0: `manage.py check`, `makemigrations --check --dry-run` (slice không đổi model/migration — có migration mới là FAIL scope).
- **AC6 — Caplog không chứa secret sentinel dài (mọi đường):**
  - Với K/S sentinel ở AC1/AC2 và exception mock `get_system_broker_secrets` side_effect `RuntimeError(S)` (exception chứa secret): resolver không raise, trả legacy/None theo mock legacy, và caplog không chứa K/S ở mọi trường hợp (thành công, fallback, exception, decrypt-fail ở AC3). Test exception phải assert cả kết quả trả về (giá trị thật) lẫn caplog sạch — không chỉ assertNotIn.
- **AC7 — Rotation runbook có bước verify:**
  - File `docs/evidence/credential-ssot-0121/rotation-runbook.md` tồn tại, gồm: tách Hệ A/Hệ B (§5), bước backup ciphertext, bước re-encrypt, bước đổi env + restart, **bước verify** (masked tail + `source_store` + không có `CREDENTIAL_DECRYPT_FAILED` + SOC test-connection), bước rollback, ghi rõ Hệ B overlap (previous-key) là follow-up chưa triển khai. Kiểm bằng grep các mốc `CREDENTIAL_DECRYPT_FAILED`, `masked`, `rollback` trong file evidence.

## 7. Task breakdown cho coder (thứ tự B6 bắt buộc)

### Bước 1 — Khóa baseline + fail-before trên VPS (§12.3, trước mọi sửa code)

Đọc `docs/STAGING_VPS_RUNBOOK.md` §12 trước khi thí nghiệm (L-M08). Quy trình theo mẫu tiền nhiệm (`PLAN_INTRADAY_DNSE_RT_1217.md` §8.1) + evidence `docs/evidence/dnse-measure-0120/gates.md`:

1. Pre-check image VPS: `docker images | grep vninvest-core-api` (xác nhận tag `:cutover` hiện hành, ghi image id vào evidence; nếu tag khác phải dẫn nguồn).
2. Lấy PW không in secret: `PW=$(grep '^CORE_DB_PASSWORD=' /opt/vninvest/compose.staging.env | cut -d= -f2-)` (chỉ trên VPS, không echo).
3. Push nhánh: `git push origin feat/credential-ssot-0121` (waiver `SKIP_PRE_PUSH_GATE=1 git push origin feat/credential-ssot-0121` chỉ sau khi đo gate đỏ đủ 3 lần + ghi lý do vào commit body/evidence — không dùng mặc định).
4. Trên VPS: `cd /opt/vninvest && git fetch origin feat/credential-ssot-0121 && git worktree add /tmp/wt-credential-ssot-0121 origin/feat/credential-ssot-0121`.
5. Tạo DB tạm: `docker exec vninvest-core-db psql -U vninvest -d postgres -c "CREATE DATABASE credential_ssot_0121;"`.
6. Chạy suite (image `:cutover`, DB Postgres riêng L-B01):
   `docker run --rm --network vninvest-staging_vninvest_network -v /tmp/wt-credential-ssot-0121/packages/core/backend:/app -e CORE_DATABASE_URL="postgresql://vninvest:${PW}@vninvest-core-db:5432/credential_ssot_0121" -e CORE_DB_CONN_MAX_AGE=0 -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:cutover manage.py test <labels AC5> --noinput`
7. Baseline: chạy cùng lệnh trên worktree từ `origin/dev@38f0e429a` TRƯỚC khi sửa code, ghi vào `docs/evidence/credential-ssot-0121/gates.md`: tổng test, danh sách tên fail pre-existing + exit code.
8. RED fail-before: gắn test mới (Bước 2) lên code cũ (`origin/dev`) — module `test_broker_credentials` import lỗi/`AttributeError` vì `broker_credentials` chưa tồn tại là RED dạng ghi trung thực, KÈM các test `get_secrets` phải ĐỎ bằng assertion log (code cũ `models.py:1005-1006` nuốt lỗi không log). Ghi tên test + failure + sha vào evidence. RED không có assertion thật (chỉ import) thì phải có ít nhất nhóm AC3 đỏ thật trên code cũ.

### Bước 2 — Viết test fail-before (trước dòng code source đầu tiên)

File mới `packages/core/backend/src/identity_access/tests/test_broker_credentials.py` (trong claim `identity_access/**`):

- `test_resolve_system_priority_realtime_exact_tuple`, `test_resolve_system_priority_backfill_exact_tuple`
- `test_resolve_per_purpose_override_wins`, `test_resolve_half_override_uses_default`, `test_resolve_api_key_alias_keys`
- `test_resolve_legacy_fallback_warning_no_secret` (AC2), `test_resolve_partial_system_keys_fall_back_legacy`
- `test_resolve_invalid_purpose_none_legacy_not_called` — gồm `''`, `None`, `'snapshot'`, `'bogus'`: assert result is None VÀ legacy mock `assert_not_called()` (giá trị thật: cả 4 case)
- `test_resolve_no_credentials_returns_none`
- `test_resolve_system_exception_no_leak_no_raise` (AC6 — `RuntimeError(S)`)
- `test_get_secrets_empty_cipher_no_error_log`, `test_get_secrets_decrypt_failed_logs_code_no_ciphertext` (AC3), `test_get_secrets_roundtrip_exact` (dương tính L-V04)

Mock discipline: patch đúng `identity_access.models.get_system_broker_secrets` / `get_system_provider_credentials` (điểm resolver gọi động §3.1.3); `assertLogs`/`caplog` theo chuẩn Django test của repo (dùng `assertLogs(logger, level=...)` + assert trên `cm.output` join). Test DB: class dùng `TestCase`/`SimpleTestCase` phân biệt rõ — test mock thuần có thể `SimpleTestCase`, test `get_secrets` roundtrip cần Fernet key qua `patch.dict(os.environ...)` như `test_dnse_credential.py:36`.

Bổ sung vào `market_data/tests/test_vnbroker_intraday_dnse_rt.py` (trong claim): wiring AC4 realtime (2 test).

### Bước 3 — Implement theo thứ tự (không sửa file ngoài danh sách)

1. `identity_access/broker_credentials.py` (mới) theo §3.1.
2. `identity_access/models.py`: logger module-level + `get_secrets()` theo §3.2 (chỉ đúng vùng `:1000-1006` + import).
3. `market_data/vnbroker_adapter.py`: thay thân `_resolve_dnse_realtime_credentials` theo §3.3 (chỉ vùng `:239-263`).
4. `data_ingest/tasks.py`: thay khối `:2687-2703` theo §3.4 (giữ `_resolve_system_backfill_provider` nguyên).

Cấm: đổi signature `get_system_broker_secrets`/`get_system_provider_credentials`; thêm migration; thêm cache; sửa `service_ops/**`, `user_workspace/**`, `ws_ticket.py`, pepper; import top-level identity_access trong adapter/tasks (giữ lazy như hiện tại).

### Bước 4 — GREEN + regression trên VPS

Chạy lại đúng lệnh container ở Bước 1.6 với labels AC5 trên code mới; so baseline Bước 1.7 (không failure mới). Chạy thêm cổng phụ AC5 (`check`, `makemigrations --check`). Grep gates do coder tự chạy + ghi evidence:

- `grep -rn "get_system_broker_secrets\|get_system_provider_credentials" packages/core/backend/src --include="*.py"` — ngoài định nghĩa trong `models.py` và test files, chỉ còn trong `broker_credentials.py` (adapter/tasks không gọi trực tiếp nữa).
- `grep -rn "logger\." packages/core/backend/src/identity_access/broker_credentials.py` — không dòng nào format biến secret/ciphertext/`str(exc)`.
- `node scripts/check-multi-agent.mjs` nếu tồn tại trong repo (coder verify đường dẫn thật, không tồn tại thì ghi `CHƯA CHẠY` + lý do, không bịa PASS — L-G02).

### Bước 5 — Teardown bắt buộc (kể cả khi đỏ, L-M08)

```bash
docker exec vninvest-core-db psql -U vninvest -d postgres -c "DROP DATABASE IF EXISTS credential_ssot_0121 WITH (FORCE);"
docker exec vninvest-core-db psql -U vninvest -d postgres -c "DROP DATABASE IF EXISTS test_credential_ssot_0121 WITH (FORCE);"
git worktree remove --force /tmp/wt-credential-ssot-0121 && git worktree prune
docker ps --filter name=credential-ssot-0121 --format '{{.ID}}' | xargs -r docker rm -f
```

### Bước 6 — Commit, push (waiver khi cần), evidence

1. Commit trong worktree (claim còn `in-progress`): message theo quy ước slice, thân commit ghi baseline sha + số test + waiver (nếu dùng `SKIP_PRE_PUSH_GATE=1` phải kèm lý do đã đo 3 lần, L-G02/L-M07 tinh thần qua evidence `dnse-measure-0120`).
2. Evidence `docs/evidence/credential-ssot-0121/gates.md`: lệnh tái hiện từng cổng + exit code, bảng AC1–AC7 pass/fail từng dòng, baseline pre-existing (tên test + sha `38f0e429a`), kết quả grep gates, teardown xác nhận.
3. `docs/evidence/credential-ssot-0121/rotation-runbook.md` theo §5 (AC7).

### Bước 7 — Deploy/verify sau merge (coordinator quyết, không thuộc commit coder nếu chưa được giao)

1. Merge `--ff-only` vào `dev`, push (waiver ghi evidence nếu dùng), đóng claim theo flow repo.
2. `bash scripts/deploy-staging.sh` rồi `--verify` trên VPS staging.
3. Ops `allowed_purposes`: kiểm tra row `dnse` trên staging; nếu thiếu `realtime` thì cập nhật theo §4.2 (shell VPS, chỉ xuất `allowed_purposes` + masked preview) và ghi evidence; vướng claim/shell permission => blocker, không tự sửa `service_ops/**`.
4. Smoke trong phiên giao dịch nếu có thể: gọi resolver cho cả hai purpose trong Django shell container chỉ in `(source_store, masked tail 4 ký tự, độ dài)` — cấm in full secret; realtime tape VNM có nguồn DNSE hoặc ghi nguyên nhân fail; backfill 1 cặp qua đường `dry_run`/test có kiểm soát (Ops Guardrails: không enqueue trùng). Ngoài phiên/không chứng kiến được => `CHƯA CHẠY` kèm timestamp + lệnh phân biệt (L-G02), không suy diễn PASS.
5. Kiểm log sau deploy: không có `CREDENTIAL_DECRYPT_FAILED` mới; mọi WARNING fallback legacy đều kèm `source_store`/purpose rõ ràng.

## 8. SCOPE theo claim + Non-goals + LIMIT + Rollback

**SCOPE (file coder được chạm — đúng CAS claim):** `packages/core/backend/src/identity_access/**` (mới `broker_credentials.py`, sửa `models.py` vùng `get_secrets`, mới `tests/test_broker_credentials.py`), `packages/core/backend/src/data_ingest/tasks.py` (chỉ khối credential backfill), `packages/core/backend/src/market_data/vnbroker_adapter.py` (chỉ `_resolve_dnse_realtime_credentials`), `packages/core/backend/src/market_data/tests/**` (wiring test), `docs/evidence/credential-ssot-0121/**`. File plan này do planner viết; ledger/handoff/claim-close do coordinator ở bước đóng.

**Non-goals (xác nhận KHÔNG làm trong S5a):**

- KHÔNG tắt `?token=` compat (`ws_ticket.py:79-96`) và KHÔNG đổi `CORE_PAT_PEPPER` mặc định (`models.py:40`) — thuộc S5b (Directive Q8 `:44`).
- KHÔNG sửa `service_ops/**` (gồm `VALID_PURPOSES` ở `domain_configs/broker.py:14`) — khi cần thì coordinator amend claim trước B6 (§4.2).
- KHÔNG đổi schema/migration (giữ `provider unique=True` `models.py:974`), KHÔNG migrate sang SecretStore, KHÔNG thêm previous-key/MultiFernet cho Hệ B (§5 follow-up).
- KHÔNG cache credential, KHÔNG thêm rotation UI/endpoint, KHÔNG thực thi rotate key thật, KHÔNG đụng widget, KHÔNG làm S3 DNSE WS.

**LIMIT:** tối đa 3 vòng sửa plan/code (B3/B8 theo workflow-dev-loop). Sau 3 vòng chưa đạt `0 blocker + 0 major` => ghi blocker + partial state, dừng — không loop vô hạn, không `--no-verify`, không squash.

**Rollback:** revert các commit source của slice (broker_credentials + `get_secrets` log + 2 wiring) — contract `get_secrets()` trả `{}` không đổi nên caller cũ không vỡ; giữ fallback legacy trong resolver để rollback runtime chỉ cần revert code, không cần reverse migration (slice không có migration). Runtime degradation khi resolver trả None: realtime skip DNSE sang VCI/KBS (hành vi sẵn có `vnbroker_adapter.py:318-320`), backfill abort trung thực — không ghi dữ liệu sai. Cập nhật `allowed_purposes` thêm `realtime` ở staging (nếu đã làm) giữ nguyên vô hại với code cũ (code cũ chỉ đọc purpose `backfill`).

## 9. Rủi ro / CHƯA XÁC MINH còn mở cho auditor

1. **VALID_PURPOSES thiếu `realtime`** (`broker.py:14` + view reject `:555-558`): đường cập nhật row hợp lệ duy nhất trong claim hiện tại là Django shell ở bước deploy (§4.2) — nếu auditor/coordinator không chấp nhận shell path thì phải amend claim thêm `service_ops/domain_configs/broker.py` trước B6. Đây là reservation lớn nhất của plan.
2. **Masking decrypt-lỗi bằng legacy fallback** (§3.1.8): có ERROR `CREDENTIAL_DECRYPT_FAILED` đi trước WARNING fallback nên phát hiện được, nhưng credential thay thế là của admin staff — auditor có thể yêu cầu chặn fallback khi decrypt lỗi; planner đã chọn giữ fallback theo Directive rollback, siết chặt để S5b.
3. **Key names thật trên staging** (`client_id` vs `api_key`): plan hỗ trợ cả hai (§3.1.4) nên không block code; verify masked ở deploy phải xác nhận họ tên thật đang dùng.
4. **Override format là thiết kế mới**: staging hiện không có key override — mặc định top-level dùng được ngay; override chỉ là đường mở rộng tương lai, test khóa format từ slice này.
5. **Rotate Hệ B chưa từng thực thi**: runbook §5 là quy trình tài liệu; bước re-encrypt in-process (đổi env trong phiên shell) CHƯA XÁC MINH trên staging — không được diễn đạt là "đã chứng minh xoay key" ở B8.
6. **Hiệu năng**: resolver không cache (như hiện tại); số query/lần gọi giữ nguyên (system 1 query + legacy tối đa 1 query) — latency CHƯA ĐO, không đặt ngưỡng bịa.
7. **Patch-point động**: nếu coder import tĩnh `get_system_*` vào `broker_credentials.py` top-level, suite hiện hữu patch `models.*` sẽ không trúng — plan khóa dynamic call (§3.1.3) và AC4 patch resolver trực tiếp để bắt cả hai tầng.

## 10. Definition of Done

- [ ] AC1–AC4, AC6 pass bằng test có assert giá trị thật trên VPS Postgres (RED fail-before đã ghi evidence trước khi sửa code).
- [ ] AC5: toàn bộ labels ở §6 xanh hoặc đúng danh sách baseline pre-existing đã khóa ở `38f0e429a` (không failure mới); `manage.py check` + `makemigrations --check --dry-run` exit 0.
- [ ] AC7: `docs/evidence/credential-ssot-0121/rotation-runbook.md` có bước verify + tách Hệ A/Hệ B + ghi rõ Hệ B overlap là follow-up.
- [ ] Gates grep ở Bước 4 sạch (chỉ `broker_credentials.py` gọi 2 hàm credential ngoài `models.py`/tests; không log secret).
- [ ] Teardown VPS đã chạy (DROP WITH (FORCE) DB + DB test, remove worktree tạm, không container tạm) kể cả khi còn failure.
- [ ] Merge `--ff-only` + push `dev` (waiver nếu có đã ghi lý do), ledger + handoff theo Rule 19, claim đóng `done` trên CAS sau merge.
- [ ] Deploy staging + verify bước 7 (kèm trạng thái `allowed_purposes` của row dnse); mục nào không chứng kiến được ghi `CHƯA CHẠY` + lệnh phân biệt, không suy diễn PASS.