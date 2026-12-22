"""B2.3: SOC Broker domain views — system broker registry + system credentials ops.

GET /api/soc/broker/config/ — current config (defaults khi chưa có)
POST /api/soc/broker/config/apply/ — validate + lưu version mới + audit
POST /api/soc/broker/config/preview/ — diff before/after + validation errors
GET /api/soc/broker/audit/ — ConfigChangeAudit của service broker_config
GET /api/soc/broker/health/ — registry state + credential status (không secret)
GET /api/soc/broker/credentials/ — system credentials (masked preview)
POST /api/soc/broker/credentials/ — tạo/cập nhật (staff-only, có audit)
DELETE /api/soc/broker/credentials/<provider>/ — xóa (có audit)
POST /api/soc/broker/test-connection/ — enqueue test job hệ thống

Tất cả kế thừa SOCBaseView = [IsAuthenticated, IsAdminUser] (views/base.py:99-102).
"""
from __future__ import annotations

import csv
import logging
import uuid
from datetime import timedelta

from django.db.models import Count
from django.http import StreamingHttpResponse
from django.utils import timezone
from drf_spectacular.openapi import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response

from vninvest_core.api_envelope import envelope_response
from vninvest_core.client_ip import get_client_ip

from ..domain_configs.broker import (
    BROKER_CONFIG_SERVICE_KEY,
    SUPPORTED_BROKER_PROVIDERS,
    VALID_PURPOSES,
    BrokerSystemConfig,
    get_default_broker_system_config,
)
from ..envelope import envelope
from ..models import ConfigChangeAudit, ServiceConfig, ServiceDefinition
from .base import SOCBaseView
from .mixins import ConfigApplyMixin

logger = logging.getLogger(__name__)

# Wave 4 (mbw4) — B4.1/B4.2.
#: Credential qua han sau 30 ngay khong xac minh (O-3: derived, khong migration).
CREDENTIAL_STALE_DAYS = 30
#: Cua so lane metrics (giờ).
LANE_WINDOW_HOURS = 24
#: Queue mac dinh cua Celery — broker sync `.delay()` ha xuong day (khong route rieng).
BROKER_SHARED_QUEUE = 'celery'

#: R1 — schema secrets tối thiểu theo provider (khớp `user_workspace/broker/dnse.py:67-70`).
CREDENTIAL_REQUIRED_KEYS = {
    # DNSE LightSpeed: vnbroker user_workspace/broker/dnse.py:67-70
    'dnse': ('client_id', 'client_secret'),
    # SSI: vnbroker/broker/ssi/client.py:71-86 + money.py:228-233 (client_id cần cho balance/positions)
    'ssi': ('client_id', 'api_key', 'api_secret'),
    # TCBS: vnbroker/broker/tcbs/client.py:73-87 (chỉ api_key)
    'tcbs': ('api_key',),
}
#: R1 — 2 key được `broker_runtime.py:190,217` đọc nhưng không nằm trong BrokerSystemConfig.
RESERVED_CONFIG_KEYS = ('tenant_kill_switches', 'provider_kill_switches')


def _credential_expiry(is_verified: bool, last_verified_at) -> tuple[bool, str]:
    """Expiry derived tu field co san (O-3). Khong them field, khong migration.

    Tra (needs_verification, stale_reason) voi reason:
    '' | 'chua_xac_minh' | 'qua_han_30_ngay'.
    (Case thieu credential tra mac dinh True/'chua_cau_hinh' o caller
    BrokerHealthView — ham nay chi danh gia credential da co.)
    """
    if not is_verified or last_verified_at is None:
        return True, 'chua_xac_minh'
    try:
        age = timezone.now() - last_verified_at
    except Exception:
        return True, 'chua_xac_minh'
    if age > timedelta(days=CREDENTIAL_STALE_DAYS):
        return True, 'qua_han_30_ngay'
    return False, ''


