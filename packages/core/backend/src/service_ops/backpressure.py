from __future__ import annotations

import logging
from typing import Any

from django.conf import settings

logger = logging.getLogger(__name__)

# S9: only guard new enqueue into bulk lanes; do not touch manual_on_demand backlog.
BULK_GUARD_QUEUES = {'backfill_bulk', 'enrichment_offhours', 'enrichment_eod'}
REALTIME_OVER_ALERT_QUEUES = {'realtime_catchup', 'realtime_stream', 'realtime_prefetch', 'realtime_scheduler'}


def _max_depth() -> int:
    try:
        return int(getattr(settings, 'BULK_QUEUE_MAX_DEPTH', 1000) or 1000)
    except Exception:
        return 1000


def _redis_client():
    import redis as redis_module

    broker_url = getattr(settings, 'CELERY_BROKER_URL', None) or getattr(settings, 'REDIS_URL', None)
    if not broker_url:
        return None
    return redis_module.from_url(broker_url, socket_connect_timeout=2, socket_timeout=2)


def _incr_metric(name: str) -> None:
    try:
        client = _redis_client()
        if client is None:
            return
        client.incr(name)
    except Exception:
        logger.debug('backpressure metric incr failed metric=%s', name, exc_info=True)


def _get_depth(queue_name: str) -> int | None:
    try:
        from service_ops.tasks import _get_redis_queue_depth

        return _get_redis_queue_depth(queue_name)
    except Exception as exc:
        logger.warning('backpressure depth read failed queue=%s: %s', queue_name, exc)
        _incr_metric('core:1:metrics:queue:depth_error')
        return None


def should_defer_bulk_enqueue(queue_name: str, max_depth: int | None = None) -> tuple[bool, int | None, str | None]:
    """Return (defer, depth, reason). Fail-open on depth error."""
    queue = str(queue_name or '')
    limit = _max_depth() if max_depth is None else int(max_depth)
    depth = _get_depth(queue)
    if depth is None:
        # fail-open, but metric already counted by helper
        return False, None, 'depth_error'
    if queue in REALTIME_OVER_ALERT_QUEUES:
        if depth > limit:
            _incr_metric(f'core:1:metrics:queue:realtime_over:{queue}')
        return False, depth, None
    if queue not in BULK_GUARD_QUEUES:
        return False, depth, None
    if depth > limit:
        _incr_metric(f'core:1:metrics:queue:deferred:{queue}')
        return True, depth, 'over_depth'
    return False, depth, None


def guarded_enqueue(
    task_name: str,
    *,
    queue: str | None = None,
    kwargs: dict[str, Any] | None = None,
    args: list[Any] | tuple[Any, ...] | None = None,
    max_depth: int | None = None,
    countdown: int | None = None,
) -> dict[str, Any]:
    """Enqueue via Celery app only when not deferred by bulk backpressure.

    Returns a structured result; callers must not silently treat deferred as enqueued.
    """
    from vninvest_core.celery import app as celery_app
    from vninvest_core.queue_policy import resolve_queue

    resolved_queue = resolve_queue(task_name, default=queue or 'celery')
    defer, depth, reason = should_defer_bulk_enqueue(resolved_queue, max_depth=max_depth)
    if defer:
        logger.warning(
            'backpressure deferred enqueue task=%s queue=%s depth=%s limit=%s',
            task_name,
            resolved_queue,
            depth,
            _max_depth() if max_depth is None else max_depth,
        )
        return {
            'enqueued': False,
            'deferred': True,
            'queue': resolved_queue,
            'depth': depth,
            'reason': reason,
        }

    send_kwargs: dict[str, Any] = {'kwargs': kwargs or {}, 'queue': resolved_queue}
    if args is not None:
        send_kwargs['args'] = list(args)
    if countdown is not None:
        send_kwargs['countdown'] = countdown
    try:
        result = celery_app.send_task(task_name, **send_kwargs)
    except Exception as exc:
        # Beat-publish signal may Ignore concurrently (depth raced past threshold after
        # our check) — interactive callers must see a deferred result, never Ignore.
        from celery.exceptions import Ignore

        if isinstance(exc, Ignore):
            logger.warning(
                'backpressure publish ignored task=%s queue=%s depth=%s',
                task_name, resolved_queue, depth,
            )
            return {
                'enqueued': False,
                'deferred': True,
                'queue': resolved_queue,
                'depth': depth,
                'reason': 'publish_ignored',
            }
        raise
    return {
        'enqueued': True,
        'deferred': False,
        'queue': resolved_queue,
        'depth': depth,
        'task_id': str(getattr(result, 'id', '') or ''),
    }
