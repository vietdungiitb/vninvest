"""
VNInvest Core — Django settings.

Uses environment variables for all secrets/infrastructure.
Default DATABASE_URL uses SQLite for local testing convenience.
"""
import os
import sys

# TESTING must be an EXACT argv-token match, never a substring match.
# The previous implementation was:
#     TESTING = 'test' in sys.argv or any('test' in arg for arg in sys.argv)
# The second clause is a substring match over EVERY argv entry, so ANY argument
# merely CONTAINING "test" flipped TESTING on - e.g. `gunicorn --config
# /etc/gunicorn/testing_gunicorn_conf.py` or a logfile argument `logs/testing.log`.
# Consequence: CACHES was silently swapped to a per-process LocMemCache
# (see the `if TESTING:` block below), which makes every rate-limit counter
# local to one worker process - so a multi-worker deployment got N x the
# intended quota - and DEFAULT_THROTTLE_CLASSES was emptied, disabling every
# throttle in the system in production.
# Escape hatch: set DJANGO_TESTING=true/false explicitly.
_testing_env = os.environ.get("DJANGO_TESTING", "").strip().lower()
if _testing_env:
    TESTING = _testing_env in ("1", "true", "yes")
else:
    # Exact membership of the token "test" (covers `manage.py test` and its
    # subcommand/label arguments), not "test" appearing inside another token.
    TESTING = "test" in sys.argv[1:]

import dj_database_url
from django.contrib.auth.hashers import PBKDF2PasswordHasher
from django.core.exceptions import ImproperlyConfigured

from .env_validation import (
    get_frontend_url,
    prod_cookie_security_settings,
    validate_production_settings,
)


# ---------------------------------------------------------------------------
# Test-only: hasher nhanh. KHONG bao gio chay ngoai test runner.
# ---------------------------------------------------------------------------
# Do la: `manage.py test` tao user trong `setUp` cua tung test, moi user mot lan
# hash. Hasher mac dinh cua Django la PBKDF2 o mat do cao, do la **2,06 s / lan**
# (do bang lenh, khong phai uoc luong) — cong chay 15 test het **87 s**, dung
# 5,8 s/test. Nhan gap 2104 test o `src/*/tests/` va khong bao gio chay duoc.
#
# `iterations=1` giu nguyen thuat toan PBKDF2 (khong doi sang MD5) va giam
# xuong **0,0001 s / lan** — nhanh **20.000 lan**. Tests kiem tra logic, khong
# kiem tra do ben cua PBKDF2; `test_password_hash` la noi thu hash duoc thu thu.
#
# dieu kien: `TESTING` (tinh o :22-28) — tu dat `DJANGO_TESTING=true` hoac
# `test` xuat hien trong argv. `env_validation` chan production dung secret
# mac dinh, nen mot production process that se khong bao gio phai di qua day.
class _FastTestPBKDF2PasswordHasher(PBKDF2PasswordHasher):
    iterations = 1


if TESTING:
    PASSWORD_HASHERS = ['vninvest_core.settings._FastTestPBKDF2PasswordHasher']

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

_secret_key_default = 'dev-only-insecure-key-replace-in-production'
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', _secret_key_default)
DEBUG = os.environ.get('DJANGO_DEBUG', 'false').strip().lower() in ('1', 'true', 'yes')

_ad_signing_secret_default = 'dev-ad-signing-secret-replace-in-production'
CORE_AD_SIGNING_SECRET = os.environ.get('CORE_AD_SIGNING_SECRET', _ad_signing_secret_default if DEBUG else '').strip() or (_ad_signing_secret_default if DEBUG else '')

# SM-P1.3: ALLOWED_HOSTS — must be explicitly set in production (no wildcard default).
_allowed_hosts_raw = os.environ.get('DJANGO_ALLOWED_HOSTS', '*' if DEBUG else '').split(',')
ALLOWED_HOSTS = [h.strip() for h in _allowed_hosts_raw if h.strip()]

if not DEBUG:
    if not ALLOWED_HOSTS or ALLOWED_HOSTS == ['*']:
        raise ImproperlyConfigured(
            "DJANGO_ALLOWED_HOSTS must be set to an explicit non-wildcard value in production. "
            "Set DJANGO_ALLOWED_HOSTS env var (comma-separated)."
        )
    if SECRET_KEY == _secret_key_default:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be changed from the insecure default in production."
        )
    _pat_pepper = os.environ.get('CORE_PAT_PEPPER', '')
    if not _pat_pepper:
        raise ImproperlyConfigured(
            "CORE_PAT_PEPPER must be set in production for secure PAT hashing."
        )
    del _pat_pepper

# S5b CREDENTIAL-HARDENING-0122: gate ?token= tren WS/SSE. Giai doan 1 mac dinh
# true (giu hanh vi cu); chi flip false qua env sau AC4 (rolling 7 ngay token=0
# tai ca 5 diem) + widget/mobile ticket-only, boi Owner/coordinator o B9.
WS_ALLOW_QUERY_TOKEN_COMPAT = (
    os.environ.get('WS_ALLOW_QUERY_TOKEN_COMPAT', 'true').strip().lower()
    in ('1', 'true', 'yes', 'on')
)

# BL-02: Password strength — Django validators, always on (incl. dev).
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 10}},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

# C4 Fix: Validate all required environment variables in production
validate_production_settings(DEBUG)

# BL-02: Session/cookie/transport security — secure-by-default in prod,
# explicit insecure values rejected (fail-closed). Dev keeps Django defaults.
if not DEBUG:
    globals().update(prod_cookie_security_settings())
else:
    SESSION_COOKIE_AGE = int(os.environ.get('DJANGO_SESSION_COOKIE_AGE', '1209600') or '1209600')

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'drf_spectacular',
    'drf_spectacular_sidecar',
    'corsheaders',
    'django_celery_beat',
    # SFI-B7: WebSocket support
    'channels',
    'vninvest_core.apps.VninvestCoreConfig',  # Project-level app for management commands
    'identity_access',
    'market_serving',
    'signal_intelligence',
    'commercial',
    'tenant_lifecycle',
    'ops_audit',
    'data_ingest',
    'advisory',
    'ai_agents',
    'user_workspace',
    'market_data',
    'service_ops',
    'support',
    'advertising',
    'ai_analytics',
]

MIDDLEWARE = [
    'ops_audit.middleware.RequestTraceMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'corsheaders.middleware.CorsMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'identity_access.middleware.TenantResolutionMiddleware',
    'identity_access.middleware.TenantQuotaMiddleware',
    'identity_access.middleware.RateLimitHeadersMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
]

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        # `DIRS` được tra **trước** `APP_DIRS`. Bắt buộc cho lớp trình bày
        # admin: loader `app_directories` duyệt `INSTALLED_APPS` theo thứ tự và
        # `django.contrib.admin` đứng ĐẦU, nên template `admin/*.html` đặt trong
        # app của ta sẽ **không bao giờ** được tìm thấy nếu chỉ dựa vào
        # `APP_DIRS`.
        # Đã đo, không giả định — probe 2026-10-10 trước khi thêm dòng này:
        #   engines["django"].get_template("admin/base.html").origin.name
        #   => ...\.venv\...\django\contrib\admin\templates\admin\base.html
        # Ngoài `admin/`, thư mục này không chứa template nào khác ⇒ không thay
        # đổi hành vi của bất kỳ template nào đang chạy.
        # Chi tiết: docs/PLAN_DJANGO_ADMIN_UIUX_20261010.md §3.2 và §6 (N2 đã sửa).
        'DIRS': [os.path.join(BASE_DIR, 'vninvest_core', 'templates')],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                # Nhóm menu theo nghiệp vụ + số liệu dashboard cho `/admin/`.
                # Rẻ: đọc `admin.site._registry` trong bộ nhớ, 0 truy vấn DB.
                'vninvest_core.admin_ui.context_processors.admin_ui',
            ],
        },
    },
]

