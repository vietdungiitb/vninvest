# Kế hoạch Slice 1 P0 — DNSE-WS-PROVENANCE-FIX-1222

> **Slice ID:** `DNSE-WS-PROVENANCE-FIX-1222` · **Branch:** `feat/dnse-ws-provenance-fix-1222` (từ `origin/dev` `57cd89f64`) · **Claim:** `DNSE-WS-PROVENANCE-FIX-1222` (CAS in-progress)
> **Repo:** `vninvest` · **Worktree:** `D:\Mujoco Projects\wt\dnse-ws-provenance-fix-1222` · **HEAD claim:** `5158c5436`
> **Nguồn đặc tả:** `docs/handoffs/HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md` Slice 1 (:140-184), CONTRA-1 (:37-44), DEC-07 (:59)
> **Ngày lập:** 2026-12-22 (Tuesday, trong phiên giao dịch - bugfix khẩn)
> **Mục tiêu:** gỡ nhãn giả `source='dnse_ws'` ở REST cache-miss publish, ổn định consumer name bridge, thêm log chẩn đoán `frames_skipped`, compose passthrough S7/S9 (coordinator B9), audit/dọn dữ liệu 22/12 sau deploy.

## EVIDENCE-START

1. **Baseline (measured 2026-12-22, staging read-only):** `IntradayTick` ngày 22/12 theo source = `dnse_system` 299.525 · `rest` 191.916 · `vnbroker_intraday` 22.409 · **`dnse_ws` 2.585** (khớp audit); trong 2.585 row `dnse_ws`: **duplicate_groups 215, extra_rows 287**. Redis `XINFO GROUPS vninvest:ticks:VNM` group `dnse_ws_bridge`: **consumers=104**, pending=0, lag=0, entries-read=30102; `LLEN realtime_prefetch=0`. Lệnh tái hiện: `docker exec -w /app/src vninvest-core-api python manage.py shell -c "<SQL audit dòng 166-174>"; docker exec vninvest-core-redis redis-cli --raw -n 3 XINFO GROUPS vninvest:ticks:VNM; docker exec vninvest-core-redis redis-cli -n 3 LLEN realtime_prefetch`.
2. **Critical property:** "tick REST từ cache-miss KHÔNG BAO GIỜ mang nhãn `dnse_ws` và dedup theo nội dung (`build_rest_dedup_key`); tick WS thật giữ dedup theo entry ID". Nháp 6 câu (evidence-verify Phần A): **State** = stream entry fields (`source,timestamp,price,volume,side,match_type,entry_id`) -> `IntradayTick` row + `dedup_key`; trạng thái "chưa có kết quả" = entry skip/dead-letter (không row). **Transitions** = XADD (REST/WS) -> bridge XREADGROUP/XAUTOCLAIM -> `_build_tick_row_from_stream` -> `bulk_create(ignore_conflicts)` -> XACK. **Preconditions** = timestamp parse được; `source` ∈ `rest*` hoặc `dnse_ws`; consumer group tồn tại. **Postconditions (pinned từng field)** = `row.source == entry.source`; `dedup_key = ws:{symbol}:{entry_id}` iff source đúng `dnse_ws`, ngược lại `rest:<sha>` ổn định theo nội dung; price/volume/side/match_type map đúng; 2 entry REST cùng nội dung => cùng dedup_key => 1 row. **Invariants** = không row `source='dnse_ws'` nào sinh từ REST publish; replay REST cùng nội dung không tăng row; entry WS thật không bị mất khi replay (idempotent). **Liveness** = mọi entry hợp lệ cuối cùng được xử lý, hoặc dead-letter + ack (không treo pending). **Values sẽ thử** = `source` ∈ {None, '', 'rest', 'rest_native', 'rest_vci', 'dnse_ws', 'DNSE_WS'}; timestamp hợp lệ/hỏng; price 0/âm/phân số; volume 0; 2 entry giống hệt; replay sau ack. **Refusal semantics** = REST caller truyền `dnse_ws` bị coerce về `rest` + warning (không bao giờ ghi `dnse_ws`); entry timestamp hỏng => dead-letter + ack.
3. **Verify-ledger:** `docs/evidence/dnse-ws-provenance-fix-1222/gates.md` mục **live-fix provenance** (kèm `verify-ledger.tsv` nếu dùng) — ghi các row holds/stale/broken/unproven của property trên.

