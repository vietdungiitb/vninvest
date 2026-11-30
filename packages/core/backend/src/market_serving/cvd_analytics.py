"""C3 / Anchor Reset + Absorption & CVD Divergence — pure functions, khong DB.

Nguyen tac (PLAN §115): analytics LUON nhan `continuous_cvd` tinh voi `anchor=none`,
khong dung chuoi da reset — tranh false divergence qua biên thang/tuan/ngay.
"""
from __future__ import annotations

import math
import statistics
from datetime import date, datetime
from typing import Any, Iterable

_EPS = 1e-9
_SUPPORTED_WINDOWS = ('1D', '1h')
_LOOKBACK = 14
_WARMUP = 20


def anchor_key(local_dt: date | datetime, anchor: str) -> tuple | date:
    """PLAN §113: segment key cho none/1D/1W/1M."""
    if anchor == 'none':
        return 'all'
    if anchor == '1D':
        return local_dt.date() if isinstance(local_dt, datetime) else local_dt
    if anchor == '1W':
        iso = local_dt.isocalendar()
        return (iso[0], iso[1])
    if anchor == '1M':
        return (local_dt.year, local_dt.month)
    raise ValueError(f'unsupported anchor: {anchor}')


def running_by_anchor(
    times: Iterable[date | datetime], deltas: Iterable[float], anchor: str,
) -> list[float]:
    """Cumulative CVD with reset at each new segment."""
    result: list[float] = []
    running = 0.0
    current = None
    for ts, delta in zip(times, deltas):
        key = anchor_key(ts, anchor)
        if key != current:
            running = 0.0
            current = key
        running += float(delta)
        result.append(running)
    return result


def _slope(series: list[float], lookback: int) -> float:
    window = series[-lookback:]
    if len(window) < 2:
        return 0.0
    n = len(window)
    xs = list(range(n))
    mx = sum(xs) / n
    my = sum(window) / n
    denom = sum((x - mx) ** 2 for x in xs) or _EPS
    return sum((x - mx) * (y - my) for x, y in zip(xs, window)) / denom


def _zscore(value: float, history: list[float]) -> float:
    if len(history) < 2:
        return 0.0
    mean = statistics.fmean(history)
    std = statistics.pstdev(history)
    # F-04: san phuong sai theo do lon cua tin hieu — tranh score ~1e8 khi
    # history gan nhu hang so (nguong >=1.5 vo hieu).
    scale = max(std, abs(mean) * 0.05, _EPS)
    return (value - mean) / scale


def compute_cvd_analytics(
    continuous_cvd: list[float],
    deltas: list[float],
    bars: list[dict[str, float]],
    cvd_source: str | list[str],
    coverage_ratio: float | list[float],
    window: str,
    over_coverage_detected: bool | list[bool] | None = None,
) -> list[dict[str, Any]]:
    """Tra 1 dict/bar; khong bao gio doc chuoi CVD da reset."""
    n = len(bars)
    result: list[dict[str, Any]] = [
        {
            'absorption_signal': None,
            'divergence_signal': None,
            'bullish_divergence': False,
            'bearish_divergence': False,
            'divergence_score': None,
            'analytics_status': 'active',
        }
        for _ in range(n)
    ]
    if n == 0:
        return result
    if window not in _SUPPORTED_WINDOWS:
        for item in result:
            item['analytics_status'] = 'unsupported_window'
        return result
    # N-F1: gate theo TUNG BAR — khong de rows[0] quyet dinh cho toan mang.
    sources = [cvd_source] * n if isinstance(cvd_source, str) else list(cvd_source)[-n:]
    coverages = [coverage_ratio] * n if isinstance(coverage_ratio, (int, float)) else list(coverage_ratio)[-n:]
    for item, source, coverage in zip(result, sources, coverages):
        if source != 'full_tick' or float(coverage or 0) < 0.80:
            item['analytics_status'] = 'skipped_low_coverage'
    # S1/D-3: co che chan theo TUNG BAR — flag cua bar nao chi anh huong bar do.
    if over_coverage_detected is None:
        over_coverages = [False] * n
    elif isinstance(over_coverage_detected, (bool, int, float)):
        over_coverages = [bool(over_coverage_detected)] * n
    else:
        over_coverages = [bool(x) for x in list(over_coverage_detected)[-n:]]
    for item, flagged in zip(result, over_coverages):
        if flagged:
            item['analytics_status'] = 'over_coverage_blocked'

    series = [float(x) for x in continuous_cvd][-n:]
    deltas_f = [float(x) for x in deltas][-n:]
    ranges = []
    for bar in bars:
        close = max(float(bar.get('adj_close') or 0), _EPS)
        ranges.append((float(bar.get('high') or 0) - float(bar.get('low') or 0)) / close)

    for i in range(n):
        item = result[i]
        if item['analytics_status'] in ('skipped_low_coverage', 'over_coverage_blocked'):
            continue
        history = ranges[max(0, i - _WARMUP):i]
        median_range = statistics.median(history) if history else 0.0
        median_abs_delta = statistics.median(
            [abs(x) for x in deltas_f[max(0, i - _WARMUP):i]]
        ) if i > 0 else 0.0
        delta = deltas_f[i]
        bar = bars[i]

        if i >= _WARMUP and median_abs_delta > 0 and median_range > 0:
            narrow = ranges[i] <= 0.7 * median_range
            if delta <= -1.5 * median_abs_delta and narrow and float(bar['adj_close']) >= float(bar['open']):
                item['absorption_signal'] = 'bullish_absorption'
            elif delta >= 1.5 * median_abs_delta and narrow and float(bar['adj_close']) <= float(bar['open']):
                item['absorption_signal'] = 'bearish_absorption'

        if i >= _LOOKBACK:
            price_slice = [float(b['low']) for b in bars[i - _LOOKBACK:i]]
            cvd_slice = series[i - _LOOKBACK:i]
            price_high_slice = [float(b['high']) for b in bars[i - _LOOKBACK:i]]
            z_cvd = _zscore(_slope(series[:i + 1], _LOOKBACK),
                            [_slope(series[:j + 1], _LOOKBACK) for j in range(max(1, i - _WARMUP), i)])
            z_price = _zscore(_slope([float(b['adj_close']) for b in bars[:i + 1]], _LOOKBACK),
                              [_slope([float(b['adj_close']) for b in bars[:j + 1]], _LOOKBACK)
                               for j in range(max(1, i - _WARMUP), i)])
            score = z_cvd - z_price
            item['divergence_score'] = round(score, 4)
            lower_low = float(bar['low']) < min(price_slice)
            higher_low_cvd = series[i] > min(cvd_slice)
            higher_high = float(bar['high']) > max(price_high_slice)
            lower_high_cvd = series[i] < max(cvd_slice)
            if lower_low and higher_low_cvd and score >= 1.5:
                item['bullish_divergence'] = True
                item['divergence_signal'] = 'bullish_divergence'
            elif higher_high and lower_high_cvd and score <= -1.5:
                item['bearish_divergence'] = True
                item['divergence_signal'] = 'bearish_divergence'
    return result
