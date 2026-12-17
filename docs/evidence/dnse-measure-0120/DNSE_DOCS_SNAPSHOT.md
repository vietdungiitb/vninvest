# DNSE Docs Snapshot (S0)

- Slice: DNSE-MEASURE-0120
- Fetched at: 2026-12-17 (by coordinator/planner context; this snapshot compiled in-session)
- Status: facts recorded; **chưa lưu HTML gốc**.

## Sources
- https://developers.dnse.com.vn/docs/guide/ratelimits
- https://developers.dnse.com.vn/docs/guide/market-data/connect

## Rate limits (per docs)
- OHLC: 50,000/hour; 100,000/day
- Trades / latest / quotes / foreign / expected price: 10,000/hour
- Session / index: 1,000/hour
- Working dates: 100/hour
- Instruments: 1,000/hour
- Response headers: X-RateLimit-Limit, X-RateLimit-Remaining, X-RateLimit-Reset
- 429 = rate limit exceeded; 403 OA-401 = daily quota

## WebSocket (per docs)
- Base: wss://ws-openapi.dnse.com.vn
- Max connection duration: <= 8h
- Ping/pong: 3 minutes
- Max connections: <= 10 connections/user
- Channels (observed list): tick, tick_extra, top_price (qtty), ohlc, ohlc_closed, foreign, market_index, session
- Note: docs reported subscriptions_max 200 vs live sample 100 in prior strategy notes (contradiction to confirm via probe).

## Ghi chú
- Snapshot này chỉ ghi facts từ docs công khai tại thời điểm fetch; không lưu HTML gốc.
- Probe live (subscriptions_max thực, header X-RateLimit-* thực) xem PROBE_REPORT.md.
