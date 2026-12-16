"""Backfill `adj_close` cho dòng `vnbroker_legacy` đã là giá adjusted từ provider.

Ops command, KHÔNG phải Django migration. Mặc định `--dry-run` (0 ghi).
Đọc plan/evidence: docs/evidence/ssot-implementation/PLAN_ADJ_CLOSE_BACKFILL_20261129.md
"""
from __future__ import annotations

import logging
import random
import time
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import F, Sum
from django.utils.timezone import now

from market_data.cafef.integrity import RELABEL_BASIS, TOLERANCE, _diff_ratio
from market_data.management.commands.anchor_a_relabel import iter_keyset_batches
from market_data.models import CafefDailyPrice, DailyPrice
from market_data.vnbroker_adapter import VnbrokerRateLimitError, fetch_daily_history

logger = logging.getLogger(__name__)

TARGET_SOURCE = 'vnbroker_legacy'
LEGACY_BASIS = RELABEL_BASIS
BACKUP_TABLE = 'market_data_adjclose_legacy_backup_20261129'
BACKUP_FIELDS = (
    # Slice D: cột `close` đã xoá — backup chỉ giữ các field còn tồn tại.
    'id', 'raw_close', 'adj_close', 'adj_factor', 'is_adjusted',
    'adj_as_of', 'adj_version', 'adj_basis',
)
WRITE_FIELDS = (
    'adj_close', 'adj_factor', 'is_adjusted', 'adj_as_of',
    'adj_version', 'adj_basis',
)
SAMPLE_SEED = 20261129
SAMPLE_SYMBOLS = 10
DATES_PER_SYMBOL = 3
MIN_MATCH_RATIO = Decimal('0.90')
MAX_SKIP_RATIO = Decimal('0.10')


def build_backfill_plan(rows, stamp):
    """Trả (updates, skipped_ids) — dán nhãn lại giá adjusted, không đụng raw."""
    updates, skipped = [], []
    for row in rows:
        # Slice D: cột `close` đã xoá — đọc raw_close (fixture cũ vẫn có close).
        source_close = getattr(row, 'raw_close', None)
        if source_close is None:
            source_close = getattr(row, 'close', None)
        if row.adj_close is not None or source_close is None:
            skipped.append(row.id)
            continue
        row.adj_close = source_close
        row.adj_factor = Decimal('1')
        row.is_adjusted = True
        row.adj_as_of = stamp
        row.adj_version = int(row.adj_version or 0) + 1
        row.adj_basis = LEGACY_BASIS
        updates.append(row)
    return updates, skipped


def halts(matched: int, sampled: int, skipped: int, checked: int) -> bool:
    """Ngưỡng halt dùng chung cho --verify-sample và --apply."""
    if sampled <= 0 or checked <= 0:
        return True
    return (
        Decimal(matched) / Decimal(sampled) < MIN_MATCH_RATIO
        or Decimal(skipped) / Decimal(checked) > MAX_SKIP_RATIO
    )


def provider_control_ok(raw: Decimal, adjusted: Decimal) -> bool:
    """Control tiêu cực: oracle phải phân biệt được raw và adjusted."""
    return _diff_ratio(Decimal(str(raw)), Decimal(str(adjusted))) > TOLERANCE


def classify_symbol(dates, close_by_date, fetcher, tolerance=TOLERANCE):
    """Trả (provider_matched, within_tolerance, tripped).

    `provider_matched` = số ngày provider trả được giá (dùng cho ngưỡng halt);
    `within_tolerance` = số ngày khớp DB (bằng chứng độc lập cho AC5).
    """
    matched, within, tripped = 0, 0, False
    for trade_date in dates:
        provider_close = fetcher(trade_date)
        if provider_close is None:
            tripped = True
            continue
        matched += 1
        ratio = _diff_ratio(
            Decimal(str(close_by_date[trade_date])), Decimal(str(provider_close))
        )
        if ratio > tolerance:
            tripped = True
        else:
            within += 1
    return matched, within, tripped


def _fetcher_for(symbol: str):
    def fetch(trade_date):
        try:
            rows = fetch_daily_history(
                symbol,
                start_date=trade_date - timedelta(days=5),
                end_date=trade_date + timedelta(days=5),
                source='VCI',
            )
        except Exception as exc:  # noqa: BLE001
            logger.warning('backfill_adj_close_legacy %s failed: %s', symbol, exc)
            if isinstance(exc, VnbrokerRateLimitError):
                time.sleep(5.0)
            return None
        for item in rows:
            if str(item['date'])[:10] == str(trade_date):
                return Decimal(str(item['close']))
        return None
    return fetch


def _table_exists(name: str) -> bool:
    with connection.cursor() as cur:
        cur.execute(
            'SELECT 1 FROM information_schema.tables '
            'WHERE table_name = %s AND table_schema = current_schema()',
            [name],
        )
        return cur.fetchone() is not None


def _backup_stats():
    with connection.cursor() as cur:
        cur.execute(
            f'SELECT COUNT(*), COALESCE(SUM(id),0), COALESCE(SUM(adj_close),0) '
            f'FROM {BACKUP_TABLE}'
        )
        return cur.fetchone()


def _target_stats(qs):
    agg = qs.aggregate(sum_id=Sum('id'), sum_close=Sum('adj_close'))
    return (
        qs.count(),
        agg['sum_id'] or 0,
        agg['sum_close'] or 0,
    )


