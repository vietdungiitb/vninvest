# B3 Verdict r2 — CIRCUIT-V2-0120 (iceman)

- **Slot / provider rule:** auditor slot = `opencode/iceman-free` (provider `opencode`, model `iceman-free`). Cặp audit độc lập: `opencode/subq-savant-1.4-free#max` (slot kia) + `opencode/iceman-free` (tôi) — khác model/provider slot; khác planner `opencode-go/beam-contributor#max`, khác coder `opencode-go/iceman-contributor-free`. Độc lập tính theo model+provider slot (owner override 2026-12-16).
- **Đối tượng:** `docs/PLAN_CIRCUIT_V2_0120.md` @ `c38bf6768` (HEAD worktree `feat/circuit-v2-0120` = `c38bf6768`). Đã đọc verdict vòng 1 của tôi (`B3-iceman.md`, 656690b9e) và slot kia (`B3-subq.md`, d7c3d4a80). Không đọc verdict r2 slot kia trước khi chốt.
- **Verdict vòng 2:** **NEED_REVISION** (N1-N3 còn mở). O2/O3/O4/O6 đóng; O1/O5 đóng một phần nhưng để lộ lỗ hổng mới do revision tạo ra.

## Bảng đóng/mở O1-O6 (vòng 1 của tôi)

| O (r1) | Trạng thái r2 | Bằng chứng plan (file:line) | Lý do |
|---|---|---|---|
| O1 seed/migrate/read-through DB→Redis key miss + test | **MỞ MỘT PHẦN (N1)** | `PLAN_CIRCUIT_V2_0120.md:164-165` seed/read-through từ DB row; `:45` AC10; `:278` test seed từ DB row; `:315` rollback xóa key rồi seed lại | Có cơ chế seed khi key miss + AC10/test. Nhưng seed/flush bị mâu thuẫn với mô hình per-(provider,domain) Redis vs DB row per-provider unique (N1). Không còn "burst KBS ngay khi deploy" theo spec, nhưng spec seed/flush chưa khả thi đúng. |
| O2 prefix helper thống nhất S1 + chứng minh core:1 | **ĐÓNG** | `:55-56` dùng `_key_prefix()` (provider_budget.py:149-164), env `PROVIDER_BUDGET_KEY_PREFIX`, default từ `settings.CACHES default KEY_PREFIX=core VERSION=1`; `:59` verify `core:1:circuit:*`; không còn `_cache_key_prefix()`/`CIRCUIT_REDIS_KEY_PREFIX` | Thống nhất với S1; chứng minh từ settings thật. (Thiếu test prefix riêng, minor.) |
| O3 probe TTL 90s + DEL on outcome + flush owner | **MỞ MỘT PHẦN (N2)** | `:146` `SET ... NX EX 90`; `:153` TTL 90s + DEL probe key trong Lua khi record outcome owner; `:161` flush driver inline trong `record_provider_*`/`is_circuit_open` (traffic-driven), không thêm beat task; `:163` DB save fail-open; `:48` AC13 | TTL/DEL/owner flush đã chốt. Nhưng handoff probe_token cho caller chưa khả thi với signature hiện tại (N2). Flush inline có thể block request khi DB chậm (được nêu là rủi ro vận hành nhỏ, đã có fail-open log/no-raise). |
| O4 kill-switch OFF = legacy thật + rollback đọc DB + compat test cũ | **ĐÓNG** | `:192-197` OFF ⇒ legacy DB path y hệt code cũ; TESTING default legacy trừ khi env set tường minh true; `:44` AC9; `:286-290` test matrix; `:314` rollback | Đúng hướng rollback thật. Compat test cũ chạy legacy mặc định nên không bị đổi nghĩa. |
| O5 aggregate shape console per provider/domain-collapse + coverage company/financials + counters không lùi | **MỞ MỘT PHẦN (N1)** | `:206-215` aggregate worst-of (open/half_open/closed), failures=max, `domains` additive, read-only, fallback DB domain collapse; `:245-246` thêm health wiring company/financials; `:250-258` empty sites; `:165` "seed từ DB counters để flush không làm lùi số liệu" | Shape/aggregate/domain-collapse/company+financials/empty sites được spec. Nhưng counters "không lùi" không đúng khi seed cùng DB counters vào nhiều domain hash rồi flush từng domain vào một DB row duy nhất (N1). |
| O6 runbook §12/L-M08 + danh sách test cũ bị ảnh hưởng | **ĐÓNG** | `:295-310` đọc runbook VPS §12, dọn container/image/worktree tạm, DB temp create/drop, baseline sha+tên test, waiver L-M07, image `vninvest-core-api:cutover`; `:286-291` test matrix cũ bị ảnh hưởng; `:327` lessons gồm L-M08/L-M07/L-T01 | Đủ tối thiểu cho cổng chạy. |

## Findings mới do revision tạo ra

### N1 [MAJOR] Seed/flush per-domain Redis xung đột DB row per-provider (counters sai/lùi/đè)

