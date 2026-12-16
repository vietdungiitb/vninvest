# B8 RE-AUDIT VERDICT — INGEST-REDUCE-1216 (auditor: subq)

- Ngày: 2026-12-16
- Worktree: `D:\Mujoco Projects\wt\ingest-reduce-1216` · branch `feat/ingest-reduce-1216`
- HEAD khi audit: `ce8a51921203a75b28bb03841f512c6ff9296ec5` (đúng gốc audit kỳ vọng; chưa có commit verdict B8 nào khác trên HEAD)
- Base so sánh: `origin/dev` = `da6e7218c665eed7b5fe1b066e3cf5965db8cb60` (fetch trong phiên này)
- Phạm vi audit: coder B6-impl `opencode/big-pickle` (test `432abe644` + impl `0f6aa3cae`), coder evidence `opencode-go/iceman-contributor-free` (`ce8a51921`). Tôi là `opencode-go/subq-savant-1.4-free#max` — không phải các model đó, không phải planner/coordinator.
- Heartbeat claim đầu phiên: OK.
- Phạm vi quyền: chỉ đọc + ghi đúng file verdict này; không sửa source/test/plan/gates.md.

## Verdict B8: AGREE (kèm reservation R1-R3)

Code đúng AC1/AC2, đúng scope plan §4, không regression. Toàn bộ số liệu gates.md mà tôi chạy lại được đều khớp. Cổng ra B8: **0 blocker + 0 major**.

- **R1 (không chặn, đóng ở ops sau deploy):** AC4/AC5 (PT kwargs trong DB, run bù days=14, đếm DailyPrice, duration) vẫn `CHUA CHAY` — đúng như gates.md ghi, cần coordinator/ops đóng theo plan §7.2-§7.5 sau khi deploy. Không được coi slice DONE trước khi đóng.
- **R2 (minor, đóng khi ledger):** `vninvest_core/tests/test_price_migration_pause.py` không nằm trong danh sách file của plan §4 SCOPE nhưng nằm trong claim glob `vninvest_core/tests/**` và thuộc AC2 ("tuỳ chọn thêm test settings days==10"). Không phải vi phạm, nhưng ghi rõ trong ledger.
- **R3 (minor, đóng khi PR body):** waiver push `SKIP_PRE_PUSH_GATE=1` có cơ chế thật và tiền đề đã kiểm chứng (dưới), nhưng phê duyệt chat của coordinator không kiểm chứng được từ artifact repo; chỉ ghi nhận theo gates.md.

## 1. Kiểm diff thật `git diff origin/dev...HEAD`

Diff nguồn (4 file, 11 dòng đổi) do tôi tự đọc từ patch UTF-8:

| File | Thay đổi | Đối chiếu |
|---|---|---|
| `data_ingest/tasks.py:78-81` (hunk @@ -75) | `_HISTORY_PROVIDERS = ['VCI']` + 2 dòng comment ASCII lý do KBS disabled | ĐÚNG AC1; không đổi gì khác quanh delay/retry |
| `vninvest_core/settings.py:786-790` | comment "10 days (delta) ... via VCI" + thêm dòng deep-history note; `'days': 365 → 10` | ĐÚNG AC2; `deep-history-bootstrap-weekly` (851-856) KHÔNG có hunk nào — 1825 giữ nguyên |
| `data_ingest/tests/test_tasks.py` | thêm `test_history_provider_contract_vci_only`; :168 đổi sang `assertEqual(set(per_provider), {'VCI'})` + `assertEqual(result['providers'], ['VCI'])`; mock :366/:408 và assert run log :431 đổi `['VCI','KBS'] → ['VCI']` | ĐÚNG AC3, assert cứng đúng L-V04 |
| `vninvest_core/tests/test_price_migration_pause.py` | thêm `test_daily_backfill_days_contract` (days==10, job key, deep 1825) | ĐÚNG AC2 (xem R2 về scope) |

- Không có thay đổi nguồn nào ngoài 4 file trên; phần còn lại của diff là docs (plan, verdict B3, consensus B4, gates.md, CLAIMS.md).
- `service_ops/scheduler_catalog.py:85` và `service_ops/registry.py:216`: plan §4 ghi "tuỳ chọn comment stale" — KHÔNG làm; không phải yêu cầu bắt buộc.
- Commit tách đúng: `432abe644` chỉ 2 file test (+18/-5); `0f6aa3cae` chỉ 2 file source (+6/-6); `ce8a51921` chỉ gates.md.

