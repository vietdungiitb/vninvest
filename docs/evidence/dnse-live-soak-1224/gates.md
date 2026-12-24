# DNSE-LIVE-SOAK-1224 — Evidence (Slice 2 theo audit 22/12, DEC-06/DEC-08)

- Ngày chạy thật: 2026-12-24 (phiên giao dịch, ICT), staging VPS `14.225.255.47` (`/opt/vninvest`, image `vninvest-core-api:cutover`)
- Đặc tả: văn bản audit 22/12 `HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md` §Slice 2 (dòng 188-208; file này hiện còn untracked ở checkout chính và sẽ được commit ở Slice 5 — dẫn nguồn để truy vết, không dùng làm bằng chứng số liệu). Kế hoạch DNSE-primary đã track trong repo: `docs/evidence/intraday-dnse-rt-1217/DNSE_PRIMARY_STRATEGY_PLAN.md`.
- Trạng thái: **bản cuối sau đóng phiên 15:00 ICT** — AC9 (kể cả fail-closed), AC2, AC12, AC10, CONTRA-5/DEC-08 đều đã chốt bằng số đo thật trong phiên 2026-12-24; không còn mục `CHƯA CHẠY` nào ngoài các waiver đã phê duyệt ở §8 (AC9 không gọi HTTP có PAT).

## 1. Baseline trước phiên (08:50–08:55 ICT)

| Hạng mục | Giá trị |
|---|---|
| `frames_trade` / `frames_quote` (redis db3) | 27498 / 56428 (đứng yên trước 09:00) |
| Bridge `dnse_ws_bridge` trên `vninvest:ticks:VNM` | pending 0, lag 0, consumers 44 |
| Leader WS | acquire 08:30:48 holder `22c46a92cd27:34:*` fence 5; các lần beat sau `not_leader` (đúng thiết kế) |
| `DEPTH_CHART_WS_ENABLED` (api) | `false` trước khi bật |
| Redis memory | 73,63M |

## 2. S7 AC9 — Depth chart live (DEC-06)

- Bật cờ đúng quy trình audit: backup `/opt/vninvest/compose.staging.env` → `compose.staging.env.bak-20261224-depth`, thêm `DEPTH_CHART_WS_ENABLED=true`, recreate **chỉ** `core-api` (`docker compose --env-file compose.staging.env -f prod -f staging -p vninvest-staging up -d --force-recreate core-api`). Xác nhận trong container: `DEPTH_CHART_WS_ENABLED=true`.
- ATO 09:00: frames_quote tăng 56428 → 57609 (09:00:42); hash `vninvest:depth:VNM` `updated_at=2026-12-24T09:00:08+07:00`, `source=dnse_ws`.
- Đối chiếu trực tiếp hash ↔ `market_serving.depth_source.get_depth_snapshot` (đường đọc thật của view `RealtimeDepthChartView`, `native_views.py:980`; lớp auth/PAT giữ nguyên của S7, không gọi HTTP có PAT trong lần đo này):
  - VNM: `data_quality='realtime'`, spread 0.1 (= 54.5−54.4 đúng hash), bids/asks 3/3 level, mọi level đủ `{price, volume, size}` và `size == volume`.
  - VCB spread 0.45, HPG spread 0.05 — đều `realtime`, khớp cấu trúc hash.
- Fail-closed ngoài phiên: **PASS** — kiểm lúc 14:51 ICT (sau khi khớp liên tục kết thúc 14:45, hash depth hết TTL 300s): `get_depth_snapshot` cho VNM/VCB/HPG đều trả `data_quality='unavailable'`, `spread=null`, `bids=[]`, `asks=[]`; `HGETALL vninvest:depth:VNM` rỗng. Cờ giữ `true` trên staging theo DEC-06.

## 3. S3 AC2 — `subscriptions_max` & mở rộng VN30 (DEC-06)

- Trần thật từ `auth_success` do client vnbroker log, 3 lần độc lập:
  - `2026-12-23 14:16:25` → `rate_limit={'messages_per_second': 100, 'subscriptions_max': 100}`
  - `2026-12-24 08:30:49` → như trên
  - `2026-12-24 09:18:07` → như trên