ROOT_URLCONF = 'vninvest_core.urls'
WSGI_APPLICATION = 'vninvest_core.wsgi.application'

# Trust the reverse proxy termination so Django sees the public HTTPS scheme
# and host when performing CSRF origin checks and secure redirects.
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = True

# client_ip holds the private-range default consumed by TRUSTED_PROXY_IPS below.
# Imported here rather than duplicating the networks as a literal so there is
# exactly one definition of "which peers do we trust by default".
from vninvest_core import client_ip

# Reverse proxies whose forwarded headers we are willing to believe.
# Consumed by vninvest_core.client_ip.get_client_ip(), which is the single source
# of truth for the client IP. Entries may be a plain address ("10.0.4.7") or a
# CIDR network ("10.0.0.0/8" for a whole Docker bridge); both are supported.
#
# THE PREVIOUS "empty means trust nothing" DEFAULT WAS A PLATFORM-WIDE DoS.
# In this deployment the app container is reached only through the nginx
# container on a private Docker network, so REMOTE_ADDR is the *nginx container
# address*, not a client address. With the list empty, get_client_ip() therefore
# returned that one address for EVERY request in the deployment, and every rate
# limiter collapsed into a single global bucket: the 4th registration and the 6th
# login on the whole platform per minute were refused regardless of who sent
# them. That is the exact inverse of the spoofing hole it was meant to close --
# not "the attacker picks the IP" but "everyone shares one".
#
# So: UNSET now means "trust the private ranges", which is the correct peer set
# for a containerised deployment where the app port is bound to 127.0.0.1 and is
# not reachable from an untrusted network. An EMPTY value is still honoured
# literally (trust nothing), and vninvest_core.checks turns that into a hard
# production error so it can never ship silently again.
#
# Example: TRUSTED_PROXY_IPS=127.0.0.1,::1,10.0.0.0/8
_trusted_proxy_ips_env = os.environ.get('TRUSTED_PROXY_IPS')
if _trusted_proxy_ips_env is None:
    TRUSTED_PROXY_IPS = list(client_ip.DEFAULT_TRUSTED_PROXY_NETWORKS)
else:
    TRUSTED_PROXY_IPS = [ip.strip() for ip in _trusted_proxy_ips_env.split(',') if ip.strip()]

DATABASES = {
    'default': {
        **dj_database_url.config(
            default=os.environ.get(
                'CORE_DATABASE_URL',
                'sqlite:///' + os.path.join(BASE_DIR, 'core_dev.sqlite3'),
            )
        ),
        'CONN_MAX_AGE': int(os.environ.get('CORE_DB_CONN_MAX_AGE', '60')),
    },
}

# SFI-B1.4: Legacy backend URL — core-api transparent proxy forwards unmatched /api/* here.
# Single source of truth (BL-08: merged duplicate assignment); may be empty (proxy then 502s).
LEGACY_BACKEND_URL = os.environ.get('LEGACY_BACKEND_URL', '').strip().rstrip('/')

# Legacy read-only connection for materializers (cutover period).
# Set LEGACY_DATABASE_URL in env; if absent, materializers run in degraded/skip mode.
_legacy_db_url = os.environ.get('LEGACY_DATABASE_URL', '')
if _legacy_db_url:
    DATABASES['legacy_readonly'] = {
        **dj_database_url.parse(_legacy_db_url),
        'CONN_MAX_AGE': int(os.environ.get('LEGACY_DB_CONN_MAX_AGE', '30')),
    }

# SM-P2.1: CoreRouter — routes core model writes to 'default'; blocks writes to legacy_readonly.
DATABASE_ROUTERS = ['vninvest_core.db_router.CoreRouter']

# SFI-B2.1: Email backend — use SMTP in production, console fallback for dev/test.
EMAIL_BACKEND = os.environ.get(
    'EMAIL_BACKEND',
    'django.core.mail.backends.console.EmailBackend',
)
EMAIL_HOST = os.environ.get('EMAIL_HOST', 'mailpit')
EMAIL_PORT = int(os.environ.get('EMAIL_PORT', '1025'))
EMAIL_USE_TLS = os.environ.get('EMAIL_USE_TLS', 'false').lower() in ('1', 'true', 'yes')
EMAIL_HOST_USER = os.environ.get('EMAIL_HOST_USER', '')
EMAIL_HOST_PASSWORD = os.environ.get('EMAIL_HOST_PASSWORD', '')
DEFAULT_FROM_EMAIL = os.environ.get('DEFAULT_FROM_EMAIL', 'noreply@vninvest.local')

# C4 Fix: FRONTEND_URL — required in production, defaults to localhost:3000 in dev
FRONTEND_URL = get_frontend_url(DEBUG)

# SaaS Native User Registration & Chống Spam settings (Slice 2)
BLOCKED_DISPOSABLE_DOMAINS = {
    'mailinator.com', '10minutemail.com', 'yopmail.com', 'trashmail.com', 
    'guerrillamail.com', 'tempmail.com', 'temp-mail.org', 'sharklasers.com', 
    'getairmail.com', '10minutemail.co', 'tempmail.net'
}
TURNSTILE_SECRET_KEY = os.environ.get('TURNSTILE_SECRET_KEY', '').strip()
# Public site key rendered into the FE widget. Agent D (FE) reads it from VITE_*;
# this is the backend's copy of the same value, kept for parity/validation.
TURNSTILE_SITE_KEY = os.environ.get('TURNSTILE_SITE_KEY', '').strip()
# Fail-closed in production: enforced unless explicitly disabled.
# Historical bug: this value was assigned a SECOND time near the bottom of the
# file (old line 792) as
#     STRICT_TURNSTILE_ENFORCEMENT = os.environ.get(
#         'STRICT_TURNSTILE_ENFORCEMENT', 'false').lower() == 'true'
# The second assignment won (later wins), and its default was 'false', so with
# DEBUG=False and the env var UNSET the effective value was False - i.e. the
# correct fail-closed default computed here was silently thrown away and
# Turnstile verification was skipped on every registration in production.
# That duplicate has been removed; this is now the only definition.
STRICT_TURNSTILE_ENFORCEMENT = (
    # `.strip().lower()` TRUOC khi `or` — neu chi `os.environ.get(...) or default`
    # thi chuoi toan khoang trang la truthy, `.strip().lower()` ra `''`, roi
    # `'' in ('true',...)` = False => TAT strict o production, vo hieu hoa
    # `apps.py:38-45`. `docker-compose ${VAR:-}` tao ra chuoi rong nen truong
    # hop nay la that, khong phai phong do.
    # Rong (sau strip) = "chua dat" => default `not DEBUG`.
    (os.environ.get('STRICT_TURNSTILE_ENFORCEMENT') or '').strip().lower()
    or str(not DEBUG).strip().lower()
) in ('true', '1', 'yes')


# SFI-B5: AI Advisory configuration — all credentials from env; never hardcoded.
OPENAI_API_KEY = os.environ.get('OPENAI_API_KEY', '')
OPENAI_DEFAULT_MODEL = os.environ.get('OPENAI_DEFAULT_MODEL', 'gpt-4o-mini')
ADVISORY_TOKEN_BUDGET = int(os.environ.get('ADVISORY_TOKEN_BUDGET', '2000'))
AI_FALLBACK_DAILY_QUOTA = int(os.environ.get('AI_FALLBACK_DAILY_QUOTA', '5'))
# R4.3 AC2: retention `AIAuditLog`. Mặc định 365 ngày — audit log là **dấu vết
# kiểm toán** nên giữ lâu hơn `AITrace` (90 ngày), và vẫn phải có trần vì
# PIPL/ISO 27001 yêu cầu giới hạn thời gian lưu dữ liệu hành vi.
# Giá trị vô nghĩa (0/âm) bị chặn ở `advisory/audit_retention.py` — KHÔNG mặc định
# rơi về "xoá hết".
AI_AUDIT_RETENTION_DAYS = int(os.environ.get('AI_AUDIT_RETENTION_DAYS', '365'))

