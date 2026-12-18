"""CIRCUIT-V2-0120 (S2) tests: Redis v2 state machine, probe handoff, aggregate,
exactly-once, HALF_OPEN gates and wiring.

Env: real Redis (REDIS_URL db15 on VPS) + Postgres test DB (Django TestCase).
Suite mặc định chạy legacy (TESTING) trừ khi test tự bật PROVIDER_CIRCUIT_V2_ENABLED=true.
"""
import os
import threading
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase, TestCase

from market_data.models import VnbrokerProviderHealth
from market_data.vnbroker_provider_health import (
    _aggregate_key,
    _get_redis_client,
    _probe_key,
    _probe_token_var,
    _reset_redis_client,
    _set_probe_token,
    _state_key,
    acquire_probe,
    circuit_v2_enabled,
    classify_provider_error,
    get_circuit_snapshot,
    is_circuit_open,
    is_probe_owner,
    probe_provider,
    record_provider_failure,
    record_provider_outcome,
    record_provider_success,
)

V2_ENV = 'PROVIDER_CIRCUIT_V2_ENABLED'


def _redis():
    import redis

    url = os.environ.get('REDIS_URL') or 'redis://localhost:6379/15'
    return redis.Redis.from_url(url, socket_connect_timeout=2, socket_timeout=2, decode_responses=True)


def _cfg(threshold=2, cooldown=60):
    return {
        'circuit_breaker_threshold': threshold,
        'circuit_breaker_cooldown_seconds': cooldown,
        'fallback_providers': [],
    }


