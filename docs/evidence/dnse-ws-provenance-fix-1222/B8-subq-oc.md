# B8 verdict - DNSE-WS-PROVENANCE-FIX-1222 (auditor 1: subq-oc)

- Ngay: 2026-12-22
- Doi tuong: code @ `99d56874a` (HEAD), plan @ `1412b762f`, B4 consensus @ `67fb16ce0`, gates @ `gates.md`, B3 final cua toi @ `a1555ad45`. Diff `67fb16ce0..99d56874a`.
- Da doc: plan, `B4-consensus.md`, `gates.md`, B3 final, diff code/tests/evidence. Khong doc verdict B8 slot kia truoc khi chot.
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - planner: `opencode-go/subq-savant-1.4-free#max`
  - coder: `opencode/hy4-flash-free#high`
  - auditor 1 (toi): `opencode/subq-savant-1.4-free#max`
  - auditor 2: `opencode/nemotron-3.5-super-vl-free#xhigh`
  - highest-variant: theo dispatch tung slot.
- Claim: `origin/vnsc-claims:DNSE-WS-PROVENANCE-FIX-1222.json` in-progress; khong mutate claim (chi doc + chay kiem chung + verdict).

## Verdict B8

**PASS** - 0 blocker, 0 major. 9/9 targeted OK 0 skipped (gồm 2 chain real Redis db15), regression subset 95 OK (1 skip ngoài phạm vi provenance), mutation trả lại nhãn dnse_ws làm ĐỎ đúng 3 test, AC6 read-only khớp 2585/215/287 và --apply trên DB tạm xoá đúng 2 row giữ min(id), teardown sạch.

## So lieu tu chay (VPS staging)

Moi truong: image `vninvest-core-api:cutover`, code mount tu HEAD `99d56874a`, DB tam rieng `b8prov_*`, Redis db15 rieng, `DNSE_LIVE_FIX_REAL_REDIS=1`, network `vninvest-staging_vninvest_network`, teardown DROP ... WITH (FORCE) + DEL key.

| # | Gate | Ket qua |
|---|---|---|
| 1 | Targeted `market_data.tests.test_dnse_ws_publish_source_1222` | Found 9 / **Ran 9 tests in 4.890s / OK** / exit 0, **0 skipped** (file co 7 unit + 2 `RealRedisPublishChainTests`; ca 2 chain chay that tren Redis db15) |
| 2 | Regression subset AC5 (6 module S3/S7: dedup, config_session, runtime, prodpath, live_frames, depth_chart_ws_0122) | Found 95 / **Ran 95 tests in 3.892s / OK (skipped=1)** / exit 0; skip duy nhat = depth chart Redis integration (can `DEPTH_CHART_REDIS_INTEGRATION=1` + db3, ngoai provenance) |
| 3 | Mutation: tra lai `'source': 'dnse_ws'` trong `_publish_intraday_stream` (ban copy VPS) | **FAILED (failures=3)** / exit 1: `test_publish_intraday_stream_does_not_label_dnse_ws`, `test_publish_rejects_dnse_ws_from_rest_caller`, `test_rest_publish_to_bridge_db_chain` |
| 4 | AC6 read-only tren staging that (`--date 2026-12-22`, khong `--apply`) | `total_labeled: 2585` / `duplicate_groups: 215` / `extra_rows: 287` - khop EVIDENCE-START va gates |
| 5 | AC6 `--apply` tren DB tam seed 4 row (1 nhom 3 trung + 1 unique) | audit `4/1/2` -> `deleted_duplicate_rows: 2` -> audit lai `2/0/0` (giu min id theo code `Min('id')`) |
| 6 | `manage.py check` | exit 0 |
| 7 | Teardown | Redis db15 = **0 key**; **0 DB `b8prov_*`** con lai |

## Kiem 3 diem sua bang code

