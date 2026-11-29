import { describe, expect, it } from 'vitest';
import { parseBars } from '../chartAdapter.js';

const rows = [
  {
    date: '2022-01-04', open: 43000, high: 43500, low: 42000, close: 42750,
    adj_close: 17940, adj_factor: 0.4196491228, price_source: 'cafef', volume: 1000,
  },
  {
    date: '2022-01-05', open: 42000, high: 42500, low: 41000, close: 42000,
    adj_close: null, adj_factor: null, price_source: 'unmapped_cafef', volume: 900,
  },
  {
    date: '2022-01-06', open: 100, high: 110, low: 90, close: 105,
    adj_close: null, adj_factor: null, price_source: 'vnbroker_legacy', volume: 800,
  },
  {
    date: '2022-01-07', open: 42000, high: 42500, low: 41000, close: 42000,
    adj_close: 17630, adj_factor: 0.4197619048, price_source: 'cafef', volume: 950,
  },
];

describe('chartAdapter — adj_close là giá hệ thống', () => {
  it('close luôn lấy adj_close; dòng thiếu adj_close bị bỏ (kể cả flag off)', () => {
    const state = { priceBasis: 'init' } as { priceBasis: string; basisNote?: string };
    const bars = parseBars({ points: rows, adjusted_display: false }, state);
    expect(bars).toHaveLength(2);
    expect(bars[0].close).toBe(17940);
    // close lấy từ adj_close ⇒ O/H/L phải cùng factor, kể cả flag off
    expect(bars[0].open).toBe(18044.9122804);
    expect(bars[1].close).toBe(17630);
    expect(state.priceBasis).toBe('adjusted'); // D-8: giá lấy adj_close ⇒ nhãn adjusted dù flag off
  });

  it('flag on: scale O/H/L theo adj_factor, bỏ dòng thiếu adj_close', () => {
    const state = { priceBasis: 'init' } as { priceBasis: string; basisNote?: string };
    const bars = parseBars({ points: rows, adjusted_display: true }, state);
    expect(bars).toHaveLength(2);
    expect(bars[0].close).toBeCloseTo(17940, 2);
    expect(bars[0].open).toBeCloseTo(43000 * 0.4196491228, 2);
    expect(bars[0].high).toBeCloseTo(43500 * 0.4196491228, 2);
    expect(bars[0].low).toBeCloseTo(42000 * 0.4196491228, 2);
    expect(bars[1].close).toBeCloseTo(17630, 2);
    expect(state.priceBasis).toBe('adjusted');
    expect(state.basisNote).toBe('missing_adjusted'); // Option 2: dòng thiếu adj bị bỏ + nhãn
  });

  it('mã 100% legacy (không có adj_close) → không có nến', () => {
    const state = { priceBasis: 'init' } as { priceBasis: string; basisNote?: string };
    const legacy = [{
      date: '2022-01-06', open: 100, high: 110, low: 90, close: 105,
      adj_close: null, adj_factor: null, price_source: 'vnbroker_legacy', volume: 800,
    }];
    const bars = parseBars({ points: legacy, adjusted_display: true }, state);
    expect(bars).toHaveLength(0);
  });

  it('thiếu adj_factor và raw_close → factor=1, KHÔNG suy từ p.close', () => {
    const state = { priceBasis: 'init' } as { priceBasis: string; basisNote?: string };
    const bars = parseBars({
      points: [{
        date: '2022-01-04', open: 100, high: 120, low: 90, close: 100,
        adj_close: 50, adj_factor: null, price_source: 'vnbroker_fallback', volume: 100,
      }],
      adjusted_display: true,
    }, state);
    expect(bars).toHaveLength(1);
    expect(bars[0].close).toBe(50);
    expect(bars[0].open).toBe(100); // không có raw_close/adj_factor ⇒ không scale
    expect(state.priceBasis).toBe('adjusted');
    expect(state.basisNote).toBe('mixed_sources_partial_adjustment_basis');
  });

  it('Option 2: daily có raw_close nhưng thiếu adj_close → vẫn bỏ nến, không fallback p.close', () => {
    const state = { priceBasis: 'init' } as { priceBasis: string; basisNote?: string };
    const bars = parseBars({
      points: [{
        date: '2010-10-19', open: 5900, high: 6000, low: 5800, close: 5995.23,
        raw_close: 5995.23, adj_close: null, adj_factor: null,
        price_source: 'vnbroker_legacy', volume: 100,
      }],
      adjusted_display: true,
    }, state);
    expect(bars).toHaveLength(0);
    expect(state.basisNote).toBe('missing_adjusted');
  });

  it('factor suy từ raw_close khi có, KHÔNG suy từ p.close', () => {
    const state = { priceBasis: 'init' } as { priceBasis: string; basisNote?: string };
    const bars = parseBars({
      points: [{
        date: '2010-10-19', open: 5900, high: 6000, low: 5800, close: 5995.23,
        raw_close: 6000, adj_close: 5595.35, adj_factor: null,
        price_source: 'vnbroker_legacy', volume: 100,
      }],
      adjusted_display: true,
    }, state);
    expect(bars).toHaveLength(1);
    expect(bars[0].close).toBe(5595.35);
    expect(bars[0].open).toBeCloseTo(5900 * 5595.35 / 6000, 2);
  });

  it('intraday: payload chỉ có adj_close (từ bar.close) → render đúng giá', () => {
    const state = { priceBasis: 'init' } as { priceBasis: string; basisNote?: string };
    const bars = parseBars({
      points: [{
        date: '2026-11-29T09:00:00', open: 10, high: 13, low: 9,
        adj_close: 12, volume: 100,
      }],
      adjusted_display: true,
    }, state);
    expect(bars).toHaveLength(1);
    expect(bars[0].close).toBe(12);
    expect(bars[0].open).toBe(10);
  });

  it('FE KHÔNG đọc key close cũ: payload có close=999 nhưng adj_close=12 → vẫn dùng 12', () => {
    const state = { priceBasis: 'init' } as { priceBasis: string; basisNote?: string };
    const bars = parseBars({
      points: [{
        date: '2026-11-29T09:00:00', open: 10, high: 13, low: 9,
        adj_close: 12, close: 999, volume: 100,
      }],
      adjusted_display: true,
    }, state);
    expect(bars).toHaveLength(1);
    expect(bars[0].close).toBe(12);
  });

  it('R-B: notify listener khi basis doi', () => {
    const seen: string[] = [];
    const state = { priceBasis: 'raw', _notify: (v: string) => seen.push(v) };
    parseBars({
      points: [{
        date: '2022-01-04', open: 100, high: 100, low: 100, close: 100,
        adj_close: 50, adj_factor: 0.5, price_source: 'cafef', volume: 100,
      }],
      adjusted_display: true,
    }, state);
    expect(state.priceBasis).toBe('adjusted');
    expect(seen).toEqual(['adjusted']);
  });
});
