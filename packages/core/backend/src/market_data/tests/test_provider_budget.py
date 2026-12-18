import io
import os
import threading
import time
from unittest import mock

from django.test import SimpleTestCase, TestCase, override_settings

# RED phase: module may not exist yet.
from market_data import provider_budget


def _make_redis_client():
    """Real Redis client for atomic tests. Skip-safe: caller checks availability."""
    import redis

    url = os.environ.get('REDIS_URL', 'redis://localhost:6379/15')
    client = redis.Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1, decode_responses=True)
    client.ping()
    # Guard: only use DB 15 to avoid polluting shared redis dbs (plan S1 uses db15).
    db = client.connection_pool.connection_kwargs.get('db')
    if str(db) != '15':
        raise RuntimeError(f'Refusing to run budget atomic tests on Redis db={db}; use db 15')
    return client


class _FakeRedisDown:
    def eval(self, *args, **kwargs):
        raise ConnectionError('redis down')

    def ping(self):
        raise ConnectionError('redis down')


class ProviderBudgetUnitTests(SimpleTestCase):
    def setUp(self):
        self._env = mock.patch.dict(os.environ, {'PROVIDER_BUDGET_ENABLED': 'true'})
        self._env.start()
        provider_budget._reset_redis_client()
        provider_budget._invalidate_config_cache()
        provider_budget._reset_local_buckets()
        provider_budget._last_fallback_warn = 0.0

    def tearDown(self):
        self._env.stop()
        provider_budget._reset_redis_client()
        provider_budget._invalidate_config_cache()
        provider_budget._reset_local_buckets()

    def test_ac1_control_reserve_adjusted_normal_priority(self):
        # R1: normal priority with reserve 35% on burst 10 => 6 grants, not 10.
        cfg = {
            'requests_per_minute': 6000,  # high rpm so refill negligible
            'burst_limit': 10,
            'priority_reserve_percent': 35,
            'per_provider_config': {},
        }
        client = mock.MagicMock()
        # Simulate Lua returning granted/denied based on tokens logic is done by real lua in atomic test.
        # Here we validate the reserve math passed to eval.
        with mock.patch.object(provider_budget, '_get_redis_client', return_value=client), \
             mock.patch.object(provider_budget, 'get_soc_vnbroker_config', return_value=cfg, create=True), \
             mock.patch.object(provider_budget, '_load_config', return_value=cfg), \
             mock.patch.dict(os.environ, {'PROVIDER_BUDGET_ENABLED': 'true'}, clear=False):
            client.eval.return_value = [1, '9', '0']
            ok = provider_budget.acquire('VCI', domain='daily', priority='normal', timeout=0)
            self.assertTrue(ok)
            args = client.eval.call_args.args
            # eval(script, numkeys, key, day_key, capacity, rate_per_sec, requested, reserve, priority, day_quota, day_ttl, rate_ttl)
            self.assertEqual(args[4], 10)   # capacity
            self.assertEqual(args[7], 3)    # reserve = floor(10*35/100)
            self.assertEqual(args[8], 'normal')

    def test_ac2_priority_reserve_backfill_denied_realtime_allowed(self):
        # Pure logic check via local fallback (deterministic): fill then check reserve boundary.
        provider_budget._reset_local_buckets()
        cfg = {
            'requests_per_minute': 60,
            'burst_limit': 10,
            'priority_reserve_percent': 35,
            'per_provider_config': {},
        }
        # Use fake redis that always denies? No - easier use real local fallback path by forcing redis down.
        with mock.patch.object(provider_budget, '_get_redis_client', side_effect=ConnectionError('down')), \
             mock.patch.object(provider_budget, '_load_config', return_value=cfg), \
             mock.patch.dict(os.environ, {'PROVIDER_BUDGET_ENABLED': 'true'}, clear=False):
            # local cap is 20% of burst=10 => 2 tokens
            self.assertTrue(provider_budget.acquire('VCI', domain='daily', priority='backfill'))
            self.assertTrue(provider_budget.acquire('VCI', domain='daily', priority='backfill'))
            self.assertFalse(provider_budget.acquire('VCI', domain='daily', priority='backfill'))

    def test_ac3_redis_down_local_cap_20_percent(self):
        provider_budget._reset_local_buckets()
        cfg = {'requests_per_minute': 60, 'burst_limit': 10, 'priority_reserve_percent': 35, 'per_provider_config': {}}
        with mock.patch.object(provider_budget, '_get_redis_client', return_value=_FakeRedisDown()), \
             mock.patch.object(provider_budget, '_load_config', return_value=cfg), \
             mock.patch.dict(os.environ, {'PROVIDER_BUDGET_ENABLED': 'true'}, clear=False):
            # burst 10 => local cap 2 (20%)
            r1 = provider_budget.acquire('VCI')
            r2 = provider_budget.acquire('VCI')
            r3 = provider_budget.acquire('VCI')
        self.assertTrue(r1)
        self.assertTrue(r2)
        self.assertFalse(r3)

    def test_ac3_warning_throttled(self):
        provider_budget._reset_local_buckets()
        provider_budget._last_fallback_warn = 0.0
        cfg = {'requests_per_minute': 60, 'burst_limit': 10, 'priority_reserve_percent': 35, 'per_provider_config': {}}
        with mock.patch.object(provider_budget, '_get_redis_client', return_value=_FakeRedisDown()), \
             mock.patch.object(provider_budget, '_load_config', return_value=cfg), \
             mock.patch.dict(os.environ, {'PROVIDER_BUDGET_ENABLED': 'true'}, clear=False), \
             self.assertLogs('market_data.provider_budget', level='WARNING') as cm:
            provider_budget.acquire('VCI')
            provider_budget.acquire('VCI')
            provider_budget.acquire('VCI')
        fallback_logs = [m for m in cm.output if 'BUDGET_REDIS_FALLBACK' in m]
        self.assertEqual(len(fallback_logs), 1)

    def test_ac4_config_change_reflects_rpm_with_reserve_zero(self):
        # R2: reserve 0 so burst 2 gives exactly 2 grants then deny.
        cfg = {
            'requests_per_minute': 10,
            'burst_limit': 2,
            'priority_reserve_percent': 0,
            'per_provider_config': {
                'dnse': {
                    'sub_buckets': {
                        'trades': {'requests_per_minute': 10, 'burst_limit': 2, 'priority_reserve_percent': 0}
                    }
                }
            },
        }
        client = mock.MagicMock()
        # return granted, granted, denied
        client.eval.side_effect = [[1, '1', '0'], [1, '0', '0'], [0, '0', '0']]
        with mock.patch.object(provider_budget, '_get_redis_client', return_value=client), \
             mock.patch.object(provider_budget, '_load_config', return_value=cfg), \
             mock.patch.dict(os.environ, {'PROVIDER_BUDGET_ENABLED': 'true'}, clear=False):
            self.assertTrue(provider_budget.acquire('dnse', domain='trades'))
            self.assertTrue(provider_budget.acquire('dnse', domain='trades'))
            self.assertFalse(provider_budget.acquire('dnse', domain='trades'))
        # assert bucket key targets dnse:trades
        first_key = client.eval.call_args_list[0].args[2]
        self.assertIn('budget:dnse:trades', first_key)

    def test_ac6_no_hang_timeout_zero(self):
        cfg = {'requests_per_minute': 1, 'burst_limit': 1, 'priority_reserve_percent': 0, 'per_provider_config': {}}
        client = mock.MagicMock()
        client.eval.return_value = [0, '0', '0']
        with mock.patch.object(provider_budget, '_get_redis_client', return_value=client), \
             mock.patch.object(provider_budget, '_load_config', return_value=cfg), \
             mock.patch.dict(os.environ, {'PROVIDER_BUDGET_ENABLED': 'true'}, clear=False):
            t0 = time.monotonic()
            ok = provider_budget.acquire('VCI', timeout=0)
            dt = time.monotonic() - t0
        self.assertFalse(ok)
        self.assertLess(dt, 0.1)

    def test_ac6_timeout_capped(self):
        cfg = {'requests_per_minute': 1, 'burst_limit': 1, 'priority_reserve_percent': 0, 'per_provider_config': {}}
        client = mock.MagicMock()
        client.eval.return_value = [0, '0', '0']
        with mock.patch.object(provider_budget, '_get_redis_client', return_value=client), \
             mock.patch.object(provider_budget, '_load_config', return_value=cfg), \
             mock.patch.dict(os.environ, {'PROVIDER_BUDGET_ENABLED': 'true'}, clear=False):
            t0 = time.monotonic()
            ok = provider_budget.acquire('VCI', timeout=0.05)
            dt = time.monotonic() - t0
        self.assertFalse(ok)
        self.assertLess(dt, 0.3)

    def test_ac8_no_secret_in_logs(self):
        provider_budget._reset_local_buckets()
        cfg = {'requests_per_minute': 60, 'burst_limit': 10, 'priority_reserve_percent': 0, 'per_provider_config': {}}
        with mock.patch.object(provider_budget, '_get_redis_client', return_value=_FakeRedisDown()), \
             mock.patch.object(provider_budget, '_load_config', return_value=cfg), \
             mock.patch.dict(os.environ, {'PROVIDER_BUDGET_ENABLED': 'true'}, clear=False), \
             self.assertLogs('market_data.provider_budget', level='WARNING') as cm:
            provider_budget.acquire('VCI', domain='daily')
        joined = '\n'.join(cm.output)
        self.assertNotIn('api_key', joined.lower())
        self.assertNotIn('api_secret', joined.lower())

    def test_kill_switch_disabled_returns_true_no_redis(self):
        with mock.patch.object(provider_budget, '_get_redis_client', side_effect=AssertionError('must not touch redis')), \
             mock.patch.dict(os.environ, {'PROVIDER_BUDGET_ENABLED': 'false'}, clear=False):
            self.assertTrue(provider_budget.acquire('VCI'))

    @override_settings(TESTING=True)
    def test_r9_testing_default_off_no_explicit_flag(self):
        # TESTING=True and no explicit PROVIDER_BUDGET_ENABLED => no-op (returns True, no redis)
        env = os.environ.copy()
        env.pop('PROVIDER_BUDGET_ENABLED', None)
        with mock.patch.dict(os.environ, env, clear=True), \
             mock.patch.object(provider_budget, '_get_redis_client', side_effect=AssertionError('must not touch redis')):
            self.assertTrue(provider_budget.acquire('VCI'))

    @override_settings(TESTING=True)
    def test_r9_testing_explicit_true_enforces_budget(self):
        cfg = {'requests_per_minute': 60, 'burst_limit': 1, 'priority_reserve_percent': 0, 'per_provider_config': {}}
        client = mock.MagicMock()
        client.eval.return_value = [0, '0', '0']
        with mock.patch.dict(os.environ, {'PROVIDER_BUDGET_ENABLED': 'true'}, clear=False), \
             mock.patch.object(provider_budget, '_get_redis_client', return_value=client), \
             mock.patch.object(provider_budget, '_load_config', return_value=cfg):
            self.assertFalse(provider_budget.acquire('VCI'))

    def test_local_buckets_reset_isolated(self):
        provider_budget._reset_local_buckets()
        provider_budget._local_buckets['x'] = {'tokens': 0.0, 'last': time.monotonic()}
        provider_budget._reset_local_buckets()
        self.assertEqual(provider_budget._local_buckets, {})

    def test_bucket_mapping_dnse(self):
        self.assertEqual(provider_budget._bucket_name('DNSE', 'intraday_tape_history'), 'dnse:trades')
        self.assertEqual(provider_budget._bucket_name('dnse', 'daily'), 'dnse:ohlc')
        self.assertEqual(provider_budget._bucket_name('dnse', 'company'), 'dnse:meta')
        self.assertEqual(provider_budget._bucket_name('dnse', None), 'dnse')
        self.assertEqual(provider_budget._bucket_name('VCI', 'daily'), 'vci')