| Diem | Ket qua | Bang chung |
|---|---|---|
| Adapter `_publish_intraday_stream` | DUNG | `vnbroker_adapter.py:263-291`: them `*, source='rest'`; `src=...lower()`; `src.startswith('dnse_ws')` -> warning + `src='rest'`; bo doc `dnse:ws:fence`; XADD `'source': src`, khong `leader_fence` |
| Caller `fetch_intraday_tape` | DUNG | `vnbroker_adapter.py:1532-1533`: `source=f"rest_{str(source or 'native').lower()}"`; cache TTL 300s giu nguyen `:1536` |
| Consumer name + log | DUNG | `dnse_ws_stream.py:640`: `bridge-{hostname}` bo pid, comment concurrency idempotent; XAUTOCLAIM giu `:660`; log throttle `:944-950` bang `self.now_fn()`, chi `sorted(data.keys())` + `msg_type`, khong value |

## Ghi chu (khong chan)

- **N1 - Dedup van phu thuoc `source`:** `build_dedup_key` hash ca `source` (`tick_dedup.py:46-56`), nen tick y het tu `rest_vci` va `rest_kbs` van la 2 row. Handoff cho phep nhan phang `'rest'`; neu can dedup cheo provider thi phai tach provenance khoi key. Slice nay khong tuyen bo dedup cheo - ghi nhan.
- **N2 - Claim/compose:** `docker-compose.prod.yml` trong claim nhung `denyExemptions: []`, trong khi compose thuoc deny-list (`docs/CLAIMS.md:880`). B9 coordinator phai co co che commit (exemption/trailer/authority) - giong S5b `a4ad396b7`.
- **N3 - Identity plan stale:** plan §1 ghi auditor2 `opencode-go/beam-contributor#max`, dispatch thuc te `opencode/nemotron-3.5-super-vl-free#xhigh` (beam da bi loai khoi pool). Cap nhat plan/evidence truoc closeout.
- **N4 - AC6 script:** date hardcode default 2026-12-22; buoc don consumer van la template `<SYM>/<consumer_name>` chua script hoa (B9).
- **N5 - Log throttle state module-level** (`_last_skipped_log_ts`): test phai reset (da lam trong test).
- **N6 - Cross-source REST vs WS:** hai khong gian key (`rest:` vs `ws:`), cung 1 lenh khop tu 2 nguon van co the 2 row - gioi han con lai, ngoai muc tieu slice.

## Diem dung can giu

- CONTRA-1 chain: chi caller cache-miss REST, nhan dnse_ws -> `ws:{symbol}:{entry_id}`, cache 300s -> duplicate; fix o `_publish_intraday_stream`, khong dung WS writer `_build_stream_fields`.
- Bo `leader_fence` o REST publish (fence filter chi ap entry dnse_ws that).
- Coerce `dnse_ws` -> `rest` + warning, khong raise (khong mat tick).
- Consumer name on dinh theo host + giu XAUTOCLAIM; don consumer cu o B9.
- Log chi key + msg_type, throttle 60s.
- Compose passthrough B9 (worker khong sua compose); khong migration DB; khong doi budget/circuit.

## CHUA CHAY

- AC4 compose passthrough + verify env trong container - B9 coordinator.
- AC6 xoa duplicate that ngay 22/12 + don consumer chet - B9 coordinator (read-only da khop 2585/215/287; --apply da kiem tren DB tam).
- Live `frames_trade > 0` sau deploy (DEC-06) - B9.
- Baseline 92 S3/S7 + 125 regression cua audit - subset 95 S3/S7 da chay OK; con lai CHUA DO day du.

## Phuong phap & gioi han

- Da mo/doc: plan, B4, gates, adapter `:255-299,1505-1537`, `dnse_ws_stream.py:630-726,860-954`, `tick_dedup.py`, `market_data/models.py`, test provenance, 6 module AC5, script AC6.
- Da chay tren VPS: targeted 9, subset 95, mutation, AC6 read-only staging + apply DB tam, check, teardown verify.
- Khong doc verdict B8 slot kia; khong sua source trong worktree (mutation tren ban copy /tmp).