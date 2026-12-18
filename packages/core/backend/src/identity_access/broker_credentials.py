"""SSOT resolver for DNSE broker credentials (S5a).

Design notes:
- No cache by design: resolve per call so rotation takes effect on next call.
- Fail-closed: returns None when credentials unavailable/unreadable.
- Never logs secrets/ciphertext/str(exc).
"""
import logging

logger = logging.getLogger(__name__)

_VALID_PURPOSES = ('realtime', 'backfill', 'listing')
_warned_purpose_not_allowed: set[str] = set()


def _warn_purpose_not_allowed(purpose: str) -> None:
    # Throttle once per process/session per purpose (no secret).
    if purpose in _warned_purpose_not_allowed:
        return
    _warned_purpose_not_allowed.add(purpose)
    logger.warning(
        'DNSE system credential purpose not in allowed_purposes; using common key purpose=%s',
        purpose,
    )


def resolve_dnse_credentials(purpose: str) -> tuple[str, str, str] | None:
    """Return (api_key, api_secret, source_store) or None (fail-closed).

    source_store: 'system_broker' | 'legacy_admin'.
    """
    p = str(purpose or '').strip().lower()
    if p not in _VALID_PURPOSES:
        logger.warning('DNSE credential resolve skipped: invalid purpose (len=%s)', len(str(purpose or '')))
        return None
    try:
        from identity_access import models as _models
    except Exception as exc:
        logger.error('DNSE credential unavailable purpose=%s: import failed error_type=%s', p, type(exc).__name__)
        return None

    # System credential (preferred). B4 R1: purpose is a preference; use common
    # key even when purpose not in allowed_purposes, but warn once per session.
    secrets = None
    try:
        secrets = _models.get_system_broker_secrets('dnse', p)
    except Exception as exc:
        logger.error('DNSE system credential lookup failed purpose=%s error_type=%s', p, type(exc).__name__)
        secrets = None

    if not (isinstance(secrets, dict) and secrets):
        # R1: row exists but purpose not in allowed_purposes -> use common key anyway.
        # If purpose IS allowed but secrets still unavailable (decrypt fail / empty / missing),
        # do not re-read (would duplicate logs) — fall through to legacy (plan 3.1.8).
        cred = None
        try:
            cred = _models.SystemBrokerCredential.objects.filter(provider='dnse').first()
        except Exception as exc:
            logger.error('DNSE system credential row lookup failed purpose=%s error_type=%s', p, type(exc).__name__)
            cred = None
        if cred is not None:
            allowed = cred.allowed_purposes or []
            if p not in allowed:
                _warn_purpose_not_allowed(p)
                try:
                    secrets = cred.get_secrets()
                except Exception as exc:
                    logger.error('DNSE system credential read failed purpose=%s error_type=%s', p, type(exc).__name__)
                    secrets = None

    if isinstance(secrets, dict) and secrets:
        ov_k = secrets.get(f'{p}_client_id')
        ov_s = secrets.get(f'{p}_client_secret')
        if ov_k and ov_s:
            return (str(ov_k), str(ov_s), 'system_broker')
        if ov_k or ov_s:
            # Half-override: ignore override, use common key.
            logger.warning('DNSE credential override incomplete purpose=%s; using common key', p)
        api_key = secrets.get('client_id') or secrets.get('api_key')
        api_secret = secrets.get('client_secret') or secrets.get('api_secret')
        if api_key and api_secret:
            return (str(api_key), str(api_secret), 'system_broker')

    logger.warning('DNSE system credential unavailable purpose=%s; falling back to legacy admin credential', p)
    creds = None
    try:
        creds = _models.get_system_provider_credentials()
    except Exception as exc:
        logger.error('DNSE legacy credential lookup failed purpose=%s error_type=%s', p, type(exc).__name__)
        creds = None
    if creds and creds[0] and creds[1]:
        return (str(creds[0]), str(creds[1]), 'legacy_admin')
    logger.warning('DNSE credentials unavailable purpose=%s: no system or legacy credential', p)
    return None
