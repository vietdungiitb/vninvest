"""B4 #2/#5: config DB-first + session gate fail-closed."""
import os
from datetime import datetime, timezone as dt_timezone
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from market_data.dnse_ws_stream import load_dnse_ws_config, ws_session_window_open, ws_session_allows


class ConfigDbFirstTests(SimpleTestCase):
    def test_default_off_when_not_configured(self):
        # B4 #2: default tắt khi chưa cấu hình
        fake_cfg = SimpleNamespace(extra={})
        with patch('market_data.vnbroker_adapter.get_active_config', return_value=fake_cfg):
            with patch.dict(os.environ, {}, clear=True):
                cfg = load_dnse_ws_config()
        self.assertFalse(cfg['enabled'])
        self.assertTrue(cfg['session_only'])

    def test_db_primary_enabled(self):
        fake_cfg = SimpleNamespace(extra={'dnse_ws': {'enabled': True, 'hot_symbols': ['AAA', 'BBB']}})
        with patch('market_data.vnbroker_adapter.get_active_config', return_value=fake_cfg):
            with patch.dict(os.environ, {}, clear=True):
                cfg = load_dnse_ws_config()
        self.assertTrue(cfg['enabled'])
        self.assertEqual(cfg['hot_symbols'], ['AAA', 'BBB'])

    def test_env_secondary_override(self):
        # B4 #2: env chỉ override thứ cấp nếu có giá trị rõ
        fake_cfg = SimpleNamespace(extra={'dnse_ws': {'enabled': False, 'hot_symbols': ['AAA']}})
        with patch('market_data.vnbroker_adapter.get_active_config', return_value=fake_cfg):
            with patch.dict(os.environ, {'DNSE_WS_ENABLED': 'true', 'DNSE_WS_HOT_SYMBOLS': 'VCB,HPG'}, clear=True):
                cfg = load_dnse_ws_config()
        self.assertTrue(cfg['enabled'])
        self.assertEqual(cfg['hot_symbols'], ['VCB', 'HPG'])

    def test_db_read_error_fail_closed(self):
        with patch('market_data.vnbroker_adapter.get_active_config', side_effect=RuntimeError('db down')):
            with patch.dict(os.environ, {}, clear=True):
                cfg = load_dnse_ws_config()
        self.assertFalse(cfg['enabled'])


class DataWatchdogLoaderTests(SimpleTestCase):
    """VN-BROKER-312-UPGRADE-1219 B4 #2: key/env mới + fallback key/env cũ ở loader."""

    def _load(self, extra, env):
        fake_cfg = SimpleNamespace(extra={'dnse_ws': extra} if extra is not None else {})
        with patch('market_data.vnbroker_adapter.get_active_config', return_value=fake_cfg):
            with patch.dict(os.environ, env, clear=True):
                return load_dnse_ws_config()

    def test_default_600_when_unset(self):
        cfg = self._load({}, {})
        self.assertEqual(cfg['data_watchdog_seconds'], 600)
        self.assertNotIn('watchdog_seconds', cfg)

    def test_db_legacy_key_fallback(self):
        cfg = self._load({'watchdog_seconds': 123}, {})
        self.assertEqual(cfg['data_watchdog_seconds'], 123)

    def test_db_new_key_wins_over_legacy(self):
        cfg = self._load({'watchdog_seconds': 123, 'data_watchdog_seconds': 456}, {})
        self.assertEqual(cfg['data_watchdog_seconds'], 456)

    def test_env_new_key(self):
        cfg = self._load({}, {'DNSE_WS_DATA_WATCHDOG_SECONDS': '789'})
        self.assertEqual(cfg['data_watchdog_seconds'], 789)

    def test_env_legacy_fallback_maps_to_new_key(self):
        cfg = self._load({}, {'DNSE_WS_WATCHDOG_SECONDS': '321'})
        self.assertEqual(cfg['data_watchdog_seconds'], 321)

    def test_env_new_wins_over_legacy(self):
        cfg = self._load({}, {'DNSE_WS_WATCHDOG_SECONDS': '321', 'DNSE_WS_DATA_WATCHDOG_SECONDS': '789'})
        self.assertEqual(cfg['data_watchdog_seconds'], 789)


class SessionGateFailClosedTests(SimpleTestCase):
    def test_open_inside_window(self):
        # Monday 10:00 ICT
        now = datetime(2026, 12, 22, 3, 0, 0, tzinfo=dt_timezone.utc)  # 10:00+07
        cfg = {'session_only': True, 'session_tz': 'Asia/Ho_Chi_Minh', 'session_days': '0,1,2,3,4',
               'session_start_minutes': 8 * 60 + 30, 'session_end_minutes': 15 * 60 + 30}
        self.assertTrue(ws_session_window_open(now=now, cfg=cfg))
        self.assertTrue(ws_session_allows(cfg=cfg, now=now))

    def test_closed_outside_window(self):
        # Monday 07:00 ICT
        now = datetime(2026, 12, 22, 0, 0, 0, tzinfo=dt_timezone.utc)  # 07:00+07
        cfg = {'session_only': True}
        self.assertFalse(ws_session_window_open(now=now, cfg=cfg))

    def test_closed_on_weekend(self):
        # Saturday 10:00 ICT
        now = datetime(2026, 12, 20, 3, 0, 0, tzinfo=dt_timezone.utc)
        cfg = {'session_only': True}
        self.assertFalse(ws_session_window_open(now=now, cfg=cfg))

    def test_fail_closed_on_bad_timezone(self):
        # B4 #5: không xác định được cửa sổ => không kết nối (fail-closed)
        now = datetime(2026, 12, 22, 3, 0, 0, tzinfo=dt_timezone.utc)
        cfg = {'session_only': True, 'session_tz': 'Not/AZone'}
        self.assertFalse(ws_session_window_open(now=now, cfg=cfg))

    def test_session_only_false_allows(self):
        now = datetime(2026, 12, 20, 3, 0, 0, tzinfo=dt_timezone.utc)  # weekend
        cfg = {'session_only': False}
        self.assertTrue(ws_session_allows(cfg=cfg, now=now))

    def test_does_not_call_in_trading_session(self):
        # B4 #5: không gọi _in_trading_session() fail-open
        now = datetime(2026, 12, 22, 3, 0, 0, tzinfo=dt_timezone.utc)
        cfg = {'session_only': True}
        with patch('market_serving.realtime_prefetch._in_trading_session', side_effect=AssertionError('must not be called')):
            # should not raise
            self.assertTrue(ws_session_window_open(now=now, cfg=cfg))
