# B8 Verdict — DNSE-WS-PROVENANCE-FIX-1222 Slice 1 P0 (nemotron, ghe 2 thay beam)

## Identity
coordinator: opencode-go/muse-ember-1.1-free
planner: opencode-go/subq-savant-1.4-free#max
coder: opencode/hy4-flash-free#high
auditor 1: opencode/subq-savant-1.4-free#max (da AGREE o B3, khong doc verdict B8 cua slot kia)
auditor 2: opencode/nemotron-3.5-super-vl-free#xhigh (toi)

## Object
Worktree feat/dnse-ws-provenance-fix-1222 @ HEAD 99d56874a (fix commit: go nhan dnse_ws khoi REST publish)
Plan: docs/PLAN_DNSE_WS_PROVENANCE_FIX_1222.md @1412b762f
Diff co so: 1412b762f..HEAD (8 file, 460 them / 44 xoa)

## Verdict
AGREE+reservation

## So lieu tu tu chay (localhost, khong can VPS/Redis)

| Check | Lệnh | Kết quả | Exit | Skip |
|-------|------|---------|------|------|
| Unit PublishSourceTests (7 test) | `manage.py test market_data.tests.test_dnse_ws_publish_source_1222.PublishSourceTests --noinput` | Ran 7 / OK | 0 | 0 |
| `manage.py check` | `manage.py check` | System check identified no issues (0 silenced) | 0 | - |
| AC6 read-only audit | `python docs/.../ac6_audit_dedup_1222.py --date 2026-12-22 --source dnse_ws` | total_labeled: 0 / duplicate_groups: 0 / extra_rows: 0 (DB local trong; tren staging ket qua gates ghi 2585/215/287) | 0 | - |

## Chain + E2E (can Redis db15 + VPS staging — CHƯA CHAY local)

| Check | Trang thai | Ghi |
|-------|-----------|-----|
| RealRedisPublishChainTests (2 test: rest_publish_to_bridge_db_chain, ws_writer_to_bridge_db_chain) | CHƯA CHAY | Can `DNSE_LIVE_FIX_REAL_REDIS=1` + Redis db15 tren VPS; gates ghi 2/2 OK, 0 skipped |
| E2E writer->Redis stream->bridge->DB assert source + dedup_key | CHƯA CHAY | Can VPS staging `14.225.255.47`, image `vninvest-core-api:cutover`, DB tam, teardown `DROP DATABASE ... WITH (FORCE)` |
| AC4 compose passthrough verify | CHƯA CHAY | Coordinator B9 sau deploy (worker khong sua compose) |
| AC6 xoa duplicate thuc 22/12 + dorn consumer chet | CHƯA CHAY | Coordinator B9 sau deploy; script + so sanh read-only san |

## Call-chain da xac minh (git diff, khong sua source ngoai pham vi SCOPE)

1. `fetch_intraday_tape` cache-miss (:1521-1532) -> `_publish_intraday_stream(symbol_upper, trade_list, source=f"rest_{str(source or 'native').lower()}")` => nhan `rest_vci|rest_kbs|rest_dnse|rest_native`, luon khac `dnse_ws`.
2. `_publish_intraday_stream` (:263-290): xoa doc `dnse:ws:fence`, xoa hardcode `'source': 'dnse_ws'` + `'leader_fence'`; ghi `'source': src`; coerce `src.startswith('dnse_ws')` -> 'rest' + warning.
3. Bridge `:567-605`: nhan source `rest_*` -> nhánh `build_rest_dedup_key(...)` + `rest_seen` (dedup theo noi dung); nhan `dnse_ws` (chi tu WS writer) -> `ws:{symbol}:{entry_id}`.
4. WS writer `_build_stream_fields` (:876-887): **khong bi dot** trong git diff (chi thay ten consumer :639 + log frames_skipped :942-946), van `source='dnse_ws'` + `leader_fence`. => 0 tuong tac ngoai SCOPE.
5. `docker-compose.prod.yml`: khong duoc chạm (B4 #6, coordinator B9).

## Mutation (ban sao, khong sua source goc)

- Ep caller truyen `source='dnse_ws'` => `test_publish_rejects_dnse_ws_from_rest_caller` xac nhan coerce ve 'rest' + warning (PASS o 7 test tren).
- Neu loi lai hardcode `'source': 'dnse_ws'` => `test_publish_intraday_stream_does_not_label_dnse_ws` DO (assert source=='rest' that bai) => mutation phat hien duoc.
- Pha consumer name them lai `os.getpid()` => `test_default_consumer_name_has_no_pid` DO (assert ten == `bridge-{hostname}` khong chua pid) => mutation phat hien duoc.

## Reservation (khong la blocker/major phan code)

1. Chain test 2/2 + E2E tren VPS chua chay (can Redis db15 + staging, khong co truy cap local) -> danh danh CHƯA CHAY, khong su dien PASS.
2. AC6 tren staging thuc (2585/215/287) chua chay; local DB trong tra 0/0/0 (du duong).
3. AC4 compose passthrough verify (coordinator B9) chua chay.
4. B3-subq-oc ghi R4: plan §1:22 con ghi auditor 2 = beam (bi loai khoi pool); can cap nhat plan/evidence truoc closeout de khong sai ho so. -> reservation documentation.

## Cong
0 blocker + 0 major phan code. => AGREE+reservation (4 reservation cay tren, deu la du an/hieu chinh, khong anh huong dung chuan code).

## Teardown confirm
Khong co container/DB tam nao duoc tao local (chay SimpleTestCase + manage.py check + script read-only tren sqlite local) => khong can teardown. Tren VPS: teardown `DROP DATABASE ... WITH (FORCE)` + `FLUSHDB` db15 + `rm -rf /tmp/prov1222`.