## 1. Identity (bắt buộc)

```
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/subq-savant-1.4-free#max
worker/coder: opencode/hy4-flash-free#high
auditor 1: opencode/subq-savant-1.4-free#max
auditor 2: opencode-go/beam-contributor#max
```

Độc lập auditor theo model+provider slot (Owner 2026-12-16): auditor 1 `opencode/subq` khác planner `opencode-go/subq`, auditor 2 `opencode-go/beam` khác family; hai auditor khác nhau và khác coder `opencode/hy4`. Coordinator re-check identity từ system-reported trước dispatch.

## 2. Lessons áp dụng (đúng file thật)

- **L-002** (`docs/LESSONS/multi-agent.md:19`): khai claim TRƯỚC khi sửa dòng đầu tiên.
- **L-M02-multi-agent** (`docs/LESSONS/multi-agent.md:94`): branch/claim strict short-name.
- **L-005** (`docs/LESSONS/multi-agent.md:55`): không tạo worktree mới khi hook chưa commit thay đổi.
- **L-B01** (`docs/LESSONS/backend.md:6`): BE test cần Postgres thật.
- **L-B02** (`docs/LESSONS/backend.md:20`): test của một slice nằm hai thư mục.
- **L-V01** (`docs/LESSONS/verification.md:10`): mọi script đo có control case biết trước đáp án.
- **L-V04** (`docs/LESSONS/verification.md:73`): khẳng định fail-closed kèm test dương tính.
- **L-G02** (`docs/LESSONS/build-gates.md:19`): nhất quán nhãn `CHƯA XÁC MINH`/`CHƯA CHẠY`.
- **L-M08** (`docs/LESSONS/multi-agent-2.md:48`): đọc runbook VPS §12 trước thí nghiệm; dọn DB/container tạm.

## 3. Scope / Non-goals / Claim

**SCOPE (11 file theo claim CAS `DNSE-WS-PROVENANCE-FIX-1222`):**

1. `packages/core/backend/src/market_data/vnbroker_adapter.py`
2. `packages/core/backend/src/market_data/dnse_ws_stream.py`
3. `packages/core/backend/src/market_data/tests/**`
4. `packages/core/backend/src/market_data/tick_dedup.py`
5. `packages/core/backend/src/vninvest_core/settings.py`
6. `docker-compose.prod.yml` (deny-list - **coordinator commit ở B9**, xem §6.4)
7. `docs/PLAN_DNSE_WS_PROVENANCE_FIX_1222.md` (file này)
8. `docs/evidence/dnse-ws-provenance-fix-1222/**`
9. `docs/CLAIMS.md`
10. `docs/CODE_CHANGE_AUDIT_LEDGER.md`
11. `docs/handoffs/**`

**Non-goals:**

- Không sửa WS writer mapping `_build_stream_fields` (`dnse_ws_stream.py:876-887`) — đã đúng.
- Không hồi tố nhãn lịch sử, không xoá dữ liệu lịch sử trong B6 (dọn ở B9/gates).
- Không sửa `docker-compose.prod.yml` trong B6 (coordinator owns deny-list).
- Không đổi routing/budget/circuit semantics.
- Không nới trần subscriptions.

**Claim CAS:** `origin/vnsc-claims:DNSE-WS-PROVENANCE-FIX-1222.json` in-progress (heartbeat 2026-12-22); 11 file như trên; `denyExemptions: []`.
---

## 4. Baseline & đo lường (B1)

- Code baseline `57cd89f64` (origin/dev); HEAD claim `5158c5436`.
- Baseline live 22/12 (measured ở EVIDENCE-START dòng 1): `dnse_ws` 2.585 row, duplicate_groups 215/extra_rows 287; Redis group `dnse_ws_bridge` consumers=104, pending=0, lag=0; `LLEN realtime_prefetch=0`.
- Baseline test trên VPS §12.3 (DB tạm riêng, image `vninvest-core-api:cutover`): danh sách AC5 = **CHƯA ĐO**; audit gate mục tiêu `92 test S3/S7 + 125 regression` là số của audit, **CHƯA CHẠY lại** trong phiên lập plan.
- `CHƯA ĐO`/`CHƯA CHẠY` không suy diễn PASS (L-G02).

