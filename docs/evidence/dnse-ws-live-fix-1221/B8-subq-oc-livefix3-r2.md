# B8 re-audit - DNSE-WS-LIVE-FIX-1221 (live-fix-3, O1-O3) (auditor: subq-oc)

- Ngay: 2026-12-23
- Doi tuong: code @ `4218a7cd4` (HEAD), delta `90ff2539c..4218a7cd4`; verdict r1 cua toi `B8-subq-oc-livefix3.md` (`57d93716a`); gates.md muc live-fix-3 + probe.
- Da doc: verdict r1 cua toi (O1/O2/O3), gates.md (probe evidence), test delta `ProbeFrameTests`. Khong doc verdict slot kia truoc khi chot.
- Identity (system-reported):
  - coordinator: `opencode-go/muse-ember-1.1-free`
  - coder cac vong: subq-go / hy4
  - auditor (toi): `opencode/subq-savant-1.4-free#max`
  - highest-variant: `#max`.
- Claim: `origin/vnsc-claims:DNSE-WS-LIVE-FIX-1221.json` in-progress; khong mutate claim.

## Verdict

**AGREE + reservation R1** - 0 blocker, 0 major. O2 va O3 dong; O1 dong cho muc dich merge tren staging nho probe t=19/te=19, nhung con reservation ve do phu (1 symbol, 120s, chi phien lien tuc).

## So lieu tu chay (VPS staging)

Moi truong: image `vninvest-core-api:cutover`, code mount tu HEAD `4218a7cd4`, DB tam `lf3_r2_*`, Redis db15, network `vninvest-staging_vninvest_network`, teardown DROP ... WITH (FORCE).

| # | Gate | Ket qua |
|---|---|---|
| 1 | Targeted 44 (`bridge_starvation_1223` + `live_frames` + `runtime`) | Found 44 / **Ran 44 in 3.417s / OK (skipped=1)** / exit 0 - khop gates (1 skip la E2E real-Redis cua live_frames) |
| 2 | ProbeFrameTests (te BUY continuous, t khong side => UNKNOWN, session id "40" => NormalMatch) | nam trong 44, khong fail |
| 3 | Fixture keys vs SAMPLE_KEYS | khop dung 15/15: T, avgPrice, boardId, grossTradeAmount, highestPrice, isin, lowestPrice, marketId, matchPrice, matchQtty, multicastReceiveTime, openPrice, side, symbol, tradingSessionId |
| 4 | Teardown | Redis db15 = **0 key**; DB test cua run da DROP |

## O1-O3

| O | Ket qua | Danh gia |
|---|---|---|
| O1 te co bao phu trade? | **DONG cho merge (kem R1)** | Probe coordinator 23/12: `t=19, te=19, q=29` trong 120s VNM phien lien tuc, client vnbroker 3.12.0. Count bang nhau 1:1 la bang chung tot rang te phat lai trade trong cua so do; van chua chung minh danh tinh tung tick hay phu cac board/session khac (ATO/ATC, G4, thoa thuan). |
| O2 side encoding | **DONG** | Probe `SIDES {'BUY': 14, 'SELL': 5}` - side day du, khong phai B/S. Test `test_te_buy_side_kept_in_continuous` (te BUY -> `side=buy`, bridge -> BUY) va `test_t_frame_without_side_is_unknown` (t khong side -> UNKNOWN) PASS trong 44. |
| O3 fixture/session id | **DONG** | Probe `tradingSessionId` la CHUOI (`{'tradingSessionId=40': 38}`); fixture `_TE` co dung SAMPLE_KEYS + `tradingSessionId: '40'`; `test_string_session_id_maps_normal_match` PASS. |

## Reservation

- **R1 - Do phu probe con hep:** 1 symbol (VNM), 120s, chi phien lien tuc. Chua do ATO/ATC, cac board khac, put-through, hoac so sanh danh tinh tung cap (chi so count). Truoc/sau deploy nen theo doi `frames_trade` va `IntradayTick source=dnse_ws` trong it nhat 1 phien; neu thay mat tick o nhom khac thi mo lai O1. Khong chan merge vi day la staging va co fallback.

## Diem dung can giu

- Queue bridge -> `realtime_stream` (route/periodic/settings fallback) va test route that.
- Chi subscribe `trade_extra` (+quote), khong con `trade`; probe cho thay 19/19 trong phien lien tuc.
- Map 10/30/40/80/99; side rong HALT/CLOSED; bridge ATO/ATC -> UNKNOWN (mutation da kiem o r1).
- Probe evidence ghi so do that va SAMPLE_KEYS; fixture bam theo probe.

## CHUA XAC MINH / CHUA CHAY

- Do phu te tren cac board/session khac va danh tinh tung tick - CHUA DO (R1).
- Deploy + beat reconcile + live verify (`LLEN realtime_stream`, `frames_trade`, `IntradayTick source=dnse_ws` tang) - CHUA CHAY (worker khong deploy).

## Phuong phap & gioi han

- Da doc: delta test `ProbeFrameTests`, gates probe evidence, fixture `_TE`, SAMPLE_KEYS; doi chieu key bang tay + AST mental (fixture 15 key = probe 14 key + tradingSessionId).
- Da chay VPS: targeted 44 (3 module), teardown verify.
- Khong doc verdict slot kia; khong sua source trong worktree.