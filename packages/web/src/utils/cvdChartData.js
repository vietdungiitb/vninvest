/**
 * C4: quyet dinh cvd_series nao duoc render — thuan, de test khong can DOM.
 * 1D+market -> API Market CVD; 1W+market -> van Whale CVD (PLAN §151).
 */
export function resolveChartOrderFlowData({
  isDailyOrWeeklyChart,
  cvdMetric = 'whale',
  activeTimeframe = '1D',
  marketCvdDaily = null,
  darkMoneyData = null,
  orderFlowData = null,
}) {
  if (!isDailyOrWeeklyChart) return { data: orderFlowData, source: 'intraday' };

  const tf = String(activeTimeframe || '').toLowerCase();
  const isWeekly = tf === 'w' || tf === '1w';
  if (cvdMetric === 'market' && !isWeekly && marketCvdDaily?.cvd_series) {
    const base = orderFlowData ? { ...orderFlowData } : {};
    return {
      data: {
        ...base,
        cvd_series: marketCvdDaily.cvd_series,
        _cvd_source: marketCvdDaily.cvd_source || 'market_tick_aggregate',
        _cvd_coverage: marketCvdDaily.coverage_ratio,
        _cvd_metric: 'market',
      },
      source: 'market',
    };
  }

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