- Đơn vị: vnbroker 3.12.0 (bản cài trong container staging) kiểm tra phía client theo số **kênh** (`vnbroker/connector/dnse/websocket.py:650-655`, `len(wire) > limit`) — không phải cặp symbol×kênh. Server-side enforcement với VN30 đã được chứng minh trực tiếp bằng lần subscribe thật (dưới đây) nên quyết định mở rộng không phụ thuộc cách hiểu đơn vị: tệ nhất 30 mã × 2 kênh = 60 < 100. Câu hỏi thực nghiệm "100 hay 200 theo đơn vị nào" vẫn để ngỏ (xem waiver §8).
- Không mở kết nối probe thứ hai: việc tăng dần tới trần sẽ rủi ro đụng leader đang chạy và không đổi kết luận (60 < 100 trong mọi cách hiểu). Ghi nhận là độ lệch có chủ đích so với chữ của audit.
- Cập nhật cấu hình: `VnbrokerRuntimeConfig` (pk 1) `extra.dnse_ws.hot_symbols`: `None` (dùng mặc định 3 mã) → danh sách VN30 trong `market_data/default_groups.py` (nhóm VN30, 30 mã). Chỉ sửa key `hot_symbols`, giữ nguyên `enabled=true` và các key khác.
- Áp cấu hình: recreate `core-worker-realtime-stream` lúc 09:17:29. Log mới:
  - `09:18:02 DNSE_WS_LEADER_ACQUIRED ... fence=6`
  - `09:18:07 auth_success rate_limit subscriptions_max=100`
  - `09:18:07 DNSE_WS_CONNECTED channels=2 symbols=30`
  - `09:18:07 Subscribed to ['tick_extra.G1.json', 'top_price.G1.json']` cho đủ 30 mã — không bị từ chối.
- Sau subscribe: depth các mã mới (SSI/FPT/MSN/GAS/VIC) cập nhật từng giây; `XLEN vninvest:ticks:SSI=530`, `FPT=507` lúc 09:19:07; frames không đứt quãng dài (xem §4).

## 4. Live 09:15 + S3 AC3 — WS thật vào DB, dedup

- Baseline 09:10:41: frames_trade 27498 (ATO chưa có trade). 09:16:33: **28058** (+560). 09:24:52: **31393**.
- DB `market_data_intraday_tick`, `source='dnse_ws'`, ngày 2026-12-24, chụp 09:16:46: **575 dòng** (HPG 369 từ 09:15:01, VCB 172 từ 09:15:01, VNM 34 từ 09:15:02).
- `duplicate_groups` theo `dedup_key` (contract Slice 1: WS dedup theo stream entry): **0**.
- Nhóm trùng theo nội dung `(symbol, timestamp, price, volume, side)` = 98: cùng mili-giây có nhiều lệnh thật từ DNSE (batching phía provider) — không phải re-ingestion vì mỗi dòng mang `dedup_key` riêng theo entry. Ghi nhận để đối chiếu, không tính là vi phạm AC.
- Ngoài 3 mã WS, DB hôm nay còn tick `rest_dnse`/`vnbroker_intraday` cho vài mã ngoài danh sách (ABW, AVG, DGT, TVN, VNZ — số lượng 1–4 dòng/mã).

## 5. S3 AC12 — Soak một phiên trọn 09:00–15:00

- Recorder trên VPS: `/opt/vninvest/soak-recorder-1224.sh` (pid 3795811 lúc khởi động 08:55:39), snapshot mỗi 15 phút vào `/opt/vninvest/dnse-live-soak-20261224.log` gồm frames_trade/quote, last_frame_age, connections, reconnects, subscriptions, redis memory, số key `vninvest:ticks:*`, XLEN VNM, bridge pending/lag, depth updated_at.
- Đã có **25 snapshot** từ 08:55:39 đến 14:56:49 bao phủ cả phiên sáng, giờ nghỉ trưa 11:30–13:00 (frames đứng yên đúng nhịp thị trường, leader không đứt) và phiên chiều.
- **Verdict cuối (chốt 15:03 ICT sau đóng phiên 15:00): PASS.**
  - Delta trong ngày: frames_trade 27498 → 175490 (**+147992**), frames_quote 56428 → 323404 (**+266976**).
  - Log worker từ lúc recreate 09:17: đúng **1 lần** `DNSE_WS_LEADER_ACQUIRED`, đúng **1 lần** `DNSE_WS_CONNECTED`, 341 lần `task end reason=not_leader` (beat kiểm tra leader, đúng thiết kế), **0** dòng disconnect/reconnect — một kết nối giữ trọn phiên, không reconnect storm. (Field `connections`/`reconnects` trong snapshot rỗng/0 không dùng làm bằng chứng — đóng theo đếm reason như auditor 1 góp ý.)
  - DB cuối phiên: **146439 tick** `source='dnse_ws'` trong ngày trên đủ **30/30 mã VN30** (lớn nhất SSI 17437, HPG 13522, VHM 11930; nhỏ nhất DGC 662), nhóm trùng theo `dedup_key` = **0**, khoảng thời gian 09:15:01–14:45:07.
  - Bridge: pending 0 ở hầu hết snapshot (thoáng qua tối đa 4), lag 0–3; Redis memory 73–81MB suốt phiên (ngưỡng guard 512MB).
