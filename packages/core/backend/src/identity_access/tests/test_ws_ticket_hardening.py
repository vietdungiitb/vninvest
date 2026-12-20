"""S5b CREDENTIAL-HARDENING-0122: telemetry auth_method, flag ?token=, dual-pepper, GETDEL atom.

Chạy: python manage.py test identity_access.tests.test_ws_ticket_hardening
BE test cần Postgres thật (L-B01): chạy trên VPS theo runbook §12.3, không chạy local.
"""
import os
import threading
from contextlib import contextmanager
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.cache.backends.redis import RedisSerializer
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from identity_access.models import (
    CorePATCredential,
    CoreServiceAccount,
    CoreTenant,
    TenantMember,
    _hash_pat_secret,
)
from identity_access.ws_ticket import (
    issue_ws_ticket,
    redeem_ws_ticket,
    resolve_ws_identity,
)

ALERT_STREAM = '/core/v1/signals/alert-center/stream/'
OLD_PEPPER = 'old-pepper-value-0122-test'
NEW_PEPPER = 'new-pepper-value-0122-test'


@contextmanager
def _pepper_env(current, previous=None):
    with patch.dict(os.environ, {'CORE_PAT_PEPPER': current}):
        if previous is None:
            os.environ.pop('CORE_PAT_PEPPER_PREVIOUS', None)
        else:
            os.environ['CORE_PAT_PEPPER_PREVIOUS'] = previous
        yield


def _ws_auth_metric(surface, method):
    day = timezone.localdate().strftime('%Y%m%d')
    return cache.get(f'metrics:ws_auth:{surface}:method:{method}:{day}')


class _HardeningBase(TestCase):
    def setUp(self):
        cache.clear()
        self.owner = User.objects.create_user(
            username='hardening_owner', email='hardening@test.com', password='testpass123',
            is_staff=True, is_superuser=True,
        )
        self.tenant = CoreTenant.objects.create(
            public_id='hardening-tenant-uuid', tenant_code='hardening',
            display_name='Hardening', owner_user=self.owner,
            status=CoreTenant.StatusChoices.ACTIVE, plan=CoreTenant.PlanChoices.PRO,
        )
        TenantMember.objects.create(
            tenant=self.tenant, user=self.owner, role=TenantMember.RoleChoices.OWNER,
        )
        self.sa = CoreServiceAccount.objects.create(
            tenant=self.tenant, name='HARDENING_SA',
            status=CoreServiceAccount.StatusChoices.ACTIVE,
            scopes=['ws:realtime', 'market:read', 'signals:read'],
        )

    def _issue(self, pepper=NEW_PEPPER, **kwargs):
        kwargs.setdefault('scopes', ['ws:realtime', 'market:read', 'signals:read'])
        kwargs.setdefault('label', 'hardening:test')
        kwargs.setdefault('audit_reason', 'test')
        kwargs.setdefault('is_human_session', True)
        with _pepper_env(pepper):
            return CorePATCredential.issue_for_service_account(
                service_account=self.sa, **kwargs,
            )


