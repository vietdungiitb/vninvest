"""S5a CREDENTIAL-SSOT-0121: resolver SSOT + get_secrets() decrypt-fail visibility.

Tests are structured so AC3 (get_secrets) runs on old code (RED by assertion on
missing log), while resolver tests import broker_credentials lazily (RED by
ImportError on old code where module does not exist).
"""
import logging
import os
from unittest.mock import MagicMock, patch

from cryptography.fernet import Fernet
from django.test import SimpleTestCase, TestCase

from identity_access.models import SystemBrokerCredential


TEST_FERNET_KEY = Fernet.generate_key().decode()
K = 'K-SENTINEL-0121-LONG-0123456789ABCDEF'
S = 'S-SENTINEL-0121-LONG-FEDCBA9876543210'
K_LEGACY = 'K-LEGACY-0121-LONG-0123456789ABCDEF'
S_LEGACY = 'S-LEGACY-0121-LONG-FEDCBA9876543210'


def _resolve():
    # Lazy import so this module is importable on old code (resolver file missing).
    from identity_access.broker_credentials import resolve_dnse_credentials
    return resolve_dnse_credentials


class ResolveDnseCredentialsTests(SimpleTestCase):
    def test_resolve_system_priority_realtime_exact_tuple(self):
        resolve = _resolve()
        with patch('identity_access.models.get_system_broker_secrets', return_value={'client_id': K, 'client_secret': S}) as mock_sys, \
             patch('identity_access.models.get_system_provider_credentials', return_value=(K_LEGACY, S_LEGACY)) as mock_legacy:
            result = resolve('realtime')
        self.assertEqual((K, S, 'system_broker'), result)
        mock_sys.assert_called_once_with('dnse', 'realtime')
        mock_legacy.assert_not_called()

    def test_resolve_system_priority_backfill_exact_tuple(self):
        resolve = _resolve()
        with patch('identity_access.models.get_system_broker_secrets', return_value={'client_id': K, 'client_secret': S}), \
             patch('identity_access.models.get_system_provider_credentials', return_value=(K_LEGACY, S_LEGACY)):
            result = resolve('backfill')
        self.assertEqual((K, S, 'system_broker'), result)

    def test_resolve_per_purpose_override_wins(self):
        resolve = _resolve()
        secrets = {
            'client_id': 'K-DEFAULT-0121-LONG-0000000000000',
            'client_secret': 'S-DEFAULT-0121-LONG-0000000000000',
            'realtime_client_id': K,
            'realtime_client_secret': S,
        }
        with patch('identity_access.models.get_system_broker_secrets', return_value=secrets), \
             patch('identity_access.models.get_system_provider_credentials', return_value=(K_LEGACY, S_LEGACY)):
            rt = resolve('realtime')
            bf = resolve('backfill')
        self.assertEqual((K, S, 'system_broker'), rt)
        self.assertEqual(('K-DEFAULT-0121-LONG-0000000000000', 'S-DEFAULT-0121-LONG-0000000000000', 'system_broker'), bf)

    def test_resolve_half_override_uses_default(self):
        resolve = _resolve()
        secrets = {
            'client_id': K,
            'client_secret': S,
            'realtime_client_id': 'K-HALF-ONLY-0121-LONG-00000000000',
            # missing realtime_client_secret
        }
        with patch('identity_access.models.get_system_broker_secrets', return_value=secrets), \
             patch('identity_access.models.get_system_provider_credentials', return_value=(K_LEGACY, S_LEGACY)):
            result = resolve('realtime')
        self.assertEqual((K, S, 'system_broker'), result)

    def test_resolve_api_key_alias_keys(self):
        resolve = _resolve()
        with patch('identity_access.models.get_system_broker_secrets', return_value={'api_key': K, 'api_secret': S}), \
             patch('identity_access.models.get_system_provider_credentials', return_value=None):
            result = resolve('backfill')
        self.assertEqual((K, S, 'system_broker'), result)

    def test_resolve_legacy_fallback_warning_no_secret(self):
        resolve = _resolve()
        with patch('identity_access.models.get_system_broker_secrets', return_value=None), \
             patch('identity_access.models.get_system_provider_credentials', return_value=(K_LEGACY, S_LEGACY)):
            with self.assertLogs('identity_access.broker_credentials', level='WARNING') as cm:
                result = resolve('backfill')
        self.assertEqual((K_LEGACY, S_LEGACY, 'legacy_admin'), result)
        joined = '\n'.join(cm.output)
        self.assertIn('falling back to legacy', joined.lower())
        self.assertNotIn(K_LEGACY, joined)
        self.assertNotIn(S_LEGACY, joined)

    def test_resolve_partial_system_keys_fall_back_legacy(self):
        resolve = _resolve()
        with patch('identity_access.models.get_system_broker_secrets', return_value={'client_id': K}), \
             patch('identity_access.models.get_system_provider_credentials', return_value=(K_LEGACY, S_LEGACY)):
            with self.assertLogs('identity_access.broker_credentials', level='WARNING') as cm:
                result = resolve('realtime')
        self.assertEqual((K_LEGACY, S_LEGACY, 'legacy_admin'), result)
        joined = '\n'.join(cm.output)
        self.assertNotIn(K, joined)
        self.assertNotIn(S, joined)

    def test_resolve_invalid_purpose_none_legacy_not_called(self):
        resolve = _resolve()
        for bad in ('', None, 'snapshot', 'bogus'):
            with self.subTest(purpose=bad):
                with patch('identity_access.models.get_system_broker_secrets') as mock_sys, \
                     patch('identity_access.models.get_system_provider_credentials') as mock_legacy:
                    with self.assertLogs('identity_access.broker_credentials', level='WARNING'):
                        result = resolve(bad)
                self.assertIsNone(result)
                mock_sys.assert_not_called()
                mock_legacy.assert_not_called()

    def test_resolve_listing_purpose_is_valid(self):
        """S4 ROUTING-BY-STRENGTH-0121: purpose `listing` cho DNSE listing leg."""
        resolve = _resolve()
        with patch('identity_access.models.get_system_broker_secrets', return_value={'client_id': K, 'client_secret': S}) as mock_sys, \
             patch('identity_access.models.get_system_provider_credentials', return_value=None):
            result = resolve('listing')
        self.assertEqual((K, S, 'system_broker'), result)
        mock_sys.assert_called_once_with('dnse', 'listing')

    def test_resolve_no_credentials_returns_none(self):
        resolve = _resolve()
        with patch('identity_access.models.get_system_broker_secrets', return_value=None), \
             patch('identity_access.models.get_system_provider_credentials', return_value=None):
            with self.assertLogs('identity_access.broker_credentials', level='WARNING') as cm:
                result = resolve('backfill')
        self.assertIsNone(result)
        joined = '\n'.join(cm.output)
        self.assertIn('no system or legacy credential', joined.lower())

    def test_resolve_system_exception_no_leak_no_raise(self):
        resolve = _resolve()
        with patch('identity_access.models.get_system_broker_secrets', side_effect=RuntimeError(S)), \
             patch('identity_access.models.get_system_provider_credentials', return_value=(K_LEGACY, S_LEGACY)):
            with self.assertLogs('identity_access.broker_credentials', level='WARNING') as cm:
                result = resolve('backfill')
        # fallback to legacy (value true) and no secret leak
        self.assertEqual((K_LEGACY, S_LEGACY, 'legacy_admin'), result)
        joined = '\n'.join(cm.output)
        self.assertNotIn(K_LEGACY, joined)
        self.assertNotIn(S_LEGACY, joined)
        self.assertNotIn(S, joined)
        self.assertNotIn(K, joined)


