# B8 re-audit delta (live-fix-3) — DNSE-WS-LIVE-FIX-1221 — auditor slot opencode-go/beam-contributor#max

> Slice: DNSE-WS-LIVE-FIX-1221 (live-fix-3, delta) · Branch eat/dnse-ws-live-fix-1221 · Worktree D:\Mujoco Projects\wt\dnse-ws-live-fix-1221
> Code reviewed: HEAD 4218a7cd4 (delta 789b75cc6..4218a7cd4).
> Plan: docs/PLAN_DNSE_WS_LIVE_FIX_1221.md (live-fix-3). Gates: docs/evidence/dnse-ws-live-fix-1221/gates.md (live-fix-3 + Probe that). B8 r1 của auditor này: docs/evidence/dnse-ws-live-fix-1221/B8-beam-livefix3.md @789b75cc6 (PASS).
> Auditor: opencode-go/beam-contributor#max (Tier-E). Coordinator: opencode-go/muse-ember-1.1-free. Coder fix: opencode-go/subq-savant-1.4-free#max. Auditor2: opencode/subq-savant-1.4-free#max.
> Quy ước: không đọc verdict B8 r3 slot kia trước khi chốt. Không đọc tiếng Việt qua console shell.

## Verdict B8 (delta)

**AGREE (with reservation R1).** Delta chỉ thêm test probe-frame + ghi probe evidence vào gates.md; không đổi logic subscribe/mapping. Targeted 44/44 pass trên VPS. Mutation (a) queue bridge ⇒ 1 test đỏ; mutation (b) bỏ normalize_tick_side ⇒ 2 test đỏ. Teardown OK. Probe evidence có một bất nhất nhỏ (SESSIONS 38 vs te 19), nên không đủ đơn độc làm bằng chứng đóng O1 của subq-oc; nhưng code mapping đã được unit test + probe counts t/q/SIDES khóa.
## 1. Delta scope (đọc diff thật)

- git diff --stat 789b75cc6..4218a7cd4: chỉ gates.md (+13) và test_dnse_ws_stream_bridge_starvation_1223.py (+45, -2). Không có thay đổi logic trong dnse_ws_stream.py, queue_policy.py, settings.py. Phạm vi hẹp đúng.

## 2. Số liệu tự chạy / kiểm chứng

- Targeted mới (44 tests): Ran 44 tests in 3.402s / OK (skipped=1) / RC 0 (VPS, DB tạm riêng, Redis db15, teardown OK).
- Mutation (a) queue bridge: Ran 7 tests / FAILED (failures=1) / RC 1 (gates B8-fix mutation).
- Mutation (b) bỏ normalize_tick_side: Ran 7 tests / FAILED (failures=2) / RC 1 (gates B8-fix mutation).
- Teardown: DB drop WITH (FORCE), Redis FLUSHDB db15 OK.
- Diff ngoài SCOPE: compose không bị sửa.

## 3. Spot-check probe evidence (ý kiến độc lập)

Gates probe that (coordinator, 23/12/2026):
- COUNTS {'t': 19, 'te': 19, 'q': 29}: te bao phủ 1:1 trade (19/19), q=29 (quote frames). Nhất quán với kết luận "bo subscribe trade không mất tick thường".
- SIDES {'BUY': 14, 'SELL': 5}: tổng 19, khớp COUNTS te=19. side là từ đầy đủ (BUY/SELL), không phải B/S.
- SESSIONS {'tradingSessionId=40': 38}: tổng 38, không khớp COUNTS te=19. Bất nhất: có thể double-count (mỗi frame te có thể được đếm nhiều lần qua reconnect/retry) hoặc sample khác. Không đủ đơn độc làm bằng chứng đóng O1 của subq-oc (O1 yêu cầu mapping tradingSessionId 10/30/40/80/99 và side rỗng HALT/CLOSED; probe chỉ thấy session 40 trong 120s, không thấy ATO/ATC/HALT/CLOSED).
- SAMPLE_KEYS: te có side + tradingSessionId (+ các field khác); t không có side; q có bid/offer. Nhất quán với code mapping (normalize_tick_side + session id string).

Kết luận độc lập: probe evidence đủ để xác nhận trade_extra bao phủ trade (1:1) và side là từ đầy đủ; chưa đủ để xác nhận đầy đủ mapping session (chỉ thấy session 40) và side rỗng HALT/CLOSED. Code mapping đã được unit test (test_string_session_id_maps_normal_match, test_time_fallback_ato_window_unknown) khóa. Probe evidence là bổ sung, không phải bằng chứng duy nhất.

## 4. Non-blocking CHƯA CHẠY (không chặn merge)

- Deploy + beat reconcile + live verify trong phiên: LLEN realtime_stream, bridge consumer, frames_trade, IntradayTick source=dnse_ws tăng. Lý do: worker không deploy.
- Soak/gap catchup live, probe unit subscriptions_max: ngoài scope live-fix-3.

## 5. Kết luận

Delta không đổi logic; targeted 44/44 pass; mutation bắt được; probe evidence có một bất nhất nhỏ (SESSIONS 38 vs te 19) nên không đủ đơn độc đóng O1, nhưng code mapping đã được unit test khóa. AGREE (with reservation R1).

---
*Auditor: opencode-go/beam-contributor#max · B8 delta (live-fix-3) independent · không đọc verdict B8 r3 slot kia trước khi chốt.*
