# HANDOFF — Audit doc lap & 10 quyet dinh chi dao (2026-11-29)

- Pham vi: Master Plan/Q2/drop-close-key · dev @ 673caeca8 · trang thai: audit done, hanh dong theo D-1..D-10 chua lam.
- Bao cao chi tiet (dev): docs/AUDIT_INDEPENDENT_20261129.md · Entry 725.

**5 findings nghiêm trọng nhất (đọc đầu tiên):** (1) lệnh recovery xóa `UnifiedAlert` cha ⇒ CASCADE `UserAlertDelivery`, nhưng snapshot Q2 chỉ có 4 bảng — **4.846 alert + lịch sử delivery của user không có rollback** (`signal_intelligence/models.py:276`); (2) `--chain` xóa **toàn bộ tick cả ngày**, nằm ngoài `transaction.atomic()` và không snapshot `IntradayTick` — cực nguy hiểm ngay trước ticket backfill (`recover_whale_auction_canonical.py:76-91`); (3) cảnh báo `raw_ratio > 1.05` chỉ log rồi `min(...,1.0)` → sau backfill có thể báo `full_tick`/`verified` **giả** (`session_facts_engine.py:512-514,383-387`); (4) flag `PRICE_ADJUSTED_DISPLAY` mặc định `false` nhưng nến vẫn lấy `adj_close` + scale O/H/L, gắn nhãn `raw` → trộn basis user-visible, **pre-existing, không phải lỗi PR #650** (`chartAdapter.js:46-62`, `pricing.py:36-37`); (5) `AGENTS.md` trỏ widget npm `^1.2.5` + file `.d.ts` không tồn tại, thực tế là tarball local `0.4.7-ent` (`AGENTS.md:157,159,178` vs `packages/web/package.json:107`) — mọi audit đi theo hướng dẫn cũ sẽ bỏ sót ranh giới thật.

## Quyet dinh chi dao

| D-1 | **Dừng mọi lệnh recovery/xóa có `--chain`**; xóa flag `--chain` khỏi command hoặc đổi tên `--purge-ticks` + require snapshot riêng tick + parse `errors` trước dispatch. Không tự ý backfill. | P0 | Chặn backfill |
| D-2 | **Khôi phục/đóng băng `UserAlertDelivery`**: snapshot bảng từ `*_bk_q2full_20261129` theo `alert_id`, đổi chiến lược xóa (giữ alert, vô hiệu `source_ref`), thêm regression test. Không viết lại lịch sử user nếu không có lệnh riêng. | P0 | Chặn lần xóa tiếp |
| D-3 | **Thêm cờ `over_coverage_detected`** vào payload/DB + gate fail-closed khi `raw_ratio>1.05` (`session_facts_engine.py:512-514`); điều tra 1.075/1.110/1.250 **trước** backfill. Không được báo `full_tick` khi cờ bật. | P0 | Chặn backfill |
| D-4 | **Ghi lại SQL kiểm chứng I-3** (có + không cutoff) và chạy `check_invariants` qua `_build_payload`; chạy beat 15:15 thật. Kết quả cũ "I-3 = 0" chỉ là số liệu đã xóa. | P1 | Chặn báo code-complete |
| D-5 | **Chứng minh nguyên nhân 34 ngày fallback 100%** bằng `min/max(timestamp)` + locate job purge. Nếu không có job ⇒ đổi kết luận thành "data gap chưa giải thích", không viết "retention hợp lệ". | P1 | Chặn backfill |
| D-6 | **Khóa dry-run→execute**: lưu candidate IDs/checksum, `--expect-count`, advisory lock; logs checksum. | P1 | Chặn lần xóa tiếp |
| D-7 | **Cập nhật SSOT tài liệu**: `AGENTS.md` (widget tarball 0.4.7-ent, types trong package), `CLAIMS.md` (gộp claim trùng, sửa Entry 720→721), ledger Entry 720 newline. Coordinator làm, ghi trailer deny-list nếu cần. | P1 | Không chặn code |
| D-8 | **A7 là quyết định sản phẩm của Owner**: mặc định flag off mà vẫn hiện adjusted + nhãn raw là sai. Đội code không tự đổi mà chờ Owner chọn (a) BE trả raw khi off hoặc (b) FE scale có điều kiện. Tách ticket riêng, không gán cho PR #650. | P1 | Chờ Owner |
| D-9 | **Chạy 7 nhóm DB-test** trên Postgres riêng/VPS rồi mới đóng AC4/AC5; full BE 3865/60/234 giữ `CHƯA ĐẠT` cho tới khi dọn env. Không báo PASS thay. | P1 | Chặn báo "đóng" |
| D-10 | Giữ nguyên các slice đã merge; **không mở PR sửa code Master Plan** trong đợt audit này. Mọi thay đổi theo D-1..D-9 đi claim + fail-before + PR riêng. | — | Bắt buộc |

- Owner/quyet dinh: D-8 (basis khi flag off) can Owner chot; D-1..D-6 chan backfill tick; D-7/D-9 cap nhat SSOT + test.
- Khong co code thay doi trong dot audit; khong mo PR code Master Plan. Gate khong chay duoc ghi CHUA CHAY.
