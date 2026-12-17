# DNSE Live In-Session Probe Report (S0)

- Slice: DNSE-MEASURE-0120
- Owner: coder (`opencode-go/iceman-contributor-free`, no-variant)
- Reported at: 2026-12-17 17:40:28 +07:00 (reported ~17:46 ICT)

## Kết quả

**CHƯA CHẠY (probe live trong phiên giao dịch).**

### Lý do thật
- Thời điểm thực hiện: 2026-12-17 17:40:28 +07:00 (sau giờ đóng cửa). Phiên giao dịch VN: 09:00-15:00 ICT.
- Không có kết nối WS/REST DNSE live nào được mở trong phiên này để tránh suy diễn ngoài giờ.
- Không có payload mẫu nào được thu thập (không bịa).

### Phần (a) — Quota DNSE theo api_key hay account/user (header capture)
- CHƯA XÁC MINH.
- Lý do: capture `X-RateLimit-Limit/Remaining/Reset` phụ thuộc vnbroker http_client (chưa capture, out-of-scope S0) và cần request thật trong giờ có traffic; không có raw REST probe an toàn được chạy trong phiên này.
- Follow-up: slice vnbroker riêng (pooling/header capture) như plan §7.6.

### Phần (b) — Live `auth_success.rate_limit.subscriptions_max`
- CHƯA CHẠY.
- Lý do: ngoài giờ giao dịch; không mở kết nối WS DNSE để đo.

### Phần (c) — Payload mẫu các kênh tick/tick_extra/top_price(qtty)/ohlc/ohlc_closed/foreign/market_index/session
- CHƯA CHẠY.
- Lý do: ngoài giờ giao dịch; không mở kết nối WS DNSE để đo.

## Lệnh tái hiện (chạy lại trong phiên giao dịch kế tiếp)

Chạy trên VPS staging trong container có credential DNSE resolve từ DB (không in secret):

```bash
# 1) Xác nhận trong giờ giao dịch (09:00-15:00 ICT, ngày giao dịch)
date '+%F %T %Z'

# 2) Probe WS ngắn (1 connection, đóng ngay sau khi lấy auth_success + vài message)
#    Dùng script python one-off trong container staging (cần DNSE credential hợp lệ trong DB)
docker exec -i <api-container> python - <<'PY'
# PSEUDO: dùng vnbroker DNSE WS client, connect 1 phiên ngắn,
# in subscriptions_max từ ws.rate_limit (nếu có), thu 1 sample/channel rồi đóng.
# Không in api_key/api_secret/token/authorization/account_id/session_id/user_id.
print('CHUA_CHAY_NEU_KHONG_CO_CREDENTIAL_HOAC_KHONG_CONNECT_DUOC')
PY

# 3) Nếu có raw REST probe an toàn (2 request liên tiếp), ghi header X-RateLimit-* (không ghi Authorization)
```

## Owner chạy lại
- Owner: coder của slice (hoặc coordinator chỉ định) chạy lại trong **phiên giao dịch kế tiếp** (2026-12-18 09:00-15:00 ICT, nếu là ngày giao dịch).
- Yêu cầu: có DNSE credential hợp lệ trên staging, scrub allowlist trước khi commit payload, scan secret:
  `git diff --cached -- docs/evidence/dnse-measure-0120 | grep -Ei "(api[_-]?key|secret|token|authorization|bearer|password|session[_-]?id|account[_-]?id|user[_-]?id)"` phải rỗng.

## Allowlist scrub (dự kiến khi probe thực tế)
- Chỉ giữ field market data theo kênh (timestamp, symbol, price, volume, side/match_type, qtty/top_price fields, ohlc fields, foreign fields, index fields, session fields) + `subscriptions_max` (số).
- Xoá mọi field khác, đặc biệt token/credential/account/session/user identifiers.

## Secret scan
- CHƯA CHẠY (không có payload mẫu được thêm). Khi có payload: phải chạy lệnh scan ở trên và ghi kết quả "rỗng" vào gates.md.
