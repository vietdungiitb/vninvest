# S9-QUEUE-ALLOWLIST-REROUTE-1222 — Gates (worker B6, 2026-12-23)

- Slice: `S9-QUEUE-ALLOWLIST-REROUTE-1222` · Branch `feat/s9-queue-allowlist-reroute-1222` · Worktree `D:\Mujoco Projects\wt\s9-queue-allowlist-reroute-1222`
- Coordinator `opencode-go/muse-ember-1.1-free` · Planner `opencode-go/subq-savant-1.4-free#max` · Worker `opencode/muse-ember-1.1-free#max` · B3 auditors `opencode/subq-savant-1.4-free#max` + `opencode-go/beam-contributor#max`
- Spec: `docs/PLAN_S9_QUEUE_ALLOWLIST_REROUTE_1222.md` @9f78241ed §3-§6; DEC-01 `HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md` §3 (checkout chinh)
- Baseline code: `89bd632cf` (packages/ khong doi tu 89bd632cf den HEAD claim 685feb868 — `git diff 89bd632cf HEAD -- packages/` rong)

## Moi truong VPS (dung cho moi lan chay duoi day)

- SSH `-o BatchMode=yes -i $HOME/.ssh/id_ed25519 root@14.225.255.47`; image `vninvest-core-api:cutover` (e4e135d819bb); network `vninvest-staging_vninvest_network`; DB tam rieng theo tung lan (`s9rr1222_base/red/green/ac5/mut/chk`), Redis db15 (trong truoc khi chay), mount src len `/app/src`, `--entrypoint python .../manage.py test --noinput -v 1`. Teardown moi lan: `DROP DATABASE IF EXISTS ... WITH (FORCE)` (ca `test_<db>`) + `FLUSHDB` db15 + xoa `/tmp/s9rr1222_*`; kiem cuoi: 0 DB `s9rr*`, Redis db15 = 0 key. Khong local Docker, khong sua compose, khong push/merge/deploy.

## Baseline AC5 tai 89bd632cf (do TRUOC khi sua code)

Lenh: 4 module plan §7 (`test_queue_classification`, `service_ops.tests.test_queue_observability`, `test_reconcile_beat_1730`, `test_price_migration_pause`) tren src archive tu HEAD claim (= code 89bd632cf).
Ket qua: `Ran 46 tests in 25.359s` / **OK** / **REMOTE-RC:0**. (Log `BEAT_DEFER_ERROR_LOG_COUNT=1` xuat hien o ca baseline lan GREEN — nhieu log beat defer da biet tu S9, test van pass.)

## RED (baseline code + chi overlay test moi, VPS)

Lenh: cung src baseline, chi thay `test_queue_classification.py` moi.
Ket qua: `Ran 20 tests in 24.773s` / **FAILED (failures=4, errors=2)** / **REMOTE-RC:1**.
Fail dung cac diem chua lam: allowlist `49 != 24`; router tra Queue `celery` thay vi `backfill_bulk` (task dau tien); beat `rebase-cafef-nightly-1900` van `enrichment_offhours`; `ImportError: LEGACY_SCHEDULER_QUEUE_OVERRIDES`; `KeyError: 'analytics_heavy_lane'`; periodic `detect_and_store_global_whale_alerts` van o `market_serving_analytics`.
Ghi nhan do that khi RED: celery router tra Queue object theo `task_default_queue='celery'` cho task khong route (khong phai `None` nhu danh gia o plan AC2) — test control da sua theo semantics do that (`route_queue(fake) == 'celery'` + `match_task_route/resolve_task_queue(fake) is None`).

## GREEN (full src da sua, VPS)

| Cong | Lenh (module) | Ket qua | Exit |
|---|---|---|---|
| Targeted classification | `vninvest_core.tests.test_queue_classification` | Ran 20 in 25.059s / OK | 0 |
| AC5 regression (4 module plan §7) | classification + observability + reconcile_beat_1730 + price_migration_pause | Ran 52 in 26.112s / OK (46 baseline + 6 test DEC-01 moi) | 0 |
| `manage.py check` | `check` (DB tam rieng) | System check identified no issues (0 silenced) | 0 |
| `normalize-eol` | `node scripts/normalize-eol.mjs` (sau `--fix` luc dau) | OK (5 file thay doi khop dang blob goc) | 0 |
| `py_compile` 4 file sua | local | OK | 0 |

## Mutation (planted-bug, ban copy tren VPS — khong sua worktree)

Xoa dong route `data_ingest.tasks.ingest_daily_prices` khoi ban copy GREEN → 2 test do dung dich: inventory bao `UNCLASSIFIED tasks: ['data_ingest.tasks.ingest_daily_prices']`, router test `'celery' != 'enrichment_eod'`; `Ran 2 tests` / **FAILED (failures=2)** / exit 1. Check bat duoc bug "xoa khoi allowlist ma khong them route" (plan §9 planted-bug (i)).

## AC map (RED → GREEN)

