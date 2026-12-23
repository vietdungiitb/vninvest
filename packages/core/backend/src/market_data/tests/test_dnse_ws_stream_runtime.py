"""Runtime tests: leader lock, bridge group, watchdog/reconnect/cap/gap/kill-switch."""
import json
import time
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase

from market_data.dnse_ws_stream import (
    BRIDGE_GROUP,
    DNSEWSService,
    HEARTBEAT_KEY,
    LAST_FRAME_AGE_KEY,
    LEADER_KEY,
    LeaderLock,
    StreamWriter,
    bridge_consume_once,
    ensure_consumer_group,
)


class FakeRedis:
    """Minimal in-memory fake for Redis ops used by dnse_ws_stream."""

    def __init__(self):
        self.kv = {}
        self.hashes = {}
        self.streams = {}  # key -> list[(id, {field:value})]
        self.groups = {}   # (key, group) -> {last_delivered_id, pending: {id: (consumer, ts)}}
        self._seq = 0

    # basic
    def set(self, key, value, nx=False, ex=None, px=None):
        if nx and key in self.kv:
            return False
        self.kv[key] = value
        return True

    def get(self, key):
        return self.kv.get(key)

    def incr(self, key):
        v = int(self.kv.get(key) or 0) + 1
        self.kv[key] = v
        return v

    def incrby(self, key, amount):
        v = int(self.kv.get(key) or 0) + int(amount)
        self.kv[key] = v
        return v

    def expire(self, key, ttl):
        return True

    def delete(self, *keys):
        n = 0
        for k in keys:
            if k in self.kv:
                del self.kv[k]; n += 1
        return n

    def scan_iter(self, match='*', count=100):
        import fnmatch
        for k in list(self.streams.keys()):
            if fnmatch.fnmatch(k, match):
                yield k

    def info(self, section=None):
        return {'used_memory': 10 * 1024 * 1024}

    # lua eval (only our two scripts)
    def eval(self, script, numkeys, *keys_and_args):
        keys = list(keys_and_args[:numkeys])
        args = list(keys_and_args[numkeys:])
        if 'PEXPIRE' in script:
            key, token, px = keys[0], args[0], args[1]
            if self.kv.get(key) == token:
                return 1
            return 0
        if 'DEL' in script:
            key, token = keys[0], args[0]
            if self.kv.get(key) == token:
                del self.kv[key]
                return 1
            return 0
        raise NotImplementedError('unknown lua')

    # streams
    def xadd(self, key, fields, maxlen=None, approximate=False):
        self._seq += 1
        entry_id = f"1-{self._seq}"
        self.streams.setdefault(key, []).append((entry_id, dict(fields)))
        if maxlen is not None:
            # exact trim
            while len(self.streams[key]) > maxlen:
                self.streams[key].pop(0)
        return entry_id

    def hset(self, key, mapping=None, **kwargs):
        self.hashes.setdefault(key, {}).update(mapping or {})

    def xgroup_create(self, key, group, id='0', mkstream=False):
        if mkstream:
            self.streams.setdefault(key, [])
        k = (key, group)
        if k in self.groups:
            raise Exception('BUSYGROUP Consumer Group name already exists')
        self.groups[k] = {'last': '0-0', 'pending': {}}  # pending: entry_id -> (consumer, delivered_ts)

    def xreadgroup(self, group, consumer, streams, count=None, block=None):
        # streams is dict {key: '>'} or list of (key,id)
        out = []
        items = streams.items() if isinstance(streams, dict) else streams
        for key, start in items:
            if start != '>':
                continue
            g = self.groups.get((key, group))
            if not g:
                continue
            last = g['last']
            entries = []
            for entry_id, fields in self.streams.get(key, []):
                if self._id_gt(entry_id, last):
                    entries.append((entry_id, fields))
                    g['pending'][entry_id] = (consumer, time.time())
                    g['last'] = entry_id
                    if count and len(entries) >= count:
                        break
            if entries:
                out.append((key, entries))
        return out

    def xack(self, key, group, *ids):
        g = self.groups.get((key, group))
        if not g:
            return 0
        n = 0
        for i in ids:
            if i in g['pending']:
                del g['pending'][i]
                n += 1
        return n

    def xautoclaim(self, key, group, consumer, min_idle_time=0, start_id='0-0', count=100):
        g = self.groups.get((key, group))
        if not g:
            return ('0-0', [], [])
        now = time.time()
        claimed = []
        for entry_id, (owner, delivered_ts) in list(g['pending'].items()):
            idle_ms = (now - delivered_ts) * 1000
            if owner != consumer and idle_ms >= min_idle_time:
                g['pending'][entry_id] = (consumer, now)
                # find fields
                fields = None
                for eid, f in self.streams.get(key, []):
                    if eid == entry_id:
                        fields = f; break
                if fields is not None:
                    claimed.append((entry_id, fields))
                if len(claimed) >= count:
                    break
        return ('0-0', claimed, [])

    def xpending_range(self, key, group, min='-', max='+', count=100):
        g = self.groups.get((key, group))
        if not g:
            return []
        now = time.time()
        out = []
        for entry_id, (owner, delivered_ts) in g['pending'].items():
            out.append({'message_id': entry_id, 'consumer': owner, 'time_since_delivered': int((now - delivered_ts) * 1000)})
        return out[:count]

    def xclaim(self, key, group, consumer, min_idle_time, message_ids):
        g = self.groups.get((key, group))
        if not g:
            return []
        now = time.time()
        claimed = []
        for entry_id in message_ids:
            if entry_id in g['pending']:
                g['pending'][entry_id] = (consumer, now)
                for eid, f in self.streams.get(key, []):
                    if eid == entry_id:
                        claimed.append((entry_id, f)); break
        return claimed

    @staticmethod
    def _id_gt(a, b):
        def parse(x):
            s = x.decode() if isinstance(x, (bytes, bytearray)) else str(x)
            parts = s.split('-')
            return (int(parts[0]), int(parts[1]) if len(parts) > 1 else 0)
        return parse(a) > parse(b)

