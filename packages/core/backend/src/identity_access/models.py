"""
Identity & Access models for packages/core.

Mirrors the logical shape of CoreTenant, CoreServiceAccount, CorePATCredential
from backend/portfolio/models.py, but lives in its own bounded context.

ISOLATION RULE: No imports from backend.portfolio or backend.* are allowed here.
"""
import hashlib
import hmac
import logging
import os
import secrets
from datetime import timedelta

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

logger = logging.getLogger(__name__)


def _generate_public_id(prefix: str) -> str:
    """Generate a short unique public identifier."""
    return f'{prefix}_{secrets.token_hex(10)}'


def _build_pat_secret(plan_code: str = 'free') -> str:
    """Generate a cryptographically secure PAT secret string with plan prefix."""
    return f'vni_{plan_code}_' + secrets.token_urlsafe(48)


def _extract_pat_prefix(raw_secret: str) -> str:
    """Return the first 12 characters of the PAT as the indexable prefix."""
    return str(raw_secret or '')[:12]


def _pat_peppers() -> list:
    """[current, previous?] — env-first, không bao giờ None/rỗng.

    settings.py validate CORE_PAT_PEPPER rồi `del` (không lưu vào settings),
    nên env là nguồn chính; settings fallback chỉ để test/override_settings.
    """
    from django.conf import settings

    current = (
        os.environ.get('CORE_PAT_PEPPER')
        or getattr(settings, 'CORE_PAT_PEPPER', None)
        or 'dev-pat-pepper-replace-in-production'
    )
    peppers = [current]
    previous = (
        os.environ.get('CORE_PAT_PEPPER_PREVIOUS')
        or getattr(settings, 'CORE_PAT_PEPPER_PREVIOUS', None)
    )
    if previous and previous != current:
        peppers.append(previous)
    return peppers


def _hash_pat_secret(raw_secret: str, pepper=None) -> str:
    """HMAC-SHA256 hash of the PAT secret; pepper mặc định = current."""
    if pepper is None:
        pepper = _pat_peppers()[0]
    return hmac.new(str(pepper).encode(), str(raw_secret).encode(), hashlib.sha256).hexdigest()


def verify_pat_secret(raw_secret: str, stored_hash: str):
    """Trả 'current' | 'previous' | None: pepper nào khớp stored_hash (constant-time)."""
    if not raw_secret or not stored_hash:
        return None
    for index, pepper in enumerate(_pat_peppers()):
        if hmac.compare_digest(str(stored_hash), _hash_pat_secret(raw_secret, pepper)):
            return 'current' if index == 0 else 'previous'
    return None


