# Gates — S5B-OPS-CLOSEOUT-1222 (Slice 5 closeout)

> DOC-ONLY slice. Không sửa source, không thao tác VPS. Evidence từ coordinator đo 2026-12-24 + ledger/runbook.

## 1. Telemetry `ws_auth` 20–24/12 (Redis db3, TTL ~14d, đo ~16:18 ICT 24/12)

Key thật: `core:1:metrics:ws_auth:{ws|sse}:method:{ticket|token}:YYYYMMDD`. Không có key = 0.

| YYYY-MM-DD | ws_ticket | ws_token | sse_ticket | sse_token | hợp lệ? |
|---|---|---|---|---|---|
| 2026-12-20 | 0 | 0 | 0 | 0 | KHÔNG |
| 2026-12-21 | 0 | 0 | 0 | 0 | KHÔNG |
| 2026-12-22 | 39 | 0 | 0 | 0 | KHÔNG |
| 2026-12-23 | 69 | 0 | 0 | 0 | KHÔNG |
| 2026-12-24 | 4 | 0 | 0 | 0 | KHÔNG |

Ghi chú: 20–21 và mọi ô token/sse không có key = 0. Ngày 22 KHÔNG vì `sse<2`. SSE có 4 call-site record thật (`signal_intelligence/views.py:857`, `service_ops/views/{signals,overview,dataops}_stream.py`) ⇒ `sse=0` phản ánh thật không có viewer SSE trên staging, không phải thiếu instrumentation.

## 2. Cổng DEC-02 = CHƯA ĐẠT

Ngày hợp lệ theo `token==0 ∧ ws_ticket>=3 ∧ sse_ticket>=2` (DEC-03 staging) = **0 ngày liên tiếp** (yêu cầu 7 ngày liên tiếp). `WS_ALLOW_QUERY_TOKEN_COMPAT` giữ **true** (len=4 trong container, env file chưa có dòng override). Đặt false sớm nhất sau 7 ngày hợp lệ liên tiếp + đủ 3 cổng AND của DEC-02 (cả 2 slice FE/Mobile ship).

## 3. Pepper rotation = ĐÃ BẮT ĐẦU / chờ soak

Mốc `2026-12-24T16:20:39+07:00`. Verify đếm: len 96, SET/DIFFERENT, `len(_pat_peppers())=2`, current PASS / previous PASS + rehash PASS, legacy metric=1, PAT tạm đã xóa. Dormant baseline 5. Không revoke hôm nay; giữ `CORE_PAT_PEPPER_PREVIOUS` tới **≥2026-12-31** hoặc `dormant==0`, gỡ sau revoke tường minh dormant nội bộ còn lại. Không in giá trị pepper.

## 4. Bảng 7 điều kiện đóng master plan (audit §5 :271–281)

| # | Điều kiện | Trạng thái | Bằng chứng / lý do |
|---|---|---|---|
| 1 | Provenance & Dedup sạch (Slice 1) | **PASS** | Entry 781 / PR #748 (`15ab612f0` + compose `4c429e5a2`): gỡ nhãn giả, RED→GREEN 9/9 + regression 125, mutation đỏ, xóa 287 row trùng, dọn 25.131 consumer; env trong container đúng mẫu. Lưu ý: 2.298 dòng `dnse_ws` ngày 22/12 còn lại sau dọn vẫn mang nhãn ô nhiễm theo CONTRA-1 → **KHÔNG dùng làm bằng chứng AC3** (Entry 781). |
| 2 | WS Live thật & Soak (Slice 2) | **PASS** | Entry 785 / `docs/evidence/dnse-live-soak-1224/gates.md`: `frames_trade` +147992, 146.439 tick `dnse_ws`/VN30, dedup=0, AC2 `subscriptions_max=100`, AC12 soak trọn phiên, AC10 p95 0,447ms |
| 3 | Depth Chart AC9 (Slice 2) | **PASS** | Entry 785: `DEPTH_CHART_WS_ENABLED=true`, khớp hash trong phiên, fail-closed ngoài phiên |
| 4 | Backfill 14–18/12 SSOT & Enrichment | **PASS** | Entry 785 / CONTRA-5 đóng: SQL SSOT 304827/294875/323096/306268(+17)/342202(+1); bars 1H đủ 5 ngày; whale 1579/1359/1396/1110/1613; facts 4111/4274 cặp, 163 cặp thiếu đã liệt kê (lớp skip của `session_facts_engine`) |
| 5 | Queue Allowlist S9 (Slice 3) | **PASS** | Entry 782 / PR #750 (`810db78ce`): 24 task `OWNER_APPROVED`, 25 task chuyển 5 queue, 0 UNCLASSIFIED, deploy + verify consumer |
| 6 | Auth Hardening S5b (Slice 4 & 5) | **CHƯA ĐỦ — thiếu 2/3 phần tử cuối** | Slice 4A mobile ship (Entry 784 / PR #752); Slice 4B widget SSE ticket-only cần đối chiếu riêng repo widget (không khẳng định đã ship trong repo này); pepper **đã rotate nhưng CHƯA gỡ `PREVIOUS`** (chờ soak ≥31/12 hoặc dormant==0); `WS_ALLOW_QUERY_TOKEN_COMPAT` vẫn `true` (DEC-02 0 ngày hợp lệ liên tiếp) |
| 7 | Ledger & Closeout PR (Slice 5) | **ĐANG THỰC THI (PR này)** | Entry 788 + gộp/sửa `776/780/782/766` (786 HOST giữ nguyên, live-fix-2→787, slice→788) + FINAL_REPORT + 2 file handoff; chưa merge |

## 5. Kết luận

**Master Plan CHƯA `CLOSED`** (5/7 PASS, điều kiện 6 CHƯA ĐỦ, điều kiện 7 chưa merge); không được tuyên bố đóng toàn master plan trong PR này.

## 6. CHƯA CHẠY / ngoài scope

- Entry 386 duplicate pre-existing (ngoài vùng head ≥766).
- AC4 rolling 7 ngày; gỡ PREVIOUS; flip compat; VPS/revoke PAT.

## 7. Phạm vi sắp xếp ledger

Chỉ region `Entry >= 766` (head 23 entry, đã khử trùng `776/780/782` và đưa `766` về đúng chỗ). Out-of-order lịch sử từ khoảng `Entry 733` (hiện tại `docs/CODE_CHANGE_AUDIT_LEDGER.md:346`, audit `:22/:34`) trở xuống **ngoài phạm vi**, không sắp xếp lại. Scope Entry>=766.
