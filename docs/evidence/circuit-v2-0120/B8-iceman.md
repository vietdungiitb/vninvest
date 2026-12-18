# B8 Verdict ? CIRCUIT-V2-0120 (iceman-oc, seat 2)

- Date: 2026-12-18
- Auditor: `opencode/iceman-free` (highest-variant: none-available; probe OK this session per `FREE_POOL_PROBE_2026-12-18.md`)
- Other auditor (not read before ch?t): `opencode/subq-savant-1.4-free#max`
- Coordinator: `opencode-go/muse-ember-1.1-free` | Planner: `opencode-go/beam-contributor#max` | Coder: `opencode-go/subq-savant-1.4-free#max`
- Worktree: `D:\Mujoco Projects\wt\circuit-v2-0120` | Branch: `feat/circuit-v2-0120` | HEAD audited: `291110b84` (code `5e6a1db61`)
- Scope read: `B4-consensus.md`, `gates.md`, `B3-iceman-final.md`, `B3-subq-final.md`, plan `docs/PLAN_CIRCUIT_V2_0120.md` @ `9089cc178`, diff `5e6a1db61`, source `vnbroker_provider_health.py`, `vnbroker_adapter.py`, `data_ingest/tasks.py`, `tests/test_circuit_v2.py`.

## Verdict: **AGREE + reservation** (0 blocker, 0 major)

Kh?ng th?y blocker/major m?i. C? 1 reservation v?n h?nh (bounded, kh?ng k?t v?nh vi?n) c?n ghi cho follow-up.

## 1) Ki?m 12 fix coder (gates.md) b?ng diff + code th?t

| # | Claim gates.md | K?t qu? | B?ng ch?ng |
|---|---|---|---|
| P1 | Task gate n?m trong docstring / sai v? tr? | ??NG ?? S?A | `data_ingest/tasks.py:2750-2765` system gate (acquire tr??c adapter, finally release); `:2904-2919` user gate. Kh?ng record trong task (adapter owns). |
| P2 | Domain seed ghi counters DB v?o state key (nh?n b?n) | ??NG ?? S?A | Lua get_or_init domain seed ??t `total/failed/rate_limited = '0'` (`vnbroker_provider_health.py:381-385`); `_seed_args` comment M1 `:782-794`. DB counters ch? d?ng cho aggregate no-domain-keys branch (`:440`). |
| P3 | Aggregate seed t? DB l?m m?t increment ch?a flush | ??NG ?? S?A | Lua rebuild agg t? domain counters khi agg miss v? c? domain keys (`:394-443`); Python `_collect_flush_payload` fallback `_rebuild_aggregate` (`:924-965`, `:968-1044`); python record path ch? scan khi agg key missing (`:1286-1287`). |
| P4 | Lua rebuild `tonumber('') > nil` -> Lua error | ??NG ?? S?A | Timestamps kh?i t?o `'0'` (`:401`) v? so s?nh c? guard `tonumber(...)`/numeric compare (`:412-417`, `:811-816`). |
| P5 | acquire_probe kh?ng idempotent c?ng context | ??NG ?? S?A | Lua idempotent owner path `:657-661` (`already_owner`); python gi? token hi?n t?i `:1103-1107`. |
| P6 | Skip path sau acquire kh?ng release probe | ??NG (ph?n l?n) | Task c? finally release (`tasks.py:2785-2787`, `:2929-2931`). Adapter c? finally/release ? realtime intraday (`vnbroker_adapter.py:388-390`), realtime_price finally `:769-770`, price_board budget-denied/exception release `:868,894`, daily budget-denied/exception release `:1034,1099`, tape finally `:1631-1633`, company finally `:1754-1756`, financials finally `:1860-1862`. Xem reservation R1. |
| P7 | Tape empty kh?ng record; exception nu?t kh?ng record; mojibake | ??NG ?? S?A | empty raw/df record empty (`adapter.py:1500-1515`), end-state success/empty record (`:1593-1598`), rate-limit/failure record (`:1607-1619`), docstring/log s?ch. |
| P8 | Backfill/price_board/company/financials thi?u probe_owned/domain/error_class | ??NG ?? S?A | T?t c? entrypoint d?ng `acquire_probe` + `is_probe_owner()` + record c? domain+probe_owned+error_class: realtime `:332-390`, realtime_price `:724-770`, price_board `:850-939`, daily `:1025-1109`, tape `:1469-1633`, company `:1641-1756`, financials `:1765-1862`. Task gates `tasks.py:2750-2765,2904-2919`. |
| P9 | record_provider_outcome legacy empty no-op g?y l?ch h?nh vi | ??NG ?? S?A (theo c? ch?) | `record_provider_outcome` legacy empty pass-through (`health.py:1240-1243`); adapter helper `_record_empty` gi? parity: v2 records empty, legacy ch? g?i failure khi `legacy_error` ???c truy?n (`adapter.py:42-52`). probe_provider legacy empty v?n g?i `record_provider_failure` tr?c ti?p (`health.py:1846-1847`). |
| P10 | Test y?u | KH?NG T? CH?NG MINH TO?N B? | Ch? spot-check + ch?y th?t 44/44 v? mutation ??. Kh?ng audit h?t ch?t l??ng t?ng assertion so v?i plan. |
| P11 | Test b? n?i l?ng v? ngh?a | KH?NG TH?Y D?U HI?U T? SPOT-CHECK | C?c test ??c qua c? assertion c? th? (state/count/domain). Kh?ng ch?ng minh ph? h?t. |
| P12 | File r?c `_tmp_*` | ??NG | `git show --name-only 5e6a1db61` kh?ng c? `_tmp_*`; worktree kh?ng c? file r?c ngo?i SCOPE. |

