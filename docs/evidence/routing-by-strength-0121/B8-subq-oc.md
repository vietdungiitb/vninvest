# B8 verdict — ROUTING-BY-STRENGTH-0121 (ghế 2)

> Ngày: 2026-12-18 · Worktree: `D:\Mujoco Projects\wt\routing-by-strength-0121` · HEAD `a4f19a595`
> Đối tượng: code @ `a4f19a595`, plan `948d0848a`, `B4-consensus.md` (8a470d57c), `gates.md`
> Đã đọc diff thật `git diff origin/dev HEAD`: 21 file, 2033 insertions / 88 deletions.
> Không đọc verdict B8 của ghế còn lại; kết luận độc lập trên HEAD.

**Identity (theo brief):**
- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode-go/beam-contributor#max`
- coder: `opencode-go/subq-savant-1.4-free#max`
- auditor ghế 2 (tôi): `opencode/subq-savant-1.4-free#max`
- auditor còn lại: `opencode-go/iceman-contributor-free` (highest-variant: none-available)

## 1. Verdict

**NEED_REVISION** — 0 blocker · 1 major · 6 minor.

Phần routing nền đúng: bảng 8 domain, sanitizer chặn DNSE ở daily/company/financials, price board/intraday/listing có fallthrough thật, listing DNSE truyền credential purpose `listing`, corporate actions giữ contract raise. Nhưng **company và financials chưa có vòng chain KBS→VCI** như bảng §2.4 và AC2 yêu cầu (chỉ sanitize source), nên dưới KBS IP-block hai endpoint này vẫn không bao giờ thử VCI.

## 2. Số liệu tự chạy (độc lập, không tin gates.md)

| Hạng mục | Lệnh / phạm vi | Kết quả | Bằng chứng |
|---|---|---|---|
| Django check | `manage.py check` (local, runbook §12.2 cho phép) | `System check identified no issues (0 silenced).` PASS | terminal |
| Targeted routing v2 | `test_provider_routing identity_access.tests.test_broker_credentials`, `PROVIDER_ROUTING_V2_ENABLED=true` | `Ran 37 tests` · `OK` | log `/tmp/subqoc-b8/logs/target-v2.log` (VPS, 19:39) |
| Targeted routing legacy | cùng suite, `PROVIDER_ROUTING_V2_ENABLED=false` | `Ran 37 tests` · `OK` | log `target-off.log` (19:40) |
| Mutation ≥1 | copy code, đổi `for provider in candidates:` → `candidates[:1]` tại `vnbroker_adapter.py:882`, chạy targeted v2 | `Ran 37 tests` · `FAILED (failures=1)` đúng tại `test_price_board_batch_falls_through_chain_on_provider_failure` (`AssertionError: 'TPB' not found in {}`) · `REMOTE-RC:1` | output VPS |
| Regression matrix 14 module | legacy/v2 | **CHUA CHAY** — lần đầu trùng DB với session khác (teardown `database "..." is being accessed by other users`); lần chạy cách ly treo ở bước dọn DB sau test, đã kill | không có summary sạch |
| Baseline subset `5b10f733d` | 4 module chứa 12 fail | **CHUA CHAY** — chưa chạy được trong thời gian phiên | — |
| AC8 post-deploy / AC11 p95 | deploy thật | **CHUA CHAY** — chưa deploy, thuộc B7/B9 | — |

Đánh giá: 37/37 test routing xanh ở cả 2 chế độ; mutation bị bắt đúng 1 test. **Không** chứng minh được 12 failure của matrix là pre-existing trong phiên này; số liệu `304 tests / 12 failures` trong `gates.md:63-64` chưa được tôi tái lập.

## 3. Teardown

- DB tạm `routing_b8_sqoc` / `test_routing_b8_sqoc`: đã DROP (xác nhận `WITH (FORCE)`, query còn lại rỗng).
- Code copies + script tạm `/tmp/subqoc-b8`, `/tmp/sqoc-*.tar.gz`, `/tmp/b8-sqoc-*.sh`: đã xoá.
- Không sửa source trong worktree; chỉ thêm file verdict này (ngoài ra worktree có file untracked của session khác, tôi không chạm).

