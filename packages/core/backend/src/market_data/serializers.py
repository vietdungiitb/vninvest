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
    # Slice D: cột `close` đã xoá, nhưng GIỮ key payload `close` cho mọi client
    # (kể cả FE cũ) — giá trị là `adj_close` (giá hệ thống, SSOT).
    close = serializers.SerializerMethodField()

    class Meta:
        model = DailyPrice
        fields = [
            'symbol', 'date', 'open', 'high', 'low', 'close', 'raw_close',
            'volume', 'value', 'change_pct', 'source', 'is_adjusted',
            'adj_close', 'adj_factor', 'price_source',
        ]
        read_only_fields = fields

    def get_close(self, obj):
        return obj.adj_close
