"""G0.2/C02 + C-01: short-lived single-use WS/SSE handshake tickets.

Khong dung DB migration — ticket song trong Django cache (60s, xoa ngay khi dung).
Human session (JWT/session) lay ticket qua POST /core/v1/auth/ws-ticket/ roi noi WS/SSE
bang ?ticket=. Machine PAT chi duoc mint khi co scope `ws:realtime` (2026-11-20);
ticket machine mang flag `machine=True`, TTL ngan hon va phai strip quyen o moi redeem
site. Client cu van co ?token=<raw_pat> tuong thich nguoc qua TLS (deprecated).
"""
import logging
import secrets

from django.contrib.auth import get_user_model
from django.core.cache import cache

from identity_access.ws_auth_metrics import record_ws_auth

logger = logging.getLogger(__name__)

WS_TICKET_TTL_S = 60
# Machine PAT tickets are short-lived: demo WS handshake only, never SSE admin.
WS_TICKET_MACHINE_TTL_S = 30

_fallback_warned = False


def ws_query_token_compat_enabled() -> bool:
    """Flag giai doan 1 (default True): ?token= compat con bat.

    Đọc qua settings mỗi lần gọi (settings lấy từ env lúc khởi động) để
    override_settings/test và flip env ở B9 đều có hiệu lực. Slice này
    KHÔNG flip mặc định.
    """
    from django.conf import settings

    return bool(getattr(settings, 'WS_ALLOW_QUERY_TOKEN_COMPAT', True))


def _cache_key(ticket: str) -> str:
    return f"ws_ticket:{ticket}"


def issue_ws_ticket(
    user_id, tenant_id=None, timeout_s: int = WS_TICKET_TTL_S,
    machine: bool = False, service_account_id=None,
):
    """Cap ticket 1 lan dung. Tra ve (ticket, expires_in).

    `machine=True` danh dau ticket cap cho service account (khong phai human session).
    Moi redeem site PHAI goi `strip_machine_privileges` de tranh escalation (O2/2026-11-15).
    """
    ticket = secrets.token_urlsafe(32)
    payload = {
        "user_id": user_id,
        "tenant_id": tenant_id,
        "machine": bool(machine),
        "service_account_id": service_account_id,
    }
    cache.set(_cache_key(ticket), payload, timeout=timeout_s)
    return ticket, timeout_s


def _redeem_fallback(key):
    """get+delete không nguyên tử — chỉ dùng khi cache không có GETDEL (LocMem)."""
    global _fallback_warned
    if not _fallback_warned:
        _fallback_warned = True
        logger.warning(
            'ws_ticket redeem fallback get+delete: GETDEL unavailable cache=%s',
            type(cache).__name__,
        )
    payload = cache.get(key)
    if payload is not None:
        cache.delete(key)
    return payload


def redeem_ws_ticket(ticket):
    """Doi ticket lay payload; tra None neu sai/het han/da dung (single-use, nguyên tử GETDEL)."""
    if not ticket or not isinstance(ticket, str):
        return None
    key = _cache_key(ticket)
    # shortcut: dua vao internal API cua Django RedisCache (_cache.get_client +
    # _cache._serializer). Upgrade khi Django doi API hoac co helper chinh thuc.
    try:
        client = cache._cache.get_client()
    except AttributeError:
        return _redeem_fallback(key)
    getdel = getattr(client, 'getdel', None)
    if getdel is None:
        return _redeem_fallback(key)
    raw = getdel(cache.make_key(key))
    if raw is None:
        return None
    # GETDEL tra raw bytes do serializer cua cache sinh ra — bat buoc decode,
    # neu khong payload la bytes va moi redeem site se TypeError (fail-closed).
    return cache._cache._serializer.loads(raw)


def strip_machine_privileges(user, payload):
    """Strip staff/superuser on a machine ticket, in-memory only (no DB write).

    `redeem` loads the user fresh from DB, which restores privileges that
    `apply_pat_user_privileges` had stripped for machine PAT (resolve_tenant.py:216-226).
    Applying this before DRF permission checks closes that escalation path.
    """
    if isinstance(payload, dict) and payload.get("machine"):
        user.is_staff = False
        user.is_superuser = False
    return user


def _user_from_token_token(token: str):
    from identity_access.models import CorePATCredential

    if not token:
        return None
    cred = CorePATCredential.resolve_from_raw_secret(token)
    if cred and cred.effective_status == CorePATCredential.StatusChoices.ACTIVE:
        return cred.service_account.tenant.owner_user
    return None


def resolve_user_from_ws_query(query_string: str):
    """Giai user tu query WS: uu tien ?ticket= (single-use), fallback ?token= khi flag bat."""
    for part in (query_string or "").split("&"):
        if part.startswith("ticket="):
            payload = redeem_ws_ticket(part[7:])
            if not payload:
                return None
            try:
                user = get_user_model().objects.get(pk=payload["user_id"])
                return strip_machine_privileges(user, payload)
            except Exception:
                return None
    if not ws_query_token_compat_enabled():
        return None
    for part in (query_string or "").split("&"):
        if part.startswith("token="):
            return _user_from_token_token(part[6:])
    return None


def resolve_ws_identity(query_string: str):
    """Additive helper: identity + auth_method without changing the legacy API.

    `resolve_user_from_ws_query()` keeps returning User|None so existing ticket
    tests (which assert `.id`) stay valid. The single-use ticket is redeemed
    exactly once — through the legacy function called below.
    """
    user = resolve_user_from_ws_query(query_string)
    if user is None:
        return None
    parts = (query_string or "").split("&")
    method = 'ticket' if any(part.startswith('ticket=') for part in parts) else 'token'
    # Telemetry S5b: chi dem auth thanh cong (user da resolve xong).
    record_ws_auth(method, 'ws')
    return {'user': user, 'auth_method': method}