# Advertising & Trademark admin feature flag (gradual rollout).
# Set ADVERTISING_ADMIN_ENABLED=false to hide the admin panel and revoke
# its CASL abilities entirely. Defaults to enabled.
ADVERTISING_ADMIN_ENABLED = os.environ.get(
    'ADVERTISING_ADMIN_ENABLED', 'true'
).strip().lower() in ('1', 'true', 'yes')

# COC-56: SOC health probe endpoints (P0) — allows real HTTP probing per domain/service_key.
# Example: SOC_HEALTH_ENDPOINTS='{"vnbroker":"http://vnbroker:8080/health","prefetch":"http://prefetch:8080/health"}'
# or per service_key: '{"vnbroker_quote":"http://..."}'. Empty = no HTTP probe (DB-only, legacy).
import json as _json_health

try:
    _raw_health_endpoints = _json_health.loads(os.environ.get('SOC_HEALTH_ENDPOINTS', '{}') or '{}')
    SOC_HEALTH_ENDPOINTS = _raw_health_endpoints if isinstance(_raw_health_endpoints, dict) else {}
except _json_health.JSONDecodeError:
    SOC_HEALTH_ENDPOINTS = {}
SOC_HEALTH_PROBE_TIMEOUT_SECONDS = int(os.environ.get('SOC_HEALTH_PROBE_TIMEOUT_SECONDS', '5') or '5')
# Phase 3 Step 5: SLO alert dedup cooldown (hours). Prevents alert storms on repeated degradation status.
SOC_ALERT_COOLDOWN_HOURS = int(os.environ.get('SOC_ALERT_COOLDOWN_HOURS', '4') or '4')
# Phase 3 Step 3: default SLO availability target (99.9%).
SOC_SLO_TARGET = float(os.environ.get('SOC_SLO_TARGET', '0.999') or '0.999')

# Stripe Billing Integration
STRIPE_SECRET_KEY = os.environ.get('STRIPE_SECRET_KEY', '')
STRIPE_WEBHOOK_SECRET = os.environ.get('STRIPE_WEBHOOK_SECRET', '')

# Broker secret key (versioned, independent of SECRET_KEY per D-15)
BROKER_SECRET_KEY = os.environ.get('BROKER_SECRET_KEY', '')
STRIPE_PUBLISHABLE_KEY = os.environ.get('STRIPE_PUBLISHABLE_KEY', '')

# Stripe Price IDs mapping (plan_code -> Stripe Price ID)
STRIPE_PRICE_IDS = {
    'starter': os.environ.get('STRIPE_PRICE_ID_STARTER', ''),
    'pro': os.environ.get('STRIPE_PRICE_ID_PRO', ''),
    'enterprise': os.environ.get('STRIPE_PRICE_ID_ENTERPRISE', ''),
}

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Ho_Chi_Minh'
USE_I18N = False
USE_TZ = True

# Test discovery: repo co HAI test root — `backend/tests/` va
# `src/<app>/tests/`. DiscoverRunner mac dinh chi thay 24%-ben dau nen
# `manage.py test` chi chay 724/2 225 test (147 file tu 12 app bi bo qua
# trong suot bao cao truoc day). Runner nay gop ca hai.
# Chi dat khi dang chay lenh `test` — runtime khong dung den.
if 'test' in sys.argv:
    TEST_RUNNER = 'vninvest_core.test_runner.AppTestRunner'

STATIC_URL = '/static/'
STATIC_ROOT = os.path.join(BASE_DIR, 'staticfiles')
STORAGES = {
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    'staticfiles': {'BACKEND': 'whitenoise.storage.CompressedManifestStaticFilesStorage'},
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

REST_FRAMEWORK = {
    'DEFAULT_PAGINATION_CLASS': 'rest_framework.pagination.CursorPagination',
    'PAGE_SIZE': 50,
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'identity_access.authentication.CorePATAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
        'identity_access.permissions.IsTenantActive',
    ],
    'DEFAULT_RENDERER_CLASSES': [
        'rest_framework.renderers.JSONRenderer',
    ],
    # URLs already carry the public API version (/core/v1/*), and disabling
    # namespace-based negotiation keeps drf-spectacular from generating an empty schema.
    # A5 Fix: Custom exception handler for standard error envelopes (Constitution R4)
    'EXCEPTION_HANDLER': 'vninvest_core.exceptions.core_api_exception_handler',
    'DEFAULT_SCHEMA_CLASS': 'drf_spectacular.openapi.AutoSchema',
    'DEFAULT_THROTTLE_CLASSES': [
        'identity_access.throttles.PATRateThrottle',
        'rest_framework.throttling.UserRateThrottle',
    ] if not TESTING else [],
    'DEFAULT_THROTTLE_RATES': {
        'user': '999999/day' if TESTING else ('999999/day' if DEBUG else '1000/hour'),
        'ingest_admin_trigger': '999999/day' if TESTING else '10/hour',
        # D03/D04: DNSE backfill throttle (AGENTS §14.9)
        'system_backfill_trigger': '999999/day' if TESTING else '30/hour',
        'user_backfill_trigger': '999999/day' if TESTING else '5/hour',
        # Independent realtime polling bucket — does not consume 'user' quota
        'realtime_data': '999999/day' if TESTING else '120/min',
        # Independent SOC operator read bucket — does not consume 'user' quota
        'soc_operator_read': '999999/day' if TESTING else '120/min',
        # Alert-center signals bucket (D6) — per-view throttle on signal_intelligence alert views.
        'signals': '999999/day' if TESTING else '60/min',
        # Independent SOC stream bucket — SSE long-lived fallback, 60/min connect limit (F4)
        'soc_stream': '999999/day' if TESTING else '60/min',
        # Independent alert-center stream bucket — user-scoped SSE (S7), mirrors soc_stream
        'alert_center_stream': '999999/day' if TESTING else '60/min',
        # Independent auth-bootstrap bucket — /auth/me/ and capabilities must never
        # be blocked by operational polling exhausting the global 'user' bucket
        'auth_bootstrap': '999999/day' if TESTING else '60/min',
        'notification': '999999/day' if TESTING else '3/second',
        'tenant_invite': '999999/day' if TESTING else '10/hour',
        'advisory_refresh': '999999/day' if TESTING else '10/hour',
        # R0.11 — bucket riêng cho đặt lệnh chứng khoán. Không dùng chung
        # bucket 'user' để một vòng poll nặng của client khác không chặn nhầm
        # việc đặt lệnh, và ngược lại spam đặt lệnh không làm cạn quota khác.
        'broker_order': '999999/day' if TESTING else '30/min',
    },
}

ADVISORY_MANUAL_TRIGGER_COOLDOWN_SECONDS = 60
ADVISORY_MANUAL_TRIGGER_USER_COOLDOWN_SECONDS = 10
ADVISORY_TOKEN_BUDGET = 2000

SPECTACULAR_SETTINGS = {
    'TITLE': 'VNInvest Core API',
    'DESCRIPTION': 'OpenAPI schema cho VNInvest Core — market data, signals, advisory.',
    'VERSION': '1.0.0',
    'SERVE_INCLUDE_SCHEMA': False,
    'COMPONENT_SPLIT_REQUEST': True,
    'SORT_OPERATIONS': False,
    'SWAGGER_UI_DIST': 'SIDECAR',
    'SWAGGER_UI_FAVICON_HREF': 'SIDECAR',
    'REDOC_DIST': 'SIDECAR',
}

CORS_ALLOW_ALL_ORIGINS = False
# SM-P1.4: CORS_ALLOWED_ORIGINS must be explicit in production.
# In dev (DEBUG=True) with no env var, allow localhost origins for convenience.
_cors_origins_default = (
    'http://localhost:3000,http://127.0.0.1:3000,'
    'http://localhost:5173,http://127.0.0.1:5173,'
    'http://localhost:80,http://127.0.0.1:80,'
    'http://localhost,http://127.0.0.1'
) if DEBUG else ''
_cors_origins_raw = os.environ.get('CORS_ALLOWED_ORIGINS', _cors_origins_default)
CORS_ALLOWED_ORIGINS = [o.strip() for o in _cors_origins_raw.split(',') if o.strip()]

