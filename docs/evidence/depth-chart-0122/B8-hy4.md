# B8 RE-AUDIT VERDICT — DEPTH-CHART-0122 (S7)

- Auditor: `opencode/hy4-flash-free#high` — doc lap, chi doc + tu chay kiem chung; KHONG sua source cua slice.
- Ngay: 2026-12-19 (ICT). Slice/worktree: `DEPTH-CHART-0122` · `D:\Mujoco Projects\wt\depth-chart-0122` · branch `feat/depth-chart-0122`.
- HEAD slice: `315b6fc37dcb7e5988b5489860fb864c68385d34` (code commit; base `e4b23a932e77657862bc1d85d55825ceb8fa62a5` = `origin/dev`).
- Heartbeat dau phien: `npm run claim:heartbeat -- --slice DEPTH-CHART-0122` => RC 0.
- Da doc: `docs/PLAN_DEPTH_CHART_0122.md` @ `999ce507e`, `B4-consensus.md`, `gates.md` (coder), `B3-hy4-r2.md` (seat minh), `B3-beam-r2.md`. KHONG doc verdict B8 cua seat kia truoc khi chot file nay.

## Identity (khai theo brief)

| Vai tro | Model#variant |
|---|---|
| Coordinator | `opencode-go/muse-ember-1.1-free` |
| Planner | `opencode/subq-savant-1.4-free#max` |
| Coder | `opencode-go/subq-savant-1.4-free#max` |
| Auditor seat nay | `opencode/hy4-flash-free#high` |
| Auditor seat kia | `opencode-go/beam-contributor#max` |

## Verdict

**PASS (AGREE + reservation)** — 0 blocker + 0 major trong phan code.
Reservation: AC9 live post-deploy (R-A: schema/nhiep `top_price` that) **CHUA CHAY** (ngoai phien 2026-12-19; du kien thu Hai 2026-12-21 09:00 ICT) — da khai trong plan/ledger/gates, khong tinh blocker va khong duoc tuyen bo production correctness truoc do.

## 1. Phuong phap + nguon ma nguon (tu kiem, khong tin so coder)

- Branch `feat/depth-chart-0122` CHUA co tren origin (`git fetch origin feat/depth-chart-0122` -> `couldn't find remote ref`). Vay toi khong push; tai VPS tao worktree tam `/tmp/wt-b8-depth-0122` tu `origin/dev` (`e4b23a932`) roi copy 4 file slice tu local worktree bang `scp` (cung cach coder lam overlay).
- SHA256 local == remote cho ca 4 file (doi chieu thuc te, khong suy dien):
  - `depth_source.py` `15411ff85eb70e229a1712d628cfbbb8c4d06ec32fcf57e0597c8118e0f9089d`
  - `native_views.py` `fe3d1216debb47130d44e95dd851923a2cbf695792a44658be901c703c74ee6c`
  - `test_depth_chart_ws_0122.py` `f3d011bd74b52abe9a6e481c5d641bb7b4621c52aa67a97263ad52453262fae6`
  - `settings.py` `d339c1aff9e2c08f34d65dedd246137ab846de4963a5b7222f1fe0334fcd2b6f`
- Moi truong: VPS `14.225.255.47`, image `vninvest-core-api:cutover` ( VPS chi co tag nay; plan/gates ghi `:staging` — khong anh huong vi mount `/app` de code slice), network `vninvest-staging_vninvest_network`, DB tam `depth0122b8` + test DB `test_depth0122b8`, Redis `redis://core-redis:6379/3`.
- Khong set env `DEPTH_CHART_WS_ENABLED` (cac test dung `override_settings`); chi set `DEPTH_CHART_REDIS_INTEGRATION=1`, `REDIS_URL`, `DJANGO_DEBUG=1` dung §9.2. Log luu `/tmp/b8-*.log` tren VPS.

## 2. So lieu tu chay (doi chieu voi gates.md cua coder)

| Muc | Lenh tam tat (§9.2 / plan §8) | Ket qua tu chay |
|---|---|---|
| Full targeted + integration | 5 module, `DEPTH_CHART_REDIS_INTEGRATION=1`, `--keepdb` | `Ran 68 tests in 2.101s` · `OK` · EXIT 0 (`/tmp/b8-depth-green.log`) — khop `Ran 68 ... OK` cua coder |
| Integration rieng `-v 2` | `DepthChartRedisIntegrationTests.test_redis_integration_roundtrip` | `... ok` (dong `ok` sau UserWarning staticfiles) · `Ran 1 test in 0.143s` · `OK` · `SKIPPED_COUNT=0` · EXIT 0 (`/tmp/b8-integration.log`) |
| Baseline AC8 | `/tmp/wt-b8-depth-base` = `origin/dev` `e4b23a932`, 4 module legacy | `Ran 34 tests in 1.756s` · `OK` · EXIT 0 (`/tmp/b8-baseline.log`); `git cat-file -e e4b23a932:.../test_depth_chart_ws_0122.py` = 128 (module chua ton tai), `.../dnse_ws_stream.py` = 0 |
| manage.py check | slice code trong container | EXIT 0 · `System check identified no issues (0 silenced).` (`/tmp/b8-check.log`) |
| Post-restore sanity | 34 test module moi, khong set integration env | `Ran 34 tests ... OK (skipped=1)` — skipped dung ky vong (integration gate) |

