# Gates - DNSE-WS-LIVE-FIX-1221

## B8-fix test move (2026-12-21)

- Move: `docs/evidence/dnse-ws-live-fix-1221/test_dnse_ws_stream_live_frames.py` -> `packages/core/backend/src/market_data/tests/test_dnse_ws_stream_live_frames.py` sau khi claim mo rong `market_data/tests/**`.
- Header file: 3 dong NOTE tam-luu-evidence (khong hop le Python) -> 2 dong comment `#` ghi lich su move; module docstring giu nguyen.

Lenh + ket qua that (VPS staging §12.3, image `vninvest-core-api:cutover`, code mount tu worktree, DB tam `dnse_wsmove_a/b`, teardown WITH (FORCE), Redis db15 cho E2E):

- `manage.py test market_data.tests.test_dnse_ws_stream_live_frames --noinput`
  => `Ran 7 tests in 2.179s` - `OK (skipped=1)` - **RC 0** (skip = E2E real-Redis mac dinh).
- `DNSE_LIVE_FIX_REAL_REDIS=1 REDIS_URL=redis://vninvest-core-redis:6379/15 manage.py test market_data.tests.test_dnse_ws_stream_live_frames.RealRedisChainTests --noinput`
  => `Ran 1 test in 2.213s` - `OK` - **RC 0**.
- Teardown: DB tam drop `WITH (FORCE)`; `dnse_ws*` con 0; Redis db15 flush.

## CHUA CHAY

- Live verify sau deploy (tick `dnse_ws` vao DB, depth hash) - phu thuoc phien/DNSE; giu lich thu Hai nhu S3/S7.