"""
Tests for StockManagementOHLCVBarsView — cursor-paginated OHLCV bars endpoint.
GET /api/stock-management/stocks/<symbol>/bars/
"""
from datetime import date, datetime, time, timedelta
from datetime import timezone as dt_timezone
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from identity_access.models import (
    CorePATCredential,
    CoreServiceAccount,
    CoreTenant,
    TenantMember,
)
from market_data.models import AdjFactor, DailyPrice, IntradayBar, StockProfile
from market_data.tests.envelope import unwrapped_json

User = get_user_model()

_URL = '/core/v1/stock-management/stocks/{symbol}/bars/'


def _make_intraday_bar(symbol, tf, dt, o=10.0, h=10.5, lo=9.9, c=10.2, vol=1000):
    return IntradayBar.objects.create(
        symbol=symbol,
        timeframe=tf,
        datetime=dt,
        open=o,
        high=h,
        low=lo,
        close=c,
        volume=vol,
    )


def _make_daily_row(symbol, d, o=10.0, h=10.5, lo=9.9, c=10.2, vol=1000):
    return DailyPrice.objects.create(
        symbol=symbol,
        date=d,
        open=o,
        high=h,
        low=lo,
        close=c,
        adj_close=c,
        volume=vol,
        source='core', price_source='core',
    )


class OHLCVBarsAuthTestCase(TestCase):
    def test_unauthenticated_returns_401(self):
        client = APIClient()
        resp = client.get(_URL.format(symbol='TCB'), {'timeframe': 'D'})
        self.assertEqual(resp.status_code, status.HTTP_401_UNAUTHORIZED)


class OHLCVBarsValidationTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username='ohlcv-bars-val',
            email='ohlcv-bars-val@test.local',
            password='pass123',
        )
        StockProfile.objects.create(
            symbol='TCB',
            company_name='Techcombank',
            exchange=StockProfile.ExchangeChoices.HOSE,
            industry='Banking',
            status=StockProfile.StatusChoices.ACTIVE,
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_invalid_timeframe_returns_400(self):
        resp = self.client.get(_URL.format(symbol='TCB'), {'timeframe': '3H'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()['code'], 'INVALID_TIMEFRAME')

    def test_30m_timeframe_not_valid_for_bars(self):
        resp = self.client.get(_URL.format(symbol='TCB'), {'timeframe': '30m'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()['code'], 'INVALID_TIMEFRAME')

    def test_invalid_limit_string_returns_400(self):
        resp = self.client.get(_URL.format(symbol='TCB'), {'timeframe': 'D', 'limit': 'abc'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()['code'], 'INVALID_LIMIT')

    def test_limit_exceeds_max_returns_400(self):
        resp = self.client.get(_URL.format(symbol='TCB'), {'timeframe': 'D', 'limit': '1001'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()['code'], 'LIMIT_EXCEEDED')

    def test_limit_zero_returns_400(self):
        resp = self.client.get(_URL.format(symbol='TCB'), {'timeframe': 'D', 'limit': '0'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()['code'], 'LIMIT_EXCEEDED')

    def test_mode_conflict_before_and_after_returns_400(self):
        ts = '1716163200000'
        resp = self.client.get(_URL.format(symbol='TCB'), {'timeframe': 'D', 'before': ts, 'after': ts})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()['code'], 'INVALID_QUERY')

    def test_mode_conflict_window_and_before_returns_400(self):
        ts = '1716163200000'
        resp = self.client.get(_URL.format(symbol='TCB'), {
            'timeframe': 'D', 'from': ts, 'to': ts, 'before': ts,
        })
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()['code'], 'INVALID_QUERY')

    def test_window_mode_missing_to_returns_400(self):
        resp = self.client.get(_URL.format(symbol='TCB'), {'timeframe': 'D', 'from': '1716163200000'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()['code'], 'INVALID_TIMESTAMP')

    def test_invalid_before_timestamp_returns_400(self):
        resp = self.client.get(_URL.format(symbol='TCB'), {'timeframe': 'D', 'before': 'not-a-ts'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()['code'], 'INVALID_TIMESTAMP')

    def test_invalid_after_timestamp_returns_400(self):
        resp = self.client.get(_URL.format(symbol='TCB'), {'timeframe': 'D', 'after': 'not-a-ts'})
        self.assertEqual(resp.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(resp.json()['code'], 'INVALID_TIMESTAMP')

    def test_unknown_symbol_returns_404(self):
        resp = self.client.get(_URL.format(symbol='ZZZUNK'), {'timeframe': 'D'})
        self.assertEqual(resp.status_code, status.HTTP_404_NOT_FOUND)


class OHLCVBarsDefaultModeTestCase(TestCase):
    """Default mode (no from/to/before/after) returns latest bars."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username='ohlcv-bars-def',
            email='ohlcv-bars-def@test.local',
            password='pass123',
        )
        StockProfile.objects.create(
            symbol='HPG',
            company_name='Hoa Phat Group',
            exchange=StockProfile.ExchangeChoices.HOSE,
            industry='Steel',
            status=StockProfile.StatusChoices.ACTIVE,
        )
        today = date.today()
        for i in range(5):
            _make_daily_row('HPG', today - timedelta(days=i), o=25.0 + i, c=25.5 + i)

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_default_returns_200_with_bar_shape(self):
        resp = self.client.get(_URL.format(symbol='HPG'), {'timeframe': 'D'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = unwrapped_json(resp)
        self.assertEqual(data['symbol'], 'HPG')
        self.assertEqual(data['timeframe'], 'D')
        self.assertIsInstance(data['bars'], list)
        self.assertIn('has_more_before', data)
        self.assertIn('has_more_after', data)
        self.assertIn('next_before', data)
        self.assertIn('next_after', data)
        self.assertIsNone(data['snapshot_id'])

    def test_bars_have_required_fields(self):
        resp = self.client.get(_URL.format(symbol='HPG'), {'timeframe': 'D'})
        bars = unwrapped_json(resp)['bars']
        self.assertTrue(len(bars) > 0)
        bar = bars[0]
        for field in ('timestamp', 'open', 'high', 'low', 'adj_close', 'volume'):
            self.assertIn(field, bar, f'Missing field: {field}')
        self.assertIsInstance(bar['timestamp'], int)

    def test_snapshot_id_echoed_back(self):
        resp = self.client.get(_URL.format(symbol='HPG'), {'timeframe': 'D', 'snapshot_id': 'snap-42'})
        self.assertEqual(unwrapped_json(resp)['snapshot_id'], 'snap-42')

    def test_bars_are_ascending_by_timestamp(self):
        resp = self.client.get(_URL.format(symbol='HPG'), {'timeframe': 'D'})
        bars = unwrapped_json(resp)['bars']
        if len(bars) >= 2:
            timestamps = [b['timestamp'] for b in bars]
            self.assertEqual(timestamps, sorted(timestamps))


class OHLCVBarsCursorBeforeTestCase(TestCase):
    """cursor_before mode."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username='ohlcv-bars-cb',
            email='ohlcv-bars-cb@test.local',
            password='pass123',
        )
        StockProfile.objects.create(
            symbol='VCB',
            company_name='Vietcombank',
            exchange=StockProfile.ExchangeChoices.HOSE,
            industry='Banking',
            status=StockProfile.StatusChoices.ACTIVE,
        )
        base = date(2024, 5, 1)
        for i in range(10):
            _make_daily_row('VCB', base + timedelta(days=i), c=85.0 + i)

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def _ts_for_date(self, d):
        dt = datetime.combine(d, time.min).replace(tzinfo=dt_timezone.utc)
        return int(dt.timestamp() * 1000)

    def test_cursor_before_returns_bars_before_timestamp(self):
        cutoff = self._ts_for_date(date(2024, 5, 6))  # May 6
        resp = self.client.get(_URL.format(symbol='VCB'), {
            'timeframe': 'D', 'before': str(cutoff), 'limit': '3',
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = unwrapped_json(resp)
        bars = data['bars']
        self.assertLessEqual(len(bars), 3)
        for bar in bars:
            self.assertLess(bar['timestamp'], cutoff)

    def test_limit_is_respected(self):
        cutoff = self._ts_for_date(date(2025, 1, 1))
        resp = self.client.get(_URL.format(symbol='VCB'), {
            'timeframe': 'D', 'before': str(cutoff), 'limit': '3',
        })
        self.assertLessEqual(len(unwrapped_json(resp)['bars']), 3)

    def test_has_more_before_true_when_more_data_exists(self):
        cutoff = self._ts_for_date(date(2025, 1, 1))
        resp = self.client.get(_URL.format(symbol='VCB'), {
            'timeframe': 'D', 'before': str(cutoff), 'limit': '3',
        })
        data = unwrapped_json(resp)
        # 10 rows exist, limit=3 → has_more_before should be True
        self.assertTrue(data['has_more_before'])

    def test_has_more_after_false_when_no_newer_data(self):
        # before=now → no bars after now
        cutoff = self._ts_for_date(date(2030, 1, 1))
        resp = self.client.get(_URL.format(symbol='VCB'), {
            'timeframe': 'D', 'before': str(cutoff), 'limit': '100',
        })
        self.assertFalse(unwrapped_json(resp)['has_more_after'])

    def test_iso8601_before_accepted(self):
        resp = self.client.get(_URL.format(symbol='VCB'), {
            'timeframe': 'D', 'before': '2025-01-01T00:00:00Z',
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)


class OHLCVBarsCursorAfterTestCase(TestCase):
    """cursor_after mode."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username='ohlcv-bars-ca',
            email='ohlcv-bars-ca@test.local',
            password='pass123',
        )
        StockProfile.objects.create(
            symbol='MBB',
            company_name='MB Bank',
            exchange=StockProfile.ExchangeChoices.HOSE,
            industry='Banking',
            status=StockProfile.StatusChoices.ACTIVE,
        )
        base = date(2024, 5, 1)
        for i in range(10):
            _make_daily_row('MBB', base + timedelta(days=i), c=25.0 + i)

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def _ts_for_date(self, d):
        dt = datetime.combine(d, time.min).replace(tzinfo=dt_timezone.utc)
        return int(dt.timestamp() * 1000)

    def test_cursor_after_returns_bars_after_timestamp(self):
        cutoff = self._ts_for_date(date(2024, 5, 3))
        resp = self.client.get(_URL.format(symbol='MBB'), {
            'timeframe': 'D', 'after': str(cutoff), 'limit': '3',
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        bars = unwrapped_json(resp)['bars']
        for bar in bars:
            self.assertGreater(bar['timestamp'], cutoff)

    def test_has_more_before_true_when_data_before_cutoff(self):
        cutoff = self._ts_for_date(date(2024, 5, 3))
        resp = self.client.get(_URL.format(symbol='MBB'), {
            'timeframe': 'D', 'after': str(cutoff), 'limit': '100',
        })
        # Data exists before May 3
        self.assertTrue(unwrapped_json(resp)['has_more_before'])


class OHLCVBarsWindowModeTestCase(TestCase):
    """window mode (from + to)."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username='ohlcv-bars-win',
            email='ohlcv-bars-win@test.local',
            password='pass123',
        )
        StockProfile.objects.create(
            symbol='FPT',
            company_name='FPT Corporation',
            exchange=StockProfile.ExchangeChoices.HOSE,
            industry='Technology',
            status=StockProfile.StatusChoices.ACTIVE,
        )
        base = date(2024, 1, 2)
        for i in range(20):
            _make_daily_row('FPT', base + timedelta(days=i), c=90.0 + i)

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def _ts_for_date(self, d):
        dt = datetime.combine(d, time.min).replace(tzinfo=dt_timezone.utc)
        return int(dt.timestamp() * 1000)

    def test_window_mode_returns_bars_in_range(self):
        from_ts = self._ts_for_date(date(2024, 1, 5))
        to_ts = self._ts_for_date(date(2024, 1, 10))
        resp = self.client.get(_URL.format(symbol='FPT'), {
            'timeframe': 'D', 'from': str(from_ts), 'to': str(to_ts),
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        bars = unwrapped_json(resp)['bars']
        for bar in bars:
            self.assertGreaterEqual(bar['timestamp'], from_ts)
            self.assertLessEqual(bar['timestamp'], to_ts)

    def test_window_returns_has_more_both_directions(self):
        from_ts = self._ts_for_date(date(2024, 1, 5))
        to_ts = self._ts_for_date(date(2024, 1, 10))
        resp = self.client.get(_URL.format(symbol='FPT'), {
            'timeframe': 'D', 'from': str(from_ts), 'to': str(to_ts),
        })
        data = unwrapped_json(resp)
        # data exists before Jan 5 and after Jan 10
        self.assertTrue(data['has_more_before'])
        self.assertTrue(data['has_more_after'])


class OHLCVBarsIntradayTestCase(TestCase):
    """Intraday timeframe (1H) bars."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username='ohlcv-bars-intra',
            email='ohlcv-bars-intra@test.local',
            password='pass123',
        )
        StockProfile.objects.create(
            symbol='ACB',
            company_name='Asia Commercial Bank',
            exchange=StockProfile.ExchangeChoices.HOSE,
            industry='Banking',
            status=StockProfile.StatusChoices.ACTIVE,
        )
        base_dt = datetime(2024, 5, 10, 9, 0, 0, tzinfo=dt_timezone.utc)
        for i in range(8):
            _make_intraday_bar('ACB', '1H', base_dt + timedelta(hours=i), c=24.0 + i * 0.1)

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_intraday_bars_returned_for_1h_timeframe(self):
        resp = self.client.get(_URL.format(symbol='ACB'), {'timeframe': '1H', 'limit': '5'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = unwrapped_json(resp)
        self.assertEqual(data['timeframe'], '1H')
        self.assertIsInstance(data['bars'], list)

    def test_bars_timestamp_is_unix_ms(self):
        resp = self.client.get(_URL.format(symbol='ACB'), {'timeframe': '1H'})
        bars = unwrapped_json(resp)['bars']
        if bars:
            ts = bars[0]['timestamp']
            self.assertIsInstance(ts, int)
            # Unix ms for any date after 2000-01-01 should be > 9e11
            self.assertGreater(ts, 9_000_000_000_00)


class OHLCVBarsWeeklyTestCase(TestCase):
    """Weekly (W) bars aggregated from DailyPrice."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username='ohlcv-bars-w',
            email='ohlcv-bars-w@test.local',
            password='pass123',
        )
        StockProfile.objects.create(
            symbol='VNM',
            company_name='Vinamilk',
            exchange=StockProfile.ExchangeChoices.HOSE,
            industry='Consumer',
            status=StockProfile.StatusChoices.ACTIVE,
        )
        # 4 weeks worth of data (28 days from Mon 2024-01-01)
        base = date(2024, 1, 1)
        for i in range(28):
            _make_daily_row('VNM', base + timedelta(days=i), c=70.0 + i * 0.1)

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_weekly_bars_aggregated(self):
        resp = self.client.get(_URL.format(symbol='VNM'), {
            'timeframe': 'W', 'before': '1800000000000',
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        bars = unwrapped_json(resp)['bars']
        # 28 daily rows → ~4 weekly bars
        self.assertGreater(len(bars), 0)
        # Each weekly bar covers a full week's OHLCV
        bar = bars[0]
        for field in ('timestamp', 'open', 'high', 'low', 'adj_close', 'volume'):
            self.assertIn(field, bar)


class OHLCVBarsCorporateActionsTestCase(TestCase):
    """Task 6 — adj_close/adjusted chỉ phơi bày khi feature flag bật."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username='ohlcv-bars-corp',
            email='ohlcv-bars-corp@test.local',
            password='pass123',
        )
        StockProfile.objects.create(
            symbol='VNM',
            company_name='Vinamilk',
            exchange=StockProfile.ExchangeChoices.HOSE,
            status=StockProfile.StatusChoices.ACTIVE,
        )
        # Ngày cố định — không phụ thuộc đồng hồ container (staging có thể lệch ngày).
        today = date(2024, 1, 2)
        cls.price = DailyPrice.objects.create(
            symbol='VNM', date=today, open=Decimal('100000'), high=Decimal('100000'),
            low=Decimal('100000'), close=Decimal('100000'), volume=1000,
            adj_close=Decimal('97550'), is_adjusted=True,
            price_source='cafef', adj_factor=Decimal('0.9755'),
        )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    @patch.dict('os.environ', {'CORPORATE_ACTIONS_ENABLED': 'true'})
    def test_adj_close_exposed(self):
        resp = self.client.get(_URL.format(symbol='VNM'), {'timeframe': 'D'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = unwrapped_json(resp)
        self.assertTrue(data['adjusted'])
        self.assertIsNotNone(data['bars'])
        adjusted_bars = [bar for bar in data['bars'] if bar.get('adj_close') is not None]
        self.assertTrue(adjusted_bars)
        self.assertEqual(adjusted_bars[0]['adj_close'], 97550.0)
        self.assertEqual(adjusted_bars[0]['adj_close'], 97550.0)  # adj_close là giá hệ thống

    @patch.dict('os.environ', {'CORPORATE_ACTIONS_ENABLED': 'true'})
    def test_unparsed_keeps_false(self):
        AdjFactor.objects.create(
            symbol='VNM', ex_date=date.today(), prev_close=Decimal('100000'),
            cash_factor=Decimal('1'), stock_factor=Decimal('1'), factor_total=Decimal('1'),
            status=AdjFactor.Status.PARTIAL,
        )
        resp = self.client.get(_URL.format(symbol='VNM'), {'timeframe': 'D'})
        data = unwrapped_json(resp)
        self.assertFalse(data['adjusted'])
        self.assertIn('chưa', data['note'].lower())
        self.assertIn(date.today().isoformat(), data['note'])


class OHLCVBarsWeeklyAdjustedTestCase(TestCase):
    """F-NEW-3 — weekly bars cũng phải kèm adj_close khi flag bật."""

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username='ohlcv-bars-w-adj',
            email='ohlcv-bars-w-adj@test.local',
            password='pass123',
        )
        StockProfile.objects.create(
            symbol='HPG',
            company_name='Hoa Phat Group',
            exchange=StockProfile.ExchangeChoices.HOSE,
            status=StockProfile.StatusChoices.ACTIVE,
        )
        base = date(2024, 1, 1)
        for i in range(7):
            DailyPrice.objects.create(
                symbol='HPG', date=base + timedelta(days=i),
                open=Decimal('70.00'), high=Decimal('71.00'),
                low=Decimal('69.00'), close=Decimal(str(70 + i)),
                adj_close=Decimal(str(60 + i)), volume=1000,
                price_source='cafef', adj_factor=Decimal('0.9'),
            )

    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    @patch.dict('os.environ', {'CORPORATE_ACTIONS_ENABLED': 'true'})
    def test_weekly_bar_exposes_adj_close(self):
        resp = self.client.get(_URL.format(symbol='HPG'), {
            'timeframe': 'W', 'from': '1704067200000', 'to': '1706486400000',
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        bars = unwrapped_json(resp)['bars']
        self.assertEqual(len(bars), 1)
        self.assertEqual(bars[0]['adj_close'], 66.0)
        self.assertEqual(bars[0]['adj_close'], 66.0)  # giá hệ thống = adj_close phiên cuối

    @patch.dict('os.environ', {'CORPORATE_ACTIONS_ENABLED': 'false'})
    def test_weekly_bar_exposes_adj_when_rows_have_adjustment(self):
        # F1: metadata bây giờ đi theo DỮ LIỆU (adj_close/adj_factor), không
        # còn bị flag CORPORATE_ACTIONS_ENABLED che. Flag vẫn giữ nguyên giá trị,
        # chỉ không còn là cổng phát metadata.
        resp = self.client.get(_URL.format(symbol='HPG'), {
            'timeframe': 'W', 'from': '1704067200000', 'to': '1706486400000',
        })
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        bars = unwrapped_json(resp)['bars']
        self.assertEqual(len(bars), 1)
        self.assertIn('adj_close', bars[0])


class OHLCVBarsPATTestCase(TestCase):
    """S5 — machine PAT + tenant binding + scope cho endpoint /bars/."""

    @classmethod
    def setUpTestData(cls):
        cls.owner_a = User.objects.create_user(
            username='s5-bars-owner-a',
            email='s5-bars-owner-a@test.local',
            password='pass123',
        )
        cls.tenant_a = CoreTenant.objects.create(
            public_id='s5-bars-tenant-a',
            tenant_code='s5barsa',
            display_name='S5 Bars Tenant A',
            owner_user=cls.owner_a,
            status=CoreTenant.StatusChoices.ACTIVE,
            plan=CoreTenant.PlanChoices.PRO,
        )
        TenantMember.objects.create(
            tenant=cls.tenant_a, user=cls.owner_a,
            role=TenantMember.RoleChoices.OWNER,
        )

        cls.owner_b = User.objects.create_user(
            username='s5-bars-owner-b',
            email='s5-bars-owner-b@test.local',
            password='pass123',
        )
        cls.tenant_b = CoreTenant.objects.create(
            public_id='s5-bars-tenant-b',
            tenant_code='s5barsb',
            display_name='S5 Bars Tenant B',
            owner_user=cls.owner_b,
            status=CoreTenant.StatusChoices.ACTIVE,
            plan=CoreTenant.PlanChoices.PRO,
        )
        TenantMember.objects.create(
            tenant=cls.tenant_b, user=cls.owner_b,
            role=TenantMember.RoleChoices.OWNER,
        )

        cls.sa_a = CoreServiceAccount.objects.create(
            tenant=cls.tenant_a,
            name='S5_BARS_SA_A',
            status=CoreServiceAccount.StatusChoices.ACTIVE,
            scopes=['market:read'],
        )
        _, cls.pat_scoped = CorePATCredential.issue_for_service_account(
            service_account=cls.sa_a,
            scopes=['market:read'],
            label='s5-bars:scoped',
            audit_reason='test',
            is_human_session=False,
        )
        _, cls.pat_no_scope = CorePATCredential.issue_for_service_account(
            service_account=cls.sa_a,
            scopes=[],
            label='s5-bars:noscope',
            audit_reason='test',
            is_human_session=False,
        )

        StockProfile.objects.create(
            symbol='TCB',
            company_name='Techcombank',
            exchange=StockProfile.ExchangeChoices.HOSE,
            industry='Banking',
            status=StockProfile.StatusChoices.ACTIVE,
        )
        # Bar có basis điều chỉnh thật — test dương tính chứng minh
        # price_basis không phải default 'raw' mù (L-V04).
        DailyPrice.objects.create(
            symbol='TCB',
            date=date(2024, 1, 2),
            open=Decimal('10.0'), high=Decimal('10.5'),
            low=Decimal('9.9'), close=Decimal('10.2'),
            adj_close=Decimal('9.8'), adj_factor=Decimal('0.98'),
            volume=1000,
            source='core', price_source='cafef',
        )

    def _pat_client(self, token, tenant_public_id):
        client = APIClient()
        client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {token}',
            HTTP_X_TENANT_ID=str(tenant_public_id),
        )
        return client

    def test_pat_wrong_tenant_returns_403(self):
        resp = self._pat_client(
            self.pat_scoped, self.tenant_b.public_id
        ).get(_URL.format(symbol='TCB'), {'timeframe': 'D'})
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(resp.json().get('error'), 'pat_tenant_mismatch')

    def test_pat_missing_market_read_scope_returns_403(self):
        resp = self._pat_client(
            self.pat_no_scope, self.tenant_a.public_id
        ).get(_URL.format(symbol='TCB'), {'timeframe': 'D'})
        self.assertEqual(resp.status_code, status.HTTP_403_FORBIDDEN)
        self.assertIn('market:read', str(resp.json()))

    def test_pat_with_market_read_scope_returns_200_with_real_price_basis(self):
        resp = self._pat_client(
            self.pat_scoped, self.tenant_a.public_id
        ).get(_URL.format(symbol='TCB'), {'timeframe': 'D'})
        self.assertEqual(resp.status_code, status.HTTP_200_OK)
        data = unwrapped_json(resp)
        self.assertTrue(data['bars'])
        self.assertTrue(data['adjusted'])
        self.assertEqual(data['price_basis'], 'adjusted')