- **AC1 Allowlist 24 + 0 UNCLASSIFIED: PASS.** `len(DEFAULT_QUEUE_ALLOWLIST)==24` va dung tap 24 task §3.1 (`test_dec01_allowlist_exactly_24_kept`, test:294); inventory `test_inventory_has_minimum_tasks_and_no_unclassified` xanh voi allowlist moi; JSON `total:24, status:OWNER_APPROVED` + decision DEC-01 (`allowlist-default-celery.json:3-6`).
- **AC2 25 task resolve dung queue dich qua router that: PASS.** `test_dec01_rerouted_tasks_resolve_via_real_router` (test:305): 25/25 (backfill_bulk 3 / enrichment_eod 1 / enrichment_offhours 11 / manual_on_demand 6 / analytics_heavy 4) qua `celery_app.amqp.router.route` + `match_task_route` + `resolve_task_queue`; control task gia theo semantics do that o muc RED.
- **AC3 Beat 11 IN_BEAT options.queue khop route: PASS.** `test_dec01_beat_entries_queue_matches_route` (test:330): 11/11 entry — `settings.CELERY_BEAT_SCHEDULE[beat_key].options.queue == build_scheduler_queue_map()[map_key] == queue dich == match_task_route(task)`, map_key theo bang triple §5.1 (whale/order-flow dung task name lam key, `daily-db-backup-2am` qua map thay literal `celery` o `settings.py:752`). #10 khong co beat entry (chi `_daily` :708-712) — dung plan §4/AC3.
- **AC4 Rollback flag: PASS.** `test_dec01_rollback_flag_restores_legacy_task_and_beat_queues` (test:349): flag false → 25 task ve `celery` (`LEGACY_ROUTE_OVERRIDES` + `resolve_queue`/`build_task_routes`), 5 beat doi queue ve queue cu theo triple, 6 beat khong doi giu nguyen.
- **AC5 Regression: PASS doi chieu baseline.** Baseline 46 OK/exit 0 → GREEN 52 OK/exit 0 (chenh +6 test moi, 0 do moi).
- **AC6 Post-deploy consumer/LLEN: CHUA CHAY (deferred B9/coordinator).** Can deploy + verify `CELERY_QUEUES` trong container du 5 queue dich + `LLEN` sau 1 chu ky beat + `celery` chi con task nhe; compose ghcr/core thieu `backfill_bulk` la viec B9 (worker khong sua compose).

## 6 rang buoc B4 — dong bang file:line

1. **Periodic name khong trung giua cac domain:** them assert that `test_no_duplicate_periodic_names_across_domains` (test:375) — moi periodic name xuat hien dung 1 lan trong toan `QUEUE_DOMAIN_MATRIX`.
2. **`LEGACY_SCHEDULER_QUEUE_OVERRIDES` + flag-aware map:** dict 5 entry o `queue_policy.py:366-372`; `build_scheduler_queue_map()` ap dict khi flag false (`queue_policy.py:407-416`); test parity ca task route lan beat o test:349 (5 doi ve cu, 6 khong doi giu nguyen).
3. **Domain moi `analytics_heavy_lane`:** dinh nghia `queue_policy.py:165-180` (queue `analytics_heavy`, 4 task, periodic `detect-market-anomaly-alerts-5m` + 2 periodic chuyen tu `market_serving_analytics`); test:390 khoa tap route + giao periodic rong voi `market_serving_analytics`; test:375 khoa `detect_and_store_global_whale_alerts`/`detect_order_flow` chi o `analytics_heavy_lane`.
4. **Baseline AC5 tai 89bd632cf truoc khi sua:** do tren VPS muc "Baseline AC5" o tren (46 tests OK, exit 0), truoc moi thay doi code production.
5. **Allowlist 49 → 24:** xoa dung 25 task khoi `queue_allowlist.py` (con 24, header DEC-01 :3-6); JSON `total:24` + `status:OWNER_APPROVED` + tham chieu DEC-01 (`allowlist-default-celery.json:3-6`, groups con 8 nhom: advertising 2/advisory 2/commercial 1/data_ingest 3/identity 6/service_ops 2/support 1/user_workspace 7); inventory 0 UNCLASSIFIED o AC5/GREEN.
6. **Beat settings 11 IN_BEAT (so that da hieu chinh, khong phai 12):** `options.queue` qua `SCHEDULER_QUEUE_MAP.get(<map_key theo triple>, <queue dich>)` — cac entry doi default: `settings.py:884` (rebase→backfill_bulk), `:954` (ingest→enrichment_eod), `:963` (anomaly→analytics_heavy), `:1025` (broker-sync→enrichment_offhours), `:752` (daily-backup literal celery→map enrichment_offhours); 6 entry khong doi giu key/default hien huu. Khoa bang test:330.

## CHUA CHAY / con treo

- **AC6 (B9):** consumer that trong container + LLEN sau deploy — CHUA CHAY, coordinator lam o B9 (kem viec compose ghcr/core them `backfill_bulk` neu thieu).
- **Rollback DB `PeriodicTask.queue` sau khi flip flag:** co co che (`repair_beat_schedule`/reconcile 300s, plan §6) nhung chua chay that tren staging — thuoc B9/ops khi can rollback.
- **Full BE suite:** khong chay (ngoai danh sach AC5 cua plan); chi chay 4 module regression + classification targeted.
- Worker khong push/merge/deploy; khong sua `docker-compose*.yml`.
