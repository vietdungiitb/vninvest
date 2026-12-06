/**
 * D-PERF-06 / T-09 — WatchlistDetailPanel whale flow sourcing.
 *
 * Pin the request fan-out: the aggregate call is primary and the analytics
 * snapshot is a SEQUENTIAL fallback only when the aggregate is empty/errors.
 * Before the fix both were fired in parallel on every row click.
 */
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, cleanup, waitFor } from "@testing-library/react";

const h = vi.hoisted(() => ({
  getWhaleFeedAggregate: vi.fn(),
  getWhaleFeed: vi.fn(),
  getStockNews: vi.fn(),
  getAdvisoryLatest: vi.fn(),
  getWhaleAnalyticsSnapshot: vi.fn(),
  setActiveSymbolDetail: vi.fn(),
}));

vi.mock("./WatchlistContext", () => ({
  useWatchlist: () => ({
    activeSymbolDetail: "VIC",
    setActiveSymbolDetail: h.setActiveSymbolDetail,
  }),
}));

vi.mock("../../../context/LangContext.js", () => ({
  useI18n: () => ({ t: (key: string, opts?: { defaultValue?: string }) => opts?.defaultValue ?? key }),
}));

vi.mock("../../../adapters/coreApiAdapter.js", () => ({
  coreApiAdapter: {
    getWhaleFeedAggregate: (...args: unknown[]) => h.getWhaleFeedAggregate(...args),
    getWhaleFeed: (...args: unknown[]) => h.getWhaleFeed(...args),
    getStockNews: (...args: unknown[]) => h.getStockNews(...args),
    getAdvisoryLatest: (...args: unknown[]) => h.getAdvisoryLatest(...args),
    getWhaleAnalyticsSnapshot: (...args: unknown[]) => h.getWhaleAnalyticsSnapshot(...args),
  },
}));

vi.mock("@vninvestcharts/widget", () => ({
  VNInvestCharts: () => <div data-testid="widget-stub" />,
}));

// eslint-disable-next-line import/first
import { WatchlistDetailPanel } from "./WatchlistDetailPanel";

function localToday() {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}-${String(now.getDate()).padStart(2, "0")}`;
}

describe("WatchlistDetailPanel — D-PERF-06 whale flow", () => {
  beforeEach(() => {
    Object.values(h).forEach((mock) => mock.mockReset());
    h.getStockNews.mockResolvedValue({ results: [] });
    h.getAdvisoryLatest.mockResolvedValue(null);
    h.getWhaleAnalyticsSnapshot.mockResolvedValue({ results: [] });
    h.getWhaleFeed.mockResolvedValue({ results: [] });
  });

  afterEach(() => cleanup());

  it("aggregate có data → KHÔNG gọi snapshot, query dùng sort=ts + ngày local", async () => {
    h.getWhaleFeedAggregate.mockResolvedValue({
      results: [{ ts: "2026-12-06T09:00:00+07:00", matched_value: 1_000_000_000, side: "buy" }],
    });

    render(<WatchlistDetailPanel />);

    await waitFor(() =>
      expect(h.getWhaleFeedAggregate).toHaveBeenCalledWith(
        "VIC",
        expect.objectContaining({ session_date: localToday(), limit: 5, sort: "ts" }),
      ),
    );
    await waitFor(() => expect(screen.getByText(/MUA/)).toBeTruthy());
    expect(h.getWhaleAnalyticsSnapshot).not.toHaveBeenCalled();
  });

  it("aggregate rỗng → fallback tuần tự sang snapshot", async () => {
    h.getWhaleFeedAggregate.mockResolvedValue({ results: [] });
    h.getWhaleAnalyticsSnapshot.mockResolvedValue({
      whale_feed: [{ ts: "2026-12-06T09:00:00+07:00", matched_value: 500_000_000, side: "sell" }],
    });

    render(<WatchlistDetailPanel />);

    await waitFor(() => expect(h.getWhaleAnalyticsSnapshot).toHaveBeenCalledTimes(1));
    await waitFor(() => expect(screen.getByText(/BÁN/)).toBeTruthy());
  });
});
