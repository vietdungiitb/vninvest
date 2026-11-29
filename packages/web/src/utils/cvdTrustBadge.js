/**
 * C4 trust badge — hien thi "% coverage" that, KHONG bao "Verified 100%" gia.
 * Nguon: BE C1 (cvd_source, coverage_ratio).
 */
export function formatCvdTrustBadge(cvdSource, coverageRatio) {
  const pct = Math.round(Number(coverageRatio || 0) * 100);
  if (cvdSource === "full_tick") return `Tick đầy đủ (${pct}%)`;
  if (cvdSource === "partial_tick") return `Tick một phần (${pct}% KL phiên)`;
  return "Chỉ lệnh lớn ≥500M";
}

export function cvdTrustLevel(cvdSource, coverageRatio) {
  if (cvdSource === "full_tick" && Number(coverageRatio || 0) >= 0.8) return "verified";
  if (cvdSource === "partial_tick") return "warning";
  return "fallback";
}
