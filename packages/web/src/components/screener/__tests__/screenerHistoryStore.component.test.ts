import { describe, it, expect } from "vitest";
import { buildTrades, loadScreenerRuns, type ScreenerRunEntry } from "../screenerHistoryStore.js";

describe("loadScreenerRuns migration", () => {
  it("maps legacy `close` key to `adj_close` without losing history", () => {
    const store = new Map<string, string>();
    (globalThis as unknown as { localStorage: Storage }).localStorage = {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => void store.set(k, v),
      removeItem: (k: string) => void store.delete(k),
      clear: () => store.clear(),
      key: () => null,
      length: 0,
    } as Storage;
    store.set(
      "vninvest_screener_history_v1",
      JSON.stringify([{
        id: "old", ruleId: 1, ruleName: "r", timestamp: 1000,
        rows: [{ symbol: "HPG", close: 25, action: "HOLD", score: 40 }],
      }]),
    );
    const runs = loadScreenerRuns();
    expect(runs).toHaveLength(1);
    expect(runs[0].rows[0].adj_close).toBe(25);
    const persisted = JSON.parse(store.get("vninvest_screener_history_v1")!);
    expect(persisted[0].rows[0].adj_close).toBe(25);
  });
});

function entry(id: string, ts: number, rows: ScreenerRunEntry["rows"]): ScreenerRunEntry {
  return { id, ruleId: 1, ruleName: "r", timestamp: ts, rows };
}

describe("buildTrades (P0.7 T1)", () => {
  it("scores BUY wins/losses against the next available price", () => {
    const runs = [
      entry("a", 1000, [{ symbol: "HPG", adj_close: 10, action: "BUY", score: 80 }]),
      entry("b", 2000, [{ symbol: "HPG", adj_close: 12, action: "HOLD", score: 50 }]),
      entry("c", 3000, [{ symbol: "HPG", adj_close: 9, action: "HOLD", score: 40 }]),
    ];
    const trades = buildTrades(runs, null);
    // first later close (12) is used as exit -> BUY 10 -> 12 wins
    expect(trades).toHaveLength(1);
    expect(trades[0]).toMatchObject({ symbol: "HPG", action: "BUY", entry: 10, exit: 12, win: true });
  });

  it("inverts the win condition for SELL", () => {
    const runs = [
      entry("a", 1000, [{ symbol: "VIC", adj_close: 50, action: "SELL", score: 20 }]),
      entry("b", 2000, [{ symbol: "VIC", adj_close:45, action: "HOLD", score: 30 }]),
    ];
    const down = buildTrades(runs, null);
    expect(down).toHaveLength(1);
    expect(down[0].win).toBe(true); // SELL 50 -> 45 wins
    const up = buildTrades(
      [entry("a", 1000, [{ symbol: "VIC", adj_close: 50, action: "SELL", score: 20 }]),
       entry("b", 2000, [{ symbol: "VIC", adj_close: 55, action: "HOLD", score: 30 }])],
      null,
    );
    expect(up[0].win).toBe(false);
  });

  it("prefers currentPrices over later runs and skips rows without exit", () => {
    const runs = [
      entry("a", 1000, [
        { symbol: "HPG", adj_close: 10, action: "BUY", score: 80 },
        { symbol: "NExit", adj_close: 5, action: "BUY", score: 70 },
        { symbol: "NoClose", adj_close: null, action: "BUY", score: 70 },
        { symbol: "Hold", adj_close: 7, action: "HOLD", score: 50 },
      ]),
      entry("b", 2000, [{ symbol: "HPG", adj_close: 12, action: "HOLD", score: 50 }]),
    ];
    const trades = buildTrades(runs, { HPG: 11 });
    expect(trades).toHaveLength(1);
    expect(trades[0]).toMatchObject({ symbol: "HPG", entry: 10, exit: 11, win: true });
  });

  it("handles empty histories", () => {
    expect(buildTrades([], null)).toEqual([]);
    expect(buildTrades([entry("a", 1, [])], {})).toEqual([]);
  });
});