class CoreTenant(models.Model):
    class StatusChoices(models.TextChoices):
        ACTIVE = 'active', 'Active'
        TRIAL = 'trial', 'Trial'
        SUSPENDED = 'suspended', 'Suspended'
        DEPROVISIONED = 'deprovisioned', 'Deprovisioned'
        PENDING_ACTIVATION = 'pending_activation', 'Pending Activation'

    class PlanChoices(models.TextChoices):
        FREE = 'free', 'Free'
        STARTER = 'starter', 'Starter'
        PRO = 'pro', 'Pro'
        ENTERPRISE = 'enterprise', 'Enterprise'
        CUSTOM = 'custom', 'Custom'
        INTERNAL = 'internal', 'Internal (Staff)'

    public_id = models.CharField(
        max_length=36,
        unique=True,
        db_index=True,
        editable=False,
        verbose_name='Tenant public UUID',
    )
    owner_user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='core_tenant',
        verbose_name='Tenant owner',
    )
    tenant_code = models.CharField(
        max_length=96,
        unique=True,
        db_index=True,
        verbose_name='Tenant code',
    )
    display_name = models.CharField(max_length=120, verbose_name='Display name')
    plan = models.CharField(
        max_length=32,
        choices=PlanChoices.choices,
        default=PlanChoices.FREE,
        db_index=True,
    )
    status = models.CharField(
        max_length=32,
        choices=StatusChoices.choices,
        default=StatusChoices.ACTIVE,
        db_index=True,
    )
    features = models.JSONField(default=list, blank=True, verbose_name='Feature flags')
    trial_ends_at = models.DateTimeField(null=True, blank=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    suspended_at = models.DateTimeField(null=True, blank=True)
    billing_period_start = models.DateField(null=True, blank=True)
    billing_period_end = models.DateField(null=True, blank=True)
    
    # Stripe Billing Fields
    stripe_customer_id = models.CharField(max_length=128, unique=True, null=True, blank=True, db_index=True, verbose_name='Stripe Customer ID')
    stripe_subscription_id = models.CharField(max_length=128, null=True, blank=True, db_index=True, verbose_name='Stripe Subscription ID')
    stripe_price_id = models.CharField(max_length=128, null=True, blank=True, verbose_name='Stripe Price ID')
    stripe_current_period_end = models.DateTimeField(null=True, blank=True, verbose_name='Stripe Current Period End')
    stripe_cancel_at_period_end = models.BooleanField(default=False, verbose_name='Stripe Cancel at Period End')

    # API usage quotas (SFI-B2 compat — added to match existing DB schema)
    api_calls_limit = models.IntegerField(default=10000, verbose_name='API calls monthly limit')
    api_calls_used = models.IntegerField(default=0, verbose_name='API calls used this period')
    max_active_pats = models.IntegerField(default=-1, verbose_name='Max active PATs (-1 = unlimited)')
    gateway_rate_tier_override = models.JSONField(null=True, blank=True, verbose_name='Gateway rate tier override configuration')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Core Tenant'
        verbose_name_plural = 'Core Tenants'
        ordering = ['display_name', 'pk']
        indexes = [
            models.Index(fields=['status', 'plan']),
        ]

    def __str__(self):
        return f'{self.display_name} ({self.public_id})'

    @property
    def tenant_id(self) -> str:
        return self.public_id

    def save(self, *args, **kwargs):
        if not self.public_id:
            import uuid
            self.public_id = str(uuid.uuid4())
        super().save(*args, **kwargs)


class TenantSettings(models.Model):
    """Per-tenant display and locale preferences."""

    class ThemeChoices(models.TextChoices):
        DARK = 'dark', 'Dark'
        LIGHT = 'light', 'Light'

    class LocaleChoices(models.TextChoices):
        VI = 'vi', 'Tiếng Việt'
        EN = 'en', 'English'

    tenant = models.OneToOneField(
        CoreTenant,
        on_delete=models.CASCADE,
        related_name='settings',
        verbose_name='Tenant',
    )
    logo_url = models.URLField(blank=True, null=True, verbose_name='Logo URL')
    timezone = models.CharField(max_length=64, default='Asia/Ho_Chi_Minh', verbose_name='Timezone')
    locale = models.CharField(
        max_length=10,
        choices=LocaleChoices.choices,
        default=LocaleChoices.VI,
        verbose_name='Locale',
    )
    theme = models.CharField(
        max_length=20,
        choices=ThemeChoices.choices,
        default=ThemeChoices.DARK,
        verbose_name='Theme',
    )
    custom_domain = models.CharField(max_length=255, blank=True, null=True, verbose_name='Custom domain')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Tenant Settings'
        verbose_name_plural = 'Tenant Settings'

    def __str__(self):
        return f'Settings for {self.tenant.display_name}'


class CoreServiceAccount(models.Model):
    class StatusChoices(models.TextChoices):
        ACTIVE = 'active', 'Active'
        DISABLED = 'disabled', 'Disabled'

    public_id = models.CharField(
        max_length=36,
        unique=True,
        db_index=True,
        editable=False,
        verbose_name='Service account public id',
    )
    tenant = models.ForeignKey(
        CoreTenant,
        on_delete=models.CASCADE,
        related_name='service_accounts',
        verbose_name='Tenant',
    )
    name = models.CharField(max_length=120, verbose_name='Service account name')
    status = models.CharField(
        max_length=24,
        choices=StatusChoices.choices,
        default=StatusChoices.ACTIVE,
        db_index=True,
    )
    scopes = models.JSONField(default=list, blank=True, verbose_name='Allowed scopes')
    metadata = models.JSONField(default=dict, blank=True, verbose_name='Non-sensitive metadata')
    allowed_symbols = models.JSONField(default=list, blank=True, verbose_name='Allowed symbols for data access')
    features = models.JSONField(default=dict, blank=True, verbose_name='Feature flags for this service account')
    last_rotated_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Core Service Account'
        verbose_name_plural = 'Core Service Accounts'
        ordering = ['-created_at', '-pk']
        indexes = [
            models.Index(fields=['tenant', 'status']),
        ]
        # C5: get_or_create(tenant=..., name='default') is used in
        # views/register.py:139,288, views/sso.py:300, views_personal.py:50,
        # views/register.py helpers and data_ingest/tasks.py:3155. Without a
        # unique constraint Django's get_or_create is a SELECT-then-INSERT and is
        # NOT race-safe, so two concurrent requests mint two "default" accounts.
        # views/login.py:146 then picks .first() under ordering ['-created_at','-pk']
        # (i.e. the NEWEST) and attaches whichever scopes that row happens to carry
        # to the user's login PAT — the elevated set (ai:invoke, manage_pats) is
        # written by views/register.py:297-299. Migration 0028 merges existing
        # duplicates (re-pointing their PATs) before this constraint applies.
        constraints = [
            models.UniqueConstraint(
                fields=['tenant', 'name'],
                name='uniq_core_service_account_tenant_name',
            ),
        ]

    def __str__(self):
        return f'{self.name} ({self.status})'

    def save(self, *args, **kwargs):
        if not self.public_id:
            import uuid
            self.public_id = str(uuid.uuid4())
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        if self.scopes is not None and not isinstance(self.scopes, list):
            raise ValidationError({'scopes': 'scopes must be a list.'})
        if self.metadata is not None and not isinstance(self.metadata, dict):
            raise ValidationError({'metadata': 'metadata must be an object.'})


class CorePATCredential(models.Model):
    class StatusChoices(models.TextChoices):
        ACTIVE = 'active', 'Active'
        ROTATING = 'rotating', 'Rotating'
        REVOKED = 'revoked', 'Revoked'
        EXPIRED = 'expired', 'Expired'

    public_id = models.CharField(
        max_length=36,
        unique=True,
        db_index=True,
        editable=False,
        verbose_name='PAT public id',
    )
    service_account = models.ForeignKey(
        CoreServiceAccount,
        on_delete=models.CASCADE,
        related_name='pat_credentials',
        verbose_name='Service account',
    )
    issued_for_member = models.ForeignKey(
        'TenantMember',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='pat_credentials',
        verbose_name='Issued for tenant member',
    )
    label = models.CharField(max_length=120, blank=True, default='', verbose_name='Display label')
    token_prefix = models.CharField(max_length=12, db_index=True, verbose_name='Token prefix (first 12 chars)')
    token_secret_hash = models.CharField(max_length=64, unique=True, db_index=True, verbose_name='HMAC-SHA256 hash of token')
    scopes = models.JSONField(default=list, blank=True, verbose_name='Granted scope codes')
    status = models.CharField(
        max_length=24,
        choices=StatusChoices.choices,
        default=StatusChoices.ACTIVE,
        db_index=True,
    )
    is_human_session = models.BooleanField(default=False, db_index=True, verbose_name='Human login session PAT')
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True, verbose_name='Expiration timestamp')
    last_used_at = models.DateTimeField(null=True, blank=True, verbose_name='Last successful authentication')
    revoked_at = models.DateTimeField(null=True, blank=True, verbose_name='Revocation timestamp')
    revoked_reason = models.TextField(blank=True, default='', verbose_name='Reason for revocation')
    grace_until = models.DateTimeField(null=True, blank=True, verbose_name='Grace period end for rotation')
    audit_reason = models.TextField(blank=True, default='', verbose_name='Audit trail reason')
    allowed_cidr_blocks = models.JSONField(default=list, blank=True, verbose_name='Allowed CIDR blocks for IP whitelisting')

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Core PAT Credential'
        verbose_name_plural = 'Core PAT Credentials'
        ordering = ['-created_at', '-pk']
        indexes = [
            models.Index(fields=['service_account', 'status']),
            models.Index(fields=['token_prefix', 'status']),
            models.Index(fields=['is_human_session', 'status']),
        ]

    def __str__(self):
        return f'{self.label or self.token_prefix} ({self.status})'

    def save(self, *args, **kwargs):
        if not self.public_id:
            import uuid
            self.public_id = str(uuid.uuid4())
        super().save(*args, **kwargs)

    @property
    def effective_status(self) -> str:
        if self.status == self.StatusChoices.ACTIVE and self.expires_at and self.expires_at <= timezone.now():
            return self.StatusChoices.EXPIRED
        return self.status

    @property
    def revoked(self) -> bool:
        """Backward compatibility property for tests."""
        return self.status == self.StatusChoices.REVOKED

    @classmethod
    def resolve_from_raw_secret(cls, raw_secret: str):
        prefix = _extract_pat_prefix(raw_secret)
        candidates = cls.objects.select_related(
            'service_account__tenant', 'issued_for_member'
        ).filter(token_prefix=prefix)
        for credential in candidates:
            verdict = verify_pat_secret(raw_secret, credential.token_secret_hash)
            if verdict is None:
                continue
            if credential.status == cls.StatusChoices.REVOKED:
                break
            if verdict == 'previous':
                cls._rehash_on_use(credential, raw_secret)
            return credential
        return None

    @classmethod
    def _rehash_on_use(cls, credential, raw_secret: str) -> None:
        """Migrate PAT verify bằng pepper PREVIOUS sang current (fail-open).

        UPDATE lỗi vẫn trả credential (auth thành công) + log warning; không
        log pepper/hash/secret. Stamp last_used_at cùng lần lưu làm marker
        "đã dùng trong cửa sổ rotate" cho dormant gate (§6.4 bước 7).
        """
        from identity_access.ws_auth_metrics import record_pepper_legacy_verified

        logger.info('pat_pepper_legacy_verified credential_id=%s', credential.pk)
        record_pepper_legacy_verified()
        try:
            credential.token_secret_hash = _hash_pat_secret(raw_secret)
            credential.last_used_at = timezone.now()
            credential.save(update_fields=['token_secret_hash', 'last_used_at', 'updated_at'])
        except Exception as exc:
            logger.warning(
                'pat_pepper_rehash_failed credential_id=%s err=%s',
                credential.pk, type(exc).__name__,
            )

    @classmethod
    def issue_for_service_account(cls, service_account: CoreServiceAccount, scopes: list[str], expires_at=None, label: str = '', audit_reason: str = '', allowed_cidr_blocks: list[str] = None, is_human_session: bool = False, issued_for_member=None):
        from django.core.exceptions import ValidationError
        from django.utils import timezone

        tenant = service_account.tenant
        if tenant.max_active_pats != -1:
            now = timezone.now()
            active_count = cls.objects.filter(
                service_account__tenant=tenant,
                status=cls.StatusChoices.ACTIVE,
                expires_at__gt=now,
            ).count()
            if active_count >= tenant.max_active_pats:
                raise ValidationError(
                    f'Tenant has reached the limit of {tenant.max_active_pats} active PATs. '
                    f'Revoke or rotate an existing PAT before creating a new one.'
                )

        raw_secret = _build_pat_secret(tenant.plan)
        token_hash = _hash_pat_secret(raw_secret)
        token_prefix = _extract_pat_prefix(raw_secret)
        credential = cls.objects.create(
            service_account=service_account,
            label=label,
            token_prefix=token_prefix,
            token_secret_hash=token_hash,
            scopes=scopes,
            expires_at=expires_at,
            audit_reason=audit_reason,
            allowed_cidr_blocks=allowed_cidr_blocks or [],
            is_human_session=is_human_session,
            issued_for_member=issued_for_member,
        )
        return credential, raw_secret

    def mark_rotating(self, grace_period_seconds: int = 3600, reason: str = 'rotated'):
        from django.utils import timezone
        self.status = self.StatusChoices.ROTATING
        self.grace_until = timezone.now() + timedelta(seconds=grace_period_seconds)
        self.audit_reason = reason
        self.save(update_fields=['status', 'grace_until', 'audit_reason', 'updated_at'])
        return self.grace_until

    def revoke_pat(self, reason: str = 'revoked'):
        from django.utils import timezone
        self.status = self.StatusChoices.REVOKED
        self.revoked_at = timezone.now()
        self.revoked_reason = reason
        self.audit_reason = reason
        self.save(update_fields=['status', 'revoked_at', 'revoked_reason', 'audit_reason', 'updated_at'])

    def record_usage(self):
        from django.utils import timezone
        self.last_used_at = timezone.now()
        self.save(update_fields=['last_used_at', 'updated_at'])

    def mark_rotating(self, *, grace_period_seconds: int = 3600, reason: str = ''):
        grace_seconds = max(0, int(grace_period_seconds or 0))
        if grace_seconds == 0:
            self.revoke_pat(reason=reason)
            return None

        grace_until = timezone.now() + timedelta(seconds=grace_seconds)
        if self.expires_at and self.expires_at < grace_until:
            grace_until = self.expires_at

        self.status = self.StatusChoices.ROTATING
        self.expires_at = grace_until
        self.audit_reason = str(reason or '').strip()
        self.save(update_fields=['status', 'expires_at', 'audit_reason', 'updated_at'])
        return grace_until


