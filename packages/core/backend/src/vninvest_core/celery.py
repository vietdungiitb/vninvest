"""Celery application for vninvest_core."""
import os
import socket

# Prevent socket blocking operations from hanging indefinitely
socket.setdefaulttimeout(60.0)

import logging

from celery import Celery
from celery.beat import PersistentScheduler
from celery.signals import before_task_publish

from vninvest_core.queue_policy import CELERY_TASK_QUEUES

logger = logging.getLogger(__name__)


class BackpressureBeatScheduler(PersistentScheduler):
    """Beat scheduler that actually skips dispatch when bulk queue is over depth.

    Celery 5.7 Signal.send swallows receiver exceptions (returns them as
    responses) and AMQP._create_task_sender ignores before_task_publish
    responses, so raising Ignore in the signal handler cannot cancel publish.
    Enforcement for beat therefore lives here, before task.apply_async.
    """

    def apply_async(self, entry, producer=None, advance=True, **kwargs):
        try:
            from service_ops.backpressure import should_defer_bulk_enqueue
            from vninvest_core.queue_policy import resolve_queue

            queue_name = str(
                (entry.options or {}).get('queue')
                or resolve_queue(entry.task, default='celery')
            )
            defer, depth, reason = should_defer_bulk_enqueue(queue_name)
            if defer:
                logger.warning(
                    's9_backpressure: beat skip task=%s queue=%s depth=%s reason=%s',
                    entry.task, queue_name, depth, reason,
                )
                from celery.exceptions import Ignore

                raise Ignore()
        except Exception as exc:
            from celery.exceptions import Ignore

            if isinstance(exc, Ignore):
                raise
            logger.debug('beat backpressure check failed', exc_info=True)
        return super().apply_async(entry, producer=producer, advance=advance, **kwargs)

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'vninvest_core.settings')

app = Celery('vninvest_core')
app.config_from_object('django.conf:settings', namespace='CELERY')

app.autodiscover_tasks()

app.conf.beat_scheduler = 'vninvest_core.celery.BackpressureBeatScheduler'

app.conf.task_queues = CELERY_TASK_QUEUES

# Default queue
app.conf.task_default_queue = 'celery'


@before_task_publish.connect
def _s9_backpressure_guard(sender=None, headers=None, body=None, routing_key=None, properties=None, **kwargs):
    """S9: log/metric signal when target bulk queue is over depth threshold.

    NOTE: Celery 5.7 Signal.send swallows receiver exceptions, so raise Ignore
    here does NOT cancel publish (verified against celery/app/amqp.py
    _create_task_sender). Real beat enforcement is BackpressureBeatScheduler;
    interactive enforcement is guarded_enqueue. No self-reenqueue. Fail-open.
    """
    try:
        from service_ops.backpressure import should_defer_bulk_enqueue

        hdrs = headers or {}
        task_name = str(hdrs.get('task') or sender or '')
        # Celery may pass declared queue via routing_key / delivery_info; prefer explicit header queue
        queue_name = str(routing_key or hdrs.get('queue') or '')
        if not queue_name:
            # try to resolve from task name (best-effort)
            try:
                from vninvest_core.queue_policy import resolve_queue

                queue_name = resolve_queue(task_name, default='celery')
            except Exception:
                queue_name = 'celery'
        defer, depth, reason = should_defer_bulk_enqueue(queue_name)
        if defer:
            import logging

            logging.getLogger(__name__).warning(
                's9_backpressure: defer publish task=%s queue=%s depth=%s reason=%s',
                task_name,
                queue_name,
                depth,
                reason,
            )
            from celery.exceptions import Ignore

            raise Ignore()
    except Exception as exc:
        # Never block publish on guard failure (fail-open) except intentional Ignore
        try:
            from celery.exceptions import Ignore

            if isinstance(exc, Ignore):
                raise
        except ImportError:
            pass
        # swallow other errors
        return