if not DEBUG and not CORS_ALLOWED_ORIGINS:
    raise ImproperlyConfigured(
        "CORS_ALLOWED_ORIGINS must be set in production. "
        "Set CORS_ALLOWED_ORIGINS env var (comma-separated origins)."
    )

# Dynamic CORS allowance toggle for API endpoints (/core/v1/* and /api/*)
CORS_API_DYNAMIC_ALLOW = os.environ.get('CORS_API_DYNAMIC_ALLOW', 'true').strip().lower() in ('true', '1', 'yes')

# CSRF origin checks must know the public host(s) in production, but local dev
# should work out of the box on localhost without extra env wiring.
_csrf_trusted_origins_default = (
    'http://localhost,http://127.0.0.1,'
    'http://localhost:80,http://127.0.0.1:80,'
    'http://localhost:3000,http://127.0.0.1:3000,'
    'http://localhost:3001,http://127.0.0.1:3001,'
    'http://localhost:5173,http://127.0.0.1:5173,'
    'http://localhost:8080,http://127.0.0.1:8080'
) if DEBUG else ''
_csrf_trusted_origins_raw = os.environ.get('CSRF_TRUSTED_ORIGINS', _csrf_trusted_origins_default)
CSRF_TRUSTED_ORIGINS = [o.strip() for o in _csrf_trusted_origins_raw.split(',') if o.strip()]

if not DEBUG and not CSRF_TRUSTED_ORIGINS:
    raise ImproperlyConfigured(
        "CSRF_TRUSTED_ORIGINS must be set in production. "
        "Set CSRF_TRUSTED_ORIGINS env var (comma-separated origins)."
    )

REDIS_URL = os.environ.get('REDIS_URL', 'redis://localhost:6379/1')

# S3 DNSE WS realtime (DNSE-WS-REALTIME-0121) - DB primary: VnbrokerRuntimeConfig.extra['dnse_ws']; env secondary override.
DNSE_WS_ENABLED = os.environ.get('DNSE_WS_ENABLED', 'false').lower() in ('1', 'true', 'yes', 'on')
DNSE_WS_SESSION_ONLY = os.environ.get('DNSE_WS_SESSION_ONLY', 'true').lower() in ('1', 'true', 'yes', 'on')
DNSE_WS_HOT_SYMBOLS = os.environ.get('DNSE_WS_HOT_SYMBOLS', 'VNM,VCB,HPG')
DNSE_WS_BOARDS = os.environ.get('DNSE_WS_BOARDS', 'G1')
DNSE_WS_RECONNECT_BEFORE_HOURS = float(os.environ.get('DNSE_WS_RECONNECT_BEFORE_HOURS', '7.5'))
DNSE_WS_GAP_THRESHOLD_SECONDS = int(os.environ.get('DNSE_WS_GAP_THRESHOLD_SECONDS', '60'))
DNSE_WS_GAP_CATCHUP_MAX_SYMBOLS = int(os.environ.get('DNSE_WS_GAP_CATCHUP_MAX_SYMBOLS', '20'))
DNSE_WS_STREAM_MAXLEN_TICKS = int(os.environ.get('DNSE_WS_STREAM_MAXLEN_TICKS', '500'))
DNSE_WS_LEADER_LOCK_TTL = int(os.environ.get('DNSE_WS_LEADER_LOCK_TTL', '30'))
DNSE_WS_REDIS_MEMORY_GUARD_MB = int(os.environ.get('DNSE_WS_REDIS_MEMORY_GUARD_MB', '512'))
DNSE_WS_MAX_STREAM_KEYS = int(os.environ.get('DNSE_WS_MAX_STREAM_KEYS', '200'))

# S7 depth chart (DEPTH-CHART-0122) - doc hash depth do S3 ghi; flag default off = payload cu nguyen ven.
DEPTH_CHART_WS_ENABLED = os.environ.get('DEPTH_CHART_WS_ENABLED', 'false').lower() in ('1', 'true', 'yes', 'on')
DEPTH_CHART_STALE_SECONDS = int(os.environ.get('DEPTH_CHART_STALE_SECONDS', '60'))


# CPS-P01: Global market-data daily bootstrap policy for missing coverage symbols.
GLOBAL_MARKET_DATA_DAILY_BOOTSTRAP_DAYS_DEFAULT = 365
GLOBAL_MARKET_DATA_DAILY_BOOTSTRAP_DAYS_MIN = 1
GLOBAL_MARKET_DATA_DAILY_BOOTSTRAP_DAYS_MAX = 3650
try:
    _daily_bootstrap_days_raw = int(
        os.environ.get(
            'GLOBAL_MARKET_DATA_DAILY_BOOTSTRAP_DAYS',
            str(GLOBAL_MARKET_DATA_DAILY_BOOTSTRAP_DAYS_DEFAULT),
        )
    )
except (TypeError, ValueError):
    _daily_bootstrap_days_raw = GLOBAL_MARKET_DATA_DAILY_BOOTSTRAP_DAYS_DEFAULT
GLOBAL_MARKET_DATA_DAILY_BOOTSTRAP_DAYS = max(
    min(_daily_bootstrap_days_raw, GLOBAL_MARKET_DATA_DAILY_BOOTSTRAP_DAYS_MAX),
    GLOBAL_MARKET_DATA_DAILY_BOOTSTRAP_DAYS_MIN,
)

# SM-P2.4: Django cache layer using Redis.
CACHES = {
    'default': {
        'BACKEND': 'django.core.cache.backends.redis.RedisCache',
        'LOCATION': REDIS_URL,
        'TIMEOUT': int(os.environ.get('CACHE_DEFAULT_TTL', '60')),
        'KEY_PREFIX': 'core',
    },
}

CELERY_BROKER_URL = REDIS_URL
CELERY_RESULT_BACKEND = REDIS_URL
CELERY_TASK_SERIALIZER = 'json'
CELERY_RESULT_SERIALIZER = 'json'
CELERY_TIMEZONE = TIME_ZONE
# P3: Disable broker connection pool — prevents pool exhaustion under long-running ASGI.
CELERY_BROKER_POOL_LIMIT = None

import sys

if TESTING:
    CELERY_TASK_ALWAYS_EAGER = True
    try:
        import celery
        celery.current_app.conf.task_always_eager = True
    except Exception:
        pass
    CACHES = {
        'default': {
            'BACKEND': 'django.core.cache.backends.locmem.LocMemCache',
            'LOCATION': 'unique-snowflake',
        }
    }


# SM-P2.2: Beat schedule for materializer tasks + realtime data collection.
from celery.schedules import crontab

from vninvest_core.queue_policy import SCHEDULER_QUEUE_MAP, TASK_ROUTES

CELERY_TASK_ROUTES = TASK_ROUTES

# S9 BACKPRESSURE-OBS-0122: routing split + backpressure/observability knobs
QUEUE_ROUTING_SPLIT_ENABLED = os.environ.get('QUEUE_ROUTING_SPLIT_ENABLED', 'true').lower() in {'1', 'true', 'yes', 'on'}
BULK_QUEUE_MAX_DEPTH = int(os.environ.get('BULK_QUEUE_MAX_DEPTH', '1000'))
BUDGET_ALERT_REMAINING_PCT = float(os.environ.get('BUDGET_ALERT_REMAINING_PCT', '20'))
QUEUE_LAG_MIN_SPAN_MIN = float(os.environ.get('QUEUE_LAG_MIN_SPAN_MIN', '5'))
QUEUE_STALL_WINDOW_MIN = int(os.environ.get('QUEUE_STALL_WINDOW_MIN', '10'))
QUEUE_SAMPLE_INTERVAL_SECONDS = int(os.environ.get('QUEUE_SAMPLE_INTERVAL_SECONDS', '60'))
# B8 r2 R3 (plan §6.6/§10): stall chi xet khi depth toi thieu; rollback observability bang env nay.
QUEUE_STALL_MIN_DEPTH = int(os.environ.get('QUEUE_STALL_MIN_DEPTH', '10'))
QUEUE_OBS_ENABLED = os.environ.get('QUEUE_OBS_ENABLED', 'true').lower() in {'1', 'true', 'yes', 'on'}


