# B3 AUDIT VERDICT — PROVIDER-BUDGET-0120 (subq-go)

Rule provider/slot (Owner 16/12): độc lập của auditor tính theo **model+provider slot**, không theo family. Slot của tôi `opencode-go/subq-savant-1.4-free#max`; auditor còn lại `opencode/subq-savant-1.4-free#max`; planner `opencode-go/beam-contributor#max`; coder dự kiến `opencode-go/iceman-contributor-free` (highest-variant: none-available); coordinator `opencode-go/muse-ember-1.1-free`. Hai auditor là 2 slot khác nhau (dù cùng model family), không slot nào trùng coordinator/planner/coder.

- Đối tượng: `docs/PLAN_PROVIDER_BUDGET_0120.md` @ `e656bb7b1` (HEAD worktree lúc audit = `e656bb7b1`, worktree sạch, khớp commit được giao).
- Ngày: 2026-12-17. Vai trò: B3 chỉ đọc + viết verdict, không sửa source.

## VERDICT: NEED_REVISION

Plan có thiết kế lõi đúng hướng (Lua atomic thật, reserve toán đúng AC2, fail-open có trần, SOC schema backward-compatible, tape đếm token đúng vòng phân trang). Cần sửa 3 điểm trước khi code: O1 (trả tape partial như full — nguy cơ mất dữ liệu vĩnh viễn), O2 (seed ghi đè config operator không --force), O3 (scope "mọi entrypoint REST" không khớp bảng wiring).

## 1. Bảng kiểm citation (tự mở từng file:line)

| # | Plan claim | File:line đã tự đọc | Khớp? |
|---|---|---|---|
| 1 | `get_soc_vnbroker_config()` | `market_data/vnbroker_provider_health.py:63-86` | ✅ khớp (đọc ServiceConfig current, fallback default) |
| 2 | default 60 rpm / burst 10 | `vnbroker_provider_health.py:46-60` (57-58); `service_ops/domain_configs/vnbroker.py:147-148` | ✅ khớp |
| 3 | per_provider_config schema | `domain_configs/vnbroker.py:74-122, 134, 207-210` | ✅ khớp; xác nhận CHƯA có `sub_buckets`/`priority_reserve_percent` |
| 4 | CACHES Redis db 1 + KEY_PREFIX core | `vninvest_core/settings.py:483` (REDIS_URL default `/1`), `:504-511` (KEY_PREFIX `core`) | ✅ khớp |
| 5 | TESTING → LocMem | `settings.py:523-535` | ✅ khớp |
| 6 | entrypoint fetch_daily_history | `market_data/vnbroker_adapter.py:896` | ✅ khớp |
| 7 | entrypoint _fetch_intraday_frame | `vnbroker_adapter.py:283` | ✅ khớp |
| 8 | entrypoint fetch_price_board_snapshots_batch | `vnbroker_adapter.py:724` | ✅ khớp |
| 9 | entrypoint fetch_realtime_price | `vnbroker_adapter.py:651` | ✅ khớp |
| 10 | entrypoint fetch_intraday_tape_history | `vnbroker_adapter.py:1348` | ✅ khớp |
| 11 | phân trang tape raw trades | `vnbroker_adapter.py:1311-1345` | ✅ khớp — loop tối đa 500 page, 1 `get_trades`/page |
| 12 | provider_metrics domains | `market_data/provider_metrics.py:21-22` | ✅ khớp |
| 13 | Redis lib version 8.1.0 | không có file:line trong plan; `packages/core/backend/requirements.txt:9` pin `redis>=6.1.0,<7.0` | ❌ mâu thuẫn — xem R11 |
| 14 | ServiceConfig model | `service_ops/models.py:59-98` (save 88-95 mark old `is_current=False`) | ✅ khớp |

- Lessons checklist: đúng **cả 9 file:line thật** — `docs/LESSONS/multi-agent.md:19` (L-002), `:55` (L-005), `:94` (L-M02); `backend.md:6` (L-B01), `:20` (L-B02); `verification.md:10` (L-V01), `:73` (L-V04); `build-gates.md:19` (L-G02); `multi-agent-2.md:48` (L-M08).
- Plan:5 trích predecessor `docs/PLAN_DNSE_MEASURE_0120.md`, `docs/PLAN_INGEST_VCI_GUARD_1216.md`, `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` — cả 3 tồn tại.
- Plan:150 `vnbroker_quote` + `get_registered_service` — khớp `service_ops/registry.py:20`, `:241` (`SOC_DOMAIN_PRIMARY_SERVICE_KEYS['vnbroker'] = 'vnbroker_quote'`); `market_data/management/commands/` đã tồn tại (nhiều command).
- Plan:10 ghi HEAD đầu phiên `6f5892698`; commit plan `e656bb7b1` chỉ thêm 1 file docs ⇒ mọi citation đọc ở `e656bb7b1` vẫn đúng.