class PATAuditLog(models.Model):
    """Per-PAT request audit log.

    Written asynchronously via a batch queue (see TenantQuotaMiddleware +
    flush_pat_audit_log task) so it never blocks the request hot path. Only
    PAT-authenticated requests are recorded.
    """

    AUTH_SOURCE_PAT = 'pat'
    AUTH_SOURCE_SESSION = 'session'
    AUTH_SOURCE_CHOICES = (
        (AUTH_SOURCE_PAT, 'PAT'),
        (AUTH_SOURCE_SESSION, 'Session'),
    )

    pat = models.ForeignKey(
        CorePATCredential,
        on_delete=models.CASCADE,
        related_name='audit_logs',
        verbose_name='PAT credential',
    )
    tenant = models.ForeignKey(
        CoreTenant,
        on_delete=models.CASCADE,
        related_name='pat_audit_logs',
        verbose_name='Tenant',
    )
    ip_address = models.GenericIPAddressField(null=True, blank=True, verbose_name='Client IP')
    endpoint = models.CharField(max_length=256, verbose_name='Endpoint path')
    method = models.CharField(max_length=8, verbose_name='HTTP method')
    status_code = models.SmallIntegerField(verbose_name='HTTP status code')
    user_agent = models.TextField(blank=True, default='', verbose_name='User agent')
    duration_ms = models.IntegerField(default=0, verbose_name='Request duration (ms)')
    auth_source = models.CharField(
        max_length=16,
        choices=AUTH_SOURCE_CHOICES,
        default=AUTH_SOURCE_PAT,
        verbose_name='Auth source',
    )
    occurred_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = 'PAT Audit Log'
        verbose_name_plural = 'PAT Audit Logs'
        db_table = 'identity_access_pat_audit_log'
        ordering = ['-occurred_at', '-pk']
        indexes = [
            models.Index(fields=['pat', 'occurred_at'], name='idx_pataudit_pat_occurred'),
            models.Index(fields=['tenant', 'occurred_at'], name='idx_pataudit_tenant_occ'),
            models.Index(fields=['ip_address'], name='idx_pataudit_ip'),
        ]

    def __str__(self):
        return f'{self.method} {self.endpoint} [{self.status_code}] by {self.pat_id}'


class UserProfile(models.Model):
    """
    Extended profile for a Django User within the SaaS core.

    Mirrors UserConfig from the legacy backend, but lives in core identity_access.
    Provides per-user display preferences and metadata for the SaaS platform.

    ISOLATION RULE: No FK to backend.portfolio models.
    """

    class LanguageChoices(models.TextChoices):
        VI = 'vi', 'Tiếng Việt'
        EN = 'en', 'English'

    class ThemeChoices(models.TextChoices):
        DARK = 'dark', 'Dark'
        LIGHT = 'light', 'Light'

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='core_profile',
        verbose_name='Người dùng',
    )
    tenant = models.ForeignKey(
        CoreTenant,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='user_profiles',
        verbose_name='Tenant',
    )
    display_name = models.CharField(max_length=120, blank=True, verbose_name='Tên hiển thị')
    avatar_url = models.URLField(max_length=500, blank=True, default='', verbose_name='Ảnh đại diện (URL)')
    language = models.CharField(
        max_length=8,
        choices=LanguageChoices.choices,
        default=LanguageChoices.VI,
        verbose_name='Ngôn ngữ',
    )
    theme = models.CharField(
        max_length=10,
        choices=ThemeChoices.choices,
        default=ThemeChoices.DARK,
        verbose_name='Chủ đề giao diện',
    )
    whale_alert_threshold = models.DecimalField(
        max_digits=12,
        decimal_places=0,
        default=500,
        verbose_name='Ngưỡng lệnh cá mập (triệu VNĐ)',
    )
    preferences = models.JSONField(default=dict, blank=True, verbose_name='Tuỳ chọn bổ sung')
    # Source field for migration tracking
    legacy_user_id = models.IntegerField(null=True, blank=True, db_index=True, verbose_name='Legacy user ID')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'User Profile'
        verbose_name_plural = 'User Profiles'

    def __str__(self) -> str:
        return f'UserProfile({self.user.username})'


