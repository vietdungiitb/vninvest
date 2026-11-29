/**
 * utils/VNInvestSignalAdapter.js
 * Adapter to map SaaS OpenAPI responses to VNStockChart structure.
 */

/**
 * Normalizes a list of historical OHLCV chart points from getStockPriceChart
 * to the standard OHLCVBar format expected by the D3 engine.
 *
 * @param {Array} points - Raw API chart points.
 * @returns {Array} OHLCVBar array sorted chronologically.
 */
export function mapToOHLCVBars(points) {
  if (!points || !Array.isArray(points)) return [];
  
  return points
    .filter((d) => d.date && d.adj_close != null)
    .map((d, index) => {
      const parsedDate = new Date(d.date);
      return {
        ...d,
        date: parsedDate,
        timestamp: parsedDate.getTime(),
        open: d.open != null ? Number(d.open) : Number(d.adj_close),
        high: d.high != null ? Number(d.high) : Number(d.adj_close),
        low: d.low != null ? Number(d.low) : Number(d.adj_close),
        // Output của engine là OHLCVBar nội bộ — vẫn dùng key `close`.
        close: Number(d.adj_close),
        volume: d.volume != null ? Number(d.volume) : 0,
        index,
        dataIndex: index,
        technical: d.technical || {},
      };
    })
    .sort((a, b) => a.timestamp - b.timestamp);
}

/**
 * Standardizes a list of whale orders from the realtime alerts / whale feed API
 * to the WhaleOrder shape expected by the VNStockChart.
 *
 * @param {Array} orders - Raw order alerts.
 * @returns {Array} WhaleOrder array.
 */
export function mapToWhaleOrders(orders) {
  if (!orders || !Array.isArray(orders)) return [];
  
  return orders
    .filter((o) => o.price != null && o.ts != null)
    .map((o) => {
      const matchedValue = Number(o.matched_value || o.value || (Number(o.price) * Number(o.volume || 0)));
      return {
        ts: String(o.ts),
        price: Number(o.price),
        volume: Number(o.volume || 0),
        matched_value: matchedValue,
        side: String(o.side || 'buy').toLowerCase() === 'buy' ? 'buy' : 'sell',
        size_class: String(o.size_class || 'shark').toLowerCase() === 'whale' ? 'whale' : 'shark',
      };
    });
}

/**
 * Normalizes cvd_series to CVDPoint array.
 *
 * @param {Array} cvdSeries - Raw CVD series array from getStockOrderFlow or SessionFacts.
 * @returns {Array} CVDPoint array.
 */
export function mapToCvdSeries(cvdSeries) {
  if (!cvdSeries || !Array.isArray(cvdSeries)) return [];

  return cvdSeries
    .filter((pt) => pt.bucket_ts != null)
    .map((pt) => ({
      bucket_ts: String(pt.bucket_ts),
      buy_value: Number(pt.buy_value ?? pt.buy_volume ?? 0),
      sell_value: Number(pt.sell_value ?? pt.sell_volume ?? 0),
      cvd: Number(pt.cvd ?? pt.delta ?? 0),
      delta: Number(pt.delta ?? 0),
      cumulative_cvd: Number(pt.cumulative_cvd ?? pt.cvd ?? 0),
      buy_shares: pt.buy_shares == null ? null : Number(pt.buy_shares),
      sell_shares: pt.sell_shares == null ? null : Number(pt.sell_shares),
      cvd_open: pt.cvd_open == null ? null : Number(pt.cvd_open),
      cvd_high: pt.cvd_high == null ? null : Number(pt.cvd_high),
      cvd_low: pt.cvd_low == null ? null : Number(pt.cvd_low),
      cvd_close: pt.cvd_close == null ? null : Number(pt.cvd_close),
      cvd_ohlc_exact: Boolean(pt.cvd_ohlc_exact),
      cvd_source: pt.cvd_source ?? null,
      coverage_ratio: pt.coverage_ratio == null ? null : Number(pt.coverage_ratio),
      trade_count: pt.trade_count == null ? null : Number(pt.trade_count),
      absorption_signal: pt.absorption_signal ?? null,
      divergence_signal: pt.divergence_signal ?? null,
    }));
}

const ADVISORY_DECISION_MAP = {
  strong_buy: 'STRONG_BUY',
  strongbuy: 'STRONG_BUY',
  buy: 'BUY',
  follow: 'BUY',
  hold: 'HOLD',
  watch: 'HOLD',
  neutral: 'HOLD',
  informative: 'HOLD',
  reduce: 'SELL',
  sell: 'SELL',
  strong_sell: 'STRONG_SELL',
  strongsell: 'STRONG_SELL',
};

function mapAdvisoryAction(raw) {
  const key = String(raw ?? '').trim().toLowerCase();
  return ADVISORY_DECISION_MAP[key] ?? 'HOLD';
}

function advisorySign(decision) {
  if (decision === 'STRONG_BUY' || decision === 'BUY') return 1;
  if (decision === 'STRONG_SELL' || decision === 'SELL') return -1;
  return 0;
}

/**
 * W-B: nguong value (VND) de danh dau 1 tape row la whale.
 * App-side enrichment co chu y — widget native `mapNativeTape` luon set
 * `is_whale: false` (KHONG nham voi prop `whaleThreshold` cua whale overlay).
 */
