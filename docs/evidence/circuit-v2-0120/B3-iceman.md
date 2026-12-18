# B3 Verdict — CIRCUIT-V2-0120 (iceman)

- **Slot / provider rule:** auditor slot = `opencode/iceman-free` (provider `opencode`, model `iceman-free`, khác provider/slot với planner `opencode-go/beam-contributor#max`, coder dự kiến `opencode-go/iceman-contributor-free`, auditor còn lại `opencode/subq-savant-1.4-free#max`). Tôi không đọc verdict slot kia trước khi chốt.
- **Đối tượng:** `docs/PLAN_CIRCUIT_V2_0120.md` @ `870f33b76` (HEAD worktree `feat/circuit-v2-0120` = `870f33b76`, khớp). Audit chỉ đọc + lập verdict.
- **Verdict:** **NEED_REVISION** (O1..O6). Không REJECT vì hướng thiết kế (Redis state machine, classify, atomic probe, wiring) đúng hướng; nhưng có rủi ro vận hành/compat cần chốt trước code.

## 1) Rà lessons thật (đối chiếu plan)

| Lesson | Nội dung cốt (đã đọc) | Plan có vi phạm? | Ghi chú |
|---|---|---|---|
| L-V01 (verification.md:10) | script/đo phải có đối chứng; không tin số chưa kiểm chứng | **Có rủi ro** | Plan khẳng định prefix `core:1` và `_cache_key_prefix()` khớp S1 nhưng không trích bằng chứng từ settings/code thật; code thật là `_key_prefix()` (provider_budget.py:149) và derive từ cache KEY_PREFIX/VERSION (core:1) — đúng giá trị nhưng tên hàm/env trong plan lệch (§3). |
| L-V04 (verification.md:73) | test xanh giả vì URL/fixture/assert rỗng; phải có test dương tính | **Có rủi ro** | Plan có test dương/âm cho classify (tốt). Nhưng AC3 "50 success trong CLOSED <60s => save 0 lần" dễ xanh giả nếu mock đếm sai target; plan chưa nói rõ patch điểm nào (`VnbrokerProviderHealth.save` hay repository layer) và chưa có control dương tính cho "save=1 khi flush". |
| L-G02 (build-gates.md:19) | không báo PASS cho thứ chưa chạy | **Đạt** | AC10 ghi `CHƯA CHẠY` nếu chưa deploy (plan:40,254-255). Tốt. |
| L-M05 (multi-agent-2.md:6) | Docker chết => new-agent fail; slice không sửa BE thì ghi rõ | N/A trực tiếp | Plan là BE; không vi phạm. |
| L-M07 (multi-agent-2.md:34) | gate byte-sensitive drift ở worktree; dùng waiver `SKIP_PRE_PUSH_GATE=1` có lý do | **Đạt** | Plan §5 nêu waiver L-M07 (plan:229). |
| L-M08 (multi-agent-2.md:48) | đọc runbook VPS staging; mọi thử nghiệm trên VPS | **Đạt một phần** | Plan §5 có lệnh VPS/Redis DB tạm/teardown (plan:215-229). Nhưng chưa nhắc runbook `docs/STAGING_VPS_RUNBOOK.md` §12 bằng tên; cần nêu rõ trong brief thực thi. |
| L-T01 (tooling-traps.md:44) | ghi file đổi line-ending; check `git diff --numstat` | **Cảnh báo vận hành** | Không thấy trong plan; coder phải tuân khi sửa. |
| L-B01 (backend.md:6) | BE test cần Postgres, không ép SQLite | **Đạt** | Plan chạy `manage.py test` trên VPS Postgres (plan:223-228). |

Checklist lessons trong plan (plan:246) có L-002/L-M02/L-005/L-B01/L-B02/L-V01/L-V04/L-G02/L-M08 — **không thấy L-T01, L-M07, L-M05** dù M07/M08 có nhắc ở thân. Không phải blocker nhưng checklist chưa đủ các lesson task yêu cầu rà.

## 2) Rủi ro vận hành — migrate/seed state Redis (FOCUS #2)

