const STORAGE_KEY = "vninvest_screener_history_v1";
const MAX_RUNS = 20;

export type HistoryAction = "BUY" | "SELL" | "HOLD" | "STAND_ASIDE" | null;

export interface HistoryRow {
  symbol: string;
  adj_close: number | null;
  action: HistoryAction;
  score: number | null;
}

export interface ScreenerRunEntry {
  id: string;
  serverId?: number;
  ruleId: number | null;
  ruleName: string;
  timestamp: number;
  rows: HistoryRow[];
}

export function loadScreenerRuns(): ScreenerRunEntry[] {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    if (!Array.isArray(parsed)) return [];
    // One-time migration: bản history cũ lưu key `close`; contract mới chỉ
    // dùng `adj_close`. Đọc key cũ để không mất lịch sử người dùng.
    const migrated = (parsed as ScreenerRunEntry[]).map((run) => ({
      ...run,
      rows: Array.isArray(run.rows)
        ? run.rows.map((row) => {
          const legacy = (row as unknown as { close?: number | null }).close;
          if (row.adj_close == null && legacy != null) {
            return { ...row, adj_close: legacy };
          }
          return row;
        })
        : [],
    }));
    if (JSON.stringify(migrated) !== JSON.stringify(parsed)) {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(migrated));
    }
    return migrated;
  } catch {
    return [];
  }
}

export function saveScreenerRun(entry: ScreenerRunEntry): ScreenerRunEntry[] {
  const existing = loadScreenerRuns();
  const next = [entry, ...existing].slice(0, MAX_RUNS);
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(next));
  } catch {
    /* ignore quota / private mode */
  }
  return next;
}

export interface TradeResult {
  symbol: string;
  action: "BUY" | "SELL";
  entry: number;
  exit: number;
  win: boolean;
}

export function buildTrades(
  runs: ScreenerRunEntry[],
  currentPrices: Record<string, number | null> | null
): TradeResult[] {
  const asc = [...runs].sort((a, b) => a.timestamp - b.timestamp);
  const bySymbol = new Map<string, { ts: number; adj_close: number }[]>();
  asc.forEach((run) => {
    run.rows.forEach((row) => {
      if (row.adj_close == null) return;
      if (!bySymbol.has(row.symbol)) bySymbol.set(row.symbol, []);
      bySymbol.get(row.symbol)!.push({ ts: run.timestamp, adj_close: row.adj_close });
    });
  });

  const trades: TradeResult[] = [];
  asc.forEach((run) => {
    run.rows.forEach((row) => {
      if (row.action !== "BUY" && row.action !== "SELL") return;
      if (row.adj_close == null) return;
      const entry = row.adj_close;
      let exit: number | null =
        currentPrices && currentPrices[row.symbol] != null ? currentPrices[row.symbol] : null;
      if (exit == null) {
        const later = bySymbol.get(row.symbol)?.find((d) => d.ts > run.timestamp);
        exit = later ? later.adj_close : null;
      }
      if (exit == null) return;
      const win = row.action === "BUY" ? exit > entry : exit < entry;
      trades.push({ symbol: row.symbol, action: row.action, entry, exit, win });
    });
  });
  return trades;
}
