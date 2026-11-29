"""S4 / REQ-BE-M05 — recovery command (code + unit test ONLY; khong chay staging).

Fail-before tren code cu: management command chua ton tai => CommandError.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone as dt_timezone
from decimal import Decimal
from io import StringIO
from unittest.mock import patch

import pytz
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from signal_intelligence.models import UnifiedAlert, WhaleAlertCanonical

_VN = pytz.timezone('Asia/Ho_Chi_Minh')
_CUTOFF = date(2026, 11, 24)


def _ict(day: date, hour: int, minute: int, second: int = 0) -> datetime:
    return _VN.localize(datetime.combine(day, time(hour, minute, second))).astimezone(dt_timezone.utc)


def _seed(symbol: str, day: date, ts: datetime, *, side: str = 'sell', source_ref: str = 'whale_tick:VIC:x'):
    alert = UnifiedAlert.objects.create(
        alert_type='whale', symbol=symbol, title='seed', session_date=day,
        triggered_at=ts, source_ref=f'{source_ref}:{symbol}:{day}:{ts.isoformat()}',
    )
    return WhaleAlertCanonical.objects.create(
        alert=alert, symbol=symbol, session_date=day, side=side,
        price=Decimal('100000'), volume=1000, matched_value=100_000_000,
        executed_at=ts,
    )


class RecoverWhaleAuctionCanonicalTests(TestCase):
    def setUp(self) -> None:
        self.bad = _seed('VIC', date(2026, 9, 18), _ict(date(2026, 9, 18), 14, 45, 18))
        self.recent = _seed('VIC', date(2026, 11, 25), _ict(date(2026, 11, 25), 14, 45, 18))
        self.continuous = _seed('VIC', date(2026, 9, 18), _ict(date(2026, 9, 18), 10, 30))
        self.other_source = _seed(
            'VIC', date(2026, 9, 18), _ict(date(2026, 9, 18), 14, 40),
            source_ref='tick_session:VIC',
        )

    def test_dry_run_does_not_delete(self) -> None:
        out = StringIO()
        call_command('recover_whale_auction_canonical', dry_run=True, stdout=out)
        self.assertEqual(WhaleAlertCanonical.objects.count(), 4)
        self.assertIn('1', out.getvalue())

    def test_cleanup_is_idempotent(self) -> None:
        call_command('recover_whale_auction_canonical', execute=True, stdout=StringIO())
        self.assertFalse(WhaleAlertCanonical.objects.filter(pk=self.bad.pk).exists())
        self.assertEqual(WhaleAlertCanonical.objects.count(), 3)
        out = StringIO()
        call_command('recover_whale_auction_canonical', execute=True, stdout=out)
        self.assertEqual(WhaleAlertCanonical.objects.count(), 3)
        self.assertIn('0', out.getvalue())

    @patch('data_ingest.tasks.backfill_intraday_tick_system.apply_async')
    def test_chain_dispatch_only_when_requested(self, mock_apply) -> None:
        from market_data.models import IntradayTick

        old_tick = IntradayTick.objects.create(
            symbol='VIC', timestamp=_ict(date(2026, 9, 18), 14, 45),
            price=Decimal('100000'), volume=100, side='BUY', match_type='ATC',
        )
        call_command('recover_whale_auction_canonical', dry_run=True, chain=True, stdout=StringIO())
        mock_apply.assert_not_called()
        self.assertTrue(IntradayTick.objects.filter(pk=old_tick.pk).exists())
        call_command('recover_whale_auction_canonical', execute=True, chain=True, stdout=StringIO())
        self.assertEqual(mock_apply.call_count, 1)
        self.assertEqual(mock_apply.call_args.kwargs['kwargs']['symbol'], 'VIC')
        # Audit D-1: --chain KHONG xoa tick tu dong (tranhn xoa ca ngay).
        self.assertTrue(IntradayTick.objects.filter(pk=old_tick.pk).exists())

    def test_dry_run_works_without_server_side_cursor(self) -> None:
        """pgbouncer khong giu server-side cursor — .,iterator() se loi InvalidCursorName."""
        from unittest.mock import patch

        from django.db.models.query import QuerySet

        with patch.object(QuerySet, 'iterator', side_effect=AssertionError('no server-side cursor')):
            call_command('recover_whale_auction_canonical', dry_run=True, stdout=StringIO())
        self.assertEqual(WhaleAlertCanonical.objects.count(), 4)

    def test_symbol_filter(self) -> None:
        _seed('FPT', date(2026, 9, 18), _ict(date(2026, 9, 18), 14, 45))
        call_command('recover_whale_auction_canonical', symbol='FPT', execute=True, stdout=StringIO())
        self.assertTrue(WhaleAlertCanonical.objects.filter(pk=self.bad.pk).exists())
        self.assertEqual(WhaleAlertCanonical.objects.filter(symbol='FPT').count(), 0)
    def test_execute_preserves_unified_alert_and_deliveries(self) -> None:
        """Audit A1/D-2: xoa canonical KHONG duoc xoa UnifiedAlert cha (CASCADE UserAlertDelivery)."""
        from django.contrib.auth import get_user_model

        from signal_intelligence.models import UserAlertDelivery

        user = get_user_model().objects.create_user(username='delivery-user', password='pass')
        delivery = UserAlertDelivery.objects.create(user=user, alert=self.bad.alert)
        self.assertEqual(UserAlertDelivery.objects.count(), 1)

        call_command('recover_whale_auction_canonical', execute=True, stdout=StringIO())

        self.assertFalse(WhaleAlertCanonical.objects.filter(pk=self.bad.pk).exists())
        self.assertTrue(UnifiedAlert.objects.filter(pk=self.bad.alert_id).exists())
        self.assertEqual(UserAlertDelivery.objects.count(), 1)
        self.assertTrue(UserAlertDelivery.objects.filter(pk=delivery.pk).exists())

    def test_expect_count_aborts_on_mismatch(self) -> None:
        """Audit D-6: --expect-count khac so row -> abort, khong ghi DB."""
        call_command(
            'recover_whale_auction_canonical', execute=True, expect_count=999, stdout=StringIO(),
        )
        self.assertEqual(WhaleAlertCanonical.objects.count(), 4)

    def test_boundary_microsecond_included(self) -> None:
        """Audit A9: 14:59:59.5 ICT phai bi xoa (bien tren exclusive 15:00)."""
        ts = _ict(date(2026, 9, 18), 14, 59, 59) + timedelta(microseconds=500000)
        _seed('VIC', date(2026, 9, 18), ts, source_ref='whale_tick:VIC:boundary')
        row = WhaleAlertCanonical.objects.get(executed_at=ts)
        call_command('recover_whale_auction_canonical', execute=True, stdout=StringIO())
        self.assertFalse(WhaleAlertCanonical.objects.filter(pk=row.pk).exists())

    def test_purge_ticks_requires_confirm(self) -> None:
        """Audit D-1: --purge-ticks khong --confirm-purge -> khong xoa tick."""
        from market_data.models import IntradayTick

        tick = IntradayTick.objects.create(
            symbol='VIC', timestamp=_ict(date(2026, 9, 18), 14, 45),
            price=Decimal('100000'), volume=100, side='BUY', match_type='ATC',
        )
        call_command(
            'recover_whale_auction_canonical', execute=True, purge_ticks=True, stdout=StringIO(),
        )
        self.assertTrue(IntradayTick.objects.filter(pk=tick.pk).exists())