## 2. Tự chạy lại trên VPS staging (độc lập)

VPS `root@14.225.255.47`, code extract `git archive origin/feat/ingest-reduce-1216` → `/tmp/wt-b8-subq-1216`, DB tạm `ingest_reduce_b8_subq` trên `vninvest-core-db`, container dùng-một-lần image `vninvest-core-api:cutover` (tag `:staging` không có trên VPS — tôi xác nhận danh sách image chỉ có `:cutover`), network `vninvest-staging_vninvest_network`.

Lệnh chính (password đọc từ `compose.staging.env`, không in):
`docker run --rm --network vninvest-staging_vninvest_network -v /tmp/wt-b8-subq-1216/packages/core/backend:/app -e CORE_DATABASE_URL="postgresql://vninvest:<redacted>@vninvest-core-db:5432/ingest_reduce_b8_subq" -e DJANGO_DEBUG=1 --entrypoint python vninvest-core-api:cutover manage.py test data_ingest.tests.test_tasks vninvest_core.tests.test_price_migration_pause vninvest_core.tests.test_reconcile_beat_1730 service_ops.tests.test_scheduler_catalog --noinput`

- **Full suite @ HEAD `ce8a51921`: exit 1** — `Ran 58 tests in 4.321s` / `FAILED (failures=4)`. 4 tên đúng như gates.md: `test_backfill_daily_prices_consumes_plan_items_with_detailed_counts`, `test_warm_intraday_universe_applies_intraday_page_size_from_plan_window`, `test_warm_intraday_universe_consumes_plan_items_and_persists_rows`, `test_warm_intraday_universe_defaults_to_global_symbol_registry_when_symbols_missing`. Signature của tôi: `AssertionError: 2 != 1`; `fetch_intraday_tape('ACB', page_size=120) call not found`; `0 != 1` + `unexpected keyword argument 'bypass_cache'`; `fetch_intraday_tape('ACB', page_size=50) call not found`.
- **Focused slice-contract (exit 0):** 5 test `-v 2` → `Ran 5 tests / OK`, gồm `test_history_provider_contract_vci_only`, `test_daily_backfill_days_contract`, `test_ingest_daily_prices_runs_backfill_inline`, `test_ingest_daily_prices_updates_service_run_log_when_provided`, `test_fetch_and_upsert_bucket_uses_adapter_ssot`.
- Dọn dẹp: đã DROP các DB tạm/test và xoá `/tmp/wt-b8-subq-*`, log, script; kiểm lại `pg_database` không còn bản ghi `ingest_reduce`.

## 3. Kiểm "4 failure còn lại là pre-existing" trên base `origin/dev`

Code base extract `git archive origin/dev` (verified trong base: `_HISTORY_PROVIDERS` còn `'KBS'` ở `tasks.py:78-80`; beat `days: 365` ở `settings.py:790`), DB tạm `ingest_reduce_b8_base`, cùng image/network.

- Chạy 4 test (cùng label với gates.md §Pre-existing check): **exit 1** — `Ran 4 tests in 0.830s` / `FAILED (failures=4)`, cả 4 FAIL với **cùng signature** như HEAD GREEN: `2 != 1`; `page_size=120 call not found`; `0 != 1` + `bypass_cache`; `page_size=50 call not found`.
- Kết luận: **không regression**; 4 failure là pre-existing trên `origin/dev`, khớp gates.md.
## 4. Kiểm RED tại `432abe644` (fail-before thật)

Extract `git archive 432abe644` (test commit, code chưa sửa), chạy 2 contract test: **exit 1** — `Ran 2 tests` / `FAILED (failures=2)`; `test_history_provider_contract_vci_only` → `AssertionError: Lists differ: ['VCI', 'KBS'] != ['VCI']`; `test_daily_backfill_days_contract` → `AssertionError: 365 != 10`. Khớp gates.md.

## 5. Bảng đối chiếu gates.md vs tôi đo