- **Bằng chứng hiện trạng:** circuit là DB-only per-provider (`vnbroker_provider_health.py:122-207`), row unique theo provider (`models.py:617-646`). `is_circuit_open()` mở HALF_OPEN khi cooldown hết dựa trên `circuit_opened_at` DB (vnbroker_provider_health.py:180-207). Trên staging KBS đang half_open/40k failures (theo đề bài).
- **Plan:** §2.4-2.5 chỉ mô tả state khi có key Redis; §2.5 ghi "Redis unavailable ⇒ fallback DB (legacy)". **Không có bước seed/migrate DB -> Redis khi Redis có nhưng key chưa tồn tại**.
- **Hệ quả:** lúc deploy, Redis có sẵn nhưng chưa có `core:1:circuit:*` => code nhánh Redis (không unavailable) sẽ coi như không có state (closed). KBS (đang chết) sẽ được thử lại hàng loạt cho tới khi đủ `threshold` failures *mỗi domain* (`realtime`, `intraday_history`, `daily`...) mới mở lại. Đây là thundering herd đúng lúc deploy.
- **AC thiếu:** không có AC nào yêu cầu "khi deploy với DB row đang OPEN/HALF_OPEN cho KBS, Redis được seed/tôn trọng state để không burst". Cần thêm AC/step: khởi tạo Redis hash từ DB row hiện có (hoặc đọc-through DB khi key miss) + test.
- **Đánh giá:** **O1 (major, vận hành).**

## 3) Redis key prefix (FOCUS #3)

- **Bằng chứng thật:** `provider_budget.py:149-164` dùng `_key_prefix()`; env override là `PROVIDER_BUDGET_KEY_PREFIX`; default derive từ `settings.CACHES['default']` KEY_PREFIX=`core`, VERSION=`1` => `core:1` (provider_budget.py:155-164). `settings.py:504-510` xác nhận cache default `core`/`1` db1.
- **Plan:** §2.1 nói "Prefix/version giống S1: `{prefix}` = `_cache_key_prefix()`..." và override `PROVIDER_BUDGET_KEY_PREFIX`/`CIRCUIT_REDIS_KEY_PREFIX`. Tên hàm `_cache_key_prefix()` **không tồn tại** trong code (grep không có). Env `CIRCUIT_REDIS_KEY_PREFIX` cũng chưa tồn tại.
- **Rủi ro:** implementer copy tên theo plan sẽ tạo hàm/env mới lệch quy ước S1; hoặc dùng nhầm tên. Giá trị mặc định `core:1` là đúng, nhưng plan chưa "chứng minh prefix từ settings thật" bằng trích dẫn code (chỉ assert). AC10 verify pattern đúng (`core:1:circuit:*`) nhưng nên ràng buộc implementer dùng cùng helper/logic với S1.
- **Đánh giá:** **O2 (minor nhưng dễ gây lệch key/AC10 verify sai như S0 AC6).** Cần chốt: dùng `_key_prefix()`/helper chung hoặc hàm mới nhưng cùng logic y hệt; env name rõ (một hay hai env).

## 4) Cooldown/backoff, probe TTL, flush (FOCUS #4)

- **Backoff cap 3600s:** hợp lý cho KBS chết cả ngày (1 lần thử/giờ). Công thức `base*2^(n-1)` cap 3600 (plan:133) ổn; cần xác nhận base lấy từ SOC config runtime (get_soc_vnbroker_config) — khớp hiện trạng (vnbroker_provider_health.py:152-153,195-198).
- **Probe TTL 30s vs provider timeout 30s:** **rủi ro race**. `settings` timeout connect/read/write/pool cho vnbroker là 10/30/10/5 (vnbroker_provider_health.py:48, cũng SOC default). Một probe thật có thể mất ~30s đọc + overhead; TTL probe 30s có thể hết ngay lúc request còn đang chạy => worker khác `SET NX` lại được (probe key hết) => mất tính single-probe. Plan §2.5 nói "nếu probe key hết (probe crash) ⇒ thử acquire lại" — đúng cho crash, nhưng cũng kích hoạt khi request chỉ đang chậm.
- **Flush 60s ai chịu trách nhiệm:** plan nói "Flush định kỳ ≥60s ⇒ save..." (§2.6,122-125) nhưng không nêu trigger. Không có Celery beat/task mới trong plan. Vậy flush chỉ xảy ra khi có request gọi `record_provider_*`/`is_circuit_open` và thấy quá hạn — nghĩa là phụ thuộc traffic, và cũng chạy trên request path (thêm DB write thỉnh thoảng). Cần ghi rõ owner/trigger; nếu muốn không phụ thuộc traffic thì phải thêm task beat (và đó là dependency mới).
- **Đánh giá:** **O3 (major).** Cần: probe TTL > max(read_timeout, observed p99) + buffer (vd 90s) hoặc gia hạn; và chốt trigger flush.