class LeaderLockTests(SimpleTestCase):
    def test_acquire_renew_release_and_fencing(self):
        r = FakeRedis()
        l1 = LeaderLock(redis=r, ttl_seconds=30)
        self.assertTrue(l1.acquire())
        self.assertEqual(l1.fence, 1)
        self.assertTrue(l1.renew())
        # second contender cannot acquire
        l2 = LeaderLock(redis=r, ttl_seconds=30)
        self.assertFalse(l2.acquire())
        # release then other can acquire with new fence
        l1.release()
        self.assertTrue(l2.acquire())
        self.assertEqual(l2.fence, 2)

    def test_renew_fails_when_token_mismatch(self):
        r = FakeRedis()
        l1 = LeaderLock(redis=r, ttl_seconds=30)
        self.assertTrue(l1.acquire())
        # simulate takeover
        r.set(LEADER_KEY, 'someone-else')
        self.assertFalse(l1.renew())


class BridgeConsumerGroupTests(SimpleTestCase):
    def test_ensure_group_mkstream_idempotent(self):
        r = FakeRedis()
        ensure_consumer_group(r, 'vninvest:ticks:VNM', BRIDGE_GROUP)
        ensure_consumer_group(r, 'vninvest:ticks:VNM', BRIDGE_GROUP)  # BUSYGROUP ok
        self.assertIn(('vninvest:ticks:VNM', BRIDGE_GROUP), r.groups)

    def test_xreadgroup_ack_after_upsert(self):
        r = FakeRedis()
        # seed stream entry
        entry_id = r.xadd('vninvest:ticks:VNM', {
            'symbol': 'VNM', 'timestamp': '2026-12-21T09:00:01+07:00', 'time': '09:00:01',
            'price': '85000', 'volume': '100', 'side': 'buy', 'match_type': 'NormalMatch',
            'source': 'dnse_ws', 'leader_fence': '1',
        }, maxlen=500)
        ensure_consumer_group(r, 'vninvest:ticks:VNM', BRIDGE_GROUP)

        upserted = []
        with patch('market_data.dnse_ws_stream._upsert_tick_rows', side_effect=lambda rows: (upserted.extend(rows) or len(rows))):
            stats = bridge_consume_once(r, consumer='c1', block_ms=0, stream_keys=['vninvest:ticks:VNM'])

        self.assertEqual(stats['read'], 1)
        self.assertEqual(stats['upserted'], 1)
        self.assertEqual(stats['acked'], 1)
        self.assertEqual(len(upserted), 1)
        self.assertEqual(upserted[0]['dedup_key'], f'ws:VNM:{entry_id}')
        self.assertEqual(upserted[0]['source'], 'dnse_ws')
        # pending cleared by ack
        g = r.groups[('vninvest:ticks:VNM', BRIDGE_GROUP)]
        self.assertEqual(g['pending'], {})

    def test_xautoclaim_pending_from_dead_consumer(self):
        r = FakeRedis()
        entry_id = r.xadd('vninvest:ticks:VNM', {
            'symbol': 'VNM', 'timestamp': '2026-12-21T09:00:01+07:00', 'time': '09:00:01',
            'price': '85000', 'volume': '100', 'side': 'buy', 'match_type': 'NormalMatch',
            'source': 'dnse_ws', 'leader_fence': '1',
        }, maxlen=500)
        ensure_consumer_group(r, 'vninvest:ticks:VNM', BRIDGE_GROUP)
        # simulate dead consumer: read but do not ack
        r.xreadgroup(BRIDGE_GROUP, 'dead-consumer', {'vninvest:ticks:VNM': '>'}, count=10)
        g = r.groups[('vninvest:ticks:VNM', BRIDGE_GROUP)]
        self.assertIn(entry_id, g['pending'])
        # make pending old
        g['pending'][entry_id] = ('dead-consumer', time.time() - 999)

        upserted = []
        with patch('market_data.dnse_ws_stream._upsert_tick_rows', side_effect=lambda rows: (upserted.extend(rows) or len(rows))):
            stats = bridge_consume_once(r, consumer='c2', block_ms=0, claim_idle_ms=1000, stream_keys=['vninvest:ticks:VNM'])

        self.assertEqual(stats['claimed'], 1)
        self.assertEqual(stats['upserted'], 1)
        self.assertEqual(upserted[0]['dedup_key'], f'ws:VNM:{entry_id}')
        self.assertEqual(g['pending'], {})

    def test_rest_source_uses_rest_prefixed_key(self):
        # B4 #4: REST tick in stream uses rest: prefix
        r = FakeRedis()
        r.xadd('vninvest:ticks:VNM', {
            'symbol': 'VNM', 'timestamp': '2026-12-21T09:00:01+07:00', 'time': '09:00:01',
            'price': '85000', 'volume': '100', 'side': 'buy', 'match_type': 'NormalMatch',
            'source': 'rest',
        }, maxlen=500)
        ensure_consumer_group(r, 'vninvest:ticks:VNM', BRIDGE_GROUP)
        upserted = []
        with patch('market_data.dnse_ws_stream._upsert_tick_rows', side_effect=lambda rows: (upserted.extend(rows) or len(rows))):
            bridge_consume_once(r, consumer='c1', block_ms=0, stream_keys=['vninvest:ticks:VNM'])
        self.assertEqual(len(upserted), 1)
        self.assertTrue(upserted[0]['dedup_key'].startswith('rest:'))

    def test_two_symbols_same_entry_id_both_upserted(self):
        # B4 #1: 2 symbol cùng entry ID cùng ms -> cả hai vào DB
        # Simulate by crafting two streams with same entry id via direct pending injection
        r = FakeRedis()
        # FakeRedis generates unique ids; force same id by manual insert
        same_id = '1766123456789-0'
        r.streams['vninvest:ticks:VNM'] = [(same_id, {
            'symbol': 'VNM', 'timestamp': '2026-12-21T09:00:01+07:00', 'time': '09:00:01',
            'price': '85000', 'volume': '100', 'side': 'buy', 'match_type': 'NormalMatch',
            'source': 'dnse_ws', 'leader_fence': '1',
        })]
        r.streams['vninvest:ticks:VCB'] = [(same_id, {
            'symbol': 'VCB', 'timestamp': '2026-12-21T09:00:01+07:00', 'time': '09:00:01',
            'price': '90000', 'volume': '200', 'side': 'sell', 'match_type': 'NormalMatch',
            'source': 'dnse_ws', 'leader_fence': '1',
        })]
        ensure_consumer_group(r, 'vninvest:ticks:VNM', BRIDGE_GROUP)
        ensure_consumer_group(r, 'vninvest:ticks:VCB', BRIDGE_GROUP)
        upserted = []
        with patch('market_data.dnse_ws_stream._upsert_tick_rows', side_effect=lambda rows: (upserted.extend(rows) or len(rows))):
            stats = bridge_consume_once(r, consumer='c1', block_ms=0, stream_keys=['vninvest:ticks:VNM', 'vninvest:ticks:VCB'])
        self.assertEqual(stats['upserted'], 2)
        keys = {row['dedup_key'] for row in upserted}
        self.assertEqual(keys, {'ws:VNM:1766123456789-0', 'ws:VCB:1766123456789-0'})

