"""BE-S1 AC-3: backfill_intraday_tick_system must unlock partial_tick days (not skip already_exists)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from django.test import TestCase

from market_data.models import IntradayTick


class BackfillPartialTickUnlockTests(TestCase):
    def _seed_partial_ticks(self, symbol='VIC', trade_date='2026-05-10', n=50):
        base = datetime(2026, 5, 10, 2, 0, 0, tzinfo=timezone.utc)
        IntradayTick.objects.bulk_create([
            IntradayTick(
                symbol=symbol,
                timestamp=base + timedelta(seconds=i),
                price=237000.0,
                volume=100,
                side='BUY',
                match_type='NormalMatch',
                source='dnse_system',
                dedup_key=f'partial-{i}',
            )
            for i in range(n)
        ])

    @patch('market_data.vnbroker_adapter.fetch_intraday_tape_history')
    @patch('identity_access.models.get_system_provider_credentials', return_value=('k', 's'))
    @patch('identity_access.models.get_system_broker_secrets', return_value=None)
    def test_partial_tick_day_is_not_skipped(self, _sec, _cred, mock_fetch):
        import data_ingest.tasks as tasks_module

        self._seed_partial_ticks()
        mock_fetch.return_value = [
            {
                'timestamp': datetime(2026, 5, 10, 2, 5, 0, tzinfo=timezone.utc),
                'price': 237000.0, 'volume': 200, 'side': 'buy',
                'match_type': 'NormalMatch', 'source': 'dnse_system',
                'dedup_key': 'full-1',
            },
            {
                'timestamp': datetime(2026, 5, 10, 2, 6, 0, tzinfo=timezone.utc),
                'price': 237000.0, 'volume': 200, 'side': 'sell',
                'match_type': 'NormalMatch', 'source': 'dnse_system',
                'dedup_key': 'full-2',
            },
        ]
        result = tasks_module.backfill_intraday_tick_system.run(symbol='VIC', trade_date='2026-05-10')
        self.assertNotEqual(result.get('reason'), 'already_exists')
        self.assertIn(result.get('status'), ('ok', 'empty'))

        # I-6: second run should not duplicate
        result2 = tasks_module.backfill_intraday_tick_system.run(symbol='VIC', trade_date='2026-05-10', force=True)
        self.assertIn(result2.get('status'), ('ok', 'empty', 'skipped'))
        count = IntradayTick.objects.filter(symbol='VIC').count()
        self.assertLessEqual(count, 52)