## 5) DB fallback khi Redis down (FOCUS #5)

- **Hướng plan chọn:** Redis unavailable => fallback DB legacy, read-modify-write DB, không crash; "circuit legacy (DB-only) thực chất tắt" khi kill-switch off (§6) — mâu thuẫn chữ (xem O4). Khi Redis lỗi, plan §2.5/2.6/7 chọn fallback DB.
- **Hợp lý/không:**
  - Fallback DB giữ hành vi cũ => **an toàn hơn** tắt hẳn circuit trong lúc Redis sự cố.
  - Nhưng Redis down chỉ "unavailable" (exception) mới fallback. Trường hợp xấu hơn: Redis chập chờn / stale key / DB mirror chưa flush (tối đa ~60s) => failover qua lại có thể làm mất tín hiệu gần nhất. DB mirror lag 60s nghĩa là revert/fallback đọc state cũ (có thể thấy CLOSED dù Redis vừa OPEN, hoặc ngược lại).
  - Fallback DB là per-provider (model unique provider), còn Redis là per-(provider,domain). Khi fallback, domain bị gộp về 1 row/provider => **domain collapse** (lỗi domain này có thể mở circuit ảnh hưởng domain khác). Chấp nhận được như degraded mode nhưng phải ghi rõ.
- **Đánh giá:** **O4 (major về spec/rollback clarity).**

## 6) Kill-switch + TESTING + compat test cũ (FOCUS #6, #9)