- Recorder đã dừng sau chốt (script `soak-final-check-1224.sh` hẹn 15:35 cũng đã dừng vì đã capture thủ công thay thế lúc 15:03 — cùng bộ số liệu: reason-count, snapshot depth ngoài phiên, frames).

## 6. S1 AC10 — Overhead budget

- Đo trên staging bằng `market_data.provider_budget.acquire('VCI','daily')`, 200 lượt sau 20 lượt warmup (tránh số lạnh lần đầu nạp Lua):
  - p50 = 0,320 ms; p95 = 0,447 ms; p99 = 0,634 ms; max = 0,981 ms. Ngưỡng audit < 5 ms → **PASS**.
- Lần đo trước (lạnh, gồm lượt đầu): p50 0,29 ms / p95 0,43 ms / max 1100,67 ms (điểm lạnh nạp script) — ghi nhận để minh bạch, không dùng để kết luận.
- Đối chiếu OFF (kill-switch `PROVIDER_BUDGET_ENABLED=false` đặt trong tiến trình đo, 200 lượt): p50 = 0,0017 ms, p95 = 0,0017 ms, max = 0,0245 ms. Overhead của budget ON ≈ 0,32 ms (p50) — không đáng kể so ngưỡng 5 ms. (Số liệu này ghi tại evidence của slice này thay vì file của slice PROVIDER-BUDGET-0120 — lệch chữ spec đã khai ở §8.)

## 7. CONTRA-5 / DEC-08 — Đối soát 14–18/12 và bù enrichment

### 7.1 Số SSOT (1 truy vấn group theo ngày + source, ICT)

Tick `IntradayTick`:

| Ngày | source | Số dòng | Số mã |
|---|---|---:|---:|
| 2026-12-14 | dnse_system | 304827 | 854 |
| 2026-12-15 | dnse_system | 294875 | 820 |
| 2026-12-16 | dnse_system | 323096 | 859 |
| 2026-12-17 | dnse_system | 306268 | 827 |
| 2026-12-17 | vnbroker_intraday | 17 | 6 |
| 2026-12-18 | dnse_system | 342202 | 907 |
| 2026-12-18 | vnbroker_intraday | 1 | 1 |

Bars 1H `IntradayBar`: 14/12: 2988/854 · 15/12: 2863/820 · 16/12: 2976/859 · 17/12: 2895/827 (+6) · 18/12: 3185/907 (+1), source `dnse_backfill`.

Kết luận CONTRA-5: con số của báo cáo nháp (304827 / 294875 / 323096) là **đúng**; ghi chú `~128k/ngày` trong handoff live-fix là cũ/sai.

### 7.2 Tình trạng enrichment trước khi bù

- `WhaleAlertCanonical`: 14–16/12 = 0; 17/12 = 48 dòng/22 mã; 18/12 = 46/26.
- `SessionFactsBucket`: 14–16/12 = 0; 17/12 = 478 dòng/37 mã; 18/12 = 573/45.
- Cặp `(symbol, trade_date)` có tick nhưng thiếu facts: **4192** / tổng 4274 cặp.

### 7.3 Bù whale → facts