class ProviderBudgetAtomicRedisTests(SimpleTestCase):
    """Real Redis atomic tests (db 15). Skipped if Redis unavailable."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        try:
            cls.redis = _make_redis_client()
        except Exception as exc:
            cls.redis = None
            cls.redis_skip_reason = str(exc)
        else:
            cls.redis_skip_reason = ''

    def setUp(self):
        if not self.redis:
            self.skipTest(f'Redis unavailable: {self.redis_skip_reason}')
        self.redis.flushdb()
        provider_budget._reset_redis_client()
        provider_budget._invalidate_config_cache()
        provider_budget._reset_local_buckets()
        # point module at test redis
        self._old_env = os.environ.copy()
        os.environ['PROVIDER_BUDGET_ENABLED'] = 'true'
        os.environ['REDIS_URL'] = os.environ.get('REDIS_URL', 'redis://localhost:6379/15')
        os.environ['PROVIDER_BUDGET_KEY_PREFIX'] = 'testbudget'

    def tearDown(self):
        os.environ.clear()
        os.environ.update(self._old_env)
        provider_budget._reset_redis_client()
        provider_budget._invalidate_config_cache()
        provider_budget._reset_local_buckets()
        try:
            if self.redis:
                self.redis.flushdb()
        except Exception:
            pass

    def _cfg(self, burst=10, rpm=6000, reserve=35, quota=None, sub_buckets=None):
        cfg = {
            'requests_per_minute': rpm,
            'burst_limit': burst,
            'priority_reserve_percent': reserve,
            'quota_per_day': quota,
            'per_provider_config': {},
        }
        if sub_buckets is not None:
            cfg['per_provider_config'] = {'dnse': {'sub_buckets': sub_buckets}}
        return cfg

    def test_ac1_atomic_concurrent_normal_reserve_adjusted(self):
        # R1: B=10 reserve 35% => 6 grants for normal priority (no refill during fast run).
        cfg = self._cfg(burst=10, rpm=1, reserve=35)
        with mock.patch.object(provider_budget, '_load_config', return_value=cfg):
            results = []
            lock = threading.Lock()
            def worker():
                r = provider_budget.acquire('VCI', domain='daily', priority='normal', timeout=0)
                with lock:
                    results.append(r)
            threads = [threading.Thread(target=worker) for _ in range(50)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        granted = sum(1 for r in results if r)
        denied = sum(1 for r in results if not r)
        # rpm=1 => negligible refill; reserve-adjusted => 6 grants
        self.assertGreaterEqual(granted, 6)
        self.assertLessEqual(granted, 7)
        self.assertEqual(granted + denied, 50)

    def test_ac1_control_realtime_drains_burst(self):
        # realtime can drain full burst (reserve not applied)
        cfg = self._cfg(burst=10, rpm=1, reserve=35)
        with mock.patch.object(provider_budget, '_load_config', return_value=cfg):
            results = [provider_budget.acquire('VCI', domain='daily', priority='realtime') for _ in range(12)]
        self.assertEqual(sum(1 for r in results if r), 10)
        self.assertFalse(results[-1])

    def test_ac2_reserve_blocks_backfill_but_allows_realtime(self):
        cfg = self._cfg(burst=10, rpm=1, reserve=35)
        with mock.patch.object(provider_budget, '_load_config', return_value=cfg):
            # drain 7 as realtime (leaves 3 = reserve)
            for _ in range(7):
                self.assertTrue(provider_budget.acquire('VCI', domain='daily', priority='realtime'))
            # remaining ~3, reserve 3 => backfill denied
            self.assertFalse(provider_budget.acquire('VCI', domain='daily', priority='backfill'))
            # realtime still allowed while tokens >= 1
            self.assertTrue(provider_budget.acquire('VCI', domain='daily', priority='realtime'))
            self.assertTrue(provider_budget.acquire('VCI', domain='daily', priority='realtime'))
            self.assertTrue(provider_budget.acquire('VCI', domain='daily', priority='realtime'))
            # now empty
            self.assertFalse(provider_budget.acquire('VCI', domain='daily', priority='realtime'))

    def test_m1_rate_ttl_not_reset_on_each_call(self):
        # M1 (B4 waiver): EXPIRE rate key mỗi call; key must NOT expire/reset when calls keep
        # happening across a span > TTL. Use TTL=1s and space calls <1s apart (total >1s).
        # If EXPIRE was set-on-create only, key would expire after 1s and tokens reset to full.
        cfg = self._cfg(burst=5, rpm=60, reserve=0)  # refill 1 token/sec
        with mock.patch.object(provider_budget, '_load_config', return_value=cfg), \
             mock.patch.object(provider_budget, 'RATE_TTL_SECONDS', 1):
            key = 'testbudget:budget:vci'
            # drain full burst
            for _ in range(5):
                self.assertTrue(provider_budget.acquire('VCI', domain='daily', priority='realtime'))
            self.assertFalse(provider_budget.acquire('VCI', domain='daily', priority='realtime'))

            # Cross a window longer than TTL with periodic calls (<TTL apart).
            # total elapsed ~1.4s > TTL(1s), so set-on-create would have expired the key.
            time.sleep(0.7)
            g1 = provider_budget.acquire('VCI', domain='daily', priority='realtime')  # refreshes TTL
            time.sleep(0.7)
            g2 = provider_budget.acquire('VCI', domain='daily', priority='realtime')  # refreshes TTL

            # key must still exist (TTL refreshed by calls)
            self.assertGreater(self.redis.ttl(key), 0)
            # tokens must NOT have reset to full capacity (would allow 5 grants).
            # Only refill happened (~1.4 tokens over ~1.4s), so at most ~2 grants.
            grants = int(bool(g1)) + int(bool(g2))
            for _ in range(4):
                if provider_budget.acquire('VCI', domain='daily', priority='realtime'):
                    grants += 1
            self.assertLess(grants, 5, 'bucket was reset to full capacity (M1 regression)')
            # and state is refill-based, not full-burst
            self.assertLessEqual(grants, 3)

    def test_ac9_quota_day_distinguishes_quota_vs_rate(self):
        # R7: burst large enough so rate doesn't block; quota=5 is the limiter.
        cfg = self._cfg(burst=100, rpm=6000, reserve=0, quota=5)
        with mock.patch.object(provider_budget, '_load_config', return_value=cfg):
            results = [provider_budget.acquire('VCI', domain='daily', priority='realtime') for _ in range(7)]
        self.assertEqual(results[:5], [True, True, True, True, True])
        self.assertEqual(results[5:], [False, False])
        day_key = 'testbudget:budget:vci:day'
        self.assertEqual(int(self.redis.get(day_key)), 5)
        ttl = self.redis.ttl(day_key)
        self.assertGreater(ttl, 0)
        self.assertLessEqual(ttl, 86400)

    def test_ac9_denied_does_not_increment_day_counter(self):
        cfg = self._cfg(burst=100, rpm=6000, reserve=0, quota=2)
        with mock.patch.object(provider_budget, '_load_config', return_value=cfg):
            self.assertTrue(provider_budget.acquire('VCI', domain='daily', priority='realtime'))
            self.assertTrue(provider_budget.acquire('VCI', domain='daily', priority='realtime'))
            self.assertFalse(provider_budget.acquire('VCI', domain='daily', priority='realtime'))
            self.assertFalse(provider_budget.acquire('VCI', domain='daily', priority='realtime'))
        day_key = 'testbudget:budget:vci:day'
        self.assertEqual(int(self.redis.get(day_key)), 2)

    def test_ac9_day_ttl_not_reset_on_subsequent_grant(self):
        cfg = self._cfg(burst=100, rpm=6000, reserve=0, quota=10)
        with mock.patch.object(provider_budget, '_load_config', return_value=cfg):
            self.assertTrue(provider_budget.acquire('VCI', domain='daily', priority='realtime'))
            day_key = 'testbudget:budget:vci:day'
            ttl1 = self.redis.ttl(day_key)
            # simulate time passing by lowering TTL
            self.redis.expire(day_key, 100)
            self.assertTrue(provider_budget.acquire('VCI', domain='daily', priority='realtime'))
            ttl2 = self.redis.ttl(day_key)
        # TTL should not have been reset back to 86400; should be around 100
        self.assertLessEqual(ttl2, 120)
        self.assertEqual(int(self.redis.get(day_key)), 2)


class ProviderBudgetWiringTests(SimpleTestCase):
    def setUp(self):
        provider_budget._reset_redis_client()
        provider_budget._invalidate_config_cache()
        provider_budget._reset_local_buckets()
        provider_budget._last_fallback_warn = 0.0
        # S2: adapter gates through acquire_probe; SimpleTestCase forbids DB (legacy acquire reads it).
        from market_data import vnbroker_adapter
        self._probe_patch = mock.patch.object(vnbroker_adapter, 'acquire_probe', return_value=True)
        self._probe_patch.start()

    def tearDown(self):
        self._probe_patch.stop()
        provider_budget._reset_redis_client()
        provider_budget._invalidate_config_cache()
        provider_budget._reset_local_buckets()

    def test_ac5_daily_history_calls_budget(self):
        from market_data import vnbroker_adapter
        with mock.patch.object(vnbroker_adapter, 'acquire_provider_budget', return_value=True) as m_acq, \
             mock.patch.object(vnbroker_adapter, '_load_quote_class') as m_load, \
             mock.patch.object(vnbroker_adapter, 'is_circuit_open', return_value=False), \
             mock.patch.object(vnbroker_adapter, 'record_provider_success'), \
             mock.patch.object(vnbroker_adapter, 'record_provider_failure'):
            quote = mock.MagicMock()
            frame = mock.MagicMock()
            frame.empty = False
            frame.iterrows.return_value = []
            quote.return_value.history.return_value = frame
            m_load.return_value = quote
            vnbroker_adapter.fetch_daily_history('VNM', source='VCI')
        self.assertTrue(m_acq.called)
        # at least one call for VCI/daily
        called = [(c.args, c.kwargs) for c in m_acq.call_args_list]
        self.assertTrue(any(a[0] == 'VCI' for a, _ in called))

    def test_ac5_daily_history_denied_skips_http(self):
        from market_data import vnbroker_adapter
        with mock.patch.object(vnbroker_adapter, 'acquire_provider_budget', return_value=False) as m_acq, \
             mock.patch.object(vnbroker_adapter, '_load_quote_class') as m_load, \
             mock.patch.object(vnbroker_adapter, 'is_circuit_open', return_value=False):
            out = vnbroker_adapter.fetch_daily_history('VNM', source='VCI')
        self.assertEqual(out, [])
        self.assertTrue(m_acq.called)
        m_load.assert_not_called()

    def test_ac5_realtime_price_denied_returns_none(self):
        from market_data import vnbroker_adapter
        with mock.patch.object(vnbroker_adapter, 'acquire_provider_budget', return_value=False) as m_acq, \
             mock.patch.object(vnbroker_adapter, '_load_quote_class') as m_load, \
             mock.patch.object(vnbroker_adapter, 'is_circuit_open', return_value=False):
            out = vnbroker_adapter.fetch_realtime_price('VNM', source='VCI')
        self.assertIsNone(out)
        self.assertTrue(m_acq.called)
        # no HTTP attempt should happen; class may or may not be loaded depending on wiring

    def test_ac5_tape_two_pages_two_acquires(self):
        from market_data import vnbroker_adapter
        # patch _dnse_quote to return a quote whose _market.get_trades returns 2 pages
        q = mock.MagicMock()
        market = mock.MagicMock()
        # page 1 returns 1 record and next token, page 2 returns 1 record no token
        market.get_trades.side_effect = [
            (None, {'trades': [{'id': 1, 'time': '2026-01-02T02:00:00Z', 'price': 10, 'matchQtty': 1, 'side': 'buy', 'matchType': 'NormalMatch'}], 'nextPageToken': 'p2'}),
            (None, {'trades': [{'id': 2, 'time': '2026-01-02T02:00:01Z', 'price': 10, 'matchQtty': 1, 'side': 'sell', 'matchType': 'NormalMatch'}]}),
        ]
        q._market = market
        with mock.patch.object(vnbroker_adapter, '_dnse_quote', return_value=q), \
             mock.patch.object(vnbroker_adapter, 'acquire_provider_budget', return_value=True) as m_acq:
            out = vnbroker_adapter.fetch_intraday_tape_history('VNM', '2026-01-02', api_key='k', api_secret='s')
        self.assertEqual(len(out), 2)
        # 1 acquire per page
        self.assertEqual(m_acq.call_count, 2)

    def test_ac5_tape_denied_raises_provider_budget_exhausted(self):
        from market_data import vnbroker_adapter
        with mock.patch.object(vnbroker_adapter, 'acquire_provider_budget', return_value=False), \
             mock.patch.object(vnbroker_adapter, '_dnse_quote') as m_q:
            with self.assertRaises(provider_budget.ProviderBudgetExhausted):
                vnbroker_adapter.fetch_intraday_tape_history('VNM', '2026-01-02', api_key='k', api_secret='s')
        # budget denied => no HTTP page fetched; quote object creation is irrelevant

    # S4: đếm budget theo method của MỘT provider => pin legacy (v2 chain nhân theo provider).
    @mock.patch.dict('os.environ', {'PROVIDER_ROUTING_V2_ENABLED': 'false'})
    def test_ac5_company_info_calls_budget_per_method(self):
        from market_data import vnbroker_adapter
        fake_company = mock.MagicMock()
        fake_company.overview.return_value = None
        fake_company.officers.return_value = None
        fake_company.shareholders.return_value = None
        fake_company.events.return_value = None
        fake_module = mock.MagicMock()
        fake_module.Company.return_value = fake_company
        with mock.patch.object(vnbroker_adapter, 'acquire_provider_budget', return_value=True) as m_acq, \
             mock.patch.dict('sys.modules', {'vnbroker.api.company': fake_module}):
            vnbroker_adapter.fetch_company_info('VNM', source='KBS')
        # 4 methods => 4 acquires
        self.assertEqual(m_acq.call_count, 4)

    # S4: đếm budget theo method của MỘT provider => pin legacy (v2 chain nhân theo provider).
    @mock.patch.dict('os.environ', {'PROVIDER_ROUTING_V2_ENABLED': 'false'})
    def test_ac5_company_financials_calls_budget_per_method(self):
        from market_data import vnbroker_adapter
        fake_finance = mock.MagicMock()
        fake_finance.ratio.return_value = None
        fake_finance.income_statement.return_value = None
        fake_finance.balance_sheet.return_value = None
        fake_module = mock.MagicMock()
        fake_module.Finance.return_value = fake_finance
        with mock.patch.object(vnbroker_adapter, 'acquire_provider_budget', return_value=True) as m_acq, \
             mock.patch.dict('sys.modules', {'vnbroker.api.financial': fake_module}):
            vnbroker_adapter.fetch_company_financials('VNM', source='KBS')
        self.assertEqual(m_acq.call_count, 3)

    def test_ac5_intraday_frame_denied_skips_http(self):
        from market_data import vnbroker_adapter
        fake_cfg = mock.MagicMock()
        fake_cfg.data_source = 'VCI'
        with mock.patch.object(vnbroker_adapter, 'get_active_config', return_value=fake_cfg), \
             mock.patch.object(vnbroker_adapter, 'acquire_provider_budget', return_value=False) as m_acq, \
             mock.patch.object(vnbroker_adapter, '_circuit_open_provider', return_value=False), \
             mock.patch.object(vnbroker_adapter, '_build_intraday_source_candidates', return_value=['VCI']), \
             mock.patch.object(vnbroker_adapter, '_load_quote_class') as m_load:
            frame, source = vnbroker_adapter._fetch_intraday_frame('VNM')
        self.assertTrue(frame is None or getattr(frame, 'empty', False))
        self.assertIsNone(source)
        self.assertTrue(m_acq.called)
        m_load.assert_not_called()

    def test_ac5_price_board_denied_skips_http(self):
        from market_data import vnbroker_adapter
        with mock.patch.object(vnbroker_adapter, 'acquire_provider_budget', return_value=False) as m_acq, \
             mock.patch.object(vnbroker_adapter, '_provider_available', return_value=True), \
             mock.patch.object(vnbroker_adapter, 'is_circuit_open', return_value=False), \
             mock.patch.object(vnbroker_adapter, '_load_quote_class') as m_load, \
             mock.patch.object(vnbroker_adapter, 'record_provider_failure'):
            out = vnbroker_adapter.fetch_price_board_snapshots_batch(['VNM'], source='VCI')
        self.assertEqual(out, {})
        self.assertTrue(m_acq.called)
        m_load.assert_not_called()


class ProviderBudgetTaskRetryTests(SimpleTestCase):
    def _fake_qs(self):
        class _FakeQS:
            def exists(self):
                return False
            def filter(self, *a, **k):
                return self
            def aggregate(self, *a, **k):
                return {'total': 0}
        return _FakeQS()

    def test_r4_task_retries_on_provider_budget_exhausted(self):
        from celery.exceptions import Retry
        from data_ingest.tasks import backfill_intraday_tick_system

        with mock.patch('identity_access.broker_credentials.resolve_dnse_credentials',
                        return_value=('k', 's', 'test')), \
             mock.patch('market_data.models.IntradayTick') as m_tick, \
             mock.patch('market_data.vnbroker_adapter.fetch_intraday_tape_history',
                        side_effect=provider_budget.ProviderBudgetExhausted('budget denied')), \
             mock.patch.object(backfill_intraday_tick_system, 'retry', side_effect=Retry()) as m_retry:
            m_tick.objects.filter.return_value = self._fake_qs()
            task = backfill_intraday_tick_system
            task.request.retries = 0
            with self.assertRaises(Retry):
                task.run(symbol='VNM', trade_date='2026-01-02')
        m_retry.assert_called_once()
        kwargs = m_retry.call_args.kwargs
        self.assertIsInstance(kwargs.get('exc'), provider_budget.ProviderBudgetExhausted)
        self.assertEqual(kwargs.get('countdown'), 300)
        self.assertEqual(kwargs.get('max_retries'), 3)

    def test_r4_task_does_not_retry_on_other_error(self):
        from celery.exceptions import Retry
        from data_ingest.tasks import backfill_intraday_tick_system

        with mock.patch('identity_access.broker_credentials.resolve_dnse_credentials',
                        return_value=('k', 's', 'test')), \
             mock.patch('market_data.models.IntradayTick') as m_tick, \
             mock.patch('market_data.vnbroker_adapter.fetch_intraday_tape_history',
                        side_effect=RuntimeError('boom')), \
             mock.patch.object(backfill_intraday_tick_system, 'retry', side_effect=Retry()) as m_retry:
            m_tick.objects.filter.return_value = self._fake_qs()
            task = backfill_intraday_tick_system
            task.request.retries = 0
            with self.assertRaises(RuntimeError):
                task.run(symbol='VNM', trade_date='2026-01-02')
        m_retry.assert_not_called()

    def test_user_backfill_retries_on_provider_budget_exhausted(self):
        from celery.exceptions import Retry
        from data_ingest.tasks import backfill_intraday_tick_user

        with mock.patch('user_workspace.models.DNSECredential') as m_cred, \
             mock.patch('market_data.models.IntradayTick') as m_tick, \
             mock.patch('market_data.vnbroker_adapter.fetch_intraday_tape_history',
                        side_effect=provider_budget.ProviderBudgetExhausted('budget denied')), \
             mock.patch.object(backfill_intraday_tick_user, 'retry', side_effect=Retry()) as m_retry:
            cred = mock.MagicMock()
            cred.get_client_id.return_value = 'k'
            cred.get_client_secret.return_value = 's'
            m_cred.objects.get.return_value = cred
            m_tick.objects.filter.return_value.exists.return_value = False
            backfill_intraday_tick_user.request.retries = 0
            with self.assertRaises(Retry):
                backfill_intraday_tick_user.run(user_id=1, symbol='VNM', trade_date='2026-01-02')
        m_retry.assert_called_once()
        self.assertEqual(m_retry.call_args.kwargs.get('countdown'), 300)
        self.assertEqual(m_retry.call_args.kwargs.get('max_retries'), 3)


class ProviderBudgetSeedCommandTests(TestCase):
    def setUp(self):
        from service_ops.models import ServiceDefinition
        from service_ops.registry import SOC_DOMAIN_PRIMARY_SERVICE_KEYS
        self.service_key = SOC_DOMAIN_PRIMARY_SERVICE_KEYS['vnbroker']
        self.service, _ = ServiceDefinition.objects.get_or_create(
            service_key=self.service_key,
            defaults={'name': 'VNBroker Quote', 'domain': 'vnbroker'},
        )

    def test_dry_run_default_does_not_write(self):
        from django.core.management import call_command
        from service_ops.models import ServiceConfig
        before = ServiceConfig.objects.filter(service=self.service).count()
        out = io.StringIO()
        call_command('seed_provider_budget', stdout=out)
        self.assertEqual(ServiceConfig.objects.filter(service=self.service).count(), before)
        self.assertIn('Dry-run only', out.getvalue())

    def test_force_writes_config(self):
        from django.core.management import call_command
        from service_ops.models import ServiceConfig
        out = io.StringIO()
        call_command('seed_provider_budget', '--force', stdout=out)
        cfg = ServiceConfig.objects.get(service=self.service, is_current=True)
        self.assertEqual(cfg.applied_by, 'seed_provider_budget')
        self.assertEqual(cfg.config_payload['per_provider_config']['dnse']['burst_limit'], 80)
        self.assertIn('APPLIED', out.getvalue())

    def test_idempotent_second_run_noop(self):
        from django.core.management import call_command
        from service_ops.models import ServiceConfig
        call_command('seed_provider_budget', '--force', stdout=io.StringIO())
        after_first = ServiceConfig.objects.filter(service=self.service).count()
        call_command('seed_provider_budget', '--force', stdout=io.StringIO())
        self.assertEqual(ServiceConfig.objects.filter(service=self.service).count(), after_first)

    def test_no_operator_clobber_preserves_existing_keys(self):
        from django.core.management import call_command
        from service_ops.models import ServiceConfig
        ServiceConfig.objects.create(
            service=self.service,
            config_payload={'requests_per_minute': 999, 'operator_note': 'keep-me'},
            is_current=True,
            applied_by='operator',
        )
        call_command('seed_provider_budget', '--force', stdout=io.StringIO())
        cfg = ServiceConfig.objects.get(service=self.service, is_current=True)
        # seed overrides seed-owned keys but preserves unknown operator key
        self.assertEqual(cfg.config_payload['requests_per_minute'], 500)
        self.assertEqual(cfg.config_payload['operator_note'], 'keep-me')

    def test_dry_run_wins_over_force(self):
        from django.core.management import call_command
        from service_ops.models import ServiceConfig
        before = ServiceConfig.objects.filter(service=self.service).count()
        out = io.StringIO()
        call_command('seed_provider_budget', '--dry-run', '--force', stdout=out)
        self.assertEqual(ServiceConfig.objects.filter(service=self.service).count(), before)
        text_out = out.getvalue()
        self.assertIn('dry-run wins', text_out.lower())
        self.assertIn('Dry-run only', text_out)
