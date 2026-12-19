# B8 Verdict — DEPTH-CHART-0122 (AUDITOR B8 ghế 2, beam)

- **Slice/Branch**: `DEPTH-CHART-0122` (S7) / `feat/depth-chart-0122` · worktree `D:\Mujoco Projects\wt\depth-chart-0122` · HEAD `315b6fc37`.
- **Plan object**: `docs/PLAN_DEPTH_CHART_0122.md` @ `999ce507e`; B4 consensus @ `B4-consensus.md`.
- **Ngày audit**: 2026-12-19 (ICT).
- **Identity (ghi đầu verdict)**:
  - Coordinator: `opencode-go/muse-ember-1.1-free`
  - Planner: `opencode/subq-savant-1.4-free#max`
  - Coder: `opencode-go/subq-savant-1.4-free#max`
  - Auditor B8 ghế 1: `opencode/hy4-flash-free#high`
  - Auditor B8 ghế 2 (tôi): `opencode-go/beam-contributor#max`
- **Phương pháp**: chỉ đọc + chạy kiểm chứng trên VPS staging (Rule 17). Không sửa source (mutation thực hiện trên bản sao VPS rồi restore, xác nhận clean).

## Verdict: PASS

0 blocker + 0 major trong phần code. AC9 live thứ Hai (2026-12-21 09:00 ICT) **không** tính blocker theo cổng đã chốt; R-A (schema/nhịp `top_price` live) vẫn mở và phải đo sau deploy. Reservation không chặn: (a) AC9 live pending; (b) enterprise host binding `chartEnterpriseBinding.js` che unavailable (R9) là limitation FE đã ghi nhận §5.2, ngoài scope BE slice này.

## 1. Targeted mới + integration Redis thật (AC8)

Chạy trên VPS `14.225.255.47`, image `vninvest-core-api:cutover`, network `vninvest-staging_vninvest_network`, DB tạm `depth0122` (Postgres), Redis `redis://core-redis:6379/3`, worktree `/tmp/wt-depth-chart-0122-audit` (HEAD `315b6fc37`).

Lệnh (§9.2 plan):
```
manage.py test market_serving.tests.test_depth_chart_ws_0122 tests.test_workstation_endpoints \
  market_serving.tests.test_dot2_honest_contract tests.test_w0_6_data_honesty \
  market_data.tests.test_dnse_ws_stream_prodpath --noinput
```

Kết quả: `Found 68 test(s)` · `Ran 68 tests in 2.017s` · `OK` · exit code test-run = 0 (teardown DB sau đó vấp `ObjectInUse` do session còn mở — lỗi môi trường, không phải test; chạy lại với `--keepdb` sạch).

Integration Redis (bắt buộc `ok`, không skipped):
```
test_redis_integration_roundtrip (DepthChartRedisIntegrationTests) ... ok
Ran 1 test in 0.199s · OK
```
Seed `vninvest:depth:ZZTEST` + `EXPIRE 60`, gọi view thật, `finally DEL` + `EXISTS == 0` (xác nhận teardown Redis).

## 2. Static gates

- `manage.py check`: `System check identified no issues (0 silenced).` (exit 0).
- `makemigrations --check --dry-run`: `No changes detected` (exit 0).
- Baseline regression (AC8): baseline `e4b23a932` = 34/34 OK (4 module legacy); code mới = 68/68 OK (34 mới + 34 legacy) ⇒ danh sách đỏ mới = rỗng. Module mới không collect ở baseline (verified `git cat-file -e` exit 128) — đã ghi rõ trong `gates.md` §4 (B4 ràng buộc 2).

## 3. Contract consumer (web + widget enterprise)

- Tarball pin: `packages/web/package.json:107` → `vendor/vninvestcharts-widget-0.4.7-ent.tgz`. Giải nén thật (temp ngoài repo) → `dist/dts/widget/adapters/depthChartClient.d.ts`:
  ```
  export interface OrderbookDepthLevel { price: number; size: number; }
  ```
  Adapter reference `dist/adapters-reference/index.cjs`: `function Je(t){...typeof e.price=="number"&&typeof e.size=="number"}` và `Xe()` trả `null` nếu `!Je(bids)||!Je(asks)` ⇒ level thiếu `size` bị coi unavailable.