class TenantCustomRole(models.Model):
    """
    Custom role for fine-grained tenant permission management.

    Permissions are stored as a list of strings (e.g. ['member:read', 'sa:write']).
    System roles (owner/admin/editor/viewer) are seeded via SYSTEM_ROLE_PERMISSIONS
    dict in resolve_tenant.py. Custom roles override system role permissions
    via TenantMember.custom_role FK.
    """
    public_id = models.CharField(
        max_length=36,
        unique=True,
        db_index=True,
        editable=False,
    )
    tenant = models.ForeignKey(
        'CoreTenant',
        on_delete=models.CASCADE,
        related_name='custom_roles',
    )
    name = models.CharField(max_length=64)
    permissions = models.JSONField(
        default=list,
        blank=True,
        help_text='List of permission tokens, e.g. ["member:read", "sa:write"]',
    )
    is_system = models.BooleanField(
        default=False,
        help_text='System roles cannot be edited/deleted by users.',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Tenant Custom Role'
        verbose_name_plural = 'Tenant Custom Roles'
        unique_together = [('tenant', 'name')]
        indexes = [
            models.Index(fields=['tenant', 'is_system']),
        ]

    def __str__(self) -> str:
        return f'{self.name} ({self.tenant.display_name})'

    def save(self, *args, **kwargs):
        if not self.public_id:
            import uuid
            self.public_id = str(uuid.uuid4())
        super().save(*args, **kwargs)


class TenantMember(models.Model):
    """
    Represents a user's membership in a tenant.
    
    Owner is implicitly a member (CoreTenant.owner_user) and is not required
    to have a TenantMember row. Other users become members by accepting invites.
    """
    class RoleChoices(models.TextChoices):
        OWNER = 'owner', 'Owner'
        ADMIN = 'admin', 'Admin'
        EDITOR = 'editor', 'Editor'
        VIEWER = 'viewer', 'Viewer'

    public_id = models.CharField(
        max_length=36,
        unique=True,
        db_index=True,
        editable=False,
    )
    tenant = models.ForeignKey(
        CoreTenant,
        on_delete=models.CASCADE,
        related_name='members',
    )
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='tenant_memberships',
    )
    role = models.CharField(
        max_length=32,
        choices=RoleChoices.choices,
        default=RoleChoices.VIEWER,
        db_index=True,
    )
    custom_role = models.ForeignKey(
        'TenantCustomRole',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='members',
        help_text='Custom role override. When set, permissions come from custom_role.permissions instead of system role.',
    )
    invited_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='tenant_invitations_sent',
    )
    joined_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Tenant Member'
        verbose_name_plural = 'Tenant Members'
        unique_together = [('tenant', 'user')]
        indexes = [
            models.Index(fields=['tenant', 'role']),
            models.Index(fields=['user', 'tenant']),
        ]

    def __str__(self) -> str:
        return f'{self.user.username} → {self.tenant.display_name} ({self.role})'

    def save(self, *args, **kwargs):
        if not self.public_id:
            import uuid
            self.public_id = str(uuid.uuid4())
        super().save(*args, **kwargs)


class TenantInvite(models.Model):
    """
    Represents a pending invitation for a user to join a tenant.
    
    Owner generates an invite token, sends it to the invitee (email), and 
    invitee accepts via `POST /api/core/v1/tenant-members/invites/{token}/accept/`.
    """
    class StatusChoices(models.TextChoices):
        PENDING = 'pending', 'Pending'
        ACCEPTED = 'accepted', 'Accepted'
        DECLINED = 'declined', 'Declined'
        EXPIRED = 'expired', 'Expired'

    public_id = models.CharField(
        max_length=36,
        unique=True,
        db_index=True,
        editable=False,
    )
    tenant = models.ForeignKey(
        CoreTenant,
        on_delete=models.CASCADE,
        related_name='invites',
    )
    invited_email = models.EmailField(max_length=254)
    invited_user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='tenant_invites_received',
    )
    inviter = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='tenant_invites_sent',
    )
    token = models.CharField(max_length=64, unique=True, db_index=True)
    role = models.CharField(
        max_length=32,
        choices=TenantMember.RoleChoices.choices,
        default=TenantMember.RoleChoices.VIEWER,
    )
    custom_role = models.ForeignKey(
        'TenantCustomRole',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='invites',
        help_text='Optional custom role to assign on accept (overrides system role).',
    )
    status = models.CharField(
        max_length=32,
        choices=StatusChoices.choices,
        default=StatusChoices.PENDING,
        db_index=True,
    )
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Tenant Invite'
        verbose_name_plural = 'Tenant Invites'
        indexes = [
            models.Index(fields=['tenant', 'status']),
            models.Index(fields=['invited_email', 'status']),
        ]

    def __str__(self) -> str:
        return f'Invite {self.invited_email} → {self.tenant.display_name} ({self.status})'

    def save(self, *args, **kwargs):
        if not self.public_id:
            import uuid
            self.public_id = str(uuid.uuid4())
        super().save(*args, **kwargs)

    @property
    def is_expired(self) -> bool:
        """Check if invite token has expired."""
        return timezone.now() > self.expires_at

    @classmethod
    def generate_token(cls) -> str:
        """Generate a secure 64-char invite token."""
        return secrets.token_urlsafe(48)


class PasswordResetToken(models.Model):
    """
    Model to persist password reset tokens securely in database.
    
    Replaces in-memory token store to survive application restarts.
    Tokens are HMAC-hashed for security and deleted after use or expiration.
    """
    
    email = models.EmailField(
        max_length=254,
        db_index=True,
        verbose_name='Email',
    )
    token_hash = models.CharField(
        max_length=64,
        unique=True,
        db_index=True,
        verbose_name='Token HMAC-SHA256 hash',
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        db_index=True,
        verbose_name='Created at',
    )
    expires_at = models.DateTimeField(
        db_index=True,
        verbose_name='Expires at',
    )
    used = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name='Token has been used',
    )
    used_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name='Timestamp token was used',
    )
    
    class Meta:
        verbose_name = 'Password Reset Token'
        verbose_name_plural = 'Password Reset Tokens'
        indexes = [
            models.Index(fields=['email', 'expires_at', 'used']),
        ]
        ordering = ['-created_at']
    
    def __str__(self) -> str:
        status = 'used' if self.used else ('expired' if self.is_expired else 'valid')
        return f'{self.email} ({status})'
    
    @property
    def is_expired(self) -> bool:
        """Check if token has expired."""
        return timezone.now() > self.expires_at
    
    @property
    def is_valid(self) -> bool:
        """Check if token is still valid (not used, not expired)."""
        return not self.used and not self.is_expired
    
    @classmethod
    def generate_and_save(cls, email: str, hours: int = 1) -> tuple:
        """
        Generate a new password reset token and save it.
        
        Returns: (token_object, raw_token_string)
        Note: raw_token_string is shown only once and should be sent via email.
        """
        raw_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        
        token_obj = cls.objects.create(
            email=email,
            token_hash=token_hash,
            expires_at=timezone.now() + timezone.timedelta(hours=hours),
        )
        return token_obj, raw_token
    
    @classmethod
    def verify_and_mark_used(cls, raw_token: str) -> 'PasswordResetToken':
        """
        Verify a raw token, check validity, and mark as used.
        
        Returns: token object if valid, raises ValueError otherwise.
        """
        if not raw_token:
            raise ValueError('Token is required')
        
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
        try:
            token = cls.objects.get(token_hash=token_hash)
        except cls.DoesNotExist:
            raise ValueError('Invalid or revoked token')
        
        if token.used:
            raise ValueError('Token has already been used')
        
        if token.is_expired:
            raise ValueError('Token has expired')
        
        # Mark as used
        token.used = True
        token.used_at = timezone.now()
        token.save(update_fields=['used', 'used_at'])
        return token
    
    @classmethod
    def cleanup_expired(cls) -> int:
        """Delete all expired tokens. Returns count deleted."""
        expired_count, _ = cls.objects.filter(
            expires_at__lt=timezone.now(),
            used=False
        ).delete()
        return expired_count