## 5. Hiện trạng đã tự xác minh (file:line) — đối chiếu văn bản audit

| Citation audit | Đã tự mở | Kết luận |
|---|---|---|
| `vnbroker_adapter.py:263-290` | `def _publish_intraday_stream(symbol_upper, trades)` :263; đọc `dnse:ws:fence` :273-276; `'source': 'dnse_ws'` :286; `'leader_fence'` :287 | ĐÚNG |
| `vnbroker_adapter.py:1521-1532` | cache-miss gọi `_fetch_intraday_frame` :1521; `_publish_intraday_stream(symbol_upper, trade_list)` :1532; cache 300s :1535 | ĐÚNG |
| `dnse_ws_stream.py:567-605` | `_build_tick_row_from_stream`; nhánh WS :580-581; nhánh REST `build_rest_dedup_key` :582-595 | ĐÚNG |
| `dnse_ws_stream.py:709` | `rest_seen: dict[tuple, int] = {}` | ĐÚNG |
| `dnse_ws_stream.py:639` | `consumer = consumer or f"{BRIDGE_CONSUMER_PREFIX}-{socket.gethostname()}-{os.getpid()}"` | ĐÚNG |
| `dnse_ws_stream.py:940-946` | `is_trade = any(...)` :940; `not is_trade` -> metric skipped :941-943; trade -> enqueue + metric :944-946 | ĐÚNG |
| `dnse_ws_stream.py:876-887` | `_build_stream_fields` WS writer có `source:'dnse_ws'` :885 + `leader_fence` :886 | ĐÚNG |
| `settings.py` beat bridge | `bridge-dnse-ws-ticks-5s` :738-742 (`task` :739, `schedule` :740, `options.queue` :741); ensure :732-736 | ĐÚNG |
| `tick_dedup.py` | `build_rest_dedup_key` :64; `assign_rest_dedup_keys` :125 | ĐÚNG |

Không có citation nào của văn bản audit bị sai material.

## 6. Quyết định thiết kế

### 6.1 Provenance fix `_publish_intraday_stream` (CONTRA-1)

- Chữ ký mới: `def _publish_intraday_stream(symbol_upper: str, trades: list[dict[str, Any]], *, source: str = 'rest') -> None:` (`vnbroker_adapter.py:263`).
- **Xoá** đọc `dnse:ws:fence` (:273-276) và **xoá** `'source': 'dnse_ws'` + `'leader_fence'` (:286-287).
- Chuẩn hoá nguồn: `src = str(source or 'rest').strip().lower() or 'rest'`; nếu `src == 'dnse_ws'` hoặc bắt đầu `dnse_ws`: `logger.warning('_publish_intraday_stream: REST caller passed dnse_ws; coercing to rest')` rồi `src = 'rest'`. Hàm này KHÔNG BAO GIỜ ghi `dnse_ws` (test).
- Payload ghi `'source': src`; KHÔNG ghi key `leader_fence` (bridge `_safe_int(fields.get('leader_fence'),0)` :570 => 0 khi thiếu).
- Caller `:1532`: `_publish_intraday_stream(symbol_upper, trade_list, source=f"rest_{str(source or 'native').lower()}")` => `rest_vci|rest_kbs|rest_dnse|rest_native`, luôn khác `dnse_ws` để bridge đi nhánh `build_rest_dedup_key` + `rest_seen`.
- Không đụng `_build_stream_fields` (`dnse_ws_stream.py:876-887`).

### 6.2 Consumer name ổn định (CONTRA-6)

- `dnse_ws_stream.py:639` -> `consumer = consumer or f"{BRIDGE_CONSUMER_PREFIX}-{socket.gethostname()}"` (bỏ `os.getpid()`).
- Giữ `XAUTOCLAIM` (:658-659): an toàn vì mọi upsert idempotent qua `dedup_key` (`ws:{symbol}:{entry_id}` hoặc `rest:<sha>`).
- Dọn consumer chết là việc ops ở B9 (§6.6) - đo hiện tại: 104 consumer.

