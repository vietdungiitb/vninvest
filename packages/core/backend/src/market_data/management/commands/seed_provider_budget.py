"""
Seed SOC VNBROKER provider budget config (S1).

Default: --dry-run (prints diff, no write).
Use --force to write (creates new current ServiceConfig).
Idempotent: if merged payload equals current, no-op.
"""
from __future__ import annotations

import json
from copy import deepcopy

from django.core.management.base import BaseCommand, CommandError


SEED_PAYLOAD = {
    'requests_per_minute': 500,
    'burst_limit': 80,
    'priority_reserve_percent': 35,
    'quota_per_day': None,
    'per_provider_config': {
        'dnse': {
            'requests_per_minute': 500,
            'burst_limit': 80,
            'priority_reserve_percent': 33,
            'quota_per_day': None,
            'sub_buckets': {
                'trades': {'requests_per_minute': 120, 'burst_limit': 20, 'priority_reserve_percent': 33},
                'ohlc': {'requests_per_minute': 400, 'burst_limit': 60},
                'meta': {'requests_per_minute': 12, 'burst_limit': 5},
            },
        },
        'vci': {'requests_per_minute': 240, 'burst_limit': 40},
        'kbs': {'requests_per_minute': 180, 'burst_limit': 30},
    },
}


def _deep_merge(base: dict, override: dict) -> dict:
    out = deepcopy(base)
    for k, v in (override or {}).items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _deep_merge(out[k], v)
        else:
            out[k] = deepcopy(v)
    return out


class Command(BaseCommand):
    help = 'Seed provider budget config into SOC VNBROKER (dry-run by default).'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true', default=False, help='Print diff only (default behavior).')
        parser.add_argument('--force', action='store_true', default=False, help='Write config (create new current ServiceConfig).')

    def handle(self, *args, **options):
        from service_ops.domain_configs.vnbroker import VnbrokerDomainConfig
        from service_ops.models import ServiceConfig, ServiceDefinition
        from service_ops.registry import SOC_DOMAIN_PRIMARY_SERVICE_KEYS

        dry_run_flag = bool(options.get('dry_run'))
        force = bool(options.get('force'))
        # --dry-run wins over --force (explicit safety). Default (neither) is dry-run.
        dry_run = dry_run_flag or (not force)
        if dry_run_flag and force:
            self.stdout.write(self.style.WARNING('Both --dry-run and --force given; --dry-run wins, no write.'))

        service_key = SOC_DOMAIN_PRIMARY_SERVICE_KEYS['vnbroker']
        current = ServiceConfig.objects.filter(service__service_key=service_key, is_current=True).first()
        current_payload = dict((current.config_payload or {}) if current else {})

        merged = _deep_merge(current_payload, SEED_PAYLOAD)
        # validate
        cfg = VnbrokerDomainConfig.from_dict(merged)
        errors = cfg.validate()
        if errors:
            raise CommandError('Invalid merged config: ' + '; '.join(errors))

        # stable compare
        current_norm = json.dumps(current_payload, sort_keys=True, ensure_ascii=False)
        merged_norm = json.dumps(merged, sort_keys=True, ensure_ascii=False)
        if current_norm == merged_norm:
            self.stdout.write(self.style.SUCCESS('NOOP: config already matches seed (idempotent).'))
            return

        diff = {
            'changed_top_keys': sorted([k for k in merged.keys() if current_payload.get(k) != merged.get(k)]),
        }
        self.stdout.write('DRY_RUN=' + str(dry_run).lower())
        self.stdout.write('DIFF_KEYS=' + json.dumps(diff['changed_top_keys'], ensure_ascii=False))
        self.stdout.write('MERGED=' + json.dumps(merged, ensure_ascii=False))

        if dry_run:
            self.stdout.write(self.style.WARNING('Dry-run only. Re-run with --force to apply.'))
            return

        # write: create new current config (ServiceConfig.save() marks others false)
        service = current.service if current else None
        if service is None:
            service = ServiceDefinition.objects.filter(service_key=service_key).first()
        if service is None:
            raise CommandError(f'ServiceDefinition not found for key={service_key}')

        ServiceConfig.objects.create(
            service=service,
            config_payload=merged,
            is_current=True,
            applied_by='seed_provider_budget',
            change_reason='seed_provider_budget S1 (PROVIDER-BUDGET-0120)',
        )
        self.stdout.write(self.style.SUCCESS('APPLIED: provider budget seed written as current ServiceConfig.'))