- Đã verify route thật: `detect_and_store_global_whale_alerts` → `analytics_heavy`; `materialize_session_facts` → mặc định `realtime_prefetch` (override sang `enrichment_offhours` khi enqueue).
- Đã enqueue 5 chuỗi (14→18/12), mỗi chuỗi `detect.si(session_date) → materialize.si(None, date)` với queue đích `enrichment_offhours`:
  - 14/12: `984d43f3-1f3f-4149-a836-6d1b2877fb53`
  - 15/12: `bffd9ebb-1b87-472c-99cb-08dcc72202b3`
  - 16/12: `a1764f2e-2c60-416b-9004-954aca730b43`
  - 17/12: `468732a7-4b03-43e4-a33d-c46e84c294c3`
  - 18/12: `91277b34-2339-4b3f-bca7-9da42b727059`
- Vướng mắc vận hành: queue `analytics_heavy` tồn **2760** task (đa số task beat `materialize_unified_alerts` hết hạn từ 2026-12-23, LLEN đứng yên trong 45s đo) nên chuỗi enqueue sẽ xếp hàng dài. Đã chạy bổ sung **trực tiếp có nhịp** (tuần tự từng ngày: detect → materialize) trong shell nền trên VPS từ 09:23:36 ICT, log `/opt/vninvest/enrich-backfill-1224.log`. Cả hai đường đều idempotent (`source_ref` unique; facts ghi theo mẫu delete+recreate) nên không trùng dữ liệu.
- Kết quả đường trực tiếp (`ENRICH_ALL_DONE 2026-12-24 10:11:46 +07`, errors = 0 cả 5 ngày):

| Ngày | Whale (dòng/mã) | Facts buckets (dòng/mã) | Materialize upserted/skipped |
|---|---:|---:|---:|
| 2026-12-14 | 1579 / 113 | 31378 / 829 | 829 / 25 |
| 2026-12-15 | 1359 / 104 | 30457 / 784 | 784 / 36 |
| 2026-12-16 | 1396 / 106 | 31431 / 821 | 821 / 38 |
| 2026-12-17 | 1110 / 109 | 31154 / 805 | 799 / 34 (805 mã gồm 6 mã có sẵn từ trước) |
| 2026-12-18 | 1613 / 108 | 33393 / 872 | 872 / 36 |

- Cặp `(symbol, trade_date)` có tick nhưng **chưa có facts**: 163 tổng (25/36/38/28/36 theo ngày — khớp đúng số `skipped` của engine từng ngày). Cả 163 cặp đều **không có dòng whale nào** và tổng số tick của chúng chỉ 260 dòng (45/77/47/48/43 theo ngày, trung bình <2 tick/mã/ngày). Phân loại theo code: engine bỏ qua khi load whale rỗng và `trade_count == 0` trong vòng lặp `compute_session_facts_for_all_active` (`market_serving/session_facts_engine.py` — lớp skip (a); lớp (b) dirty-check T-08 không áp dụng cho đợt bù này vì trước đó chưa có buckets). Đây là phân loại theo code + đếm độc lập, không phải instrument từng symbol. Danh sách 163 mã thiếu theo ngày:
  - 14/12 (25): ACE,BNW,CAR,CCS,CPC,CX8,DCR,DMN,DQC,EID,GMH,HNF,MGG,NSC,ONE,PHS,SNC,SP2,TDS,THB,TNT,VAF,VCR,VES,VTE
  - 15/12 (36): AGX,APP,BHH,BTN,CMM,CTW,DNP,HEC,IDP,ILS,IN4,MIC,NAS,NDP,NVP,PAP,PCC,PMW,PWA,SBL,SHE,SMA,THB,TIE,TLD,VAF,VC9,VE1,VGV,VMD,VNA,VPR,VUA,VXT,XMC,YBM
  - 16/12 (38): AG1,APP,AVC,BDW,BMS,BRR,DAD,DDB,DNE,DNP,HD8,HEC,HJS,HMG,HPD,LAI,LIC,MVB,NAU,NDP,NXT,PND,PRT,PSN,PTS,SBD,SED,SMT,SSC,SSM,SVD,TNW,TR1,TTS,VCR,VGV,VID,VW3
  - 17/12 (28): BBS,BHH,BQB,BSQ,BTB,CID,CNC,DDB,GIC,HD8,HMG,HNP,HU6,MDC,PGT,PMG,SAV,SBD,SBV,SZE,TBR,VAF,VIT,VLW,VMD,VRG,VTC,XMP
  - 18/12 (36): BHC,BIO,BLF,BLI,BTB,BTN,BVL,DAS,DKG,DNL,DP1,DTC,DTP,HAM,HAN,HDP,HMS,HNF,HUB,LM3,NAV,PCC,PEG,PXT,SD4,SGI,SMT,TBR,TDS,TRS,TTS,VC6,VCR,VDG,WSB,XPH
