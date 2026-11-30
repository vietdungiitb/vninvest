"""S6 / REQ-BE-M09 — 6 bất biến toán học cho dữ liệu thị trường.

Ham thuan, khong DB — de test khong can env va de task goi sau khi doc du lieu.
"""
from __future__ import annotations

from datetime import datetime, time, timedelta, timezone as dt_timezone
from typing import Any

_VN_OFFSET_TOL = 0.01


def _atc_window(ts: datetime) -> bool:
    """SSOT khung ATC: 14:30:01 <= clock < 15:00:00 ICT (dung chung ca recovery command)."""
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=dt_timezone.utc)
    clock = ts.astimezone(dt_timezone(timedelta(hours=7))).timetz().replace(tzinfo=None)
    # Bien tren exclusive 15:00:00 giu nguyen hanh vi 14:59:59.999999 cua recovery
    # command (A9); `<= 14:59:59` cu loai sub-second.
    return time(14, 30, 1) <= clock < time(15, 0, 0)


def check_invariants(payload: dict[str, Any]) -> list[dict]:
    violations: list[dict] = []

    whale = int(payload.get('whale_buy') or 0) + int(payload.get('whale_sell') or 0)
    market = int(payload.get('market_buy') or 0) + int(payload.get('market_sell') or 0)
    bar_turnover = float(payload.get('bar_close') or 0) * int(payload.get('bar_volume') or 0)
    # I-1: whale <= market <= bar * 1.02
    if whale > market or market > bar_turnover * 1.02 + 1:
        violations.append({'code': 'I-1', 'detail': f'whale={whale} market={market} bar={bar_turnover}'})

    # I-2: rollup ngay khop DailyPrice +/-5%
    # I-2 phai so cung mot ngay tham chieu — khong so bar hom nay voi daily hom qua.
    bar_vol = int(payload.get('bar_volume_daily', payload.get('bar_volume')) or 0)
    daily = int(payload.get('daily_price_volume') or 0)
    if daily and abs(bar_vol - daily) / daily > 0.05:
        violations.append({'code': 'I-2', 'detail': f'bar_volume={bar_vol} daily={daily}'})

    # I-3: 0 row buy/sell trong khung ATC
    atc_rows = [ts for ts in (payload.get('auction_aggressor_rows') or []) if _atc_window(ts)]
    if atc_rows:
        violations.append({'code': 'I-3', 'detail': f'{len(atc_rows)} row ATC co aggressor'})

    # I-4: skew canary — trung binh 5 phien khong >85%
    ratios = list(payload.get('sell_ratios_5d') or [])
    if len(ratios) == 5 and sum(ratios) / 5 > 0.85:
        violations.append({'code': 'I-4', 'detail': f'avg_sell_ratio={sum(ratios)/5:.3f}'})

    # I-5: |matched_value/(price*volume)-1| <= 1%
    for price, volume, matched in (payload.get('matched_values') or []):
        expected = float(price) * int(volume)
        if expected and abs(float(matched) / expected - 1) > _VN_OFFSET_TOL:
            violations.append({'code': 'I-5', 'detail': f'matched={matched} expected={expected}'})
            break

    # I-6: khong zero-fill truoc coverage_from
    coverage_from = payload.get('coverage_from')
    if coverage_from:
        for bucket_date in (payload.get('first_bucket_dates') or []):
            if bucket_date < coverage_from:
                violations.append({'code': 'I-6', 'detail': f'bucket {bucket_date} < coverage_from {coverage_from}'})
                break

    return violations
