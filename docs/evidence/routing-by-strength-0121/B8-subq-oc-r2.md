# B8 verdict vòng 2 — ROUTING-BY-STRENGTH-0121 (ghế 2)

> Ngày: 2026-12-18/19 · Worktree: `D:\Mujoco Projects\wt\routing-by-strength-0121` · HEAD `60960ce11`
> Đối tượng: fix F1/F6 @ `60960ce11`, plan `948d0848a`, `gates.md` §10
> Đã đọc r1 của tôi `B8-subq-oc.md` (88604c233) + `gates.md` §10. KHÔNG đọc verdict r2 của ghế còn lại.
> Chỉ đọc + chạy kiểm chứng trên VPS; không sửa source trong worktree.

**Identity (theo brief):**
- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode-go/beam-contributor#max`
- coder: `opencode-go/subq-savant-1.4-free#max`
- auditor ghế 2 (tôi): `opencode/subq-savant-1.4-free#max`
- auditor còn lại: `opencode-go/iceman-contributor-free` (highest-variant: none-available)

## 1. Verdict r2

**AGREE + reservation** — 0 blocker · 0 major · 4 minor reservation (F2/F3/F5/F7 từ r1).

- **F1 ĐÓNG**: company/financials có chain thật KBS→VCI, fallthrough đúng các lớp lỗi của §2.2, explicit DNSE không tới DNSE, hết chain trả đúng contract cũ, legacy flag=false vẫn 1 provider.
- **F6 ĐÓNG**: credential DNSE được kiểm trước probe/budget.
- **F4 ĐÓNG**: đã có test financials explicit-DNSE.
- Các minor F2/F3/F5/F7 vẫn mở như reservation (không nâng mức).

## 2. F1 đóng bằng bằng chứng tự chạy

| Hạng mục | Phạm vi | Kết quả | Log |
|---|---|---|---|
| Targeted v2 | `market_data.tests.test_provider_routing identity_access.tests.test_broker_credentials`, `PROVIDER_ROUTING_V2_ENABLED=true` | `Ran 45 tests` · `OK` · rc 0 | `/tmp/subqoc-b8r2/logs/target-v2.log` |
| Targeted legacy | cùng suite, `PROVIDER_ROUTING_V2_ENABLED=false` | `Ran 45 tests` · `OK` · rc 0 | `target-off.log` |
| Company/financials subset v2 | `test_provider_routing test_provider_budget` | `Ran 68 tests` · `OK (skipped=7)` · rc 0 | `company-v2.log` |
| Company/financials subset legacy | cùng subset, flag=false | `Ran 68 tests` · `OK (skipped=7)` · rc 0 | `company-off.log` |
| Mutation ≥1 | copy code, `_company_domain_chain(source, 'company')` → `[:1]` tại `vnbroker_adapter.py:1844`, chạy subset v2 | `Ran 68 tests` · `FAILED (failures=2)`: `test_company_falls_back_to_vci_when_kbs_fails`, `test_company_explicit_dnse_falls_back_to_vci_never_dnse` · rc 1 | `company-v2.log` (mutation) |
| Django check | `manage.py check` trên HEAD | `System check identified no issues (0 silenced).` | terminal |

Đọc code fix:
- `_company_domain_chain` (`vnbroker_adapter.py:1829-1833`): v2 ⇒ `get_provider_chain(domain, preferred=source, soc_config=...)`; legacy ⇒ `[_resolve_realtime_source(source)]`.
- `fetch_company_info` (`:1836-1846`) lặp chain, dừng ở payload đầu tiên khác None; `_fetch_company_info_from_provider` (`:1851`) trả `None` khi: circuit gate không acquire được, provider ném lỗi (timeout/transport/auth/quota/rate-limit), hoặc cả 4 method rỗng (`not _any`). Hết chain ⇒ dict rỗng đúng contract cũ.
- `fetch_company_financials` (`:1968-1978`) + `_fetch_company_financials_from_provider` (`:1984`) cùng cấu trúc với 3 method.
- Explicit DNSE: `get_provider_chain` loại DNSE ở domain company/financials (bảng SSOT) ⇒ chain `KBS,VCI`; test `test_company_explicit_dnse_falls_back_to_vci_never_dnse` và `test_financials_explicit_dnse_never_reaches_dnse` xác nhận.
- Legacy: `_company_domain_chain` trả đúng 1 source ⇒ vòng lặp 1 phần tử, giữ hành vi cũ; `test_provider_budget` legacy (4 budget acquire/provider) xanh.

