"""
Market Data domain serializers.
"""
from rest_framework import serializers

from .models import DailyPrice, StockProfile


class StockProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockProfile
        fields = [
            'symbol', 'company_name', 'exchange', 'industry',
            'status', 'outstanding_shares', 'updated_at',
        ]
        read_only_fields = fields


class DailyPriceSerializer(serializers.ModelSerializer):
    # Payload chỉ trả `adj_close` (giá hệ thống, SSOT) — không còn key `close`.
    class Meta:
        model = DailyPrice
        fields = [
            'symbol', 'date', 'open', 'high', 'low', 'raw_close',
            'volume', 'value', 'change_pct', 'source', 'is_adjusted',
            'adj_close', 'adj_factor', 'price_source',
        ]
        read_only_fields = fields