class FakeWsClient:
    """Fake theo public API vnbroker 3.12.0: on_message kw ở factory + set_message_handler."""

    def __init__(self, messages=None, on_connect=None, on_message=None):
        self.messages = list(messages or [])
        self.connected = False
        self.subscriptions = []
        self.disconnected = False
        self.on_connect = on_connect
        self.on_message = on_message

    def set_message_handler(self, handler):
        self.on_message = handler

    def connect(self):
        self.connected = True
        if self.on_connect:
            self.on_connect(self)

    def subscribe(self, batch):
        self.subscriptions.append(list(batch))

    def poll_message(self):
        if self.messages:
            return self.messages.pop(0)
        return None

    def disconnect(self):
        self.disconnected = True


class ServiceRuntimeTests(SimpleTestCase):
    def _cfg(self, **over):
        base = {
            'enabled': True,
            'session_only': False,
            'hot_symbols': ['VNM', 'VCB'],
            'boards': ['G1'],
            'reconnect_before_hours': 7.5,
            'gap_threshold_seconds': 60,
            'gap_catchup_max_symbols': 20,
            'stream_maxlen_ticks': 500,
            'leader_lock_ttl': 30,
            'leader_renew_seconds': 10,
            'redis_memory_guard_mb': 512,
            'max_stream_keys': 200,
            'data_watchdog_seconds': 600,
            'max_symbols_per_conn': 50,
            'channels_per_symbol': 2,
            'bridge_batch': 200,
            'bridge_block_ms': 0,
            'bridge_claim_idle_ms': 30000,
            'writer_queue_max': 5000,
        }
        base.update(over)
        return base

    def test_kill_switch_disabled_no_connect(self):
        # B4/AC7: disabled => no connect, no leader acquire
        r = FakeRedis()
        factory = MagicMock()
        svc = DNSEWSService(cfg=self._cfg(enabled=False), redis=r, client_factory=factory)
        reason = svc.run_forever(max_cycles=1, max_seconds=1)
        self.assertEqual(reason, 'DNSE_WS_DISABLED')
        factory.assert_not_called()
        self.assertIsNone(r.get(LEADER_KEY))

    def test_session_closed_no_connect(self):
        # B4 #5 fail-closed: outside session => no connect
        r = FakeRedis()
        factory = MagicMock()
        # session_only true, but window is weekend
        with patch('market_data.dnse_ws_stream.ws_session_window_open', return_value=False):
            svc = DNSEWSService(cfg=self._cfg(session_only=True), redis=r, client_factory=factory)
            reason = svc.run_forever(max_cycles=1, max_seconds=1)
        self.assertEqual(reason, 'DNSE_WS_SESSION_CLOSED')
        factory.assert_not_called()

    def test_leader_lock_prevents_second_instance(self):
        r = FakeRedis()
        # first holds lock
        l1 = LeaderLock(redis=r, ttl_seconds=30)
        self.assertTrue(l1.acquire())
        factory = MagicMock()
        svc = DNSEWSService(cfg=self._cfg(), redis=r, client_factory=factory)
        reason = svc.run_forever(max_cycles=1, max_seconds=1)
        self.assertEqual(reason, 'not_leader')
        factory.assert_not_called()

    def test_reconnect_creates_new_client_and_preserves_subs(self):
        # AC5: reconnect -> new client created, subscribe count preserved
        r = FakeRedis()
        created = []

        def factory(**kw):
            c = FakeWsClient()
            created.append(c)
            return c

        svc = DNSEWSService(cfg=self._cfg(), redis=r, client_factory=factory)
        svc.leader = LeaderLock(redis=r, ttl_seconds=30)
        self.assertTrue(svc.leader.acquire())
        with patch.object(svc, '_resolve_credentials', return_value=('k', 's')):
            with patch.object(svc, '_pump_client', side_effect=['proactive_reconnect', 'proactive_reconnect']):
                r1 = svc._run_one_connection_cycle()
                r2 = svc._run_one_connection_cycle()
        self.assertEqual(r1, 'proactive_reconnect')
        self.assertEqual(r2, 'proactive_reconnect')
        self.assertGreaterEqual(len(created), 2)
        subs0 = sum(len(b) for b in created[0].subscriptions)
        subs1 = sum(len(b) for b in created[1].subscriptions)
        self.assertEqual(subs0, subs1)
        self.assertGreater(subs0, 0)

    @staticmethod
    def _ict_epoch(hour, minute, second=0):
        from datetime import datetime, timezone as dt_tz
        from zoneinfo import ZoneInfo

        dt = datetime(2026, 12, 21, hour, minute, second, tzinfo=ZoneInfo('Asia/Ho_Chi_Minh'))
        return dt.astimezone(dt_tz.utc).timestamp()

    def test_watchdog_timeout_on_no_frames(self):
        # Continuous phai dung mock clock trong pha Continuous (09:20 ICT).
        r = FakeRedis()
        created = []
        def factory(**kw):
            c = FakeWsClient(on_message=kw.get('on_message')); created.append(c); return c
        t = {'v': self._ict_epoch(9, 20)}
        def now(): return t['v']
        def sleep(s): t['v'] += 61.0  # >600s sau ~10 vong, van trong Continuous (truoc 11:30)
        svc = DNSEWSService(cfg=self._cfg(data_watchdog_seconds=600), redis=r,
                            client_factory=factory, now_fn=now, sleep_fn=sleep)
        # simulate leader already acquired (run_forever normally does this)
        svc.leader = LeaderLock(redis=r, ttl_seconds=30)
        self.assertTrue(svc.leader.acquire())
        with patch.object(svc, '_resolve_credentials', return_value=('k', 's')):
            reason = svc._run_one_connection_cycle()
        self.assertEqual(reason, 'watchdog_timeout')

    def test_phase_helper_matches_session_phase_boundaries(self):
        # Control case (L-V01): helper phai khop resolve_session_phase tai moi bien.
        # 11:30:00 va 14:30:00 thuoc CONTINUOUS (session_phase.py:61-62).
        from market_data.dnse_ws_stream import ws_continuous_trading_open
        from market_data.session_phase import CONTINUOUS, resolve_session_phase

        cases = [(8, 59, 0), (9, 0, 0), (9, 14, 59), (9, 15, 0), (11, 30, 0), (11, 30, 1),
                 (12, 59, 0), (13, 0, 0), (14, 30, 0), (14, 30, 1), (14, 59, 59), (15, 0, 0)]
        for h, m, s in cases:
            with self.subTest(clock=f'{h:02d}:{m:02d}:{s:02d}'):
                from datetime import datetime
                from zoneinfo import ZoneInfo

                dt = datetime(2026, 12, 21, h, m, s, tzinfo=ZoneInfo('Asia/Ho_Chi_Minh'))
                expected = resolve_session_phase(dt, None) == CONTINUOUS
                self.assertEqual(ws_continuous_trading_open(dt.timestamp()), expected)
                self.assertEqual(ws_continuous_trading_open(dt), expected)

    def _run_silent_phase(self, start_h, start_m, step_seconds, max_loops):
        r = FakeRedis()
        t = {'v': self._ict_epoch(start_h, start_m)}
        loops = {'n': 0}
        svc = DNSEWSService(cfg=self._cfg(data_watchdog_seconds=600), redis=r,
                            client_factory=lambda **kw: FakeWsClient(on_message=kw.get('on_message')),
                            now_fn=lambda: t['v'],
                            sleep_fn=lambda s: None)
        svc.leader = LeaderLock(redis=r, ttl_seconds=30)
        self.assertTrue(svc.leader.acquire())

        def sleep(seconds):
            t['v'] += step_seconds
            loops['n'] += 1
            if loops['n'] >= max_loops:
                svc.stop()

        svc.sleep_fn = sleep
        with patch.object(svc, '_resolve_credentials', return_value=('k', 's')):
            return svc._run_one_connection_cycle()

    def test_watchdog_skips_preopen(self):
        # B4 #1: chi assert trong pha lang (08:45 -> 08:55, truoc 09:00) — khong vuot bien.
        reason = self._run_silent_phase(8, 45, step_seconds=60, max_loops=10)
        self.assertEqual(reason, 'stopped')

    def test_watchdog_skips_lunch(self):
        # 11:45 -> 12:15 (nghi trua), khong vuot bien 13:00.
        reason = self._run_silent_phase(11, 45, step_seconds=60, max_loops=30)
        self.assertEqual(reason, 'stopped')

    def test_watchdog_skips_atc(self):
        # 14:35 -> 14:55 (ATC), khong vuot bien 15:00.
        reason = self._run_silent_phase(14, 35, step_seconds=60, max_loops=20)
        self.assertEqual(reason, 'stopped')

    def test_subscription_cap_batches_by_channel_count(self):
        r = FakeRedis()
        svc = DNSEWSService(cfg=self._cfg(hot_symbols=['A','B','C','D','E'], channels_per_symbol=2, max_symbols_per_conn=2), redis=r)
        batches = svc._subscription_batches()
        # vnbroker 3.12.0: subscribe(channels, symbols, board_id=...) — wire count = len(channels) (aliases)
        # cap splits by max_symbols_per_conn; channels are aliases (trade/quote)
        for b in batches:
            self.assertIsInstance(b, dict)
            self.assertLessEqual(len(b['symbols']), 2)
            self.assertEqual(b['channels'], ['trade_extra', 'quote'])  # te frame co side (live-fix 23/12)
        all_symbols = [s for b in batches for s in b['symbols']]
        self.assertEqual(all_symbols, ['A', 'B', 'C', 'D', 'E'])

    def test_quiet_period_renew_and_heartbeat_keep_running(self):
        # X3: a long tick-silent stretch must not stop leader renew / heartbeat metric
        r = FakeRedis()
        svc = DNSEWSService(cfg=self._cfg(), redis=r, client_factory=lambda **kw: FakeWsClient())
        svc.leader = LeaderLock(redis=r, ttl_seconds=30)
        self.assertTrue(svc.leader.acquire())
        t = {'v': 1000.0}
        renews = []
        loops = {'n': 0}
        def now():
            return t['v']
        def sleep(seconds):
            t['v'] += 1.0  # 1s per iteration, no frame ever arrives
            loops['n'] += 1
            if loops['n'] >= 30:
                svc.stop()
        svc.now_fn = now
        svc.sleep_fn = sleep
        with patch.object(svc, '_renew_or_lose', side_effect=lambda: (renews.append(1), True)[1]):
            with patch.object(svc, '_resolve_credentials', return_value=('k', 's')):
                reason = svc._run_one_connection_cycle()
        self.assertEqual(reason, 'stopped')
        # renew_every=10s over ~30s => >= 2 renews; heartbeat every 30s => key set
        self.assertGreaterEqual(len(renews), 2)
        self.assertIsNotNone(r.get(HEARTBEAT_KEY))

    def test_cycle_errors_do_not_escape_run_forever(self):
        # R2-M1: connect() raising must go to reconnect/backoff in the same task, not crash it
        r = FakeRedis()
        attempts = {'n': 0}

        class FlakyClient(FakeWsClient):
            def connect(self):
                attempts['n'] += 1
                if attempts['n'] <= 3:
                    raise OSError('network down')
                super().connect()

        t = {'v': 1000.0}
        sleeps = {'n': 0}
        svc = DNSEWSService(cfg=self._cfg(), redis=r, client_factory=lambda **kw: FlakyClient(),
                            now_fn=lambda: t['v'], sleep_fn=lambda s: None)

        def sleep(seconds):
            t['v'] += 1.0
            sleeps['n'] += 1
            if sleeps['n'] >= 6:
                svc.stop()

        svc.sleep_fn = sleep
        with patch.object(svc, '_resolve_credentials', return_value=('k', 's')):
            with patch.object(svc, '_renew_or_lose', return_value=True):
                reason = svc.run_forever()
        self.assertEqual(attempts['n'], 4)  # 3 errors survived + 1 success
        self.assertEqual(reason, 'stopped')


