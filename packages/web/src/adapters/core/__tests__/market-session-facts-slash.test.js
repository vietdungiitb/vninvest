import { jest } from '@jest/globals';
import { createMarketClient } from "../market.js";

// F-07 (PEER_REVIEW_20261121): FE goi `/session-facts/VIC/cvd?window=1h`
// thieu trailing slash trong khi BE route co slash
// (`core-route-manifest.json` co `/core/v1/session-facts/<str:symbol>/cvd/`)
// => Django APPEND_SLASH tra 301, mat 8.7s moi request.
describe("market adapter - session facts trailing slash (F-07)", () => {
  it("getSessionFactsCvd requests the slash-terminated route (no 301)", async () => {
    const coreGet = jest.fn().mockResolvedValue({ data: [] });
    const client = createMarketClient({ coreGet });

    await client.getSessionFactsCvd("VIC", { window: "1h" });

    expect(coreGet).toHaveBeenCalledWith("/session-facts/VIC/cvd/?window=1h", { ttlMs: 15000 });
  });

  it("uppercase-normalizes the symbol like other market methods", async () => {
    const coreGet = jest.fn().mockResolvedValue({ data: [] });
    const client = createMarketClient({ coreGet });

    await client.getSessionFactsCvd("vic", { window: "1h" });

    expect(coreGet).toHaveBeenCalledWith("/session-facts/VIC/cvd/?window=1h", { ttlMs: 15000 });
  });
});

// D-PERF-06: read-only market GETs opt into the 15s transport cache and every
// builder must keep the trailing slash BEFORE `?query` (APPEND_SLASH 301).
describe("market adapter - D-PERF-06 TTL cache + trailing slash before query", () => {
  const cases = [
    {
      name: "getSessionFactsCvd",
      call: (client) => client.getSessionFactsCvd("VIC", { window: "1h" }),
      expectedPath: "/session-facts/VIC/cvd/?window=1h",
    },
    {
      name: "getStockOrderFlow",
      call: (client) => client.getStockOrderFlow("VIC", { window: "1h" }),
      expectedPath: "/stock-management/stocks/VIC/order-flow/?window=1h",
    },
    {
      name: "getWhaleAnalyticsSnapshot",
      call: (client) => client.getWhaleAnalyticsSnapshot("VIC", { timeframe: "1h", compact: 1 }),
      expectedPath: "/workspace/whale-analytics/VIC/?timeframe=1h&compact=1",
    },
    {
      name: "getWhaleFeedAggregate",
      call: (client) => client.getWhaleFeedAggregate("VIC", { limit: 5 }),
      expectedPath: "/realtime/whale-feed-aggregate/VIC/?limit=5",
    },
    {
      name: "getDarkMoneyHistory",
      call: (client) => client.getDarkMoneyHistory("VIC", { interval: "1D", period: "3M" }),
      expectedPath: "/stock-management/stocks/VIC/dark-money-history/?interval=1D&period=3M",
    },
  ];

  cases.forEach(({ name, call, expectedPath }) => {
    it(`${name} keeps the slash before the query and opts into ttlMs=15000`, async () => {
      const coreGet = jest.fn().mockResolvedValue({ data: [] });
      const client = createMarketClient({ coreGet });

      await call(client);

      expect(expectedPath).toMatch(/\/\?/);
      expect(coreGet).toHaveBeenCalledWith(expectedPath, { ttlMs: 15000 });
    });
  });
});