- Web widget đọc `volume`: `packages/web/src/components/workstation/StockOrderBookWidget.jsx:70-105` dùng `level.volume` (total bid/ask volume, progress bar, tooltip).
- BE phát `{price, volume, size}` với `size == volume` (D9) ⇒ thỏa cả hai consumer; response vẫn đúng 7 khóa (`test_response_shape_contract`, `test_level_carries_size_equal_volume` GREEN). Bằng chứng đọc file, không tin gates.

## 4. Fail-closed từng ca (taxonomy 4 loại + data_quality)

Chạy qua suite unit (Redis fake). Đối chiếu plan §5.3/§6 D6:

| Ca | Test | Note mong đợi | data_quality | Kết quả |
|---|---|---|---|---|
| Thiếu key (hash rỗng) | `test_missing_key_unavailable` | `orderbook_not_available` | unavailable | GREEN |
| Stale 61s | `test_age_61s_unavailable` | `orderbook_stale` | unavailable | GREEN |
| Trong ngưỡng 59s | `test_age_59s_available` | `dnse_ws_top_price` | realtime | GREEN |
| Threshold env override 5s/6s | `test_stale_threshold_env_override` | `orderbook_stale` | unavailable | GREEN |
| Tương lai xa +65s | `test_far_future_timestamp_unavailable` | `orderbook_stale` | unavailable | GREEN |
| Tương lai trong ngưỡng +5s (clamp) | `test_near_future_timestamp_clamped_available` | `dnse_ws_top_price` | realtime | GREEN |
| Thiếu `updated_at` / không parse | `test_missing_updated_at_unavailable` | `orderbook_invalid_payload` | unavailable | GREEN |
| `qtty` thiếu | `test_qtty_missing_skips_level` | (cấp bị bỏ, không volume 0) | partial | GREEN |
| `qtty` hỏng + quantity tốt (không fallback ngầm) | `test_qtty_invalid_does_not_fallback_to_quantity` | cấp bị bỏ | partial | GREEN |
| `qtty` âm / 0 | `test_qtty_negative_skips_level`, `test_qtty_zero_skips_level` | cấp bị bỏ | partial | GREEN |
| `qtty` float string `'100.0'` | `test_qtty_float_string_accepted` | nhận, volume=100 | realtime | GREEN |
| `quantity` fallback khi qtty vắng | `test_quantity_fallback_when_qtty_absent` | nhận 250 | realtime | GREEN |
| `q` fallback | `test_q_fallback_when_qtty_quantity_absent` | nhận 150 | realtime | GREEN |
| `volume` fallback (B4 ràng buộc 1) | `test_volume_fallback_when_qtty_quantity_q_absent` | nhận 175 | realtime | GREEN |
| `matchQtty` fallback | `test_matchqtty_fallback_when_others_absent` | nhận 90 | realtime | GREEN |
| `qtty` bool | `test_qtty_bool_skips_level` | cấp bị bỏ (không thành 1) | partial | GREEN |
| `price` bool | `test_price_bool_skips_level` | cấp bị bỏ | partial | GREEN |
| Nested non-literal (`nan`) cả 2 phía | `test_nested_non_literal_unavailable` | `orderbook_invalid_payload` | unavailable | GREEN |
| 1 phía non-literal, 1 phía tốt | `test_partial_side_served_non_literal` | partial, phía tốt được trả | partial | GREEN |
| 1 phía toàn cấp hỏng, 1 phía tốt | `test_partial_side_served_invalid_levels` | partial | partial | GREEN |
| Mọi cấp hỏng cả 2 phía | `test_all_levels_invalid_unavailable` | `orderbook_invalid_payload` | unavailable | GREEN |
| Empty-book (2 side rỗng hợp lệ) | `test_empty_book_unavailable` | `orderbook_not_available` | unavailable | GREEN |
| 1 cấp hỏng bị bỏ, side còn cấp tốt | `test_partial_when_level_dropped` | partial | partial | GREEN |
| Mọi cấp hợp lệ cả 2 phía | `test_realtime_when_all_levels_valid` | `dnse_ws_top_price` | realtime | GREEN |
| Không phát volume 0/size 0 | `test_no_fake_zero_volume` | assert > 0 mọi level | — | GREEN |
| Redis lỗi (`ConnectionError` + `OSError`) | `test_redis_error_unavailable` | `orderbook_redis_unavailable`, log không chứa URL/secret | unavailable | GREEN |
| Flag off parity | `test_flag_off_legacy_payload_parity`, `test_flag_off_does_not_read_redis` | payload cũ 7 khóa, không gọi Redis | unavailable | GREEN |

