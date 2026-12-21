"""S4 / REQ-BE-M05 — dọn WhaleAlertCanonical ATC bị ép `UNKNOWN → sell`.

Bối cảnh: trước `6e50418a9` (2026-11-24), mọi tick UNKNOWN (chủ yếu ATC 14:30–14:45)
bị ghi thành `side='sell'`; `backfill_session_facts_buckets` sau đó đọc lại chính các
row này → lệch ~94.5% sell khung 14:00. Code hiện đã đúng (guard ở tasks.py:281-282),
chỉ còn dữ liệu lịch sử cần dọn.

An toàn (cập nhật sau audit độc lập 2026-11-29):
  - Mac dinh `--dry-run` trong tu doc; lenh that CHI chay khi truyen `--execute`.
  - Predicate: session_date < cutoff, side in (buy, sell),
    alert__source_ref__startswith='whale_tick:', va executed_at trong khung
    14:30:01–14:59:59.999999 ICT (UTC 07:30:01–07:59:59.999999). Khong dung field
    `session_phase`/`match_type` (khong ton tai tren WhaleAlertCanonical).
  - KHONG xoa `UnifiedAlert` cha: chi danh dau metadata `recovered_atc=True` va
    xoa `source_ref` de tranh CASCADE `UserAlertDelivery` (audit A1, P0). Delivery
    history cua user duoc giu nguyen.
  - `--chain` KHONG xoa tick tu dong (audit D-1): chi dispatch backfill. Xoa tick
    chi khi truyen them `--purge-ticks --confirm-purge` (audit A2).
  - `--expect-count` de khoa dry-run → execute: abort neu so row khac (audit D-6).
  - Idempotent: chay lan 2 thay 0 row.
  - Co `--symbol` de chay canary VIC/FPT/VNM truoc khi mo rong.
"""
from __future__ import annotations

from datetime import date, datetime
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from market_serving import reconciliation as _reconciliation

_CUTOFF = date(2026, 11, 24)


class Command(BaseCommand):
    help = 'Don WhaleAlertCanonical ATC cu bi ep sell (S4/REQ-BE-M05). Mac dinh dry-run.'

    def add_arguments(self, parser):
        parser.add_argument('--execute', action='store_true', help='Thuc su xoa (mac dinh chi dry-run)')
        parser.add_argument('--dry-run', action='store_true', help='Chi in so row se xoa')
        parser.add_argument('--symbol', type=str, default='', help='Chi xu ly 1 ma (canary)')
        parser.add_argument('--cutoff', type=str, default=_CUTOFF.isoformat(), help='Ngay gioi han (YYYY-MM-DD)')
        parser.add_argument('--chain', action='store_true',
                            help='Deprecated: chi dispatch backfill; KHONG xoa tick (audit D-1)')
        parser.add_argument('--purge-ticks', action='store_true',
                            help='Xoa IntradayTick cu theo (symbol,date) — can --confirm-purge')
        parser.add_argument('--confirm-purge', action='store_true',
                            help='Xac nhan xoa tick (bat buoc voi --purge-ticks)')
        parser.add_argument('--expect-count', type=int, default=None,
                            help='Khoa dry-run→execute: abort neu so row khac')

    def handle(self, *args, **options):
        from signal_intelligence.models import WhaleAlertCanonical

        cutoff = date.fromisoformat(options['cutoff'])
        execute = bool(options['execute']) and not options['dry_run']
        symbol = str(options['symbol'] or '').strip().upper()

        candidates = WhaleAlertCanonical.objects.filter(
            session_date__lt=cutoff,
            side__in=('buy', 'sell'),
            alert__source_ref__startswith='whale_tick:',
        )
        if symbol:
            candidates = candidates.filter(symbol=symbol)
        # pgbouncer-safe: khong .iterator() (server-side cursor). Chi lay field can.
        rows = list(candidates.values_list('alert_id', 'executed_at', 'symbol', 'session_date'))
        matched = [r for r in rows if _atc_window(r[1])]

        if options['expect_count'] is not None and len(matched) != options['expect_count']:
            self.stderr.write(
                f'ABORT: expect-count={options["expect_count"]} but matched={len(matched)} '
                f'(symbol={symbol or "ALL"}). Khong ghi DB.'
            )
            return

        if options['dry_run'] or not execute:
            self.stdout.write(
                f'DRY-RUN: {len(matched)} WhaleAlertCanonical row ATC truoc {cutoff} '
                f'se bi xoa (symbol={symbol or "ALL"}). Khong ghi DB.'
            )
            return

        alert_ids = [r[0] for r in matched]
        with transaction.atomic():
            WhaleAlertCanonical.objects.filter(alert_id__in=alert_ids).delete()
            # A1 (P0): khong xoa UnifiedAlert cha de tranh CASCADE UserAlertDelivery.
            # Danh dau metadata + xoa source_ref (unique constraint cho phep rong).
            if alert_ids:
                # A1 (P0): khong xoa UnifiedAlert cha (tranhn CASCADE UserAlertDelivery).
                # Danh dau metadata + xoa source_ref de tranhn re-process; giu delivery history.
                from signal_intelligence.models import UnifiedAlert
                for alert in UnifiedAlert.objects.filter(pk__in=alert_ids).iterator():
                    md = dict(alert.metadata or {})
                    md['recovered_atc'] = True
                    alert.metadata = md
                    alert.source_ref = ''
                    alert.save(update_fields=['metadata', 'source_ref'])
        self.stdout.write(f'RECOVER: da xoa {len(matched)} row (symbol={symbol or "ALL"}).')

        if options['purge_ticks']:
            if not options['confirm_purge']:
                self.stderr.write('ABORT: --purge-ticks can --confirm-purge. Khong xoa tick.')
            else:
                from market_data.models import IntradayTick
                pairs = sorted({(r[2], r[3]) for r in matched})
                with transaction.atomic():
                    for sym, session_date in pairs:
                        IntradayTick.objects.filter(symbol=sym, timestamp__date=session_date).delete()
                self.stdout.write(f'PURGE-TICKS: da xoa tick cu cho {len(pairs)} (symbol,date).')

        if options['chain']:
            self.stderr.write(
                'WARN: --chain khong xoa tick tu dong (audit D-1). '
                'Dung --purge-ticks --confirm-purge neu can. Dispatch backfill...'
            )
            if matched:
                from service_ops.backpressure import guarded_enqueue

                pairs = sorted({(r[2], r[3]) for r in matched})
                enqueued = 0
                deferred = 0
                for sym, session_date in pairs:
                    dispatch = guarded_enqueue(
                        'data_ingest.tasks.backfill_intraday_tick_system',
                        kwargs={'symbol': sym, 'trade_date': session_date.isoformat()},
                    )
                    if dispatch.get('enqueued'):
                        enqueued += 1
                    else:
                        deferred += 1
                self.stdout.write(
                    f'CHAIN: da dispatch backfill cho {enqueued} (symbol,date); deferred={deferred}.'
                )


def _atc_window(executed_at: datetime) -> bool:
    """Alias uỷ quyền cho SSOT `market_serving.reconciliation._atc_window`.

    Không định nghĩa lại ngưỡng thời gian. Truy cập qua module (không phải
    `from ... import _atc_window`) để patch vào helper dùng chung có hiệu lực
    ngay tại lần gọi — đây là bằng chứng SSOT của slice S6.
    """
    return _reconciliation._atc_window(executed_at)