- Ghi facts là atomic theo từng symbol: `transaction.atomic()` bao quanh `update_or_create` + delete buckets + `bulk_create` (`session_facts_engine.py:762-764`) — chuỗi enqueue còn lại chạy sau (khi backlog thông) cũng idempotent và không đổi kết quả. Kết luận DEC-08: whale đã bù đủ 5 ngày; facts đã có cho 4111/4274 cặp có tick, 163 cặp còn lại thuộc lớp skip ở trên (không whale, tick không đáng kể) — ghi nhận là phần dư có lý do, không phải lỗi chạy sót.

## 8. Độ lệch / waiver đã áp dụng trong lần chạy này

1. AC2: không probe kết nối thứ hai tăng dần — lý do ở §3 (kết luận không đổi, tránh rủi ro leader).
2. DEC-08: chạy bù trực tiếp song song với chuỗi đã enqueue — lý do ở §7.3 (backlog queue).
3. AC9: đối chiếu qua `get_depth_snapshot` thay vì HTTP có PAT — lớp auth giữ nguyên từ S7; gọi HTTP thật ghi `CHƯA CHẠY`.
4. (Đã đóng sau phiên: AC12 §5 PASS, fail-closed §2 PASS, đếm enrichment cuối §7.3 xong — không còn mục `CHƯA CHẠY` nào ngoài waiver AC9-HTTP ở mục 3.)
5. AC10 ghi tại file của slice này thay vì `docs/evidence/provider-budget-0120/gates.md` như chữ spec; đã bổ sung đo OFF (§6).

Phê duyệt waiver (coordinator của slice này, ghi rõ theo reservation của auditor 2): mục 1 và 3 được **chấp nhận** — kết luận AC2 bất biến trong mọi cách hiểu đơn vị và subscribe thật 30 mã đã thành công; `get_depth_snapshot` là đúng đường đọc của view, tầng auth/PAT không đổi so với S7. Mục 2 chấp nhận vì backlog queue làm chuỗi enqueue không thể hoàn thành trong ngày. Mục 5 cũng được **chấp nhận** — số liệu AC10 tại file này đầy đủ (ON và OFF), lệch chữ spec chỉ là vị trí ghi. Các waiver giữ nguyên khai báo `CHƯA CHẠY` ở phần chưa làm, không suy diễn PASS cho phần đó.

## 9. Audit độc lập (B8 interim trên revision này)

Cả hai auditor chỉ đọc, tự đo lại trên staging, không sửa file:

- Auditor 1 `opencode-go/subq-savant-1.4#max`: **AGREE kèm reservation** — không mâu thuẫn; đã kiểm AC9/AC2/CONTRA-5 (16/12 khớp tuyệt đối 323096), soak log 4 snapshot, enrichment đang chạy.
- Auditor 2 `opencode/deepseek-v4.1-flash-free#max`: **AGREE kèm reservation** — tự đo live WS tăng, DB hôm nay `dnse_ws` dedup groups = 0, AC9/AC2 khớp, CONTRA-5 15/12 khớp; reservation về citation dòng vnbroker đã sửa ở §3.

Các reservation interim này đã được đóng tại bản cuối: AC12 trọn phiên + reason-count (§5), fail-closed ngoài phiên (§2), đếm enrichment cuối + phân loại 163 cặp thiếu (§7.3). Hai reservation văn bản của B8 cuối (câu chữ dòng 5/§8 và citation dòng 4) đã sửa tại các commit sau `5b569e019`.

## 10. Bước tiếp theo (owner: coordinator phiên kế)

1. B8 cuối trên revision này bởi 2 auditor độc lập (xác nhận các reservation interim đã đóng), rồi thêm ledger entry, đóng claim `DNSE-LIVE-SOAK-1224`, merge PR này.
2. Queue backlog `analytics_heavy` (~2800 task beat hết hạn) là việc riêng ngoài slice này; chuỗi enqueue DEC-08 còn lại sẽ tự chạy khi backlog thông (idempotent).
