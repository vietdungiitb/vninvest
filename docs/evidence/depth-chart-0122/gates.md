# Gates evidence - DEPTH-CHART-0122 (S7)

- **Slice/Branch**: `DEPTH-CHART-0122` (S7) / `feat/depth-chart-0122` · Worktree `D:\Mujoco Projects\wt\depth-chart-0122` · HEAD dau phien `f18745457`.
- **Ngay**: 2026-12-19 (ICT). Plan object: `docs/PLAN_DEPTH_CHART_0122.md` @ `999ce507e`; B4 consensus: `B4-consensus.md`.
- **Identity**: coordinator `opencode-go/muse-ember-1.1-free` · planner `opencode/subq-savant-1.4-free#max` · coder `opencode-go/subq-savant-1.4-free#max` · B3 r2 auditors `opencode/hy4-flash-free#high` + `opencode-go/beam-contributor#max` (AGREE + reservation, 0 blocker/0 major).
- **Baseline regression**: `e4b23a932` (= `origin/dev` luc dau phien). Khong dung `c6010a51b` (thieu module S3).
- **Moi truong test (Rule 17, VPS staging `14.225.255.47`)**: image `vninvest-core-api:cutover` (tren VPS chi co tag nay; plan ghi `:staging`), network `vninvest-staging_vninvest_network`, DB tam `depth0122` tren `vninvest-core-db`, Redis `redis://core-redis:6379/3`.
- **Code worktree tren VPS**: `/tmp/wt-depth-chart-0122` (worktree tam tu `e4b23a932`, overlay file cua slice); baseline sach: `/tmp/wt-depth-chart-0122-base`.

## 1. Bang cong

| # | Cong | Lenh (tom tat, day du o cac muc duoi) | Exit | Ket qua |
|---|---|---|---|---|
| G1 | RED stage 1 - baseline + test moi | `manage.py test market_serving.tests.test_depth_chart_ws_0122` tren baseline | **1** | `Ran 1 test` · `FAILED (errors=1)` · `ImportError: cannot import name 'depth_source'` |
| G2 | RED stage 2 - co `depth_source`, view chua wire | nhu G1 | **1** | `Ran 34 tests` · `FAILED (failures=27, skipped=1)` (assert-level) |
| G3 | GREEN - full AC8 + integration Redis | `manage.py test <5 module> --keepdb` + `DEPTH_CHART_REDIS_INTEGRATION=1` | **0** | `Ran 68 tests` · `OK` · `test_redis_integration_roundtrip ... ok` (khong skipped) |
| G4 | AC8 baseline | 4 module legacy tren `e4b23a932` | **0** | `Ran 34 tests` · `OK` |
| G5 | `manage.py check` | trong container | **0** | `System check identified no issues (0 silenced).` |
| G6 | `makemigrations --check --dry-run` | trong container | **0** | `No changes detected` |
| G7 | `normalize-eol` | local | **0** | sau `--fix` cho 2 file bi CRLF khi edit (native_views, settings) |
| G8 | `check-multi-agent` | local | **0** | 0 loi migration/claim trung; canh bao 296 muc la pre-existing |
| G9 | `check-lessons` | local | **0** | 14 file / 60 lesson - sach |
| G10 | `check-experiment-env` | local | **0** | PASS - 0 lenh docker local thieu dau hieu VPS |
| G11 | `ruff` | - | - | **CHUA CHAY**: repo khong co ruff config; ruff chua cai tren may/VPS |

## 2. RED evidence (fail-before, chay that tren VPS)

Stage 1 - baseline `e4b23a932` + rieng file test moi (chua co `depth_source.py`):

```
ERROR: test_depth_chart_ws_0122 (unittest.loader._FailedTest.test_depth_chart_ws_0122)
ImportError: Failed to import test module: test_depth_chart_ws_0122
  File "/app/src/market_serving/tests/test_depth_chart_ws_0122.py", line 20, in <module>
    from market_serving import depth_source
ImportError: cannot import name 'depth_source' from 'market_serving' (/app/src/market_serving/__init__.py)

Ran 1 test in 0.001s
FAILED (errors=1)
```

Stage 2 - baseline + `depth_source.py`, `native_views.py` van la code cu:

```
Ran 34 tests in 0.403s
FAILED (failures=27, skipped=1)
```

Y nghia: code cu luon tra payload rong nen moi test assert du lieu that / `data_quality` that deu DO
(25 method, 27 failure tinh ca subTest). Cac test chi con xanh la ca unavailable/legacy rong hoac
assert tren list rong - dung ky vong, khong chung minh duoc feature.

## 3. GREEN evidence

Lenh day du (chay tren VPS, output luu `/tmp/depth-green.log`):

