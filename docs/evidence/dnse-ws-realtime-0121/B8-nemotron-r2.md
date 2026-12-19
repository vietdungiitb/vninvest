# B8 VERDICT R2 — DNSE-WS-REALTIME-0121 (S3) — ghế nemotron

- Slice: DNSE-WS-REALTIME-0121 · Branch: feat/dnse-ws-realtime-0121
- Repo: vninvest (BE only; twin với vninvestcharts-widget)
- Worktree: D:\Mujoco Projects\wt\dnse-ws-realtime-0121 (HEAD be9dddd3d)
- Ngày: 2026-12-19
- Chế độ: CHỈ ĐỌC + chạy kiểm chứng, KHÔNG sửa source. Không commit source.

## 1. Identity

- coordinator: opencode-go/muse-ember-1.1-free
- planner: opencode-go/beam-contributor#max
- coder: opencode-go/subq-savant-1.4-free#max (người đã fix X1-X3 ở be9dddd3d)
- B8 ghế 2 (tôi, thay thế): opencode/nemotron-3.5-super-vl-free#xhigh
- B8 auditor còn lại (slot kia, ĐANG CHẠY): opencode/deepseek-v4.1-flash-free#max — KHÔNG đọc verdict r2 của slot này trước khi chốt.
- KHÔNG đọc: docs/evidence/dnse-ws-realtime-0121/B8-deepseek-r2.md (slot kia).

## 2. Môi trường chạy kiểm chứng

- VPS 14.225.255.47: SSH BatchMode OK (VPS_OK). Nhưng container chạy vninvest-core-api:cutover là bản CŨ (Oct 13), không có mounts, KHÔNG có dnse_ws_stream.py và KHÔNG có 4 file test mới → KHÔNG thể chạy bộ 42 test trên container VPS mà không phải build/image lại (hoạt động triển khai, ngoài phạm vi kiểm chứng chỉ đọc).
- Trên VPS container (vnbroker thật 3.11.0): xác minh X1, X2 (client thật) — xem §4.
- Local (Python 3.13.14, Django 6.0.8, SQLite): chạy bộ 42 test, manage.py check, mutation, regression (subset bị chặn do SQLite không hỗ trợ array_agg trong migration).

## 3. Tài liệu đã đọc (file:line đã xác minh tồn tại)

- docs/PLAN_DNSE_WS_REALTIME_0121.md @ ed2b1f1d1
- docs/evidence/dnse-ws-realtime-0121/B4-consensus.md
- docs/evidence/dnse-ws-realtime-0121/gates.md (mục B8-fix)
- docs/evidence/dnse-ws-realtime-0121/B3-hy4-final.md (B3 ghế khác)
- KHÔNG đọc: B8-deepseek-r2.md, B3-subq-go-*.md (slot kia).

## 4. X1 / X2 — client thật trên VPS container (vnbroker 3.11.0)

Lệnh: docker exec vninvest-core-worker-realtime-stream bash -c "PYTHONPATH=/app/src python3 -c ..."

Kết quả:
- DNSEConfig(api_key="k", api_secret="s") → đối tượng thật, api_key="k", api_secret="s" OK
- DNSEWebSocketClient(c) → type DNSEWebSocketClient, _config.api_key="k" OK

X1 [ĐÓNG]: _build_vnbroker_client khởi tạo DNSEWebSocketClient(DNSEConfig(api_key, api_secret)) (dnse_ws_stream.py:662-666), constructor thật nhận DNSEConfig, không connect mạng.

X2 [ĐÓNG]: _wire_names(channels, *, board_id, resolution, market_index, product_group_id) là hàm thật của DNSEWebSocketClient (xem source container VPS). Test test_subscription_builder_matches_real_wire_names assertEqual wire == ["tick.G1.json", "top_price.G1.json"] — chạy GREEN local với class thật. Dùng alias trade→tick, quote→top_price (dnse_ws_stream.py:865-868).

## 5. X3 — bridge không còn trong pump; XREADGROUP không block_ms=0; test khoảng lặng :454

- _run_bridge_once_safe KHÔNG tồn tại trong source (grep không có match) → bridge không gọi trong _pump_client/_pump_client_async (chỉ _drain_client_messages ở :1060, :1021) OK
- block_ms=0 → xread_block = None (không block) ở dnse_ws_stream.py:581-582 OK
- test_quiet_period_renew_and_heartbeat_keep_running (line 454, X3) → GREEN (trong bộ 42) OK: stretch im 30s không dừng renew/heartbeat, HEARTBEAT_KEY được set, >= 2 renew.

## 6. Majors: X4, X5, X8

- X4 [ĐÓNG]: XACK chỉ sau ghi DB thành công. dnse_ws_stream.py:625-639: cờ upsert_ok, chỉ ack_ids.extend(row_ids) khi upsert_ok, rồi xack. Nếu upsert lỗi (RuntimeError) → không ack, tin nhắn giữ pending để XAUTOCLAIM thử lại. Test test_no_ack_when_upsert_fails → GREEN (acked=0, entry còn trong pending).
- X5 [ĐÓNG]: proactive reconnect là rollover khỏe, KHÔNG phải gap. dnse_ws_stream.py:1172-1178: is_proactive = reason == "proactive_reconnect"; should_catchup = frame_gap >= gap_threshold or reason in {watchdog_timeout, client_error, client_stopped}; nếu proactive và không gap → log PROACTIVE_RECONNECT_NO_GAP, không catch-up. Dùng frame_gap (thời gian kể frame cuối), không phải độ dài chu kỳ.
- X8 [ĐÓNG]: REST occurrence index theo batch. dnse_ws_stream.py:605-621: rest_seen dict, seq_in_key=seq tăng cho cùng tuple trong một batch → 2 tick cùng tuple khác key → cả 2 vào DB. Test test_rest_same_tuple_same_batch_gets_distinct_seq_keys → GREEN (upserted=2, 2 key khác nhau).

