"""S4: SSOT định tuyến provider theo domain (ROUTING-BY-STRENGTH-0121).

Bảng `DOMAIN_PROVIDER_ROUTING` là constant code-level, KHÔNG seed DB/SOC: nó chứa
bất biến an toàn (DNSE cấm company/financials/daily; corporate_actions chỉ VCI)
nên operator không được phép phá bằng config tay. SOC/preferred_provider chỉ là
FILTER + log: config không thể đổi thứ tự bảng, thêm provider ngoài bảng, hay
đưa DNSE vào domain cấm.

Kill-switch `PROVIDER_ROUTING_V2_ENABLED`: production default ON; TESTING default
OFF trừ khi env set tường minh (cùng pattern S1 `PROVIDER_BUDGET_ENABLED` / S2
`PROVIDER_CIRCUIT_V2_ENABLED`).
"""
from __future__ import annotations

import logging
import os

logger = logging.getLogger(__name__)

DOMAIN_PROVIDER_ROUTING: dict[str, tuple[str, ...]] = {
    'intraday': ('DNSE', 'VCI', 'KBS'),
    'intraday_tape_history': ('DNSE',),
    'daily': ('VCI', 'KBS'),
    'price_board': ('VCI', 'KBS'),
    'company': ('KBS', 'VCI'),
    'financials': ('KBS', 'VCI'),
    'corporate_actions': ('VCI',),
    'listing': ('VCI', 'KBS', 'DNSE'),
}

SUPPORTED_PROVIDERS = ('VCI', 'KBS', 'DNSE', 'SSI')

# DNSE chỉ được là nguồn dữ liệu thị trường ở các domain còn lại (intraday,
# price_board, listing); company/financials/daily là bất biến an toàn.
DNSE_FORBIDDEN_DOMAINS = frozenset({'daily', 'company', 'financials'})

# Domain không bao giờ fallback: chain chỉ 1 provider.
SINGLE_PROVIDER_DOMAINS = frozenset({'intraday_tape_history', 'corporate_actions'})

_SSI_KEY_ENVS = ('VNBROKER_BROKER_SSI_API_KEY', 'VNBROKER_BROKER_SSI_API_SECRET')

_TRUE_VALUES = ('1', 'true', 'yes', 'on')


def _is_testing() -> bool:
    from django.conf import settings

    return bool(getattr(settings, 'TESTING', False))


def routing_v2_enabled() -> bool:
    """Kill-switch. Default true; TESTING default legacy trừ khi env true tường minh."""
    explicit = os.environ.get('PROVIDER_ROUTING_V2_ENABLED')
    if _is_testing():
        return explicit is not None and str(explicit).strip().lower() in _TRUE_VALUES
    if explicit is None:
        return True
    return str(explicit).strip().lower() in _TRUE_VALUES


def normalize_provider(value) -> str:
    return str(value or '').strip().upper()


def provider_available(provider: str) -> bool:
    """SSI cần key mới dùng được (khác VCI/KBS keyless) — khớp adapter."""
    if normalize_provider(provider) == 'SSI':
        return all(os.environ.get(name, '').strip() for name in _SSI_KEY_ENVS)
    return True


def _log_ignored(domain: str, provider: str, origin: str) -> None:
    """Log đúng mã lý do cho 1 provider config bị loại khỏi chain."""
    if provider not in SUPPORTED_PROVIDERS:
        logger.warning(
            'PROVIDER_ROUTING_UNSUPPORTED domain=%s provider=%s origin=%s',
            domain, provider, origin,
        )
        return
    if provider == 'DNSE' and domain in DNSE_FORBIDDEN_DOMAINS:
        logger.warning(
            'PROVIDER_ROUTING_DNSE_FORBIDDEN domain=%s provider=DNSE origin=%s',
            domain, origin,
        )
        return
    if provider not in DOMAIN_PROVIDER_ROUTING.get(domain, ()):
        logger.warning(
            'PROVIDER_ROUTING_CONFIG_IGNORED domain=%s provider=%s origin=%s',
            domain, provider, origin,
        )
        return
    if not provider_available(provider):
        logger.warning(
            'PROVIDER_ROUTING_UNAVAILABLE domain=%s provider=%s origin=%s',
            domain, provider, origin,
        )


def get_provider_chain(
    domain: str,
    *,
    preferred: str | None = None,
    soc_config: dict | None = None,
) -> list[str]:
    """Trả chain provider đã sanitize cho domain (bảng thắng, config chỉ filter/log).

    - domain lạ => [] (caller fail-closed, không gọi provider).
    - preferred/SOC provider ngoài bảng, DNSE ở domain cấm, provider unavailable
      => bị loại kèm log; không đổi thứ tự bảng.
    - Chain rỗng sau sanitize => [provider hợp lệ đầu bảng] + log FAIL_CLOSED.
    """
    domain_key = str(domain or '').strip().lower()
    table = DOMAIN_PROVIDER_ROUTING.get(domain_key)
    if not table:
        logger.warning('PROVIDER_ROUTING_UNKNOWN_DOMAIN domain=%s', domain_key or '<empty>')
        return []

    soc = soc_config or {}
    config_sources: list[tuple[str, str]] = []
    if preferred:
        config_sources.append((normalize_provider(preferred), 'preferred'))
    soc_preferred = normalize_provider(soc.get('preferred_provider'))
    if soc_preferred:
        config_sources.append((soc_preferred, 'soc.preferred_provider'))
    for item in soc.get('fallback_providers') or []:
        normalized = normalize_provider(item)
        if normalized:
            config_sources.append((normalized, 'soc.fallback_providers'))
    for provider, origin in config_sources:
        _log_ignored(domain_key, provider, origin)

    chain = [provider for provider in table if provider_available(provider)]
    if not chain:
        logger.warning(
            'PROVIDER_ROUTING_FAIL_CLOSED domain=%s provider=%s',
            domain_key, table[0],
        )
        return [table[0]]
    return chain
