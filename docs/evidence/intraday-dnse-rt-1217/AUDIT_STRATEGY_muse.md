# AUDIT KẾ HOẠCH CHIẾN LƯỢC DNSE-PRIMARY — GHẾ AUDITOR 2 (muse)

auditor: opencode/muse-ember-1.1-free#max (slot opencode) | coordinator: opencode-go/muse-ember-1.1-free | planner: opencode-go/beam-contributor#max | coder dự kiến: opencode-go/iceman-contributor-free (highest-variant: none-available) | auditor ghế 1: opencode-go/subq-savant-1.4-free#max
Độc lập theo provider/slot (Owner directive 2026-12-16): auditor ghế 2 khác provider với coordinator/planner/coder/ghế 1, cùng họ muse-ember với coordinator nhưng khác slot — chấp nhận theo rule mới, ghi rõ tại đây.

- Đối tượng audit: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md` @ `78c061d9206eabd90360a332b25b8819e57fcd70`
- HEAD tại thời điểm audit: `78c061d9206eabd90360a332b25b8819e57fcd70` (khớp đối tượng chỉ định, branch `feat/intraday-dnse-rt-1217`, worktree sạch trước audit)
- Ngày audit: 2026-12-17 · Chế độ: chỉ đọc + viết verdict này, không sửa plan/source
- Trọng tâm được giao: rủi ro vận hành, khả thi thi hành, cổng kiểm, bài học (5 câu hỏi trong brief)

## Verdict: NEED_REVISION

Hướng chiến lược (DNSE-primary + đo → budget → circuit → WS → routing → credential) là đúng và phần lớn citation kỹ thuật của plan đã được tự kiểm chứng là chính xác (xem bảng đối chiếu). Tuy nhiên plan chưa thi hành được ở dạng hiện tại vì 4 lý do vận hành lớn:

1. S0 không đo được như đã scope (cấm sửa runtime nhưng không có dữ liệu production theo domain để đo).
2. Mục NGAY §5 khuyến nghị enqueue backfill + xả backlog khi chưa kiểm tra job đang chạy, mâu thuẫn với chính cảnh báo §6.1 của plan.
3. S6 mô tả lại một session gate ĐÃ CÓ mặc định như là việc tương lai; phần việc thật còn lại không được xác định.
4. §6 thiếu các rủi ro quyết định độ tin cậy của S3/S1 (mất dữ liệu lúc reconnect, head-of-line giữa backfill và realtime, quota theo key hay theo tài khoản, subscriber trùng).

8 objection O1-O8 dưới đây kèm file:line; sửa xong các mục MAJOR thì plan đủ điều kiện PASS (không cần đổi hướng).

## Bảng đối chiếu: khẳng định của plan ↔ code thật (tự đọc)

Plan viết tắt: `P` = DNSE_PRIMARY_STRATEGY_PLAN.md. Đường dẫn code rút gọn: `adapter` = `packages/core/backend/src/market_data/vnbroker_adapter.py`.

| # | Plan khẳng định | Bằng chứng tự đọc | Kết luận |
|---|---|---|---|
| 1 | DNSE daily hard-disabled (P:37) | `adapter:34-37` allowed=(VCI,KBS) + warn code; `adapter:368-398` DNSE → `''`/fallback VCI | ĐÚNG nội dung (plan trích 33-35,375-390, lệch vài dòng) |
| 2 | Price board chỉ VCI/KBS, override VCI (P:41) | `adapter:661-674` | ĐÚNG |
| 3 | "DNSE fetch_multiple max_concurrency=8" (P:41) | `adapter:700-709` — 8 là tham số adapter truyền vào | GÁN NHẦM thuộc tính: không phải của DNSE lib |
| 4 | Depth chưa có, trả rỗng (P:42) | `market_serving/native_views.py:967` class, `:986` note `orderbook_not_available` | ĐÚNG |
| 5 | Intraday bỏ qua SOC preferred (P:187) | `adapter:235-236` chỉ đọc `VnbrokerRuntimeConfig.data_source`; SOC preferred chỉ áp ở `adapter:325-332` (đường resolve khác) | ĐÚNG |
| 6 | Intraday + DNSE tape không ghi health (P:93) | `record_provider_*` chỉ ở `adapter:551-554` (realtime price), `:719-747` (price board), `:853-887` (daily); `_fetch_intraday_frame` `adapter:240-253` chỉ warm-circuit; `fetch_intraday_tape_history` `adapter:1210-1367` không record | ĐÚNG |
| 7 | Company chỉ dùng 4 method (P:46) | `adapter:1379-1436` overview/officers/shareholders/events | ĐÚNG |
| 8 | `?token=` compat cạnh `?ticket=` (P:122,129) | `identity_access/ws_ticket.py:7,78-93,107` | ĐÚNG |
| 9 | SOC rpm/burst không có consumer runtime (P:79) | Default 60/10 ở `service_ops/domain_configs/vnbroker.py:147-148` và `market_data/vnbroker_provider_health.py:57-58`; grep toàn src: không consumer throttle nào đọc hai field này (health chỉ đọc `circuit_*` ở `vnbroker_provider_health.py:153,196-198,220-224`) | ĐÚNG về bản chất |
| 10 | Session gate là việc của S6 (P:201) | ĐÃ CÓ: `market_serving/realtime_prefetch.py:68` `DEFAULT_SESSION_ONLY=True`, `:69-71` T2-T6 08:30-15:30, `:138-166` `_in_trading_session()`, `:366-377` scheduler skip ngoài phiên; beat 3s ở `vninvest_core/settings.py:685-690` | SAI hiện trạng — xem O3 |
| 11 | VNM 2026-12-15 → 2.628 ticks (P:39, P:236) | Đường fetch tồn tại thật: `data_ingest/tasks.py:2666-2827`, `adapter:1210-1367` | CHƯA XÁC MINH độc lập; nhãn không nhất quán giữa P:39 và P:236 — xem O8 |
| 12 | Queue backlog ≈46k/6k/15k (P:135,237) | Không có nguồn số trong repo; plan tự ghi CHƯA XÁC MINH | Nhãn trung thực; vấn đề là §5 vẫn ra lệnh drain theo số chưa xác minh — xem O2 |

## Objection O1 (MAJOR — khả thi S0): scope cấm sửa runtime nhưng không có dữ liệu production để đo

- Plan: P:159-162 — S0 đo "req/h theo provider/domain, latency p50/p95, WS reconnect, quota headers" với SCOPE "scripts đo (không source runtime)".
- Bằng chứng: `VnbrokerProviderHealth` (`market_data/models.py:618-641`) chỉ có counter cộng dồn theo provider, `latency_ms` là giá trị lần gọi cuối (ghi đè, `vnbroker_provider_health.py:137-138`) — không dimension domain, không time-series, không suy được req/h lịch sử. Hai domain S0 cần nhất (intraday realtime, DNSE history) lại không ghi health (dòng 6 bảng trên). Benchmark có sẵn (`market_data/vnbroker_benchmark.py`) plan không nhắc tới: mặc định loại DNSE (`:18`, DNSE chỉ vào nếu truyền params `:20`), chỉ đo synthetic `fetch_price_board_snapshot` 1 symbol (`:89`), và p50/p95 tính theo độ trễ cả batch-run chứ không phải per-request (`:144-157`) — dùng nguyên xi sẽ cho số latency sai nghĩa. Quota headers: không code path nào trong adapter bắt header (vd `_fetch_dnse_raw_trades` `adapter:1186-1206` chỉ lấy body); WS stability: chưa có subscriber nào để đo trước S3.
- Hệ quả: AC S0 ("có bảng số liệu kèm lệnh tái hiện" P:161) không đạt được cho domain intraday/backfill nếu giữ nguyên scope. Đây cũng chính là bẫy L-V01 (số của script tự viết không control vẫn trông hợp lý).
- Sửa cần: hoặc mở S0-prep cho phép instrumentation tối thiểu (ghi health cho intraday/DNSE-tape + counter theo cửa sổ thời gian), hoặc re-scope AC thành "synthetic capacity probe" dùng benchmark (sửa latency per-request, thêm DNSE, ghi rõ số là capacity không phải production load) + ghi instrumentation vào S1. Planner đóng ở bản plan sửa.

## Objection O2 (MAJOR — an toàn §5 NGAY): enqueue backfill/xả backlog khi chưa kiểm tra job đang chạy; tự mâu thuẫn §6.1

- Plan: P:236-237 khuyến nghị chạy ngay backfill gap 04/12-16/12 + xả queue backlog manual_on_demand → eod → offhours; chính plan P:246 (rủi ro 1) lại cảnh báo DNSE quota ngày 403 nếu backfill lớn không budget, "phải S1 trước scale". Hai chỉ thị không có cầu nối: §5 không nói trần nào được phép chạy trước S1, trần nào phải chờ.
- Plan không nhắc brief vận hành hiện có "backfill 711 cặp đang chạy" và không có bước kiểm tra in-flight nào trước khi enqueue thêm (Celery active/reserved, task trùng symbol+date). Auditor không truy cập được staging để xác minh con số 711 — ghi CHƯA XÁC MINH phía auditor; nhưng dù con số đúng hay sai, việc thiếu bước kiểm tra in-flight là lỗi của plan.
- Hậu quả trùng lặp đo được từ code: presence check (`data_ingest/tasks.py:2729-2758`) chỉ skip khi đã full-coverage; cặp partial/uncovered thì hai task trùng cùng fetch DNSE (quota gấp đôi), cùng purge `vnbroker_intraday` (`tasks.py:2797`), và mỗi task queue thêm một enrichment chain whale→session-facts→bars (`tasks.py:2817-2821`). Task cũng không có lock theo (symbol, date). Với `force=True` (`tasks.py:2798-2799`) task trùng còn xóa `dnse_system` của nhau.
- Plan bỏ qua các van thắt lưu lượng ĐÃ CÓ: Celery `rate_limit='20/m'` cho backfill (`tasks.py:2635,2662`), retry khi rate-limit 5/10/20 phút (`tasks.py:2766-2774`), và đường enqueue an toàn `SystemBackfillTriggerView` có anti-join missing-only + dry_run (`data_ingest/views.py:466-526`). Một (symbol,date) backfill cũng tốn nhiều request phân trang (`adapter:1185-1206`, tối đa 500 trang × 1000) — §5 không lượng hóa request/đơn vị backfill nên không ước được thời gian/quota.
- Sửa cần: §5 thêm precondition kiểm tra in-flight bằng lệnh cụ thể, cấm enqueue trùng (symbol, date) đang chạy, bắt buộc đi qua `missing_only` + `dry_run` trước khi enqueue thật, tách rõ phần chạy dưới trần 20/m hiện hữu được phép làm ngay vs phần phải chờ S1 (waiver ghi lý do). Coordinator đóng quyết định trần.

## Objection O3 (MAJOR — S6 chẩn đoán sai hiện trạng + thiếu AC freshness): session gate đã có mặc định

- Plan: P:201,203 đặt "session gate (chỉ fetch trong phiên)" và AC "outside session no full-universe fetch" như việc tương lai của S6.
- Bằng chứng: gate đã chạy mặc định — `realtime_prefetch.py:68` `DEFAULT_SESSION_ONLY=True`; khung T2-T6 08:30-15:30 ICT (`:69-71`); `_in_trading_session()` (`:138-166`, fail-open khi check lỗi ở `:164-166`); scheduler skip ngoài phiên (`:366-377`); dedup chống burst backlog (`:53-59`). Rollback của S6 cũng đã là một env flag (`TICKER_PREFETCH_SESSION_ONLY`, `:146-152`) chứ không phải "restore schedule" mơ hồ như P:204.
- Phần việc thật còn lại của S6 chưa được plan xác định: path nào ngoài prefetch còn polling ngoài phiên? "dedup price board" cụ thể ở đâu khi batch đã là một `fetch_multiple` (`adapter:702-709`)? Không có inventory này thì S6 dễ làm trùng việc đã xong và bỏ sót nguồn đốt quota thật.
- AC freshness thiếu: siết gate thêm có thể làm stale dữ liệu EOD (foreign/index công bố sau 15:30, job offhours ở P:237) — AC hiện tại chỉ đo "không fetch" và "req/h giảm" (P:203), chiều ngược không được đo.
- Sửa cần: S6 mở đầu bằng inventory các fetch path ngoài phiên còn lại kèm file:line; AC thêm freshness từng dataset (thời điểm dữ liệu EOD sẵn sàng); rollback ghi đúng flag env. Planner đóng.

## Objection O4 (MAJOR — rollback S5 không khớp mục tiêu): tắt `?token=` chưa có kế hoạch migration/rollback thật

- Plan: P:194-197 — mục tiêu S5 gồm "tắt `?token=`", rollback chỉ ghi "keep legacy fallback (resolver returns legacy)" — đó là rollback của resolver, không phải của việc tắt token. Hai việc khác nhau bị gộp một dòng.
- Blast radius thật: BE vẫn resolve `?token=` tại `ws_ticket.py:90-92` (và phân loại `auth_method` ở `:107` — sẵn cơ chế đếm client cũ); widget WS đã ticket-only (`vninvestcharts-widget/src/widget/adapters/VNInvestWebSocketClient.ts:109`) NHƯNG widget SSE alert-stream vẫn còn đường token (`alertStreamClient.ts:10,42-43`; test `alertStreamClient.test.ts:60-69` kỳ vọng `?token=`). Tắt compat mà không sửa đường này sẽ cắt alert-stream của widget embed.
- Pepper: `identity_access/models.py:40` default `'dev-pat-pepper-replace-in-production'`; bắt buộc env như P:129 đề xuất sẽ làm mọi PAT đã hash bằng pepper cũ trên môi trường đó vô hiệu hàng loạt — plan không có runbook reissue/dual-verify và rollback không bao phủ.
- Sửa cần: tách S5a (resolver SSOT — rollback legacy giữ nguyên) và S5b (tắt `?token=`) với các bước: đếm `auth_method=token` qua `resolve_ws_identity` (`ws_ticket.py:96-108`) tối thiểu 1 chu kỳ deploy, sửa token path ở widget alert-stream, flag bật/tắt compat, chỉ tắt khi counter = 0. Pepper rotation thành runbook riêng (coordinator chốt chấp nhận reissue hay dual-pepper). Planner sửa plan; Owner chốt timeline tắt compat.

## Objection O5 (MAJOR — rủi ro WS/reconnect vắng trong §6): mất dữ liệu gap, subscriber trùng, lựa chọn pub/sub để mở

- §6 (P:245-252) không có rủi ro reconnect: kết nối ≤8h (P:57) buộc reconnect định kỳ, ping/pong 3 phút nghĩa là hỏng kết nối có thể im lặng tới 3 phút mới phát hiện; mỗi lần reconnect tạo cửa sổ gap mà catch-up REST cho toàn bộ symbol tốn quota chưa lượng hóa, và §4.4 (P:182) chỉ có AC mơ hồ "reconnect test" + "log reconnect count", không có AC gap-backfill theo symbol hay alert heartbeat-gap.
- Lựa chọn fanout để mở "Redis pub/sub hoặc stream" (P:71): pub/sub là lossy (consumer restart là mất tick cuối), trong khi codebase đã dùng Redis Streams `xadd` maxlen 500 ở `adapter:216-226`. Tick mất thầm lặng chảy thẳng vào whale/CVD/SessionFacts (đúng chuỗi P:51) mà không lỗi nào nổ.
- Về giới hạn 10 connections/user: kiến trúc 1 subscriber tập trung (P:70) thì prefetch nhiều worker KHÔNG ăn conn (worker đọc Redis) — hướng này đúng. Nhưng plan không có cơ chế singleton/leader-lock: deploy 2 instance hoặc restart overlap (instance cũ chưa chết hẳn) sẽ đốt conn và nhân đôi stream; tổng số stream theo danh sách kênh P:60-67 cũng chưa đếm so với trần 200/connection. Rotation credential cho subscriber đang sống (P:130 nhắc "rotation có version") cũng chưa có thủ tục overlap hai key.
- Sửa cần: thêm vào §6 ba rủi ro trên; S3 thêm AC: singleton lock, bảng đếm stream, chọn Streams (không pub/sub) cho tick, gap-backfill bắt buộc sau reconnect, alert khi không có frame quá ngưỡng. Planner đóng.

## Objection O6 (MAJOR — S1 budget: thiếu priority, mặc định SOC lệch 10x, AC atomic chưa đủ)

- Lệch mặc định: SOC hiện tại 60 rpm/burst 10 (`domain_configs/vnbroker.py:147-148`) trong khi đề xuất khởi điểm DNSE 600 rpm/burst 100 (P:89). S1 wire budget vào SOC mà không có bước migrate giá trị mặc định sẽ vô ý bóp DNSE xuống 60/m; plan không nêu bước này.
- Head-of-line/priority inversion: một token bucket chung theo provider (P:82) không phân hạng — backfill bulk (§5 xả backlog) cạn bucket DNSE thì realtime REST fallback và price-board bị block theo. Plan chỉ hứa "no head-of-line blocking" ở S9 cuối cùng (P:224). Cần sub-budget/reserve cho realtime ngay trong S1 hoặc ghi rõ chấp nhận đánh đổi kèm thời hạn.
- Fail-open khi Redis lỗi (P:82,168) không có trần thay thế: đúng lúc Redis chết — cũng là lúc circuit v2 và WS fanout dựa vào Redis (P:96,71) — budget tắt im lặng thành không giới hạn. Cần fallback local limiter có trần + alert ở S1, không chờ S9.
- AC "không vượt budget trong test load" (P:168) một tiến trình không chứng minh được tính nguyên tử đa worker của token bucket trên Redis (cần thao tác nguyên tử kiểu Lua/INCR+EXPIRE an toàn và test đa tiến trình).
- Ngữ nghĩa quota theo key hay theo tài khoản: câu hỏi Owner Q1 (P:255) ngầm giả định tách key có thể tăng headroom; plan không xác minh quota DNSE tính theo api_key, theo user/account hay theo IP (cần bổ sung vào §9). Nếu tính theo account thì tách key không cứu được gì và sizing S6/S10 phải tính lại. Đồng thời S1 phụ thuộc cứng Q1+Q2 (P:255-256) — dependency này chưa được ghi vào bảng slice P:146.
- Credential rotation (câu hỏi brief): §6 chỉ có P:255 nhắc rotation; rủi ro cửa sổ rotation (key cũ bị thu hồi trước khi subscriber/backfill reconnect bằng key mới) và việc secret nằm ở env nhiều container (P:122) khiến rotation phải redeploy diện rộng — chưa có runbook/AC overlap hai key. Ghi vào S5 cùng O4.
- Sửa cần: planner bổ sung các mục trên; coordinator trình Owner Q1/Q2 trước khi S1 mở code.

## Objection O7 (MAJOR — §8 lessons: paraphrase L-V01 sai, thiếu L-M05/L-M07/L-M08, dẫn chứng claim sai)

Đối chiếu từng dòng checklist P:280-287 với file lesson thật:

| Plan ghi | File thật | Kết luận |
|---|---|---|
| L-002 "khai claim TRƯỚC" (P:280) | `multi-agent.md:19` đúng tiêu đề; nhưng dẫn chứng "claim commit 1d5cfbcd2" sai: `git show 1d5cfbcd2 --stat` là closeout slice tiền nhiệm INTRADAY-VCI-FIRST-1216 (CLAIMS/ledger/handoff), CLAIMS.md không có dòng INTRADAY-DNSE-RT-1217 (grep 0 hit) — claim thật nằm trên CAS (heartbeat chạy được) | Nội dung đúng, dẫn chứng sai — sửa thành lệnh CAS show kèm output |
| L-M02 branch đúng ký tự (P:281) | `multi-agent.md:94` đúng | ĐÚNG |
| L-005 hook verify (P:282) | `multi-agent.md:55` đúng | ĐÚNG |
| L-B01 BE test Postgres thật trên VPS (P:283) | `backend.md:6` chỉ nói Postgres; phần VPS thuộc L-M08/runbook §12 (`multi-agent-2.md:48-61`) mà plan không dẫn | Gán nhầm nguồn; thiếu quy trình VPS |
| L-B02 đường dẫn test (P:284) | `backend.md:20` đúng | ĐÚNG |
| L-V01 "mock per-source để đo, không chờ thật" (P:285) | `verification.md:10-21`: mọi script đo phải có control đáp án biết trước; control hỏng ⇒ mọi dòng vô giá trị. "Mock per-source" không nằm trong lesson | SAI nội dung — và nguy hiểm đúng chỗ S0 (benchmark latency batch, O1) |
| L-V04 "assert giá trị thật (budget/token, secret không log)" (P:286) | `verification.md:73,78-84`: lõi là assert giá trị thật + status không phải 404/403/500 + BẮT BUỘC test dương tính đi kèm khẳng định phủ định | Thiếu một nửa: AC S5 "missing credential fail-closed" (P:196) sẽ xanh giả nếu resolver luôn trả None |
| L-G02 không báo PASS khi chưa chạy (P:287) | `build-gates.md:19-33` đúng | ĐÚNG |

Thiếu hẳn ba lesson áp dụng trực tiếp vì S1-S10 đều là slice BE chạy trên worktree: L-M05 (`multi-agent-2.md:6-19`, Docker/new-agent — BE không bỏ bước DB), L-M07 (`multi-agent-2.md:34-46`, gate drift ở worktree phải đo lại 3 lần trước khi `--no-verify`), L-M08 (`multi-agent-2.md:48-61`, đọc runbook VPS §12 trước thí nghiệm + dọn container/tmp). Sửa cần: viết lại §8 đúng nội dung từng lesson, thêm L-M05/L-M07/L-M08, thêm AC dương tính cho S5. Planner đóng.

## Objection O8 (MINOR — tính nhất quán nhãn số liệu và thứ tự slice)

- Nhãn 2.628 ticks: P:39 ghi trung thực "CHƯA XÁC MINH độc lập", nhưng P:236 viết lại thành "(đã chứng minh chạy: ...)" không nhãn — cùng một số, hai mức chắc chắn, vi phạm tinh thần L-G02 mà chính plan dẫn ở P:287. Đồng bộ P:236 theo P:39.
- Số quota DNSE (P:88-89) dựa trên "coordinator fetch" (P:12) nhưng không có snapshot tài liệu DNSE lưu trong evidence để auditor sau đối chiếu độc lập; kèm lỗi gán thuộc tính ở dòng 3 bảng đối chiếu. Nên lưu bản chụp DNSE docs vào `docs/evidence/intraday-dnse-rt-1217/`.
- Thứ tự slice mâu thuẫn trong plan: dòng tổng kết P:141 xếp "...→ WS → routing → credential", trong khi bảng P:148 ghi S3 phụ thuộc S5 và Q8 ở P:262 khuyến nghị S5 trước. Chọn một nhất quán (khuyến nghị: S5a resolver trước S3 như bảng đã ghi, WS dùng env tạm chỉ khi có waiver Owner rõ ràng).

## Trả lời trực tiếp 5 câu hỏi của brief

1. Vi phạm/thiếu lesson: plan không vi phạm trực tiếp L-B01/L-G02/L-V04 ở hướng viết, nhưng checklist §8 paraphrase sai L-V01, thiếu L-M05/L-M07/L-M08, dẫn chứng claim sai commit, và AC S5 thiếu test dương tính theo L-V04 — xem O7. Ngoài ra pattern "số CHƯA XÁC MINH vẫn dùng ra lệnh" ở §5 là vi phạm tinh thần L-G02 — xem O2/O8.
2. Khả thi: S0 không khả thi như scope hiện tại (O1); S1/S3 phụ thuộc quyết định Owner Q1 (key chung/riêng), Q2 (rpm khởi điểm), Q8 (WS trước credential) — plan đã liệt kê ở §6 nhưng chưa ghi thành dependency cứng chặn mở code S1/S3 (O6, O8). Việc NGAY §5 không an toàn khi job backfill đang chạy và chưa có bước kiểm tra in-flight (O2).
3. Rollback: S1 (revert entrypoint → no-op, P:169) khả thi; S2 khả thi; S3 (tắt subscriber về REST polling, P:183) khả thi ở mức code nhưng chưa có AC verify dữ liệu sau khi fallback; S5 rollback không bao phủ tắt `?token=` và pepper (O4); S6 rollback thật ra rẻ hơn plan ghi (env flag) nhưng AC freshness thiếu (O3).
4. Rủi ro §6 thiếu: quota theo key hay account (O6), cửa sổ mất dữ liệu khi reconnect 8h + phát hiện chậm qua ping 3 phút (O5), subscriber trùng đốt giới hạn 10 conn (O5 — đủ cho prefetch nhiều worker vì worker không giữ WS conn), rotation credential chưa có overlap/runbook (O4/O6), head-of-line khi budget block (O6), cộng thêm Redis là điểm đơn (budget fail-open + circuit v2 + fanout cùng dựa Redis) chưa vào §6.
5. Số liệu §9: tương đối trung thực (backlog, consumer, latency đều gắn CHƯA XÁC MINH) nhưng có hai chỗ trình bày như đã chắc hơn bằng chứng: P:236 "đã chứng minh chạy" cho số 2.628 ticks, và cụm "max_concurrency=8 của DNSE" ở P:41 là tham số của adapter — xem O8 và dòng 3 bảng đối chiếu.

## Những điểm plan đã đúng (giữ nguyên khi sửa)

- Hầu hết citation BE tự kiểm chứng đều đúng nội dung: DNSE daily hard-disable, price-board override VCI, depth trả rỗng tại native_views.py:967-987, intraday bỏ qua SOC preferred, khoảng trống health recording, company 4 method, `?token=` compat (bảng đối chiếu dòng 1,2,4-9).
- Hướng "một subscriber + fanout Redis" xử lý đúng giới hạn 10 conn/200 stream nếu thêm singleton enforcement (O5).
- Rollback S1/S2/S3/S10 viết theo hướng revert từng slice là khả thi; câu hỏi Owner §6 đặt đúng các điểm chưa chốt (chỉ thiếu biến chúng thành dependency cứng).

## Điều kiện để verdict chuyển thành PASS/AGREE

Planner sửa plan theo O1-O8 (đặc biệt re-scope S0 hoặc thêm instrumentation, precondition chống trùng cho §5, inventory thật cho S6, tách S5a/S5b, thêm rủi ro+AC cho O5/O6, viết lại §8); coordinator chốt trần chạy NGAY với Owner và ghi Q1/Q2/Q8 thành dependency cứng của S1/S3. Không cần đổi hướng chiến lược.

## Giới hạn của audit này (CHƯA CHẠY / CHƯA XÁC MINH phía auditor)

- Không re-fetch developers.dnse.com.vn: các số quota/WS limits trong plan (P:57,88) được chấp nhận theo nhãn "DNSE docs: coordinator fetch" ở P:12, chưa đối chiếu độc lập — O8 đề nghị lưu snapshot.
- Không introspect vnbroker lib 3.11.0 trong container: các khẳng định tiền tố `vnbroker lib:` (P:75,41) chưa kiểm chứng trực tiếp.
- Không truy cập VPS staging/Celery: số "711 cặp đang chạy" trong brief và số queue 46k/6k/15k đều CHƯA XÁC MINH phía auditor; kết luận O2 đứng trên thiếu bước kiểm tra in-flight trong plan, không phụ thuộc con số chính xác.
- Repo widget đối chiếu tại checkout sibling hiện tại, không ghim SHA: các dòng dẫn `VNInvestWebSocketClient.ts:109` / `alertStreamClient.ts:42-43` có thể lệch khi widget lên bản mới; coordinator nên ghim SHA widget lúc chốt S5b.