## 2) S? li?u t? ch?y (VPS staging, DB t?m ri?ng)

M?i tr??ng: `root@14.225.255.47`, image `vninvest-core-api:cutover` (sha256:2664cab796ab1...), network `vninvest-staging_vninvest_network`, DB t?m `circuit_v2_0120_iceman` + Django test DB `test_circuit_v2_0120_iceman`, Redis `vninvest-core-redis:6379/15`, worktree copy `/tmp/wt-cv20120-iceman` (?? x?a).

| Run | L?nh/?i?u ki?n | K?t qu? |
|---|---|---|
| Targeted v2 | `manage.py test market_data.tests.test_circuit_v2 -v 2` v?i `PROVIDER_CIRCUIT_V2_ENABLED=true` | **PASS** ? `Ran 44 tests in 1.419s`, `OK`, exit 0 |
| Mutation aggregate rebuild | B? `_rebuild_aggregate` tr? `{}` + v? hi?u Lua rebuild (`if false`), ch?y `CircuitV2StateMachineTests.test_aggregate_rebuild_from_domains_when_missing` v?i v2 enabled | **?? ??NG K? V?NG** ? `FAILED (failures=1)`, `AssertionError: 1 != 13` (`test_circuit_v2.py:324`) |
| Regression legacy (kill-switch OFF default) | `manage.py test market_data.tests.test_vnbroker_provider_health` (kh?ng set env v2) | **PASS** ? `Ran 1 test in 0.016s`, `OK`, exit 0 |

Mutation ch?ng minh: khi m?t aggregate rebuild, delta domain b? m?t (ch? c?n 1 thay v? 13) => test b?t ???c.

## 3) R?i ro v?n h?nh (B3 final)

- **HALF_OPEN k?t v?nh vi?n ? entrypoint?** Kh?ng th?y k?t v?nh vi?n ? c?c entrypoint ?? wiring. `is_circuit_open` l? read-only v? tr? True cho `half_open` (`health.py:1145-1172`) nh?ng kh?ng c?n call site ? adapter/tasks; c?c entrypoint d?ng `acquire_probe` (`adapter.py:332,724,850,1025,1470,1644,1768`; `tasks.py:2755,2909`) l? owner path chuy?n OPEN->HALF_OPEN / reacquire khi probe key m?t (`health.py:667-689`). Skip budget/disabled/creds kh?ng record outcome nh?ng c? release probe (?a s?) n?n probe key kh?ng b? gi?; owner HALF_OPEN path kh?ng b? ch?n b?i is_circuit_open.
- **Aggregate m?t delta khi key miss?** ?? v? ? c? Lua v? Python rebuild. Lua rebuild t? domain counters khi `agg_key` miss v? c? domain keys (`health.py:398-443`), sau ?? m?i bump outcome hi?n t?i (`:501-517,579-585`) => kh?ng double-count, kh?ng m?t delta ?? n?m trong domain counters. Python `_rebuild_aggregate` t??ng t? (`:968-1044`). Mutation ?? x?c nh?n.
- **Exactly-once khi adapter+tasks c?ng ghi?** Task ch? acquire/release, kh?ng record outcome (`tasks.py:2750-2787,2904-2931`); adapter record outcome. Nested acquire idempotent c?ng context (`health.py:657-661,1103-1107`) n?n adapter kh?ng l?y owner m?i sai. Record l? m?t l?n Lua `HINCRBY` per call (`:468-471,503,516,581-585`) v? task kh?ng g?i record. Kh?ng th?y double-record path.
- **DB mirror flush race?** `_db_flush` d?ng `transaction.atomic()` + `select_for_update()` + `update_fields` v? counters monotonic `max()` (`health.py:847-921`). `collect_flush_payload` ??c Redis ngo?i lock nh?ng ghi DB theo max/high-water; ch?p nh?n ???c theo M3/plan. Kh?ng th?y lost-update counter.
- **Redis down fallback kh?ng v? legacy?** C? fallback ? `acquire_probe` (`:1110-1116`), `is_circuit_open` (`:1173-1178`), `record_provider_outcome` (`:1322-1334`) ??u log `CIRCUIT_REDIS_FALLBACK` v? ?i legacy path.
- **Kill-switch OFF v? legacy th?t?** X?c nh?n b?ng ch?y `market_data.tests.test_vnbroker_provider_health` ? TESTING default (kh?ng set env v2) tr?n VPS: 1/1 OK. Code path: `circuit_v2_enabled()` default false d??i TESTING tr? khi env true (`health.py:142-150`).