export const TAPE_WHALE_THRESHOLD_VND = 5e9;

function asFiniteNumber(value) {
  const n = typeof value === 'string' || typeof value === 'number' ? Number(value) : NaN;
  return Number.isFinite(n) ? n : 0;
}

/**
 * W-B: map BE intraday-tape trades -> widget TapeEntry.
 * Mirror widget `mapNativeTape` (side lower->buy/sell else unknown;
 * value=price*volume; id=ts|price|volume|index) + app enrichment is_whale.
 *
 * @param {Array} trades - BE `trades` ({time, ts, price, volume, side, ...}).
 * @returns {Array} TapeEntry[] {id, ts, price, volume, value, side, is_whale}.
 */
export function mapTapeTradesToEntries(trades) {
  if (!Array.isArray(trades)) return [];
  return trades.map((t, index) => {
    const trade = t && typeof t === 'object' ? t : {};
    const price = asFiniteNumber(trade.price);
    const volume = asFiniteNumber(trade.volume);
    const sideRaw = typeof trade.side === 'string' ? trade.side.toLowerCase() : '';
    const side = sideRaw === 'buy' || sideRaw === 'sell' ? sideRaw : 'unknown';
    const ts = typeof trade.ts === 'string' ? trade.ts : typeof trade.time === 'string' ? trade.time : '';
    const value = price * volume;
    return {
      id: `${ts}|${price}|${volume}|${index}`,
      ts,
      price,
      volume,
      value,
      side,
      is_whale: value >= TAPE_WHALE_THRESHOLD_VND,
    };
  });
}

/**
 * W-A: map native V2 advisory session -> legacy widget AdvisoryResult.
 * Widget 0.4.4 khong forward `advisorySession` xuong bottom panel
 * (chi truyen legacy `result`), nen app map truoc khi truyen prop.
 * Tra null khi: empty-state / queued (PENDING co aggregate default
 * conf 5.0 -> action 'reduce' — hien SELL gia neu khong chan) /
 * thieu decision / het component dong gop.
 *
 * @param {object|null} session - V2 payload (da unwrap envelope).
 * @returns {object|null} Legacy AdvisoryResult {decision, confidence, weighted_score, agents, explanation, triggered_at}.
 */
export function mapAdvisorySessionToResult(session) {
  if (!session || typeof session !== 'object') return null;
  // M-1: queued PENDING luon co aggregate default -> phai chan truoc.
  if (session.queued === true) return null;
  const aggregate = session.aggregate && typeof session.aggregate === 'object' ? session.aggregate : null;
  const summary = session.executive_summary && typeof session.executive_summary === 'object' ? session.executive_summary : null;
  const advisory = session.advisory && typeof session.advisory === 'object' ? session.advisory : null;
  const decisionRaw =
    aggregate?.decision?.action ?? summary?.strategy_action ?? session.strategy_action ?? advisory?.strategy_action ?? null;
  if (!decisionRaw) return null;
  const components = Array.isArray(session.components) ? session.components : [];
  // Chi component dong gop (chua xoa + tinh vao summary; thieu flag coi nhu true).
  const active = components.filter((c) => c && !c.is_deleted && c.include_in_summary !== false);
  if (active.length === 0) return null;

  const decision = mapAdvisoryAction(decisionRaw);
  const sign = advisorySign(decision);
  let overall = Number(summary?.overall_confidence ?? session.confidence_score ?? advisory?.confidence_score ?? NaN);
  if (!Number.isFinite(overall) && aggregate?.decision?.score != null && Number.isFinite(Number(aggregate.decision.score))) {
    overall = Number(aggregate.decision.score) * 10;
  }
  if (!Number.isFinite(overall)) overall = 5.0;
  overall = Math.max(0, Math.min(10, overall));
  const confidence = Math.max(0, Math.min(1, overall / 10));
  const weighted_score = Math.max(-100, Math.min(100, sign * overall * 10));

  const n = active.length;
  const agents = active.map((c) => {
    const signal = mapAdvisoryAction(c.suggested_action);
    const status = String(c.status ?? '').trim().toLowerCase();
    const statusSign = status === 'bullish' ? 1 : status === 'bearish' ? -1 : advisorySign(signal);
    let cConf = Number(c.confidence_score ?? 5);
    if (!Number.isFinite(cConf)) cConf = 5;
    cConf = Math.max(0, Math.min(10, cConf));
    return {
      name: String(c.indicator_name || c.component_type || 'Signal'),
      weight: 1 / n,
      score: Math.max(-100, Math.min(100, statusSign * cConf * 10)),
      signal,
      explanation: String(c.rationale_text ?? ''),
    };
  });

  const explanation = String(summary?.summary_text ?? advisory?.advisory_text ?? session.advisory_text ?? '');
  const sessionDate = String(aggregate?.session_date ?? summary?.session_date ?? '');
  const triggered_at = /^\d{4}-\d{2}-\d{2}$/.test(sessionDate)
    ? `${sessionDate}T00:00:00+07:00`
    : sessionDate || new Date().toISOString();

  return { decision, confidence, weighted_score, agents, explanation, triggered_at };
}
