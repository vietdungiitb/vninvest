import "./StockDetailPage.css";
import { createElement, useCallback, useState, useMemo, useEffect, lazy, Suspense } from "react";
import { createPortal } from "react-dom";
import { useParams } from "react-router-dom";

import { useStockDetailPageModel } from "../features/stock-detail/hooks/useStockDetailPageModel.js";
import { createCoreApiAdapter } from "../adapters/coreApiAdapter.js";
import { useI18n } from "../context/LangContext.js";

// T2.1: singleton adapter (F-15)
let _pageCachedAdapter: any = null;
let _pageCachedEnv: any = null;
function getPageAdapter(env: any) {
  if (_pageCachedAdapter && _pageCachedEnv === env) return _pageCachedAdapter;
  _pageCachedAdapter = createCoreApiAdapter({ env: env as Record<string, string> });
  _pageCachedEnv = env;
  return _pageCachedAdapter;
}
import { StockDetailHeader } from "../features/stock-detail/components/StockDetailHeader.js";
import { StockSessionWitness } from "../features/stock-detail/components/StockSessionWitness.js";
const VNStockChartPanel = lazy(() => import("../components/VNStockChartPanel.js"));
import { PageErrorBoundary } from "../components/PageErrorBoundary.js";
import WhaleBubbleChart from "../components/WhaleBubbleChart.jsx";
import { StockDetailTabs } from "../features/stock-detail/components/StockDetailTabs.js";
import { WorkstationLayout, StockOrderBookWidget, StockExecutionLogWidget } from "../components/workstation/index.js";
import { useOrderBook, useTradeLog } from "../components/workstation/hooks/index.js";
import { AIAdvisoryPromptConfigDrawer } from "../components/AIAdvisoryPromptConfigDrawer.js";

const DEFAULT_ENV = {};
const e: (...args: any[]) => any = createElement as any;

interface PromptConfigSource {
  enabled: boolean;
  lookback: number;
  indicators?: string[];
}

interface PromptConfig {
  version: number;
  sources: Record<string, PromptConfigSource>;
}

interface EnvConfig {
  getToken?: () => string | null;
  [key: string]: unknown;
}

interface StockDetailPageProps {
  env?: EnvConfig;
  symbol?: string;
  className?: string;
}

