import { createCoreApiAdapter } from './coreApiAdapter.js';
import { authTokenStorage } from './core/transport.js';
import {
  mapCorporateActionToCorporateEvent,
  mapNewsListToNewsItems,
} from '../utils/corporateEventMapper.js';

function normalizeTimeframe(tf) {
  const lower = (tf || '').toLowerCase();
  if (lower === 'd' || lower === '1d') return 'D';
  if (lower === '1h') return '1H';
  return tf;
}

function resolveDays(timeframe, before, limit) {
  const lower = (timeframe || '').toLowerCase();
  let intervalMs = 60 * 60 * 1000;
  if (lower.includes('m')) {
    const mins = parseInt(lower) || 15;
    intervalMs = mins * 60 * 1000;
  } else if (lower.includes('d')) {
    intervalMs = 24 * 60 * 60 * 1000;
  } else if (lower.includes('h')) {
    const hrs = parseInt(lower) || 1;
    intervalMs = hrs * 60 * 60 * 1000;
  }
  const requestedWindowMs = Math.max(1, limit) * intervalMs;
  const anchorWindowMs = Math.max(0, Date.now() - before.getTime());
  return Math.max(1, Math.min(3650, Math.ceil((anchorWindowMs + requestedWindowMs) / 86400000)));
}

function extractPoints(payload) {
  const points = payload.points
    ?? payload.results
    ?? payload.bars
    ?? payload.candles
    ?? payload.data?.points
    ?? (Array.isArray(payload) ? payload : null);
  return Array.isArray(points) ? points : [];
}

function mapToBar(p, i, adjusted = false, intraday = false) {
  const date = new Date(p.timestamp ?? p.time ?? p.date);
  // Payload giá CHỈ có key `adj_close` (daily = giá hiệu dụng, intraday = bar.close).
  // Không còn key `close` ở cả 2 nhánh — intraday đọc cùng p.adj_close.
  const close = Number(p.adj_close);
  if (!Number.isFinite(close) || close <= 0) return null;
  // Factor từ adj_factor hoặc raw_close — KHÔNG suy từ key `close` (đã bỏ).
  const stated = Number(p.adj_factor);
  const raw = Number(p.raw_close);
  const base = Number.isFinite(raw) && raw > 0 ? raw : NaN;
  const derived = Number.isFinite(base) && base > 0 ? close / base : 1;
  const factor = Number.isFinite(stated) && stated > 0 ? stated : derived;
  // close lấy từ adj_close ⇒ O/H/L PHẢI cùng factor, kể cả khi flag off
  // (nếu không, cùng một nến có open raw / close adjusted).
  const scale = factor;
  return {
    date,
    open: Number(p.open ?? close) * scale,
    high: Number(p.high ?? close) * scale,
    low: Number(p.low ?? close) * scale,
    close,
    volume: Number(p.volume ?? 0),
    index: i,
    dataIndex: i,
  };
}

export function parseBars(payload, state) {
  const adjusted = payload?.adjusted_display === true;
  const rawPoints = extractPoints(payload);
  // Chỉ lọc theo adj_close khi payload THỰC SỰ mang metadata adjusted.
  // IntradayBar không có field này — nếu lọc sẽ làm chart 1m/5m/1H rỗng.
  const hasAdjMetadata = rawPoints.some(
    (p) => p.adj_close != null || p.adj_factor != null || p.price_source != null,
  );
  const missingAdjusted = hasAdjMetadata
    && rawPoints.some((p) => !(Number.isFinite(Number(p.adj_close)) && Number(p.adj_close) > 0));
  const points = hasAdjMetadata
    ? rawPoints.filter(
      (p) => Number.isFinite(Number(p.adj_close)) && Number(p.adj_close) > 0
        && (!adjusted || p.price_source !== 'unmapped_cafef'),
    )
    : rawPoints;
  const sorted = points.sort((a, b) =>
    new Date(a.timestamp ?? a.time ?? a.date).getTime()
    - new Date(b.timestamp ?? b.time ?? b.date).getTime());

  // S6: never render one chart with mixed adjustment bases. If the series has
  // any CafeF row, keep only the consistent adjusted subset; a 100% legacy
  // series stays visible but is labelled as provider-adjusted fallback.
  let basis = 'raw';
  let note;
  const visible = sorted;
  if (adjusted) {
    const withFactor = sorted.filter(
      (p) => p.adj_factor != null && Number(p.adj_factor) > 0,
    );
    if (sorted.length > 0) {
      basis = 'adjusted';
      if (withFactor.length < sorted.length) {
        note = 'mixed_sources_partial_adjustment_basis';
      }
    }
  }
  // Basis do BE khai báo (SSOT) — FE không tự suy từ price_source nữa.
  if (payload?.price_basis) basis = payload.price_basis;
  if (missingAdjusted) note = 'missing_adjusted';
  if (state) {
    if (state.priceBasis !== basis) {
      state.priceBasis = basis;
      if (typeof state._notify === 'function') state._notify(basis);
    }
    state.basisNote = note;
  }
  return visible
    .map((p, i) => mapToBar(p, i, adjusted, !hasAdjMetadata))
    .filter((b) => b !== null && !isNaN(b.date.getTime()));
}

