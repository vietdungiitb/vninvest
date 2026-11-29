"""S4 / REQ-BE-M05 — dọn WhaleAlertCanonical ATC bị ép `UNKNOWN → sell`.

Bối cảnh: trước `6e50418a9` (2026-11-24), mọi tick UNKNOWN (chủ yếu ATC 14:30–14:45)
bị ghi thành `side='sell'`; `backfill_session_facts_buckets` sau đó đọc lại chính các
row này → lệch ~94.5% sell khung 14:00. Code hiện đã đúng (guard ở tasks.py:281-282),
chỉ còn dữ liệu lịch sử cần dọn.

An toàn:
  - Mac dinh `--dry-run` trong tua doc; lenh that CHI chay khi truyen `--execute`.
    (Owner Q2: KHONG ghi/xoa staging cho toi khi duyet dry-run + snapshot 4 bang.)
  - Predicate: session_date < 2026-11-24, side in (buy, sell),
    alert__source_ref__startswith='whale_tick:', va executed_at trong khung
    14:30:01–14:59:59 ICT (UTC 07:30:01–07:59:59). Khong dung field
    `session_phase`/`match_type` (khong ton tai tren WhaleAlertCanonical).
  - Xoa ca UnifiedAlert cha de khong de alert orphan (source_ref unique).
  - Idempotent: chay lan 2 thay 0 row.
  - Co `--symbol` de chay canary VIC/FPT/VNM truoc khi mo rong.
"""
from __future__ import annotations

from datetime import date, datetime, time

import pytz
from django.core.management.base import BaseCommand
from django.db import transaction

_VN = pytz.timezone('Asia/Ho_Chi_Minh')
_CUTOFF = date(2026, 11, 24)
_ATC_START_ICT = time(14, 30, 1)
_ATC_END_ICT = time(14, 59, 59)


class Command(BaseCommand):
    help = 'Don WhaleAlertCanonical ATC cu bi ep sell (S4/REQ-BE-M05). Mac dinh dry-run.'

    def add_arguments(self, parser):
        parser.add_argument('--execute', action='store_true', help='Thuc su xoa (mac dinh chi dry-run)')
        parser.add_argument('--dry-run', action='store_true', help='Chi in so row se xoa')
        parser.add_argument('--symbol', type=str, default='', help='Chi xu ly 1 ma (canary)')
        parser.add_argument('--cutoff', type=str, default=_CUTOFF.isoformat(), help='Ngay gioi han (YYYY-MM-DD)')
        parser.add_argument('--chain', action='store_true',
                            help='Sau cleanup: dispatch backfill_intraday_tick_system cho cac symbol da don (can Owner gate)')

    def handle(self, *args, **options):
        from signal_intelligence.models import WhaleAlertCanonical

        cutoff = date.fromisoformat(options['cutoff'])
        execute = bool(options['execute']) and not options['dry_run']
        symbol = str(options['symbol'] or '').strip().upper()
        # Chan khung gio bang cach so sanh gio ICT cua executed_at (an toàn cho moi ngay).
        candidates = WhaleAlertCanonical.objects.filter(
            session_date__lt=cutoff,
            side__in=('buy', 'sell'),
            alert__source_ref__startswith='whale_tick:',
        )
        if symbol:
            candidates = candidates.filter(symbol=symbol)
        # pgbouncer (transaction pooling) khong giu duoc server-side cursor cua
        # QuerySet.iterator() -> psycopg2.errors.InvalidCursorName khi chay that
        # tren staging. Dung list() (client-side) — tap canary nho, an toan.
        matched = [row for row in list(candidates) if _atc_window(row.executed_at)]

        if options['dry_run'] or not execute:
            self.stdout.write(
                f'DRY-RUN: {len(matched)} WhaleAlertCanonical row ATC truoc {cutoff} '
                f'se bi xoa (symbol={symbol or "ALL"}). Khong ghi DB.'
            )
            return

        alert_ids = [row.alert_id for row in matched]
        with transaction.atomic():
            WhaleAlertCanonical.objects.filter(alert_id__in=alert_ids).delete()
            from signal_intelligence.models import UnifiedAlert
            UnifiedAlert.objects.filter(pk__in=alert_ids, source_ref__startswith='whale_tick:').delete()
        self.stdout.write(f'RECOVER: da xoa {len(matched)} row (symbol={symbol or "ALL"}).')
        if options['chain'] and matched:
            from data_ingest.tasks import backfill_intraday_tick_system
            from market_data.models import IntradayTick

            # R1: xoa tick cu theo (symbol, date) truoc dispatch — neu khong,
            # presence-check trong backfill tra 'skipped' va khong chay enrichment.
            pairs = sorted({(row.symbol, row.session_date) for row in matched})
            for sym, session_date in pairs:
                IntradayTick.objects.filter(
                    symbol=sym, timestamp__date=session_date
                ).delete()
            for sym, session_date in pairs:
                backfill_intraday_tick_system.apply_async(
                    kwargs={'symbol': sym, 'trade_date': session_date.isoformat()},
                )
            self.stdout.write(f'CHAIN: da xoa tick cu va dispatch backfill cho {len(pairs)} (symbol,date).')


def _atc_window(executed_at: datetime) -> bool:
    """True neu executed_at nam trong 14:30:01-14:59:59 ICT."""
    if executed_at.tzinfo is None:
        executed_at = _VN.localize(executed_at)
    wall = executed_at.astimezone(_VN).timetz().replace(tzinfo=None)
    return _ATC_START_ICT <= wall <= _ATC_END_ICT
