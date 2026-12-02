/**
 * C4/WEB-S1: quyet dinh cvd_series nao duoc render - thuan, de test khong can DOM.
 * Market metric: dung cho ca intraday va 1D (khong 1W). Whale metric: giu hanh vi cu.
 */
export function resolveChartOrderFlowData({
  isDailyOrWeeklyChart,
  cvdMetric = 'whale',
  activeTimeframe = '1D',
  marketCvdData = null,
  marketCvdDaily = null,
  darkMoneyData = null,
  orderFlowData = null,
}) {
  const marketData = marketCvdData ?? marketCvdDaily;
  const tf = String(activeTimeframe || '').toLowerCase();
  const isWeekly = tf === 'w' || tf === '1w';

  if (cvdMetric === 'market' && !isWeekly && marketData?.cvd_series) {
    const base = orderFlowData ? { ...orderFlowData } : {};
    return {
      data: {
        ...base,
        cvd_series: marketData.cvd_series,
        _cvd_source: marketData.cvd_source || 'market_tick_aggregate',
        _cvd_coverage: marketData.coverage_ratio,
        _cvd_metric: 'market',
      },
      source: 'market',
    };
  }

  if (!isDailyOrWeeklyChart) return { data: orderFlowData, source: 'intraday' };

  const base = orderFlowData ? { ...orderFlowData } : {};
  if (!darkMoneyData?.cvd_series) return { data: orderFlowData, source: isWeekly ? 'whale_weekly' : 'whale' };
  return {
    data: {
      ...base,
      cvd_series: darkMoneyData.cvd_series,
      _cvd_source: 'dark-money-daily',
      _cvd_metric: 'whale',
    },
    source: isWeekly ? 'whale_weekly' : 'whale',
  };
}
