# B3 verdict - DNSE-WS-PROVENANCE-FIX-1222 (auditor 1: subq-oc)

- Ngay: 2026-12-22
- Doi tuong: `docs/PLAN_DNSE_WS_PROVENANCE_FIX_1222.md` @ `1412b762f` (worktree `D:\Mujoco Projects\wt\dnse-ws-provenance-fix-1222`)
- Nguon quyet dinh: `HANDOFF_DNSE_MASTER_PLAN_AUDIT_DECISIONS_AND_EXECUTION_2026-12-22.md` Slice 1 (:140-184), CONTRA-1 (:37-44), DEC-07 (:59).
- Identity (system-reported theo dispatch):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - worker/coder du kien: `opencode/hy4-flash-free#high`
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode/nemotron-3.5-super-vl-free#xhigh`
  - highest-variant: theo dispatch tung slot.
  - Ghi chu: plan §1:22 van ghi auditor 2 = `opencode-go/beam-contributor#max`; beam da bi Owner loai khoi pool 2026-12-22 (R4).
- Claim: `origin/vnsc-claims:DNSE-WS-PROVENANCE-FIX-1222.json` in-progress (heartbeat 2026-12-22T09:29Z); khong mutate claim (chi doc + verdict).

## Verdict

**AGREE + reservation** - 0 blocker, 0 major. Chuoi CONTRA-1 dung; fix provenance dung huong; consumer rename an toan voi XAUTOCLAIM; log khong lo value; ranh gioi compose B9 dung. R1-R6 duoi day phai dong trong evidence/B9.

## Bang kiem AC

| AC | Do duoc? | Nhan xet |
|---|---|---|
| AC1 provenance | CO (kem R1) | `manage.py test market_data.tests.test_dnse_ws_publish_source_1222`; test file ton tai (`market_data/tests/test_dnse_ws_publish_source_1222.py`). Assertion cu (source=dnse_ws + leader_fence) o :42-43 va chain :114-120 se duoc dao dung. Nhung chain test skip neu thieu `DNSE_LIVE_FIX_REAL_REDIS=1` (`:94-96`) va can `REDIS_URL` db15 (`:96`); AC1 khong ghi env nay (R1). |
| AC2 consumer name | CO | `test_default_consumer_name_has_no_pid`; doi `dnse_ws_stream.py:639`. XAUTOCLAIM `:659` claim theo group/min_idle, ack theo entry id (`:716,:720`), khong phu thuoc consumer name -> pending cu an toan. |
| AC3 log throttle | CO | Log de xuat chi `sorted(data.keys())` + `msg_type` tai `:941-943`; khong in value. Test 2 frame/60s -> 1 log, +61s -> 2. Ghi chu: `_last_skipped_log_ts` module-level can reset trong test (minor). |
| AC4 compose verify | B9 - CHUA CHAY | Dung ranh gioi: worker B6 khong sua compose; lenh `printenv` chi in flag, khong secret. Mapping 3 bien vao core-api + 5 service nhu handoff. |
| AC5 regression S3/S7 | CO | 6 module trong danh sach deu ton tai (da glob): `test_dnse_ws_stream_{dedup,config_session,runtime,prodpath,live_frames}`, `market_serving.tests.test_depth_chart_ws_0122`. Baseline count plan ghi CHUA DO - dung (L-G02). |
| AC6 audit/don 22/12 | B9 - CHUA CHAY | SQL §6.6:133-140 concrete; consumer cleanup :143-145 la template voi `<SYM>/<consumer_name>` (R5). Date hardcode 2026-12-22. |

## Tra loi 7 trong tam

1. **EVIDENCE-START:** DU 3 dong (plan:9-13): baseline do + lenh tai hien; critical property + nhaps 6 cau (State/Transitions/Preconditions/Postconditions/Invariants/Liveness/Values/Refusal); vi tri verify-ledger `docs/evidence/dnse-ws-provenance-fix-1222/gates.md`. Dat checklist workflow. (Dong 1 dung SQL placeholder tro §6.6 - chap nhan duoc, nen paste lenh that.)

2. **CONTRA-1:** DUNG chuoi nhan qua.
   - `_publish_intraday_stream` (`vnbroker_adapter.py:263-290`) chi co **1 caller** production: cache-miss REST `:1521-1532` (grep toan packages = 1 ngoai tests). Khong phai WS.
   - Nhan `dnse_ws` -> bridge `source == 'dnse_ws'` (`dnse_ws_stream.py:580-581`) -> `dedup_key=ws:{symbol}:{entry_id}` thay vi `build_rest_dedup_key(...)` `:582-595` + `rest_seen` `:709`.
   - Cache `intraday_tape:{symbol}` TTL 300s (`vnbroker_adapter.py:1535`); moi cache-miss XADD lai voi entry_id moi => moi row la mot dedup_key moi; unique constraint `uniq_intraday_tick_dedup_key` (`market_data/models.py:368-375`) khong conflict => row trung. Co che audit mo ta DUNG.
   - Them hau qua: entry REST mang nhan dnse_ws + `leader_fence` muon tu WS nen co the bi fence-filter `:571` drop nhu entry WS cu (mat tick). Fix bo `leader_fence` lam filter vo hieu (dung).

3. **Fix design:** DUNG huong. Caller `rest_{source}` luon khac `dnse_ws`; `_build_stream_fields` WS writer (`dnse_ws_stream.py:876-887`) khong bi dung - dung non-goal. Grep consumer: khong co production filter `source='rest'` hay `source='dnse_ws'` ngoai `dnse_ws_stream.py:571,580`; cac filter `vnbroker_intraday` nam o duong IntradayBar/data_ingest khac (`data_ingest/tasks.py:382,445,2838`), khong phai tick bridge. Khong thay consumer bi pha. Tuy nhien xem R2 (dedup key co source).