- **Bằng chứng:** plan §2.9 "Off ⇒ no-op: record không chạm Redis/DB; `is_circuit_open` False..." và §6 "Kill-switch... thực chất tắt; nếu cần legacy behavior, revert module". TESTING default false.
- **Vấn đề:** OFF không phải "về circuit cũ" mà là "tắt circuit hoàn toàn". Điều này (a) không đáp ứng rollback an toàn kỳ vọng "flag về legacy DB-only", (b) **phá compat test hiện có**. Ví dụ `tests/test_vnbroker_provider_health.py:8-47` gọi `is_circuit_open/record_provider_failure` kỳ vọng hành vi DB thật và không set `PROVIDER_CIRCUIT_V2_ENABLED`; `tests/test_vnbroker_adapter_circuit_fallback.py:93-124` (HalfOpenTransitionTests) cũng dựa hành vi thật. Với TESTING default OFF theo plan, các test này sẽ bị đổi nghĩa (is_circuit_open luôn False / record no-op) => FAIL hoặc xanh giả.
- **Rollback state DB mirror (FOCUS #9):** DB chỉ flush khi transition/60s (§2.6). Code cũ (revert module) đọc/ghi DB mỗi lần gọi (vnbroker_provider_health.py:140,177,205). Sau khi chạy v2 một thời gian, DB mirror có thể stale (counters/last_success_at/consecutive_failures/open_count-không-có) => revert module sẽ quyết định circuit dựa trên DB cũ. Plan chưa có bước reconcile DB từ Redis trước revert, cũng chưa có AC.
- **Đánh giá:** **O1 liên quan + O4 (critical/major).** Cần chọn 1 trong 2: (A) kill-switch OFF = legacy DB-only path y hệt code cũ (khuyến nghị cho rollback thật), hoặc (B) giữ OFF=no-op nhưng phải cập nhật toàn bộ tests cũ + chấp nhận rollback chỉ bằng revert code + thêm bước reconcile.

## 7) Wiring + double-count + domain model (FOCUS #4/5/6 liên quan)

- `_fetch_intraday_frame` hiện không gọi provider-level `record_provider_success/failure` (chỉ warm cache + metrics) — adapter.py:304-364 xác nhận. Plan §3.1 đề xuất thêm record provider-level. Đồng thời `_circuit_record_provider` (warm per-symbol-provider cache) vẫn giữ (plan:144,166). Hai hệ thống song song (warm cache + provider health) là chấp nhận được nhưng cần nêu rõ "không double-count vào cùng một state" (chúng khác state). OK.
- `fetch_intraday_tape_history` có budget nhưng không health record (adapter.py:1389+). Plan chọn task ghi health, adapter không ghi — hợp lý để tránh double-count (§3.2). Cần đảm bảo mọi exit path task (empty/rate_limit/budget exhausted/exception) đều record outcome đúng class.
- Adapter có nhiều call sites record_provider_* không truyền domain (daily 1005/1032/1042/1051/1059, realtime 661/664, price_board 852/884/891). Plan §3.3 nói "Cập nhật ... truyền domain phù hợp (minimal edits)". Đúng hướng nhưng chưa liệt kê company/financials (budget có domain company/financials ở 1579-1705 nhưng grep không thấy record_provider_* tương ứng) — cần xác nhận có call site health nào cho company/financials không; nếu chưa có thì "không đổi behavior" đúng nhưng domain coverage không đầy đủ.
- **Snapshot/per-provider aggregation khi có per-domain Redis state:** model DB unique theo provider (models.py:620), snapshot build từ DB rows per provider (vnbroker_provider_health.py:261-288). Nếu state chuyển per-domain ở Redis, snapshot đọc Redis phải aggregate thế nào (worst-of domains? per-domain detail?) mà vẫn giữ shape FE. Plan §2.8 nói "giữ shape FE; đọc Redis state nếu có, fallback DB" nhưng không định nghĩa quy tắc aggregate. Đây là lỗ hổng spec.
- **Đánh giá:** **O5 (major).**

## 8) Test VPS / §12.3 (FOCUS #7)

- Plan §5 có Redis DB 15, DB tạm, baseline pre-existing, waiver L-M07, không dùng `tail/head` pipe nguy hiểm (không thấy). Có lệnh cụ thể.
- **Thiếu:** chưa ghi rõ image name/tag pattern như S1 gates (S1 dùng `vninvest-core-api:cutover`), chưa ghi bước dọn image/container/worktree VPS sau chạy (§12.3 cleanup), chưa ghi "đọc runbook §12 trước khi chạy" (L-M08). Baseline pre-existing yêu cầu "ghi origin/dev sha + tên test fail (mẫu ... gates.md:23-33)" — có mẫu, nhưng chưa ghi sha hiện tại tại thời điểm plan (chỉ nói sẽ ghi) => chấp nhận được vì đo lúc chạy.
- **Đánh giá:** **O6 (minor).**

## 9) AC10 post-deploy (FOCUS #8)

- AC10 ghi "Verify Redis key thật `core:1:circuit:*` + payload console ...; hành vi khi KBS chết ... → `CHƯA CHẠY` nếu chưa deploy" (plan:40). §8 cũng đánh dấu `CHƯA CHẠY` (plan:254-255). Đạt L-G02.
- Cần thêm điều kiện verify "không burst KBS sau deploy" (liên quan O1) vào checklist post-deploy.

## Bảng đối chiếu AC / kiểm soát

| AC | Khả thi? | Rủi ro chính | Kết luận |
|---|---|---|---|
| AC1 classify | Có | cần test dương/âm đủ 6 loại + message variants | OK nếu bổ sung case `OA-401`/`ReadTimeout` thật |
| AC2 state machine + single probe | Có nhưng spec hở | probe TTL race với timeout 30s; key-miss khi Redis có nhưng chưa seed | Cần sửa O1/O3 |
| AC3 DB write chỉ transition/flush | Có | trigger flush không rõ; mock target dễ xanh giả | Cần làm rõ O3/L-V04 |
| AC4 wiring intraday+backfill | Có | chưa liệt kê đủ exit paths backfill (ProviderBudgetExhausted/rate_limit/empty) | Cần checklist exit-path |
| AC5 empty bất biến | Có | phải giữ cả warm-cache + provider-level semantics | OK |
| AC6 backoff | Có | open_count không có trong DB schema cũ; reconcile/revert? | Cần nêu rõ nguồn sự thật open_count |
| AC7 Redis lỗi fallback DB | Có | domain collapse + stale mirror window | Cần ghi degraded-mode rõ (O4) |
| AC8 regression | Có | nhiều test cũ sẽ vỡ nếu kill-switch OFF=no-op; plan chỉ nói "cập nhật test_vnbroker_provider_health.py" | Mở rộng O4 |
| AC9 kill-switch | Mâu thuẫn với rollback | OFF=no-op tắt circuit, không về legacy | Sửa O4 |
| AC10 post-deploy | Đúng CHƯA CHẠY | thiếu bước seed/migrate state => burst KBS | Sửa O1 |

## Findings (NEED_REVISION)

- **O1 (major, vận hành):** Không có cơ chế seed/migrate/read-through state DB -> Redis khi key miss. Deploy với Redis sống + DB đang OPEN/HALF_OPEN (KBS 40k failures) sẽ coi circuit đóng và thử lại hàng loạt. Cần AC + thiết kế khởi tạo từ DB row (hoặc conservative default OPEN cho provider có row OPEN chưa hết cooldown) + test.
- **O2 (minor):** Tên/nguồn prefix lệch với S1 (`_cache_key_prefix()`/`CIRCUIT_REDIS_KEY_PREFIX` không tồn tại; S1 dùng `_key_prefix()` + `PROVIDER_BUDGET_KEY_PREFIX`/cache default). Cần chốt một helper/logic duy nhất và chứng minh bằng code/settings.
- **O3 (major, khả thi):** Probe TTL 30s đụng timeout read 30s => có thể mất single-probe khi request chậm (không phải crash). Flush 60s không có owner/trigger rõ (traffic-driven ngầm). Cần TTL buffer/renew và chỉ rõ trigger flush.
- **O4 (major, rollback/compat):** Kill-switch OFF được mô tả là no-op tắt circuit (không legacy). Điều này phá test cũ (`test_vnbroker_provider_health.py`, `test_vnbroker_adapter_circuit_fallback.py`, các mock kỳ vọng signature/side effect) và làm rollback flag không thật sự về legacy; đồng thời DB mirror lag (flush 60s, chỉ transition) khiến revert module đọc state stale. Cần chọn OFF=legacy hoặc cập nhật toàn bộ compat + quy trình revert/reconcile.
- **O5 (major, spec):** Redis state per-(provider,domain) nhưng DB model/shape snapshot per-provider unique. Plan chưa định nghĩa aggregate cho `get_circuit_snapshot/build_provider_health_payload`, chưa định nghĩa domain collapse khi fallback DB, chưa liệt kê company/financials health call sites. Cần bảng ánh xạ domain->row/aggregate và quy tắc giữ shape FE.
- **O6 (minor, cổng chạy):** Thiếu nhắc runbook §12/L-M08 rõ ràng, thiếu cleanup VPS/image/worktree, thiếu ảnh hưởng test cũ ngoài file được nêu.

## Điều kiện PASS (để B3 quay lại PASS/AGREE)

1. Chốt O1 bằng AC migration/seed hoặc read-through có test (không burst KBS sau deploy).
2. Chốt O3 (probe TTL/cooldown/flush owner) bằng số liệu cấu hình rõ.
3. Chốt O4: OFF=legacy (khuyến nghị) hoặc ma trận compat+rollback+reconcile DB.
4. Chốt O5: aggregate shape + domain fallback semantics.
5. Bổ sung O2/O6 vào plan (chỉnh nhỏ).

*Không đọc verdict slot kia trước khi chốt. Không đọc tiếng Việt qua console shell (dùng tool đọc file).*