| Mục gates.md | gates.md nói | Tôi tự chạy | Khớp? |
|---|---|---|---|
| RED suite (432abe644, VPS) | exit 1, 58 tests, 6 failures (2 contract + 4 pre-existing) | Chạy riêng 2 contract test tại 432abe644: exit 1, 2/2 FAIL đúng message; 4 pre-existing tôi chứng minh trên base. Không chạy lại nguyên suite RED (tổng 58/6 là hệ quả trực tiếp: suite HEAD 58 test, code RED = HEAD trừ impl). Mức tin cậy cao, không suy diễn PASS. | KHỚP (2/6 trực tiếp + 4/4 trên base) |
| GREEN suite (0f6aa3cae, VPS) | exit 1, 58 tests, 4 failures | Tôi chạy HEAD ce8a51921 (chỉ khác gates.md): exit 1, 58 tests, 4 failures, cùng tên + signature | KHỚP |
| Base-dev cross-check (da6e7218c) | exit 1, 4 tests, 4 failures, cùng signature | Tôi chạy thật: exit 1, 4 tests, 4 failures, cùng signature | KHỚP |
| `check-multi-agent` | exit 0 | Tôi chạy: exit 0 | KHỚP |
| `check-experiment-env` | exit 0 | Tôi chạy: exit 0 | KHỚP |
| `normalize-eol` | exit 0, 0 file đổi | Tôi chạy: exit 0 | KHỚP (không đếm file, gate tự báo 0) |
| `tsc --noEmit` | CHUA CHAY DUOC — thiếu `typescript` trong worktree | Tôi kiểm `packages/web/node_modules/typescript/bin/tsc` → không tồn tại | KHỚP |
| `system-design --check` | exit 1, drift "doc noi 159, code do duoc 160" | Tôi chạy: exit 1, `dong 11 sinh: Tong migration 160 / dia: Tong migration 159` | KHỚP |
| `i18n-strict-selftest` | 1 FAIL | Tôi chạy `tools/opencode-global/verify-i18n-strict.mjs`: exit 1, `1 FAIL` | KHỚP |
| Waiver push `SKIP_PRE_PUSH_GATE=1` | coordinator-approved, push-only, không phải merge waiver, không `--no-verify` | Kill-switch có thật `scripts/pre-push-gate.mjs:12,30-39`; phạm vi ghi đúng push-only; 3 tiền đề failure đều tái hiện. Phê duyệt chat: KHÔNG kiểm chứng được từ artifact (R3) | MỘT PHẦN (R3) |
| AC4 ops | CHUA CHAY | Tôi không chạy (cần deploy + ops window) | ĐỒNG Ý (R1) |

## 6. Findings

- **F1 [Minor]** Scope note: `vninvest_core/tests/test_price_migration_pause.py` không có trong danh sách §4 SCOPE nhưng hợp lệ qua claim glob + AC2 optional (R2).
- **F2 [Info]** gates.md số liệu trung thực: RED/GREEN đều ghi exit 1 (không nhận PASS giả), AC4 ghi CHUA CHAY, image deviation `:cutover` được ghi rõ. L-V02/L-G02 đạt.
- **F3 [Info]** 4 failure pre-existing không thuộc scope slice; không được mở rộng sửa trong slice này (đúng LIMIT).
- **F4 [Info]** Comment stale ở `service_ops/scheduler_catalog.py:85` và `service_ops/registry.py:216` vẫn còn (plan cho phép tuỳ chọn bỏ qua).
- **F5 [Info]** Waiver push chỉ áp cho push; merge vẫn phải qua gate đầy đủ (gates.md :104 ghi rõ "not used for merge"). Không có dấu hiệu dùng waiver cho merge.

## 7. CHUA CHAY / không phải PASS

- AC4 ops (PT kwargs trong DB sau deploy, run bù days=14, đếm DailyPrice ≥1349/ngày 07-15/12, duration <10800s) — CHUA CHAY, cần ops window (R1).
- AC5 duration của job đêm/run bù/job sâu CN — CHUA CHAY đến khi job thật chạy (R1).
- Nguyên suite RED 58/6 không chạy lại nguyên khối; đã chứng minh 2/6 trực tiếp + 4/4 trên base.

## 8. Điểm đúng cần giữ

1. Impl đúng 2 thay đổi tối thiểu; deep weekly 1825 không bị chạm.
2. Test contract assert cứng (`{'VCI'}`, `providers == ['VCI']`, `days == 10`) thay vì `assertNotIn` — đúng L-V04.
3. Fail-before chứng minh được: RED 2 contract test đỏ trên code chưa sửa.
4. 4 failure còn lại đã được chứng minh pre-existing bằng chạy thật trên `origin/dev`.
5. gates.md trung thực: exit 1 ở RED/GREEN, AC4 CHUA CHAY, waiver ghi rõ thay vì che.