def _broker_queue_depths() -> dict[str, int | None]:
    """Depth queue 'celery' (fail-open → 0). Deferred import tranh circular."""
    try:
        from ..tasks import _get_redis_queue_depth
        depth = _get_redis_queue_depth(BROKER_SHARED_QUEUE)
        return {BROKER_SHARED_QUEUE: depth}
    except Exception:
        logger.debug('broker health: queue depth unavailable, fail-open 0')
        return {BROKER_SHARED_QUEUE: 0}


def _broker_lane_metrics() -> tuple[dict[str, dict], list[dict]]:
    """Aggregate BrokerSyncRun/Issue 24h qua theo provider (read-only).

    BrokerSyncIssue KHONG co provider truc tiep — lane dung `run__provider`;
    issue tao thu cong (run NULL) chi tinh o top_errors toan cuc. Tra
    (lanes, top_errors_global).
    """
    from user_workspace.models import BrokerSyncIssue, BrokerSyncRun

    window_start = timezone.now() - timedelta(hours=LANE_WINDOW_HOURS)
    lanes: dict[str, dict] = {}
    for provider_id in SUPPORTED_BROKER_PROVIDERS:
        runs = list(
            BrokerSyncRun.objects
            .filter(provider=provider_id, started_at__gte=window_start)
            .order_by('-started_at')[:200])
        counts = {'succeeded': 0, 'failed': 0, 'pending': 0, 'running': 0}
        for r in runs:
            if r.status in counts:
                counts[r.status] += 1
        total = len(runs)
        latencies = [
            (r.finished_at - r.started_at).total_seconds()
            for r in runs
            if r.status == 'succeeded' and r.finished_at and r.started_at
            and (r.finished_at - r.started_at).total_seconds() >= 0
        ]
        last = runs[0] if runs else None
        if last:
            duration = None
            if last.finished_at and last.started_at:
                duration = (last.finished_at - last.started_at).total_seconds()
            last_run = {
                'status': last.status,
                'started_at': last.started_at.isoformat() if last.started_at else None,
                'finished_at': last.finished_at.isoformat() if last.finished_at else None,
                'duration_s': duration,
                'error': last.error or '',
            }
        else:
            last_run = None
        consecutive = 0
        for r in runs[:20]:
            if r.status == 'failed':
                consecutive += 1
            else:
                break
        sev_counts = {
            row['severity']: row['n']
            for row in (
                BrokerSyncIssue.objects
                .filter(run__provider=provider_id, resolved=False)
                .values('severity').annotate(n=Count('pk')))
        }
        sev = {'info': 0, 'warning': 0, 'error': 0}
        for key, val in sev_counts.items():
            if key in sev:
                sev[key] = val
        top_rows = list(
            BrokerSyncIssue.objects
            .filter(run__provider=provider_id, resolved=False)
            .values('code').annotate(n=Count('pk')).order_by('-n')[:5])
        lanes[provider_id] = {
            'last_run': last_run,
            'runs_24h': {**counts, 'total': total},
            'error_rate_24h': (counts['failed'] / total) if total else 0.0,
            'avg_latency_s_24h': (sum(latencies) / len(latencies)) if latencies else None,
            'unresolved_issues': {**sev, 'total': sum(sev.values())},
            'top_errors': [{'code': r['code'], 'count': r['n']} for r in top_rows],
            'consecutive_failures': consecutive,
        }
    top_global = list(
        BrokerSyncIssue.objects.filter(resolved=False)
        .values('code').annotate(n=Count('pk')).order_by('-n')[:5])
    return lanes, [{'code': r['code'], 'count': r['n']} for r in top_global]


def _get_or_create_service() -> ServiceDefinition:
    service, _ = ServiceDefinition.objects.get_or_create(
        service_key=BROKER_CONFIG_SERVICE_KEY,
        defaults={
            'name': 'Broker System Config',
            'domain': 'platform',
            'description': 'Registry + guards cho brokerage hệ thống (dnse/ssi/tcbs).',
            'owner_team': 'core',
        },
    )
    return service


def _current_payload() -> dict:
    try:
        service = _get_or_create_service()
        current = ServiceConfig.objects.filter(service=service, is_current=True).first()
        if current and isinstance(current.config_payload, dict):
            return dict(current.config_payload)
    except Exception:
        logger.warning('broker config: cannot read current, using defaults')
    return get_default_broker_system_config().to_dict()