```bash
PW=$(grep -E '^CORE_DB_PASSWORD=' /opt/vninvest/compose.staging.env | cut -d= -f2-)
docker run --rm --network vninvest-staging_vninvest_network \
  -v /tmp/wt-depth-chart-0122/packages/core/backend:/app \
  -e CORE_DATABASE_URL="postgresql://vninvest:${PW}@vninvest-core-db:5432/depth0122" \
  -e DJANGO_DEBUG=1 \
  -e REDIS_URL=redis://core-redis:6379/3 \
  -e DEPTH_CHART_REDIS_INTEGRATION=1 \
  --entrypoint python vninvest-core-api:cutover \
  manage.py test market_serving.tests.test_depth_chart_ws_0122 tests.test_workstation_endpoints \
    market_serving.tests.test_dot2_honest_contract tests.test_w0_6_data_honesty \
    market_data.tests.test_dnse_ws_stream_prodpath --noinput --keepdb
```

```
Ran 68 tests in 1.968s
OK
EXIT=0
```

Integration Redis (bat buoc `ok`, khong skipped) - chay rieng `-v 2` voi cung env:

```
test_redis_integration_roundtrip (market_serving.tests.test_depth_chart_ws_0122.DepthChartRedisIntegrationTests.test_redis_integration_roundtrip) ... ok
Ran 34 tests in 0.391s
OK   (grep 'skipped' = 0)
```

Test integration seed `vninvest:depth:ZZTEST` + `EXPIRE 60`, goi view that, `finally` `DEL` + assert
`EXISTS == 0` (Redis db3 staging; khong cham symbol that).

**Ghi chu trung thuc ve `--keepdb`**: lan chay dau khong `--keepdb` cho `Ran 68 tests ... OK` nhung
tien trinh exit 1 vi Django khong DROP duoc test DB (`database "test_depth0122" is being accessed by
other users`). Day la loi teardown cua moi truong, khong phai test. Cac lan sau dung `--keepdb` de exit
code phan anh dung ket qua test, va `test_depth0122` duoc DROP `WITH (FORCE)` sau moi lan chay.

## 4. AC8 - regression doi chieu baseline (B4 rang buoc 2)

Baseline `e4b23a932` sach tai `/tmp/wt-depth-chart-0122-base`, lenh:

```bash
docker run ... -v /tmp/wt-depth-chart-0122-base/packages/core/backend:/app ... \
  manage.py test tests.test_workstation_endpoints market_serving.tests.test_dot2_honest_contract \
  tests.test_w0_6_data_honesty market_data.tests.test_dnse_ws_stream_prodpath --noinput --keepdb
```

```
Ran 34 tests in 1.485s
OK
EXIT=0
```

- Module `market_serving.tests.test_depth_chart_ws_0122` **KHONG duoc collect o baseline** vi chua ton
  tai o `e4b23a932` (`git cat-file -e e4b23a932:.../test_depth_chart_ws_0122.py` -> exit 128). Baseline
  chi chay 4 module legacy; so sanh theo tung module + tong so test, khong so ten test.
- Ket luan: baseline 34/34 OK, code moi 68/68 OK (34 test cua module moi + 34 legacy) => **danh sach do moi
  = rong**. Khong co pre-existing do trong 4 module nay.

## 5. AC1-AC8 dong bang test nao (file:line)

Test module moi: `packages/core/backend/src/market_serving/tests/test_depth_chart_ws_0122.py`.

| AC | Test (file:line) | Ket qua |
|---|---|---|
| AC1 | `test_fresh_hash_returns_levels_with_real_values` (:108); `test_redis_integration_roundtrip` (:414, gated) | GREEN (integration `ok` that) |
| AC2 | `test_missing_key_unavailable` (:123) | GREEN |
| AC3 | `test_age_61s_unavailable` (:134), `test_age_59s_available` (:146), `test_stale_threshold_env_override` (:156), `test_far_future_timestamp_unavailable` (:167), `test_near_future_timestamp_clamped_available` (:178), `test_missing_updated_at_unavailable` (:189) | GREEN |
| AC4 | `test_qtty_missing_skips_level` (:202), `test_qtty_invalid_does_not_fallback_to_quantity` (:205), `test_qtty_negative_skips_level` (:209), `test_qtty_zero_skips_level` (:212), `test_qtty_float_string_accepted` (:215), `test_quantity_fallback_when_qtty_absent` (:218), `test_q_fallback_when_qtty_quantity_absent` (:221), `test_volume_fallback_when_qtty_quantity_q_absent` (:224), `test_matchqtty_fallback_when_others_absent` (:228), `test_qtty_bool_skips_level` (:231), `test_price_bool_skips_level` (:234), `test_nested_non_literal_unavailable` (:237), `test_partial_side_served_non_literal` (:248), `test_partial_side_served_invalid_levels` (:257), `test_all_levels_invalid_unavailable` (:265), `test_empty_book_unavailable` (:274), `test_partial_when_level_dropped` (:280), `test_realtime_when_all_levels_valid` (:290), `test_no_fake_zero_volume` (:299) | GREEN |
| AC5 | `test_redis_error_unavailable` (:314) - `ConnectionError` + `OSError`, log khong chua URL/secret | GREEN |
| AC6 | `test_flag_off_legacy_payload_parity` (:337), `test_flag_off_does_not_read_redis` (:355) | GREEN |
| AC7 | `test_response_shape_contract` (:364), `test_levels_sorted_and_spread` (:374), `test_level_carries_size_equal_volume` (:384) | GREEN |
| AC8 | Muc 4 tai lieu nay (68/68 vs baseline 34/34) | GREEN |
| AC9 | Live post-deploy | **CHUA CHAY** - xem muc 8 |

