"""S7 depth chart source - doc hash depth DNSE WS ``top_price`` do S3 ghi.

DEPTH-CHART-0122. Writer: ``market_data.dnse_ws_stream`` ghi hash
``vninvest:depth:{SYMBOL}`` (TTL 300s) voi metadata writer + flatten
``top_price`` (value la Python ``str()``, khong phai JSON). Module nay chi DOC,
map ve payload depth-chart cu (7 khoa response, level ``{price, volume, size}``).

Fail-closed: thieu key / stale / khong nhan dang duoc / Redis loi deu tra
``data_quality='unavailable'`` voi note ly do, KHONG sinh so gia, KHONG fallback
REST ``price_depth``. Flag ``DEPTH_CHART_WS_ENABLED`` (default off) quyet dinh o
view; module nay khong tu doc flag.

Mapping hash -> level gom trong ``_map_level`` (extension point duy nhat, D4/D10).
"""
import ast
import json
import logging
import math
import threading
from datetime import datetime, timezone as dt_timezone

from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

DEPTH_KEY_PREFIX = 'vninvest:depth:'

# Side key (case-insensitive) -> response field. DNSE dung bid/offer; cac alias
# khac giu lai tu contract cu (vnbroker REST market_service.py:204-206).
_SIDE_KEYS = {
    'bid': 'bids', 'bids': 'bids', 'buy': 'bids', 'buys': 'bids',
    'ask': 'asks', 'asks': 'asks', 'offer': 'asks', 'offers': 'asks',
    'sell': 'asks', 'sells': 'asks',
}
# Thu tu uu tien: key dau tien CO MAT duoc validate; hong thi bo cap, khong thu key sau.
_PRICE_KEYS = ('price', 'matchPrice', 'p')
_QTY_KEYS = ('qtty', 'quantity', 'q', 'volume', 'matchQtty')

_redis_client = None
_redis_lock = threading.Lock()


def _redis_url():
    return str(getattr(settings, 'REDIS_URL', '') or 'redis://localhost:6379/1')


def _get_redis_client():
    global _redis_client
    if _redis_client is not None:
        return _redis_client
    with _redis_lock:
        if _redis_client is not None:
            return _redis_client
        import redis  # lazy - chi can khi flag bat

        _redis_client = redis.Redis.from_url(
            _redis_url(),
            socket_connect_timeout=1,
            socket_timeout=1,
            decode_responses=True,
        )
        return _redis_client


def reset_redis_client():
    """Bo cache client (test can doi REDIS_URL / fake client)."""
    global _redis_client
    with _redis_lock:
        _redis_client = None


def _unavailable(note):
    return {
        'bids': [],
        'asks': [],
        'spread': None,
        'timestamp': timezone.now().isoformat(),
        'data_quality': 'unavailable',
        'note': note,
    }


def _decode(value):
    """json.loads -> ast.literal_eval (Python repr cua S3) -> raw string."""
    if isinstance(value, (list, dict)):
        return value
    if not isinstance(value, str):
        return value
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        pass
    try:
        return ast.literal_eval(value)
    except (TypeError, ValueError, SyntaxError, MemoryError, RecursionError):
        return value


def _number(value):
    """float huu han > 0, bool/None/chuoi hong -> None (khong doi thanh 0)."""
    if isinstance(value, bool):
        return None
    try:
        num = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(num) or num <= 0:
        return None
    return num


def _map_level(level):
    """1 dict level -> {'price', 'volume', 'size'} hoac None neu cap hong.

    Extension point DUY NHAT cho ten key (D4/D10): chi sua _PRICE_KEYS / _QTY_KEYS
    khi AC9 phat hien key live khac.
    """
    if not isinstance(level, dict):
        return None
    price_key = next((k for k in _PRICE_KEYS if k in level), None)
    qty_key = next((k for k in _QTY_KEYS if k in level), None)
    if price_key is None or qty_key is None:
        return None
    price = _number(level.get(price_key))
    qty = _number(level.get(qty_key))
    if price is None or qty is None:
        return None
    volume = int(qty) if qty.is_integer() else qty
    return {'price': price, 'volume': volume, 'size': volume}


def _parse_side(raw):
    """(levels, dropped) hoac None neu side khong nhan dang duoc."""
    data = _decode(raw)
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        return None
    levels = []
    dropped = 0
    for item in data:
        level = _map_level(item)
        if level is None:
            dropped += 1
        else:
            levels.append(level)
    return levels, dropped


def _parse_timestamp(value):
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_timezone.utc)
    return parsed


def get_depth_snapshot(symbol, *, now=None):
    """Doc hash S3 cua ``symbol`` -> 6 khoa payload depth (khong gom symbol).

    ``now`` chi de test age; production luon dung dong ho API.
    """
    symbol = str(symbol).strip().upper()
    now = now or timezone.now()
    if now.tzinfo is None:
        now = now.replace(tzinfo=dt_timezone.utc)
    try:
        raw = _get_redis_client().hgetall(f'{DEPTH_KEY_PREFIX}{symbol}')
    except Exception as exc:  # Redis down / timeout / decode loi -> unavailable, khong 500
        logger.warning('depth chart redis unavailable for %s: %s', symbol, type(exc).__name__)
        return _unavailable('orderbook_redis_unavailable')
    if not raw:
        return _unavailable('orderbook_not_available')

    updated_at = raw.get('updated_at')
    updated = _parse_timestamp(updated_at)
    if updated is None:
        return _unavailable('orderbook_invalid_payload')

    stale_seconds = int(getattr(settings, 'DEPTH_CHART_STALE_SECONDS', 60))
    age = (now - updated).total_seconds()
    if age > stale_seconds or -age > stale_seconds:
        # Qua cu hoac timestamp tuong lai xa (clock skew) -> khong tin duoc do tuoi.
        return _unavailable('orderbook_stale')

    sides = {}
    for key, value in raw.items():
        field = _SIDE_KEYS.get(str(key).strip().lower())
        if field and field not in sides:
            sides[field] = value  # 1 key/side tren du lieu that; key dau tien thang
    if not sides:
        return _unavailable('orderbook_invalid_payload')

    parsed = {field: _parse_side(value) for field, value in sides.items()}
    bids = sorted((parsed.get('bids') or ([], 0))[0], key=lambda lv: lv['price'], reverse=True)
    asks = sorted((parsed.get('asks') or ([], 0))[0], key=lambda lv: lv['price'])
    dropped = sum((p or ([], 0))[1] for p in parsed.values())
    total = len(bids) + len(asks)
    if total == 0:
        both_valid = all(p is not None for p in parsed.values()) and len(parsed) == 2
        if both_valid and dropped == 0:
            return _unavailable('orderbook_not_available')  # empty-book
        return _unavailable('orderbook_invalid_payload')

    partial = dropped > 0 or not bids or not asks
    spread = None
    if bids and asks:
        diff = round(asks[0]['price'] - bids[0]['price'], 4)
        if diff >= 0:
            spread = diff
    return {
        'bids': bids,
        'asks': asks,
        'spread': spread,
        'timestamp': str(updated_at),
        'data_quality': 'partial' if partial else 'realtime',
        'note': 'dnse_ws_top_price_partial' if partial else 'dnse_ws_top_price',
    }
