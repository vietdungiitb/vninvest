"""VN-BROKER-312-UPGRADE-1219 AC2: AST-gate cấm private API vnbroker trong dnse_ws_stream.py.

Gate là hàm thuần `find_private_api_violations(source)` để self-test gieo vi phạm
kèm control case (L-V01): mẫu sạch phải 0 vi phạm, từng mẫu vi phạm phải đỏ —
kể cả nối chuỗi hằng `'_message' + '_handler'` (fold BinOp) và `__dict__` subscript.
"""
import ast
from pathlib import Path

from django.test import SimpleTestCase

FORBIDDEN_ATTRS = frozenset({
    '_message_handler',
    '_handle_message',
    'on_tick',
    'on_top_price',
    'on_board_event',
})
_DYNAMIC_FUNCS = frozenset({'getattr', 'setattr', 'hasattr', 'delattr'})


def _fold_const_str(node):
    """Fold chuỗi hằng: Constant str hoặc BinOp(Add) nối chuỗi hằng."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _fold_const_str(node.left)
        right = _fold_const_str(node.right)
        if left is not None and right is not None:
            return left + right
    return None


def _is_dict_subscript_target(node):
    # client.__dict__[...] hoặc vars(client)[...]
    if isinstance(node, ast.Attribute) and node.attr == '__dict__':
        return True
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'vars':
        return True
    return False


def find_private_api_violations(source: str) -> list[str]:
    tree = ast.parse(source.lstrip('\ufeff'))
    violations: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr in FORBIDDEN_ATTRS:
            violations.append(f'attr:{node.lineno}:{node.attr}')
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in _DYNAMIC_FUNCS:
            if len(node.args) >= 2:
                folded = _fold_const_str(node.args[1])
                if folded in FORBIDDEN_ATTRS:
                    violations.append(f'dynamic:{node.lineno}:{folded}')
        elif isinstance(node, ast.Subscript) and _is_dict_subscript_target(node.value):
            folded = _fold_const_str(node.slice)
            if folded in FORBIDDEN_ATTRS:
                violations.append(f'dict-subscript:{node.lineno}:{folded}')
        # chuỗi hằng (kể cả sau fold BinOp) thuộc danh sách cấm
        folded = _fold_const_str(node) if isinstance(node, (ast.Constant, ast.BinOp)) else None
        if folded in FORBIDDEN_ATTRS and not isinstance(node, ast.Attribute):
            # tránh double-count với Call động đã ghi ở trên: BinOp/Constant trần vẫn tính
            if isinstance(node, ast.Constant) or (isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add)):
                if not any(v.split(':')[1] == str(node.lineno) and v.endswith(folded) and v.startswith('dynamic:') for v in violations):
                    violations.append(f'const:{node.lineno}:{folded}')
    return violations


def _source_path() -> Path:
    return Path(__file__).resolve().parents[1] / 'dnse_ws_stream.py'


class PublicApiGateTests(SimpleTestCase):
    def test_gate_clean_on_real_source(self):
        source = _source_path().read_text(encoding='utf-8')
        violations = find_private_api_violations(source)
        self.assertEqual(violations, [], f'private API violations in dnse_ws_stream.py: {violations}')

    def test_gate_clean_on_clean_sample(self):
        # control dương tính (L-V01): mẫu dùng public API phải 0 vi phạm
        sample = (
            "client = DNSEWebSocketClient(cfg, on_message=handler)\n"
            "client.set_message_handler(handler)\n"
            "name = getattr(client, 'encoding')\n"
        )
        self.assertEqual(find_private_api_violations(sample), [])

    def test_gate_catches_seeded_violations(self):
        samples = {
            'getattr-const': "x = getattr(client, '_message_handler')\n",
            'setattr-const': "setattr(client, '_handle_message', f)\n",
            'hasattr-const': "if hasattr(client, 'on_tick'): pass\n",
            'dict-subscript': "client.__dict__['_message_handler'] = f\n",
            'vars-subscript': "vars(client)['_handle_message'] = f\n",
            'string-concat': "x = '_message' + '_handler'\n",
            'getattr-concat': "x = getattr(client, '_message' + '_handler')\n",
            'direct-attr': "client._message_handler\n",
            'direct-on-tick': "client.on_tick\n",
            'bare-const': "x = '_handle_message'\n",
        }
        for name, sample in samples.items():
            with self.subTest(name=name):
                violations = find_private_api_violations(sample)
                self.assertTrue(violations, f'gate missed seeded violation: {name}')

    def test_source_has_no_311_literal(self):
        source = _source_path().read_text(encoding='utf-8')
        self.assertNotIn('.'.join(['3', '11', '0']), source)


class PublicFrameDeliveryTests(SimpleTestCase):
    """Frame data qua đường public (set_message_handler) tới handler — không mạng."""

    def test_set_message_handler_receives_data_frame(self):
        try:
            from vnbroker.connector.dnse.core.config import DNSEConfig
            from vnbroker.connector.dnse.websocket import DNSEWebSocketClient
        except Exception as exc:
            self.skipTest(f'vnbroker not installed: {exc}')
        import asyncio

        captured = []
        client = DNSEWebSocketClient(DNSEConfig(api_key='k', api_secret='s'))
        client.set_message_handler(lambda channel, data: captured.append((channel, data)))
        frame = {'T': 'trade', 'symbol': 'VNM', 'price': 85000, 'qtty': 100}
        # test-only transport injection (3.12.0 không có public injection); AC2 chỉ cấm private trong src/
        asyncio.run(client._handle_message(frame))
        self.assertEqual(len(captured), 1)
        self.assertEqual(captured[0][0], 'trade')
        self.assertEqual(captured[0][1]['symbol'], 'VNM')
