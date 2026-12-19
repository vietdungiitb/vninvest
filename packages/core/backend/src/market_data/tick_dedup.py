"""SSOT dedup_key cho IntradayTick — S3 / REQ-BE-M03 + G-2.

Provider DNSE/vnbroker KHONG co trade id (probe staging 2026-11-28: `HITS` chi
co `provider`/`side` trong DNSEQuote), nhung tape co do phan giai GIAY va co the
co 2-5 lenh lA' l��� kh��>p cA1ng giA� trong cA1ng 1 giA�y. Hash ph��3ng se A�m th��m drop
cac lenh that ��' h���t volume, v��� I-2. Vi vay khoa gom `seq_in_key`: chi so lan xuat
hien cua tuple `(symbol,timestamp,price,volume,side,match_type,source)` trong
mot lan fetch day du/phiA�n (theo thu tu timestamp, on dinh khi retry).
"""
from __future__ import annotations

import hashlib
from collections import defaultdict
from datetime import datetime, timezone as dt_timezone
from decimal import Decimal
from typing import Any, Iterable


def _norm_datetime(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=dt_timezone.utc)
        return value.astimezone(dt_timezone.utc).isoformat()
    return str(value)


def _norm_price(value: Any) -> str:
    """Chuan hoa gia de key on dinh giua float (provider) va Decimal (DB)."""
    return format(Decimal(str(value or 0)).normalize(), 'f')


def build_dedup_key(
    *,
    symbol: str,
    timestamp: Any,
    price: Any,
    volume: Any,
    side: str,
    match_type: str,
    source: str,
    seq_in_key: int = 0,
) -> str:
    """Hash 64 ky tu, on dinh theo thu tu cac truong va so lan xuat hien."""
    parts = [
        str(symbol).strip().upper(),
        _norm_datetime(timestamp),
        _norm_price(price),
        str(int(volume or 0)),
        str(side).strip().upper(),
        str(match_type or ''),
        str(source or ''),
        str(int(seq_in_key)),
    ]
    return hashlib.sha256('|'.join(parts).encode('utf-8')).hexdigest()


def build_ws_dedup_key(*, symbol: str, stream_entry_id: str) -> str:
    """WS dedup key (B4): ổn định qua replay, phân biệt symbol (entry ID chỉ unique trong 1 stream)."""
    return f"ws:{str(symbol).strip().upper()}:{stream_entry_id}"


def build_rest_dedup_key(
    *,
    symbol: str,
    timestamp: Any,
    price: Any,
    volume: Any,
    side: str,
    match_type: str,
    source: str,
    seq_in_key: int = 0,
) -> str:
    """REST/catch-up dedup key có prefix `rest:` (B4) nhưng vẫn deterministic theo tuple."""
    digest = build_dedup_key(
        symbol=symbol,
        timestamp=timestamp,
        price=price,
        volume=volume,
        side=side,
        match_type=match_type,
        source=source,
        seq_in_key=seq_in_key,
    )
    return f"rest:{digest[:59]}"


def assign_dedup_keys(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """GA�n `dedup_key` cho m��-i row, �`A�nh s��` `seq_in_key` theo tuple trA1ng hoA�n toA�n.

    Rows phai duoc sap xep on dinh (timestamp, roi thu tu nhan tu provider) truoc
    khi goi. Khong mutate input; tra ve list dict moi.
    """
    materialized = [dict(row) for row in rows]
    # O3 (re-audit S3): sort on dinh theo timestamp (Python sort on dinh giu
    # thu tu provider khi cung timestamp), tranh seq_in_key doi khi provider
    # tra lai cac page theo thu tu khac nhau giua 2 lan retry.
    materialized.sort(key=lambda row: _norm_datetime(row.get('timestamp')))
    seen: dict[tuple, int] = defaultdict(int)
    for row in materialized:
        base = (
            str(row.get('symbol') or '').strip().upper(),
            _norm_datetime(row.get('timestamp')),
            str(Decimal(str(row.get('price') or 0))),
            str(int(row.get('volume') or 0)),
            str(row.get('side') or '').strip().upper(),
            str(row.get('match_type') or ''),
            str(row.get('source') or ''),
        )
        seq = seen[base]
        seen[base] += 1
        row['dedup_key'] = build_dedup_key(
            symbol=base[0],
            timestamp=base[1],
            price=base[2],
            volume=base[3],
            side=base[4],
            match_type=base[5],
            source=base[6],
            seq_in_key=seq,
        )
    return materialized

def assign_rest_dedup_keys(rows: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """Như assign_dedup_keys nhưng prefix `rest:` (B4) cho catch-up REST qua bridge WS."""
    materialized = [dict(row) for row in rows]
    materialized.sort(key=lambda row: _norm_datetime(row.get('timestamp')))
    seen: dict[tuple, int] = defaultdict(int)
    for row in materialized:
        base = (
            str(row.get('symbol') or '').strip().upper(),
            _norm_datetime(row.get('timestamp')),
            str(Decimal(str(row.get('price') or 0))),
            str(int(row.get('volume') or 0)),
            str(row.get('side') or '').strip().upper(),
            str(row.get('match_type') or ''),
            str(row.get('source') or ''),
        )
        seq = seen[base]
        seen[base] += 1
        row['dedup_key'] = build_rest_dedup_key(
            symbol=base[0],
            timestamp=base[1],
            price=base[2],
            volume=base[3],
            side=base[4],
            match_type=base[5],
            source=base[6],
            seq_in_key=seq,
        )
    return materialized
