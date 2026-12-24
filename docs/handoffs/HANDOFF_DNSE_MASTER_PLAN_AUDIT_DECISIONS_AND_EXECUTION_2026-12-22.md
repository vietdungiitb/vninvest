# THẨM ĐỊNH ĐỘC LẬP, PHÁN QUYẾT CHUYÊN MÔN & BÀN GIAO THỰC THI — MASTER PLAN DNSE-PRIMARY (2026-12-22)

> **Vai trò:** Chuyên gia Đánh giá & Thẩm định Dự án Độc lập (thay mặt Owner chốt toàn bộ quyết định chuyên môn, phản biện độc lập, và ban hành hướng dẫn thực thi cho đội code).
> **Phán quyết tổng:** **TẠM DỪNG ĐÓNG MASTER PLAN — NGHIỆM THU CÓ ĐIỀU KIỆN (`CONDITIONAL ACCEPTANCE / HOLD CLOSEOUT`)**. **Chưa commit** `docs/handoffs/MASTER_PLAN_FINAL_REPORT_2026-12-22.md` lên `dev` cho tới khi Slice P0 (`DNSE-WS-PROVENANCE-FIX-1222`) sửa xong lỗi **CRITICAL** trong PR #747 (`live-fix-2`) và xác minh live trong phiên giao dịch.
> **Tài liệu & baseline được thẩm định (kiểm chứng trực tiếp `2026-12-22`):**
> - Báo cáo nháp: `docs/handoffs/MASTER_PLAN_FINAL_REPORT_2026-12-22.md` (111 dòng, untracked trên checkout chính `feat/r2-backup-20261221` @ `b09526a0c`).
> - Repo `vninvest`: `origin/dev` @ `57cd89f64` (chuỗi PR #735–#747), `docs/CODE_CHANGE_AUDIT_LEDGER.md` (Entry 768–780), `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` (rev2).
> - Repo `vnbroker`: `origin/main` @ `c33dabb` (PR #11, Release `v3.12.0`); checkout local đang ở nhánh cũ `feat/VNBROKER-COORD-PORT-1203` @ `cc87cb5` (`v3.11.0`).
> - Repo `vninvestcharts-widget`: `src/widget/adapters/alertStreamClient.ts`, `VNInvestWebSocketClient.ts`, `depthChartClient.ts`.

---

## 0. Đối chiếu Sự thật Hiện trường (SSOT Reality Check)

| Hạng mục / Repo | Báo cáo nháp / Handoff nêu | Sự thật kiểm chứng trực tiếp (`2026-12-22`) | Hệ quả chỉ đạo |
|---|---|---|---|
| **`vninvest` Git & PR chain** | Chuỗi `PR #735→#747` liền mạch; file báo cáo untracked trong checkout chính | `origin/dev` @ `57cd89f64` chứa đủ #735–#747, **nhưng báo cáo bỏ sót PR #746** (`1d8f96ba2`: sửa bridge expiry + frame mapping + S9 queue passthrough). Checkout chính đang đứng ở nhánh khác `feat/r2-backup-20261221` @ `b09526a0c` (chưa chứa #745–#747). | Mọi slice mới BẮT BUỘC rẽ worktree sạch từ `origin/dev`, KHÔNG đụng checkout chính. Cập nhật bổ sung PR #746 vào báo cáo khi closeout. |
| **`vnbroker` (`origin/main`)** | PR #11 đã merge, Release `v3.12.0`, PyPI `3.12.0` | `origin/main` @ `c33dabb` đúng là PR #11 (`VNBROKER-HARDEN-0120`); `ws_channels.py` map `trade→tick`, `quote→top_price`, `ws_dispatch.py` queue bounded `1000`, `websocket.py:490-530` enforce pong deadline & reconnect khi `connection_expired`. Checkout local đang ở nhánh cũ `feat/VNBROKER-COORD-PORT-1203` @ `cc87cb5` (`3.11.0`, có `M .opencode/skills/workflow-dev-loop/SKILL.md`). | Không sửa `vnbroker` trong các slice còn lại. Nếu làm việc trên `vnbroker` sau này phải đồng bộ lại từ `origin/main`. |
| **`vninvestcharts-widget`** | Widget cần slice FE ticket-only; depth đòi `{price, size}` | `VNInvestWebSocketClient.ts:196-205` **đã ticket-only** (tắt `wsTicketEnabled` là không nối WS, không còn `?token=`). Chỉ còn `src/widget/adapters/alertStreamClient.ts:10,41` cho phép `kind: "token"`. `depthChartClient.ts:17-37` đòi level `{price: number, size: number}` — khớp chính xác output `{price, volume, size}` của `market_serving/depth_source.py:130`. | Mở slice nhỏ `WIDGET-SSE-TICKET-ONLY-1222` (chỉ bó hẹp ở `alertStreamClient.ts` + test); không đụng `engine`. |
| **`vninvest` Web & Mobile** | Chờ widget/mobile chuyển ticket-only | `packages/web` (`useRealtimeFeedCore.js:24-45`, `fetchStreamTicket.ts:10`) **đã ticket-only** cho WS & SSE (`?token=` chỉ còn trên route auth email/reset password). **`packages/mobile/src/services/realtime.ts:19` + `packages/mobile/src/screens/WhaleScreen.tsx:223` vẫn nối `?token=${accessToken}`**. | Mở slice song song `MOBILE-WS-TICKET-1222` trong `vninvest`. |
| **Docker Compose env passthrough** | S5b compose passthrough `CORE_PAT_PEPPER_PREVIOUS` & `WS_ALLOW_QUERY_TOKEN_COMPAT` đã xong | `docker-compose.prod.yml` có đủ `CORE_PAT_PEPPER_PREVIOUS` (5 service), `WS_ALLOW_QUERY_TOKEN_COMPAT` (`core-api`), và queue passthrough S9 (`realtime_catchup`, `backfill_bulk`, `screener`, `webhooks_queue`). **NHƯNG THIẾU HOÀN TOÀN** `DEPTH_CHART_WS_ENABLED`, `DEPTH_CHART_STALE_SECONDS` (`core-api`) và `QUEUE_ROUTING_SPLIT_ENABLED` (5 service core) ở cả `docker-compose.prod.yml` lẫn `docker-compose.staging.yml`. | Lặp lại đúng bẫy env S3/S5b (`Bài học #5`). S7 AC9 **chưa thể bật qua env file** nếu chưa thêm passthrough ở Slice P0. |
| **`docs/CODE_CHANGE_AUDIT_LEDGER.md`** | Entry 768–780 ghi liền mạch mỗi slice một mục | Hỏng đánh số & thứ tự: **2 lần `## Entry 780`** (live-fix-2 và live-fix-1), **2 lần `## Entry 776`** (một bản kẹp giữa hai Entry 780!), và **`## Entry 766`** bị chèn nhầm giữa Entry 773 và Entry 772. | Sửa thứ tự & đánh số sạch trong PR closeout cuối cùng (Slice 5). |

## 1. Phản biện Độc lập — 8 Sai lệch & Lỗ hổng Phát hiện (`CONTRA-1..CONTRA-8`)

| Mã | Mức độ | Tóm tắt sai lệch / lỗ hổng | Bằng chứng kiểm chứng (`file:line` / commit) | Phán quyết |
|---|---|---|---|---|
| **`CONTRA-1`** | **CRITICAL (P0)** | PR #747 (`live-fix-2`, commit `7efa89efb`) **giả mạo `source='dnse_ws'`** tại đường **REST cache-miss** (`_publish_intraday_stream`), phá vỡ dedup nội dung REST và làm **mất giá trị bằng chứng** "2.585 tick `dnse_ws` vào DB ngày 22/12". | `vnbroker_adapter.py:263-290,1521-1532`, `dnse_ws_stream.py:567-605,709`, `gates.md` live-fix-2 | **CHẶN ĐÓNG MASTER PLAN** cho tới khi Slice P0 sửa xong & verify live lại (xem phân tích sâu ngay dưới). |
| **`CONTRA-2`** | **HIGH (P1)** | Thiếu compose passthrough cho `DEPTH_CHART_WS_ENABLED`, `DEPTH_CHART_STALE_SECONDS` (`core-api`) và `QUEUE_ROUTING_SPLIT_ENABLED` (5 service core) → không bật/rollback an toàn bằng env file được. | `docker-compose.prod.yml` & `docker-compose.staging.yml` (0 hit cho cả 3 biến), `settings.py:100-101` | Thêm ngay trong Slice P0 (`DNSE-WS-PROVENANCE-FIX-1222`) + verify trong container. |
| **`CONTRA-3`** | **HIGH (P1)** | Allowlist S9 (49 task ở lại default `celery`) giữ lại cả **25 task nặng** bulk/rebase/all-symbols/materialization/parity/db-backup/broker-sync, trong đó có **12 task đang được Celery Beat lập lịch định kỳ** (tổng 14 task `IN_BEAT` trong 49 task) — làm đói email/billing giao dịch và vượt mặt `BULK_GUARD_QUEUES`. | `vninvest_core/queue_allowlist.py`, `docs/evidence/backpressure-obs-0122/allowlist-default-celery.json`, `service_ops/backpressure.py:11` | **Phê chuẩn một phần (`DEC-01`):** giữ 24 task nhẹ trên `celery`, **từ chối & chuyển queue 25 task** ở Slice 3. |
| **`CONTRA-4`** | **HIGH (P1)** | Tên key Redis telemetry S5b ghi **sai** trong handoff S5b (`core:1:metrics:provider:*:auth_method:{token\|ticket}:{YYYYMMDD}`), biến `WS_AUTH_DAILY_MIN_SUCCESS` **chưa tồn tại trong code BE**, và `pepper-rotation-runbook.md` thiếu script kiểm AC4 7 ngày. | `identity_access/ws_auth_metrics.py:45` (key thật: `metrics:ws_auth:{ws\|sse}:method:{ticket\|token}:{YYYYMMDD}` → prefix `core:1:`), grep `WS_AUTH_DAILY_MIN_SUCCESS` = 0 hit trong code | Chốt ngưỡng (`DEC-03`) và bổ sung script AC4 đúng key thật vào runbook ở Slice 5. |
| **`CONTRA-5`** | **HIGH (P1)** | Mâu thuẫn số liệu backfill 14–18/12: báo cáo nháp ghi **14/12: 304.827 · 15/12: 294.875 · 16/12: 323.096**, còn `HANDOFF_2026-12-22_DNSE-WS-LIVE-FIX-1221.md` ghi **"`~128k/ngày 14–16`"**. Ngoài ra `facts` (`SessionFactsBucket`) và `whale` (`detect_and_store_global_whale_alerts`) cho các mã vừa bù chưa chạy. | So sánh `MASTER_PLAN_FINAL_REPORT_2026-12-22.md` §3 vs `HANDOFF_2026-12-22_DNSE-WS-LIVE-FIX-1221.md` §(a) | Đối soát 1 truy vấn SQL SSOT duy nhất + chạy bù `whale` → `facts` ở Slice 2 (`DEC-08`). |
| **`CONTRA-6`** | **MED (P2)** | Rò rỉ tên consumer trong Redis Streams group `dnse_ws_bridge` (mỗi lần bridge chạy sinh `f"{BRIDGE_CONSUMER_PREFIX}-{hostname}-{os.getpid()}"`); các AC đo lường còn treo (S1 AC10 latency p95, S6 AC5b baseline %, S3 AC2/AC12, S7 AC9). | `dnse_ws_stream.py:639`, `gates.md` S1/S6 | Ổn định tên consumer theo host (bỏ `os.getpid()` nếu cùng worker pool hoặc định kỳ dọn) + đo nốt AC10/AC2/AC12/AC9 ở Slice 2. Chấp nhận S6 AC5b thực tế (`delta=+0` ngoài phiên). |
| **`CONTRA-7`** | **MED (P2)** | `docs/CODE_CHANGE_AUDIT_LEDGER.md` trùng `Entry 780` (x2), trùng `Entry 776` (x2), và `Entry 766` bị chèn sai thứ tự giữa `773` và `772`. | `git show origin/dev:docs/CODE_CHANGE_AUDIT_LEDGER.md` | Sửa đánh số & thứ tự sạch trong Slice 5 closeout (không revert nội dung). |
| **`CONTRA-8`** | **LOW** | Hygiene nhánh checkout local (`vninvest` đứng ở `feat/r2-backup-20261221`, `vnbroker` đứng ở nhánh `3.11.0`) và báo cáo nháp bỏ sót **PR #746** (`1d8f96ba2`). | `git status -sb`, `git log --merges origin/dev` | Bổ sung PR #746 vào báo cáo khi closeout; giữ nguyên checkout chính, làm trên worktree sạch. |

### Phân tích gốc rễ `CONTRA-1` (CRITICAL): Vì sao `7efa89efb` (PR #747 `live-fix-2`) sai và làm hỏng cả hai ghế B8?

1. **Đường gọi thật:** `_publish_intraday_stream` (`market_data/vnbroker_adapter.py:263-290`) **chỉ có đúng 1 caller duy nhất** là cache-miss của REST `fetch_intraday_tape` (`:1521-1532`), lấy dữ liệu từ REST provider (VCI/KBS/DNSE), **KHÔNG phải WebSocket**. Trong khi đó WS writer `_build_stream_fields` (`dnse_ws_stream.py:876-887`) **đã có sẵn** `source='dnse_ws'` và `leader_fence` từ ngày 19/12.
2. **Ba hậu quả kỹ thuật trực tiếp:**
   - **(a) Giả mạo nguồn gốc dữ liệu (provenance forgery):** mọi tick REST (kể cả VCI/KBS REST) đi qua `fetch_intraday_tape` đều bị đóng dấu `'source': 'dnse_ws'` và mượn `dnse:ws:fence` từ Redis.
   - **(b) Phá hủy cơ chế dedup:** trong `dnse_ws_stream.py:580-595`, chỉ nhánh `source == 'dnse_ws'` dùng `dedup_key = f"ws:{symbol}:{entry_id}"` (mỗi lần `XADD` mới sinh một `entry_id` mới), còn mọi nguồn REST phải đi qua `build_rest_dedup_key(...)` + `rest_seen` (`:709`). Khi cache `intraday_tape:{SYMBOL}` (TTL 300s, `vnbroker_adapter.py:1535`) hết hạn, toàn bộ lô trade cũ bị `XADD` lại và **chèn trùng thành row mới trong `IntradayTick`**, đồng thời **không khử trùng được với tick WS thật** → làm méo khối lượng 1H, CVD và phát hiện Whale.
   - **(c) Làm vô hiệu bằng chứng nghiệm thu live 22/12:** báo cáo dẫn `2.585 tick source='dnse_ws'` trong ngày 22/12 để kết luận đường WS đã thông end-to-end, nhưng `gates.md` (live-fix-2) chính tay ghi lúc 11:49 `frames_quote=2`, **`frames_trade` rỗng**. Với tốc độ ~100 trade/lần cache-miss REST, chỉ ~26 lần gọi cache-miss là đủ tạo ra 2.585 row mang nhãn `dnse_ws` mà không cần WS nhận nổi 1 frame khớp lệnh thật nào.
3. **Vì sao hai ghế B8 (`B8-beam-livefix2.md`, `B8-iceman-livefix2.md`) kết luận sai?** Cả hai kiểm đúng rằng "XADD đã có `source` và bridge không gán fallback `rest`", nhưng **đánh giá nhầm** rằng gán nhãn `dnse_ws` lên entry REST "không gây hại consumer" — bỏ qua sự thật là `ws:{symbol}:{entry_id}` tắt hoàn toàn dedup theo nội dung giao dịch (`build_rest_dedup_key`) và biến `IntradayTick.source='dnse_ws'` thành tín hiệu giả.


## 2. Phán quyết Chuyên môn Chốt Thay mặt Owner (`DEC-01..DEC-09`)

> Chốt trọn vẹn **toàn bộ 6 điểm chờ Owner** trong báo cáo nháp và **3 quyết định phát sinh từ audit**. Đội code thực thi tự chủ theo §4 mà **không cần hỏi lại** trừ khi chạm §6 Ngưỡng leo thang.

| Mã | Mục quyết định | Phán quyết ràng buộc |
|---|---|---|
| **`DEC-01`** | Điểm #1 — Allowlist 49 task S9 | **PHÊ CHUẨN MỘT PHẦN:** duyệt **24 task** nhẹ/transactional ở lại default `celery`; **TỪ CHỐI & BẮT BUỘC CHUYỂN QUEUE 25 task** (chi tiết tại §3): `backfill_bulk` (3), `enrichment_eod` (1), `enrichment_offhours` (11), `manual_on_demand` (6), `analytics_heavy` (4). Thực hiện ở Slice 3. |
| **`DEC-02`** | Điểm #2 — Tắt `?token=` & mở slice FE/Mobile | **Giữ `WS_ALLOW_QUERY_TOKEN_COMPAT=true` hiện tại.** Phê duyệt mở ngay 2 slice song song: `MOBILE-WS-TICKET-1222` (repo `vninvest`) và `WIDGET-SSE-TICKET-ONLY-1222` (repo `vninvestcharts-widget`). **Cổng cứng 3 điều kiện (AND)** mới được đặt `false`: (1) cả 2 slice đã ship; (2) 7 ngày hợp lệ liên tiếp đều có `token == 0` trên cả `ws` và `sse` đọc bằng **key thật** `core:1:metrics:ws_auth:{ws\|sse}:method:{ticket\|token}:{YYYYMMDD}`; (3) mỗi ngày đạt đủ ngưỡng `DEC-03`. |
| **`DEC-03`** | Điểm #3 — Ngưỡng `WS_AUTH_DAILY_MIN_SUCCESS` | **Staging = `5`/ngày** (bắt buộc `ws >= 3` VÀ `sse >= 2`). **Production = `20`/ngày** (bắt buộc `ws >= 10` VÀ `sse >= 10`). Bổ sung script kiểm AC4 dùng đúng key thật vào `docs/evidence/credential-hardening-0122/pepper-rotation-runbook.md` (Slice 5). |
| **`DEC-04`** | Điểm #4 — Rotate `CORE_PAT_PEPPER` thật | **PHÊ CHUẨN rotate trên staging ngay sau khi Slice P0 pass** (độc lập, không phải chờ cửa sổ 7 ngày `?token=`). Tuân thủ nghiêm 8 bước trong `pepper-rotation-runbook.md`, soak tối thiểu 7 ngày hoặc tới khi dormant query `== 0`. Nếu còn PAT test nội bộ cũ trên staging → revoke tường minh và ghi evidence trước khi gỡ `CORE_PAT_PEPPER_PREVIOUS`. |
| **`DEC-05`** | Điểm #5 — S10 (DNSE Daily) | **CHÍNH THỨC `NO-GO` & ĐÓNG KHỎI MASTER PLAN NÀY.** Giữ nguyên chuỗi `VCI → KBS`. Chỉ mở lại dưới dạng đề xuất riêng khi đo ≥5 phiên liên tiếp thỏa đồng thời cả 3 cổng: (1) quota `dnse:ohlc` dư ≥50%; (2) parity giá với VCI sai lệch ≤0.01% trên ≥100 mã; (3) tỷ lệ lỗi VCI >5%. |
| **`DEC-06`** | Điểm #6 — S3 AC2/AC12 & S7 AC9 live | **CHỈ CHẠY SAU KHI Slice P0 + compose passthrough S7 đã deploy.** Xác minh WS thật qua `frames_trade > 0` (không dựa nhãn cũ). Sau khi AC2 chốt đơn vị & trần `subscriptions_max` thật → mở rộng `hot_symbols` từ 3 mã (`VNM,VCB,HPG`) lên **VN30 (30 mã)**. Sau khi S7 AC9 khớp `HGETALL` trong phiên và fail-closed ngoài phiên → **giữ `DEPTH_CHART_WS_ENABLED=true` trên staging**. |
| **`DEC-07`** | Audit P0 — Sửa `CONTRA-1`, `CONTRA-2`, `CONTRA-6` | Bắt buộc mở ngay **`DNSE-WS-PROVENANCE-FIX-1222`**: gỡ nhãn giả `source='dnse_ws'` tại `_publish_intraday_stream`, kiểm `build_rest_dedup_key` cho mọi tick REST, thêm log chẩn đoán `frames_skipped` có throttle, bỏ `os.getpid()` khỏi consumer name mặc định `dnse_ws_bridge` + dọn consumer chết, audit/dedup `IntradayTick` ngày 22/12, và thêm compose passthrough cho `DEPTH_CHART_WS_ENABLED`, `DEPTH_CHART_STALE_SECONDS`, `QUEUE_ROUTING_SPLIT_ENABLED`. |
| **`DEC-08`** | Audit backfill 14–18/12 (`CONTRA-5`) | Chạy 1 truy vấn SQL SSOT chốt con số duy nhất cho 14–18/12 (giải quyết lệch `304k/294k/323k` vs `~128k`); chạy bù paced `detect_and_store_global_whale_alerts` → `materialize_session_facts` cho mọi cặp `(symbol, trade_date)` còn thiếu trên `14–18/12` qua queue `analytics_heavy` / `enrichment_offhours`. |
| **`DEC-09`** | Closeout, Ledger & KBS (`CONTRA-7`, `CONTRA-8`) | Giữ nguyên trạng thái **chưa commit** `MASTER_PLAN_FINAL_REPORT_2026-12-22.md` tới khi Slice P0 + verify live WS thật đạt. Sửa `docs/CODE_CHANGE_AUDIT_LEDGER.md` (trùng `780`/`776`, lệch `766`) trong PR closeout cuối. Chấp nhận **KBS chặn IP VPS** là rủi ro vận hành bên ngoài (**KHÔNG** làm proxy theo Q4; tùy chọn ops mở ticket đề nghị KBS whitelist IP `14.225.255.47`). |

## 3. Bảng Phán quyết Chi tiết 49 Task Allowlist S9 (`DEC-01`)

> Tổng số task trong `vninvest_core/queue_allowlist.py`: **49** (`24 APPROVED` ở lại default `celery` + `25 REJECTED & RE-ROUTED` sang 5 queue chuyên biệt). Có **14 task đang được Celery Beat lập lịch định kỳ** (`[IN_BEAT]`): 2 task nhẹ ở lại `celery`, 12 task nặng/I/O/bulk chuyển queue. Mọi queue đích (`backfill_bulk`, `enrichment_eod`, `enrichment_offhours`, `manual_on_demand`, `analytics_heavy`) **đều đã được `vninvest-core-worker` lắng nghe** trong `docker-compose.prod.yml`.

### 3.1. Phê chuẩn ở lại default `celery` — 24 task (`APPROVED`)

| # | Nhóm | Task name | Beat? | Lý do giữ `celery` |
|---|---|---|---|---|
| 1 | `advertising` | `advertising.tasks.aggregate_ad_metrics` | — | Tần suất thấp, không đụng provider thị trường |
| 2 | `advertising` | `advertising.tasks.rebuild_ads_cache_index` | — | Tần suất thấp, rebuild cache ads nội bộ |
| 3 | `advisory` | `advisory.generate_advisory_task` | — | Tác vụ user on-demand |
| 4 | `advisory` | `advisory.reset_daily_token_budgets` | `IN_BEAT` | Reset DB nhẹ 1 lần/ngày |
| 5 | `commercial` | `commercial.tasks.backfill_quota_entitlements` | — | Thao tác admin thủ công nhẹ |
| 6 | `data_ingest` | `data_ingest.tasks.send_email_verification_token` | — | Email giao dịch (auth SLA cao) |
| 7 | `data_ingest` | `data_ingest.tasks.send_password_reset_email` | — | Email giao dịch (auth SLA cao) |
| 8 | `data_ingest` | `data_ingest.tasks.trigger_email_verification_flow` | — | Email giao dịch (auth SLA cao) |
| 9 | `identity` | `identity_access.email_tasks.send_invite_email` | — | Email giao dịch |
| 10 | `identity` | `identity_access.email_tasks.send_welcome_email` | — | Email giao dịch |
| 11 | `identity` | `identity_access.tasks.cleanup_old_login_attempts` | — | Dọn bảng định kỳ nhẹ |
| 12 | `identity` | `identity_access.tasks.deprovision_tenant_async` | — | Lifecycle tenant tần suất thấp |
| 13 | `identity` | `identity_access.tasks.generate_and_deliver_report` | — | Gửi báo cáo user |
| 14 | `identity` | `identity_access.tasks.process_scheduled_reports` | — | Lập lịch báo cáo user |
| 15 | `service_ops` | `service_ops.health_check_all_services` | `IN_BEAT` | Health check nhẹ, cần không bị chặn bởi bulk |
| 16 | `service_ops` | `service_ops.test_system_broker_connection_task` | — | Test kết nối thủ công nhanh |
| 17 | `support` | `support.tasks.send_ticket_email` | — | Email giao dịch support |
| 18 | `user_workspace` | `user_workspace.reconcile_all_dnse_transactions_task` | — | Hiện không trong Beat; theo dõi depth, chuyển sau nếu tăng |
| 19 | `user_workspace` | `user_workspace.reconcile_dnse_transactions_task` | — | Sync 1 user on-demand |
| 20 | `user_workspace` | `user_workspace.sync_all_dnse_balances_task` | — | Hiện không trong Beat; theo dõi depth, chuyển sau nếu tăng |
| 21 | `user_workspace` | `user_workspace.sync_broker_account_task` | — | Sync 1 user on-demand |
| 22 | `user_workspace` | `user_workspace.sync_dnse_accounts_task` | — | Sync 1 user on-demand |
| 23 | `user_workspace` | `user_workspace.sync_dnse_balances_task` | — | Sync 1 user on-demand |
| 24 | `user_workspace` | `user_workspace.test_broker_connection_task` | — | Test kết nối thủ công nhanh |

### 3.2. Từ chối & bắt buộc chuyển queue — 25 task (`REJECTED / RE-ROUTED`)

> Thực hiện trong Slice 3 (`S9-QUEUE-ALLOWLIST-REROUTE-1222`) bằng cách thêm vào `QUEUE_DOMAIN_MATRIX` trong `packages/core/backend/src/vninvest_core/queue_policy.py` (kèm `periodic_tasks` cho các mục `IN_BEAT` để `SCHEDULER_QUEUE_MAP` khớp đúng queue).

| # | Task name | Beat? | Queue đích | Domain đích trong `queue_policy.py` | Lý do bắt buộc tách |
|---|---|---|---|---|---|
| 1 | `data_ingest.tasks.import_cafef_year_paced` | — | `backfill_bulk` | `backfill_bulk_lane` | Bulk import lịch sử nhiều năm; phải chịu `BULK_GUARD_QUEUES` |
| 2 | `data_ingest.tasks.rebase_cafef_all_symbols` | `IN_BEAT` | `backfill_bulk` | `backfill_bulk_lane` | Rebase toàn universe; phải chịu `BULK_GUARD_QUEUES` |
| 3 | `service_ops.tasks.import_cafef_ohlc_task` | — | `backfill_bulk` | `backfill_bulk_lane` | Bulk import OHLC; phải chịu `BULK_GUARD_QUEUES` |
| 4 | `data_ingest.tasks.ingest_daily_prices` | `IN_BEAT` | `enrichment_eod` | `offhours_eod` | Ingest giá ngày EOD; chịu `BULK_GUARD_QUEUES` |
| 5 | `data_ingest.tasks.audit_price_integrity_nightly` | `IN_BEAT` | `enrichment_offhours` | `offhours_enrichment` | Audit toàn bảng giá ban đêm |
| 6 | `data_ingest.tasks.rebase_symbol_from_cafef` | — | `enrichment_offhours` | `offhours_enrichment` | Rebase lịch sử giá gọi provider ngoài |
| 7 | `data_ingest.tasks.reconcile_cafef_drift` | `IN_BEAT` | `enrichment_offhours` | `offhours_enrichment` | Đối soát toàn universe ngoài giờ |
| 8 | `data_ingest.tasks.sync_all_corporate_actions` | `IN_BEAT` | `enrichment_offhours` | `offhours_enrichment` | Sync corporate actions toàn universe |
| 9 | `data_ingest.tasks.sync_corporate_actions` | — | `enrichment_offhours` | `offhours_enrichment` | Gọi provider ngoài (VCI-only) |
| 10 | `market_serving.reconcile_market_data_invariants` | `IN_BEAT` | `enrichment_offhours` | `offhours_enrichment` | Đối soát invariants nặng DB |
| 11 | `market_serving.reconcile_market_data_invariants_daily` | `IN_BEAT` | `enrichment_offhours` | `offhours_enrichment` | Đối soát invariants hàng ngày nặng DB |
| 12 | `ops_audit.tasks.daily_db_backup` | `IN_BEAT` | `enrichment_offhours` | `offhours_enrichment` | Dump DB I/O nặng, có thể chặn email giao dịch |
| 13 | `signal_intelligence.tasks_parity.shadow_run_daily_parity_report` | — | `enrichment_offhours` | `offhours_enrichment` | Báo cáo parity shadow chạy nặng |
| 14 | `signal_intelligence.tasks_parity.shadow_run_parity_check_task` | — | `enrichment_offhours` | `offhours_enrichment` | Kiểm parity shadow chạy nặng |
| 15 | `user_workspace.sync_all_broker_positions_task` | `IN_BEAT` | `enrichment_offhours` | `offhours_enrichment` | Batch sync toàn bộ tài khoản broker |
| 16 | `data_ingest.tasks.run_global_market_data_planner` | — | `manual_on_demand` | `manual_operations` | Thao tác planner ops kích hoạt thủ công |
| 17 | `data_ingest.tasks.sync_market_groups` | — | `manual_on_demand` | `manual_operations` | Sync danh mục nhóm mã thủ công/ops |
| 18 | `service_ops.run_signal_session_facts_materialization` | — | `manual_on_demand` | `manual_operations` | Trigger materialization thủ công từ SOC |
| 19 | `service_ops.run_signal_unified_alert_materialization` | — | `manual_on_demand` | `manual_operations` | Trigger materialization thủ công từ SOC |
| 20 | `service_ops.run_signal_whale_materialization` | — | `manual_on_demand` | `manual_operations` | Trigger materialization thủ công từ SOC |
| 21 | `service_ops.run_signals_detection_workflow` | — | `manual_on_demand` | `manual_operations` | Trigger workflow phát hiện thủ công |
| 22 | `signal_intelligence.materializers.materialize_market_anomaly_alerts` | `IN_BEAT` | `analytics_heavy` | `analytics_heavy_lane` *(tạo mới nếu chưa có)* | Materialization tính toán nặng theo universe |
| 23 | `signal_intelligence.materializers.materialize_stale_quote_alerts` | — | `analytics_heavy` | `analytics_heavy_lane` | Quét stale quote nặng |
| 24 | `signal_intelligence.tasks.detect_and_store_global_whale_alerts` | `IN_BEAT` | `analytics_heavy` | `analytics_heavy_lane` | Quét whale nặng từ bảng tick |
| 25 | `signal_intelligence.tasks.detect_order_flow` | `IN_BEAT` | `analytics_heavy` | `analytics_heavy_lane` | Phân tích order flow nặng |

*Kiểm đếm:* `backfill_bulk` (3) + `enrichment_eod` (1) + `enrichment_offhours` (11) + `manual_on_demand` (6) + `analytics_heavy` (4) = **25 task**; + **24 task** `APPROVED` = **49 task** (khớp 100% `allowlist-default-celery.json`). *Tổng `IN_BEAT`:* `2` (giữ `celery`) + `12` (chuyển queue) = **14 task**.


## 4. Lộ trình & Hướng dẫn Thực thi Chi tiết 5 Slice (Không cần hỏi lại)

> **Quy tắc chung bắt buộc:**
> - **Mọi slice mở worktree sạch từ `origin/dev`** (`vninvest` hoặc `vninvestcharts-widget`); **TUYỆT ĐỐI KHÔNG** chạm checkout chính `vninvest` (đang ở nhánh `feat/r2-backup-20261221` @ `b09526a0c`) hay checkout `vnbroker` (đang ở nhánh cũ `3.11.0`).
> - Mọi code slice chạy **TDD fail-before** trên VPS staging `root@14.225.255.47` (image `vninvest-core-api:cutover`, DB tạm `DROP DATABASE ... WITH (FORCE)`, Redis `db15`), **B8 2 auditor độc lập**, merge qua PR (không push thẳng `dev`).
> - Mọi env mới BẮT BUỘC có passthrough `docker-compose.prod.yml` và verify trong container bằng phép đếm `SET/UNSET + len` (không in secret).

---

### Slice 1 (P0 — Làm NGAY): `DNSE-WS-PROVENANCE-FIX-1222` (repo `vninvest`)

**Mục tiêu:** Vá triệt để `CONTRA-1` (gỡ nhãn giả `dnse_ws` ở REST cache-miss), `CONTRA-2` (thêm compose passthrough còn thiếu cho S7 & S9), và `CONTRA-6` (ổn định tên consumer `dnse_ws_bridge`).

**File sửa chính xác:**
1. `packages/core/backend/src/market_data/vnbroker_adapter.py` (`:263-290` và caller `:1521-1532`):
   - Đổi chữ ký: `def _publish_intraday_stream(symbol_upper: str, trades: list[dict[str, Any]], *, source: str = 'rest') -> None:`
   - **Xóa** việc đọc `dnse:ws:fence` và **Xóa** hardcode `'source': 'dnse_ws'` trong `_publish_intraday_stream`.
   - Ghi `'source': source or 'rest'` (chuẩn hóa lowercase, **cấm** chấp nhận `'dnse_ws'` từ caller REST). Tại caller `:1532` (`fetch_intraday_tape`), truyền `source=f"rest_{str(source or 'native').lower()}"` (hoặc giữ `'rest'` nếu muốn nhãn phẳng — miễn **khác** `'dnse_ws'` để bridge `:580-595` đi vào nhánh `build_rest_dedup_key(...)` + `rest_seen`).
   - Không đụng `dnse_ws_stream.py:876-887` (`_build_stream_fields` của WS writer vốn đã đúng).
2. `packages/core/backend/src/market_data/dnse_ws_stream.py`:
   - Tại `:639`: đổi consumer name mặc định từ `f"{BRIDGE_CONSUMER_PREFIX}-{socket.gethostname()}-{os.getpid()}"` thành `f"{BRIDGE_CONSUMER_PREFIX}-{socket.gethostname()}"` (bỏ `os.getpid()` để tránh rò rỉ vô hạn consumer chết trong group `dnse_ws_bridge`; **giữ** `XAUTOCLAIM` `:659` an toàn vì bridge chạy đơn/pool theo host và mọi upsert đều idempotent qua `dedup_key`).
   - Tại `:940-946`: khi `not is_trade` → giữ `_metrics_incr(self.redis, 'core:1:metrics:dnse_ws:frames_skipped', 1)` và bổ sung log chẩn đoán có throttle (≤1 log / 60s) in danh sách key (`sorted(data.keys())`) và `msg_type` để nếu live `frames_trade` vẫn `= 0` sẽ thấy ngay cấu trúc frame thật của DNSE mà không phải đoán.
3. `packages/core/backend/src/market_data/tests/test_dnse_ws_publish_source_1222.py`:
   - **Đảo ngược assertion sai** của PR #747: khẳng định `_publish_intraday_stream` KHÔNG ghi `source='dnse_ws'`, KHÔNG ghi `leader_fence` của WS, và **hai lần gọi `XADD` giống nhau từ REST phải cho cùng `dedup_key` dạng `rest:...` và chỉ chèn đúng 1 row `IntradayTick`**.
   - Giữ test `E2E` WS writer → stream → bridge → `IntradayTick` với `source='dnse_ws'` và `dedup_key=ws:{symbol}:{id}`.
   - Thêm mutation check: tạm trả lại `'source': 'dnse_ws'` trong `_publish_intraday_stream` → test RED đúng.
4. `docker-compose.prod.yml` *(deny-list — coordinator commit)*:
   - `core-api.environment`: thêm
     - `DEPTH_CHART_WS_ENABLED: ${DEPTH_CHART_WS_ENABLED:-false}`
     - `DEPTH_CHART_STALE_SECONDS: ${DEPTH_CHART_STALE_SECONDS:-60}`
   - Cả 5 service core (`core-api`, `core-worker`, `core-worker-realtime-prefetch`, `core-worker-realtime-stream`, `core-beat`): thêm
     - `QUEUE_ROUTING_SPLIT_ENABLED: ${QUEUE_ROUTING_SPLIT_ENABLED:-true}`

**Dọn dữ liệu & consumer sau deploy (chạy trên VPS staging):**
```bash
# 1) Audit trước (read-only): kiểm số row trùng do live-fix-2 tạo ra ngày 22/12
docker exec -w /app/src vninvest-core-api python manage.py shell -c "
from django.db.models import Count
from market_data.models import IntradayTick
qs = IntradayTick.objects.filter(timestamp__date='2026-12-22', source='dnse_ws')
print('total_labeled_dnse_ws:', qs.count())
dups = qs.values('symbol','timestamp','price','volume','side','match_type').annotate(c=Count('id')).filter(c__gt=1)
print('duplicate_groups:', dups.count(), 'extra_rows:', sum(d['c']-1 for d in dups))
"
# 2) Nếu duplicate_groups > 0: xóa các row trùng giữ id nhỏ nhất, và ghi lại số lượng đã xóa vào gates.md
# 3) Đánh dấu/ghi chú trong gates.md rằng toàn bộ row dnse_ws ngày 2026-12-22 trước thời điểm deploy P0 bị ô nhiễm bởi bug PR #747 (không dùng làm bằng chứng AC3).
# 4) Dọn consumer chết trong dnse_ws_bridge (idle > 3600000ms và pending == 0)
docker exec vninvest-core-redis redis-cli -n 3 XINFO CONSUMERS vninvest:ticks:VNM dnse_ws_bridge
# Xóa từng consumer idle cũ (pending=0): redis-cli -n 3 XGROUP DELCONSUMER vninvest:ticks:<SYM> dnse_ws_bridge <consumer_name>
# 5) Verify env mới có mặt trong container (không lộ secret)
docker exec vninvest-core-api sh -c 'for v in DEPTH_CHART_WS_ENABLED DEPTH_CHART_STALE_SECONDS QUEUE_ROUTING_SPLIT_ENABLED; do echo "$v=$(printenv $v || echo UNSET)"; done'
```

**Gate nghiệm thu Slice 1:** RED → GREEN (toàn bộ `test_dnse_ws_publish_source_1222` + 92 test S3/S7 + regression 125 test) → Mutation RED đúng → B8 PASS x2 → PR merge → deploy staging exit 0 + verify env & audit SQL ở trên.

---

### Slice 2 (P1 — Trong phiên giao dịch sau khi Slice 1 deploy): `DNSE-LIVE-SOAK-AND-DEPTH-AC9-1222`

**Mục tiêu:** Thu thập bằng chứng live **sạch** cho S3 (AC2/AC3/AC12), S7 (AC9), S1 (AC10), và đóng nốt `CONTRA-5` (đối soát & bù `facts`/`whale` 14–18/12).

1. **Xác minh WS thật trong giờ khớp lệnh (`09:15–11:30` hoặc `13:00–14:45 ICT`):**
   - Reset/ghi baseline `core:1:metrics:dnse_ws:frames_trade`, `frames_quote`, `frames_skipped` trong Redis `db3` và đếm `IntradayTick(source='dnse_ws', timestamp__gt=<deploy_ts>)`.
   - Sau 10 phút trong phiên: bắt buộc `delta(frames_trade) > 0`, `delta(IntradayTick dnse_ws) > 0`, và **`duplicate_groups == 0`**. Nếu `frames_trade == 0` → đọc log throttle `frames_skipped` (từ Slice 1) và báo leo thang theo §6(1).
2. **S3 AC2 (`subscriptions_max`) & mở rộng VN30 (`DEC-06`):**
   - Probe tăng dần trên kết nối riêng/giờ phiên để chốt đơn vị & trần thật `subscriptions_max` (100 vs 200).
   - Cập nhật `extra['dnse_ws'].hot_symbols` từ 3 mã lên **VN30 (30 mã)** trong DB config; xác nhận `connections=1`, không reconnect storm, Redis memory < 512MB.
3. **S3 AC12 (soak 1 phiên trọn `09:00–15:00 ICT`):**
   - Lưu snapshot theo giờ: số row `source='dnse_ws'`, `last_frame_age_seconds`, số lần reconnect (`dnse_ws task end reason=`), `XLEN vninvest:ticks:*` (MAXLEN ~500), và queue `pending`/`lag` của `dnse_ws_bridge`.
4. **S7 AC9 (Depth Chart live & fail-closed):**
   - Set `DEPTH_CHART_WS_ENABLED=true` trong `/opt/vninvest/compose.staging.env`, recreate `core-api`, xác nhận `printenv DEPTH_CHART_WS_ENABLED` = `true`.
   - Trong phiên: so khớp trực tiếp `redis-cli -n 3 --raw HGETALL vninvest:depth:VNM` với `GET /core/v1/realtime/depth-chart/VNM/` (có PAT `market:read`): kiểm `data_quality` là `'realtime'` hoặc `'partial'`, từng level có đủ `{price, volume, size}` với `size == volume`, `spread` đúng.
   - Ngoài phiên (hoặc khi TTL 300s/stale 60s hết hạn): xác nhận trả `data_quality='unavailable'` + `bids=[]`, `asks=[]`. **Giữ `DEPTH_CHART_WS_ENABLED=true` trên staging (`DEC-06`).**
5. **S1 AC10 (đo nhanh overhead budget):**
   - Chạy micro-benchmark trên staging (100 lượt acquire Lua budget ON vs bypass local OFF) ghi p50/p95 ms vào `docs/evidence/provider-budget-0120/gates.md` (không cần sửa code nếu p95 < 5ms).
6. **Đối soát & bù enrichment 14–18/12 (`DEC-08`):**
   - Chạy 1 truy vấn SQL duy nhất group theo `(trade_date, source)` trên `IntradayTick` và `1H` bars cho `2026-12-14..2026-12-18` để chốt số SSOT (xóa mâu thuẫn `304k` vs `~128k`).
   - Liệt kê các cặp `(symbol, trade_date)` có `IntradayTick` nhưng thiếu `SessionFactsBucket` trong `14–18/12`, enqueue có nhịp (qua `analytics_heavy` / `enrichment_offhours`, không flood `celery`) chuỗi `detect_and_store_global_whale_alerts.si(...) → materialize_session_facts.si(...)`.

---

### Slice 3 (P1 — Song song với Slice 2): `S9-QUEUE-ALLOWLIST-REROUTE-1222` (repo `vninvest`)

**Mục tiêu:** Thực thi `DEC-01` — giảm allowlist `celery` từ **49 → 24 task**, tách **25 task** nặng/bulk/I/O/materialization/backup sang đúng 5 queue đã nêu tại §3.2.

**File sửa chính xác:**
1. `packages/core/backend/src/vninvest_core/queue_policy.py`:
   - Thêm 25 task tại §3.2 vào đúng `QUEUE_DOMAIN_MATRIX` (`backfill_bulk_lane`, `offhours_eod`, `offhours_enrichment`, `manual_operations`, và domain mới `analytics_heavy_lane` với `'queue': 'analytics_heavy'`).
   - Đưa đủ **12 task `IN_BEAT`** (tên periodic task lấy từ `settings.py` `CELERY_BEAT_SCHEDULE`) vào `'periodic_tasks'` của domain tương ứng để `SCHEDULER_QUEUE_MAP` khớp chính xác queue đích.
2. `packages/core/backend/src/vninvest_core/settings.py`:
   - Kiểm mọi entry `CELERY_BEAT_SCHEDULE` thuộc 12 task trên; bảo đảm `'options': {'queue': SCHEDULER_QUEUE_MAP.get(..., '<queue_đích>')}`, không còn hardcode `'celery'`.
3. `packages/core/backend/src/vninvest_core/queue_allowlist.py`:
   - Xóa đúng 25 task đã chuyển queue; giữ lại đúng **24 task** tại §3.1.
4. `docs/evidence/backpressure-obs-0122/allowlist-default-celery.json`:
   - Cập nhật `"status": "OWNER_APPROVED"`, `"total": 24`, và thêm ghi chú tham chiếu `DEC-01`.
5. `packages/core/backend/src/vninvest_core/tests/test_queue_classification.py`:
   - Khóa cứng assert: `0 UNCLASSIFIED`, `len(DEFAULT_QUEUE_ALLOWLIST) == 24`, từng task trong 25 task §3.2 resolve qua `celery_app.amqp.router.route` ra đúng queue đích.

**Verify sau deploy:** kiểm `vninvest-core-worker` consume đủ `backfill_bulk,enrichment_eod,enrichment_offhours,manual_on_demand,analytics_heavy`; kiểm `LLEN` các queue sau 1 chu kỳ beat; kiểm `celery` chỉ còn task nhẹ/transactional.

---

### Slice 4 (P1/P2 — Chạy song song 2 repo): `MOBILE-WS-TICKET-1222` & `WIDGET-SSE-TICKET-ONLY-1222`

1. **`MOBILE-WS-TICKET-1222` (repo `vninvest`):**
   - `packages/mobile/src/services/realtime.ts`: thêm `fetchWsTicket(accessToken, apiBase)` gọi `POST /core/v1/auth/ws-ticket/` với `Authorization: Bearer ${accessToken}` (fail-closed trả `null`); đổi `buildRealtimeWebSocketUrl` nhận `ticket` và trả `${wsBase}/ws/realtime/?ticket=${encodeURIComponent(ticket)}` (bỏ `?token=`).
   - `packages/mobile/src/screens/WhaleScreen.tsx:223`: lấy `ticket` trước khi `new WebSocket(...)`; nếu không lấy được ticket thì không mở socket (fail-closed, backoff retry).
   - Viết unit test khẳng định URL không bao giờ chứa `token=` và không mở WS khi ticket `null`.
2. **`WIDGET-SSE-TICKET-ONLY-1222` (repo `vninvestcharts-widget`, public widget — 0 thay đổi `engine`):**
   - `src/widget/adapters/alertStreamClient.ts`: thu hẹp `export type StreamCredential = { kind: "ticket"; value: string } | null;` và bỏ nhánh `token` tại `:41` (nếu runtime caller truyền `kind !== "ticket"` → fail-closed trả `null`).
   - `src/widget/adapters/__tests__/alertStreamClient.test.ts`: cập nhật test thay `kind: "token"` bằng test fail-closed khẳng định `kind: "token"` trả `null` và không gọi `openEventSource`.
   - Gate bắt buộc repo widget: `npm run type-check && npm run test && npm run audit:fat-files` + B8 + PR merge.

---

### Slice 5 (P2 — Ops Security & Đóng Master Plan Chính thức): `S5B-OPS-AND-MASTER-CLOSEOUT-1222` (repo `vninvest`)

1. **Sửa `docs/evidence/credential-hardening-0122/pepper-rotation-runbook.md` (`DEC-03`, `CONTRA-4`):**
   - Ghi rõ ngưỡng chính thức: **staging `ws>=3, sse>=2` (tổng `>=5`/ngày)**; **prod `ws>=10, sse>=10` (tổng `>=20`/ngày)**.
   - Thêm snippet kiểm AC4 7 ngày liên tiếp dùng đúng key thật `core:1:metrics:ws_auth:{ws|sse}:method:{ticket|token}:{YYYYMMDD}` (TTL 14 ngày):
     ```bash
     docker exec vninvest-core-redis sh -c '
     for d in $(seq 0 6); do
       DAY=$(date -u -d "-$d day" +%Y%m%d)
       WT=$(redis-cli -n 3 GET "core:1:metrics:ws_auth:ws:method:ticket:$DAY" || true)
       WK=$(redis-cli -n 3 GET "core:1:metrics:ws_auth:ws:method:token:$DAY" || true)
       ST=$(redis-cli -n 3 GET "core:1:metrics:ws_auth:sse:method:ticket:$DAY" || true)
       SK=$(redis-cli -n 3 GET "core:1:metrics:ws_auth:sse:method:token:$DAY" || true)
       echo "$DAY ws(ticket=${WT:-0},token=${WK:-0}) sse(ticket=${ST:-0},token=${SK:-0})"
     done'
     ```
     *(Lưu ý: timezone key trong `ws_auth_metrics.py` là `timezone.localdate()` = `Asia/Ho_Chi_Minh`; chạy kèm `TZ=Asia/Ho_Chi_Minh` để khớp ngày ICT.)*
2. **Rotate `CORE_PAT_PEPPER` trên staging (`DEC-04`):** chạy đúng 8 bước trong runbook ngay sau khi Slice 1 pass. Sau soak ≥7 ngày (hoặc khi đã revoke PAT test cũ và dormant count == `0`), gỡ `CORE_PAT_PEPPER_PREVIOUS` và verify `len(_pat_peppers()) == 1`.
3. **Tắt `?token=` (CHỈ khi đủ 3 cổng AND của `DEC-02`):** set `WS_ALLOW_QUERY_TOKEN_COMPAT=false` trong `/opt/vninvest/compose.staging.env`, recreate `core-api`, verify handshake `?token=` bị từ chối (`401`/`403`) và `?ticket=` vẫn thông (`200`/`101`).
4. **Sửa `docs/CODE_CHANGE_AUDIT_LEDGER.md` (`CONTRA-7`):** sắp xếp lại đúng thứ tự giảm dần, khử trùng lặp hai mục `Entry 780` (`live-fix-1` → `Entry 780`, `live-fix-2` → `Entry 781`), gộp/khử trùng hai bản `Entry 776`, đưa `Entry 766` về đúng vị trí giữa `767` và `765`, và ghi thêm entry cho Slice 1–5.
5. **Cập nhật & commit báo cáo tổng kết chính thức:**
   - Cập nhật `docs/handoffs/MASTER_PLAN_FINAL_REPORT_2026-12-22.md` bổ sung PR #746, kết quả Slice 1–4, số liệu backfill 14–18/12 SSOT duy nhất, trạng thái S10=`NO-GO` chính thức, và liên kết tới tài liệu thẩm định này.
   - Commit cả 2 file (`MASTER_PLAN_FINAL_REPORT_2026-12-22.md` + `HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md`) + ledger fix qua PR sạch từ `origin/dev`, đóng toàn bộ CAS claims liên quan.


## 5. Điều kiện Đóng Master Plan Chính thức (Definition of Done)

Master Plan DNSE-Primary chỉ được tuyên bố **`CLOSED`** khi **toàn bộ 7/7 điều kiện** dưới đây đều `PASS` có bằng chứng đối chứng:

- [ ] **1. Provenance & Dedup sạch (`Slice 1`):** `_publish_intraday_stream` không còn gán nhãn giả `source='dnse_ws'`; test đảo ngược & mutation pass; `docker-compose.prod.yml` đã có đủ passthrough cho `DEPTH_CHART_WS_ENABLED`, `DEPTH_CHART_STALE_SECONDS`, `QUEUE_ROUTING_SPLIT_ENABLED` và verify trong container; `IntradayTick` ngày `2026-12-22` đã audit/dedup và consumer chết trong `dnse_ws_bridge` đã dọn sạch.
- [ ] **2. WS Live thật & Soak (`Slice 2`):** Trong giờ khớp lệnh sau khi Slice 1 deploy, `delta(frames_trade) > 0`, `IntradayTick(source='dnse_ws')` tăng thật với `duplicate_groups == 0`, S3 AC2 chốt `subscriptions_max` + mở rộng `hot_symbols` lên VN30, S3 AC12 soak trọn 1 phiên `09:00–15:00 ICT`.
- [ ] **3. Depth Chart AC9 (`Slice 2`):** `DEPTH_CHART_WS_ENABLED=true` trên staging; trong phiên trả `realtime`/`partial` khớp `HGETALL vninvest:depth:VNM` (đủ `{price, volume, size}`); ngoài phiên trả `unavailable`.
- [ ] **4. Backfill 14–18/12 SSOT & Enrichment (`Slice 2`):** Một bảng SQL duy nhất chốt số liệu `14–18/12` (giải quyết lệch `304k` vs `~128k`); `whale` + `SessionFactsBucket` đã bù đủ cho các cặp có tick.
- [ ] **5. Queue Allowlist S9 (`Slice 3`):** `DEFAULT_QUEUE_ALLOWLIST` còn đúng **24 task** (`OWNER_APPROVED`), **25 task** đã chuyển sang đúng 5 queue §3.2, `0 UNCLASSIFIED`, đã verify consumer trên staging.
- [ ] **6. Auth Hardening S5b (`Slice 4 & 5`):** `MOBILE-WS-TICKET-1222` và `WIDGET-SSE-TICKET-ONLY-1222` đã ship; staging đã rotate `CORE_PAT_PEPPER` (gỡ `PREVIOUS` khi dormant `== 0`, `len(_pat_peppers()) == 1`); `WS_ALLOW_QUERY_TOKEN_COMPAT=false` sau 7 ngày hợp lệ liên tiếp `token == 0` với ngưỡng `DEC-03`.
- [ ] **7. Ledger & Closeout PR (`Slice 5`):** `docs/CODE_CHANGE_AUDIT_LEDGER.md` đã sửa hết trùng/lệch (`780`/`776`/`766`); `MASTER_PLAN_FINAL_REPORT_2026-12-22.md` (đã cập nhật PR #746, S10=`NO-GO`, số liệu cuối) và tài liệu thẩm định này đã merge vào `origin/dev` qua PR sạch.


## 6. Ngưỡng Leo thang (Chỉ hỏi lại Owner khi chạm đúng 1 trong 4 điều kiện sau)

1. Sau khi Slice 1 deploy, trong giờ khớp lệnh liên tục mà `delta(frames_trade)` vẫn `= 0` (kể cả sau khi đọc log throttle `frames_skipped`), hoặc DNSE WS trả lỗi auth/quota chặn toàn bộ subscription.
2. Phát hiện consumer bên ngoài (partner B2B hoặc app mobile phiên bản cũ ngoài repo) vẫn gọi `?token=` sau khi đã ship xong cả hai slice của Slice 4.
3. Truy vấn dormant PAT (bước 7 `pepper-rotation-runbook.md`) trả `> 0` đối với **PAT sản xuất/khách hàng thật** (không phải PAT test nội bộ trên staging).
4. Phát sinh sự cố hạ tầng VPS / nguy cơ mất dữ liệu DB, hoặc xuất hiện nhu cầu mua thêm gói DNSE có chi phí (`Q3`).

---
*Ban hành ngày `2026-12-22` bởi Thẩm định Độc lập thay mặt Owner. Mọi nội dung dựa trên kiểm chứng trực tiếp `origin/dev` (`vninvest` @ `57cd89f64`), `origin/main` (`vnbroker` @ `c33dabb`), và `vninvestcharts-widget` tại cùng thời điểm.*

