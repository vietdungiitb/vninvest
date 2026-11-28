"""S6 / REQ-BE-M09 — 6 bất biến I-1..I-6 (fail-before: module chua ton tai)."""
from __future__ import annotations

from datetime import date, datetime, time, timezone as dt_timezone

from django.test import TestCase

from market_serving.reconciliation import check_invariants


def _clean(**overrides):
    payload = {
        'bar_volume': 1000,
        'market_buy': 60_000_000,
        'market_sell': 40_000_000,
        'whale_buy': 10_000_000,
        'whale_sell': 5_000_000,
        'bar_close': 100_000,
        'daily_price_volume': 1000,
        'auction_aggressor_rows': [],
        'sell_ratios_5d': [0.5, 0.55, 0.48, 0.52, 0.5],
        'matched_values': [(100_000, 1000, 100_000_000)],
        'coverage_from': date(2026, 1, 1),
        'first_bucket_dates': [date(2026, 11, 25)],
    }
    payload.update(overrides)
    return payload


class ReconciliationInvariantTests(TestCase):
    def test_clean_payload_has_no_violation(self):
        assert check_invariants(_clean()) == []

    def test_i1_whale_exceeds_bar_turnover(self):
        violations = check_invariants(_clean(bar_volume=10, whale_buy=1_000_000_000))
        assert any(v['code'] == 'I-1' for v in violations)

    def test_i2_daily_volume_parity(self):
        violations = check_invariants(_clean(daily_price_volume=2000))
        assert any(v['code'] == 'I-2' for v in violations)

    def test_i2_uses_paired_bar_volume_not_today_bar(self):
        # N1: bar hom nay 1000, daily hom qua 1000 -> KHONG duoc bao violation.
        # bar hom nay 2000, daily hom qua 1000 — neu van dung bar_volume (bug cu)
        # se bao I-2; dung bar_volume_daily=1000 thi phai sach.
        assert check_invariants(_clean(bar_volume=2000, bar_volume_daily=1000,
                                       daily_price_volume=1000)) == []

    def test_i3_auction_aggressor_row(self):
        ts = datetime(2026, 11, 25, 7, 45, tzinfo=dt_timezone.utc)  # 14:45 ICT
        violations = check_invariants(_clean(auction_aggressor_rows=[ts]))
        assert any(v['code'] == 'I-3' for v in violations)

    def test_i4_skew_canary(self):
        violations = check_invariants(_clean(sell_ratios_5d=[0.95] * 5))
        assert any(v['code'] == 'I-4' for v in violations)

    def test_i5_unit_sanity(self):
        violations = check_invariants(_clean(matched_values=[(100_000, 2000, 100_000_000)]))
        assert any(v['code'] == 'I-5' for v in violations)

    def test_i6_no_zero_fill_before_coverage(self):
        violations = check_invariants(_clean(first_bucket_dates=[date(2025, 12, 31)]))
        assert any(v['code'] == 'I-6' for v in violations)

    def test_task_writes_degraded_and_alerts(self):
        from unittest.mock import patch

        from market_serving.tasks import reconcile_market_data_invariants

        with patch('market_serving.reconciliation.check_invariants') as mock_check, \
             patch('market_serving.reconciliation_tasks._build_payload') as mock_payload, \
             patch('market_serving.reconciliation_tasks._notify_soc') as mock_soc:
            mock_check.return_value = [{'code': 'I-1', 'detail': 'whale > bar'}]
            mock_payload.return_value = {'has_data': True}
            result = reconcile_market_data_invariants(symbol='VIC', session_date='2026-11-25')
        assert result['data_quality'] == 'degraded'
        assert result['violations'] == 1
        mock_soc.assert_called_once()

    def test_soc_alert_creates_audit_event(self):
        from market_serving.reconciliation_tasks import _notify_soc
        from ops_audit.models import AuditEvent

        _notify_soc('VIC', [{'code': 'I-1', 'detail': 'whale > bar'}])
        self.assertTrue(AuditEvent.objects.filter(
            resource_type='soc_alert', resource_id='VIC'
        ).exists())

    def test_empty_payload_is_not_verified(self):
        from market_serving.tasks import reconcile_market_data_invariants

        result = reconcile_market_data_invariants(symbol='NOPE', session_date='2026-11-25')
        assert result['data_quality'] != 'verified'
        assert any(v['code'] == 'I-0' for v in result['detail'])
