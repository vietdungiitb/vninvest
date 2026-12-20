# B8 verdict - CREDENTIAL-HARDENING-0122 (auditor 1: subq-oc)

- Ngay: 2026-12-20
- Doi tuong: code @ `fb56f7bdb` (HEAD), plan @ `d71b846c7`, B4 consensus @ `80770333b`, gates coder @ `gates.md`, B3 final cua toi @ `20b2be125`.
- Da doc: plan, `B4-consensus.md`, `gates.md`, `pepper-rotation-runbook.md`, B3 final, diff that `git diff origin/dev`. Khong doc verdict slot kia truoc khi chot.
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - coder: `opencode-go/iceman-contributor-free` (none-available; worker chinh muse-ember-oc chet quota)
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode-go/beam-contributor#max`
  - highest-variant: tat ca `#max`.
- Claim: `origin/vnsc-claims:CREDENTIAL-HARDENING-0122.json` in-progress; khong mutate claim trong phien nay (chi doc + chay kiem chung + verdict).

## Verdict B8

**PASS** - 0 blocker, 0 major. Ca 6 rang buoc B4 duoc kiem bang code + test tu chay; mutation deu bi bat; GETDEL cross-process tren Redis that da chay duoc (khong con CHUA CHAY vo thoi han). Ghi chu N1-N5 khong chan merge.

## So lieu tu chay (VPS staging 14.225.255.47)

Moi truong: image `vninvest-core-api:cutover`, code mount tu HEAD (`fb56f7bdb`) trong worktree, DB tam rieng `b8_subqoc_*`, Redis db 14 rieng, network `vninvest-staging_vninvest_network`, teardown DROP ... WITH (FORCE) + DEL key. Khong in pepper/token.

| # | Gate | Lenh | Ket qua |
|---|---|---|---|
| 1 | Targeted hardening | `bash /tmp/b8_run.sh hardening` | Found 25 test(s) / **Ran 25 tests in 0.700s / OK** / exit 0 |
| 2 | Regression AC8 | `bash /tmp/b8_run.sh regression` | **Ran 153 tests in 5.673s / OK** / exit 0 |
| 3 | Baseline doi chieu | image :cutover, khong mount src/tests, 8 module ton tai tren baseline | Found 109 / **Ran 109 tests in 2.404s / OK** / exit 0 (delta +44 = 25 hardening + 19 `tests.test_*` mount them; khop gates.md) |
| 4 | Mutation A: rehash ca khi current | `if verdict == 'previous':` -> `if verdict is not None:` | DualPepperTests 7 test / **FAILED (failures=1)** - `test_current_pepper_verifies` (last_used_at is not None) |
| 5 | Mutation B: vo fail-open | `except Exception` -> `except ZeroDivisionError` trong `_rehash_on_use` | **FAILED (errors=1)** - `test_rehash_failopen_on_update_error` (RuntimeError: db down) |
| 6 | Redis that cross-process GETDEL | 2 subprocess cung redeem 1 ticket qua Redis db14 | **RESULTS ['LOSE', 'WIN'] / RACE_OK exactly_one_winner** |
| 7 | Control cho #6 (L-V01) | mutation get + sleep(0.3) + delete thay GETDEL | **RESULTS ['WIN', 'WIN']** / AssertionError - test phat hien duoc non-atomic |
| 8 | Teardown | `redis-cli -n 14 DBSIZE`; `pg_database` grep b8_subqoc | **Redis db14 = 0 key; 0 DB b8_subqoc con lai** |

## 6 rang buoc B4 - ket qua