## 4. Findings
**F1 [MAJOR] `fetch_company_info` / `fetch_company_financials` không có vòng fallback KBS→VCI như chain §2.4/AC2.**
- Plan: `§2.4:177-178` chain `company = KBS,VCI` và `financials = KBS,VCI`; `§3.7:294` "Chain company (KBS -> VCI)"; `§3.8:301` "Chain financials (KBS -> VCI)"; AC2:62 yêu cầu provider đầu fail/circuit-open thì provider kế được gọi.
- Code: `vnbroker_adapter.py:1824` chỉ sanitize `source = _resolve_realtime_source(source, domain='company') or 'KBS'`, rồi `acquire_probe(source, domain='company')` một lần `:1828` và `Company(symbol=..., source=source)` một lần `:1835` — không có loop provider. Financials y hệt: sanitize `:1950`, probe một lần `:1954`, một `Finance(...)`; `get_company_financials_response:2169` cũng gọi một source.
- Test hiện có chỉ kiểm sanitizer (`test_explicit_source_sanitizer_company_dnse_forbidden`), không có test "KBS fail → VCI được gọi" cho company/financials; `gates.md:93` (AC2) chỉ dẫn test price board.
- Tác động: KBS đang bị DROP IP từ VPS (đã ghi trong ledger) ⇒ company/financials vẫn chờ KBS timeout rồi trả rỗng, không dùng VCI; bảng routing ở hai domain này chỉ là khai báo. Đây là vi phạm chain/AC, không phải hành vi được plan chấp nhận.

## 5. Minor

**F2 [MINOR] `get_provider_chain` không thực sự "filter" theo config.**
- `provider_routing.py:118-130` chỉ log config, chain `:132` luôn = toàn bảng. `§2.1:83` nói SOC có thể "thu hep chain". Hành vi hiện tại an toàn (không thể reorder/mở rộng) nhưng contract "narrow" không được implement và không có test nào assert narrow. Cần sửa chữ plan hoặc implement filter.

**F3 [MINOR] Tape-history entrypoint không đi qua bảng routing.**
- `fetch_intraday_tape_history` (`vnbroker_adapter.py:1614+`) không gọi `get_provider_chain('intraday_tape_history')`; hành vi DNSE-only + budget `dnse:trades` khớp bảng nhưng "wire mọi entrypoint qua bảng" không đúng cho entrypoint này. Ngoài ra `§3.3` còn hai lựa chọn credential (`realtime` hoặc purpose mới) chưa chốt.

**F4 [MINOR] Thiếu test entrypoint financials explicit-source DNSE.**
- AC3 gồm `company`, `financials`, `daily`; test wiring chỉ có company (`test_explicit_source_sanitizer_company_dnse_forbidden`) và daily. Table-level test có cover cả 3, nhưng entrypoint financials không có test. Thêm 1 test tương tự company.

**F5 [MINOR] AC6 chỉ so key string, chưa kiểm isolation hành vi.**
- `test_circuit_and_budget_keys_are_domain_scoped` (`test_provider_routing.py:386-398`) so `_state_key` khác nhau + `_bucket_name`; không có test "provider open ở domain A thì call domain B vẫn chạy" như AC6 mô tả. Cần ít nhất một test call-level với `acquire_probe` giả.

**F6 [MINOR] Listing gate tiêu budget trước khi kiểm credential DNSE.**
- `_acquire_listing_gate` (`vnbroker_adapter.py:1213-1225`) acquire budget; nếu `_build_listing_client('DNSE')` trả None vì thiếu credential (`:1170-1182`), token đã bị tiêu rồi mới skip. Nên kiểm credential trước khi acquire budget cho leg DNSE.

**F7 [MINOR] Evidence/doc hygiene.**
- `gates.md:4` ghi HEAD `8a470d57c` (docs-only) trong khi code thật ở `a4f19a595`.
- `§0#22:36` và `§3.1:249` dẫn command `:55`/`:107`; code thật `reanchor_all_to_provider.py:56`, `backfill_adj_close_legacy.py:111`.
- `provider_routing._log_ignored` nhánh `PROVIDER_ROUTING_UNAVAILABLE` (`:92-96`) không thể chạm với bảng hiện tại (SSI không nằm trong bảng), nên rule "provider unavailable bị loại" chưa có test thật.

## 6. CHUA CHAY
- Regression matrix 14 module (legacy + v2) và baseline subset `5b10f733d`: `CHUA CHAY` — chưa có lần chạy sạch độc lập trong phiên này; lý do: trùng DB với session khác và lần chạy cách ly treo ở bước dọn DB sau test (đã kill, DB đã dọn).
- AC8 post-deploy, AC11 p95 company: `CHUA CHAY` — chưa deploy.
- Full suite `run_tests.py`: `CHUA CHAY` — ngoài phạm vi slice.

## 7. Kết luận
NEED_REVISION (0 blocker · 1 major · 6 minor). F1 phải đóng (thêm chain fallback cho company/financials kèm test KBS fail → VCI chạy, hoặc waiver có văn bản của Owner nếu chấp nhận chỉ sanitize). Các minor có thể đóng ở vòng sau/B6-B8.