- **Bằng chứng code:** DB model unique per provider `market_data/models.py:620` (`provider = models.CharField(..., unique=True)`), không có domain. Plan giữ "không đổi schema" (`PLAN_CIRCUIT_V2_0120.md:28`, `:166`).
- **Bằng chứng plan:** Redis state per `(provider,domain)` (`:52-60`, `:206-214`). Seed: "khi Redis key miss, seed từ DB row hiện có..." và "Redis seed từ DB counters để flush không làm lùi số liệu" (`:164-165`). Flush: "flush copy giá trị hiện tại sang DB row" (`:162`).
- **Vấn đề:** (a) Seed cùng một DB row provider vào nhiều domain key (realtime/daily/price_board...) sẽ nhân bản counters lịch sử vào từng hash. (b) Flush mỗi domain ghi đè cùng 1 DB row provider => domain flush sau ghi mất increment của domain khác; hoặc giữ tổng đã nhân bản. (c) Restart Redis => key miss => seed lại từ DB stale/đã bị overwrite sai. (d) Aggregate dùng `failures=max` (`:209`) che mất tổng nhưng không sửa semantics lưu trữ.
- **Ảnh hưởng:** AC10 (no-burst) đạt ở chiều "không mở lại sai do miss", nhưng AC3/AC11/rollback mirror về counters/DB durability không đúng. Read-through không "ghi đè state mới bằng row DB cũ" khi key còn tồn tại (state hash persistent, `:153`), nhưng sẽ resurrect state stale khi key mất.
- **Đề xuất sửa:** chọn 1: (1) domain `default` khi seed từ DB legacy row (chỉ 1 key seed, các domain khác start closed) + ghi rõ migration semantics; hoặc (2) lưu DB mirror per-domain (schema change, ngoài scope đã tuyên bố) — không phù hợp S2; hoặc (3) không seed counters, chỉ seed state/cooldown/open_count tối thiểu + đánh dấu seeded để flush dùng delta; hoặc (4) giữ Redis là source cho counters, DB chỉ mirror aggregate/display fields với CAS monotonic (never decrease). Phải có test cho "flush domain A không làm mất/lùi counter domain B".

### N2 [MAJOR] Probe token không có cơ chế trả về cho caller

- **Bằng chứng plan:** `is_circuit_open` spec nói "trả False và trả token cho caller" (`:147`, `:151`) nhưng signature khai báo chỉ `-> bool` (`:139`, `:183`). `record_provider_* / outcome` nhận `probe_token=None` (`:180-183`) và "Record outcome phải truyền `probe_token` để chỉ probe owner được close/reopen" (`:152`).
- **Vấn đề:** không có cơ chế lấy token (return tuple, out-param thực sự, thread-local, hay object state). Implementer không thể vừa giữ signature bool vừa trả token; nếu bỏ token thì mất guarantee "only probe owner closes/reopens" (O3/AC2/AC13).
- **Đề xuất sửa:** chốt API cụ thể, vd `is_circuit_open(...) -> tuple[bool, str | None]` (breaking nhưng có thể thêm wrapper compat) hoặc `probe_provider`/context object; hoặc `acquire_probe()` riêng; hoặc trả False nhưng lưu token vào Redis hash và yêu cầu record đọc/so khớp bằng probe key ownership (nhưng cần định nghĩa). Cập nhật AC13/test để assert token handoff.

### N3 [MINOR] Seed key-miss race chưa atomic

- **Bằng chứng plan:** "khi Redis key miss, seed từ DB row..." (`:164`) nhưng không nêu NX/Lua/check-before-write.
- **Vấn đề:** 2 worker cùng miss có thể seed chồng; worker sau có thể ghi đè outcome vừa được worker trước ghi sau seed.
- **Đề xuất sửa:** seed bằng Lua `if not EXISTS(key) then HSET ... end` / HSETNX pattern atomic; test concurrency nhỏ.

## Xác nhận các điểm đã đóng tốt

- O2 prefix: dùng đúng `_key_prefix()`/S1 logic (`:55-56`).
- O3 phần TTL/DEL/flush owner: TTL 90s, DEL trong Lua, inline traffic-driven, fail-open DB (`:146,153,161,163`).
- O4: OFF = legacy DB path thật, TESTING default legacy (`:192-197`, AC9).
- O6: runbook §12, cleanup, baseline, waiver, test matrix (`:286-310,327`).
- Empty invariant mở rộng đủ site (`:250-258`, AC5).
- Classify dựa exception thật vnbroker 3.11.0 (`:75-103`, AC1).

## Điều kiện để PASS r2

1. Đóng N1 bằng spec seed/flush/counter nhất quán với DB-per-provider + Redis-per-domain (kèm test "no counter regression across domains/flush/restart").
2. Đóng N2 bằng API probe token handoff cụ thể + test.
3. Đóng N3 bằng seed atomic.

Cổng: hiện **chưa đạt** (còn 2 major N1/N2, 1 minor N3). 