class GapCatchupTests(SimpleTestCase):
    def test_fetch_intraday_tape_history_raw_path_acquire_point_1_uses_catchup(self):
        # B4/AC6 X7: point 1 (inside _fetch_dnse_raw_trades, adapter:1599) must use priority=catchup.
        # Do NOT mock _fetch_dnse_raw_trades; exercise real helper so mutation at :1599 is caught.
        from market_data.vnbroker_adapter import fetch_intraday_tape_history

        acquire_calls = []
        def fake_acquire(provider, domain=None, priority='normal', timeout=0):
            acquire_calls.append({'provider': provider, 'domain': domain, 'priority': priority})
            return True

        # get_trades callable => raw path runs and hits acquire point 1
        def fake_get_trades(**kwargs):
            # return no records to stop after one page
            return ({}, {'trades': []})
        fake_q = SimpleNamespace(_market=SimpleNamespace(get_trades=fake_get_trades))

        with patch('market_data.vnbroker_adapter.acquire_provider_budget', side_effect=fake_acquire):
            with patch('market_data.vnbroker_adapter._dnse_quote', return_value=fake_q):
                with patch('market_data.vnbroker_adapter.circuit_v2_enabled', return_value=False):
                    with patch('market_data.vnbroker_adapter.is_probe_owner', return_value=False):
                        rows = fetch_intraday_tape_history('VNM', '2026-12-21', priority='catchup')

        self.assertTrue(any(c['priority'] == 'catchup' and c['domain'] == 'intraday_tape_history' for c in acquire_calls),
                        f'expected catchup acquire at point 1, got {acquire_calls}')

    def test_fetch_intraday_tape_history_df_fallback_uses_priority(self):
        # B4/AC6: point 2 (df fallback, adapter:1678) also receives priority='catchup'
        from market_data.vnbroker_adapter import fetch_intraday_tape_history

        acquire_calls = []
        def fake_acquire(provider, domain=None, priority='normal', timeout=0):
            acquire_calls.append({'provider': provider, 'domain': domain, 'priority': priority})
            return True

        fake_q = SimpleNamespace(intraday=lambda **kw: None)
        with patch('market_data.vnbroker_adapter.acquire_provider_budget', side_effect=fake_acquire):
            with patch('market_data.vnbroker_adapter._dnse_quote', return_value=fake_q):
                with patch('market_data.vnbroker_adapter._fetch_dnse_raw_trades', return_value=None):
                    with patch('market_data.vnbroker_adapter.circuit_v2_enabled', return_value=False):
                        with patch('market_data.vnbroker_adapter.is_probe_owner', return_value=False):
                            rows = fetch_intraday_tape_history('VNM', '2026-12-21', priority='catchup')

        # second acquire point (df fallback) should have been called with priority catchup
        self.assertTrue(any(c['priority'] == 'catchup' and c['domain'] == 'intraday_tape_history' for c in acquire_calls),
                        f'expected catchup acquire at point 2, got {acquire_calls}')


