"""S6 / REQ-BE-M09 — `_atc_window` la SSOT: recovery command phai dung chung helper.

Fail-before (truoc khi sua `recover_whale_auction_canonical.py`):
  - `test_recovery_predicate_follows_shared_helper` -> RED: patch vao
    `market_serving.reconciliation._atc_window` khong anh huong den predicate
    cua recovery command (command con dung 2 hang rieng).
  - `test_boundary_145959_500000_is_atc` -> RED: helper cu dung `<=14:59:59`
    nen loai sub-second, trong khi hanh vi can giu la exclusive 15:00:00
    (xem `signal_intelligence/tests/test_recovery_auction_canonical.py:120-126`).

Khong can DB: chi assert predicate thuan, `databases = set()`.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone as dt_timezone
from unittest.mock import patch

import pytz
from django.test import SimpleTestCase

from market_serving.reconciliation import _atc_window as shared_atc_window
from signal_intelligence.management.commands.recover_whale_auction_canonical import (
    _atc_window as recovery_atc_window,
)

_VN = pytz.timezone('Asia/Ho_Chi_Minh')
_DAY = date(2026, 9, 18)


def _ict(hour: int, minute: int, second: int = 0, microsecond: int = 0) -> datetime:
    return _VN.localize(
        datetime.combine(_DAY, time(hour, minute, second, microsecond))
    ).astimezone(dt_timezone.utc)


class AtcWindowSsoTests(SimpleTestCase):
    databases = set()

    def test_recovery_predicate_follows_shared_helper(self) -> None:
        """Patch helper dung chung phai thay doi ket qua predicate cua recovery."""
        ts = _ict(14, 45)  # 14:45 ICT — gia tri that, khong assert rong (L-V04).
        self.assertTrue(shared_atc_window(ts))
        self.assertTrue(recovery_atc_window(ts))

        with patch('market_serving.reconciliation._atc_window', return_value=False) as mocked:
            self.assertFalse(recovery_atc_window(ts))
        mocked.assert_called_once_with(ts)

    def test_boundary_145959_is_atc(self) -> None:
        ts = _ict(14, 59, 59)
        self.assertTrue(shared_atc_window(ts))
        self.assertTrue(recovery_atc_window(ts))

    def test_boundary_145959_500000_is_atc(self) -> None:
        """Giu nguyen bien tren exclusive 15:00:00 (A9, test cu o signal_intelligence)."""
        ts = _ict(14, 59, 59) + timedelta(microseconds=500000)
        self.assertTrue(shared_atc_window(ts))
        self.assertTrue(recovery_atc_window(ts))

    def test_boundary_150000_is_not_atc(self) -> None:
        ts = _ict(15, 0, 0)
        self.assertFalse(shared_atc_window(ts))
        self.assertFalse(recovery_atc_window(ts))

    def test_boundary_143000_is_continuous_not_atc(self) -> None:
        """14:30:00 thuoc CONTINUOUS theo market_data/session_phase.py:61-62."""
        from market_data.session_phase import CONTINUOUS, resolve_session_phase

        ts = _ict(14, 30, 0)
        self.assertFalse(shared_atc_window(ts))
        self.assertFalse(recovery_atc_window(ts))
        self.assertEqual(resolve_session_phase(ts, None), CONTINUOUS)
