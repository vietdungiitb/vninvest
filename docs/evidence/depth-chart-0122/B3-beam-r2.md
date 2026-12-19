# B3 Audit Verdict r2 — DEPTH-CHART-0122 (ghế beam thay thế)

- Ngày: 2026-12-19 (ICT)
- Repo: `vninvest` · Worktree: `D:\Mujoco Projects\wt\depth-chart-0122` · Branch: `feat/depth-chart-0122`
- Object: `docs/PLAN_DEPTH_CHART_0122.md` @ commit plan **`999ce507ece55e8c26e32dcc74ea82e63e227f0b`** (rev2 sau B3 vòng 1). `origin/dev` = `e4b23a932e77657862bc1d85d55825ceb8fa62a5`. Worktree HEAD khi audit = `e5b89e134aaac8238ce92d4d58abceb0edde16a5`.
- Mode: B3 vòng 2 độc lập, chỉ đọc + ghi đúng file verdict này; không sửa source/test/config.
- Đã đọc verdict vòng 1: `B3-deepseek.md` (`9bc1e2b10`, NEED_REVISION O1–O8) và `B3-hy4.md` (`1305ab050`, AGREE + R-A/R-B/R-C); r2 hy4 (`e5b89e134`, AGREE + N1/N2/N3).
- Heartbeat: `node scripts/coord-claim.cjs heartbeat --slice DEPTH-CHART-0122` → exit 0 (đầu phiên + trước khi ghi verdict).
- Claim: `origin/vnsc-claims:DEPTH-CHART-0122.json` = `in-progress`; `files` gồm `docs/evidence/depth-chart-0122/**`.

## Identity header

- coordinator: `opencode-go/muse-ember-1.1-free`
- planner: `opencode/subq-savant-1.4-free#max`
- coder (dự kiến): `opencode-go/subq-savant-1.4-free#max`
- auditor (ghế này): `opencode-go/beam-contributor#max`
- auditor kia (ghế 1): `opencode/hy4-flash-free#high`

## Verdict r2

**AGREE + reservation** — 0 blocker + 0 major. Tất cả O1–O8 (r1 deepseek) đã đóng ở cấp plan bằng citation tự mở; minor hy4 r2 (N1 tên test trùng, N2 FE không hiện partial, N3 hash+ticks đều rỗng) đã ghi nhận; lỗi mới do revision phát hiện đều ở mức minor (xem §Findings mới). Cho phép code (B5/B6). R-A (schema/nhịp live `top_price`) vẫn mở về mặt sự thật, chỉ đóng thực sự sau AC9 (2026-12-21 09:00 ICT) — không tuyên bố production correctness trước đó.

## Bảng đóng/mở O1–O8 (tự mở file:line)

| Mã | Mức r1 | Trạng thái r2 | Bằng chứng tự mở (file:line) |
|---|---|---|---|
| O1 | BLOCKER | **ĐÓNG** | Tarball pin `packages/web/package.json:107` → giải nén: `dist/dts/widget/adapters/depthChartClient.d.ts:1-4` `OrderbookDepthLevel {price: number; size: number}`; `dist/adapters-reference/index.cjs` `Je(t)` kiểm `typeof e.price=="number" && typeof e.size=="number"`, `Xe()` trả `null` nếu `!Je(bids)\|\|!Je(asks)`. Twin source `D:\Mujoco Projects\vninvestcharts-widget\src\widget\adapters\depthChartClient.ts:17-20,32-37,55` khớp. Web `StockOrderBookWidget.jsx:58-91` đọc `volume`. Plan `:88-91,116,154-155,208-215,246-249,261` phát cả `volume`+`size` bằng nhau; AC7 `test_level_carries_size_equal_volume`. 7 khóa top-level giữ nguyên (`:154,215`). |
| O2 | Major | **ĐÓNG (known limitation)** | `packages/web/src/lib/chartEnterpriseBinding.js:13-21,32-43` map 5 khóa truthy kể cả rỗng (xác nhận). Plan `:93,156,178,217,369` ghi limitation + follow-up FE; AC7 line 156 KHÔNG assert FE binding. Tarball `chunk-F3FS3VMV.js` render `orderbook-dom` khi snapshot truthy, `orderbook-empty` khi `!t`. Chấp nhận theo lựa chọn BE-only. |
| O3 | Major | **ĐÓNG** | Plan `:291,329-330,332,335,338-340` có `-e REDIS_URL=redis://core-redis:6379/3` + `-e DEPTH_CHART_REDIS_INTEGRATION=1`; bắt buộc output `test_redis_integration_roundtrip ... ok` không skip; teardown tách lệnh. `settings.py:483` default db1; `docker-compose.prod.yml:56-58,94,148` core-redis/db3; `docker-compose.staging.yml:35` name `vninvest-staging`. `STAGING_VPS_RUNBOOK.md:442-471`. |
| O4 | Major | **ĐÓNG (SHA)** | `git rev-parse origin/dev` = `e4b23a932e776...`; `git cat-file -e e4b23a932:.../dnse_ws_stream.py` exit 0; `.../test_dnse_ws_stream_prodpath.py` exit 0; `c6010a51b` exit 128 (mốc lịch sử). Plan `:8,157-159,342` đã đổi. (Còn minor N-new-1 về lệnh baseline — xem Findings mới.) |
| O5 | Major/medium | **ĐÓNG** | `dnse_ws_stream.py:819` fallback `volume → qtty → matchQtty → q` (xác nhận). Plan `:77,162,243-249,255-256,262,291` `_QTY_KEYS=('qtty','quantity','q')`, `_map_level` extension point duy nhất, AC9 triage (i)–(iv) `:162`. Fallback chỉ khi key ưu tiên vắng mặt. |
| O6 | Medium | **ĐÓNG** | Plan `:231-239,243-249,255,258`; AC4 `:127-147`; AC3 `:126`. `data_quality` chốt 1 giá trị/ca (`realtime`/`partial`/`unavailable`); partial=`'partial'`; empty-book ⇒ unavailable `orderbook_not_available`; bool bị loại trước numeric; `volume:0` bị bỏ có lý do + test. |
| O7 | Minor | **ĐÓNG** | Plan `:254,282`; `settings.py:491` gap 60; `dnse_ws_stream.py:392` TTL 300. Trade-off 60s vs TTL 300 ghi tường minh + env `DEPTH_CHART_STALE_SECONDS` + test biên 59/61s + override env. |
| O8 | Minor | **ĐÓNG** | Plan `:336-341`: 3 lệnh teardown thực thi được (DROP DATABASE IF EXISTS depth0122, DEL key ZZTEST, worktree remove --force/prune/list), ghi rõ chạy kể cả khi test đỏ/SSH rớt. |