class CircuitV2FlagTests(SimpleTestCase):
    def test_default_testing_legacy(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop(V2_ENV, None)
            os.environ.pop('CIRCUIT_V2_REDIS_ENABLED', None)
            self.assertFalse(circuit_v2_enabled())

    def test_explicit_true_enables(self):
        with patch.dict(os.environ, {V2_ENV: 'true'}):
            self.assertTrue(circuit_v2_enabled())

    def test_explicit_false_disables(self):
        with patch.dict(os.environ, {V2_ENV: 'false'}):
            self.assertFalse(circuit_v2_enabled())

    def test_alias_true_enables_when_primary_unset(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop(V2_ENV, None)
            os.environ['CIRCUIT_V2_REDIS_ENABLED'] = 'true'
            try:
                self.assertTrue(circuit_v2_enabled())
            finally:
                os.environ.pop('CIRCUIT_V2_REDIS_ENABLED', None)


class _StatusExc(Exception):
    def __init__(self, message, status=None):
        super().__init__(message)
        if status is not None:
            self.http_status = status


class ClassifyProviderErrorTests(SimpleTestCase):
    def test_rate_limit_by_type_or_message(self):
        try:
            from vnbroker.core.exceptions import RateLimitError
            exc = RateLimitError('rate limit')
        except Exception:
            exc = _StatusExc('rate limit exceeded', 429)
        self.assertEqual(classify_provider_error(exc), 'rate_limited')

    def test_status_429_is_rate_limited(self):
        self.assertEqual(classify_provider_error(_StatusExc('boom', 429)), 'rate_limited')

    def test_timeout(self):
        self.assertEqual(classify_provider_error(TimeoutError('t')), 'timeout')
        self.assertEqual(classify_provider_error(_StatusExc('read timed out')), 'timeout')

    def test_empty(self):
        self.assertEqual(classify_provider_error(None, empty=True), 'empty')
        empty_exc = type('EmptyProviderResult', (Exception,), {})('no data')
        self.assertEqual(classify_provider_error(empty_exc), 'empty')

    def test_transport_connection(self):
        self.assertEqual(classify_provider_error(ConnectionError('conn reset')), 'transport')
        self.assertEqual(classify_provider_error(_StatusExc('server error', 503)), 'transport')

    def test_auth_401(self):
        self.assertEqual(classify_provider_error(_StatusExc('unauthorized', 401)), 'auth')

    def test_quota_marker_403(self):
        self.assertEqual(classify_provider_error(_StatusExc('daily limit exceeded', 403)), 'quota_exhausted')

    def test_forbidden_without_marker_is_auth(self):
        self.assertEqual(classify_provider_error(_StatusExc('forbidden', 403)), 'auth')


class RedisV2Mixin:
    """Real Redis (db15) + Django test DB. Env v2 forced on for the duration."""

    def setUp(self):
        self._env_patch = patch.dict(os.environ, {V2_ENV: 'true'}, clear=False)
        self._env_patch.start()
        self.addCleanup(self._env_patch.stop)
        os.environ.setdefault('REDIS_URL', 'redis://localhost:6379/15')
        _reset_redis_client()
        _set_probe_token(None)
        try:
            self.r = _redis()
            self.r.flushdb()
        except Exception as exc:  # pragma: no cover - local without redis
            self.skipTest(f'Redis not available: {exc}')
        self._cfg_patch = patch('market_data.vnbroker_provider_health.get_soc_vnbroker_config', return_value=_cfg())
        self.cfg = self._cfg_patch.start()
        self.addCleanup(self._cfg_patch.stop)

    def tearDown(self):
        _set_probe_token(None)
        try:
            self.r.flushdb()
        except Exception:
            pass
        _reset_redis_client()

    def _open(self, provider='VCI', domain='daily', threshold=1, cooldown=60):
        self.cfg.return_value = _cfg(threshold=threshold, cooldown=cooldown)
        for _ in range(max(1, threshold)):
            record_provider_outcome(provider, domain=domain, outcome='failure', error='boom', error_class='transport')
        self.assertEqual(self.r.hget(_state_key(provider, domain), 'state'), 'open')

    def _expire_cooldown(self, provider='VCI', domain='daily'):
        self.r.hset(_state_key(provider, domain), 'cooldown_until', '0')

    def _agg_total(self, provider='VCI'):
        return int(float(self.r.hget(_aggregate_key(provider), 'total_requests') or 0))

    def _agg_failed(self, provider='VCI'):
        return int(float(self.r.hget(_aggregate_key(provider), 'failed_requests') or 0))


class CircuitV2StateMachineTests(RedisV2Mixin, TestCase):
    # --- constraint 1: acquire before filter, read-only filter ---
    def test_acquire_before_filter_and_read_only_is_circuit_open(self):
        self._open(threshold=2)
        record_provider_outcome('VCI', domain='daily', outcome='failure', error='x', error_class='transport')
        self.assertTrue(is_circuit_open('VCI', domain='daily'))
        # is_circuit_open must NOT transition open->half_open nor create a probe
        self.assertEqual(self.r.hget(_state_key('VCI', 'daily'), 'state'), 'open')
        self.assertFalse(self.r.exists(_probe_key('VCI', 'daily')))

    def test_open_then_half_open_only_one_owner(self):
        self._open(threshold=1)
        self._expire_cooldown()
        _set_probe_token(None)
        results = []

        def worker():
            ok = acquire_probe('VCI', domain='daily')
            results.append((ok, is_probe_owner()))

        t1 = threading.Thread(target=worker)
        t2 = threading.Thread(target=worker)
        t1.start()
        t2.start()
        t1.join()
        t2.join()
        self.assertEqual(sorted(results), [(False, False), (True, True)])
        self.assertEqual(self.r.hget(_state_key('VCI', 'daily'), 'state'), 'half_open')

    # --- constraint 6: contextvars do not propagate to new threads ---
    def test_contextvars_not_inherited_by_new_thread(self):
        self._open(threshold=1)
        self._expire_cooldown()
        self.assertTrue(acquire_probe('VCI', domain='daily'))
        self.assertTrue(is_probe_owner())
        seen = []

        def worker():
            seen.append(is_probe_owner())

        t = threading.Thread(target=worker)
        t.start()
        t.join()
        self.assertEqual(seen, [False])
        # owner records success -> closes and clears token
        record_provider_outcome('VCI', domain='daily', outcome='success', probe_owned=True)
        self.assertFalse(is_probe_owner())
        self.assertFalse(self.r.exists(_probe_key('VCI', 'daily')))

    # --- constraint 1: owner transitions, non-owner cannot change state ---
    def test_half_open_success_closes_and_failure_reopens_with_backoff(self):
        self.cfg.return_value = _cfg(threshold=1, cooldown=2)
        with patch.dict(os.environ, {'CIRCUIT_COOLDOWN_MAX_SECONDS': '5'}):
            record_provider_outcome('DNSE', domain='realtime_price', outcome='failure', error='e', error_class='transport')
            self._expire_cooldown('DNSE', 'realtime_price')
            self.assertTrue(acquire_probe('DNSE', domain='realtime_price'))
            record_provider_outcome('DNSE', domain='realtime_price', outcome='success', probe_owned=True)
            self.assertFalse(is_circuit_open('DNSE', domain='realtime_price'))
            # open again, probe failure -> backoff doubles
            record_provider_outcome('DNSE', domain='realtime_price', outcome='failure', error='e2', error_class='transport')
            self._expire_cooldown('DNSE', 'realtime_price')
            self.assertTrue(acquire_probe('DNSE', domain='realtime_price'))
            record_provider_outcome('DNSE', domain='realtime_price', outcome='failure', error='e3', error_class='transport', probe_owned=True)
            cd = int(float(self.r.hget(_state_key('DNSE', 'realtime_price'), 'cooldown_seconds') or 0))
            self.assertGreaterEqual(cd, 4)

    def test_non_owner_half_open_does_not_change_state(self):
        self._open(provider='DNSE', domain='intraday_history', threshold=1)
        sk = _state_key('DNSE', 'intraday_history')
        self.r.hset(sk, mapping={'state': 'half_open', 'cooldown_until': '0'})
        before = self.r.hgetall(sk)
        record_provider_outcome('DNSE', domain='intraday_history', outcome='failure', error='y', error_class='transport', probe_owned=False)
        self.assertEqual(self.r.hget(sk, 'state'), 'half_open')
        self.assertEqual(self.r.hget(sk, 'failures'), before.get('failures'))

    # --- AC5: empty never opens / increments failures ---
    def test_empty_does_not_open_or_increment_failure(self):
        self.cfg.return_value = _cfg(threshold=1, cooldown=60)
        record_provider_outcome('VCI', domain='price_board', outcome='empty')
        record_provider_outcome('VCI', domain='price_board', outcome='empty')
        self.assertFalse(is_circuit_open('VCI', domain='price_board'))
        self.assertEqual(int(float(self.r.hget(_state_key('VCI', 'price_board'), 'failures') or 0)), 0)
        self.assertEqual(self._agg_failed('VCI'), 0)

    # --- probe handoff: DEL on outcome + TTL reap ---
    def test_probe_del_after_owner_outcome(self):
        self._open(threshold=1)
        self._expire_cooldown()
        self.assertTrue(acquire_probe('VCI', domain='daily'))
        self.assertTrue(self.r.exists(_probe_key('VCI', 'daily')))
        record_provider_outcome('VCI', domain='daily', outcome='failure', error='again', error_class='timeout', probe_owned=True)
        self.assertFalse(self.r.exists(_probe_key('VCI', 'daily')))
        self.assertFalse(is_probe_owner())

    def test_probe_reap_when_key_expired(self):
        self._open(threshold=1)
        self._expire_cooldown()
        self.assertTrue(acquire_probe('VCI', domain='daily'))
        self.r.delete(_probe_key('VCI', 'daily'))  # simulate TTL reap / crash
        self.assertTrue(acquire_probe('VCI', domain='daily'))
        record_provider_outcome('VCI', domain='daily', outcome='success', probe_owned=True)

    def test_probe_ttl_is_180(self):
        self._open(threshold=1)
        self._expire_cooldown()
        self.assertTrue(acquire_probe('VCI', domain='daily'))
        ttl = self.r.ttl(_probe_key('VCI', 'daily'))
        self.assertGreater(ttl, 150)
        self.assertLessEqual(ttl, 180)

    # --- nested acquire in the same context (task gate -> adapter gate) ---
    def test_nested_acquire_same_context_is_idempotent(self):
        self._open(threshold=1)
        self._expire_cooldown()
        self.assertTrue(acquire_probe('VCI', domain='daily'))
        token_first = _probe_token_var.get()
        self.assertTrue(acquire_probe('VCI', domain='daily'))
        self.assertEqual(_probe_token_var.get(), token_first)
        record_provider_outcome('VCI', domain='daily', outcome='success', probe_owned=True)

    # --- AC10/M2: seed from DB row, cooldown anchored at opened_at ---
    def test_seed_from_db_row_blocks_burst(self):
        from django.utils import timezone
        from datetime import timedelta

        VnbrokerProviderHealth.objects.create(
            provider='kbs', label='KBS',
            circuit_state=VnbrokerProviderHealth.CircuitStateChoices.OPEN,
            circuit_opened_at=timezone.now() - timedelta(seconds=10),
            consecutive_failures=3,
        )
        self.cfg.return_value = _cfg(threshold=5, cooldown=300)
        self.assertTrue(is_circuit_open('KBS', domain='daily'))
        cu = float(self.r.hget(_state_key('KBS', 'daily'), 'cooldown_until') or 0)
        # anchored at opened_at+300 ~ now+290 (not now+300)
        remaining = cu - __import__('time').time()
        self.assertGreater(remaining, 250)
        self.assertLessEqual(remaining, 300)
        self.assertFalse(acquire_probe('KBS', domain='daily'))
        # after cooldown, acquire becomes owner
        self.r.hset(_state_key('KBS', 'daily'), 'cooldown_until', '0')
        self.assertTrue(acquire_probe('KBS', domain='daily'))
        record_provider_outcome('KBS', domain='daily', outcome='success', probe_owned=True)

    # --- M1: counters seeded ONLY into aggregate ---
    def test_seed_counters_only_into_aggregate(self):
        VnbrokerProviderHealth.objects.create(provider='kbs', label='KBS', total_requests=50, failed_requests=5)
        record_provider_outcome('KBS', domain='daily', outcome='success')
        self.assertEqual(int(float(self.r.hget(_state_key('KBS', 'daily'), 'total_requests') or 0)), 1)
        self.assertEqual(self._agg_total('KBS'), 51)
        self.assertEqual(self._agg_failed('KBS'), 5)

    # --- constraint 2: aggregate rebuild from domain counters ---
    def test_aggregate_rebuild_from_domains_when_missing(self):
        self.cfg.return_value = _cfg(threshold=99, cooldown=60)
        for _ in range(5):
            record_provider_outcome('VCI', domain='daily', outcome='success')
        for _ in range(7):
            record_provider_outcome('VCI', domain='realtime', outcome='success')
        self.r.delete(_aggregate_key('VCI'))
        record_provider_outcome('VCI', domain='daily', outcome='success')
        agg = self.r.hgetall(_aggregate_key('VCI'))
        self.assertEqual(int(float(agg.get('total_requests') or 0)), 13)  # 5+7 rebuilt + 1

    # --- constraint 3: one aggregate increment per record call ---
    def test_exactly_once_aggregate_increment(self):
        self.cfg.return_value = _cfg(threshold=99, cooldown=60)
        for outcome in ('success', 'failure', 'empty'):
            before = self._agg_total('VCI')
            record_provider_outcome('VCI', domain='realtime', outcome=outcome, error='x', error_class='transport')
            self.assertEqual(self._agg_total('VCI') - before, 1, outcome)

    # --- AC3: DB write only on transition or flush >= 60s ---
    def test_db_write_only_transition_or_flush(self):
        self.cfg.return_value = _cfg(threshold=2, cooldown=60)
        with patch('market_data.vnbroker_provider_health._db_flush') as flush:
            for _ in range(50):
                record_provider_outcome('VCI', domain='daily', outcome='success')
            self.assertEqual(flush.call_count, 0)
            self.r.hset(_state_key('VCI', 'daily'), 'last_db_flush_at', '0')
            record_provider_outcome('VCI', domain='daily', outcome='success')
            self.assertEqual(flush.call_count, 1)
            record_provider_outcome('VCI', domain='daily', outcome='failure', error='1', error_class='transport')
            record_provider_outcome('VCI', domain='daily', outcome='failure', error='2', error_class='transport')
            self.assertEqual(flush.call_count, 2)  # transition

    # --- counter monotonic across flush/rebuild ---
    def test_counter_monotonic_flush_and_high_water(self):
        self.cfg.return_value = _cfg(threshold=99, cooldown=60)
        for _ in range(5):
            record_provider_outcome('VCI', domain='daily', outcome='success')
        for _ in range(7):
            record_provider_outcome('VCI', domain='realtime', outcome='success')
        client = _get_redis_client()
        payload = self._collect_payload(client)
        self.assertEqual(int(payload['total_requests']), 12)
        self._flush(payload)
        row = VnbrokerProviderHealth.objects.get(provider='vci')
        self.assertEqual(row.total_requests, 12)
        # DB high-water must never decrease
        row.total_requests = 20
        row.save(update_fields=['total_requests'])
        self.r.delete(_aggregate_key('VCI'))
        record_provider_outcome('VCI', domain='daily', outcome='success')
        self._flush(self._collect_payload(client))
        row.refresh_from_db()
        self.assertEqual(row.total_requests, 20)

    def _collect_payload(self, client):
        from market_data.vnbroker_provider_health import _collect_flush_payload
        return _collect_flush_payload(client, 'VCI', 'daily')

    def _flush(self, payload):
        from market_data.vnbroker_provider_health import _db_flush
        _db_flush('VCI', 'daily', payload)

    # --- backoff cap/reset ---
    def test_backoff_increases_caps_and_resets(self):
        self.cfg.return_value = _cfg(threshold=1, cooldown=2)
        with patch.dict(os.environ, {'CIRCUIT_COOLDOWN_MAX_SECONDS': '5'}):
            record_provider_outcome('VCI', domain='daily', outcome='failure', error='1', error_class='transport')
            self.assertEqual(int(float(self.r.hget(_state_key('VCI', 'daily'), 'cooldown_seconds'))), 2)
            for expected in (4, 5):
                self._expire_cooldown()
                self.assertTrue(acquire_probe('VCI', domain='daily'))
                record_provider_outcome('VCI', domain='daily', outcome='failure', error='x', error_class='transport', probe_owned=True)
                self.assertEqual(int(float(self.r.hget(_state_key('VCI', 'daily'), 'cooldown_seconds'))), expected)
            self._expire_cooldown()
            self.assertTrue(acquire_probe('VCI', domain='daily'))
            record_provider_outcome('VCI', domain='daily', outcome='success', probe_owned=True)
            self.assertEqual(self.r.hget(_state_key('VCI', 'daily'), 'state'), 'closed')
            self.assertEqual(int(float(self.r.hget(_state_key('VCI', 'daily'), 'open_count') or 0)), 0)
            self.assertEqual(int(float(self.r.hget(_state_key('VCI', 'daily'), 'cooldown_seconds'))), 2)

    # --- AC14: domain isolation + provider lowercase ---
    def test_domain_isolation_and_provider_lowercase(self):
        self.cfg.return_value = _cfg(threshold=1, cooldown=60)
        # no DB mirror in this test: DB row is per-provider aggregate and would seed other domains
        with patch('market_data.vnbroker_provider_health._db_flush'):
            record_provider_outcome('VCI', domain='daily', outcome='failure', error='x', error_class='transport')
        self.assertTrue(is_circuit_open('VCI', domain='daily'))
        self.assertFalse(is_circuit_open('VCI', domain='realtime'))
        self.assertTrue(self.r.exists('{}:circuit:vci:daily'.format(self._prefix())))

    def _prefix(self):
        return _state_key('X', 'y').rsplit(':circuit:', 1)[0]

    # --- AC7: Redis error -> legacy DB fallback, no crash ---
    def test_redis_error_fallback_db_no_crash(self):
        _reset_redis_client()
        with patch('market_data.vnbroker_provider_health._get_redis_client', side_effect=RuntimeError('redis down')):
            with self.assertLogs('market_data.vnbroker_provider_health', level='WARNING'):
                record_provider_outcome('VCI', domain='daily', outcome='success')
                record_provider_outcome('VCI', domain='daily', outcome='failure', error='x', error_class='transport')
                is_circuit_open('VCI', domain='daily')
                acquire_probe('VCI', domain='daily')
        row = VnbrokerProviderHealth.objects.get(provider='vci')
        self.assertEqual(row.total_requests, 2)
        _reset_redis_client()

    # --- AC9: kill-switch -> legacy path, no v2 keys ---
    def test_kill_switch_legacy_path(self):
        _set_probe_token(None)
        self.r.flushdb()
        with patch.dict(os.environ, {V2_ENV: 'false'}):
            record_provider_failure('VCI', 'boom', rate_limited=True)
            self.assertFalse(is_circuit_open('VCI'))
            self.assertTrue(acquire_probe('VCI', domain='daily'))
        row = VnbrokerProviderHealth.objects.get(provider='vci')
        self.assertEqual(row.failed_requests, 1)
        self.assertEqual(list(self.r.scan_iter(match='*:circuit:*')), [])

    # --- AC2 compat: old signatures still work ---
    def test_backward_compat_old_signatures(self):
        record_provider_success('VCI', 12.5)
        record_provider_failure('VCI', 'boom', True)
        self.assertTrue(self.r.exists(_state_key('VCI', 'default')))

    # --- AC11: console aggregate shape ---
    def test_console_aggregate_shape(self):
        self.cfg.return_value = _cfg(threshold=99, cooldown=60)
        record_provider_outcome('VCI', domain='daily', outcome='success')
        record_provider_outcome('VCI', domain='realtime', outcome='failure', error='x', error_class='transport')
        snap = get_circuit_snapshot()
        node = snap['per_provider']['vci']
        self.assertIn('daily', node['domains'])
        self.assertIn('realtime', node['domains'])
        self.assertEqual(node['failures'], 1)
        self.assertEqual(snap['circuit_breaker']['failures'], 1)
        from market_data.vnbroker_provider_health import build_provider_health_payload
        payload = build_provider_health_payload()
        prov = [p for p in payload['providers'] if p['provider'] == 'vci'][0]
        self.assertEqual(prov['total_requests'], 2)
        self.assertEqual(prov['failed_requests'], 1)
        self.assertIn('daily', prov['domains'])

# --- wiring: exactly one record call per entrypoint (constraint 3) ---

class WiringExactlyOnceTests(RedisV2Mixin, TestCase):
    def test_intraday_success_records_once(self):
        import pandas as pd

        from market_data import vnbroker_adapter as va

        frame = pd.DataFrame([{'time': '2026-12-18', 'close': 1.0}])

        class _Q:
            def intraday(self, symbol, page_size=50):
                return frame

        class _S:
            def __init__(self):
                self.quote = _Q()

        class _C:
            def stock(self, symbol, source):
                return _S()

        with patch.object(va, '_build_intraday_source_candidates', return_value=['VCI']), \
                patch.object(va, '_circuit_open_provider', return_value=False), \
                patch.object(va, 'acquire_provider_budget', return_value=True), \
                patch.object(va, 'record_provider_success') as s, \
                patch.object(va, 'record_provider_failure') as f, \
                patch.object(va, 'record_provider_outcome') as o, \
                patch('vnbroker.Vnbroker', return_value=_C()):
            _, src = va._fetch_intraday_frame('VNM')
        self.assertEqual(src, 'VCI')
        self.assertEqual(s.call_count + f.call_count + o.call_count, 1)
        self.assertEqual(s.call_args.kwargs.get('domain'), 'realtime')

    def test_intraday_empty_and_exception_record_once(self):
        import pandas as pd

        from market_data import vnbroker_adapter as va

        class _QEmpty:
            def intraday(self, symbol, page_size=50):
                return pd.DataFrame()

        class _QErr:
            def intraday(self, symbol, page_size=50):
                raise RuntimeError('boom')

        class _S:
            def __init__(self, quote):
                self.quote = quote

        for quote, expected in ((_QEmpty(), 'outcome'), (_QErr(), 'failure')):
            class _C:
                def stock(self, symbol, source, _q=quote):
                    return _S(_q)

            with patch.object(va, '_build_intraday_source_candidates', return_value=['VCI']), \
                    patch.object(va, '_circuit_open_provider', return_value=False), \
                    patch.object(va, 'acquire_provider_budget', return_value=True), \
                    patch.object(va, 'record_provider_success') as s, \
                    patch.object(va, 'record_provider_failure') as f, \
                    patch.object(va, 'record_provider_outcome') as o, \
                    patch('vnbroker.Vnbroker', return_value=_C()):
                va._fetch_intraday_frame('VNM')
            self.assertEqual(s.call_count + f.call_count + o.call_count, 1)
            if expected == 'failure':
                self.assertEqual(f.call_count, 1)
            else:
                self.assertEqual(o.call_count, 1)
                self.assertEqual(o.call_args.kwargs.get('outcome'), 'empty')

    def test_daily_success_records_once(self):
        import pandas as pd

        from market_data import vnbroker_adapter as va

        df = pd.DataFrame([{'time': '2026-12-18', 'open': 1, 'high': 2, 'low': 0.5, 'close': 1.5, 'volume': 10}])
        quote = MagicMock()
        quote.history.return_value = df
        with patch.object(va, '_resolve_daily_history_source', return_value='VCI'), \
                patch.object(va, 'get_soc_vnbroker_config', return_value={}), \
                patch.object(va, '_load_quote_class', return_value=MagicMock(return_value=quote)), \
                patch.object(va, 'acquire_provider_budget', return_value=True), \
                patch.object(va, 'record_provider_success') as s, \
                patch.object(va, 'record_provider_failure') as f, \
                patch.object(va, 'record_provider_outcome') as o:
            rows = va.fetch_daily_history('VNM')
        self.assertEqual(len(rows), 1)
        self.assertEqual(s.call_count + f.call_count + o.call_count, 1)

    def test_price_board_success_records_once(self):
        import pandas as pd

        from market_data import vnbroker_adapter as va

        frame = pd.DataFrame([{'time': '2026-12-18', 'open': 1, 'high': 2, 'low': 0.5, 'close': 1.5, 'volume': 10}])
        frame.attrs['symbol'] = 'TPB'
        quote_cls = MagicMock()
        quote_cls.fetch_multiple.return_value = [frame]
        with patch.object(va, '_resolve_realtime_source', return_value='VCI'), \
                patch.object(va, '_provider_available', return_value=True), \
                patch.object(va, '_load_quote_class', return_value=quote_cls), \
                patch.object(va, 'record_provider_success') as s, \
                patch.object(va, 'record_provider_failure') as f, \
                patch.object(va, 'record_provider_outcome') as o:
            res = va.fetch_price_board_snapshots_batch(['TPB'])
        self.assertIn('TPB', res)
        self.assertEqual(s.call_count + f.call_count + o.call_count, 1)

    def test_tape_empty_and_exception_record_once(self):
        from market_data import vnbroker_adapter as va

        with patch.object(va, '_dnse_quote', return_value=MagicMock()), \
                patch.object(va, '_fetch_dnse_raw_trades', return_value=[]), \
                patch.object(va, 'record_provider_outcome') as o:
            out = va.fetch_intraday_tape_history('VNM', '2026-12-18')
        self.assertEqual(out, [])
        self.assertEqual(o.call_count, 1)
        self.assertEqual(o.call_args.kwargs.get('outcome'), 'empty')
        self.assertFalse(self.r.exists(_probe_key('DNSE', 'intraday_history')))

        with patch.object(va, '_dnse_quote', side_effect=RuntimeError('boom')), \
                patch.object(va, 'record_provider_outcome') as o2:
            out = va.fetch_intraday_tape_history('VNM', '2026-12-18')
        self.assertEqual(out, [])
        self.assertEqual(o2.call_count, 1)
        self.assertEqual(o2.call_args.kwargs.get('outcome'), 'failure')

    def test_tape_half_open_non_owner_skips_provider(self):
        from market_data import vnbroker_adapter as va

        self._open(provider='DNSE', domain='intraday_history', threshold=1)
        with patch.object(va, '_dnse_quote') as q:
            out = va.fetch_intraday_tape_history('VNM', '2026-12-18')
        self.assertEqual(out, [])
        q.assert_not_called()

    def test_probe_provider_empty_closes_and_no_failure(self):
        self.cfg.return_value = _cfg(threshold=1, cooldown=60)
        record_provider_outcome('DNSE', domain='default', outcome='failure', error='x', error_class='transport')
        self._expire_cooldown('DNSE', 'default')
        failed_before = self._agg_failed('DNSE')
        with patch('market_data.vnbroker_adapter._load_quote_class', return_value=MagicMock()), \
                patch('market_data.vnbroker_adapter._fetch_realtime_price_with_quote_class', return_value=None):
            res = probe_provider('DNSE', symbol='VNM')
        self.assertEqual(res['status'], 'error')
        self.assertEqual(self.r.hget(_state_key('DNSE', 'default'), 'state'), 'closed')
        self.assertEqual(self._agg_failed('DNSE'), failed_before)
        self.assertFalse(self.r.exists(_probe_key('DNSE', 'default')))


class BackfillGateTests(RedisV2Mixin, TestCase):
    def test_system_task_skips_adapter_when_probe_not_acquired(self):
        from data_ingest.tasks import backfill_intraday_tick_system

        with patch('identity_access.broker_credentials.resolve_dnse_credentials', return_value=('k', 's', 'store')), \
                patch('market_data.vnbroker_provider_health.acquire_probe', return_value=False), \
                patch('market_data.vnbroker_adapter.fetch_intraday_tape_history') as fetch:
            res = backfill_intraday_tick_system.run(symbol='VNM', trade_date='2026-12-18')
        self.assertEqual(res['status'], 'skipped_circuit')
        fetch.assert_not_called()

    def test_system_task_calls_adapter_when_acquired(self):
        from data_ingest.tasks import backfill_intraday_tick_system

        with patch('identity_access.broker_credentials.resolve_dnse_credentials', return_value=('k', 's', 'store')), \
                patch('market_data.vnbroker_provider_health.acquire_probe', return_value=True), \
                patch('market_data.vnbroker_adapter.fetch_intraday_tape_history', return_value=[]) as fetch:
            res = backfill_intraday_tick_system.run(symbol='VNM', trade_date='2026-12-18')
        self.assertEqual(res['status'], 'empty')
        fetch.assert_called_once()

    def test_user_task_skips_adapter_when_probe_not_acquired(self):
        from django.contrib.auth import get_user_model

        from data_ingest.tasks import backfill_intraday_tick_user
        from user_workspace.models import DNSECredential

        user = get_user_model().objects.create_user(username='cv2_user', password='pass')
        cred = DNSECredential(user=user)
        cred.set_client_id('api_key')
        cred.set_client_secret('api_secret')
        cred.save()

        with patch('market_data.vnbroker_provider_health.acquire_probe', return_value=False), \
                patch('market_data.vnbroker_adapter.fetch_intraday_tape_history') as fetch:
            res = backfill_intraday_tick_user.run(user_id=user.id, symbol='VNM', trade_date='2026-12-18')
        self.assertEqual(res['status'], 'skipped_circuit')
        fetch.assert_not_called()

