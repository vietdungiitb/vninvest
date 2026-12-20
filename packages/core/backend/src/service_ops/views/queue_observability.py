from vninvest_core.api_envelope import envelope_response

from ..envelope import envelope
from .dataops_base import *
from service_ops.queue_observability import build_queue_observability_summary


class QueueObservabilityResponseSerializer(serializers.Serializer):
    updated_at = serializers.DateTimeField()
    queues = serializers.ListField(child=serializers.JSONField())
    budget = serializers.ListField(child=serializers.JSONField())
    circuits = serializers.ListField(child=serializers.JSONField())
    ws = serializers.JSONField()
    sampler_heartbeat = serializers.FloatField(allow_null=True)
    sampler_age_seconds = serializers.FloatField(allow_null=True)
    sampler_stale = serializers.BooleanField()


@extend_schema(
    summary='Queue/budget/circuit observability (S9)',
    responses={200: envelope_response(QueueObservabilityResponseSerializer)},
)
class DataOpsQueueObservabilityView(SOCBaseView):
    """GET S9 queue observability summary."""

    def get(self, request):
        return envelope(build_queue_observability_summary())
