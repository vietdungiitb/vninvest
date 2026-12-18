# B4 Consensus — CUT-DUPLICATE-LOAD-0121 (S6)

- **Coordinator:** `opencode-go/muse-ember-1.1-free`
- **Planner:** `opencode-go/beam-contributor#max`
- **B3 final:** `opencode/subq-savant-1.4-free#max` AGREE + reservation R1/R3/N1 (`B3-subq-oc-final.md`, `ee321cb49`) · `opencode-go/subq-savant-1.4-free#max` NEED_REVISION 1 major cơ học O1-final (`B3-subq-go-final.md`, `27f34dd85`) — auditor ghi rõ waive được nếu brief coder chốt semantics shard.
- **Plan object:** `docs/PLAN_CUT_DUPLICATE_LOAD_0121.md` @ `c8fdd8aa6` (hết 3 vòng sửa plan).
- **Đã đóng ở B3 final:** công thức `_session_allows = not enabled OR window_open`, manual bypass qua `data_ingest/views.py`, planner pre-check flag-aware + status mapping, claim 9 files gồm `market_serving/**`, protocol baseline→merge→deploy dev→đo lại, AC5b assert window/per-key/control, AC9 lệnh probe + contingency.

## Quyết định: WAIVER có điều kiện → vào B6

## Ràng buộc bắt buộc cho coder (thay thế đoạn plan mâu thuẫn)

1. **Shard semantics (O1-final/R1):** `prefetch_realtime_ticker_shard` fail-fast dùng `_session_allows('TICKER_PREFETCH_SHARD_SESSION_ONLY')` — production default bật, TESTING default tắt trừ env explicit `true`. Legacy `_in_trading_session()` + `TICKER_PREFETCH_SESSION_ONLY` CHỈ quản scheduler/planner path như hiện hữu, không dùng cho shard. Test: 5 test shard hiện hữu xanh không patch; test gate shard mới explicit bật flag + mock ngoài phiên ⇒ skipped_offhours.
2. **Force xuyên materializer (R3):** manual price-board `?force=true` (`data_ingest/views.py` → task price-board) phải truyền force xuống materializer live-REST gate — manual chạy tay ngoài phiên vẫn lấy live REST qua materializer. Beat không force. Test force path chạm tới materializer (đếm provider call > 0 ngoài phiên khi force).
3. **AC5b (R2):** assert `ttl2 < ttl1` và `count2 >= count1` trong cùng cửa sổ (missing key ⇒ chờ window kế theo plan), rate tính theo từng key provider×domain gồm `intraday`.
4. **AC9:** probe thật 30-day VCI/KBS/DNSE theo lệnh trong plan trước khi chốt lookback 1-call; provider nào từ chối range ⇒ giữ lookback cũ cho provider đó + ghi evidence (không suy diễn).
5. Plan còn ký tự điều khiển/literal `\n` (N1) — không ảnh hưởng code; coordinator ghi nhận, không sửa plan ở B6.

## Cổng tiếp theo

- B6 coder `opencode-go/iceman-contributor-free` (highest-variant: none-available): TDD fail-before trên VPS staging theo plan §4/§5 + 5 ràng buộc trên; baseline req/h ngoài phiên đo TRƯỚC merge (AC5b phần baseline) nếu làm được trong phiên coder, ngược lại ghi lệnh tái hiện cho B9.
- B8: 2 auditor độc lập (khác coordinator/planner/coder) tự chạy lại targeted + regression matrix + kiểm 5 ràng buộc; 0 blocker + 0 major mới merge. AC5b phần sau chỉ PASS sau deploy ở B9.