export function StockDetailPage({ env = DEFAULT_ENV, symbol: propSymbol, className = "" }: StockDetailPageProps) {
  const { symbol: routeSymbol } = useParams<{ symbol: string }>();
  const { t } = useI18n();
  const symbol = propSymbol || routeSymbol || "";
  const [isWatched, setIsWatched] = useState(false);
  const [defaultWatchlistId, setDefaultWatchlistId] = useState<number | string | null>(null);
  const [toast, setToast] = useState<string | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [promptConfig, setPromptConfig] = useState<PromptConfig>(() => {
    const fallback: PromptConfig = {
      version: 2,
      sources: {
        whale: { enabled: true, lookback: 30 },
        dark_flow: { enabled: true, lookback: 30 },
        technical: { enabled: true, lookback: 20, indicators: ["rsi", "bollinger", "vols", "prices", "ma20", "ma50", "snapshot", "cdms"] },
        news: { enabled: true, lookback: 14 },
        market: { enabled: true, lookback: 7 },
        fundamental: { enabled: true, lookback: 90 },
        ownership: { enabled: true, lookback: 365 },
        sector: { enabled: true, lookback: 20 }
      }
    };
    try {
      const stored = localStorage.getItem(`ai_advisory_prompt_config:${symbol}`);
      if (stored) {
        const parsed = JSON.parse(stored);
        if (
          parsed &&
          typeof parsed === "object" &&
          typeof parsed.version === "number" &&
          parsed.sources &&
          typeof parsed.sources === "object"
        ) {
          return parsed as PromptConfig;
        }
      }
    } catch {
      // ignore
    }
    return fallback;
  });

  const showToast = useCallback((message: string) => {
    setToast(message);
    const timer = setTimeout(() => {
      setToast((curr) => curr === message ? null : curr);
    }, 3000);
    return () => clearTimeout(timer);
  }, []);

  const {
    activeTimeframe,
    setActiveTimeframe,
    activePeriod,
    setActivePeriod,
    selectedSession,
    setSelectedSession,
    setVisibleRange,
    loadingBlocking,
    loadingDeferred,
    error,
    profile,
    snapshot,
    setChartBars,
    orderFlowData,
    advisory,
    advisoryFallbackFlags,
    whaleFeed,
    whaleFeedMeta,
    darkMoneyData,
    cvdMetric,
    setCvdMetric,
    cvdAnchor,
    setCvdAnchor,
    marketCvdDaily,
    loadMoreWhaleFeed,
    news,
    financials,
    loadingNews,
    loadingFinancials,
    activeTab,
    setActiveTab,
    loadingProfile,
    refreshAdvisoryData,
    loadBlocking
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  } = useStockDetailPageModel({ env, initialSymbol: symbol } as any) as any;

  const handleSessionChange = useCallback((session: unknown) => {
    setSelectedSession(session);
  }, [setSelectedSession]);

  const isDailyOrWeeklyChart = useMemo(() => {
    const tf = String(activeTimeframe || "").toLowerCase();
    return tf === "d" || tf === "1d" || tf === "1w";
  }, [activeTimeframe]);

  const chartWhaleSignals = useMemo(() => {
    if (!isDailyOrWeeklyChart || !darkMoneyData?.whale_signals) return whaleFeed;
    return (darkMoneyData.whale_signals || []).map((s: any) => ({
      ts: s.time ?? s.ts ?? null,
      price: s.price ?? s.value ?? null,
      volume: s.volume ?? 0,
      // R-02b: VNStockChartPanel doc price tu `matched_value` truoc tien.
      // Neu giu s.value (VND) o day thi marker daily/weekly ve sai truc gia
      // (~1e9 thay vi ~1e4) du da co `price: s.price` o tren.
      matched_value: s.price ?? s.value ?? s.matched_value ?? null,
      value: s.value ?? s.price ?? null,
      side: s.direction || s.side || "buy",
      size_class: "shark",
    }));
  }, [isDailyOrWeeklyChart, darkMoneyData, whaleFeed]);

  const chartOrderFlowData = useMemo(() => {
    if (!isDailyOrWeeklyChart) return orderFlowData;
    const base = orderFlowData ? { ...orderFlowData } : {};
    // C4: khi chon Market CVD o khung 1D, dung cvd_series tu API (C1/C2/C3),
    // KHONG de darkMoneyData (WhaleAlertCanonical) ghi de.
    if (cvdMetric === "market" && marketCvdDaily?.cvd_series) {
      base.cvd_series = marketCvdDaily.cvd_series;
      base._cvd_source = marketCvdDaily.cvd_source || "market_tick_aggregate";
      base._cvd_coverage = marketCvdDaily.coverage_ratio;
      base._cvd_metric = "market";
      return base;
    }
    if (!darkMoneyData?.cvd_series) return orderFlowData;
    base.cvd_series = darkMoneyData.cvd_series;
    base._cvd_source = "dark-money-daily";
    base._cvd_metric = "whale";
    const latestDarkFlow = Array.isArray(darkMoneyData?.dark_flow_series)
      ? darkMoneyData.dark_flow_series[darkMoneyData.dark_flow_series.length - 1]
      : null;
    if (latestDarkFlow) {
      const df = {
        strength: latestDarkFlow.strength ?? null,
        signal_type: latestDarkFlow.signal_type ?? null,
        signal_count: latestDarkFlow.signal_count ?? null,
        whale_buy_value: latestDarkFlow.whale_buy_value ?? null,
        whale_sell_value: latestDarkFlow.whale_sell_value ?? null,
      };
      base.dark_flow = df;
      base.darkFlow = df;
      base.darkFlowStrength = df.strength;
      base.dark_flow_strength = df.strength;
    }
    return base;
  }, [isDailyOrWeeklyChart, darkMoneyData, orderFlowData, cvdMetric, marketCvdDaily]);

  // S6: Load watchlists, resolve default, sync isWatched state.
  useEffect(() => {
    if (!symbol) return;
    const adapter = getPageAdapter(env);
    let active = true;
    adapter
      .getWatchlists()
      .then((res: any) => {
        if (!active) return;
        const lists = res?.results ?? res ?? [];
        const defaultList = lists[0];
        if (!defaultList) {
          setDefaultWatchlistId(null);
          setIsWatched(false);
          return;
        }
        setDefaultWatchlistId(defaultList.id);
        return adapter.getWatchlistItems(defaultList.id).then((items: any) => {
          if (!active) return;
          const itemList = items?.results ?? items ?? [];
          setIsWatched(itemList.some((it: any) => String(it.symbol).toUpperCase() === symbol.toUpperCase()));
        });
      })
      .catch(() => {
        if (active) {
          setDefaultWatchlistId(null);
          setIsWatched(false);
        }
      });
    return () => {
      active = false;
    };
  }, [symbol, env]);

  const handleVisibleRangeChange = useCallback((range: unknown) => {
    setVisibleRange(range);
  }, [setVisibleRange]);

  const handleWatch = useCallback(() => {
    if (!defaultWatchlistId) {
      showToast(t("stockDetail.page.noWatchlist", { defaultValue: "Chưa có danh sách theo dõi. Vui lòng tạo trước khi thêm mã." }));
      return;
    }
    const next = !isWatched;
    setIsWatched(next);
    const adapter = getPageAdapter(env);
    const op = next
      ? adapter.addWatchlistItem(defaultWatchlistId, symbol)
      : adapter.removeWatchlistItem(defaultWatchlistId, symbol);
    op.catch(() => {
      setIsWatched(!next);
      showToast(t("stockDetail.page.watchUpdateFailed", { defaultValue: "Cập nhật danh sách theo dõi thất bại." }));
    });
  }, [defaultWatchlistId, isWatched, symbol, env, showToast, t]);

  const handleConfigChange = useCallback((nextConfig: PromptConfig) => {
    setPromptConfig(nextConfig);
    try {
      localStorage.setItem(`ai_advisory_prompt_config:${symbol}`, JSON.stringify(nextConfig));
    } catch {
      // ignore
    }
  }, [symbol]);

  const handleRefreshAdvisory = useCallback(() => {
    refreshAdvisoryData(promptConfig);
  }, [refreshAdvisoryData, promptConfig]);

  const handleAlertTrigger = useCallback(() => {
    setDrawerOpen(true);
  }, []);

  const handleTradeTrigger = useCallback(() => {
    showToast(t("stockDetail.page.tradeComingSoon", { symbol, defaultValue: `Chức năng giao dịch cho mã ${symbol} đang kết nối qua cổng bảo mật.` }));
  }, [symbol, showToast, t]);

  const isFeatureEnabled = useMemo(() => {
    if (typeof window !== "undefined") {
      const win = window as unknown as Record<string, Record<string, unknown>>;
      return win.__ENV__?.WORKSTATION_LAYOUT_V2 === true ||
             localStorage.getItem("workstation_v2") === "true";
    }
    return false;
  }, []);

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const useOrderBookResult: any = useOrderBook({ symbol, env, getToken: (env as EnvConfig)?.getToken, intervalMs: 5000, enabled: isFeatureEnabled && !!symbol } as any);
  const { orderBook, loading: loadingOrderBook, error: errorOrderBook, refresh: refreshOrderBook } = useOrderBookResult;

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const useTradeLogResult: any = useTradeLog({ symbol, env, getToken: (env as EnvConfig)?.getToken, intervalMs: 5000, maxItems: 100, enabled: isFeatureEnabled && !!symbol } as any);
  const { trades, loading: loadingTradeLog, error: errorTradeLog, refresh: refreshTradeLog } = useTradeLogResult;

  const prevClose = useMemo(() => {
    const s = snapshot as unknown as Record<string, unknown> | null;
    return s?.prev_price ?? s?.reference_price ?? null;
  }, [snapshot]);

  if (!symbol) {
    return e(
      "div",
      { className: `sdp-page ${className}` },
      e(
        "div",
        { className: "sdp-empty-state" },
        e("div", { className: "sdp-empty-icon" }, "📊"),
        e("p", { className: "sdp-empty-text" }, t("stockDetail.page.selectSymbol"))
      )
    );
  }

  if (!loadingBlocking && error) {
    return e(
      "div",
      { className: `sdp-page ${className}` },
      e(
        "div",
        { className: "sdp-error-state" },
        e("div", { className: "sdp-error-icon" }, "⚠️"),
        e("p", { className: "sdp-error-text" }, error),
        e(
          "button",
          {
            className: "sdp-retry-btn",
            type: "button",
            onClick: () => loadBlocking(),
          },
          t("stockDetail.page.retry", { defaultValue: "Thử lại" })
        )
      )
    );
  }

  const leftColumn = e(
    "div",
    { className: "sdp-left-workspace" },
    e(
      "div",
      { className: "sdp-chart-wrapper" },
      e(Suspense, { fallback: e("div", { className: "sdp-chart-skeleton" }, "Đang tải biểu đồ...") },
        e(VNStockChartPanel, {
        symbol,
        env,
        onBarsChange: setChartBars,
        loading: loadingBlocking,
        activePeriod,
        activeTimeframe,
        onPeriodChange: setActivePeriod,
        onTimeframeChange: setActiveTimeframe,
        onVisibleRangeChange: handleVisibleRangeChange,
        onSessionChange: handleSessionChange,
        orderFlowData: chartOrderFlowData,
        cvdMetric,
        cvdAnchor,
        onCvdMetricChange: setCvdMetric,
        onCvdAnchorChange: setCvdAnchor,
        cvdTrustBadge: (() => {
          if (cvdMetric !== "market") return t("stockDetail.cvdWhale");
          if (String(activeTimeframe).toLowerCase() === "w") {
            return t("stockDetail.cvdWeeklyUnsupported");
          }
          const source = chartOrderFlowData?._cvd_source;
          const coverage = chartOrderFlowData?._cvd_coverage;
          if (!source) return t("stockDetail.cvdWhale");
          const pct = Math.round(Number(coverage || 0) * 100);
          if (source === "full_tick") return t("stockDetail.cvdFullTick", { pct });
          if (source === "partial_tick") return t("stockDetail.cvdPartialTick", { pct });
          return t("stockDetail.cvdFallbackOnly");
        })(),
        whaleSignals: chartWhaleSignals,
        workspaceId: `stock-${symbol}`,
        // P34.4-staging: license offline (vni1.*) do Owner cap theo tenant qua
        // build-arg VITE_VNINVEST_LICENSE_KEY (secret nam tren VPS, khong vao repo).
        // Trong thi widget fail-closed free nhu cu.
        licenseKey: (import.meta.env.VITE_VNINVEST_LICENSE_KEY || undefined),
      }))
    ),
    e(
      "div",
      { className: "sdp-radar-wrapper" },
      e(WhaleBubbleChart, {
        selectedSymbol: symbol,
        env,
        isEmbedded: false,
        // S1: forward phiên được chọn từ click nến → bubble fetch đúng trade_date.
        // null = giữ hành vi cũ (phiên mới nhất do BE fallback).
        tradeDate: selectedSession?.tradeDate ?? null,
      })
    )
  );

  const rightColumn = e(
    "div",
    { className: "sdp-right-workspace" },
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    e(StockOrderBookWidget, { orderBook, loading: loadingOrderBook, error: errorOrderBook, onRefresh: refreshOrderBook } as any),
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    e(StockExecutionLogWidget, { trades, loading: loadingTradeLog, error: errorTradeLog, onRefresh: refreshTradeLog, prevClose } as any)
  );

  return e(
    PageErrorBoundary,
    {
      fallbackTitle: "Lỗi hiển thị Stock Detail",
      errorMessage: error || undefined,
      onRetry: () => {
        loadBlocking();
      },
    },
    e(
      "div",
      { className: `sdp-page ${className}` },

      e("div", { className: "sdp-bg-glow sdp-bg-glow-1", "aria-hidden": "true" }),
      e("div", { className: "sdp-bg-glow sdp-bg-glow-2", "aria-hidden": "true" }),

      e(StockDetailHeader, {
        symbol,
        profile,
        snapshot: loadingBlocking ? null : snapshot,
        loading: loadingBlocking,
        isWatched,
        onWatch: handleWatch,
        onAlertTrigger: handleAlertTrigger,
        onTradeTrigger: handleTradeTrigger
      }),

      e(StockSessionWitness, {
        selectedSession,
        onClearSession: () => setSelectedSession(null),
        loading: loadingDeferred
      }),

      isFeatureEnabled
        ? e(WorkstationLayout, {
            enabled: true,
            children: {
              left: leftColumn,
              right: rightColumn,
            },
          })
        : leftColumn,

      e(StockDetailTabs, {
        symbol,
        activeTab,
        setActiveTab,
        profile,
        loadingProfile,
        snapshot,
        orderFlowData,
        whaleFeed,
        whaleFeedMeta,
        onLoadMoreWhaleFeed: loadMoreWhaleFeed,
        advisory: {
          ...((advisory || {}) as Record<string, unknown>),
          ...((advisoryFallbackFlags || {}) as Record<string, unknown>),
        },
        selectedSession,
        loadingDeferred,
        news,
        loadingNews,
        financials,
        loadingFinancials,
        onRefreshAdvisory: handleRefreshAdvisory,
        onOpenConfigDrawer: () => setDrawerOpen(true)
      }),

      // S1 (drawer-portal): drawer overlay `position: fixed` bi rule
      // `.sdp-page > :not(.sdp-bg-glow)` (0,2,0) de thanh relative vi la con
      // truc tiep cua .sdp-page → rot xuong cuoi trang. Portal ra body
      // (mau SocSchedulerBoard) de fixed dung viewport that.
      drawerOpen
        ? (typeof document !== "undefined"
          ? createPortal(e(AIAdvisoryPromptConfigDrawer, {
            isOpen: drawerOpen,
            onClose: () => setDrawerOpen(false),
            config: promptConfig,
            onConfigChange: handleConfigChange
          }), document.body)
          : e(AIAdvisoryPromptConfigDrawer, {
            isOpen: drawerOpen,
            onClose: () => setDrawerOpen(false),
            config: promptConfig,
            onConfigChange: handleConfigChange
          }))
        : null,

      toast && e(
        "div",
        { className: "sdp-toast-container" },
        e("div", { className: "sdp-toast" }, `✨ ${toast}`)
      )
    )
  );
}

