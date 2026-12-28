"""PRICE-SCALE-FIX-1227 — guard lệch thang giá nghìn đồng → VND đầy đủ (RED→GREEN)."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
from datetime import timezone as dt_timezone
from decimal import Decimal
from unittest.mock import patch

import pandas as pd
from django.test import SimpleTestCase, TestCase

from data_ingest.tasks import _INTRADAY_BAR_TIMEFRAMES, _floor_intraday_bucket, _hydrate_intraday_symbols
from market_data.dnse_ws_stream import (
    _build_tick_row_from_stream,
    _clear_ref_close_cache,
    _get_ref_close_cached,
    _parse_iso_ts,
)
from market_data.pricing import (
    normalize_price_str,
    normalize_thousand_vnd_price,
    resolve_ref_close_for_symbol_date,
)
from market_data.tick_dedup import build_rest_dedup_key


class PriceScaleHelperTests(SimpleTestCase):
    def test_normalize_helper_vic_thousand_vnd(self) -> None:
        self.assertEqual(normalize_thousand_vnd_price(237, 239100), (237000.0, True))
        self.assertEqual(
            normalize_thousand_vnd_price(Decimal('237'), Decimal('239100')),
            (Decimal('237000'), True),
        )
        self.assertEqual(normalize_thousand_vnd_price('237', 239100), ('237000.0', True))
        self.assertEqual(normalize_price_str('237', 239100), '237000.0')
        # Giữ nguyên: giá đã đúng, ref None, ref < 5000, ratio < 100, giá không dương.
        self.assertEqual(normalize_thousand_vnd_price(239100, 239100), (239100, False))
        self.assertEqual(normalize_thousand_vnd_price(237, None), (237, False))
        self.assertEqual(normalize_thousand_vnd_price(237, 4000), (237, False))
        self.assertEqual(normalize_thousand_vnd_price(237, 10000), (237, False))
        self.assertEqual(normalize_thousand_vnd_price(0, 239100), (0, False))
        self.assertEqual(normalize_price_str(None, 239100), None)
        self.assertEqual(normalize_price_str('', 239100), '')


class BridgePriceScaleTests(SimpleTestCase):
    def setUp(self) -> None:
        _clear_ref_close_cache()

    def tearDown(self) -> None:
        _clear_ref_close_cache()

    @staticmethod
    def _fields(price: str) -> dict[str, str]:
        return {
            'price': price,
            'volume': '100',
            'side': 'buy',
            'timestamp': '2026-12-24T03:00:00+00:00',
            'source': 'rest_dnse',
            'match_type': '',
        }

    def test_bridge_build_tick_row_normalizes_thousand_vnd(self) -> None:
        row = _build_tick_row_from_stream('VIC', '1-0', self._fields('237'), ref_close=239100)
        self.assertEqual(float(row['price']), 237000.0)
        ts = _parse_iso_ts('2026-12-24T03:00:00+00:00')
        expected_key = build_rest_dedup_key(
            symbol='VIC', timestamp=ts, price=row['price'], volume=100,
            side=row['side'], match_type='', source='rest_dnse', seq_in_key=0,
        )
        raw_key = build_rest_dedup_key(
            symbol='VIC', timestamp=ts, price='237', volume=100,
            side=row['side'], match_type='', source='rest_dnse', seq_in_key=0,
        )
        self.assertEqual(row['dedup_key'], expected_key)
        self.assertNotEqual(row['dedup_key'], raw_key)

    def test_bridge_build_tick_row_keeps_correct_price(self) -> None:
        row = _build_tick_row_from_stream('VIC', '1-0', self._fields('239100'), ref_close=239100)
        self.assertEqual(float(row['price']), 239100.0)
        row_no_ref = _build_tick_row_from_stream('VIC', '1-0', self._fields('237'), ref_close=None)
        self.assertEqual(float(row_no_ref['price']), 237.0)

    @patch('market_data.pricing.resolve_ref_close_for_symbol_date', return_value=239100.0)
    def test_bridge_ref_close_cache_ttl_and_clear(self, mock_resolve) -> None:
        ts = _parse_iso_ts('2026-12-24T03:00:00+00:00')
        self.assertEqual(_get_ref_close_cached('VIC', ts), 239100.0)
        self.assertEqual(_get_ref_close_cached('VIC', ts), 239100.0)
        self.assertEqual(mock_resolve.call_count, 1)
        _clear_ref_close_cache()
        self.assertEqual(_get_ref_close_cached('VIC', ts), 239100.0)
        self.assertEqual(mock_resolve.call_count, 2)


class AdapterPriceScaleTests(SimpleTestCase):
    @staticmethod
    def _frame(price: float) -> pd.DataFrame:
        return pd.DataFrame([{
            'time': '2026-12-24 10:00:00+07:00',
            'price': price,
            'volume': 100,
            'side': 'mua',
        }])

    @patch('market_data.pricing.resolve_ref_close_for_symbol_date', return_value=239100.0)
    def test_adapter_normalize_rows_scales_thousand_vnd(self, _mock_resolve) -> None:
        from market_data.vnbroker_adapter import _normalize_intraday_trade_rows

        rows = _normalize_intraday_trade_rows(self._frame(237), 'VIC')
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['price'], 237000.0)

    @patch('market_data.pricing.resolve_ref_close_for_symbol_date', return_value=239100.0)
    def test_adapter_normalize_rows_keeps_vnd(self, _mock_resolve) -> None:
        from market_data.vnbroker_adapter import _normalize_intraday_trade_rows

        rows = _normalize_intraday_trade_rows(self._frame(239100), 'VIC')
        self.assertEqual(rows[0]['price'], 239100.0)


class RecomputePriceScaleTests(SimpleTestCase):
    @staticmethod
    def _rows(price: int) -> list[dict]:
        ts = datetime(2026, 12, 24, 3, 0, tzinfo=dt_timezone.utc)
        return [{'timestamp': ts, 'price': price, 'volume': 10, 'source': 'dnse_system'}]

    def test_recompute_bar_payloads_from_ticks_with_ref_close(self) -> None:
        from data_ingest.intraday_bar_recompute import recompute_bar_payloads_from_ticks

        rows = self._rows(237)
        ts = rows[0]['timestamp']
        affected = {(tf, _floor_intraday_bucket(ts, tf)) for tf in _INTRADAY_BAR_TIMEFRAMES}
        payloads = recompute_bar_payloads_from_ticks(
            'VIC', rows, affected, _floor_intraday_bucket, _INTRADAY_BAR_TIMEFRAMES, ref_close=239100,
        )
        self.assertTrue(payloads)
        for key, payload in payloads.items():
            if key[0] == '1H':
                for field in ('open', 'high', 'low', 'close'):
                    self.assertEqual(payload[field], Decimal('237000'), f'{field} sai thang')
        no_ref = recompute_bar_payloads_from_ticks(
            'VIC', rows, affected, _floor_intraday_bucket, _INTRADAY_BAR_TIMEFRAMES,
        )
        self.assertEqual(no_ref[('1H', _floor_intraday_bucket(ts, '1H'))]['close'], Decimal('237'))

    def test_recompute_does_not_double_normalize(self) -> None:
        from data_ingest.intraday_bar_recompute import recompute_bar_payloads_from_ticks

        rows = self._rows(239100)
        ts = rows[0]['timestamp']
        affected = {('1H', _floor_intraday_bucket(ts, '1H'))}
        payloads = recompute_bar_payloads_from_ticks(
            'VIC', rows, affected, _floor_intraday_bucket, ('1H',), ref_close=239100,
        )
        self.assertEqual(payloads[('1H', _floor_intraday_bucket(ts, '1H'))]['close'], Decimal('239100'))


class WarmPathPriceScaleTests(TestCase):
    @patch('data_ingest.tasks._fetch_tape_with_timeout')
    def test_warm_intraday_universe_passes_ref_close_to_recompute(self, mock_fetch) -> None:
        from data_ingest import intraday_bar_recompute
        from market_data.models import DailyPrice, IntradayBar, IntradayTick

        day = date(2026, 12, 24)
        # 10:00 ICT = 03:00 UTC
        ts = datetime.combine(day, time(10, 0)).replace(tzinfo=dt_timezone.utc) - timedelta(hours=7)
        DailyPrice.objects.create(
            symbol='VIC', date=day, open=Decimal('239000'), high=Decimal('240000'),
            low=Decimal('238000'), raw_close=Decimal('239100'), adj_close=Decimal('239100'),
            volume=1000000,
        )
        mock_fetch.return_value = {
            'trades': [{
                'timestamp': ts.isoformat(), 'price': '237', 'volume': 100,
                'side': 'BUY', 'match_type': 'NormalMatch',
            }],
            'source': 'vnbroker',
        }
        seen: list[float | None] = []
        original = intraday_bar_recompute.recompute_bar_payloads_from_ticks

        def _spy(*args, **kwargs):
            seen.append(kwargs.get('ref_close'))
            return original(*args, **kwargs)

        with patch.object(intraday_bar_recompute, 'recompute_bar_payloads_from_ticks', side_effect=_spy):
            _hydrate_intraday_symbols([{'symbol': 'VIC', 'page_size': 50}], ['intraday_ticks', 'intraday_bars'])

        self.assertEqual(seen, [239100.0], 'warm path phải truyền ref_close cho recompute')
        self.assertEqual(IntradayTick.objects.get(symbol='VIC').price, Decimal('237000'))
        bar = IntradayBar.objects.get(symbol='VIC', timeframe='1H', datetime=_floor_intraday_bucket(ts, '1H'))
        for field in ('open', 'high', 'low', 'close'):
            self.assertEqual(getattr(bar, field), Decimal('237000'), f'bar {field} sai thang')

    def test_resolve_ref_close_for_symbol_date_uses_latest_le(self) -> None:
        from market_data.models import DailyPrice

        DailyPrice.objects.create(
            symbol='VIC', date=date(2026, 12, 23), open=Decimal('238000'), high=Decimal('239000'),
            low=Decimal('237000'), adj_close=Decimal('238500'), volume=1000,
        )
        self.assertEqual(resolve_ref_close_for_symbol_date('VIC', date(2026, 12, 24)), 238500.0)
        self.assertIsNone(resolve_ref_close_for_symbol_date('VIC', date(2026, 12, 22)))