# ---------------------------------------------------------------------------
# DNSE Backfill Credentials (D02)
# ---------------------------------------------------------------------------

def _get_fernet():
    """Trả về Fernet instance từ DNSE_CREDENTIAL_FERNET_KEY env var. Raise nếu thiếu key."""
    from cryptography.fernet import Fernet
    key = os.environ.get('DNSE_CREDENTIAL_FERNET_KEY', '').strip()
    if not key:
        raise RuntimeError('DNSE_CREDENTIAL_FERNET_KEY env var is required but not set')
    return Fernet(key.encode() if isinstance(key, str) else key)


def _encrypt_credential(plaintext: str) -> bytes:
    """Mã hoá credential string → Fernet bytes. Raise nếu thiếu key."""
    if not plaintext:
        raise ValueError('Credential plaintext must not be empty')
    return _get_fernet().encrypt(plaintext.encode('utf-8'))


def _decrypt_credential(ciphertext: bytes) -> str:
    """Giải mã Fernet bytes → plaintext string. Raise nếu sai key hoặc corrupt."""
    return _get_fernet().decrypt(ciphertext).decode('utf-8')


class UserDNSECredential(models.Model):
    """
    Lưu trữ DNSE API credential của user (hoặc system provider) dưới dạng Fernet-encrypted.

    Hard rules (AGENTS.md §14):
    - Không log api_key / api_secret ở bất kỳ đâu.
    - is_system_provider=True chỉ admin (is_staff) được set — enforce ở view layer.
    - DNSE_CREDENTIAL_FERNET_KEY là bắt buộc trong environment.
    - Credential không được truyền qua Celery args — task chỉ nhận user_id.
    """

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='core_dnse_credential',
        verbose_name='Người dùng',
    )
    api_key_encrypted = models.BinaryField(verbose_name='API Key (Fernet-encrypted)')
    api_secret_encrypted = models.BinaryField(verbose_name='API Secret (Fernet-encrypted)')
    is_system_provider = models.BooleanField(
        default=False,
        db_index=True,
        verbose_name='Là system provider (chỉ admin set)',
    )
    is_verified = models.BooleanField(
        default=False,
        verbose_name='Đã xác minh kết nối DNSE',
    )
    last_verified_at = models.DateTimeField(null=True, blank=True, verbose_name='Xác minh lần cuối')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'User DNSE Credential'
        verbose_name_plural = 'User DNSE Credentials'
        constraints = [
            models.UniqueConstraint(
                fields=['is_system_provider'],
                condition=models.Q(is_system_provider=True),
                name='unique_active_system_provider',
            ),
        ]

    def __str__(self) -> str:
        tag = '[SYSTEM]' if self.is_system_provider else ''
        return f'UserDNSECredential({self.user.username}{tag})'

    def set_credentials(self, api_key: str, api_secret: str) -> None:
        """Mã hoá và lưu api_key, api_secret. Không log giá trị thực."""
        self.api_key_encrypted = _encrypt_credential(api_key)
        self.api_secret_encrypted = _encrypt_credential(api_secret)

    def get_api_key(self) -> str:
        """Giải mã và trả về api_key. Raise nếu sai key."""
        return _decrypt_credential(bytes(self.api_key_encrypted))

    def get_api_secret(self) -> str:
        """Giải mã và trả về api_secret. Raise nếu sai key."""
        return _decrypt_credential(bytes(self.api_secret_encrypted))


class SystemBrokerCredential(models.Model):
    """B2.2: Credential hệ thống cho brokerage (1 row/provider) — staff-only.

    Thay thế cách nhờ credential DNSE của admin (`get_system_provider_credentials`).
    Secret lưu Fernet JSON bytes (cùng key DNSE_CREDENTIAL_FERNET_KEY).
    Staff-gate enforce ở view layer + test (model không biết request).
    """

    class ProviderChoices(models.TextChoices):
        DNSE = 'dnse', 'DNSE'
        SSI = 'ssi', 'SSI'
        TCBS = 'tcbs', 'TCBS'

    provider = models.CharField(
        max_length=16, unique=True, choices=ProviderChoices.choices,
        db_index=True, verbose_name='Broker provider',
    )
    secrets_cipher = models.BinaryField(verbose_name='Secrets JSON (Fernet-encrypted)')
    allowed_purposes = models.JSONField(
        default=list, blank=True, verbose_name='Purpose được phép (backfill/snapshot/signal)')
    is_verified = models.BooleanField(default=False, verbose_name='Đã xác minh kết nối')
    last_verified_at = models.DateTimeField(null=True, blank=True, verbose_name='Xác minh lần cuối')
    last_check = models.JSONField(
        default=dict, blank=True,
        verbose_name='Kết quả kiểm tra gần nhất {ok, latency_ms, at, error} (không chứa secret)')
    updated_by = models.CharField(max_length=150, blank=True, default='', verbose_name='Staff cập nhật cuối')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'System Broker Credential'
        verbose_name_plural = 'System Broker Credentials'

    def __str__(self) -> str:
        return f'SystemBrokerCredential({self.provider})'

    def set_secrets(self, secrets: dict) -> None:
        import json
        self.secrets_cipher = _encrypt_credential(json.dumps(secrets or {}))

    def get_secrets(self) -> dict:
        import json
        cipher = bytes(self.secrets_cipher or b'')
        if not cipher:
            return {}
        try:
            data = json.loads(_decrypt_credential(cipher))
        except Exception as exc:
            logger.error(
                'CREDENTIAL_DECRYPT_FAILED provider=%s error_type=%s',
                self.provider,
                type(exc).__name__,
            )
            return {}
        if not isinstance(data, dict):
            logger.error('CREDENTIAL_DECRYPT_FAILED provider=%s error_type=NonDictPayload', self.provider)
            return {}
        return data

    def masked_preview(self) -> dict:
        preview: dict = {}
        for key, value in self.get_secrets().items():
            text = str(value or '')
            preview[key] = (text[:4] + '****') if text else ''
        return preview


def get_system_broker_secrets(provider: str, purpose: str) -> dict | None:
    """B2.2: Lấy secrets hệ thống cho (provider, purpose).

    Trả về None khi: chưa cấu hình, purpose không được phép, hoặc giải mã lỗi.
    Không log secret. Thay thế dần `get_system_provider_credentials()`.
    """
    provider = str(provider or '').strip().lower()
    purpose = str(purpose or '').strip().lower()
    try:
        cred = SystemBrokerCredential.objects.filter(provider=provider).first()
    except Exception:
        return None
    if cred is None:
        return None
    allowed = cred.allowed_purposes or []
    if purpose and purpose not in allowed:
        return None
    secrets = cred.get_secrets()
    return secrets or None