class WsAuthMetricTests(_HardeningBase):
    def test_auth_method_token_counted_ws(self):
        _, raw = self._issue()
        with _pepper_env(NEW_PEPPER):
            identity = resolve_ws_identity(f'token={raw}')
        self.assertIsNotNone(identity)
        self.assertEqual(identity['auth_method'], 'token')
        self.assertEqual(_ws_auth_metric('ws', 'token'), 1)
        self.assertIsNone(_ws_auth_metric('ws', 'ticket'))

    def test_auth_method_ticket_counted_ws(self):
        ticket, _ = issue_ws_ticket(self.owner.id, str(self.tenant.public_id))
        identity = resolve_ws_identity(f'ticket={ticket}')
        self.assertIsNotNone(identity)
        self.assertEqual(identity['auth_method'], 'ticket')
        self.assertEqual(_ws_auth_metric('ws', 'ticket'), 1)

    def test_auth_method_token_counted_sse(self):
        _, raw = self._issue()
        with _pepper_env(NEW_PEPPER):
            rsp = APIClient().get(f'{ALERT_STREAM}?token={raw}&max_loops=1')
        self.assertEqual(rsp.status_code, status.HTTP_200_OK)
        self.assertEqual(_ws_auth_metric('sse', 'token'), 1)

    def test_auth_method_ticket_counted_sse(self):
        ticket, _ = issue_ws_ticket(self.owner.id, str(self.tenant.public_id))
        rsp = APIClient().get(f'{ALERT_STREAM}?ticket={ticket}&max_loops=1')
        self.assertEqual(rsp.status_code, status.HTTP_200_OK)
        self.assertEqual(_ws_auth_metric('sse', 'ticket'), 1)

    def test_denied_does_not_increment_method(self):
        self.assertIsNone(resolve_ws_identity('token=vni_free_not_a_real_pat_value'))
        self.assertIsNone(resolve_ws_identity('ticket=nope-not-a-ticket'))
        self.assertIsNone(_ws_auth_metric('ws', 'token'))
        self.assertIsNone(_ws_auth_metric('ws', 'ticket'))
        rsp = APIClient().get(f'{ALERT_STREAM}?token=vni_free_not_a_real_pat_value&max_loops=1')
        self.assertIn(rsp.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))
        self.assertIsNone(_ws_auth_metric('sse', 'token'))

    def test_metric_record_failopen_on_cache_error(self):
        from identity_access.ws_auth_metrics import record_ws_auth

        class _BrokenCache:
            def add(self, *a, **k):
                raise RuntimeError('redis down')

            def incr(self, *a, **k):
                raise RuntimeError('redis down')

        with patch('identity_access.ws_auth_metrics.cache', _BrokenCache()):
            record_ws_auth('ticket', 'ws')  # không raise
            record_ws_auth('bogus', 'ws')  # method lạ bị bỏ qua, không raise


class QueryTokenFlagTests(_HardeningBase):
    def test_query_token_allowed_when_compat_on(self):
        _, raw = self._issue()
        with _pepper_env(NEW_PEPPER), override_settings(WS_ALLOW_QUERY_TOKEN_COMPAT=True):
            identity = resolve_ws_identity(f'token={raw}')
        self.assertIsNotNone(identity)
        self.assertEqual(identity['auth_method'], 'token')
        self.assertEqual(_ws_auth_metric('ws', 'token'), 1)

    def test_sse_query_token_allowed_when_compat_on(self):
        _, raw = self._issue()
        with _pepper_env(NEW_PEPPER), override_settings(WS_ALLOW_QUERY_TOKEN_COMPAT=True):
            rsp = APIClient().get(f'{ALERT_STREAM}?token={raw}&max_loops=1')
        self.assertEqual(rsp.status_code, status.HTTP_200_OK)
        self.assertEqual(_ws_auth_metric('sse', 'token'), 1)

    def test_query_token_rejected_when_compat_off(self):
        _, raw = self._issue()
        with _pepper_env(NEW_PEPPER), override_settings(WS_ALLOW_QUERY_TOKEN_COMPAT=False):
            identity = resolve_ws_identity(f'token={raw}')
        self.assertIsNone(identity)
        self.assertIsNone(_ws_auth_metric('ws', 'token'))

    def test_sse_query_token_rejected_when_compat_off(self):
        _, raw = self._issue()
        with _pepper_env(NEW_PEPPER), override_settings(WS_ALLOW_QUERY_TOKEN_COMPAT=False):
            rsp = APIClient().get(f'{ALERT_STREAM}?token={raw}&max_loops=1')
        self.assertIn(rsp.status_code, (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN))
        self.assertIsNone(_ws_auth_metric('sse', 'token'))

    def test_ticket_still_works_when_compat_off(self):
        ticket, _ = issue_ws_ticket(self.owner.id, str(self.tenant.public_id))
        with override_settings(WS_ALLOW_QUERY_TOKEN_COMPAT=False):
            identity = resolve_ws_identity(f'ticket={ticket}')
        self.assertIsNotNone(identity)
        self.assertEqual(identity['auth_method'], 'ticket')
        self.assertEqual(_ws_auth_metric('ws', 'ticket'), 1)


