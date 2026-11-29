"""Helper giá hiệu dụng — `adj_close` là giá hệ thống (SSOT).

`DailyPrice.close` chỉ tồn tại để rollback và **chỉ** được đọc tại file này,
như điểm fallback khi `adj_close` NULL. Mọi consumer khác phải đi qua
`effective_close()` / `effective_ohlc()` (hoặc đọc thẳng `adj_close`).

- `unmapped_cafef` khi flag bật ⇒ **None** (R1: loại khỏi cửa sổ adjusted,
  KHÔNG thay raw close vào — tránh nhảy basis 42750 vs 17940).
- `adj_close` có giá trị ⇒ dùng ngay; không cần so literal nguồn (sau Anchor A
  nguồn có thể là `vnbroker_fallback`).
- `adj_close` NULL ⇒ fallback `close` (tương thích duy nhất).
- Cả hai NULL ⇒ `None` (consumer phải bỏ dòng, KHÔNG ép 0).
"""
import os
from collections.abc import Mapping
from decimal import Decimal, InvalidOperation
from typing import Optional

PILOT_FLAG = 'PRICE_ADJUSTED_DISPLAY'

# Fields cần thiết để `effective_close`/`effective_ohlc` đọc dict `.values()`.
# `close` chỉ nằm ở đây — consumer không bao giờ khai nó trong query của mình.
DAILY_PRICE_VALUE_FIELDS = (
    'symbol', 'date', 'open', 'high', 'low', 'close', 'volume',
    'adj_close', 'adj_factor', 'price_source',
)

# Tập tối thiểu cho audit integrity (giữ nguyên shape dict đầu ra).
PRICE_AUDIT_VALUE_FIELDS = (
    'symbol', 'date', 'price_source', 'close', 'adj_close', 'adj_factor',
    'adj_basis',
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
    """Base cho việc ÁP LẠI hệ số: ưu tiên `close` thô để giữ idempotent.

    Chỉ fallback sang `adj_close` khi `close` NULL (sau Phase B). Consumer
    rebase không tự đọc `close`; mọi fallback nằm ở helper này.
    """
    raw = _dec(_field(row, 'close'))
    return raw if raw is not None else _dec(_field(row, 'adj_close'))


def effective_close(row, *, enabled=None) -> Optional[Decimal]:
    """Trả close hiệu dụng (Decimal) cho một DailyPrice.

    Ưu tiên `adj_close` (giá hệ thống); fallback `close` **duy nhất** khi
    `adj_close` NULL; trả `None` khi cả hai NULL — consumer phải bỏ dòng.
    """
    if enabled is None:
        enabled = pilot_adjusted_enabled()
    source = _field(row, 'price_source')
    if enabled and source == 'unmapped_cafef':
        return None
    adj_close = _dec(_field(row, 'adj_close'))
    if adj_close is not None:
        return adj_close
    return _dec(_field(row, 'close'))


def effective_ohlc(row, *, enabled=None):
    """Trả (open, high, low, close) hiệu dụng.

    adjusted: close = `adj_close`, O/H/L = raw × adj_factor
    (theo SSOT `adj_factor = adj_close/close`, plan §1.3). Khi `adj_close`
    NULL mà `close` có ⇒ fallback raw. Khi **cả hai** NULL ⇒ `None`.
    """
    if enabled is None:
        enabled = pilot_adjusted_enabled()
    source = _field(row, 'price_source')
    if enabled and source == 'unmapped_cafef':
        return None
    o, h, l, c = (_dec(_field(row, key)) for key in ('open', 'high', 'low', 'close'))
    factor = _dec(_field(row, 'adj_factor'))
    adj_close = _dec(_field(row, 'adj_close'))

    if adj_close is not None:
        if factor is None and c not in (None, 0):
            factor = adj_close / c
        if factor is not None:
            return (
                o * factor if o is not None else None,
                h * factor if h is not None else None,
                l * factor if l is not None else None,
                adj_close,
            )
        # Thiếu factor và thiếu close để suy ⇒ giữ O/H/L thô, close vẫn adjusted.
        return (o, h, l, adj_close)

    if c is None:
        return None
    return (o, h, l, c)