def _credential_schema_errors(provider: str, secrets: dict) -> list[str]:
    """Trả tên key bắt buộc bị thiếu — FE dùng để sửa placeholder/schema."""
    required = CREDENTIAL_REQUIRED_KEYS.get(str(provider or '').strip().lower(), ())
    return [key for key in required if not str(secrets.get(key, '') or '').strip()]


def _raw_purpose_errors(payload: dict) -> list[str]:
    """Validate purpose TRƯỚC khi from_dict() lọc thầm lặng (domain_configs/broker.py:94)."""
    errors: list[str] = []
    entries = payload.get('entries') or {}
    if not isinstance(entries, dict):
        return errors
    for provider, raw in entries.items():
        purposes = (raw or {}).get('purpose_allowlist') or []
        if not isinstance(purposes, list):
            errors.append(f'{provider}: purpose_allowlist phải là list')
            continue
        unknown = [str(p) for p in purposes if p not in VALID_PURPOSES]
        if unknown:
            errors.append(f'{provider}: purpose không hợp lệ: {unknown}')
    return errors


def _config_consistency(payload: dict) -> tuple[list[str], list[str]]:
    """Cross-check purpose ↔ credential ↔ enabled.

    Có credential nhưng purpose không khớp ⇒ lỗi (400).
    Chưa có credential ⇒ chỉ warning (staging đang 0 credential; không block Apply).
    """
    errors: list[str] = []
    warnings: list[str] = []
    entries = payload.get('entries') or {}
    if not isinstance(entries, dict):
        return errors, warnings
    try:
        from identity_access.models import SystemBrokerCredential
        creds = {c.provider: c for c in SystemBrokerCredential.objects.all()}
    except Exception:
        logger.warning('broker config: cannot read credentials for cross-check')
        return errors, warnings
    for provider, raw in entries.items():
        if not (raw or {}).get('enabled'):
            continue
        for purpose in (raw or {}).get('purpose_allowlist') or []:
            cred = creds.get(provider)
            if cred is None:
                warnings.append(f'{provider}: chưa có credential hệ thống cho purpose {purpose}')
            elif purpose not in (cred.allowed_purposes or []):
                errors.append(
                    f'{provider}: credential hiện tại không cho phép purpose {purpose} '
                    f'(đang cho phép: {", ".join(cred.allowed_purposes or []) or "none"})'
                )
    return errors, warnings


def _with_reserved_keys(payload: dict, after: dict) -> dict:
    """Giữ 2 key runtime lạ — không để Apply xoá chúng (D5)."""
    merged = dict(after or {})
    if isinstance(payload, dict):
        for key in RESERVED_CONFIG_KEYS:
            if key in payload:
                merged[key] = payload[key]
    return merged


def _diff_summary(before: dict, after: dict, prefix: str = '') -> list[str]:
    changes: list[str] = []
    keys = sorted(set((before or {}).keys()) | set((after or {}).keys()))
    for key in keys:
        old, new = (before or {}).get(key), (after or {}).get(key)
        path = f'{prefix}{key}'
        if isinstance(old, dict) and isinstance(new, dict):
            changes.extend(_diff_summary(old, new, prefix=path + '.'))
        elif old != new:
            changes.append(f'{path}: {old!r} → {new!r}')
    return changes


def _write_audit(request, action: str, before: dict | None, after: dict | None,
                 summary: str) -> None:
    try:
        service = _get_or_create_service()
        ConfigChangeAudit.objects.create(
            service=service,
            action=action,
            actor=getattr(request.user, 'username', 'staff'),
            actor_ip=get_client_ip(request),
            before_snapshot=before,
            after_snapshot=after,
            change_summary=summary[:2000],
            request_id=request.META.get('HTTP_X_REQUEST_ID', '') or f'req_{uuid.uuid4().hex[:16]}',
        )
    except Exception:
        logger.exception('broker config: failed to write audit')