Fail-closed taxonomy 4 loại đều có test: `orderbook_not_available` (thiếu key/empty-book) · `orderbook_stale` · `orderbook_invalid_payload` (không side/level/updated_at hợp lệ, nested non-literal) · `orderbook_redis_unavailable`. HTTP 200 trong mọi ca.

## 5. Mutation (≥1, đã restore)

Thực hiện trên bản sao VPS `/tmp/wt-depth-chart-0122-audit`, rồi `git checkout --` restore; xác nhận `git status` clean sau.

- **Mutation A — bỏ `size` khỏi level** (`depth_source.py:130` → `{'price','volume'}`): chạy `test_level_carries_size_equal_volume` + `test_response_shape_contract` ⇒ `FAILED (failures=1)` (`AssertionError: Items in the second set but not the first: 'size'`). Restore → line 130 trở lại `{'price': price, 'volume': volume, 'size': volume}`.
- **Mutation B — nới stale (bỏ kiểm tra timestamp tương lai)** (`depth_source.py:187` → chỉ `if age > stale_seconds:`): chạy `test_far_future_timestamp_unavailable` ⇒ `FAILED (failures=1)` (expected unavailable, got available). Restore → `if age > stale_seconds or -age > stale_seconds:`.

Cả hai mutation đều làm test đỏ đúng; restore sạch (verified `git status --short` rỗng + `git diff --stat` rỗng).

## 6. Regression §8 + scope/secret

- Lệnh regression đầy đủ (§8.3/§9.2) đã chạy: 68/68 OK, không đỏ mới so baseline `e4b23a932` (34/34 legacy OK). Chi tiết `gates.md` §3–§4.
- Diff ngoài SCOPE: `git diff --stat origin/dev..HEAD` chỉ chạm file trong claim (`packages/core/backend/src/**`, `docs/**`). Không có file ngoài claim, không có secret hardcoded (settings/depth_source chỉ đọc env `REDIS_URL`, `DEPTH_CHART_*`; log warning không chứa URL/secret — verified `test_redis_error_unavailable`).
- Flag off parity: legacy tests (`test_workstation_endpoints`, `test_dot2_honest_contract`, `test_w0_6_data_honesty`) pass với env mặc định flag off (không set `DEPTH_CHART_WS_ENABLED`); `test_flag_off_legacy_payload_parity` + `test_flag_off_does_not_read_redis` GREEN.

## 7. Teardown confirm (VPS)

```
DROP DATABASE (test_depth0122)  -- WITH (FORCE), sau mutation runs
redis-cli -n 3 DEL vninvest:depth:ZZTEST -> 1 ; EXISTS -> 0 (integration test finally)
git worktree remove --force /tmp/wt-depth-chart-0122-audit ; prune
git worktree list -> chi con /opt/vninvest + worktree khac (khong cham)
```
DB tạm `depth0122` + `test_depth0122` đã drop WITH (FORCE). Bundle/branch audit `feat/depth-chart-0122-audit` có thể dọn sau; không ảnh hưởng `origin/dev`.

## Kết luận

Code slice đạt 0 blocker + 0 major phần code; AC1–AC8 GREEN (68/68, integration Redis `ok` không skipped); AC9 live pending thứ Hai (không tính blocker). Verdict: **PASS**.

GBrain writeback: none (audit evidence đã ghi trong repo; không có durable fact mới ngoài evidence file).