class DualPepperTests(_HardeningBase):
    def test_verify_pat_secret_returns_current_previous_none(self):
        from identity_access.models import verify_pat_secret

        raw = 'vni_free_verify-unit-secret-value'
        with _pepper_env(NEW_PEPPER, OLD_PEPPER):
            self.assertEqual(
                verify_pat_secret(raw, _hash_pat_secret(raw, NEW_PEPPER)), 'current')
            self.assertEqual(
                verify_pat_secret(raw, _hash_pat_secret(raw, OLD_PEPPER)), 'previous')
            self.assertIsNone(
                verify_pat_secret(raw, _hash_pat_secret(raw, 'another-pepper')))
            self.assertIsNone(verify_pat_secret('', _hash_pat_secret(raw, NEW_PEPPER)))

    def test_current_pepper_verifies(self):
        cred, raw = self._issue(pepper=NEW_PEPPER)
        hash_before = cred.token_secret_hash
        with _pepper_env(NEW_PEPPER, OLD_PEPPER):
            resolved = CorePATCredential.resolve_from_raw_secret(raw)
        self.assertIsNotNone(resolved)
        self.assertEqual(resolved.pk, cred.pk)
        resolved.refresh_from_db()
        self.assertEqual(resolved.token_secret_hash, hash_before)
        self.assertIsNone(resolved.last_used_at)
        self.assertIsNone(cache.get('metrics:pat:pepper_legacy_verified'))

    def test_legacy_pepper_still_verifies(self):
        cred, raw = self._issue(pepper=OLD_PEPPER)
        with _pepper_env(NEW_PEPPER, OLD_PEPPER):
            resolved = CorePATCredential.resolve_from_raw_secret(raw)
        self.assertIsNotNone(resolved)
        self.assertEqual(resolved.pk, cred.pk)
        self.assertEqual(cache.get('metrics:pat:pepper_legacy_verified'), 1)

    def test_unknown_pepper_rejected(self):
        cred, raw = self._issue(pepper=OLD_PEPPER)
        with _pepper_env('unrelated-pepper-value'):
            self.assertIsNone(CorePATCredential.resolve_from_raw_secret(raw))

    def test_cached_credential_legacy_pepper(self):
        from identity_access.authentication import CorePATAuthentication

        cred, raw = self._issue(pepper=OLD_PEPPER)
        request = RequestFactory().get('/')
        request.META['HTTP_AUTHORIZATION'] = f'Bearer {raw}'
        request._pat_credential = cred
        with _pepper_env(NEW_PEPPER, OLD_PEPPER), \
                patch.object(CorePATCredential, 'resolve_from_raw_secret') as mock_resolve:
            user, resolved = CorePATAuthentication().authenticate(request)
        mock_resolve.assert_not_called()
        self.assertEqual(resolved.pk, cred.pk)
        self.assertEqual(user.id, self.owner.id)
        # Cached path không rehash: hash trong DB vẫn là hash OLD_PEPPER.
        cred.refresh_from_db()
        self.assertEqual(cred.token_secret_hash, _hash_pat_secret(raw, OLD_PEPPER))

    def test_rehash_on_use_updates_hash(self):
        cred, raw = self._issue(pepper=OLD_PEPPER)
        with _pepper_env(NEW_PEPPER, OLD_PEPPER):
            resolved = CorePATCredential.resolve_from_raw_secret(raw)
        self.assertIsNotNone(resolved)
        resolved.refresh_from_db()
        self.assertEqual(resolved.token_secret_hash, _hash_pat_secret(raw, NEW_PEPPER))
        self.assertIsNotNone(resolved.last_used_at)

    def test_rehash_failopen_on_update_error(self):
        cred, raw = self._issue(pepper=OLD_PEPPER)
        with _pepper_env(NEW_PEPPER, OLD_PEPPER), \
                patch.object(CorePATCredential, 'save', side_effect=RuntimeError('db down')):
            resolved = CorePATCredential.resolve_from_raw_secret(raw)
        self.assertIsNotNone(resolved)
        self.assertEqual(resolved.pk, cred.pk)
        cred.refresh_from_db()
        self.assertEqual(cred.token_secret_hash, _hash_pat_secret(raw, OLD_PEPPER))


class _FakeRedisClient:
    """Mô phỏng redis-py client dưới Django RedisCache: GETDEL nguyên tử, trả raw bytes."""

    def __init__(self, store):
        self._store = store
        self._lock = threading.Lock()

    def getdel(self, key):
        with self._lock:
            return self._store.pop(key, None)


class _FakeCacheClient:
    """Đứng thay cache._cache (RedisCacheClient): get_client() + _serializer thật."""

    def __init__(self, store):
        self._serializer = RedisSerializer()
        self._client = _FakeRedisClient(store)

    def get_client(self):
        return self._client