def _masked_system_credentials() -> list[dict]:
    from identity_access.models import SystemBrokerCredential
    rows = []
    for cred in SystemBrokerCredential.objects.all().order_by('provider'):
        needs_verification, stale_reason = _credential_expiry(
            cred.is_verified, cred.last_verified_at)
        rows.append({
            'provider': cred.provider,
            'allowed_purposes': cred.allowed_purposes or [],
            'is_verified': cred.is_verified,
            'last_verified_at': cred.last_verified_at,
            'last_check': cred.last_check or {},
            'preview': cred.masked_preview(),
            'updated_by': cred.updated_by,
            'needs_verification': needs_verification,
            'stale_reason': stale_reason,
        })
    return rows


@extend_schema(
    summary='BrokerConfigView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    # Body-carrying method: the REQUEST side must be typed too;
    # responses= alone still yields the unguessable-serializer error.
    request=OpenApiTypes.OBJECT,
    responses={
        200: envelope_response(),
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class BrokerConfigView(SOCBaseView, ConfigApplyMixin):
    """GET current / POST apply registry config."""

    def get(self, request):
        return envelope({
            'config': _current_payload(),
            'service_key': BROKER_CONFIG_SERVICE_KEY,
        })

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        payload = data.get('config_payload') or {}
        change_reason = str(data.get('change_reason', '') or '')
        # Validate payload THÔ trước khi from_dict() lọc purpose lạ (R1 AC8).
        errors = _raw_purpose_errors(payload)
        consistency_errors, warnings = _config_consistency(payload)
        errors.extend(consistency_errors)
        if errors:
            return Response({'ok': False, 'validation_errors': errors, 'warnings': warnings},
                            status=status.HTTP_400_BAD_REQUEST)
        cfg = BrokerSystemConfig.from_dict(payload)
        errors = cfg.validate()
        if errors:
            return Response({'ok': False, 'validation_errors': errors},
                            status=status.HTTP_400_BAD_REQUEST)
        before = _current_payload()
        after = _with_reserved_keys(payload, cfg.to_dict())
        summary_lines = _diff_summary(before, after)
        service = _get_or_create_service()
        ServiceConfig.objects.create(
            service=service,
            config_schema_version='1.0',
            config_payload=after,
            applied_by=getattr(request.user, 'username', 'staff'),
            change_reason=change_reason[:500],
            is_current=True,
        )
        summary = '; '.join(summary_lines) or 'no changes'
        if change_reason:
            summary = f'[{change_reason[:120]}] ' + summary
        _write_audit(request, 'apply', before, after, summary)
        return envelope({'ok': True, 'config': after,
                         'change_summary': summary_lines})


@extend_schema(
    summary='BrokerConfigPreviewView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    # Body-carrying method: the REQUEST side must be typed too;
    # responses= alone still yields the unguessable-serializer error.
    request=OpenApiTypes.OBJECT,
    responses={
        200: envelope_response(),
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class BrokerConfigPreviewView(SOCBaseView):
    """POST preview: diff + validation, không lưu."""

    def post(self, request):
        data = request.data if isinstance(request.data, dict) else {}
        payload = data.get('config_payload') or {}
        errors = _raw_purpose_errors(payload)
        consistency_errors, warnings = _config_consistency(payload)
        errors.extend(consistency_errors)
        cfg = BrokerSystemConfig.from_dict(payload)
        errors.extend(cfg.validate())
        before = _current_payload()
        after = _with_reserved_keys(payload, cfg.to_dict())
        return envelope({
            'before': before,
            'after': after,
            'change_summary': _diff_summary(before, after),
            'validation_errors': errors,
            'warnings': warnings,
        })


@extend_schema(
    summary='BrokerAuditView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    responses={
        200: envelope_response(),
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class BrokerAuditView(SOCBaseView):
    """GET audit trail (limit ≤ 200) / ?download=csv (≤ 5000, scope service)."""

    COLUMNS = ['timestamp', 'action', 'actor', 'actor_ip', 'change_summary', 'request_id']
    CSV_MAX_ROWS = 5000

    def get(self, request):
        try:
            limit = max(1, min(int(request.query_params.get('limit', 50)), 200))
        except (TypeError, ValueError):
            limit = 50
        service = _get_or_create_service()
        rows = ConfigChangeAudit.objects.filter(service=service).order_by('-timestamp')[:limit]
        if (request.query_params.get('download') or '').strip() == 'csv':
            full_qs = ConfigChangeAudit.objects.filter(service=service).order_by('-timestamp')
            return self._csv_response(full_qs)
        return envelope({'audits': [
            {'action': r.action, 'actor': r.actor, 'actor_ip': str(r.actor_ip or ''),
             'change_summary': r.change_summary, 'timestamp': r.timestamp,
             'request_id': r.request_id}
            for r in rows
        ]})

    def _csv_response(self, qs):
        class _Echo:
            def write(self, value):
                return value

        writer = csv.writer(_Echo())

        def gen():
            yield writer.writerow(self.COLUMNS)
            for r in qs[:self.CSV_MAX_ROWS].iterator(chunk_size=1000):
                ts = r.timestamp.isoformat() if r.timestamp else ''
                yield writer.writerow([
                    ts, r.action or '', r.actor or '', str(r.actor_ip or ''),
                    (r.change_summary or '').replace('\r', ' ').replace('\n', ' '),
                    r.request_id or '',
                ])

        resp = StreamingHttpResponse(gen(), content_type='text/csv')
        resp['Content-Disposition'] = 'attachment; filename="soc-broker-audit.csv"'
        return resp


@extend_schema(
    summary='BrokerHealthView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    responses={
        200: envelope_response(),
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class BrokerHealthView(SOCBaseView):
    """GET registry state + credential status (không secret)."""

    def get(self, request):
        cfg = BrokerSystemConfig.from_dict(_current_payload())
        creds = {c['provider']: c for c in _masked_system_credentials()}
        lanes, top_errors = _broker_lane_metrics()
        queues = _broker_queue_depths()
        shared_depth = queues.get(BROKER_SHARED_QUEUE, 0)
        providers = []
        for provider_id in SUPPORTED_BROKER_PROVIDERS:
            entry = cfg.entries.get(provider_id)
            cred = creds.get(provider_id, {})
            lane = lanes.get(provider_id, {})
            providers.append({
                'provider': provider_id,
                'enabled': bool(entry and entry.enabled),
                'routing_order': entry.routing_order if entry else None,
                'purposes': entry.purpose_allowlist if entry else [],
                'credential_present': bool(cred),
                'is_verified': bool(cred.get('is_verified')),
                'last_check': cred.get('last_check') or {},
                'needs_verification': cred.get('needs_verification', True),
                'stale_reason': cred.get('stale_reason', 'chua_cau_hinh'),
                'lane': {**lane, 'retries_configured': entry.max_retries if entry else 3},
                'queue_depth': shared_depth,
            })
        return envelope({
            'status': 'ok',
            'kill_switch_write': cfg.kill_switch_write,
            'quiet_hours': {'start': cfg.quiet_hours_start, 'end': cfg.quiet_hours_end},
            'providers': providers,
            'queues': queues,
            'top_errors': top_errors,
        })


@extend_schema(
    summary='BrokerCredentialsView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    # Body-carrying method: the REQUEST side must be typed too;
    # responses= alone still yields the unguessable-serializer error.
    request=OpenApiTypes.OBJECT,
    responses={
        200: envelope_response(),
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class BrokerCredentialsView(SOCBaseView):
    """GET list / POST upsert system credential (staff-only, có audit, không trả secret)."""

    def get(self, request):
        return envelope({'credentials': _masked_system_credentials()})

    def post(self, request):
        from identity_access.models import SystemBrokerCredential

        data = request.data if isinstance(request.data, dict) else {}
        provider = str(data.get('provider', '') or '').strip().lower()
        secrets = data.get('secrets') or {}
        purposes = [str(p) for p in (data.get('allowed_purposes') or [])]
        if provider not in SUPPORTED_BROKER_PROVIDERS:
            return Response({'ok': False, 'error': 'provider phải là dnse/ssi/tcbs'},
                            status=status.HTTP_400_BAD_REQUEST)
        if not isinstance(secrets, dict) or not secrets:
            return Response({'ok': False, 'error': 'secrets_required',
                             'error_code': 'secrets_required'},
                            status=status.HTTP_400_BAD_REQUEST)
        missing = _credential_schema_errors(provider, secrets)
        if missing:
            return Response({
                'ok': False,
                'error': f'Secrets phải có: {", ".join(missing)}',
                'error_code': 'invalid_secrets_schema',
                'missing_keys': missing,
            }, status=status.HTTP_400_BAD_REQUEST)
        unknown = [p for p in purposes if p not in VALID_PURPOSES]
        if unknown:
            return Response({'ok': False, 'error': f'purpose không hợp lệ: {unknown}'},
                            status=status.HTTP_400_BAD_REQUEST)
        cred, created = SystemBrokerCredential.objects.get_or_create(provider=provider)
        before = {'provider': provider, 'allowed_purposes': cred.allowed_purposes or [],
                  'preview': cred.masked_preview() if cred.secrets_cipher else {}}
        # R1 AC6: so sánh PLAINTEXT trước khi ghi — đổi mỗi purposes thì GIỮ verify,
        # rotate secret mới reset. Không so ciphertext/masked (models.py:1000-1013).
        old_secrets = cred.get_secrets()
        normalized = {k: str(v) for k, v in secrets.items()}
        secrets_changed = old_secrets != normalized
        cred.set_secrets(normalized)
        cred.allowed_purposes = purposes
        if secrets_changed:
            cred.is_verified = False
            cred.last_verified_at = None
        cred.updated_by = getattr(request.user, 'username', 'staff')
        cred.save()
        after = {'provider': provider, 'allowed_purposes': purposes,
                 'preview': cred.masked_preview()}
        _write_audit(
            request, 'apply', before, after,
            f"system credential {provider} {'created' if created else 'rotated'} "
            f"(purposes: {','.join(purposes) or 'none'})")
        return envelope({'ok': True, 'credential': {
            'provider': provider, 'allowed_purposes': purposes,
            'is_verified': bool(cred.is_verified), 'preview': cred.masked_preview()}})


@extend_schema(
    summary='BrokerCredentialDeleteView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    responses={
        200: envelope_response(),
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class BrokerCredentialDeleteView(SOCBaseView):
    """DELETE system credential (có audit)."""

    def delete(self, request, provider):
        from identity_access.models import SystemBrokerCredential

        provider = str(provider or '').strip().lower()
        cred = SystemBrokerCredential.objects.filter(provider=provider).first()
        if not cred:
            return Response({'ok': False, 'error': 'not_found'},
                            status=status.HTTP_404_NOT_FOUND)
        before = {'provider': provider, 'preview': cred.masked_preview()}
        cred.delete()
        _write_audit(request, 'apply', before, None,
                     f'system credential {provider} deleted')
        return envelope({'ok': True})


@extend_schema(
    summary='BrokerTestConnectionView',
    description='Declared so drf-spectacular stops reporting an unguessable serializer. Payload shape is verified by the envelope invariant tests.',
    # Body-carrying method: the REQUEST side must be typed too;
    # responses= alone still yields the unguessable-serializer error.
    request=OpenApiTypes.OBJECT,
    responses={
        200: envelope_response(),
        400: OpenApiTypes.OBJECT,
        401: OpenApiTypes.OBJECT,
        403: OpenApiTypes.OBJECT,
        404: OpenApiTypes.OBJECT,
    },
)
class BrokerTestConnectionView(SOCBaseView):
    """POST enqueue system test-connection job (async, poll qua broker/jobs)."""

    def post(self, request):
        from ..tasks import test_system_broker_connection_task

        data = request.data if isinstance(request.data, dict) else {}
        provider = str(data.get('provider', '') or '').strip().lower()
        if provider not in SUPPORTED_BROKER_PROVIDERS:
            return Response({'ok': False, 'error': 'provider phải là dnse/ssi/tcbs'},
                            status=status.HTTP_400_BAD_REQUEST)
        job = test_system_broker_connection_task.delay(provider)
        return envelope({'job_id': job.id, 'state': 'pending'},
                        status=status.HTTP_202_ACCEPTED)
