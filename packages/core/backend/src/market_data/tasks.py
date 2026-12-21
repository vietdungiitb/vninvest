"""Celery tasks cho DNSE WS realtime (S3)."""
from __future__ import annotations

import logging
import socket
import os

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task(name='market_data.tasks.run_dnse_ws_stream_task', bind=True, ignore_result=True)
def run_dnse_ws_stream_task(self, max_cycles: int | None = None, max_seconds: float | None = None):
    """Long-running WS leader task (queue realtime_stream).

    - Acquire leader lock (fence). Non-leader exits immediately.
    - Runs until session close / lock lost / disabled / max_cycles|max_seconds.
    """
    from market_data.dnse_ws_stream import DNSEWSService, _redis_client, load_dnse_ws_config

    cfg = load_dnse_ws_config()
    r = _redis_client()
    svc = DNSEWSService(cfg=cfg, redis=r)
    logger.info('dnse_ws task start worker=%s pid=%s', socket.gethostname(), os.getpid())
    reason = svc.run_forever(max_cycles=max_cycles, max_seconds=max_seconds)
    logger.info('dnse_ws task end reason=%s', reason)
    return {'status': 'ok', 'reason': reason, 'at': timezone.now().isoformat()}


@shared_task(name='market_data.tasks.bridge_dnse_ws_ticks', bind=True, ignore_result=True)
def bridge_dnse_ws_ticks(self, max_cycles: int = 1):
    """Bridge Redis Streams -> IntradayTick (queue realtime_prefetch).

    Consumer group + XACK sau ghi + XAUTOCLAIM pending (B4 #3).
    """
    from market_data.dnse_ws_stream import _redis_client, bridge_consume_once, load_dnse_ws_config

    cfg = load_dnse_ws_config()
    r = _redis_client()
    total = {'read': 0, 'claimed': 0, 'upserted': 0, 'acked': 0, 'skipped': 0, 'dead_letter': 0, 'cycles': 0}
    for _ in range(max(1, int(max_cycles))):
        stats = bridge_consume_once(
            r,
            count=int(cfg.get('bridge_batch') or 200),
            block_ms=int(cfg.get('bridge_block_ms') or 1000),
            claim_idle_ms=int(cfg.get('bridge_claim_idle_ms') or 30000),
        )
        total['cycles'] += 1
        for k in ('read', 'claimed', 'upserted', 'acked', 'skipped', 'dead_letter'):
            total[k] += int(stats.get(k) or 0)
        # if nothing pending/new, stop early
        if stats.get('read', 0) == 0 and stats.get('claimed', 0) == 0:
            break
    return {'status': 'ok', **total, 'at': timezone.now().isoformat()}