class _FakeCache:
    """Cache giả dùng GETDEL; get/delete raise để ép đường nguyên tử (không fallback âm thầm)."""

    def __init__(self):
        self.store = {}
        self._cache = _FakeCacheClient(self.store)

    def make_key(self, key):
        return f'core:1:{key}'

    def set(self, key, value, timeout=None):
        self.store[self.make_key(key)] = self._cache._serializer.dumps(value)

    def get(self, key):
        raise AssertionError('GETDEL path must not use cache.get')

    def delete(self, key):
        raise AssertionError('GETDEL path must not use cache.delete')


class TicketAtomicTests(_HardeningBase):
    def test_ticket_replay_rejected(self):
        ticket, _ = issue_ws_ticket(self.owner.id)
        self.assertIsNotNone(redeem_ws_ticket(ticket))
        self.assertIsNone(redeem_ws_ticket(ticket))

    def test_ticket_expired_rejected(self):
        ticket, _ = issue_ws_ticket(self.owner.id, timeout_s=0)
        self.assertIsNone(redeem_ws_ticket(ticket))

    def test_redeem_getdel_atomic(self):
        fake = _FakeCache()
        with patch('identity_access.ws_ticket.cache', fake):
            ticket, _ = issue_ws_ticket(self.owner.id, str(self.tenant.public_id))
            payload = redeem_ws_ticket(ticket)
            self.assertEqual(payload, {
                'user_id': self.owner.id,
                'tenant_id': str(self.tenant.public_id),
                'machine': False,
                'service_account_id': None,
            })
            self.assertEqual(fake.store, {})
            self.assertIsNone(redeem_ws_ticket(ticket))

    def test_concurrent_redeem_only_one_wins(self):
        fake = _FakeCache()
        with patch('identity_access.ws_ticket.cache', fake):
            ticket, _ = issue_ws_ticket(self.owner.id)
            barrier = threading.Barrier(2)
            results = []

            def _redeem():
                barrier.wait(timeout=5)
                results.append(redeem_ws_ticket(ticket))

            threads = [threading.Thread(target=_redeem) for _ in range(2)]
            for t in threads:
                t.start()
            for t in threads:
                t.join(timeout=10)
        self.assertEqual(len(results), 2)
        self.assertEqual(sum(1 for r in results if r is not None), 1)

    def test_redeem_fallback_warns_without_getdel(self):
        # LocMemCache (TESTING) không có GETDEL: fallback get+delete + log WARNING một lần.
        import identity_access.ws_ticket as ws_ticket_module

        with patch.object(ws_ticket_module, '_fallback_warned', False):
            ticket, _ = issue_ws_ticket(self.owner.id)
            with self.assertLogs('identity_access.ws_ticket', level='WARNING') as logs:
                payload = redeem_ws_ticket(ticket)
        self.assertIsNotNone(payload)
        self.assertTrue(any('fallback' in line for line in logs.output))

    def test_machine_ticket_strips_staff_on_resolve(self):
        User.objects.filter(pk=self.owner.pk).update(is_staff=True, is_superuser=True)
        ticket, _ = issue_ws_ticket(
            self.owner.id, str(self.tenant.public_id), machine=True)
        identity = resolve_ws_identity(f'ticket={ticket}')
        self.assertIsNotNone(identity)
        self.assertFalse(identity['user'].is_staff)
        self.assertFalse(identity['user'].is_superuser)


class SecretScrubTests(_HardeningBase):
    def test_no_secret_in_logs_or_metric_keys(self):
        cred, raw = self._issue(pepper=OLD_PEPPER)
        ticket, _ = issue_ws_ticket(self.owner.id)
        with _pepper_env(NEW_PEPPER, OLD_PEPPER):
            with self.assertLogs(level='INFO') as logs:
                self.assertIsNotNone(CorePATCredential.resolve_from_raw_secret(raw))
                self.assertIsNotNone(resolve_ws_identity(f'token={raw}'))
                self.assertIsNotNone(resolve_ws_identity(f'ticket={ticket}'))
        joined = '\n'.join(logs.output)
        for secret in (raw, ticket, OLD_PEPPER, NEW_PEPPER, cred.token_secret_hash):
            self.assertNotIn(secret, joined)
        day = timezone.localdate().strftime('%Y%m%d')
        for surface in ('ws', 'sse'):
            for method in ('ticket', 'token'):
                key = f'metrics:ws_auth:{surface}:method:{method}:{day}'
                self.assertNotIn(raw, key)
                self.assertNotIn(ticket, key)
