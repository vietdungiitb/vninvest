"""Helper giá hiệu dụng — `adj_close` là giá hệ thống (SSOT).

`raw_close` là raw tham chiếu (CafeF), nullable. `effective_close`/`effective_ohlc`
trả `None` khi thiếu CẢ `adj_close` lẫn `raw_close` — consumer phải bỏ dòng, không ép 0,
không kế thừa giá cũ, không fallback im lặng sang cột `close` (đã xoá ở Slice D).

- `unmapped_cafef` khi flag bật ⇒ **None** (R1: loại khỏi cửa sổ adjusted,
  KHÔNG thay raw close vào — tránh nhảy basis 42750 vs 17940).
- `adj_close` có giá trị ⇒ dùng ngay; không cần so literal nguồn (sau Anchor A
  nguồn có thể là `vnbroker_fallback`).
- `adj_close` NULL ⇒ `raw_close` (nếu có); cả hai NULL ⇒ `None` (bỏ dòng).
- Base hệ số sự kiện = `adj_close` (đã adjusted tới `base_as_of`, D-01) —
  KHÔNG dùng raw/close làm base (tránh double-adjust).
"""
import os
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import Optional

PILOT_FLAG = 'PRICE_ADJUSTED_DISPLAY'

# Fields cần thiết để `effective_close`/`effective_ohlc` đọc dict `.values()`.
# Slice D: `close` đã bị xoá khỏi model — không còn trong field list nào.
DAILY_PRICE_VALUE_FIELDS = (
    'symbol', 'date', 'open', 'high', 'low', 'raw_close', 'volume',
    'adj_close', 'adj_factor', 'price_source',
)

# Tập tối thiểu cho audit integrity (giữ nguyên shape dict đầu ra).
PRICE_AUDIT_VALUE_FIELDS = (
    'symbol', 'date', 'price_source', 'raw_close', 'adj_close',
    'adj_factor', 'adj_basis',
)


def pilot_adjusted_enabled() -> bool:
    return os.getenv(PILOT_FLAG, 'false').strip().lower() in ('1', 'true', 'yes')


def _field(row, key, default=None):
    """Đọc field từ model instance HOẶC dict `.values()`/`.values_list()` row."""
    if isinstance(row, Mapping):
        return row.get(key, default)
    return getattr(row, key, default)


def _dec(value):
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None


def rebase_base_close(row) -> Optional[Decimal]:
    """Base cho việc ÁP LẠI hệ số = `adj_close` (đã adjusted tới `base_as_of`).

    Slice D: cột `close` đã xoá; `raw_close` là tham chiếu đối chiếu CafeF,
    KHÔNG dùng làm base hệ số (tránh double-adjust / nhảy basis 42750 vs 17940).
    Consumer rebase không tự fallback — mọi fallback nằm ở helper này.
    """
    return _dec(_field(row, 'adj_close'))


def effective_close(row, *, enabled=None) -> Optional[Decimal]:
    """Trả close hiệu dụng (Decimal) cho một DailyPrice.

    Ưu tiên `adj_close` (giá hệ thống); `raw_close` khi thiếu adj;
    trả `None` khi cả hai NULL — consumer bỏ dòng (Option 2, Entry 706).
    `close` KHÔNG được dùng làm fallback giá (đã xoá).
    """
    if enabled is None:
        enabled = pilot_adjusted_enabled()
    source = _field(row, 'price_source')
    if enabled and source == 'unmapped_cafef':
        return None
    adj_close = _dec(_field(row, 'adj_close'))
    if adj_close is not None:
        return adj_close
    return _dec(_field(row, 'raw_close'))


def effective_ohlc(row, *, enabled=None):
    """Trả (open, high, low, close) hiệu dụng.

    adjusted: close = `adj_close`, O/H/L = raw × adj_factor. Factor lấy từ
    `adj_factor`, hoặc suy từ `adj_close/raw_close` (fallback `adj_close` khi
    thiếu raw ⇒ factor=1). Thiếu CẢ `adj_close` lẫn `raw_close` ⇒ `None` (bỏ dòng).
    """
    if enabled is None:
        enabled = pilot_adjusted_enabled()
    source = _field(row, 'price_source')
    if enabled and source == 'unmapped_cafef':
        return None
    o, h, l = (_dec(_field(row, key)) for key in ('open', 'high', 'low'))
    factor = _dec(_field(row, 'adj_factor'))
    adj_close = _dec(_field(row, 'adj_close'))
    raw_close = _dec(_field(row, 'raw_close'))

    if adj_close is None and raw_close is None:
        return None
    if adj_close is not None:
        if factor is None:
            base = raw_close if raw_close is not None else adj_close
            if base not in (None, 0):
                factor = adj_close / base
        if factor is not None:
            return (
                o * factor if o is not None else None,
                h * factor if h is not None else None,
                l * factor if l is not None else None,
                adj_close,
            )
        # Thiếu factor và thiếu base để suy ⇒ giữ O/H/L, close vẫn adjusted.
        return (o, h, l, adj_close)

    # Chỉ có raw_close (không có adj_close) ⇒ trả nguyên candle raw.
    return (o, h, l, raw_close)


def _to_float(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError, ArithmeticError):
        return None


def normalize_thousand_vnd_price(price, ref_close):
    """Chuẩn hoá tick/bar lệch thang nghìn đồng sang VND đầy đủ (AUD-01/PRICE-SCALE-FIX-1227).

    Guard y hệt AUD-01: `ref >= 5000`, `0 < price < 1000`, `ref/price >= 100`.
    Ref None / giá đã đúng / không parse được ⇒ giữ nguyên giá, trả `(price, False)`.
    Giữ kiểu đầu vào (Decimal → Decimal, số → float, str → str).
    """
    ref = _to_float(ref_close)
    if ref is None or ref < 5000:
        return price, False
    p = _to_float(price)
    if p is None or not (0 < p < 1000) or (ref / p) < 100:
        return price, False
    if isinstance(price, Decimal):
        return price * Decimal('1000'), True
    scaled = float(p * 1000)
    if isinstance(price, str):
        return str(scaled), True
    return scaled, True


def normalize_price_str(price_str, ref_close):
    """Mỏng cho bridge stream: giữ None/rỗng nguyên, còn lại normalize rồi trả str."""
    if price_str is None or price_str == '':
        return price_str
    return normalize_thousand_vnd_price(price_str, ref_close)[0]


def resolve_ref_close_for_symbol_date(symbol, trade_date):
    """Giá tham chiếu `effective_close` mới nhất của DailyPrice có `date <= trade_date`."""
    try:
        from market_data.models import DailyPrice

        dp = (
            DailyPrice.objects.filter(symbol=str(symbol).strip().upper(), date__lte=trade_date)
            .order_by('-date')
            .first()
        )
        if dp is None:
            return None
        ec = effective_close(dp)
        return float(ec) if ec is not None else None
    except Exception:
        return None