class SecretScrubTests(SimpleTestCase):
    def test_no_secret_value_in_source_logs(self):
        # AC8/B4: không log secret. Static check on module source for obvious leaks.
        import inspect
        import market_data.dnse_ws_stream as mod
        src = inspect.getsource(mod)
        # must not log api_secret value patterns
        self.assertNotIn("logger.info('api_secret", src.lower())
        self.assertNotIn('api_secret=%s', src)
        self.assertNotIn('api_key=%s', src)
        # resolve returns secret but never logged
        self.assertIn("resolve_dnse_credentials('realtime')", src)

class ServiceGapCatchupTests(SimpleTestCase):
    def _cfg(self, **over):
        base = {
            'enabled': True,
            'session_only': False,
            'hot_symbols': ['VNM', 'VCB'],
            'boards': ['G1'],
            'reconnect_before_hours': 7.5,
            'gap_threshold_seconds': 60,
            'gap_catchup_max_symbols': 20,
            'stream_maxlen_ticks': 500,
            'leader_lock_ttl': 30,
            'leader_renew_seconds': 10,
            'redis_memory_guard_mb': 512,
            'max_stream_keys': 200,
            'data_watchdog_seconds': 600,
            'max_symbols_per_conn': 50,
            'channels_per_symbol': 2,
            'bridge_batch': 200,
            'bridge_block_ms': 0,
            'bridge_claim_idle_ms': 30000,
            'writer_queue_max': 5000,
        }
        base.update(over)
        return base

    def test_gap_catchup_long_gap_uses_priority_catchup(self):
        r = FakeRedis()
        svc = DNSEWSService(cfg=self._cfg(gap_threshold_seconds=1), redis=r)
        svc._symbols = ['VNM']

        calls = []
        def fake_tape(symbol, trade_date, **kwargs):
            calls.append({'symbol': symbol, 'trade_date': trade_date, **kwargs})
            return []

        with patch('market_data.vnbroker_adapter.fetch_intraday_tape_history', side_effect=fake_tape):
            with patch('market_data.vnbroker_adapter._fetch_intraday_frame', return_value=(None, None)):
                out = svc._run_gap_catchup(disconnected_for=20 * 60)  # 20 min > 15 min

        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0]['priority'], 'catchup')
        self.assertEqual(calls[0]['symbol'], 'VNM')

    def test_gap_catchup_budget_exhausted_deferred(self):
        from market_data.provider_budget import ProviderBudgetExhausted
        r = FakeRedis()
        svc = DNSEWSService(cfg=self._cfg(gap_threshold_seconds=1), redis=r)
        svc._symbols = ['VNM', 'VCB']

        def boom(*a, **k):
            raise ProviderBudgetExhausted('no budget')

        with patch('market_data.vnbroker_adapter.fetch_intraday_tape_history', side_effect=boom):
            with patch('market_data.vnbroker_adapter._fetch_intraday_frame', return_value=(None, None)):
                out = svc._run_gap_catchup(disconnected_for=20 * 60)

        self.assertEqual(out['deferred'], 1)
        self.assertEqual(r.kv.get('core:1:metrics:dnse_ws:gap_catchup_pending'), '1')

    def test_short_gap_uses_fetch_intraday_frame(self):
        # K2: short gap uses _fetch_intraday_frame (has gates), not _fetch_dnse_realtime_frame
        r = FakeRedis()
        svc = DNSEWSService(cfg=self._cfg(gap_threshold_seconds=1), redis=r)
        svc._symbols = ['VNM']
        frame_calls = []
        with patch('market_data.vnbroker_adapter._fetch_intraday_frame', side_effect=lambda s, page_size=50: frame_calls.append(s) or (None, None)):
            with patch('market_data.vnbroker_adapter.fetch_intraday_tape_history') as tape:
                svc._run_gap_catchup(disconnected_for=30)  # short
        self.assertEqual(frame_calls, ['VNM'])
        tape.assert_not_called()