## Minor hy4 r2 đã ghi nhận (N1/N2/N3)

| Id hy4 | Mức | Trạng thái | Bằng chứng |
|---|---|---|---|
| N1 (hy4 r2) | minor | Ghi nhận | AC4 rows `:141` và `:144` cùng tham chiếu `test_partial_side_served` với 2 Given khác; §8.1 `:283` liệt kê tên một lần. Coder gom 2 Given vào 1 test với `subTest` hoặc đổi tên; B8 verify. Không chặn merge. |
| N2 (hy4 r2) | minor (quan sát) | Ghi nhận | Tarball `getOrderbookDepthWithNote` (`dist/adapters-reference/index.cjs`) chỉ có nhánh `data_quality==="unavailable" \|\| (bids.length===0 && asks.length===0)` ⇒ `partial` vẫn render snapshot; `StockOrderBookWidget.jsx:154-161` cũng chỉ badge khi `'unavailable'`. FE không hiện dấu hiệu "partial". Plan `:156` đã giới hạn AC7 ở BE, không tuyên bố ngược. Ghi nhận trong handoff nếu Owner muốn badge partial; không sửa trong slice này. |
| N3 (hy4 r2) | minor (quan sát) | Ghi nhận | AC9 triage `:162` nhanh (i) yêu cầu hash rỗng/EXISTS 0 "trong khi" ticks còn; trường hợp cả hash lẫn ticks đều rỗng (S3 không chạy/ngoài phiên) không có nhanh riêng. Coder/coordinator thêm 1 dòng khi chạy AC9: cả 2 rỗng ⇒ kiểm tra status service/leader trước. Không chặn merge. |

## Findings mới do revision (beam)

