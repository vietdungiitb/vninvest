from datetime import timedelta
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from market_data.models import VnbrokerProviderHealth
from market_data.vnbroker_provider_health import is_circuit_open, record_provider_failure


class VnbrokerProviderHealthCircuitRefreshTests(TestCase):
    @patch('market_data.vnbroker_provider_health.get_soc_vnbroker_config')
    def test_circuit_opened_at_refreshes_on_half_open_failure(self, get_config_mock):
        get_config_mock.return_value = {
            'circuit_breaker_threshold': 1,
            'circuit_breaker_cooldown_seconds': 300,
        }
        now = timezone.now()
        row = VnbrokerProviderHealth.objects.create(
            provider='vci',
            label='VCI',
            status=VnbrokerProviderHealth.StatusChoices.DEGRADED,
            circuit_state=VnbrokerProviderHealth.CircuitStateChoices.OPEN,
            circuit_opened_at=now - timedelta(seconds=301),
            consecutive_failures=0,
            total_requests=10,
            failed_requests=10,
        )

        self.assertFalse(is_circuit_open('VCI'))
        row.refresh_from_db()
        self.assertEqual(row.circuit_state, VnbrokerProviderHealth.CircuitStateChoices.HALF_OPEN)

        before_failure = timezone.now()
        record_provider_failure('VCI', 'rate limited', rate_limited=True)
        after_failure = timezone.now()

        row.refresh_from_db()
        self.assertEqual(row.circuit_state, VnbrokerProviderHealth.CircuitStateChoices.OPEN)
        self.assertIsNotNone(row.circuit_opened_at)
        self.assertGreaterEqual(row.circuit_opened_at, before_failure - timedelta(seconds=2))
        self.assertLessEqual(row.circuit_opened_at, after_failure + timedelta(seconds=2))
        self.assertTrue(row.circuit_opened_at > (now - timedelta(seconds=10)))
        self.assertTrue(is_circuit_open('VCI'))
        self.assertEqual(row.rate_limited_requests, 1)
