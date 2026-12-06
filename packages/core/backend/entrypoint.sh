#!/bin/sh
# packages/core/backend/entrypoint.sh
# SM-P0.4: Production entrypoint for vninvest-core services.
# Usage: CMD ["api" | "worker" | "beat"]
#
# Container images are immutable — no runtime pip install, no source mounts.
set -eu

ROLE="${1:-api}"
cd /app
export PYTHONPATH=/app/src

echo "[entrypoint] Role: ${ROLE}"

# Shared pre-flight: run DB migrations on api startup only
if [ "${ROLE}" = "api" ]; then
    echo "[entrypoint] Running database migrations..."
    python src/manage.py migrate --noinput

    echo "[entrypoint] Collecting static files..."
    # KHÔNG dùng `|| true`: lỗi collectstatic khiến admin giao diện mất CSS/JS
    # và container vẫn báo healthy — admin lúc đó giao diện vỡ mà không ai biết.
    # `collectstatic` là bước bắt buộc để phục vụ `/static/`, nên thất bại thì
    # phải dừng khởi động. (`migrate` ở trên cũng vậy.)
    python src/manage.py collectstatic --noinput --clear

    echo "[entrypoint] Repairing beat schedule (re-enable 4 critical jobs)..."
    python src/manage.py repair_beat_schedule || echo "[entrypoint] WARN: repair_beat_schedule failed, continuing"
fi

case "${ROLE}" in
  api)
    # D-PERF-01: HTTP :8100 via gunicorn WSGI (gthread) for parallel sync requests;
    # Daphne chi giu :8101 cho WebSocket. Channel layer Redis van share groups.
    echo "[entrypoint] Starting daphne WS (port ${CORE_WS_PORT:-8101})..."
    daphne --bind 0.0.0.0 --port "${CORE_WS_PORT:-8101}" vninvest_core.asgi:application &
    WS_PID=$!
    echo "[entrypoint] Starting gunicorn HTTP (port ${CORE_API_PORT:-8100})..."
    gunicorn vninvest_core.wsgi:application \
      --bind "0.0.0.0:${CORE_API_PORT:-8100}" \
      --worker-class gthread \
      --workers "${CORE_GUNICORN_WORKERS:-2}" \
      --threads "${CORE_GUNICORN_THREADS:-8}" \
      --timeout "${CORE_GUNICORN_TIMEOUT:-120}" \
      --graceful-timeout 20 \
      --keep-alive 5 &
    API_PID=$!
    _term() { kill -TERM "$WS_PID" "$API_PID" 2>/dev/null; wait 2>/dev/null; exit 0; }
    trap _term TERM INT
    while kill -0 "$WS_PID" 2>/dev/null && kill -0 "$API_PID" 2>/dev/null; do sleep 5; done
    kill -TERM "$WS_PID" "$API_PID" 2>/dev/null
    wait 2>/dev/null
    exit 1
    ;;
  worker)
    WORKER_QUEUES="${CELERY_QUEUES:-celery}"
    WORKER_CONCURRENCY="${CELERY_CONCURRENCY:-2}"
    WORKER_POOL="${CELERY_POOL:-prefork}"
    # Slice E (QueueRecovery): recycle worker chống leak/OOM tích lũy ở job marathon
    # (deep-history/pre5y ăn RAM theo thời gian). 0 = tắt recycle (giữ hành vi cũ).
    WORKER_MAX_TASKS="${CELERY_MAX_TASKS_PER_CHILD:-0}"
    echo "[entrypoint] Starting Celery worker on queue(s): ${WORKER_QUEUES} (max-tasks-per-child: ${WORKER_MAX_TASKS})..."
    # shellcheck disable=SC2086
    if [ "${WORKER_MAX_TASKS}" -gt 0 ] 2>/dev/null; then
      exec celery -A vninvest_core worker --loglevel="${CELERY_LOG_LEVEL:-INFO}" --pool="${WORKER_POOL}" --concurrency="${WORKER_CONCURRENCY}" --queues="${WORKER_QUEUES}" --max-tasks-per-child="${WORKER_MAX_TASKS}" --without-heartbeat --without-gossip --without-mingle
    else
      exec celery -A vninvest_core worker --loglevel="${CELERY_LOG_LEVEL:-INFO}" --pool="${WORKER_POOL}" --concurrency="${WORKER_CONCURRENCY}" --queues="${WORKER_QUEUES}" --without-heartbeat --without-gossip --without-mingle
    fi
    ;;
  beat)
    echo "[entrypoint] Repairing beat schedule (re-enable 4 critical jobs)..."
    python src/manage.py repair_beat_schedule || echo "[entrypoint] WARN: repair_beat_schedule failed, continuing"
    echo "[entrypoint] Starting Celery beat..."
    exec celery -A vninvest_core beat \
        --loglevel="${CELERY_LOG_LEVEL:-INFO}" \
        --scheduler django_celery_beat.schedulers:DatabaseScheduler
    ;;
  *)
    echo "[entrypoint] ERROR: Unknown role '${ROLE}'. Must be one of: api | worker | beat"
    exit 1
    ;;
esac
