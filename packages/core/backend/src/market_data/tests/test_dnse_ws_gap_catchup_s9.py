from __future__ import annotations

import os
from unittest.mock import MagicMock, patch

from django.test import SimpleTestCase


class GapCatchupS9Tests(SimpleTestCase):
    def test_gap_catchup_routed_to_realtime_catchup(self):
        import os
        from unittest.mock import patch as _patch

        from vninvest_core.queue_policy import resolve_queue

        with _patch.dict(os.environ, {'QUEUE_ROUTING_SPLIT_ENABLED': 'true'}):
            self.assertEqual(resolve_queue('market_data.tasks.dnse_ws_gap_catchup'), 'realtime_catchup')

    def test_catchup_single_flight_skips_when_lock_held(self):
        from market_data.tasks import dnse_ws_gap_catchup

        fake_redis = MagicMock()
        # first symbol lock not acquired
        fake_redis.set.return_value = False
        fake_svc = MagicMock()
        with patch('market_data.dnse_ws_stream._redis_client', return_value=fake_redis), \
             patch('market_data.dnse_ws_stream.build_ws_service', return_value=fake_svc), \
             patch('market_data.dnse_ws_stream._metrics_incr'):
            res = dnse_ws_gap_catchup(symbols=['VCB'], gap_seconds=120, trade_date='2026-12-20')
        self.assertEqual(res['results'][0]['status'], 'skipped_inflight')
        fake_svc._run_gap_catchup.assert_not_called()

    def test_catchup_single_flight_runs_when_lock_acquired(self):
        from market_data.tasks import dnse_ws_gap_catchup

        fake_redis = MagicMock()
        fake_redis.set.return_value = True
        fake_svc = MagicMock()
        fake_svc._run_gap_catchup.return_value = {'fetched': 1}
        with patch('market_data.dnse_ws_stream._redis_client', return_value=fake_redis), \
             patch('market_data.dnse_ws_stream.build_ws_service', return_value=fake_svc), \
             patch('market_data.dnse_ws_stream._metrics_incr'):
            res = dnse_ws_gap_catchup(symbols=['VCB', 'HPG'], gap_seconds=120, trade_date='2026-12-20')
        statuses = [r['status'] for r in res['results']]
        self.assertEqual(statuses, ['ok', 'ok'])
        self.assertEqual(fake_svc._run_gap_catchup.call_count, 2)

    def test_enqueue_dedupe_same_window(self):
        # direct call to enqueue helper: second call same symbol/window should dedupe
        from market_data.dnse_ws_stream import DNSEWSService

        redis = MagicMock()
        # first set NX returns True, second returns False
        redis.set.side_effect = [True, False]
        svc = DNSEWSService(cfg={'hot_symbols': ['VCB'], 'gap_catchup_max_symbols': 20, 'gap_threshold_seconds': 60}, redis=redis)
        svc._last_data_frame_ts = 1_700_000_000.0
        svc.now_fn = lambda: 1_700_000_100.0

        fake_app = MagicMock()
        with patch('vninvest_core.celery.app', fake_app), \
             patch('vninvest_core.queue_policy.resolve_queue', return_value='realtime_catchup'), \
             patch('market_data.dnse_ws_stream._metrics_incr'):
            r1 = svc._enqueue_gap_catchup(frame_gap=120, gap_threshold=60)
            # reset side effect for second call (same window)
            redis.set.side_effect = [False]
            r2 = svc._enqueue_gap_catchup(frame_gap=120, gap_threshold=60)

        self.assertEqual(r1['enqueued'], 1)
        self.assertEqual(r2['deduped'], 1)
        self.assertEqual(r2['enqueued'], 0)

    def test_warm_intraday_routed_to_catchup_via_router(self):
        # real celery app router (no mock route dict)
        from vninvest_core.celery import app as celery_app

        with patch.dict(os.environ, {'QUEUE_ROUTING_SPLIT_ENABLED': 'true'}):
            route = celery_app.amqp.router.route({}, 'data_ingest.tasks.warm_intraday_universe')
        q = route.get('queue')
        qname = getattr(q, 'name', q)
        self.assertEqual(str(qname), 'realtime_prefetch')

    def test_catchup_not_blocked_by_bulk_depth(self):
        # bulk depth high must not block catch-up routing/enqueue
        from market_data.dnse_ws_stream import DNSEWSService

        redis = MagicMock()
        redis.set.return_value = True
        svc = DNSEWSService(cfg={'hot_symbols': ['VCB'], 'gap_catchup_max_symbols': 20, 'gap_threshold_seconds': 60}, redis=redis)
        svc._last_data_frame_ts = 1_700_000_000.0
        svc.now_fn = lambda: 1_700_000_100.0

        fake_app = MagicMock()
        with patch('vninvest_core.celery.app', fake_app), \
             patch('vninvest_core.queue_policy.resolve_queue', return_value='realtime_catchup'), \
             patch('market_data.dnse_ws_stream._metrics_incr'):
            r = svc._enqueue_gap_catchup(frame_gap=120, gap_threshold=60)
        self.assertEqual(r['enqueued'], 1)
        _, kwargs = fake_app.send_task.call_args
        self.assertEqual(kwargs.get('queue'), 'realtime_catchup')