CELERY_BEAT_SCHEDULE = {
    # R2.6: probe sức khoẻ deployment định kỳ. AC2 yêu cầu 3 lần thất bại liên
    # tiếp mới tắt ⇒ chu kỳ 5 phút nghĩa là phải hỏng liên tục ~15 phút.
    'probe-ai-deployments-health': {
        'task': 'advisory.probe_deployments_health',
        'schedule': 300.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP['probe-ai-deployments-health']},
    },
    # R3.1 AC6: retention AITrace >90 ngày. Task có hàm rồi mà không có beat thì
    # là code chết — dữ liệu sẽ tích lại vô hạn.
    'purge-ai-traces': {
        'task': 'advisory.purge_ai_traces',
        'schedule': 86400.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP['purge-ai-traces']},
    },
    # R4.3 AC2: retention `AIAuditLog` — task RIÊNG, không gộp với trace, vì xoá
    # nhầm audit log là mất dấu vết kiểm toán.
    'purge-ai-audit-logs': {
        'task': 'advisory.purge_ai_audit_logs',
        'schedule': 86400.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP['purge-ai-traces']},
    },
    'flush-quota-counters': {
        'task': 'commercial.tasks.flush_quota_counters',
        'schedule': 60.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP['flush-quota-counters']},
    },
    'snapshot-quota-history': {
        'task': 'commercial.tasks.snapshot_quota_history',
        'schedule': crontab(minute=55, hour=23),
        'options': {'queue': SCHEDULER_QUEUE_MAP['snapshot-quota-history']},
    },
    'aggregate-api-call-rollup': {
        'task': 'ops_audit.tasks.aggregate_api_call_rollup',
        'schedule': 300.0,  # every 5 minutes
        'options': {'queue': SCHEDULER_QUEUE_MAP['aggregate-api-call-rollup']},
    },
    'flush-pat-audit-log': {
        'task': 'identity_access.tasks.flush_pat_audit_log',
        'schedule': 10.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP['flush-pat-audit-log']},
    },
    'cross-ref-pat-audit-events': {
        'task': 'identity_access.tasks.cross_ref_pat_audit_events',
        'schedule': 60.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP['cross-ref-pat-audit-events']},
    },
    'generate-monthly-invoices': {
        'task': 'commercial.tasks.generate_monthly_invoices',
        'schedule': crontab(day_of_month='1', hour='0', minute='5'),
        'options': {'queue': SCHEDULER_QUEUE_MAP['generate-monthly-invoices']},
    },
    'check-overdue-invoices': {
        'task': 'commercial.tasks.check_overdue_invoices',
        'schedule': crontab(hour='8', minute='0'),
        'options': {'queue': SCHEDULER_QUEUE_MAP['check-overdue-invoices']},
    },
    'auto-expire-trials': {
        'task': 'tenant_lifecycle.tasks.auto_expire_trials',
        'schedule': crontab(hour='1', minute='0'),
        'options': {'queue': SCHEDULER_QUEUE_MAP['auto-expire-trials']},
    },
    'auto-suspend-quota-overflow': {
        'task': 'tenant_lifecycle.tasks.auto_suspend_quota_overflow',
        'schedule': 3600.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP['auto-suspend-quota-overflow']},
    },
    'process-outbox-events-30s': {
        'task': 'data_ingest.tasks.process_outbox_events',
        'schedule': 30.0,  # Runs every 30 seconds
        'options': {'queue': SCHEDULER_QUEUE_MAP['process-outbox-events-30s']},
    },
    'send-trial-expiry-warning': {
        'task': 'tenant_lifecycle.tasks.send_trial_expiry_warning',
        'schedule': crontab(hour='9', minute='0'),
        'options': {'queue': SCHEDULER_QUEUE_MAP['send-trial-expiry-warning']},
    },
    'check-usage-thresholds': {
        'task': 'commercial.tasks.check_usage_thresholds',
        'schedule': 300.0,  # every 5 minutes
        'options': {'queue': SCHEDULER_QUEUE_MAP['check-usage-thresholds']},
    },
    # Slice C7: this was the ONLY code path that downgrades a tenant off a paid
    # plan, and it was never in CELERY_BEAT_SCHEDULE -- so a cancelled starter
    # subscription kept its paid entitlements forever. It now re-prices the current
    # period's QuotaRecord on downgrade and writes a TenantLifecycleEvent.
    'manage-subscriptions-lifecycle-hourly': {
        'task': 'commercial.tasks.manage_subscriptions_lifecycle',
        'schedule': 3600.0,  # hourly
        'options': {'queue': SCHEDULER_QUEUE_MAP['manage-subscriptions-lifecycle-hourly']},
    },
    # EmailVerificationToken gains a row per registration AND per resend, and
    # nothing else ever deletes one. The prune task existed but was not scheduled,
    # so the table grew without bound while its unit tests kept passing (they call
    # the task directly). Off the hour so it does not pile onto the other beat
    # entries at :00.
    'prune-email-verification-tokens-hourly': {
        'task': 'identity_access.email_tasks.prune_email_verification_tokens',
        'schedule': crontab(minute='17'),
        'options': {'queue': SCHEDULER_QUEUE_MAP['prune-email-verification-tokens-hourly']},
    },
    'auto-deprovision-stale': {
        'task': 'tenant_lifecycle.tasks.auto_deprovision_stale',
        'schedule': crontab(day_of_week='0', hour='2', minute='0'),
        'options': {'queue': SCHEDULER_QUEUE_MAP['auto-deprovision-stale']},
    },
    # === Materializer tasks (market_serving) ===
    # Corrective live-measured: full snapshot run đo được 7+ phút (3100 DailyPrice queries
    # + 1551 update_or_create) > interval 60s → tự flood. Interval env-tunable default 300s
    # + bulk rewrite ở vnbroker_materializer (2 batch queries + 1 bulk upsert). Tên job giữ
    # nguyên để không vỡ contract (beat_reconcile đồng bộ interval số).
    'materialize-symbol-snapshot-60s': {
        'task': 'market_serving.materializers.materialize_symbol_snapshot',
        'schedule': float(os.getenv('SNAPSHOT_INTERVAL_SECONDS', '300') or 300),
        'options': {'queue': SCHEDULER_QUEUE_MAP['materialize-symbol-snapshot-60s']},
        'expire_seconds': int(os.getenv('SNAPSHOT_EXPIRE_SECONDS', '600') or 600),
    },
    'materialize-pre-open-snapshots-20m': {
        'task': 'market_serving.materializers.materialize_pre_open_snapshots',
        'schedule': crontab(hour=8, minute=40, day_of_week='1-5'),  # 08:40 ICT = pre-open -20m
        'options': {'queue': SCHEDULER_QUEUE_MAP['materialize-pre-open-snapshots-20m']},
    },
    # S6 / REQ-BE-M09: doi soat 6 bat bien luc 17:30 ICT (ngay thuong), sau writer
    # DailyPrice 17:05 (:784). Key gi nguyen '...-1515' vi con reference trong
    # docs/evidence/market-data-integrity/s6-gates.md:13 — doi key se vo contract.
    'reconcile-market-data-invariants-1515': {
        'task': 'market_serving.reconcile_market_data_invariants_daily',
        'schedule': crontab(hour=17, minute=30, day_of_week='1-5'),
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('reconcile-market-data-invariants-1515', 'enrichment_offhours')},
    },
    'materialize-session-facts-5m': {
        'task': 'market_serving.materializers.materialize_session_facts',
        'schedule': 300.0,  # every 5 minutes
        'options': {'queue': SCHEDULER_QUEUE_MAP['materialize-session-facts-5m']},
        'expire_seconds': 300,
    },
    # === Native SaaS realtime prefetch (replaces legacy portfolio prefetch) ===
    # Slice B (QueueRecovery): expire_seconds = per-message TTL (giây) mà beat_reconcile.py
    # đồng bộ vào PeriodicTask.expire_seconds (django-celery-beat 2.9+: worker discard tin quá hạn
    # lúc pop — broker list vẫn tích trong downtime nhưng drain tức thì sau restart, không thực thi cũ).
    'schedule-realtime-prefetch-shards': {
        'task': 'market_serving.realtime_prefetch.schedule_realtime_prefetch_shards',
        'schedule': 3.0,  # every 3 seconds (main scheduler)
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('schedule-realtime-prefetch-shards', 'realtime_prefetch')},
        'expire_seconds': int(os.getenv('REALTIME_SCHEDULER_EXPIRE_SECONDS', '30') or 30),
    },
    
    # S3 DNSE WS realtime (DNSE-WS-REALTIME-0121): leader ensure + bridge
    # Bridge 5s trong phien (task tu no-op khi khong co stream); drain van chay 5s (nhe).
    'ensure-dnse-ws-stream-60s': {
        'task': 'market_data.tasks.run_dnse_ws_stream_task',
        'schedule': 60.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('ensure-dnse-ws-stream-60s', 'realtime_stream')},
        'expire_seconds': 55,
    },
    'bridge-dnse-ws-ticks-5s': {
        'task': 'market_data.tasks.bridge_dnse_ws_ticks',
        'schedule': 5.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('bridge-dnse-ws-ticks-5s', 'realtime_prefetch')},
        # KHONG dat expire_seconds: Celery discard message het han voi log "Discarding
        # revoked task" khi backlog > expiry (live 2026-12-21). Bridge idempotent qua
        # consumer group + dedup entry ID nen chay tre van an toan hon la mat viec.
    },

    # === Ops/Admin tasks ===
    # SM-P5.5: Daily DB backup at 02:00 AM Hanoi time
    'daily-db-backup-2am': {
        'task': 'ops_audit.tasks.daily_db_backup',
        'schedule': crontab(hour=2, minute=0),
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('daily-db-backup-2am', 'enrichment_offhours')},
    },

    # === S9 BACKPRESSURE-OBS-0122 queue observability ===
    # B8 r2 N1: o realtime_scheduler (queue_policy queue_observability_scheduler),
    # khong phai default `celery` backlog lon. expire_seconds < chu ky de task tre
    # tu huy: sampler 60s -> 55s; health 300s -> 240s.
    'sample-queue-depths-60s': {
        'task': 'service_ops.sample_queue_depths',
        'schedule': 60.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('sample-queue-depths-60s', 'realtime_scheduler')},
        'expire_seconds': 55,
    },
    'check-queue-alert-health-5m': {
        'task': 'service_ops.check_queue_alert_health',
        'schedule': 300.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('check-queue-alert-health-5m', 'realtime_scheduler')},
        'expire_seconds': 240,
    },

    # === Market-data SSOT queue-tier scheduler ===
    # The task runs every 30s and evaluates tier-specific runtime cadence from ServiceConfig.
    'market-data-queue-tier-scheduler-30s': {
        'task': 'service_ops.run_market_data_queue_tier_scheduler',
        'schedule': 30.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('market-data-queue-tier-scheduler-30s', 'manual_on_demand')},
    },
    'market-data-parity-snapshot-retention-cleanup-hourly': {
        'task': 'service_ops.cleanup_market_data_parity_snapshots',
        'schedule': 3600.0,
        'options': {
            'queue': SCHEDULER_QUEUE_MAP.get(
                'market-data-parity-snapshot-retention-cleanup-hourly',
                'manual_on_demand',
            )
        },
    },
    # P19: monitor retention health anomalies and emit alert-center system alerts every 2h
    'market-data-parity-retention-health-monitor-2h': {
        'task': 'service_ops.monitor_market_data_parity_retention_health',
        'schedule': 7200.0,
        'options': {
            'queue': SCHEDULER_QUEUE_MAP.get(
                'market-data-parity-retention-health-monitor-2h',
                'manual_on_demand',
            )
        },
    },
    'reconcile-stale-running-service-run-logs-5m': {
        'task': 'service_ops.reconcile_stale_running_service_run_logs',
        'schedule': 300.0,
        'options': {
            'queue': SCHEDULER_QUEUE_MAP.get(
                'reconcile-stale-running-service-run-logs-5m',
                'manual_on_demand',
            )
        },
    },
    'reconcile-beat-schedule-5m': {
        'task': 'service_ops.reconcile_beat_schedule_ssot',
        'schedule': 300.0,
        'options': {'queue': 'manual_on_demand'},
        'kwargs': {},
    },
    # === Task thăm dò sức khỏe hệ thống dịch vụ SOC ===
    'service-ops-health-check-60s': {
        'task': 'service_ops.health_check_all_services',
        'schedule': 60.0,
        'options': {
            'queue': SCHEDULER_QUEUE_MAP.get(
                'service-ops-health-check-60s',
                'manual_on_demand',
            )
        },
    },

    # === C1: Native ingest — price board every 60s ===
    # Replaces legacy-worker as sole SymbolSnapshot update source.
    # Corrective live-measured: full run đo được 144s > 60s (tự flood). Interval env-tunable,
    # default 180s + coverage xoay vòng 1/3 (full refresh ~9 phút). Đổi tên job giữ nguyên để
    # không vỡ contract (beat_reconcile đồng bộ interval số, xem beat_reconcile.py).
    'ingest-price-board-60s': {
        'task': 'data_ingest.tasks.fetch_and_upsert_price_board',
        'schedule': float(os.getenv('PRICE_BOARD_INTERVAL_SECONDS', '180') or 180),
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('ingest-price-board-60s', 'enrichment_eod')},
        'expire_seconds': int(os.getenv('PRICE_BOARD_EXPIRE_SECONDS', '300') or 300),
    },

    # === C2: Native intraday tick hydration — every 5 minutes ===
    # Persistent counterpart of the price-cache prefetch (C1).
    # Same SSOT GlobalSymbolRegistry universe → fetch_intraday_tape (KBS/VCI/DNSE)
    # → bulk_create IntradayTick.  After hydration, the existing
    # detect-whale-alerts-5m and materialize-session-facts-5m tasks
    # pick up fresh rows automatically — closing the gap where IntradayTick
    # for the current session was only filled by the weekly DNSE backfill.
    # schedule_realtime_prefetch_shards also enqueues this with throttling
    # as belt-and-suspenders (see realtime_prefetch.py hydrate leg).
    # Corrective v4: beat warm (full→hot-only sau Slice C) vẫn đẻ 2 chunk/5 phút trong khi
    # hydrate-leg đã cover hot/10 phút — trùng lặp. Interval env-tunable (reconcile sync số).
    'warm-intraday-realtime-5m': {
        'task': 'data_ingest.tasks.warm_intraday_universe',
        'schedule': float(os.getenv('WARM_INTRADAY_BEAT_INTERVAL_SECONDS', '300') or 300),
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('warm-intraday-realtime-5m', 'realtime_catchup')},
        'expire_seconds': int(os.getenv('WARM_INTRADAY_EXPIRE_SECONDS', '600') or 600),
    },

    # === Daily OHLCV backfill — after HOSE close (17:00 ICT = UTC+7) ===
    # Upserts 10 days (delta) of daily candles for all tracked symbols via VCI.
    # Deep history is covered by weekly deep-history-bootstrap (1825 days).
    'daily-backfill-prices-1700': {
        'task': 'data_ingest.tasks.backfill_daily_prices',
        'schedule': crontab(hour=17, minute=5),  # 17:05 ICT (UTC+7)
        'kwargs': {'days': 10, '_scheduler_job_key': 'daily-backfill-prices-1700'},
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('daily-backfill-prices-1700', 'enrichment_offhours')},
    },

    # === Corporate actions incremental sync — sau backfill giá (18:30 ICT) ===
    # Orchestrator dispatch từng mã có DailyPrice (~1899 trên staging), giãn 2s/mã.
    # Task cũ sync_corporate_actions(symbol) KHÔNG gọi trực tiếp từ beat:
    # beat kwargs chỉ có _scheduler_job_key ⇒ thiếu symbol (đã có test chặn).
    'sync-corporate-actions-nightly': {
        'task': 'data_ingest.tasks.sync_all_corporate_actions',
        'schedule': crontab(hour=18, minute=30),
        'kwargs': {'_scheduler_job_key': 'sync-corporate-actions-nightly'},
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('sync-corporate-actions-nightly', 'enrichment_offhours')},
    },

    # === S4: CafeF full-history rebase 19:00 ICT (sau CA sync 18:30) ===
    'rebase-cafef-nightly-1900': {
        'task': 'data_ingest.tasks.rebase_cafef_all_symbols',
        'schedule': crontab(hour=19, minute=0),
        'kwargs': {'_scheduler_job_key': 'rebase-cafef-nightly-1900'},
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('rebase-cafef-nightly-1900', 'backfill_bulk')},
    },

    # === S5: drift sentinel 20:00 ICT (sau rebase 19:00) ===
    'reconcile-cafef-drift-2000': {
        'task': 'data_ingest.tasks.reconcile_cafef_drift',
        'schedule': crontab(hour=20, minute=0),
        'kwargs': {'_scheduler_job_key': 'reconcile-cafef-drift-2000'},
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('reconcile-cafef-drift-2000', 'enrichment_offhours')},
    },

    # === S7: price integrity audit 21:00 ICT (sau drift 20:00) ===
    'audit-price-integrity-2100': {
        'task': 'data_ingest.tasks.audit_price_integrity_nightly',
        'schedule': crontab(hour=21, minute=0),
        'kwargs': {'_scheduler_job_key': 'audit-price-integrity-2100'},
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('audit-price-integrity-2100', 'enrichment_offhours')},
    },

    # === DNSE intraday tape backfill 90 ngày — Chủ nhật 01:00 ICT (Sat 18:00 UTC) ===
    # Orchestrator: resolve VN100, presence-check, queue missing (symbol, date) slots.
    # Subtasks chạy queue manual_on_demand; orchestrator chạy enrichment_offhours.
    # Enabled=True — chạy hàng tuần để fill gap tự động.
    'dnse-quarterly-backfill-intraday': {
        'task': 'data_ingest.tasks.enqueue_dnse_quarterly_backfill',
        'schedule': crontab(hour=1, minute=0, day_of_week=0),  # Sun 01:00 ICT
        'kwargs': {'days_back': 90, 'symbols_group': 'vn100_watchlist', '_scheduler_job_key': 'dnse-quarterly-backfill-intraday'},
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('dnse-quarterly-backfill-intraday', 'enrichment_offhours')},
    },
    # BE-02: EOD full-tape DNSE backfill/reconcile luc 15:20 ICT T2-T6.
    'reconcile-eod-full-tape-1520': {
        'task': 'data_ingest.tasks.reconcile_eod_full_tape_daily',
        'schedule': crontab(hour=15, minute=20, day_of_week='1-5'),
        'kwargs': {'days_back': 1, 'symbols_group': 'vn100_watchlist'},
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('reconcile-eod-full-tape-1520', 'enrichment_offhours')},
    },

    # === Deep history bootstrap — weekly Sun 03:00 ICT (Sat 20:00 UTC) ===
    # Fills OHLCV coverage gaps for all active global registry symbols.
    # Uses days=1825 (5 years) so newly registered symbols always get full depth.
    # Runs only once per week (off-market, off-peak) to avoid API quota pressure.
    'deep-history-bootstrap-weekly': {
        'task': 'data_ingest.tasks.backfill_daily_prices',
        'schedule': crontab(hour=3, minute=0, day_of_week=0),  # Sun 03:00 ICT
        'kwargs': {'days': 1825, '_scheduler_job_key': 'deep-history-bootstrap-weekly'},
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('deep-history-bootstrap-weekly', 'enrichment_offhours')},
    },

    # === Pre-5-year historical backfill to market inception — weekly Sun 04:00 ICT ===
    # Complements deep-history-bootstrap-weekly (latest 5 years) by filling older history
    # from market inception up to the day before the rolling 5-year window.
    'pre5y-history-backfill-weekly': {
        'task': 'data_ingest.tasks.backfill_pre5y_to_market_inception',
        'schedule': crontab(hour=4, minute=0, day_of_week=0),  # Sun 04:00 ICT
        'kwargs': {
            'market_inception_date': '2000-07-28',
            'recent_years': 5,
            '_scheduler_job_key': 'pre5y-history-backfill-weekly',
        },
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('pre5y-history-backfill-weekly', 'enrichment_offhours')},
    },

    # === P3-T03: Daily ingest_daily_prices (shadow run) ===
    # Wrapper around backfill_daily_prices with observability/monitoring.
    # Disabled by default; enable during shadow run (3-day parity testing).
    # Once parity is confirmed, remove 'daily-backfill-prices-1700' and keep this one.
    'ingest-daily-prices-1705': {
        'task': 'data_ingest.tasks.ingest_daily_prices',
        'schedule': crontab(hour=17, minute=10),  # 17:10 ICT
        'kwargs': {'days': 1},
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('ingest-daily-prices-1705', 'enrichment_eod')},
        'enabled': False,  # Disabled by default for P3-T03 (enable during shadow run)
    },

    # === Signal intelligence: market anomaly (price shock) detection — every 5 minutes ===
    # Generates UnifiedAlert for symbols with abs(price_change_pct) >= 1% from SymbolSnapshot.
    'detect-market-anomaly-alerts-5m': {
        'task': 'signal_intelligence.materializers.materialize_market_anomaly_alerts',
        'schedule': 300.0,  # every 5 minutes
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('detect-market-anomaly-alerts-5m', 'analytics_heavy')},
    },

    # === Signal intelligence: whale / dark flow detection from IntradayTick — every 5 minutes ===
    # Reads IntradayTick aggregates and creates OrderFlowEvent records (whale_buy, whale_sell, dark_flow).
    # Required for alert center to surface whale and dark flow alerts.
    'detect-whale-alerts-5m': {
        'task': 'signal_intelligence.tasks.detect_and_store_global_whale_alerts',
        'schedule': 300.0,  # every 5 minutes
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('detect_and_store_global_whale_alerts', 'analytics_heavy')},
        'expire_seconds': 300,
    },

    # === Signal intelligence: order flow imbalance detection — every 5 minutes ===
    'detect-order-flow-5m': {
        'task': 'signal_intelligence.tasks.detect_order_flow',
        'schedule': 300.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('detect_order_flow', 'analytics_heavy')},
        'expire_seconds': 300,
    },

    # === Signal intelligence: materialize whale feed → WhaleAlertCanonical + UnifiedAlert — every 5 min ===
    # Runs AFTER detect-whale-alerts-5m to convert OrderFlowEvent(whale_buy/sell) → WhaleAlertCanonical.
    'materialize-whale-feed-5m': {
        'task': 'signal_intelligence.materializers.materialize_whale_feed_aggregate',
        'schedule': 300.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('detect_and_store_global_whale_alerts', 'analytics_heavy')},
        'expire_seconds': 300,
    },

    # === Signal intelligence: materialize unified alerts (real) — every 2 minutes ===
    # NOTE: Overrides the NOOP placeholder in market_serving.materializers.
    # This is the real task that syncs WhaleAlertCanonical + OrderFlowEvent(dark_flow) → UnifiedAlert.
    'materialize-unified-alerts-signal-2m': {
        'task': 'signal_intelligence.materializers.materialize_unified_alerts',
        'schedule': 120.0,  # every 2 minutes
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('materialize-unified-alerts-signal-2m', 'analytics_heavy')},
        'expire_seconds': 120,
    },
    # === Signal intelligence: materialize AI signal alerts — every 5 minutes ===
    'materialize-ai-signal-alerts-5m': {
        'task': 'signal_intelligence.materializers.materialize_ai_signal_alerts',
        'schedule': 300.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('materialize-ai-signal-alerts-5m', 'analytics_heavy')},
    },
    # === Advisory: reset daily token budgets — daily at 00:00 (UTC+7 / Asia/Ho_Chi_Minh) ===
    'reset-daily-token-budgets-0000': {
        'task': 'advisory.reset_daily_token_budgets',
        'schedule': crontab(hour=0, minute=0),
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('reset-daily-token-budgets-0000', 'manual_on_demand')},
    },
    # === P2.4: screener scheduled run — every 5 minutes (Q6, D11) ===
    'screener-scheduled-run-5m': {
        'task': 'user_workspace.screener_tasks.screener_scheduled_run',
        'schedule': 300.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('screener-scheduled-run-5m', 'manual_on_demand')},
    },
    # Wave 1 B1.4: position-first sync da broker (read-only). Task tu kiem
    # quiet-hours/kill-switch luc chay (fail-closed) nen beat cu chay deu 30m.
    'broker-sync-positions-30m': {
        'task': 'user_workspace.sync_all_broker_positions_task',
        'schedule': 1800.0,
        'options': {'queue': SCHEDULER_QUEUE_MAP.get('broker-sync-positions-30m', 'enrichment_offhours')},
    },
}