class GetSecretsStateTests(TestCase):
    def setUp(self):
        self.cred = SystemBrokerCredential(provider='dnse', allowed_purposes=['backfill'])

    def test_get_secrets_empty_cipher_no_error_log(self):
        self.cred.secrets_cipher = b''
        with self.assertNoLogs('identity_access.models', level='ERROR'):
            result = self.cred.get_secrets()
        self.assertEqual(result, {})

    @patch.dict(os.environ, {'DNSE_CREDENTIAL_FERNET_KEY': TEST_FERNET_KEY})
    def test_get_secrets_decrypt_failed_logs_code_no_ciphertext(self):
        sentinel = b'CIPHERTEXT-SENTINEL-0121-LONG-XXXX'
        self.cred.secrets_cipher = sentinel
        with self.assertLogs('identity_access.models', level='ERROR') as cm:
            result = self.cred.get_secrets()
        self.assertEqual(result, {})
        joined = '\n'.join(cm.output)
        self.assertIn('CREDENTIAL_DECRYPT_FAILED', joined)
        self.assertIn('provider=dnse', joined)
        self.assertNotIn('CIPHERTEXT-SENTINEL-0121-LONG-XXXX', joined)
        self.assertNotIn('Traceback', joined)
        # one error record for decrypt failure
        error_records = [r for r in cm.records if r.levelno >= logging.ERROR and 'CREDENTIAL_DECRYPT_FAILED' in r.getMessage()]
        self.assertEqual(len(error_records), 1)

    @patch.dict(os.environ, {'DNSE_CREDENTIAL_FERNET_KEY': TEST_FERNET_KEY})
    def test_get_secrets_roundtrip_exact(self):
        self.cred.set_secrets({'client_id': K, 'client_secret': S})
        self.assertEqual(self.cred.get_secrets(), {'client_id': K, 'client_secret': S})
