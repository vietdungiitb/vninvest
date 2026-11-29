/**
 * C4 trust badge — hien thi "% coverage" that, KHONG bao "Verified 100%" gia.
 * Nhan `t` tu i18n de tranh hardcode chuoi trong src/utils (gate scope).
 */
const KEY_BY_SOURCE = {
  full_tick: 'stockDetail.cvdFullTick',
  partial_tick: 'stockDetail.cvdPartialTick',
  whale_fallback_only: 'stockDetail.cvdFallbackOnly',
};

export function formatCvdTrustBadge(cvdSource, coverageRatio, t = (key, opts) => key) {
  const key = KEY_BY_SOURCE[cvdSource] || KEY_BY_SOURCE.whale_fallback_only;
  const pct = Math.round(Number(coverageRatio || 0) * 100);
  return key === 'stockDetail.cvdFallbackOnly'
    ? t(key)
    : t(key, { pct });
}

export function cvdTrustLevel(cvdSource, coverageRatio) {
  if (cvdSource === 'full_tick' && Number(coverageRatio || 0) >= 0.8) return 'verified';
  if (cvdSource === 'partial_tick') return 'warning';
  return 'fallback';
}