# M3 (chuyển đổi giá): tạm dừng các writer DailyPrice/SymbolSnapshot trong cửa sổ
# persist (S3c–S5) để tránh ghi đè dữ liệu đã chuyển. Pacing仍需 giữ ở ingest CafeF.
if os.environ.get('PRICE_MIGRATION_PAUSED', '0') == '1':
    for _paused_key in (
        'daily-backfill-prices-1700',
        'deep-history-bootstrap-weekly',
        'pre5y-history-backfill-weekly',
        'sync-corporate-actions-nightly',
        'rebase-cafef-nightly-1900',
        'reconcile-cafef-drift-2000',
        'detect-market-anomaly-alerts-5m',
    ):
        CELERY_BEAT_SCHEDULE.pop(_paused_key, None)
    del _paused_key

# BL-15: resolve log format safely (unknown values fall back, never crash boot).
_LOG_FORMAT = os.environ.get('LOG_FORMAT', '').strip().lower()
if _LOG_FORMAT not in ('json', 'text'):
    _LOG_FORMAT = 'text' if DEBUG else 'json'
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'formatters': {
        'json': {'()': 'vninvest_core.json_logging.JsonFormatter'},
        'text': {'format': '[{asctime}] {levelname} {name}: {message}', 'style': '{'},
    },
    'handlers': {
        # BL-15: JSON in prod (default), plain text in dev unless overridden.
        'console': {
            'class': 'logging.StreamHandler',
            'formatter': _LOG_FORMAT,
        },
    },
    'root': {
        'handlers': ['console'],
        'level': 'WARNING',
    },
}
del _LOG_FORMAT