def get_system_provider_credentials() -> 'tuple[str, str] | None':
    """
    Trả về (client_id, client_secret) của admin system provider từ
    user_workspace.DNSECredential — dùng credential của admin is_staff=True.
    Task backfill phải abort khi hàm này trả về None.
    """
    try:
        from user_workspace.models import DNSECredential as _WorkspaceDNSECred
        cred = (
            _WorkspaceDNSECred.objects
            .filter(user__is_staff=True, is_active=True)
            .select_related('user')
            .order_by('user__date_joined')
            .first()
        )
        if cred is None:
            return None
        return cred.get_client_id(), cred.get_client_secret()
    except Exception:
        return None


# ---------------------------------------------------------------------------
# SaaS Native User Registration & Dynamic Mail System (Slice 1)
# ---------------------------------------------------------------------------
import uuid

from vninvest_core.utils.crypto import decrypt_secret, encrypt_secret


class SystemMailConfig(models.Model):
    PROVIDER_SMTP = 'smtp'
    PROVIDER_GMAIL = 'gmail_api'
    PROVIDER_CHOICES = [
        (PROVIDER_SMTP, 'SMTP Server'),
        (PROVIDER_GMAIL, 'Google Gmail API (Service Account DWD)'),
    ]

    class TestStatusChoices(models.TextChoices):
        NEVER = 'never', 'Chưa kiểm tra'
        SUCCESS = 'success', 'Thành công'
        FAILED = 'failed', 'Thất bại'

    name = models.CharField(max_length=120, blank=True, default='', verbose_name='Tên cấu hình')

    provider = models.CharField(
        max_length=24,
        choices=PROVIDER_CHOICES,
        default=PROVIDER_SMTP,
        verbose_name="Mail Provider"
    )
    is_active = models.BooleanField(default=False, db_index=True, verbose_name="Active Configuration")
    from_email = models.EmailField(max_length=255, verbose_name="Sender Email (From)")
    from_name = models.CharField(max_length=255, blank=True, default='', verbose_name='Sender Name')
    reply_to_email = models.EmailField(max_length=255, blank=True, default='', verbose_name='Reply-To Email')
    timeout_seconds = models.IntegerField(default=20, verbose_name='Timeout (seconds)')
    
    # SMTP Parameters
    smtp_host = models.CharField(max_length=255, blank=True, null=True, verbose_name="SMTP Host")
    smtp_port = models.IntegerField(default=587, blank=True, null=True, verbose_name="SMTP Port")
    smtp_username = models.CharField(max_length=255, blank=True, null=True, verbose_name="SMTP Username")
    smtp_password_encrypted = models.BinaryField(blank=True, null=True, verbose_name="SMTP Password (Encrypted)")
    smtp_use_tls = models.BooleanField(default=True, verbose_name="Use TLS")
    smtp_use_ssl = models.BooleanField(default=False, verbose_name="Use SSL")

    # Google API Service Account Parameters
    google_service_account_json_encrypted = models.BinaryField(blank=True, null=True, verbose_name="Service Account JSON (Encrypted)")
    google_delegated_user_email = models.EmailField(max_length=255, blank=True, null=True, verbose_name="Delegated Admin Email")
    google_client_id = models.CharField(max_length=255, blank=True, default='', verbose_name='Google Client ID')
    google_client_secret_encrypted = models.BinaryField(blank=True, null=True, verbose_name='Google Client Secret (Encrypted)')
    google_refresh_token_encrypted = models.BinaryField(blank=True, null=True, verbose_name='Google Refresh Token (Encrypted)')
    google_account_email = models.EmailField(max_length=255, blank=True, default='', verbose_name='Google Account Email')
    google_token_scope = models.TextField(blank=True, default='', verbose_name='Google OAuth Scope')
    oauth_connected_at = models.DateTimeField(null=True, blank=True, verbose_name='OAuth Connected At')
    token_last_refreshed_at = models.DateTimeField(null=True, blank=True, verbose_name='Token Last Refreshed At')
    token_last_error = models.TextField(blank=True, default='', verbose_name='Token Last Error')

    # Test Result Fields
    last_tested_at = models.DateTimeField(null=True, blank=True, verbose_name='Last tested at')
    last_test_status = models.CharField(
        max_length=20,
        choices=TestStatusChoices.choices,
        default=TestStatusChoices.NEVER,
        verbose_name='Last test status',
    )
    last_test_message = models.TextField(blank=True, default='', verbose_name='Last test message')

    # Audit Trail Fields
    last_modified_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='mail_configs_modified',
        verbose_name="Last modified by staff"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'core_system_mail_config'
        verbose_name = 'System Mail Configuration'
        verbose_name_plural = 'System Mail Configurations'
        constraints = [
            # SQL level constraint: Chỉ cho phép duy nhất 1 bản ghi có is_active=True
            models.UniqueConstraint(
                fields=['is_active'],
                condition=models.Q(is_active=True),
                name='unique_active_system_mail_config'
            )
        ]

    def __str__(self) -> str:
        label = self.name.strip() or self.from_name.strip() or self.from_email
        return f'{self.provider} Config ({label}) - Active={self.is_active}'

    def set_smtp_password(self, password: str):
        self.smtp_password_encrypted = encrypt_secret(password) if password else None

    def get_smtp_password(self) -> str:
        return decrypt_secret(self.smtp_password_encrypted) if self.smtp_password_encrypted else ""

    def set_google_client_secret(self, secret: str):
        self.google_client_secret_encrypted = encrypt_secret(secret) if secret else None

    def get_google_client_secret(self) -> str:
        return decrypt_secret(self.google_client_secret_encrypted) if self.google_client_secret_encrypted else ''

    def set_google_refresh_token(self, token: str):
        self.google_refresh_token_encrypted = encrypt_secret(token) if token else None

    def get_google_refresh_token(self) -> str:
        return decrypt_secret(self.google_refresh_token_encrypted) if self.google_refresh_token_encrypted else ''

    def clear_google_refresh_token(self):
        self.google_refresh_token_encrypted = None

    def set_google_service_account_json(self, json_str: str):
        self.google_service_account_json_encrypted = encrypt_secret(json_str) if json_str else None

    def get_google_service_account_json(self) -> str:
        return decrypt_secret(self.google_service_account_json_encrypted) if self.google_service_account_json_encrypted else ""

    @property
    def has_google_oauth_credentials(self) -> bool:
        return bool(self.google_client_id and self.get_google_client_secret())

    @property
    def has_google_refresh_token(self) -> bool:
        return bool(self.get_google_refresh_token())

    @property
    def has_google_service_account(self) -> bool:
        return bool(self.get_google_service_account_json())

    def clean(self):
        super().clean()
        if self.provider == self.PROVIDER_SMTP:
            if not all([self.smtp_host, self.smtp_port, self.smtp_username]):
                raise ValidationError("Cấu hình SMTP yêu cầu điền đầy đủ host, port và username.")
        elif self.provider == self.PROVIDER_GMAIL:
            has_oauth_fields = bool(self.google_client_id or self.google_client_secret_encrypted or self.google_refresh_token_encrypted)
            has_dwd_fields = bool(self.google_service_account_json_encrypted or self.google_delegated_user_email)

            if has_oauth_fields:
                if not self.google_client_id:
                    raise ValidationError("Cấu hình Google OAuth2 yêu cầu Google Client ID.")
                if not self.google_client_secret_encrypted:
                    raise ValidationError("Cấu hình Google OAuth2 yêu cầu Google Client Secret.")
            elif has_dwd_fields:
                if not self.google_delegated_user_email:
                    raise ValidationError("Cấu hình Google Gmail API yêu cầu đầy đủ Email ủy quyền (DWD).")
            else:
                raise ValidationError("Cấu hình Google Gmail API yêu cầu bộ thông tin OAuth2 hoặc Service Account DWD.")


