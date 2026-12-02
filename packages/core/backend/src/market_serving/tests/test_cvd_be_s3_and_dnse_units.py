"""Fail-before tests for BE-S3 + DNSE boardId unit scaling + source precedence + EOD beat."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone as dt_timezone
from decimal import Decimal
from unittest.mock import MagicMock, patch

import pytz
from celery.schedules import crontab
from django.conf import settings
from django.contrib.auth.models import User
from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework.test import APIClient

_VN = pytz.timezone('Asia/Ho_Chi_Minh')


def _ict(day: date, hour: int, minute: int, second: int = 0) -> datetime:
    return _VN.localize(datetime.combine(day, time(hour, minute, second))).astimezone(dt_timezone.utc)


class DnseBoardIdUnitScalingTests(TestCase):
    def test_board_id_scaling_and_sr04_and_cw_control(self):
        from market_data.models import DailyPrice
        from market_data.vnbroker_adapter import fetch_intraday_tape_history

        day = date(2026, 12, 1)
        DailyPrice.objects.create(
            symbol='VIC', date=day, open=230000, high=235000, low=229000, close=231000, volume=1300000,
        )
        DailyPrice.objects.create(
            symbol='CHPG2601', date=day, open=500, high=520, low=490, close=510, volume=100000,
        )
        t_cont = int(_ict(day, 10, 0, 0).timestamp())
        t_pt = int(_ict(day, 10, 5, 0).timestamp())
        raw_page = [
            {'tradingTime': t_cont, 'matchPrice': 230.5, 'matchQtty': 50, 'side': 'SIDE_BUY', 'boardId': 'G1'},
            {'tradingTime': t_cont + 1, 'matchPrice': 231.1, 'matchQtty': 17, 'side': 'SIDE_SELL', 'boardId': 'G4'},
            {'tradingTime': t_pt, 'matchPrice': 230.0, 'matchQtty': 200, 'side': 'SIDE_SELL', 'boardId': 'T1'},
            {'tradingTime': t_pt + 1, 'matchPrice': 229.0, 'matchQtty': 100, 'side': 'SIDE_BUY', 'boardId': 'T3'},
        ]

        class _FakeMarket:
            def get_trades(self, symbol, **_kwargs):
                if symbol == 'CHPG2601':
                    return 200, [{'tradingTime': t_cont, 'matchPrice': 510.0, 'matchQtty': 10, 'side': 'SIDE_BUY', 'boardId': 'G1'}]
                return 200, {'trades': raw_page, 'nextPageToken': None}

        class _FakeQuote:
            def __init__(self, symbol, **_kwargs):
                self.symbol = symbol
                self._market = _FakeMarket()

        with patch('vnbroker.explorer.dnse.quote.DNSEQuote', _FakeQuote):
            ticks = fetch_intraday_tape_history('VIC', '2026-12-01', source='dnse_system')
            cw_ticks = fetch_intraday_tape_history('CHPG2601', '2026-12-01', source='dnse_system')

        self.assertEqual(len(ticks), 4)
        self.assertEqual(ticks[0]['volume'], 500)
        self.assertEqual(ticks[0]['price'], 230500.0)
        self.assertEqual(ticks[0]['side'], 'buy')
        self.assertEqual(ticks[1]['volume'], 17)
        self.assertEqual(ticks[1]['match_type'], 'ODD_LOT')
        self.assertEqual(ticks[2]['volume'], 2000)
        self.assertEqual(ticks[2]['match_type'], 'PUT_THROUGH')
        self.assertEqual(ticks[2]['side'], 'unknown')
        self.assertEqual(ticks[3]['match_type'], 'PUT_THROUGH')
        self.assertEqual(ticks[3]['side'], 'unknown')
        self.assertEqual(cw_ticks[0]['price'], 510.0)
        self.assertEqual(cw_ticks[0]['volume'], 100)


class SourcePrecedenceAndCoverageTests(TestCase):
    def setUp(self):
        self.day = date(2026, 12, 1)

    def test_load_ticks_and_synthesize_prefer_dnse_over_vnbroker(self):
        from data_ingest.tasks import _synthesize_bars_from_db_ticks
        from market_data.models import IntradayBar, IntradayTick
        from market_serving.session_facts_engine import _load_intraday_tick_values

        ts = _ict(self.day, 10, 15, 0)
        IntradayTick.objects.bulk_create([
            IntradayTick(symbol='VIC', timestamp=ts, price=Decimal('230000'), volume=100,
                         side='BUY', match_type='NormalMatch', source='vnbroker_intraday', dedup_key='vn-1'),
            IntradayTick(symbol='VIC', timestamp=ts + timedelta(seconds=1), price=Decimal('231000'), volume=500,
                         side='BUY', match_type='NormalMatch', source='dnse_system', dedup_key='dnse-1'),
        ])
        loaded = _load_intraday_tick_values('VIC', self.day)
        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0]['volume'], 500)
        res = _synthesize_bars_from_db_ticks('VIC', '2026-12-01')
        self.assertEqual(res['ticks_read'], 1)
        bar = IntradayBar.objects.get(symbol='VIC', timeframe='1H')
        self.assertEqual(bar.volume, 500)

    def test_coverage_excludes_put_through_and_odd_lot(self):
        from market_serving.session_facts_engine import _aggregate_market_from_rows, classify_cvd_source

        ts = _ict(self.day, 10, 0, 0)
        atc = _ict(self.day, 14, 45, 0)
        rows = [
            {'timestamp': ts, 'price': Decimal('230000'), 'volume': 700, 'side': 'BUY', 'match_type': 'NormalMatch'},
            {'timestamp': atc, 'price': Decimal('231000'), 'volume': 300, 'side': 'UNKNOWN', 'match_type': 'ATC'},
            {'timestamp': ts, 'price': Decimal('230000'), 'volume': 200, 'side': 'SELL', 'match_type': 'PUT_THROUGH'},
            {'timestamp': ts, 'price': Decimal('230000'), 'volume': 50, 'side': 'BUY', 'match_type': 'ODD_LOT'},
        ]
        agg = _aggregate_market_from_rows(rows, 15, daily_volume=1000)
        self.assertEqual(agg['coverage_ratio'], 1.0)
        self.assertEqual(agg['cvd_source'], 'full_tick')
        self.assertFalse(agg['over_coverage_detected'])
        self.assertEqual(agg['auction_value'], 300 * 231000 + 200 * 230000)
        self.assertEqual(agg['market_sell_value'], 0)
        self.assertEqual(classify_cvd_source(1500, 1000), 'partial_tick')


class BackfillAtomicPurgeTests(TestCase):
    @patch('identity_access.models.get_system_provider_credentials', return_value=('k', 's'))
    @patch('identity_access.models.get_system_broker_secrets', return_value=None)
    @patch('market_data.vnbroker_adapter.fetch_intraday_tape_history')
    def test_backfill_purges_vnbroker_and_replaces_on_force_and_preserves_on_empty(self, mock_fetch, _sec, _cred):
        import data_ingest.tasks as tasks_module
        from market_data.models import IntradayTick

        day = date(2026, 12, 1)
        ts0 = _ict(day, 10, 0, 0)
        IntradayTick.objects.bulk_create([
            IntradayTick(symbol='VIC', timestamp=ts0, price=Decimal('230000'), volume=100,
                         side='BUY', match_type='NormalMatch', source='vnbroker_intraday', dedup_key='old-vn'),
            IntradayTick(symbol='VIC', timestamp=ts0 + timedelta(seconds=1), price=Decimal('230.5'), volume=5,
                         side='BUY', match_type='NormalMatch', source='dnse_system', dedup_key='old-dnse'),
        ])

        mock_fetch.return_value = []
        res_empty = tasks_module.backfill_intraday_tick_system.run(symbol='VIC', trade_date='2026-12-01', force=True)
        self.assertEqual(res_empty['status'], 'empty')
        self.assertEqual(IntradayTick.objects.filter(symbol='VIC').count(), 2)

        mock_fetch.return_value = [
            {'timestamp': ts0 + timedelta(seconds=2), 'price': 230500.0, 'volume': 500,
             'side': 'buy', 'match_type': 'NormalMatch', 'source': 'dnse_system'},
        ]
        with patch('celery.chain') as mock_chain:
            mock_chain.return_value = MagicMock()
            res_ok = tasks_module.backfill_intraday_tick_system.run(symbol='VIC', trade_date='2026-12-01', force=True)
        self.assertEqual(res_ok['status'], 'ok')
        ticks = list(IntradayTick.objects.filter(symbol='VIC').values('source', 'volume'))
        self.assertEqual(ticks, [{'source': 'dnse_system', 'volume': 500}])


class BeS3HistoryAndWhalePriceTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username='cvd_be_s3', password='pass')
        self.client.force_authenticate(self.user)
        self.today = timezone.localdate()
        self.d_whale = self.today - timedelta(days=5)
        self.d_tick = self.today - timedelta(days=1)

    def test_market_history_coverage_from_first_tick_and_item_fields(self):
        from market_data.models import DailyPrice
        from market_serving.models import SessionFacts, SessionFactsBucket

        for d in (self.d_whale, self.today - timedelta(days=3), self.d_tick):
            DailyPrice.objects.create(symbol='VIC', date=d, open=230000, high=235000, low=228000, close=232000, volume=100000)

        tz = timezone.get_current_timezone()
        f1 = SessionFacts.objects.create(
            symbol='VIC', session_date=self.d_whale, cvd_normalized=50, buy_strength=50,
            institutional_strength=50, whale_net_flow=100, dark_flow_score=0,
            total_buy_volume=100, total_sell_volume=0, source='computed', stale=False,
        )
        SessionFactsBucket.objects.create(
            session_facts=f1, symbol='VIC', session_date=self.d_whale, window='1D', bucket_minutes=1440,
            bucket_ts=timezone.make_aware(datetime.combine(self.d_whale, time(0, 0)), tz),
            cumulative_cvd=100, buy_strength=50, institutional_strength=50,
            buy_volume=100, sell_volume=0, market_buy_value=0, market_sell_value=0,
            cvd_source='whale_fallback_only', coverage_ratio=0.0, over_coverage_detected=False,
        )
        f2 = SessionFacts.objects.create(
            symbol='VIC', session_date=self.d_tick, cvd_normalized=60, buy_strength=65,
            institutional_strength=60, whale_net_flow=500, dark_flow_score=10,
            total_buy_volume=1000, total_sell_volume=500, source='computed', stale=False,
        )
        SessionFactsBucket.objects.create(
            session_facts=f2, symbol='VIC', session_date=self.d_tick, window='1D', bucket_minutes=1440,
            bucket_ts=timezone.make_aware(datetime.combine(self.d_tick, time(0, 0)), tz),
            cumulative_cvd=500, buy_strength=65, institutional_strength=60,
            buy_volume=500, sell_volume=0, market_buy_value=10_000_000_000, market_sell_value=2_000_000_000,
            cvd_source='full_tick', coverage_ratio=0.95, over_coverage_detected=False,
        )
        res = self.client.get('/core/v1/session-facts/VIC/cvd/?window=1D&period=1M&metric=market&anchor=none')
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data['coverage_from'], self.d_tick.isoformat())
        self.assertEqual(len(data['cvd_series']), 1)
        self.assertEqual(data['cvd_series'][0]['coverage_ratio'], 0.95)
        self.assertEqual(data['cvd_series'][0]['over_coverage_detected'], False)

    def test_1d_seed_uses_real_whale_volume_and_non_flat_buy_strength(self):
        from market_serving.models import SessionFacts, SessionFactsBucket
        from market_serving.session_facts_engine import _compute_session_facts_from_rows

        tz = timezone.get_current_timezone()
        d1 = self.today - timedelta(days=2)
        f = SessionFacts.objects.create(
            symbol='VIC', session_date=d1, cvd_normalized=50, buy_strength=50,
            institutional_strength=50, whale_net_flow=10_000_000_000, dark_flow_score=50,
            total_buy_volume=10_000_000_000, total_sell_volume=0, source='computed', stale=False,
        )
        SessionFactsBucket.objects.create(
            session_facts=f, symbol='VIC', session_date=d1, window='1D', bucket_minutes=1440,
            bucket_ts=timezone.make_aware(datetime.combine(d1, time(0, 0)), tz),
            cumulative_cvd=10_000_000_000, buy_strength=55, institutional_strength=55,
            buy_volume=10_000_000_000, sell_volume=0,
            whale_buy_value=10_000_000_000, whale_sell_value=0,
        )
        rows = [{'executed_at': _ict(self.today, 10, 0, 0), 'side': 'BUY', 'matched_value': 2_000_000_000}]
        facts = _compute_session_facts_from_rows(rows, bucket_minutes=1440, include_series=True, symbol='VIC', session_date=self.today)
        self.assertIsNotNone(facts)
        self.assertNotEqual(facts['institutional_strength'], 50.0)
        self.assertNotEqual(facts['buy_strength'], 50.0)

    def test_whale_feed_live_price_fallback_when_daily_price_missing(self):
        from market_data.models import IntradayTick
        from market_serving.native_views import build_whale_buckets
        from signal_intelligence.models import UnifiedAlert, WhaleAlertCanonical

        ts = _ict(self.today, 10, 15, 0)
        alert = UnifiedAlert.objects.create(
            alert_type=UnifiedAlert.AlertTypeChoices.WHALE,
            symbol='VIC', title='Whale buy VIC', session_date=self.today,
            triggered_at=ts, source_ref='whale_tick:test-live-fb-1',
        )
        WhaleAlertCanonical.objects.create(
            alert=alert, symbol='VIC', session_date=self.today, side='buy',
            price=Decimal('250000'), volume=4000, matched_value=1_000_000_000,
            executed_at=ts,
        )
        IntradayTick.objects.create(
            symbol='VIC', timestamp=ts, price=Decimal('250000'), volume=4000,
            side='BUY', match_type='NormalMatch', source='dnse_system', dedup_key='tick-fb-1',
        )
        buckets = build_whale_buckets('VIC', '1D')
        self.assertTrue(buckets)
        self.assertEqual(buckets[-1]['price'], 250000.0)


class EodFullTapeBeatTests(SimpleTestCase):
    def test_reconcile_eod_full_tape_1520_scheduled(self):
        entry = settings.CELERY_BEAT_SCHEDULE.get('reconcile-eod-full-tape-1520')
        self.assertIsNotNone(entry)
        sched = entry['schedule']
        self.assertIsInstance(sched, crontab)
        self.assertEqual(sched._orig_hour, 15)
        self.assertEqual(sched._orig_minute, 20)
        self.assertEqual(sched._orig_day_of_week, '1-5')
        self.assertEqual(entry['task'], 'data_ingest.tasks.reconcile_eod_full_tape_daily')


