# B3 Verdict — DNSE-WS-PROVENANCE-FIX-1222 Slice 1 P0 (nemotron, ghe 2 thay beam)

## Identity
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/subq-savant-1.4-free#max
worker du kien: opencode/hy4-flash-free#high
auditor 1: opencode/subq-savant-1.4-free#max (khong doc verdict slot kia)
auditor 2: opencode/nemotron-3.5-super-vl-free#xhigh (toi)

## Object
docs/PLAN_DNSE_WS_PROVENANCE_FIX_1222.md @ 1412b762f (worktree feat/dnse-ws-provenance-fix-1222, HEAD 1412b762f)
Nguon quyet dien: HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md Slice 1 (:140-184), CONTRA-1 (:37-44), DEC-07 (:59)

## Verdict
AGREE+reservation

## Checklist B3 (bat buoc)
- EVIDENCE-START 3 dong: DU (d:11 baseline, d:12 critical property + 6 cau hoi nhap, d:13 verify-ledger). => Khong bi NEED_REVISION theo luat workflow.
- Muc Evidence plan (An 9): DU (invariants 4, refusal semantics, planted-bug 3 defect, verify-ledger gates.md+verify-ledger.tsv). => Khong bi NEED_REVISION.

## Tat ca citation plan:line da tu xac minh duy code (khong su dung bao cao khac)
| Citation | Noi dung | Ket luan |
| vnbroker_adapter.py:263-290 | _publish_intraday_stream; :273-276 doc dnse:ws:fence; :286 source='dnse_ws'; :287 leader_fence | DUNG |
| vnbroker_adapter.py:1521-1532 | cache-miss _fetch_intraday_frame :1521; _publish_intraday_stream :1532; cache 300s :1535 | DUNG |
| dnse_ws_stream.py:567-605 | _build_tick_row_from_stream; WS :580-581 dedup ws:{symbol}:{entry_id}; REST :582-595 build_rest_dedup_key | DUNG |
| dnse_ws_stream.py:639 | consumer = f"{prefix}-{hostname}-{os.getpid()}" | DUNG (con hien co pid) |
| dnse_ws_stream.py:709 | rest_seen: dict[tuple, int] = {} | DUNG |
| dnse_ws_stream.py:876-887 | _build_stream_fields WS writer co source='dnse_ws' :885 + leader_fence :886 | DUNG (non-goal, khong sua) |
| dnse_ws_stream.py:940-946 | is_trade; metric frames_skipped :942 (chua co log throttle) | DUNG (co metric, chua co log) |
| settings.py:738-742 | bridge-dnse-ws-ticks-5s task/schedule/queue | DUNG |
| tick_dedup.py:64 | build_rest_dedup_key (rest: prefix, deterministic) | DUNG |
| tick_dedup.py:125 | assign_rest_dedup_keys (per-batch seen dedup) | DUNG |
| models.py:371 | UniqueConstraint uniq_intraday_tick_dedup_key tren dedup_key (dedup_key>'') | DUNG |
| models.py:615 | bulk_create(ignore_conflicts=True) | DUNG |

## Findings (tu mo code that)

1. CONTRA-1 chuoi nhan quan (CRITICAL) - XAC MINH DUOC:
   - _publish_intraday_stream chi co 1 caller: fetch_intraday_tape cache-miss (:1532). Khong phai WebSocket.
   - Cache intraday_tape:{SYMBOL} TTL 300s (:1535) -> het han -> fetch lai -> XADD lai -> entry_id moi -> dedup_key ws:{symbol}:{entry_id} moi (unique constraint nhung key khac nhau => khong bi chuan boi ignore_conflicts=True) -> row IntradayTick bi tram.
   - Dinh luong: ~26 lan cache-miss x ~100 trade/lua => ~2.585 row, khop baseline EVIDENCE-START d:11 (dnse_ws 2.585, duplicate_groups 215, extra_rows 287).
   - Ket luan: plan dung xoa source='dnse_ws' o REST, dung rest_{native} de bridge di nhanh build_rest_dedup_key + rest_seen.

2. Provenance fix (An 6.1): DUNG. Xoa doc dnse:ws:fence + source='dnse_ws' + leader_fence; caller :1532 gui source=f"rest_{str(source or 'native').lower()}" => rest_vci|rest_kbs|rest_dnse|rest_native, luon khac 'dnse_ws' => bridge :580-595 di nhanh REST (build_rest_dedup_key + rest_seen). Khong dung _build_stream_fields (:876-887). => Sua triet de CONTRA-1.

3. Nhan moi rest_{native} - consumer vo?: Grep toan repo: KHONG co production consumer loc IntradayTick.source='dnse_ws' hoac 'rest' (chi test + logic bridge _build_tick_row_from_stream :571,:580). data_ingest/tasks.py:2838-2840 loc source='vnbroker_intraday'/'dnse_system' (backfill bars, khac nhan REST cache-miss). synthesize_intraday_bars_from_ticks (:3399) doc TAT CA ticks khong filter source. => Khong consumer production vo. Nhung plan KHONG ghi rong phan tich tac dong nay (gap documentation). Reservation.

4. Consumer name ong dinh theo host (An 6.2, CONTRA-6): :639 -> f"{prefix}-{hostname}" (bo os.getpid()). Hai bridge cung host (worker concurrency 4, moi task chay bridge_consume_once) cung ten consumer => XAUTOCLAIM/XREADGROUP chia entry; upsert idempotent qua dedup_key (:615 ignore_conflicts=True, :723-724 rest_seen per-batch) => khong mat pending. Plan ly do bang idempotency nhung khong de xuong truong hop concurrency 4. Reservation nho.

5. AC6 audit/xoa du lieu 22/12 (An 6.6): SQL field names thuc (symbol,timestamp,price,volume,side,match_type models.py:345-354) => chay duoc nguyen van. Nhung SQL chi AUDIT (read-only), chua co DELETE SQL thuc te (mo trong comment #2). Xoa duplicate giu id nho nhat an toi voi derived data (bars tong hop theo time bucket, khong tham chieu tick ID; cung noi dung => giu min id luu thong so OHLCV). Can them DELETE SQL vao plan. Reservation.

6. Regression/baseline (AC5): Liet ke 6 module regression. Test assert source='dnse_ws' o duong publish: test_dnse_ws_publish_source_1222.py (PR #747, assertion sai) - plan 6.5 bao dao assertion nhung AC5 KHONG liet ke file nay lam test se do. test_dnse_ws_stream_live_frames.py:171 loc source='dnse_ws' (con pass neu co WS tick). Baseline regression count CHUA DO (EVIDENCE-START d:10, plan d:70). Reservation.

## Tong hop
Du 3 dong EVIDENCE-START + muc Evidence plan. Tat da citation da xac minh duy code. Khong co blocker, khong co major phan code. => AGREE+reservation (4 reservation: consumer tac dong chua ghi rong, concurrency 4 chua de xuong, AC6 chua co DELETE SQL, AC5 chua liet ke test do voi doi tuong source).

## TBD
- AC4 compose passthrough verify (CHUA CHAY - coordinator B9).
- AC6 chay SQL thuc tren VPS (CHUA CHAY - B9).
- B8 cua Slice 1 (chua chay).