## 3. F6

- `_resolve_dnse_listing_credentials` (`vnbroker_adapter.py:1164-1171`) bọc resolver purpose `listing`.
- `_acquire_listing_gate` (`:1217-1226`) kiểm credential DNSE **trước** `acquire_probe`/`acquire_provider_budget`; thiếu credential ⇒ `(False, False)` + log, 0 token tiêu.
- Test `test_listing_gate_checks_dnse_credential_before_budget` / `test_listing_gate_proceeds_when_dnse_credential_available` xanh trong 45-test suite.

## 4. Phạm vi regression và CHUA CHAY

- **Tôi tự chạy**: 45 routing tests (2 chế độ) + 68 company/financials subset (2 chế độ) + mutation + `manage.py check`.
- **CHUA CHAY từ phía tôi**: regression matrix 14 module và baseline subset `5b10f733d` — không chạy lại trong vòng này. `gates.md:146` báo legacy/v2 `304 tests / 12F / 39 skip` cùng 12 tên pre-existing; tôi **không tái lập** con số này (r1 đã gặp va chạm DB giữa phiên).
- **CHUA CHAY**: AC8 post-deploy, AC11 p95 company (chưa deploy, B7/B9).
- Không có test mới đỏ nào trong các batch tôi chạy.

## 5. Minor reservation còn mở (không nâng mức)

- **F2** `get_provider_chain` không thực sự narrow theo config: `provider_routing.py:118-132` chỉ log rồi trả toàn bảng; plan `§2.1:83` nói SOC có thể thu hẹp. Chưa sửa.
- **F3** `fetch_intraday_tape_history` (`vnbroker_adapter.py:1625`) vẫn không gọi bảng routing (hành vi DNSE-only + budget `dnse:trades` khớp bảng, nhưng "wire mọi entrypoint" chưa đúng cho entrypoint này).
- **F5** AC6 mới kiểm key string (`test_provider_routing.py:386-398`), chưa có test call-level "provider open ở domain A không chặn domain B".
- **F7** Doc/evidence hygiene: plan `§0#22:36`/`§3.1:249` dẫn command `:55`/`:107`, code thật `reanchor_all_to_provider.py:56`, `backfill_adj_close_legacy.py:111`; nhánh log `PROVIDER_ROUTING_UNAVAILABLE` (`provider_routing.py:92-96`) vẫn không thể chạm với bảng hiện tại.

Các minor r1 đã đóng: F4 (test financials explicit-DNSE), F6 (listing gate credential-order).

## 6. Teardown

- DB tạm `routing_b8_sqoc2` / `test_routing_b8_sqoc2`: đã DROP `WITH (FORCE)`; query còn lại `routing_b8*` = rỗng.
- `/tmp/subqoc-b8r2`, tarball code và các script tạm trên VPS: đã xoá.
- Không sửa source trong worktree (chỉ thêm file verdict này; file untracked `FREE_POOL_PROBE2_2026-12-18.md` thuộc session khác, không chạm).

## 7. Kết luận

AGREE + reservation (0 blocker · 0 major · 4 minor). F1 đã đóng bằng code + test tự chạy + mutation bị bắt; F6/F4 đóng. Không phát hiện regression mới trong các batch đã chạy. Matrix 14 module và baseline là `CHUA CHAY` từ phía tôi (dùng batch coder/iceman trong `gates.md` nếu coordinator chấp nhận); AC8/AC11 chờ deploy B7/B9.