| Id | Mức | Chi tiết | Xử lý |
|---|---|---|---|
| N-new-1 | **minor** (deepseek r2 gọi major; beam hạ xuống minor với lý do) | AC8 `:158` và §9.2 `:332,:342` chạy lệnh baseline gồm module `market_serving.tests.test_depth_chart_ws_0122`, nhưng module này **không tồn tại** ở baseline `e4b23a932` (`git cat-file -e e4b23a932:.../test_depth_chart_ws_0122.py` → exit 128) ⇒ baseline chạy đúng câu chữ sẽ fail ở bước collection, không đo được pre-existing đỏ cho module đó. | Không chặn code: baseline chỉ cần đo pre-existing đỏ của 4 module legacy + S3 module (chạy lệnh baseline **không** kèm module mới); full command (kèm module mới) chạy sau khi code xong. Khuyến nghị plan sửa 1 dòng §9.2/AC8 để tách rõ 2 lệnh. Nếu coordinator muốn AC8 đo được nghiêm ngặt theo câu chữ hiện tại, cần edit plan 1 dòng — không thay đổi scope/contract. |
| N-new-2 | minor (quan sát) | `_QTY_KEYS = ('qtty','quantity','q')` (`:246`) bỏ sót `volume` và `matchQtty` mà chính parser tick S3 (`dnse_ws_stream.py:819`) fallback tới. Nếu live `top_price` dùng các key đó, S7 trả partial/unavailable ở AC9 lần đầu và phải mở rộng mapping qua extension point (đúng triage ii). | Không sửa trước AC9; extension point đã có; ghi nhận để không báo nhầm "S3 gap". |
| N-new-3 | minor (quan sát) | AC3 `:125-126` có `test_far_future_timestamp_unavailable` (65s) nhưng không có test "tương lai gần trong ngưỡng ⇒ clamp age 0" dù D2 `:254` hứa clamp. | Coder thêm 1 case near-future (vd +5s) vào AC3; B8 verify. Không chặn merge. |
| N-new-4 | minor (quan sát) | AC4 `:140` nested non-literal cả 2 phía; `:141` 1 phía non-literal. Hy4 N1 đã ghi nhận. Không có finding mới thêm. | — |

Không có blocker/major mới. Các findings trên đều là wording/verification/extension-point, không ảnh hưởng contract/runtime.

## Reservation còn lại

- **R-A (cao):** schema/nhịp live `top_price` chưa đo (ngoài phiên 2026-12-19). AC9 triage `:162` + cấm tuyên bố production correctness `:163,351`. Chỉ đóng thực sự sau AC9 (2026-12-21 09:00 ICT) hoặc phiên gần nhất.
- **R-B (nhỏ):** `data_quality='partial'` đã chốt 1 giá trị + assert AC4 `:144-146` — đã đóng.
- **R-C (nhỏ):** test âm tính nested non-literal `:140,283` — đã đóng.
- N-new-1/2/3 như trên (minor).

## Điểm đã xác minh đúng (giữ nguyên)

View/route/auth (`native_views.py:967-987`, `urls.py:40`), S3 writer/TTL/DB (`dnse_ws_stream.py:389-392,830-842`, `settings.py:483,486-496`), pattern Redis client (D7 khớp `vnbroker_provider_health.py:161-188`), decode repr (`ast.literal_eval` fallback, probe 4 mẫu r1 hy4), quy tắc qtty D3/AC4, flag-off parity AC6, §9.1 static gates + scripts tồn tại, runbook §12.3 khớp, lessons table đúng file:line, tarball pin + `size` bắt buộc, enterprise binding limitation ghi rõ.

## Bằng chứng tái hiện (read-only)

```bash
# O4 baseline:
git rev-parse origin/dev                                    # e4b23a932e776...
git cat-file -e e4b23a932:packages/core/backend/src/market_data/dnse_ws_stream.py            # exit 0
git cat-file -e e4b23a932:packages/core/backend/src/market_data/tests/test_dnse_ws_stream_prodpath.py  # exit 0
git cat-file -e e4b23a932:packages/core/backend/src/market_serving/tests/test_depth_chart_ws_0122.py   # exit 128 (N-new-1)
git merge-base --is-ancestor c6010a51b origin/dev           # exit 0 (mốc lịch sử)

# O1 tarball:
tar -xzf packages/web/vendor/vninvestcharts-widget-0.4.7-ent.tgz -C <temp>
# dist/dts/widget/adapters/depthChartClient.d.ts: OrderbookDepthLevel {price, size}
# dist/adapters-reference/index.cjs: Je(t) checks typeof e.price=="number" && typeof e.size=="number"

# O3/O5/O7:
# settings.py:483 REDIS_URL default redis://localhost:6379/1
# docker-compose.prod.yml:94 REDIS_URL: redis://core-redis:6379/3
# docker-compose.staging.yml:35 name: vninvest-staging
# dnse_ws_stream.py:819 volume->qtty->matchQtty->q
# settings.py:491 DNSE_WS_GAP_THRESHOLD_SECONDS=60
# dnse_ws_stream.py:392 EXPIRE 300
```

## Phạm vi

- Không sửa source; chỉ tạo file verdict này trong claim `docs/evidence/depth-chart-0122/**`.
- Không chạy test/SSH VPS ở B3 (plan-only audit); mọi kết luận dựa trên đọc file tại worktree + `git` read-only + giải nén tarball trong temp (đã dọn).
- Verdict này phản ánh kiểm chứng độc lập của ghế beam.

## Kết luận

**AGREE + reservation** — 0 blocker + 0 major. O1–O8 đóng; minor hy4 r2 (N1/N2/N3) ghi nhận; findings mới (N-new-1..4) đều minor với fix cụ thể. Cho phép code (B5/B6). R-A chỉ đóng thực sự sau AC9.