### 6.3 Log chẩn đoán `frames_skipped` (throttle)

- Tại nhánh `not is_trade` (:941-943): giữ `_metrics_incr(..., 'core:1:metrics:dnse_ws:frames_skipped', 1)` + thêm log throttle <= 1/60s:
  `logger.info('dnse_ws frames_skipped keys=%s msg_type=%s', sorted(data.keys()), msg_type)`.
- Chỉ in TÊN key + msg_type, không in value (không lộ dữ liệu/secret).
- Throttle bằng module-level `_last_skipped_log_ts` cập nhật theo `self.now_fn()`; test 2 frame trong 60s => 1 log, sau +61s => 2 log.

### 6.4 Compose passthrough (CONTRA-2) - coordinator commit ở B9, plan chỉ liệt kê

- `core-api.environment`: `DEPTH_CHART_WS_ENABLED: ${DEPTH_CHART_WS_ENABLED:-false}`, `DEPTH_CHART_STALE_SECONDS: ${DEPTH_CHART_STALE_SECONDS:-60}`.
- Cả 5 service core (`core-api`, `core-worker`, `core-worker-realtime-prefetch`, `core-worker-realtime-stream`, `core-beat`): `QUEUE_ROUTING_SPLIT_ENABLED: ${QUEUE_ROUTING_SPLIT_ENABLED:-true}`.
- Worker B6 KHÔNG sửa compose (deny-list). Verify B9 (giá trị là flag, không phải secret):
  `docker exec vninvest-core-api sh -c 'for v in DEPTH_CHART_WS_ENABLED DEPTH_CHART_STALE_SECONDS QUEUE_ROUTING_SPLIT_ENABLED; do echo "$v=$(printenv $v || echo UNSET)"; done'`.

### 6.5 Test (TDD)