class TenantSSOConfig(models.Model):
    """SAML 2.0 SSO configuration for Enterprise tenants."""
    tenant = models.OneToOneField(
        CoreTenant,
        on_delete=models.CASCADE,
        related_name='sso_config',
        verbose_name='Tenant',
    )
    is_enabled = models.BooleanField(default=False, verbose_name='SSO enabled')
    idp_entity_id = models.CharField(max_length=255, blank=True, default='', verbose_name='IdP Entity ID')
    idp_sso_url = models.CharField(max_length=500, blank=True, default='', verbose_name='IdP SSO URL')
    idp_x509_cert = models.TextField(blank=True, default='', verbose_name='IdP X.509 Certificate')
    domain_hint = models.CharField(max_length=255, blank=True, default='', verbose_name='Domain hint for IdP discovery')
    sp_entity_id = models.CharField(max_length=255, blank=True, default='', verbose_name='SP Entity ID (this app)')
    sp_acs_url = models.CharField(max_length=500, blank=True, default='', verbose_name='SP Assertion Consumer Service URL')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Tenant SSO Configuration'
        verbose_name_plural = 'Tenant SSO Configurations'

    def __str__(self):
        return f'SSO Config for {self.tenant.display_name} (enabled={self.is_enabled})'


class UsageAlertConfig(models.Model):
    """Per-tenant, per-meter alert threshold configuration."""
    class MeterCodeChoices(models.TextChoices):
        API_CALLS = 'api_calls', 'API Calls'
        AI_REGENERATE = 'ai_regenerate', 'AI Regenerations'
        WHALE_SYMBOLS = 'whale_symbols', 'Whale Symbols'
        EXPORTS = 'exports', 'Exports'

    tenant = models.ForeignKey(
        CoreTenant,
        on_delete=models.CASCADE,
        related_name='usage_alert_configs',
        verbose_name='Tenant',
    )
    meter_code = models.CharField(
        max_length=64,
        choices=MeterCodeChoices.choices,
        db_index=True,
        verbose_name='Meter code',
    )
    warning_pct = models.IntegerField(default=80, verbose_name='Warning threshold (%)')
    critical_pct = models.IntegerField(default=95, verbose_name='Critical threshold (%)')
    enabled = models.BooleanField(default=True, verbose_name='Alert enabled')
    notify_email = models.BooleanField(default=True, verbose_name='Send email notification')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Usage Alert Configuration'
        verbose_name_plural = 'Usage Alert Configurations'
        unique_together = [('tenant', 'meter_code')]
        indexes = [
            models.Index(fields=['tenant', 'enabled']),
        ]

    def __str__(self):
        return f'{self.tenant.display_name} - {self.meter_code} (warn={self.warning_pct}%, crit={self.critical_pct}%)'

    def clean(self):
        super().clean()
        if self.warning_pct is not None and self.critical_pct is not None:
            if self.warning_pct >= self.critical_pct:
                raise ValidationError({'warning_pct': 'Warning threshold must be less than critical threshold.'})
        if self.warning_pct is not None and (self.warning_pct < 1 or self.warning_pct > 99):
            raise ValidationError({'warning_pct': 'Warning threshold must be between 1 and 99.'})
        if self.critical_pct is not None and (self.critical_pct < 2 or self.critical_pct > 100):
            raise ValidationError({'critical_pct': 'Critical threshold must be between 2 and 100.'})


class OutboxEvent(models.Model):
    STATUS_PENDING = 'pending'
    STATUS_PROCESSED = 'processed'
    STATUS_FAILED = 'failed'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_PROCESSED, 'Processed'),
        (STATUS_FAILED, 'Failed'),
    ]

    event_id = models.UUIDField(default=uuid.uuid4, unique=True, primary_key=True, editable=False)
    event_type = models.CharField(max_length=100, db_index=True)
    payload = models.JSONField(verbose_name="Event JSON Payload")
    status = models.CharField(max_length=24, choices=STATUS_CHOICES, default=STATUS_PENDING, db_index=True)
    retry_count = models.IntegerField(default=0)
    last_error = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    processed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        db_table = 'core_outbox_event'
        ordering = ['created_at']
        verbose_name = 'Outbox Event'
        verbose_name_plural = 'Outbox Events'

    def __str__(self) -> str:
        return f'Event {self.event_type} ({self.status})'


class ProcessedEvent(models.Model):
    event_id = models.UUIDField(unique=True, primary_key=True, editable=False)
    processed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'core_processed_event'
        verbose_name = 'Processed Event'
        verbose_name_plural = 'Processed Events'

    def __str__(self) -> str:
        return f'Processed {self.event_id}'


class MailConfigAuditLog(models.Model):
    operator_user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='mail_config_audits')
    action = models.CharField(max_length=50) # create, update, activate, deactivate
    target_config_id = models.IntegerField()
    description = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'core_mail_config_audit_log'
        ordering = ['-timestamp']
        verbose_name = 'Mail Config Audit Log'
        verbose_name_plural = 'Mail Config Audit Logs'

    def __str__(self) -> str:
        return f'{self.operator_user.username} - {self.action} - Config ID {self.target_config_id}'


class EmailVerificationToken(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='email_verification_tokens')
    token_hash = models.CharField(max_length=64, unique=True, db_index=True) # SHA-256 hash of token
    is_used = models.BooleanField(default=False)
    attempts = models.IntegerField(default=0)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'core_email_verification_token'
        verbose_name = 'Email Verification Token'
        verbose_name_plural = 'Email Verification Tokens'

    def __str__(self) -> str:
        return f'Token for {self.user.username} - Used: {self.is_used}'


