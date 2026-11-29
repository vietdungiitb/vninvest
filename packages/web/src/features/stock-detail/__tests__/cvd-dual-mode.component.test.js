import { describe, expect, it, vi } from "vitest";

import { mapToCvdSeries } from "../../../utils/VNInvestSignalAdapter.js";
import { formatCvdTrustBadge } from "../../../utils/cvdTrustBadge.js";

describe("C4 dual-mode CVD adapter", () => {
  it("mapToCvdSeries preserves C2/C3 fields", () => {
    const mapped = mapToCvdSeries([{
      bucket_ts: "2026-11-25T10:00:00+07:00",
      buy_volume: 100_000_000,
      sell_volume: 90_000_000,
      buy_value: 100_000_000,
      sell_value: 90_000_000,
      delta: 10_000_000,
      cvd: 10_000_000,
      cumulative_cvd: 10_000_000,
      buy_shares: 1000,
      sell_shares: 900,
      cvd_open: 0,
      cvd_high: 20_000_000,
      cvd_low: -5_000_000,
      cvd_close: 10_000_000,
      cvd_ohlc_exact: true,
      cvd_source: "full_tick",
      coverage_ratio: 0.95,
      trade_count: 12,
      absorption_signal: "bullish_absorption",
      divergence_signal: null,
    }]);
    expect(mapped).toHaveLength(1);
    expect(mapped[0].delta).toBe(10_000_000);
    expect(mapped[0].buy_shares).toBe(1000);
    expect(mapped[0].cvd_open).toBe(0);
    expect(mapped[0].cvd_high).toBe(20_000_000);
    expect(mapped[0].cvd_low).toBe(-5_000_000);
    expect(mapped[0].cvd_close).toBe(10_000_000);
    expect(mapped[0].cvd_ohlc_exact).toBe(true);
    expect(mapped[0].cvd_source).toBe("full_tick");
    expect(mapped[0].coverage_ratio).toBe(0.95);
    expect(mapped[0].trade_count).toBe(12);
    expect(mapped[0].absorption_signal).toBe("bullish_absorption");
  });

  it("getSessionFactsCvd forwards metric, anchor and period", async () => {
    const { createMarketClient } = await import("../../../adapters/core/market.js");
    const coreGet = vi.fn().mockResolvedValue({ cvd_series: [] });
    const client = createMarketClient({ coreGet });

    await client.getSessionFactsCvd("vic", {
      window: "1D", period: "3M", metric: "market", anchor: "1M",
    });

    expect(coreGet).toHaveBeenCalledWith(
      "/session-facts/VIC/cvd/?window=1D&period=3M&metric=market&anchor=1M"
    );
  });
});

describe("C4 trust badge", () => {
  it("labels real coverage, never claims verified 100%", () => {
    expect(formatCvdTrustBadge("full_tick", 0.95)).toContain("95%");
    expect(formatCvdTrustBadge("partial_tick", 0.21)).toContain("21%");
    expect(formatCvdTrustBadge("whale_fallback_only", 0)).toContain("500M");
    expect(formatCvdTrustBadge("partial_tick", 0.21)).not.toContain("100%");
  });
});