Ket luan AC8: baseline 34/34 OK; code moi 68/68 OK (= 34 module moi + 34 legacy) => danh sach do moi = rong; khong co pre-existing do trong 4 module legacy. Pham vi so sanh: **chi 4 module legacy**, module moi khong collect o baseline (ly do da ghi ro), khong so ten test giua 2 revision.

## 3. Nam rang buoc B4 — kiem bang code + test

| # | Rang buoc | Bang chung tu kiem (file:line that) | Ket luan |
|---|---|---|---|
| 1 | `_QTY_KEYS` du 5 key | `packages/core/backend/src/market_serving/depth_source.py:38` = `('qtty','quantity','q','volume','matchQtty')`; test `test_volume_fallback_when_qtty_quantity_q_absent` `:224`, `test_matchqtty_fallback_when_others_absent` `:228` — ca 2 xanh trong 68-run | DONG |
| 2 | Lenh baseline khong collect module chua ton tai o `e4b23a932` | `git cat-file -e e4b23a932:.../test_depth_chart_ws_0122.py` = 128; baseline chay 4 module legacy (34 OK), full command chay sau khi co code (68 OK); ghi ro ly do loai module | DONG |
| 3 | 2 test partial trung ten da tach | `test_partial_side_served_non_literal` `:248` (1 phia non-literal) va `test_partial_side_served_invalid_levels` `:257` (1 phia toan cap hong) — 2 test rieng, deu xanh | DONG |
| 4 | Test timestamp tuong lai trong dung sai clamp | `test_near_future_timestamp_clamped_available` `:178` `updated_at=now+5s` => `realtime`, timestamp giu nguyen; `test_far_future_timestamp_unavailable` `:167` `+65s` => unavailable; code clamps bang dieu kien `age > stale_seconds or -age > stale_seconds` `depth_source.py:187` | DONG |
| 5 | Khong tuyen bo production correctness truoc AC9 | grep toan worktree: moi lan nhac den `production correctness` deu la **cam** (`PLAN...:163,351`; `gates.md:138`; `B4-consensus.md:17`; `CODE_CHANGE_AUDIT_LEDGER.md:6`). Khong co cau khang dinh nao trong code/evidence cua slice; AC9 ghi CHUA CHAY | DONG |

## 4. Mutation test (>= 2, that tren VPS, restore sau moi lan)

Copy goc luu `/tmp/b8-orig/`; so sanh `cmp -s` truoc/sau.

| Mutation | Thay doi | Test directed | Ket qua | Restore |
|---|---|---|---|---|
| A — bo `size` khoi level | `sed -i "s/, 'size': volume//"` trong `_map_level` (`depth_source.py:130`) | `test_level_carries_size_equal_volume` | EXIT 1 · `FAILED (failures=1)` · `AssertionError: Items in the second set but not the first:` | `cmp=yes` |
| B1 — (khong hieu luc, ghi trung thuc) doi fallback cua `getattr` `60 -> 5` trong `depth_source.py:185` | mutation applied nhung test van OK vi setting `DEPTH_CHART_STALE_SECONDS` ton tai trong `settings.py` nen fallback khong bao gio dung | `test_age_59s_available` | EXIT 0 · `OK` — **khong tinh mutation thanh cong** | `cmp=yes` |
| B1b — doi that threshold trong `settings.py:500` `'60' -> '5'` | `sed -i "s/DEPTH_CHART_STALE_SECONDS', '60'/...'5'/"` | `test_age_59s_available` | EXIT 1 · `FAILED (failures=1)` · `AssertionError: 'unavailable' != 'realtime'` | `cmp=yes` |
| B2 — bo qua validate qty duong | `sed -i "s/if not math.isfinite(num) or num <= 0:/if not math.isfinite(num):/"` trong `_number` (`:108`) | `test_qtty_negative_skips_level` | EXIT 1 · `FAILED (failures=1)` · `AssertionError: Lists differ: [{'price': 100000.0, 'volume': -100, 'size': -100}] != []` | `cmp=yes` |