export function createChartStockDataAdapter({ env = {} }) {
  const coreAdapter = createCoreApiAdapter({
    env,
    getToken: () => authTokenStorage.getAccessToken(),
    getRefreshToken: () => authTokenStorage.getRefreshToken(),
    setTokens: (tokens) => authTokenStorage.setTokens(tokens),
    clearTokens: () => authTokenStorage.clearTokens(),
  });

  // M5c/M6b: trạng thái basis của payload gần nhất + listener reactive (R-B).
  const basisListeners = new Set();
  const priceBasisState = {
    priceBasis: 'raw',
    _notify(next) { basisListeners.forEach((cb) => cb(next)); },
  };

  const adapter = {
    label: 'core-api-adapter',

    getPriceBasis() {
      return priceBasisState.priceBasis;
    },

    subscribePriceBasis(cb) {
      if (typeof cb !== 'function') return () => {};
      basisListeners.add(cb);
      return () => basisListeners.delete(cb);
    },

    getSourceSemantics() {
      return {
        sourceId: 'core-api-adapter',
        sourceContractVersion: 'vnstocks-window-v1',
        instrumentClass: 'equity',
        coverageMode: 'window-hint',
        sessionModel: 'exchange-calendar',
        timezone: 'Asia/Ho_Chi_Minh',
        sessionCalendarId: 'vn-exchange-calendar',
        supportsExactRangeFetch: false,
        supportsBackwardAnchor: true,
        supportsForwardAnchor: false,
        supportsLiveBars: true,
        maxBarsPerRequest: 3650,
        finalityMode: 'historically-correctable',
        expectedGapReasons: ['not-fetched', 'market-closed', 'source-no-data', 'rate-limited', 'boundary-exhausted'],
      };
    },

    async fetchBarsInRange(symbol, timeframe, from, to, chartId) {
      const days = Math.max(1, Math.min(3650, Math.ceil(Math.max(0, Date.now() - from.getTime()) / 86400000)));
      const payload = await coreAdapter.getStockChartHistory(symbol, {
        timeframe: normalizeTimeframe(timeframe),
        days,
      });
      const fromTs = from.getTime();
      const toTs = to.getTime();
      return parseBars(payload, priceBasisState).filter((bar) => bar.date.getTime() >= fromTs && bar.date.getTime() <= toTs);
    },

    async fetchBarsBefore(symbol, timeframe, before, limit, chartId) {
      const safeLimit = limit ?? 300;
      const days = resolveDays(timeframe, before, safeLimit);
      const payload = await coreAdapter.getStockChartHistory(symbol, {
        timeframe: normalizeTimeframe(timeframe),
        days,
      });
      const beforeTs = before.getTime();
      return parseBars(payload, priceBasisState)
        .filter((bar) => bar.date.getTime() < beforeTs)
        .slice(-safeLimit);
    },

    subscribeToBar(symbol, timeframe, onBar) {
      if (!symbol || typeof onBar !== 'function') return () => {};
      if (!this._barCallbacks) this._barCallbacks = new Map();
      this._barCallbacks.set(symbol, onBar);
      // backward compat: keep single callback for code that reads _onBarCallback
      this._onBarCallback = onBar;
      return () => {
        this._barCallbacks.delete(symbol);
        if (this._barCallbacks.size === 0) this._onBarCallback = null;
        else this._onBarCallback = [...this._barCallbacks.values()].pop();
      };
    },

    pushRealtimeBar(arg1, arg2) {
      let symbol = null;
      let bar = arg1;
      if (typeof arg1 === 'string') {
        symbol = arg1;
        bar = arg2;
      }
      if (!this._barCallbacks || this._barCallbacks.size === 0) {
        // backward compat: single callback
        if (this._onBarCallback) {
          this._onBarCallback(bar);
          return true;
        }
        return false;
      }
      if (symbol) {
        const cb = this._barCallbacks.get(symbol);
        if (cb) { cb(bar); return true; }
        return false;
      }
      // broadcast (single chart or no symbol specified)
      let called = false;
      for (const cb of this._barCallbacks.values()) { cb(bar); called = true; }
      return called;
    },

    subscribeToTrades(symbol, onTrades) {
      if (!symbol || typeof onTrades !== "function") return () => {};
      let active = true;
      let timer = null;
      const poll = () => {
        coreAdapter
          .getRealtimeIntraday(symbol, { page_size: 50 })
          .then((res) => {
            if (!active) return;
            const data = res?.data ?? res;
            const trades = data?.trades ?? data?.results ?? data ?? [];
            if (Array.isArray(trades) && trades.length) onTrades(trades);
          })
          .catch(() => {})
          .finally(() => {
            if (active) timer = setTimeout(poll, 5000);
          });
      };
      poll();
      return () => {
        active = false;
        if (timer) clearTimeout(timer);
      };
    },

    subscribeToOrderbook(symbol, onOrderbook) {
      if (!symbol || typeof onOrderbook !== "function") return () => {};
      let active = true;
      let timer = null;
      const poll = () => {
        coreAdapter
          .getRealtimeDepthChart(symbol)
          .then((res) => {
            if (!active) return;
            const data = res?.data ?? res;
            if (data && (data.bids || data.asks)) onOrderbook(data);
          })
          .catch(() => {})
          .finally(() => {
            if (active) timer = setTimeout(poll, 5000);
          });
      };
      poll();
      return () => {
        active = false;
        if (timer) clearTimeout(timer);
      };
    },

    async searchSymbols(query) {
      try {
        const payload = await coreAdapter.getSymbolList({ q: query, limit: 20 });
        const results = payload?.results ?? payload ?? [];
        if (!Array.isArray(results) || results.length === 0) {
          return [{ symbol: query, name: 'Không tìm thấy', exchange: '' }];
        }
        return results.map((s) => ({
          symbol: s.symbol ?? s.code ?? '',
          name: s.name ?? s.company_name ?? '',
          exchange: s.exchange ?? s.market ?? '',
        }));
      } catch {
        return [{ symbol: query, name: 'Không tìm thấy', exchange: '' }];
      }
    },

    /**
     * Widget goi theo visible range (fromMs/toMs) — tra CorporateEvent[].
     * Widget tu dien timeIndex tu timestamp; fail -> [] (live trung thuc).
     */
    async fetchCorporateEvents(symbol, fromMs, toMs) {
      try {
        if (!symbol || !Number.isFinite(fromMs) || !Number.isFinite(toMs)) return [];
        const from = new Date(fromMs).toISOString().slice(0, 10);
        const to = new Date(toMs).toISOString().slice(0, 10);
        const payload = await coreAdapter.getCorporateActions(symbol, { from, to, limit: 1000 });
        const actions = payload?.actions ?? payload?.data?.actions ?? [];
        if (!Array.isArray(actions)) return [];
        return actions.map(mapCorporateActionToCorporateEvent).filter(Boolean);
      } catch {
        return [];
      }
    },

    /**
     * Widget enterprise presence — tra NewsItem[] hoac null khi khong co tin.
     */
    async fetchSymbolNews(symbol, limit = 20) {
      try {
        if (!symbol) return null;
        const payload = await coreAdapter.getStockNews(symbol, { page_size: limit });
        const news = payload?.news ?? payload?.data?.news ?? [];
        const items = mapNewsListToNewsItems(news, limit).map((item) => ({
          ...item,
          symbol: String(symbol).toUpperCase(),
        }));
        return items.length ? items : null;
      } catch {
        return null;
      }
    },
  };

  return adapter;
}