## 7. B4 constraints (giữ nguyên từ r1, đã kiểm lại trên HEAD fix)

| # | Ràng buộc | Bắt ở | Kết quả |
|---|-----------|-------|---------|
| B4-1 | Dedup ws:{symbol}:{entry} | tick_dedup.py:59-61 | PASS |
| B4-2 | Config DB extra["dnse_ws"], mặc định tắt | dnse_ws_stream.py:44-45, :109-179 | PASS |
| B4-3 | Consumer group XGROUP/XREADGROUP/XACK/XAUTOCLAIM | :433-439, :552, :577, :611 | PASS |
| B4-4 | Dedupe xuyên nguồn prefix rest: | tick_dedup.py:64-86 | PASS |
| B4-5 | Session gate tự tính, fail-closed | :180-203 | PASS |
| B4-6 | AC2/AC7 lệnh cụ thể; live CHƯA CHẠY | gates.md §9 | ĐÃ KHAI CHƯA CHẠY |

## 8. Số liệu tự chạy

### 8.1 Bộ 4 test (3 cũ + prodpath), 42 test — GREEN

Lệnh: python manage.py test market_data.tests.test_dnse_ws_stream_dedup ... test_dnse_ws_stream_prodpath --noinput (local)

Kết quả: Ran 42 tests in 0.507s — OK (exit 0). Gộp với VPS r1 (commit 04b592069: 42 tests — OK — RC 0). Prodpath chạy với class thật DNSEWebSocketClient/DNSEConfig.

Lưu ý: bộ 42 test KHÔNG chạy được trên container VPS (bản cũ, không có file test + source mới). Đã chạy local thay thế. X1/X2 đã chạm client thật trên VPS.

### 8.2 manage.py check

System check identified no issues (0 silenced). — PASS local.

### 8.3 Regression AC10 (subset)

Lệnh (plan §8): test_vnbroker_realtime_latest test_vnbroker_adapter_circuit_fallback test_provider_metrics test_realtime_prefetch test_provider_budget test_circuit_v2.

- Local: KHÔNG chạy được — tạo test DB thất bại do migration identity_access/migrations/9000_auth_user_email_ci_unique.py:60 dùng array_agg (chỉ Postgres), SQLite mặc định. Hạn chế môi trường, không phải lỗi code.
- Cơ sở VPS (gates.md, commit 04b592069): Ran 125 tests in 11.381s — OK (skipped=39) — RC 0. Không test mới đỏ.
- Đánh giá: phần code mới không làm regression mở rộng.

## 9. Mutation (≥1 tầng thật) — ĐỎ rồi khôi phục

Mutate vnbroker_adapter.py:1599: priority=priority → priority="backfill" (hardcode ở điểm acquire 1).

Chạy test_fetch_intraday_tape_history_raw_path_acquire_point_1_uses_catchup: FAILED — got [{provider: DNSE, domain: intraday_tape_history, priority: backfill}] (mong đợi catchup) → ĐỎ OK (mutation bị bắt).

Khôi phục: git checkout -- vnbroker_adapter.py → line 1599 quay lại gốc. Chạy lại bộ 42 → 42 tests — OK. Source không còn thay đổi (git status sạch, ngoại trừ file evidence/B3-deepseek-r2.md được giữ theo lệnh).

## 10. Teardown

- Local: không tạo DB tạm, container, file rút gọn ngoài B8-nemotron-r2.md (file này). Không cần dọn.
- VPS: không chạy image/build mới, không tạo container/DB tạm → không có tài nguyên tạm cần xóa. DB dnse_ws_* đã không còn trên VPS (đã drop lúc r1).

## 11. Verdict r2 (kết luận độc lập, KHÔNG đọc slot kia)

PASS — 0 blocker + 0 major trên phần code mới được merge.

- X1, X2: client thật trên VPS container vnbroker 3.11.0 — ĐÓNG.
- X3: bridge ngoài pump, block_ms không block, test khoảng lặng GREEN — ĐÓNG.
- X4, X5, X8: code + test GREEN — ĐÓNG.
- B4: 6 ràng buộc đều có ở code (file:line) — PASS.
- Bộ 42 test GREEN local; manage.py check PASS.
- Mutation: hardcode priority tại :1599 → ĐỎ, khôi phục → GREEN.
- VPS container bản cũ không chứa source/test mới → bộ 42 test KHÔNG chạy trên VPS (đã chạy local thay thế; X1/X2 đã chạm client thật VPS). Regression subset chặn local do SQLite/array_agg (cơ sở VPS r1: 125 OK).
- Tùy chọn tiếp theo: auditor còn lại (deepseek) chốt verdict r2 của mình; coordinator tổng hợp 2 B8 verdict r2; nếu 0 blocker + 0 major → merge feat/dnse-ws-realtime-0121 vào dev (--ff-only), đóng claim/slice, handoff.

---
Ghi vào docs/evidence/dnse-ws-realtime-0121/B8-nemotron-r2.md. Commit sau: docs(evidence): B8 r2 verdict DNSE-WS-REALTIME-0121 (nemotron).