Mutation co hieu luc: **A, B1b, B2 (3 ca)** — vượt yêu cầu >= 2. Sau lan cuoi: hash `depth_source.py` va `settings.py` khop ban goc (`cmp=yes` / FINAL_HASH_MATCH=yes) va chay lai 34 test module moi => OK (skipped=1, dung gate env). Log `/tmp/b8-mut*.log`, `/tmp/b8-postrestore.log`.

## 5. Wiring that + decode + taxonomy (doc code, khong suy dien)

- Duong goi: `native_views.py:975-983` — `require_pat_scopes_or_human_session(request,'market:read')` -> `symbol.upper()` -> `if getattr(django_settings,'DEPTH_CHART_WS_ENABLED',False):` -> `from market_serving.depth_source import get_depth_snapshot` -> `Response({'symbol': symbol, **get_depth_snapshot(symbol)})`. Diff `e4b23a932..HEAD` cho file nay = **+5 dong**, khong xoa/doi dong cu; flag off giu nguyen payload 7 khoa `:984-992`. Da chung bang `test_flag_off_legacy_payload_parity` `:337` va `test_flag_off_does_not_read_redis` `:355` (fake.hgetall_calls == []).
- Decode: `depth_source.py:84-97` `json.loads` -> `ast.literal_eval` (Python repr S3) -> raw string; `literal_eval` chi nhan literal, khong thuc thi code. Probe thuc trong container: repr `[{'price': 100000, 'qtty': 500}]` -> parse dung; chuoi `__import__('pathlib').Path('/tmp/B8_PWNED').touch()` -> `ValueError`, khong tao file (`NO_PWNED_FILE`).
- Fail-closed taxonomy 4 loai, tat ca HTTP 200 qua view: `orderbook_redis_unavailable` `:176` · `orderbook_not_available` `:178` (khong key) va `:207` (empty-book) · `orderbook_invalid_payload` `:183` (thieu updated_at), `:197` (khong side), `:208` (0 level hop le) · `orderbook_stale` `:189` (qua nguong/tuong lai xa). Khong fallback REST, khong mock, khong sinh so 0 (`_number` `:100-110`, `_map_level` `:113-130`).

## 6. Teardown confirm (chay xong, khong de tai san treo)

- `DROP DATABASE IF EXISTS <db> WITH (FORCE)` cho ca 4 DB: `test_depth0122b8`, `depth0122b8`, `test_depth0122b8base`, `depth0122b8base` — moi lenh tra `DROP DATABASE`.
- Redis db3: `DEL vninvest:depth:ZZTEST` = 0 (da tu xoa trong `finally` cua integration test), `EXISTS` = 0.
- `git worktree remove --force /tmp/wt-b8-depth-0122` + `/tmp/wt-b8-depth-base`, `git worktree prune`; `git worktree list` con dung 3 dong co san truoc phien (`/opt/vninvest`, `/tmp/wt-circuit-v2-0120`, `/tmp/wt-pb0120-b8fix`) — khong cham slice khac.
- Xoa `/tmp/b8-orig` + `/tmp/b8-*.log`. Khong push branch, khong sua source/worktree local, khong commit file ngoai verdict nay.

## 7. Ket luan + gioi han

- **0 blocker + 0 major** trong phan code tai HEAD `315b6fc37`. Moi AC1–AC8 co test xanh duoc tu chay lai; 3 mutation co hieu luc lam test directed do va da restore; 5 rang buoc B4 deu dong; khong co tuyen bo production correctness.
- **CHUA CHAY (da khai, khong tinh blocker):** AC9 live post-deploy (R-A) — ngoai phien 2026-12-19; lenh tai hien `docker exec vninvest-core-redis redis-cli -n 3 HGETALL vninvest:depth:VNM` + `curl -s -H "Authorization: Bearer <PAT market:read>" https://docker.edusuccess.vn/core/v1/realtime/depth-chart/VNM/`; triage theo plan §AC9 (i)-(iv). Khong khang dinh production correctness truoc AC9.
- `ruff`: CHUA CHAY (repo khong co ruff config) — ke thua coder `gates.md:24`, khong phai loi code.
- Khong doc verdict B8 cua slot `opencode-go/beam-contributor#max` truoc khi chot file nay; khong y kien thay cho seat kia.
- Cap nhat luc chot: HEAD branch tien toi `cc28350fddea7bb45a0bc83ae48287edba0fb74b` (chi them file `B8-beam.md` cua seat kia; `git diff --stat 315b6fc37..HEAD` = 1 file, KHONG co source change). Khong doc noi dung verdict seat kia.