| # | Rang buoc B4 | Ket qua | Bang chung |
|---|---|---|---|
| 1 | verify current/previous/None; rehash chi previous; fail-open UPDATE + stamp last_used_at trong cung save; cached path khong rehash | **PASS** | `models.py:374-407`; `authentication.py:95-105`; test 7 DualPepper OK; mutation A/B deu DO |
| 2 | GETDEL `get_client`+`make_key`+`_serializer.loads`; fake bytes; concurrent 1 thang; fallback LocMem warn | **PASS** | `ws_ticket.py:77-96`; fake `RedisSerializer.dumps` (`test_ws_ticket_hardening.py:253-294`); 25 OK; Redis that #6 + control #7 |
| 3 | Telemetry du 5 diem chi success; key ngay ICT TTL 14d; denied khong tang; pepper legacy fail-open | **PASS** | 5 call site: `ws_ticket.py:156`, `signal_intelligence/views.py:859`, `service_ops/views/{signals_stream.py:175,overview_stream.py:164,dataops_stream.py:127}`; `ws_auth_metrics.py:39-60` (`timezone.localdate()`, TTL 14*86400, `_incr` fail-open); 25 OK |
| 4 | Dormant query chi trong runbook/evidence; runtime khong go pepper | **PASS** | grep `CORE_PAT_PEPPER_PREVIOUS` trong `src` = chi doc o `models.py:56-57`; khong co code xoa/go; query chi o `pepper-rotation-runbook.md:44` |
| 5 | Flag default true, helper dung; khong flip; khong sua compose | **PASS** | `settings.py:93-99`; `ws_ticket.py:24-33`; `git diff origin/dev` khong co compose/entrypoint; 5 test flag OK |
| 6 | Khong lo pepper/token; timestamp aware ICT (ZoneInfo/pytz) | **PASS** | Runbook/gates chi co `<old>/<new>` placeholder va `test-pepper-*`; log auth chi method/surface/credential_id/err type; test scrub OK; `ZoneInfo` + fallback ICT trong runbook |

## Findings / ghi chu (khong chan)

- **N1 - Teardown cua coder chua sach that.** Django dat ten test DB `test_` + NAME, nen DB that la `test_test_credhard0122_*`; tren VPS con `test_test_credhard0122_reg_red`, `test_test_credhard0122_green`, `test_test_credhard0122_reg_green` du gates.md:13 noi teardown WITH (FORCE). Toi da tu don cac DB tuong ung cua minh (`test_test_b8_subqoc_*` da DROP tay; con 0). De nghi coordinator don cac DB cu cua slice truoc khi dong.
- **N2 - 3 SOC SSE telemetry diem chua co test metric rieng.** AlertCenter SSE da test tang metric; signals/overview/dataops chi duoc regression auth chay qua, khong assert tang metric. Cung mau code, rui ro thap.
- **N3 - AC4 so do staging va AC9 rotation live van CHUA CHAY** theo dung khai bao B9; lenh da ro trong plan/runbook.
- **N4 - `_rehash_on_use` tang metric legacy va log TRUOC khi UPDATE.** Neu UPDATE loi (fail-open), metric van tang trong khi hash chua migrate; dormant gate dua `last_used_at` co the bi middleware stamp che. Day la residual da ghi o plan §13; khong phai vi pham B4 (fail-open la rang buoc), nhung B9 can doc log `pat_pepper_rehash_failed` truoc khi go PREVIOUS.
- **N5 - `record_ws_auth` ghi 1 dong INFO moi auth thanh cong.** Khong co secret; chi la luong log. Chap nhan duoc.

## Khong hoi quy

- 5 diem telemetry, bucket ngay ICT, TTL 14 ngay, nil khac 0, chi dem thanh cong.
- Dual-pepper dung 2 diem verify (`models.py:338-349`, `authentication.py:97-106`) + `_pat_peppers()` env-first khong None.
- GETDEL decode `_serializer.loads` + fallback LocMem warn 1 lan + `shortcut:` comment.
- Flag `WS_ALLOW_QUERY_TOKEN_COMPAT` default true, khong flip, khong sua compose.
- Ticket contract khong doi; AC8 du hai thu muc.

## CHUA DO / CHUA CHAY

- AC4: so do rolling 7 ngay tren staging (chua deploy telemetry) - B9.
- AC9: rotate pepper that / go PREVIOUS - B9.
- Baseline cho `tests.test_ws_ticket`, `test_ws_ticket_machine_scope`, `test_whale_ws_events`: 3 module nay khong ton tai trong image :cutover neu khong mount; baseline doi chieu CHUA CHAY (tren GREEN mount tu worktree da PASS trong 153).
- Khong chay toan bo test suite cua repo (chi AC8 + targeted + baseline subset).

## Phuong phap

- Doc source that: `ws_ticket.py`, `models.py`, `authentication.py`, `ws_auth_metrics.py`, 4 SSE view, `consumers.py`, `settings.py`, tests hardening, runbook, gates, B4.
- Tu chay tren VPS staging bang code mount tu HEAD; mutation tren ban copy /tmp (khong sua worktree); Redis that cross-process + control case; teardown va xac nhan.
- Khong doc verdict slot kia truoc khi chot; khong chay o worktree chinh.