## 2. Điểm đúng cần giữ

1. **Lua thật sự atomic**: refill + take + HSET + EXPIRE trong 1 script ⇒ Redis thi hành đơn luồng, không race giữa refill và take; clamp `elapsed < 0` (plan:96-97); TTL set trong cùng script.
2. **Reserve toán đúng AC2**: `floor(capacity*35/100)` ⇒ 10→3; protected (realtime/catchup/high) được cấp tới 0, non-protected bị chặn khi remaining ≤ reserve (plan:104-107,114).
3. **Fail-open có trần**: Redis lỗi ⇒ local cap 20% + warning throttle 60s/process + kill-switch no-op (plan:59-60); mặc định non-blocking, chờ tối đa 2s (plan:58,203-204).
4. **Key format** `core:1:budget:*` khớp layout key Django cache (`KEY_PREFIX=core` + version 1) trên cùng Redis db1 (settings.py:483,504-511).
5. **DNSE sub-bucket** trades/ohlc/meta + provider-level bucket cho VCI/KBS/SSI (plan:67-78) — đúng mô hình "budget chung theo provider, tách DNSE".
6. **SOC schema mở rộng backward-compatible** (`sub_buckets`, `priority_reserve_percent`, validate 0..100, default khi thiếu) và seed validate trước khi lưu; `ServiceConfig.save()` tự hạ current cũ.
7. **Tape đếm token đúng vòng phân trang**: acquire nằm trong loop trước `get_trades` ⇒ 1 page = 1 token (plan:186; adapter:1323-1331).
8. **Test plan có**: real-Redis atomic test, cặp positive/negative reserve, caplog không secret, kill-switch không chạm Redis, timeout không treo.
9. **Non-goals rõ** (S2 circuit, S3 WS, S4 routing, S6 interval, S5a credential) và SCOPE khớp claim `PROVIDER-BUDGET-0120` (market_data/**, service_ops/domain_configs/**, docs/evidence/**, ...).

## 3. Objections (phải sửa trong plan)

### O1 — Tape history trả partial như full: nguy cơ mất dữ liệu vĩnh viễn (không phải "chỉ trễ")
- Plan:193: khi budget cạn giữa pagination thì `break` và **trả records đã thu**. Hàm trả `list[dict]` (adapter:1348) — không có tín hiệu truncation.
- Caller `backfill_intraday_tick_system` coi list non-empty là full tape: purge source `vnbroker_intraday`, `bulk_create` ticks partial (data_ingest/tasks.py:2786-2793), chain enrichment session-facts/whale trên dữ liệu thiếu (tasks.py:2802-2811). Adapter còn ghi metric `'success' if results else 'empty'` (vnbroker_adapter.py:1489) ⇒ partial bị báo success.
- Coverage check chỉ so volume ≥ 85% (tasks.py:2732-2741): nếu trang cuối thiếu mà đã đủ 85% thì lần sau **skip** ⇒ tick thiếu vĩnh viễn.
- Đề nghị: raise tín hiệu retryable (dùng đường `DnseRateLimitError` sẵn có để Celery retry 5/10/20 phút — tasks.py:2756-2764) hoặc trả marker truncation và bắt buộc caller xử lý; ghi quyết định vào plan. Không được silent partial.

### O2 — Seed ghi đè config operator đã sửa mà không có --force
- Plan:149-160: build từ current config rồi override `requests_per_minute`/`burst_limit`/`priority_reserve_percent` của dnse/vci/kbs. Không có `--force`/`--dry-run`.
- Idempotent chỉ khi payload bằng current; operator đã tinh chỉnh SOC ⇒ chạy seed lần nữa sẽ tạo row mới ghi đè lặng lẽ (save() hạ current cũ).
- Đề nghị: chỉ điền field còn thiếu, hoặc bắt buộc `--force` khi payload khác current + in diff trước khi lưu.

### O3 — Scope "mọi entrypoint REST" không khớp bảng wiring
- Plan:6 ghi mục tiêu "wire mọi entrypoint REST"; plan:56 khai domain `company, financials, meta`; nhưng bảng wiring plan:180-186 chỉ có 5 entrypoint, KHÔNG có:
  - `fetch_company_info` (vnbroker_adapter.py:1516 — overview/officers/shareholders/events, nhiều HTTP)
  - `fetch_company_financials` (:1603)
  - `get_company_financials_response` (:1772)
- Hoặc wire các entrypoint này (domain company/financials), hoặc ghi non-goal rõ và bỏ các domain đó khỏi mapping S1 để không có config chết.

## 4. Reservations (không chặn verdict; coder/coordinator đóng ở B6/B7)

- **R1 (AC4 determinism)**: burst 2 ⇒ reserve `floor(0.7)=0`; với luật `>` (plan:106,114), lần acquire normal thứ 2 chỉ được cấp nếu giữa 2 lần gọi có refill lẻ. Clock bị mock/frozen hoặc `time.time` trùng ⇒ chỉ 1 True, AC4 (plan:36) đỏ oan. Pin clock hoặc dùng priority `realtime` trong AC4.
- **R2 (warm loop là 'realtime')**: plan:183 gán `_fetch_intraday_frame` priority `realtime`; hàm này được warm loop gọi qua `fetch_intraday_tape` (adapter:345, data_ingest/tasks.py:511) ⇒ warm loop được tiêu reserve, cạnh tranh realtime UI. Cân nhắc `normal`/`warm`; plan:265 đã ghi CHƯA ĐO.
- **R3 (token accounting xấp xỉ)**: `q.intraday(get_all=True)` fallback (plan:186; adapter:1392), VCI/KBS intraday (adapter:308), `fetch_multiple` batch (adapter:799-806) có thể phát nhiều HTTP trong 1 call nhưng plan tính 1 token. Ghi rõ đây là "1 SDK call = 1 token" hay đếm page thật nếu SDK cho.
- **R4 (local fallback per-process)**: plan:130-135 là limiter trong từng process ⇒ tổng liên process có thể N×20%; bucket dict phải khởi tạo trong lock; ghi chú giới hạn này vào docstring.
- **R5 (test atomic an toàn)**: plan:209,234-236 dùng Redis thật DB15; thêm guard skip nếu URL không kết thúc `/15` để không bao giờ chạy nhầm lên db1 dùng chung cache/Celery; reset state local giữa các test.
- **R6 (hot path + clock)**: `_redis_client()` nên là client pool module-level thay vì tạo mới mỗi acquire; clock lấy từ caller chỉ clamp âm (plan:96-97) ⇒ ghi rõ skew đa tiến trình, cân nhắc Redis `TIME`.
- **R7 (test schema SOC)**: plan:139-145 đổi contract dùng chung nhưng test plan chỉ 1 file market_data (plan:208), không test round-trip/validate 0..100/backward-compat; claim có `service_ops/tests/**` ⇒ thêm test ở đó.
- **R8 (AC1 wording)**: plan:33 "≤ B (+ refill...)" tự mâu thuẫn; chốt assertion `granted ≤ B + ceil(rate*elapsed)` với elapsed đo thật.
- **R9 (fail-before tầm thường)**: plan:228 dựa vào ImportError/AttributeError = "đỏ tầm thường"; theo L-V04 cần ≥1 positive control (Redis-up, acquire thật) + assert giá trị thật, không chỉ assert None/rỗng.
- **R10 (TTL)**: plan:114 `max(120, 2*window)` cần định nghĩa `window`; với rpm thấp/burst cao, TTL hết trước khi refill đầy ⇒ burst thêm ngoài ý muốn.
- **R11 (citation redis)**: plan:26 "python redis 8.1.0 | khớp" không có file:line và mâu thuẫn `requirements.txt:9` (`>=6.1.0,<7.0`). Sửa citation hoặc bỏ version (EVAL/HSET/EXPIRE có ở cả 6.x).

## 5. CHƯA XÁC MINH (kế thừa plan §11 + mới)

- rpm/burst seed là đề xuất CHƯA ĐO (plan:263) — đồng ý, giữ nhãn.
- Atomic test + regression CHƯA CHẠY trong phiên audit này (B3 chỉ đọc plan).
- Priority classification warm loop CHƯA ĐO (plan:265).
- Số HTTP thật bên trong SDK call (VCI intraday, `fetch_multiple`, `q.intraday(get_all=True)`) CHƯA ĐO.
- Redis topology multi-process trên VPS CHƯA ĐO (plan:264).

## 6. Bằng chứng phiên audit

- `git rev-parse HEAD` = `e656bb7b101dd3709f518bc14a609518129d9ee1`; `git status` sạch; plan commit `e656bb7b1` chỉ thêm `docs/PLAN_PROVIDER_BUDGET_0120.md`.
- Mọi file:line ở mục 1-4 đọc trực tiếp từ worktree bằng công cụ đọc file (không đọc tiếng Việt qua console).
- Không đọc verdict của slot auditor khác trước khi chốt verdict này (thư mục evidence trống tại thời điểm chốt).