class LoginAttempt(models.Model):
    tenant = models.ForeignKey(CoreTenant, on_delete=models.CASCADE, null=True, db_index=True)
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    username = models.CharField(max_length=150, db_index=True)
    email = models.EmailField(blank=True, default='')
    ip_address = models.GenericIPAddressField(db_index=True)
    user_agent = models.TextField(blank=True)
    success = models.BooleanField(db_index=True)
    failure_reason = models.CharField(max_length=64, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'core_login_attempt'
        verbose_name = 'Login Attempt'
        verbose_name_plural = 'Login Attempts'
        indexes = [
            models.Index(fields=['tenant', 'created_at']),
            models.Index(fields=['tenant', 'success']),
        ]

    def __str__(self):
        return f'{self.username} ({self.ip_address}) — {"success" if self.success else "failed"}'


class ScheduledReport(models.Model):
    class ReportTypeChoices(models.TextChoices):
        USAGE_SUMMARY = 'usage_summary', 'Usage Summary'
        BILLING_SUMMARY = 'billing_summary', 'Billing Summary'
        SECURITY_DIGEST = 'security_digest', 'Security Digest'
        AUDIT_LOG = 'audit_log', 'Audit Log'

    class ScheduleChoices(models.TextChoices):
        DAILY = 'daily', 'Daily'
        WEEKLY_MON = 'weekly_mon', 'Weekly Monday'
        WEEKLY_FRI = 'weekly_fri', 'Weekly Friday'
        MONTHLY_1 = 'monthly_1', 'Monthly 1st'
        MONTHLY_15 = 'monthly_15', 'Monthly 15th'

    class FormatChoices(models.TextChoices):
        HTML = 'html', 'HTML'
        CSV = 'csv', 'CSV'

    tenant = models.ForeignKey(CoreTenant, on_delete=models.CASCADE, related_name='scheduled_reports')
    name = models.CharField(max_length=128)
    report_type = models.CharField(max_length=32, choices=ReportTypeChoices.choices)
    schedule = models.CharField(max_length=16, choices=ScheduleChoices.choices)
    recipients = models.JSONField(default=list, help_text='List of email strings')
    format = models.CharField(max_length=8, choices=FormatChoices.choices, default=FormatChoices.HTML)
    is_active = models.BooleanField(default=True)
    last_sent_at = models.DateTimeField(null=True, blank=True)
    total_deliveries = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'core_scheduled_report'
        ordering = ['-created_at']
        verbose_name = 'Scheduled Report'
        verbose_name_plural = 'Scheduled Reports'

    def __str__(self):
        return f'{self.tenant.display_name} — {self.name} ({self.report_type})'


class ReportDeliveryLog(models.Model):
    class StatusChoices(models.TextChoices):
        PENDING = 'pending', 'Pending'
        SUCCESS = 'success', 'Success'
        FAILED = 'failed', 'Failed'

    report = models.ForeignKey(ScheduledReport, on_delete=models.CASCADE, related_name='delivery_logs')
    status = models.CharField(max_length=16, choices=StatusChoices.choices, default=StatusChoices.PENDING)
    recipient = models.EmailField()
    error_message = models.TextField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'core_report_delivery_log'
        ordering = ['-created_at']
        verbose_name = 'Report Delivery Log'
        verbose_name_plural = 'Report Delivery Logs'

    def __str__(self):
        return f'Delivery for {self.report.name} to {self.recipient} — {self.status}'


# ---------------------------------------------------------------------------
# Phase 4 — Webhook Management
# ---------------------------------------------------------------------------

class TenantWebhookConfig(models.Model):
    tenant = models.ForeignKey(
        CoreTenant, on_delete=models.CASCADE, related_name='webhook_configs'
    )
    name = models.CharField(max_length=128, default='Default')
    url = models.URLField(max_length=512)
    secret = models.CharField(max_length=64, blank=True, default='')
    events = models.JSONField(default=list)
    is_active = models.BooleanField(default=True)
    headers = models.JSONField(default=dict, blank=True)
    retry_count = models.IntegerField(default=3)
    timeout_seconds = models.IntegerField(default=10)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'core_tenant_webhook_config'
        verbose_name = 'Tenant Webhook Config'
        verbose_name_plural = 'Tenant Webhook Configs'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.name} — {self.url} ({self.tenant.display_name})'

    def save(self, *args, **kwargs):
        if not self.secret:
            self.secret = secrets.token_hex(32)
        super().save(*args, **kwargs)


class WebhookDelivery(models.Model):
    config = models.ForeignKey(
        TenantWebhookConfig, on_delete=models.CASCADE, related_name='deliveries'
    )
    event_type = models.CharField(max_length=64)
    event_id = models.CharField(max_length=64, db_index=True)
    payload = models.JSONField()
    status = models.CharField(max_length=16, default='pending')
    response_code = models.IntegerField(null=True)
    response_body = models.TextField(blank=True, default='')
    attempts = models.IntegerField(default=0)
    next_retry_at = models.DateTimeField(null=True)
    duration_ms = models.IntegerField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'core_webhook_delivery'
        verbose_name = 'Webhook Delivery'
        verbose_name_plural = 'Webhook Deliveries'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['config', 'created_at']),
            models.Index(fields=['status', 'next_retry_at']),
        ]

    def __str__(self):
        return f'{self.event_type} — {self.status} ({self.config.name})'


# ---------------------------------------------------------------------------
# CoreTenant lifecycle invariants (slice C)
# ---------------------------------------------------------------------------
# Kept here rather than in a signals.py because this module is the one the
# CoreTenant lifecycle is allowed to depend on, and tenant_lifecycle/signals.py
# already owns the status-CHANGE audit log. These receivers only derive one field
# from another; they never change `status`, so the two never fight.
#
# Both use QuerySet.update(), which bypasses save() and therefore (a) cannot recurse
# and (b) is not defeated by a caller passing update_fields=[...] — a save that
# says update_fields=['plan'] would otherwise silently drop the derived value.
@receiver(post_save, sender=CoreTenant)
def sync_core_tenant_plan_entitlement(sender, instance, raw=False, **kwargs):
    """C2: keep CoreTenant.api_calls_limit equal to the canonical plan entitlement.

    The column defaulted to 10000 for EVERY plan, so a free tenant carried a
    starter-sized limit and the enforcement in TenantQuotaMiddleware had nothing
    sane to fall back on (it returns -1 = unlimited when no QuotaRecord exists).

    A limit that is not one of the canonical plan values is a hand-negotiated
    override (e.g. an enterprise deal at 2,000,000) and is preserved verbatim.
    """
    if raw:
        return
    from commercial.plan_catalog import (
        get_api_calls_limit,
        is_plan_derived_api_calls_limit,
    )

    expected = get_api_calls_limit(instance.plan)
    if instance.api_calls_limit == expected:
        return
    if not is_plan_derived_api_calls_limit(instance.api_calls_limit):
        return
    CoreTenant.objects.filter(pk=instance.pk).update(api_calls_limit=expected)
    instance.api_calls_limit = expected


@receiver(post_save, sender=CoreTenant)
def sync_core_tenant_lifecycle_timestamps(sender, instance, raw=False, **kwargs):
    """C8: activated_at / suspended_at must describe the CURRENT state.

    A tenant suspended at T and later reactivated kept a stale suspended_at, so
    every consumer that reads the timestamp instead of `status` (e.g.
    tenant_lifecycle.tasks.auto_deprovision_stale filters suspended_at__lt=cutoff)
    would eventually deprovision a healthy, paying tenant.
    """
    if raw:
        return

    updates = {}
    if instance.status == CoreTenant.StatusChoices.ACTIVE:
        if instance.suspended_at is not None:
            updates['suspended_at'] = None
        if instance.activated_at is None:
            updates['activated_at'] = timezone.now()
    elif instance.status == CoreTenant.StatusChoices.SUSPENDED:
        if instance.suspended_at is None:
            updates['suspended_at'] = timezone.now()
    elif instance.status in (
        CoreTenant.StatusChoices.DEPROVISIONED,
        CoreTenant.StatusChoices.TRIAL,
    ):
        # Trial never suspended it; deprovisioned is terminal, so a stale
        # suspended_at from an earlier life would be actively misleading.
        if instance.suspended_at is not None:
            updates['suspended_at'] = None
        if instance.activated_at is not None:
            updates['activated_at'] = None

    if not updates:
        return
    CoreTenant.objects.filter(pk=instance.pk).update(**updates)
    for field, value in updates.items():
        setattr(instance, field, value)