class Command(BaseCommand):
    help = 'Dán nhãn adj_close cho dòng vnbroker_legacy đã adjusted (có backup).'

    def add_arguments(self, parser):
        parser.add_argument('--dry-run', action='store_true')
        parser.add_argument('--verify-sample', action='store_true')
        parser.add_argument('--backup', action='store_true')
        parser.add_argument('--apply', action='store_true')
        parser.add_argument('--rollback-sql', action='store_true')
        parser.add_argument('--limit', type=int, default=0)

    def _target_qs(self):
        return DailyPrice.objects.filter(
            price_source=TARGET_SOURCE, adj_close__isnull=True,
        )

    def _sample(self):
        symbols = sorted(self._target_qs().order_by().values_list(
            'symbol', flat=True).distinct())
        picked = random.Random(SAMPLE_SEED).sample(
            symbols, min(SAMPLE_SYMBOLS, len(symbols))
        )
        out = []
        for symbol in picked:
            dates = list(self._target_qs().filter(symbol=symbol).order_by('date')
                         .values_list('date', flat=True))
            if not dates:
                continue
            chosen = [dates[0], dates[len(dates) // 2], dates[-1]][:DATES_PER_SYMBOL]
            closes = dict(self._target_qs().filter(symbol=symbol, date__in=chosen)
                          .values_list('date', 'raw_close'))
            out.append((symbol, chosen, closes))
        return out

    def _run_verification(self, sample, *, label):
        matched = within = sampled = skipped = 0
        bad_symbols = []
        for symbol, dates, closes in sample:
            got, ok, tripped = classify_symbol(
                dates, closes, _fetcher_for(symbol), tolerance=TOLERANCE,
            )
            matched += got
            within += ok
            sampled += len(dates)
            if tripped:
                skipped += 1
                bad_symbols.append(symbol)
        self.stdout.write(
            f'{label}: matched={matched}/{sampled} within_tolerance={within}/{sampled} '
            f'skipped_symbols={skipped}/{len(sample)} {bad_symbols[:10]}'
        )
        return matched, sampled, skipped, len(sample), bad_symbols

    def _control(self):
        pair = (CafefDailyPrice.objects
                .exclude(close_raw=F('close_adjusted'))
                .values_list('close_raw', 'close_adjusted').first())
        if pair is None or not provider_control_ok(*pair):
            raise CommandError('provider control FAILED — oracle không phân biệt raw/adjusted')
        return True

    def handle(self, *args, **opts):
        qs = self._target_qs()
        if opts['rollback_sql']:
            cols = ', '.join(f'{f}=b.{f}' for f in WRITE_FIELDS)
            self.stdout.write(
                f'UPDATE market_data_dailyprice d SET {cols} '
                f'FROM {BACKUP_TABLE} b WHERE d.id=b.id;'
            )
            return

        if opts['backup']:
            if _table_exists(BACKUP_TABLE):
                raise CommandError(f'{BACKUP_TABLE} already exists — refuse to overwrite')
            with connection.cursor() as cur:
                cur.execute(
                    f'CREATE TABLE {BACKUP_TABLE} AS '
                    f'SELECT ' + ', '.join(f'd.{f}' for f in BACKUP_FIELDS) + ' '
                    f'FROM market_data_dailyprice d '
                    f"WHERE d.price_source='{TARGET_SOURCE}' AND d.adj_close IS NULL"
                )
            self.stdout.write(self.style.SUCCESS(
                f'backup rows={_backup_stats()[0]} table={BACKUP_TABLE}'
            ))
            return

        if opts['verify_sample']:
            self._control()
            stats = self._run_verification(self._sample(), label='verify_sample')
            if halts(*stats[:4]):
                raise CommandError('verify_sample HALT — matched<90% hoặc skipped>10%')
            self.stdout.write(self.style.SUCCESS('verify_sample: PASS'))
            return

        if opts['apply']:
            if opts['limit']:
                raise CommandError('--limit chỉ dùng cho --dry-run')
            if not _table_exists(BACKUP_TABLE):
                raise CommandError(f'{BACKUP_TABLE} missing — refuse to apply')
            if DailyPrice.objects.filter(adj_basis=LEGACY_BASIS).exists():
                raise CommandError('đã có dòng relabel — refuse to re-run')
            backed = _backup_stats()
            current = _target_stats(qs)
            if tuple(backed) != tuple(current):
                raise CommandError(
                    f'backup/checksum lệch: backup={backed} current={current}'
                )
            self._control()
            # Xác minh TỪNG mã (1 ngày đại diện) trước khi ghi.
            sample = []
            for symbol in sorted(qs.order_by().values_list('symbol', flat=True).distinct()):
                dates = list(qs.filter(symbol=symbol).order_by('date')
                             .values_list('date', flat=True)[:1])
                if not dates:
                    continue
                closes = dict(qs.filter(symbol=symbol, date__in=dates)
                              .values_list('date', 'raw_close'))
                sample.append((symbol, dates, closes))
            stats = self._run_verification(sample, label='apply_verification')
            if halts(*stats[:4]):
                raise CommandError('apply_verification HALT — 0 UPDATE')
            skipped_symbols = set(stats[4])
            stamp = now()
            applied = 0
            with transaction.atomic():
                for chunk in iter_keyset_batches(qs, batch=5000):
                    eligible = [r for r in chunk if r.symbol not in skipped_symbols]
                    updates, _ = build_backfill_plan(eligible, stamp)
                    if updates:
                        DailyPrice.objects.bulk_update(updates, WRITE_FIELDS, batch_size=1000)
                        applied += len(updates)
            self.stdout.write(self.style.SUCCESS(
                f'applied rows={applied} skipped_symbols={len(skipped_symbols)}'
            ))
            return

        # default = dry-run, không ghi
        rows = list(qs[:2000]) if not opts['limit'] else list(qs[:opts['limit']])
        updates, skips = build_backfill_plan(rows, now())
        self.stdout.write(
            f'dry_run sample={len(rows)} would_update={len(updates)} '
            f'skip={len(skips)} backup_exists={_table_exists(BACKUP_TABLE)}'
        )