class BridgeAckAndRestDedupTests(SimpleTestCase):
    def test_no_ack_when_upsert_fails(self):
        # X4: DB fail => no XACK, message stays pending for XAUTOCLAIM retry
        r = FakeRedis()
        entry_id = r.xadd('vninvest:ticks:VNM', {
            'symbol': 'VNM', 'timestamp': '2026-12-21T09:00:01+07:00', 'time': '09:00:01',
            'price': '85000', 'volume': '100', 'side': 'buy', 'match_type': 'NormalMatch',
            'source': 'dnse_ws', 'leader_fence': '1',
        }, maxlen=500)
        ensure_consumer_group(r, 'vninvest:ticks:VNM', BRIDGE_GROUP)
        with patch('market_data.dnse_ws_stream._upsert_tick_rows', side_effect=RuntimeError('db down')):
            stats = bridge_consume_once(r, consumer='c1', block_ms=None, stream_keys=['vninvest:ticks:VNM'])
        self.assertEqual(stats['acked'], 0)
        g = r.groups[('vninvest:ticks:VNM', BRIDGE_GROUP)]
        self.assertIn(entry_id, g['pending'])

    def test_rest_same_tuple_same_batch_gets_distinct_seq_keys(self):
        # X8: two REST ticks same tuple in one batch must not collapse to one dedup key
        r = FakeRedis()
        fields = {
            'symbol': 'VNM', 'timestamp': '2026-12-21T09:00:01+07:00', 'time': '09:00:01',
            'price': '85000', 'volume': '100', 'side': 'buy', 'match_type': 'NormalMatch',
            'source': 'rest',
        }
        r.xadd('vninvest:ticks:VNM', fields, maxlen=500)
        r.xadd('vninvest:ticks:VNM', fields, maxlen=500)
        ensure_consumer_group(r, 'vninvest:ticks:VNM', BRIDGE_GROUP)
        upserted = []
        with patch('market_data.dnse_ws_stream._upsert_tick_rows', side_effect=lambda rows: (upserted.extend(rows) or len(rows))):
            stats = bridge_consume_once(r, consumer='c1', block_ms=None, stream_keys=['vninvest:ticks:VNM'])
        self.assertEqual(stats['upserted'], 2)
        keys = [row['dedup_key'] for row in upserted]
        self.assertEqual(len(keys), 2)
        self.assertNotEqual(keys[0], keys[1])
        self.assertTrue(all(k.startswith('rest:') for k in keys))