## 4) Regression parity (??c l?p)

- ?? t? ch?y: `test_vnbroker_provider_health` = 1/1 PASS (legacy default). ??y l? file li?n quan tr?c ti?p kill-switch/legacy.
- Kh?ng t? rerun full 179/235-test matrix c?a coder (chi ph?/time). Coder gates.md c? baseline/feat log ??i chi?u tr?n VPS v? n?u 6 failure baseline y h?t + 2 failure pre-existing c?ng fail tr?n HEAD. T?i **kh?ng** t?i x?c minh 2 failure pre-existing tr?n HEAD trong phi?n n?y.
- K?t lu?n parity: **CH?A CH?Y FULL MATRIX**; ki?m ch?ng ??c l?p ch? ? m?c subset nh? + kh?ng th?y d?u hi?u regression trong code diff ngo?i wiring ?? audit.

## 5) Diff ngo?i SCOPE / secret / dead-code / r?c

- `git show --name-only 5e6a1db61`: 11 file, ??ng SCOPE (health + adapter + tasks + 8 test files li?n quan + test_circuit_v2 m?i). Kh?ng c? `_tmp_*`, kh?ng c? secret, kh?ng c? file ngo?i scope.
- `git status --short --branch` s?ch tr??c khi t?o evidence.

## Reservation (kh?ng ph?i blocker/major)

**R1 (bounded): missing explicit `release_probe()` finally ? m?t s? entrypoint khi Redis-fallback trong `record_provider_outcome`.** `record_provider_outcome` khi Redis l?i fallback legacy nh?ng kh?ng clear probe key/contextvar (`health.py:1322-1334`). C?c entrypoint c? finally/release ??y ??: realtime intraday, realtime_price, tape, company, financials, tasks. C?c path thi?u finally release (d?a v?o record ?? clear): `fetch_daily_history` (success/empty return/continue kh?ng c? finally, ch? release ? budget-denied/exception), `fetch_price_board_snapshots_batch` (success/empty kh?ng finally), `probe_provider` (kh?ng c? finally; ch? record). ?nh h??ng ch? khi Redis l?i ??ng l?c record: probe key c? th? c?n t?i TTL 180s => HALF_OPEN c? th? b? probe_busy t?i ?a 180s (bounded, kh?ng v?nh vi?n), kh?ng ?nh h??ng mode Redis b?nh th??ng. ?? xu?t follow-up nh?: th?m `try/finally release_probe` per-iteration/provider trong daily/price_board v? finally trong probe_provider.

## Teardown

- VPS: DB `circuit_v2_0120_iceman` v? `test_circuit_v2_0120_iceman` ?? DROP WITH (FORCE); verify `DB_LEFT=none`.
- VPS: `/tmp/wt-cv20120-iceman`, `/tmp/cv2-iceman.tar.gz`, `/tmp/cv2-iceman-run.sh`, `/tmp/cv2-iceman-run2.sh`, `/tmp/cv2-mutate.py` ?? x?a.
- Kh?ng ?? container ch?y n?n (`docker run --rm`).

## Commands / reproducibility

- Targeted v2: `docker run --rm --network vninvest-staging_vninvest_network -v /tmp/wt-cv20120-iceman/packages/core/backend:/app -e CORE_DATABASE_URL=postgresql://vninvest:<pw>@vninvest-core-db:5432/circuit_v2_0120_iceman -e REDIS_URL=redis://vninvest-core-redis:6379/15 -e PROVIDER_CIRCUIT_V2_ENABLED=true -e DJANGO_DEBUG=1 -e DJANGO_ALLOWED_HOSTS=localhost --entrypoint python vninvest-core-api:cutover manage.py test market_data.tests.test_circuit_v2 -v 2`
- Mutation: disable Lua rebuild branch (`if false`) + make `_rebuild_aggregate` return `{}` then run `market_data.tests.test_circuit_v2.CircuitV2StateMachineTests.test_aggregate_rebuild_from_domains_when_missing`.
- Legacy regression: same container, no v2 env, `manage.py test market_data.tests.test_vnbroker_provider_health`.