# SM-P5.3: Sentry error tracking.
_sentry_dsn = os.environ.get('SENTRY_DSN', '')
if _sentry_dsn:
    import sentry_sdk
    from sentry_sdk.integrations.celery import CeleryIntegration
    from sentry_sdk.integrations.django import DjangoIntegration
    sentry_sdk.init(
        dsn=_sentry_dsn,
        integrations=[DjangoIntegration(), CeleryIntegration()],
        traces_sample_rate=float(os.environ.get('SENTRY_TRACES_SAMPLE_RATE', '0.1')),
        send_default_pii=False,
        environment=os.environ.get('CORE_ENV', 'development'),
    )

# SM-P5.2: Django-Prometheus — exposes /metrics/ endpoint.
INSTALLED_APPS.append('django_prometheus')
MIDDLEWARE.insert(0, 'django_prometheus.middleware.PrometheusBeforeMiddleware')
MIDDLEWARE.append('django_prometheus.middleware.PrometheusAfterMiddleware')
# SFI-B7: Django Channels — Redis channel layer for WebSocket.
_redis_url = os.environ.get('REDIS_URL', 'redis://redis:6379/0')
CHANNEL_LAYERS = {
    'default': {
        'BACKEND': 'channels_redis.core.RedisChannelLayer',
        'CONFIG': {
            'hosts': [_redis_url],
        },
    },
}
ASGI_APPLICATION = 'vninvest_core.asgi.application'