4. **Consumer name:** Bo pid AN TOAN voi XAUTOCLAIM hien tai: `xautoclaim(sk, group, consumer, min_idle_time=claim_idle_ms, ...)` `:659` claim pending cua bat ky consumer cu nao qua idle; sau do `_build_tick_row_from_stream` + upsert idempotent qua dedup_key; ack theo entry id `:716,720`. Ten moi chi tao consumer moi tren cung host; 104 consumer cu duoc don o B9 (idle + pending=0) - dung.

5. **Log frames_skipped:** an toan: chi `sorted(data.keys())` + `msg_type`, khong value. Throttle bang `self.now_fn()` (clock tiem duoc) - test khoa duoc. Khong in secret.

6. **Compose/claim:** Ranh gioi plan dung (worker khong sua compose; coordinator B9). Rui ro van hanh: claim CAS liet ke `docker-compose.prod.yml` voi `denyExemptions: []` trong khi `docs/CLAIMS.md:880` deny-list `docker-compose*.yml`; neu hook deny-list dang bat, commit B9 can exemption/co che coordinator (tien le `a4ad396b7` da commit compose o S5b). Plan nen ghi ro cach commit (R3).

7. **AC1-AC6 do duoc; AC6 o B9:** dung. Baseline `92 S3/S7 + 125 regression` la so audit, plan ghi **CHUA XAC MINH/CHUA DO** (`:70,:172,:237`) - dung L-G02, khong suy dien PASS. AC6 co SQL cu the (tru date hardcode - R5).

## Reservations (khong chan)

- **R1 - AC1 chain test bi skip mac dinh.** `RealRedisPublishChainTests` skip neu `DNSE_LIVE_FIX_REAL_REDIS != '1'` va assert `'/15' in settings.REDIS_URL` (`test_dnse_ws_publish_source_1222.py:94-96`). AC1 phai ghi ro env + Redis db15 (plan §8 da noi integration db15 nhung AC1 thieu lenh).
- **R2 - Dedup key van phu thuoc `source`.** `build_dedup_key` hash ca `source` (`tick_dedup.py:46-56`), nen tick giong het tu `rest_vci` va `rest_kbs` van la 2 row. Handoff cho phep nhan phang `'rest'` (handoff:148); plan chon `rest_<provider>`. Neu muc tieu la dedup theo noi dung, can chot: nhan provenance luu rieng / dung `'rest'` cho dedup, hoac ghi ro gioi han nay.
- **R3 - Claim/compose.** `docker-compose.prod.yml` trong claim nhung `denyExemptions: []`; B9 can ghi ro ai commit va bang co che nao (exemption/trailer `Claim-Deny-List:`/coordinator authority). Khong chan code B6.
- **R4 - Identity stale.** Plan §1:22 ghi auditor 2 `opencode-go/beam-contributor#max`; dispatch thuc te `opencode/nemotron-3.5-super-vl-free#xhigh` (beam bi loai khoi pool 2026-12-22). Cap nhat plan/evidence truoc closeout de khong sai ho so audit.
- **R5 - AC6 script hoa.** SQL hardcode `timestamp__date='2026-12-22'`; nen tham so hoa ngay deploy. Buoc don consumer la template `<SYM>/<consumer_name>`, chua co lenh chon idle>3600000ms & pending=0 tu `XINFO CONSUMERS`.
- **R6 - Log throttle state.** `_last_skipped_log_ts` module-level dung chung giua cac instance/test; test phai reset truoc khi assert 2 log.

## Diem dung can giu

- Chuoi CONTRA-1 va ket luan "loi o `_publish_intraday_stream`, khong phai `_build_stream_fields`" - dung.
- Giu nhanh WS `ws:{symbol}:{entry_id}` va khong dung WS writer.
- Coerce `dnse_ws` -> `rest` + warning thay vi raise (khong mat tick).
- Bo `leader_fence` o REST publish (fence filter vo hieu dung cach).
- Consumer name bo pid + giu XAUTOCLAIM; don consumer cu o B9.
- Log chi key/msg_type co throttle.
- Compose passthrough chi 3 bien flag, coordinator B9; khong UI moi.
- Khong migration DB, khong doi budget/circuit, khong noi tran subscription.
- AC5 baseline CHUA DO duoc ghi trung thuc.

## CHUA XAC MINH / CHUA DO

- Baseline `92 S3/S7 + 125 regression` - so audit, CHUA DO lai.
- `frames_trade > 0` live sau deploy (DEC-06) - CHUA CHAY.
- Compose passthrough that + audit/don duplicate 22/12 + consumer cleanup - B9 CHUA CHAY.
- Nhan `rest_<x>` live tu tung provider (`source` tu `_fetch_intraday_frame` co the None/native/VCI/KBS/DNSE) - plan §14:242 da ghi CHUA XAC MINH.
- Cross-source dedup REST vs WS: hai khong gian key khac nhau (`rest:` vs `ws:`), nen cung 1 lenh khop tu ca 2 nguon van co the 2 row - gioi han con lai, khong phai muc tieu cua slice nay.

## Phuong phap & gioi han

- Da mo/doc: plan, handoff Slice 1/CONTRA-1/DEC-07, `vnbroker_adapter.py:263-290,1505-1537`, `dnse_ws_stream.py:560-725,862-946`, `tick_dedup.py:45-144`, `market_data/models.py:340-377`, `settings.py` beat bridge, test `test_dnse_ws_publish_source_1222.py`, cac module AC5.
- Da grep caller `_publish_intraday_stream`, `source=`/`vnbroker_intraday`/`rest`, queue/test module.
- Khong doc verdict slot kia truoc khi chot; khong chay test; khong SSH VPS; khong sua worktree.