- File `market_data/tests/test_dnse_ws_publish_source_1222.py` (đã tồn tại từ PR #747) - **đảo assertion sai**:
  - `PublishSourceTests::test_publish_intraday_stream_xadd_carries_source_and_fence` -> `test_publish_intraday_stream_does_not_label_dnse_ws`: assert `fields['source'].startswith('rest')`, `'leader_fence' not in fields`.
  - `RealRedisPublishChainTests::test_publish_to_bridge_db_chain` -> REST chain: publish 2 lần cùng `trades` => cùng `rest:` dedup_key và đúng 1 row `IntradayTick`; tách WS chain riêng dùng `DNSEWSService._build_stream_fields` + `StreamWriter` => `source='dnse_ws'`, `dedup_key=ws:{symbol}:{entry_id}`.
  - Giữ: `test_bridge_uses_ws_dedup_for_labelled_entry`, `test_flat_top_price_frame_writes_s7_depth_fields`.
  - Thêm: `test_publish_rejects_dnse_ws_from_rest_caller` (source='dnse_ws' => payload `rest` + warning), `test_default_consumer_name_has_no_pid`, `test_frames_skipped_log_throttled`.
  - Mutation check (ghi evidence): trả lại `'source': 'dnse_ws'` trong `_publish_intraday_stream` => các test trên ĐỎ đúng.

### 6.6 Dọn dữ liệu + consumer sau deploy (B9/gates - worker KHÔNG xoá lịch sử trong B6)

```bash
# 1) Audit truoc (read-only) - baseline do 2026-12-22: 2.585 row, 215 groups, 287 extra
docker exec -w /app/src vninvest-core-api python manage.py shell -c "
from django.db.models import Count
from market_data.models import IntradayTick
qs = IntradayTick.objects.filter(timestamp__date='2026-12-22', source='dnse_ws')
print('total_labeled_dnse_ws:', qs.count())
dups = qs.values('symbol','timestamp','price','volume','side','match_type').annotate(c=Count('id')).filter(c__gt=1)
print('duplicate_groups:', dups.count(), 'extra_rows:', sum(d['c']-1 for d in dups))
"
# 2) Neu duplicate_groups > 0: xoa row trung giu id nho nhat; ghi so da xoa vao gates.md
# 3) Ghi chu: toan bo row dnse_ws ngay 22/12 truoc thoi diem deploy P0 bi o nhiem boi bug PR #747 (khong dung lam bang chung AC3)
# 4) Don consumer chet trong dnse_ws_bridge (idle > 3600000ms va pending == 0)
docker exec vninvest-core-redis redis-cli --raw -n 3 XINFO CONSUMERS vninvest:ticks:VNM dnse_ws_bridge
# XGROUP DELCONSUMER vninvest:ticks:<SYM> dnse_ws_bridge <consumer_name>
# 5) Verify env moi trong container (khong lo secret)
docker exec vninvest-core-api sh -c 'for v in DEPTH_CHART_WS_ENABLED DEPTH_CHART_STALE_SECONDS QUEUE_ROUTING_SPLIT_ENABLED; do echo "$v=$(printenv $v || echo UNSET)"; done'
```
---

## 7. AC bắt buộc

- **AC1 Provenance (REST không nhãn `dnse_ws`, dedup `rest:`):**
  Lệnh: `manage.py test market_data.tests.test_dnse_ws_publish_source_1222 --noinput` trên VPS image `:cutover` + DB tạm.
  Pass: `_publish_intraday_stream` không ghi `source=dnse_ws`/`leader_fence`; 2 lần publish cùng nội dung từ REST => cùng `dedup_key` dạng `rest:...` và đúng 1 row `IntradayTick`; WS writer vẫn `source=dnse_ws` + `dedup_key=ws:{symbol}:{entry_id}`.

- **AC2 Consumer name ổn định:**
  `test_default_consumer_name_has_no_pid`: `bridge_consume_once` với consumer=None => `bridge-{hostname}` (không chứa pid). XAUTOCLAIM giữ nguyên.
  Pass: tên ổn định; test chứng minh 2 lần gọi cùng process khác pid không sinh 2 consumer.

- **AC3 Log `frames_skipped` throttle:**
  `test_frames_skipped_log_throttled` (mock clock): 2 frame `not is_trade` trong 60s => 1 log; +61s => log thứ 2; nội dung log có `sorted(data.keys())` + `msg_type`, KHÔNG có value của frame.
  Pass: đúng số log, không lộ dữ liệu.

- **AC4 Compose passthrough verify (B9 - CHƯA CHẠY):**
  Coordinator commit `docker-compose.prod.yml` (§6.4) rồi:
  `docker exec vninvest-core-api sh -c 'for v in DEPTH_CHART_WS_ENABLED DEPTH_CHART_STALE_SECONDS QUEUE_ROUTING_SPLIT_ENABLED; do echo "$v=$(printenv $v || echo UNSET)"; done'` => 3 giá trị khác `UNSET`; kiểm cả 5 service core có `QUEUE_ROUTING_SPLIT_ENABLED`.
  Hiện trạng: `CHƯA CHẠY` (worker B6 không sửa compose).

- **AC5 Regression S3/S7 không đỏ mới so baseline `57cd89f64`:**
  `manage.py test market_data.tests.test_dnse_ws_stream_dedup market_data.tests.test_dnse_ws_stream_config_session market_data.tests.test_dnse_ws_stream_runtime market_data.tests.test_dnse_ws_stream_prodpath market_data.tests.test_dnse_ws_stream_live_frames market_serving.tests.test_depth_chart_ws_0122 --noinput` (+ các module S3/S7 liên quan của audit gate 92 test).
  Baseline sha `57cd89f64`; baseline count **CHƯA ĐO** (audit ghi mục tiêu 92 S3/S7 + 125 regression).

- **AC6 Audit SQL 22/12 sau deploy (B9 - CHƯA CHẠY):**
  Chạy block §6.6; pass: `duplicate_groups` = 0 sau dọn (ghi số trước: 215 groups/287 extra), `total_labeled_dnse_ws` trước deploy được đánh nhãn "ô nhiễm"; consumer chết đã dọn (`XINFO CONSUMERS` giảm từ 104).

---

## 8. Test matrix (B6)

- Unit: provenance publish (source/không fence), coerce `dnse_ws` từ REST, consumer name, log throttle.
- Integration (VPS, Redis db15 + Postgres tạm): REST publish 2 lần => 1 row `rest:`; WS writer chain => `ws:` row.
- Regression: AC5 list.
- Mutation: 3 defect §9.
- Live/post-deploy: AC4/AC6 `CHƯA CHẠY`.

---

## 9. Evidence plan (evidence-verify)

- **Invariants:** (1) `source` của row = `source` của entry; (2) nhánh dedup tách bạch: `dnse_ws` <=> `ws:{symbol}:{entry_id}`, còn lại <=> `rest:<sha>` ổn định; (3) entry WS thật không bị mất khi replay đã ack (idempotent); (4) không row `dnse_ws` nào sinh từ REST publish.
- **Refusal semantics:** REST caller truyền `dnse_ws` => coerce `rest` + warning (không raise để không mất tick); entry timestamp hỏng => dead-letter + ack (không treo pending).
- **Planted-bug dự kiến (mỗi cái phải làm check ĐỎ):**
  1. Trả lại `'source': 'dnse_ws'` trong `_publish_intraday_stream` => AC1 ĐỎ.
  2. Bỏ `'source': 'dnse_ws'` khỏi `_build_stream_fields` WS writer => WS E2E ĐỎ.
  3. Dùng lại `os.getpid()` trong consumer name => AC2 ĐỎ.
- **Verify-ledger:** row cho từng property trên trong `docs/evidence/dnse-ws-provenance-fix-1222/gates.md` (mục live-fix provenance) + `verify-ledger.tsv` nếu dùng; status `holds` chỉ sau RED evidence.

---

## 10. Rủi ro & giảm thiểu

1. **Sửa provenance làm mất tick REST** -> coerce thay vì raise; giữ try/except hiện hữu; test 2 lần publish.
2. **Nhãn lịch sử 22/12 bị ô nhiễm** -> không dùng làm bằng chứng; B9 dọn theo §6.6.
3. **Consumer cũ còn pending** -> XAUTOCLAIM giữ pending an toàn trước khi dọn consumer (chỉ xoá consumer idle & pending=0).
4. **Compose passthrough không tới container** -> verify `printenv` từng service ở B9 (như S5b).
5. **Cache intraday_tape 300s** -> replay trong 300s vẫn bị dedup `rest:`; sau 300s entry mới nhưng cùng nội dung => cùng `rest:` key => 1 row (test chứng minh).
6. **Log chẩn đoán lộ dữ liệu** -> chỉ log tên key + msg_type.

---

## 11. Deploy & rollback

- B9 (coordinator): merge PR -> `bash scripts/deploy-staging.sh` trên `/opt/vninvest`; commit compose passthrough riêng; verify env; chạy §6.6 audit/dọn; verify live `frames_trade > 0` (DEC-06).
- Rollback = `git revert <commit này>` (hành vi cũ REST label) + redeploy; không migration DB; dữ liệu WS thật không bị ảnh hưởng.

---

## 12. LIMIT

Tối đa **3 vòng** audit/fix mỗi bước. Lỗi hạ tầng không tính. Quá 3 vòng => blocker + partial state.

---

## 13. Commit

```
docs(plan): DNSE-WS-PROVENANCE-FIX-1222 - Slice1 P0 theo audit, go nhan gia dnse_ws o REST publish
```

Chỉ file `docs/PLAN_DNSE_WS_PROVENANCE_FIX_1222.md`. Không push.

---

## 14. CHƯA XÁC MINH

1. Baseline regression `92 S3/S7 + 125` (số audit) - CHƯA ĐO lại.
2. Hành vi `frames_trade > 0` sau deploy - phụ thuộc phiên và DEC-06 (`CHƯA CHẠY`).
3. Compose passthrough thật (coordinator B9) - `CHƯA CHẠY`.
4. Audit/dọn duplicate 22/12 (AC6) - `CHƯA CHẠY`; số 215 groups/287 extra là đo trước dọn.
5. Số consumer chết 104 là thời điểm đo; sau dọn cần đo lại.
6. `source` từ `_fetch_intraday_frame` có thể là `None|native|VCI|KBS|DNSE` - nhãn `rest_<x>` đã chốt nhưng giá trị live từng provider chưa đo.
7. Sentry/access log query string - ngoài slice provenance (đã có ở S5b).