# =========================================================================
# SAAS NATIVE USER REGISTRATION ANTI-ABUSE CONFIGURATIONS (R3 & R7)
# =========================================================================
# Registration rate limit thresholds (per minute)
REGISTER_IP_LIMIT_THRESHOLD = int(os.environ.get('REGISTER_IP_LIMIT_THRESHOLD', 3))
REGISTER_SUBNET_LIMIT_THRESHOLD = int(os.environ.get('REGISTER_SUBNET_LIMIT_THRESHOLD', 10))
REGISTER_EMAIL_LIMIT_THRESHOLD = int(os.environ.get('REGISTER_EMAIL_LIMIT_THRESHOLD', 2))

# Email verification settings
EMAIL_VERIFICATION_TOKEN_TTL_MINUTES = int(os.environ.get('EMAIL_VERIFICATION_TOKEN_TTL_MINUTES', 30))
EMAIL_VERIFICATION_MAX_ATTEMPTS = int(os.environ.get('EMAIL_VERIFICATION_MAX_ATTEMPTS', 5))
EMAIL_VERIFICATION_LOCKOUT_TIMEOUT = int(os.environ.get('EMAIL_VERIFICATION_LOCKOUT_TIMEOUT', 1800)) # 30 minutes in seconds
EMAIL_VERIFICATION_RESEND_COOLDOWN = int(os.environ.get('EMAIL_VERIFICATION_RESEND_COOLDOWN', 60)) # seconds

# Verification-email RESEND rate limit thresholds (per minute).
# These two were read via `getattr(django_settings, 'RESEND_IP_LIMIT_THRESHOLD', 3)`
# in identity_access/views/register.py but were defined NOWHERE - not in this
# file, not in any docker-compose file. Operators had no way to tune them: the
# getattr default was always in force. Defined here so the env vars are real.
RESEND_IP_LIMIT_THRESHOLD = int(os.environ.get('RESEND_IP_LIMIT_THRESHOLD', 3))
RESEND_SUBNET_LIMIT_THRESHOLD = int(os.environ.get('RESEND_SUBNET_LIMIT_THRESHOLD', 10))

# STRICT_TURNSTILE_ENFORCEMENT is intentionally NOT redefined here. It used to be
# assigned again in this block with a 'false' default, which silently overrode the
# fail-closed definition near the top of this file and disabled bot protection in
# production. Single definition only - see the comment at its definition.

# =========================================================================
# SAAS NATIVE USER LOGIN ANTI-ABUSE CONFIGURATIONS
# =========================================================================
# Login rate limit thresholds (per minute)
LOGIN_IP_LIMIT_THRESHOLD = int(os.environ.get('LOGIN_IP_LIMIT_THRESHOLD', 5))
LOGIN_SUBNET_LIMIT_THRESHOLD = int(os.environ.get('LOGIN_SUBNET_LIMIT_THRESHOLD', 15))
LOGIN_USER_LIMIT_THRESHOLD = int(os.environ.get('LOGIN_USER_LIMIT_THRESHOLD', 3))