## 6. 5 rang buoc B4 - dong bang gi

| # | Rang buoc | Dong bang |
|---|---|---|
| 1 | `_QTY_KEYS` = qtty -> quantity -> q -> volume -> matchQtty | `depth_source.py:38`; test `test_volume_fallback_when_qtty_quantity_q_absent` (:224) + `test_matchqtty_fallback_when_others_absent` (:228). Chua co du lieu that cho thay key thua (R1/R-A con mo - AC9). |
| 2 | Baseline AC8 khong collect module chua ton tai o `e4b23a932` | Muc 4: baseline chay 4 module legacy; module moi loai vi `git cat-file -e` exit 128, ghi ro ly do. |
| 3 | Tach 2 test trung ten `test_partial_side_served` | `test_partial_side_served_non_literal` (:248) + `test_partial_side_served_invalid_levels` (:257). |
| 4 | Test timestamp tuong lai trong dung sai (clamp) | `test_near_future_timestamp_clamped_available` (:178) - `updated_at = now + 5s` => `realtime`, timestamp giu nguyen `updated_at`; qua nguong (`+65s`) => unavailable (:167). |
| 5 | Khong tuyen bo production correctness truoc AC9 | Tai lieu nay + moi ghi chep cua slice chi ghi AC9 CHUA CHAY / R-A mo; khong ket luan production correctness. |

## 7. File thay doi

| File | Thay doi |
|---|---|
| `packages/core/backend/src/vninvest_core/settings.py:499-500` | +`DEPTH_CHART_WS_ENABLED` (default false), +`DEPTH_CHART_STALE_SECONDS` (default 60) |
| `packages/core/backend/src/market_serving/depth_source.py` (moi) | Doc/parse/validate hash S3, `_map_level` extension point, Redis client timeout 1s + `reset_redis_client()` |
| `packages/core/backend/src/market_serving/native_views.py:975-992` | `RealtimeDepthChartView.get` flag-aware; flag off giu nguyen payload cu 7 khoa |
| `packages/core/backend/src/market_serving/tests/test_depth_chart_ws_0122.py` (moi) | 33 unit + 1 integration-gated test |

Untracked `docs/evidence/depth-chart-0122/B3-deepseek-r2.md` giu nguyen, khong commit (theo brief).

## 8. CHUA CHAY

| Muc | Ly do | Lenh tai hien |
|---|---|---|
| **AC9 live post-deploy** | Ngoai phien (2026-12-19); cho phien giao dich thu Hai **2026-12-21 09:00 ICT**. R-A (schema/nhip `top_price` live) van mo ve su that. | `docker exec vninvest-core-redis redis-cli -n 3 HGETALL vninvest:depth:VNM` + `curl -s -H "Authorization: Bearer <PAT market:read>" https://docker.edusuccess.vn/core/v1/realtime/depth-chart/VNM/` |
| `ruff` | Repo khong co ruff config; ruff chua cai | `ruff check src/market_serving/depth_source.py src/market_serving/native_views.py src/vninvest_core/settings.py src/market_serving/tests/test_depth_chart_ws_0122.py` |

## 9. Teardown (da chay, ket qua tu VPS)

```
DROP DATABASE (test_depth0122)  -- WITH (FORCE)
DROP DATABASE (depth0122)       -- WITH (FORCE)
redis-cli -n 3 DEL vninvest:depth:ZZTEST -> 1 ; EXISTS -> 0
git worktree remove --force /tmp/wt-depth-chart-0122 + /tmp/wt-depth-chart-0122-base ; prune
git worktree list -> chi con /opt/vninvest + 2 worktree cua slice khac (khong cham)
```
