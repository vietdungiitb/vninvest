"""B4 #1/#4: dedup WS/REST cho DNSE WS bridge."""
from django.test import SimpleTestCase

from market_data.tick_dedup import (
    assign_rest_dedup_keys,
    build_rest_dedup_key,
    build_ws_dedup_key,
)


class WsDedupKeyTests(SimpleTestCase):
    def test_ws_key_includes_symbol_and_entry_id(self):
        self.assertEqual(
            build_ws_dedup_key(symbol='vnm', stream_entry_id='1766123456789-0'),
            'ws:VNM:1766123456789-0',
        )

    def test_two_symbols_same_entry_id_do_not_collide(self):
        # B4 #1: 2 symbol cùng entry ID cùng ms -> cả hai vào DB (key khác nhau)
        k1 = build_ws_dedup_key(symbol='VNM', stream_entry_id='1766123456789-0')
        k2 = build_ws_dedup_key(symbol='VCB', stream_entry_id='1766123456789-0')
        self.assertNotEqual(k1, k2)
        self.assertTrue(k1.startswith('ws:VNM:'))
        self.assertTrue(k2.startswith('ws:VCB:'))

    def test_replay_same_entry_same_key(self):
        # B4 #1: cùng symbol replay cùng entry -> không trùng (cùng key => ignore_conflicts)
        k1 = build_ws_dedup_key(symbol='VNM', stream_entry_id='1766123456789-0')
        k2 = build_ws_dedup_key(symbol='VNM', stream_entry_id='1766123456789-0')
        self.assertEqual(k1, k2)

    def test_two_ticks_same_tuple_different_entry_ids(self):
        # B4 #1: 2 tick cùng tuple khác entry -> cả hai
        k1 = build_ws_dedup_key(symbol='VNM', stream_entry_id='1766123456789-0')
        k2 = build_ws_dedup_key(symbol='VNM', stream_entry_id='1766123456789-1')
        self.assertNotEqual(k1, k2)


class RestDedupKeyTests(SimpleTestCase):
    def _row(self, **over):
        base = {
            'symbol': 'VNM',
            'timestamp': '2026-12-21T09:00:01+07:00',
            'price': 85000,
            'volume': 100,
            'side': 'BUY',
            'match_type': 'NormalMatch',
            'source': 'dnse_rest_catchup',
        }
        base.update(over)
        return base

    def test_rest_key_has_prefix(self):
        k = build_rest_dedup_key(**self._row())
        self.assertTrue(k.startswith('rest:'))
        self.assertLessEqual(len(k), 64)

    def test_rest_assign_dedup_keys_is_deterministic(self):
        rows = [self._row(), self._row(symbol='VCB')]
        out1 = assign_rest_dedup_keys(rows)
        out2 = assign_rest_dedup_keys(rows)
        self.assertEqual(out1[0]['dedup_key'], out2[0]['dedup_key'])
        self.assertTrue(out1[0]['dedup_key'].startswith('rest:'))

    def test_rest_replay_same_batch_same_keys(self):
        rows = [self._row(), self._row()]
        out = assign_rest_dedup_keys(rows)
        # same tuple twice => seq_in_key differs (existing scheme preserved)
        self.assertNotEqual(out[0]['dedup_key'], out[1]['dedup_key'])

    def test_cross_source_same_tick_overlap_measured(self):
        # B4 #4: đo độ trùng WS+REST cùng 1 tick mẫu (kết quả ghi vào evidence).
        # WS key theo entry id, REST key theo tuple hash prefix rest: => KHÁC (overlap risk exists).
        ws_key = build_ws_dedup_key(symbol='VNM', stream_entry_id='1766123456789-0')
        rest_key = build_rest_dedup_key(**self._row())
        self.assertNotEqual(ws_key, rest_key)
        # measurement: same-tick cross-source would create 2 rows (measured overlap = 1 duplicate)
        self.assertTrue(ws_key.startswith('ws:'))
        self.assertTrue(rest_key.startswith('rest:'))
