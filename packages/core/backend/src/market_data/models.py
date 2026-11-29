"""
Market Data domain models for packages/core.

DailyPrice: canonical OHLCV daily candle, replaces legacy portfolio data.
StockProfile: fundamental stock metadata.
VnbrokerRuntimeConfig: runtime configuration for vnbroker adapter.

ISOLATION RULE: No imports from backend.portfolio or backend.* allowed.
"""
from django.conf import settings
from django.db import models
from django.utils import timezone


class StockProfile(models.Model):
    """
    Static/slowly-changing stock metadata.
    """

    class ExchangeChoices(models.TextChoices):
        HOSE = 'HOSE', 'HOSE'
        HNX = 'HNX', 'HNX'
        UPCOM = 'UPCOM', 'UPCOM'
        UNLISTED = 'UNLISTED', 'Unlisted'

    class StatusChoices(models.TextChoices):
        ACTIVE = 'active', 'Đang niêm yết'
        SUSPENDED = 'suspended', 'Tạm dừng'
        DELISTED = 'delisted', 'Huỷ niêm yết'

    symbol = models.CharField(max_length=32, unique=True, db_index=True, verbose_name='Mã cổ phiếu')
    company_name = models.CharField(max_length=255, blank=True, default='', verbose_name='Tên công ty')
    exchange = models.CharField(
        max_length=16,
        choices=ExchangeChoices.choices,
        default=ExchangeChoices.HOSE,
        db_index=True,
        verbose_name='Sàn',
    )
    industry = models.CharField(max_length=128, blank=True, default='', verbose_name='Ngành')
    status = models.CharField(
        max_length=16,
        choices=StatusChoices.choices,
        default=StatusChoices.ACTIVE,
        db_index=True,
    )
    outstanding_shares = models.BigIntegerField(null=True, blank=True, verbose_name='Số CP lưu hành')
    metadata = models.JSONField(default=dict, blank=True)
    # Migration tracking
    legacy_symbol = models.CharField(max_length=32, blank=True, default='', db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Hồ sơ cổ phiếu'
        verbose_name_plural = 'Hồ sơ cổ phiếu'
        ordering = ['symbol']

    def __str__(self) -> str:
        return f'{self.symbol} ({self.exchange})'


class DailyPrice(models.Model):
    """
    OHLCV daily price candle. One row per symbol per date.
    Source: vnbroker adapter. Replaces legacy TickerSessionClose as the long-term canonical.
    """

    symbol = models.CharField(max_length=32, db_index=True, verbose_name='Mã cổ phiếu')
    date = models.DateField(db_index=True, verbose_name='Ngày giao dịch')
    open = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='Giá mở cửa')
    high = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='Giá cao nhất')
    low = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='Giá thấp nhất')
    # Slice A (Entry 706): raw tham chiếu từ CafeF, nullable — KHÔNG dùng để hiển thị.
    # Slice D (2026-11-29): cột `close` đã bị xoá — SSOT là `adj_close`.
    raw_close = models.DecimalField(
        max_digits=18, decimal_places=2, null=True, blank=True,
        verbose_name='Giá đóng cửa thô (đối chiếu CafeF)',
    )
    volume = models.BigIntegerField(verbose_name='Khối lượng khớp lệnh')
    value = models.BigIntegerField(null=True, blank=True, verbose_name='Giá trị khớp lệnh (VNĐ)')
    change_pct = models.DecimalField(max_digits=8, decimal_places=4, null=True, blank=True, verbose_name='% thay đổi')
    # Source / quality
    source = models.CharField(max_length=32, default='vnbroker', verbose_name='Nguồn dữ liệu')
    is_adjusted = models.BooleanField(default=False, verbose_name='Đã điều chỉnh')
    adj_close = models.DecimalField(
        max_digits=18, decimal_places=2, null=True, blank=True,
        verbose_name='Giá đóng cửa đã điều chỉnh',
    )
    # M2 — SSOT hệ số điều chỉnh: O/H/L adjusted = O/H/L × adj_factor.
    adj_factor = models.DecimalField(
        max_digits=20, decimal_places=10, null=True, blank=True,
        verbose_name='Hệ số điều chỉnh (adj_close/close)',
    )
    # S2 — vintage của chuỗi adjusted (truy vết sau mỗi rebase).
    adj_as_of = models.DateTimeField(null=True, blank=True, verbose_name='Thời điểm vintage adjusted')
    adj_version = models.PositiveIntegerField(default=0, verbose_name='Phiên bản điều chỉnh')
    # SSOT Phase 3 (D-01): vintage của OHLC cơ sở và basis hiển thị.
    base_as_of = models.DateField(null=True, blank=True, db_index=True,
                                  verbose_name='OHLC cơ sở đã phản ánh sự kiện tới ngày này')
    adj_basis = models.CharField(max_length=32, blank=True, default='',
                                 verbose_name='Basis điều chỉnh (self_computed/anchor_provider/...)')
    # Nguồn đã chuẩn hóa (cafef) để guard ingest không ghi đè (tasks.py:792-798).
    price_source = models.CharField(
        max_length=32, default='vnbroker_legacy',
        verbose_name='Nguồn giá đã chuẩn hóa',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Giá ngày'
        verbose_name_plural = 'Giá ngày'
        unique_together = [('symbol', 'date')]
        ordering = ['-date', 'symbol']
        indexes = [
            models.Index(fields=['symbol', 'date']),
        ]

    @property
    def close(self):
        """Tương thích fixture/ops cũ — KHÔNG phải field, không query được.

        Slice D xoá cột `close`; property này chỉ để `DailyPrice(close=...)`
        trong test/ops không vỡ. Nó map sang `raw_close` (tham chiếu), không
        bao giờ được dùng làm giá hiển thị hay base hệ số.
        """
        return self.raw_close if self.raw_close is not None else self.adj_close

    @close.setter
    def close(self, value):
        self.raw_close = value

    def __str__(self) -> str:
        return f'{self.symbol} {self.date} close={self.raw_close or self.adj_close}'


class CafefDailyPrice(models.Model):
    """OHLC đối chiếu từ CafeF — nguồn ĐỘC LẬP, KHÔNG ghi đè DailyPrice.

    `close_raw` là giá đóng cửa thật; `close_adjusted` là giá đã điều chỉnh
    theo sự kiện doanh nghiệp (cột "Giá điều chỉnh" của CafeF). Cả hai được
    lưu đồng thời để phục vụ bước đối chiếu; kế hoạch hiện tại chỉ đọc.
    """

    symbol = models.CharField(max_length=32, db_index=True, verbose_name='Mã cổ phiếu')
    date = models.DateField(db_index=True, verbose_name='Ngày giao dịch')
    close_raw = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='Giá đóng cửa thô')
    close_adjusted = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='Giá đóng cửa đã điều chỉnh')
    open_raw = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='Giá mở cửa')
    high_raw = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='Giá cao nhất')
    low_raw = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='Giá thấp nhất')
    volume = models.BigIntegerField(verbose_name='Khối lượng khớp lệnh')
    value = models.BigIntegerField(null=True, blank=True, verbose_name='Giá trị khớp lệnh (VNĐ)')
    change_pct = models.DecimalField(
        max_digits=8, decimal_places=4, null=True, blank=True,
        verbose_name='% thay đổi (từ cột Thay đổi CafeF)',
    )
    source = models.CharField(max_length=32, default='cafef', verbose_name='Nguồn dữ liệu')
    imported_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Giá ngày CafeF (đối chiếu)'
        verbose_name_plural = 'Giá ngày CafeF (đối chiếu)'
        unique_together = [('symbol', 'date')]
        ordering = ['-date', 'symbol']
        indexes = [models.Index(fields=['symbol', 'date'])]

    def __str__(self) -> str:
        return f'Cafef {self.symbol} {self.date} close={self.close_raw}'


class CorporateAction(models.Model):
    """Một sự kiện corporate action gốc từ provider (DIV/ISS), chưa gộp mất dữ liệu."""

    class ActionType(models.TextChoices):
        DIV = 'DIV', 'Cổ tức tiền mặt'
        ISS = 'ISS', 'Phát hành / cổ phiếu thưởng'

    class ParseStatus(models.TextChoices):
        STRUCTURED = 'structured', 'Có cấu trúc từ provider'
        PARSED_FROM_TEXT = 'parsed_from_text', 'Parse từ tiêu đề'
        UNPARSED = 'unparsed', 'Không xác định được số'

    symbol = models.CharField(max_length=32, db_index=True, verbose_name='Mã cổ phiếu')
    action_type = models.CharField(max_length=4, choices=ActionType.choices, verbose_name='Loại sự kiện')
    ex_date = models.DateField(db_index=True, verbose_name='Ngày quyền')
    record_date = models.DateField(null=True, blank=True, verbose_name='Ngày chốt danh sách')
    payment_date = models.DateField(null=True, blank=True, verbose_name='Ngày chi trả')
    cash_amount_per_share = models.DecimalField(
        max_digits=18, decimal_places=2, null=True, blank=True,
        verbose_name='Tiền cổ tức / cổ phiếu (VND)',
    )
    stock_ratio_pct = models.DecimalField(
        max_digits=18, decimal_places=4, null=True, blank=True,
        verbose_name='Tỉ lệ cổ phiếu thưởng (%)',
    )
    rights_ratio_pct = models.DecimalField(
        max_digits=18, decimal_places=4, null=True, blank=True,
        verbose_name='Tỉ lệ quyền mua ưu đãi (%)',
    )
    rights_issue_price = models.DecimalField(
        max_digits=18, decimal_places=2, null=True, blank=True,
        verbose_name='Giá phát hành quyền mua ưu đãi',
    )
    currency = models.CharField(max_length=3, default='VND', verbose_name='Đơn vị')
    source = models.CharField(max_length=8, verbose_name='Nguồn')
    source_event_id = models.CharField(max_length=128, verbose_name='ID sự kiện tại nguồn')
    raw_title = models.TextField(blank=True, default='', verbose_name='Tiêu đề gốc')
    parse_status = models.CharField(
        max_length=20, choices=ParseStatus.choices,
        default=ParseStatus.UNPARSED, verbose_name='Trạng thái parse',
    )
    # Cờ ambiguous từ parser — lưu lại để API/DB phân biệt ESOP vs thiếu dữ liệu (F-NEW-2).
    ambiguous_cash_pct = models.BooleanField(default=False, verbose_name='Cổ tức % trên mệnh giá')
    ambiguous_ratio_pct = models.BooleanField(default=False, verbose_name='Tỉ lệ % không rõ bản chất')
    is_latest = models.BooleanField(default=True, db_index=True, verbose_name='Bản ghi mới nhất')
    fetched_at = models.DateTimeField(default=timezone.now, verbose_name='Thời điểm lấy')

    class Meta:
        verbose_name = 'Sự kiện corporate action'
        verbose_name_plural = 'Sự kiện corporate action'
        constraints = [
            models.UniqueConstraint(
                fields=['source', 'source_event_id'], name='uniq_corp_action_source_event',
            ),
        ]
        indexes = [models.Index(fields=['symbol', 'ex_date'])]
        ordering = ['symbol', 'ex_date']

    def __str__(self) -> str:
        return f'{self.symbol} {self.action_type} {self.ex_date} {self.source_event_id}'


class AdjFactor(models.Model):
    """Hệ số điều chỉnh theo ngày quyền — lưu riêng để recompute được."""

    class Status(models.TextChoices):
        COMPUTED = 'computed', 'Đã tính đủ'
        PARTIAL = 'partial', 'Có event chưa parse được'
        INVALID = 'invalid', 'Hệ số không hợp lệ'

    symbol = models.CharField(max_length=32, db_index=True, verbose_name='Mã cổ phiếu')
    ex_date = models.DateField(db_index=True, verbose_name='Ngày quyền')
    prev_close = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='Giá đóng cửa phiên trước')
    cash_factor = models.DecimalField(max_digits=28, decimal_places=10, verbose_name='Hệ số tiền mặt')
    stock_factor = models.DecimalField(max_digits=28, decimal_places=10, verbose_name='Hệ số cổ phiếu')
    factor_total = models.DecimalField(max_digits=28, decimal_places=10, verbose_name='Hệ số tổng')
    status = models.CharField(max_length=16, choices=Status.choices, verbose_name='Trạng thái')
    computed_at = models.DateTimeField(default=timezone.now, verbose_name='Thời điểm tính')

    class Meta:
        verbose_name = 'Hệ số điều chỉnh'
        verbose_name_plural = 'Hệ số điều chỉnh'
        constraints = [
            models.UniqueConstraint(fields=['symbol', 'ex_date'], name='uniq_adj_factor_symbol_exdate'),
        ]
        ordering = ['symbol', 'ex_date']

    def __str__(self) -> str:
        return f'{self.symbol} {self.ex_date} factor={self.factor_total}'


class VnbrokerRuntimeConfig(models.Model):
    """
    Runtime configuration for the vnbroker data adapter.
    Controls fetch concurrency, retry policy, rate limits, etc.
    """

    class SourceChoices(models.TextChoices):
        VCI = 'VCI', 'VCI (default)'
        KBS = 'KBS', 'KBS'
        TCBS = 'TCBS', 'TCBS'
        SSI = 'SSI', 'SSI'
        MSI = 'MSI', 'MSI'

    name = models.CharField(max_length=64, unique=True, verbose_name='Tên cấu hình')
    is_active = models.BooleanField(default=False, db_index=True, verbose_name='Đang kích hoạt')
    data_source = models.CharField(
        max_length=16,
        choices=SourceChoices.choices,
        default=SourceChoices.VCI,
        verbose_name='Nguồn dữ liệu vnbroker',
    )
    max_workers = models.IntegerField(default=4, verbose_name='Số luồng tối đa')
    request_delay_ms = models.IntegerField(default=200, verbose_name='Độ trễ giữa request (ms)')
    max_retries = models.IntegerField(default=3, verbose_name='Số lần retry tối đa')
    batch_size = models.IntegerField(default=50, verbose_name='Số mã mỗi batch')
    extra = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Cấu hình vnbroker runtime'
        verbose_name_plural = 'Cấu hình vnbroker runtime'
        db_table = 'market_data_vnstockruntimeconfig'

    def __str__(self) -> str:
        active_flag = ' [ACTIVE]' if self.is_active else ''
        return f'{self.name} ({self.data_source}){active_flag}'


class IntradayBar(models.Model):
    """
    Intraday OHLCV bars from vnbroker (1m, 5m, 15m, 1H, 2H, 4H, D, W, M).
    Phase 2: Native storage (replaces bridge).
    """

    symbol = models.CharField(max_length=10, db_index=True, verbose_name='Mã cổ phiếu')
    datetime = models.DateTimeField(db_index=True, verbose_name='Thời gian khôi đầu nến')
    timeframe = models.CharField(max_length=5, default='1H', verbose_name='Khung thời gian')
    open = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='Giá mở')
    high = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='Giá cao')
    low = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='Giá thấp')
    close = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='Giá đóng')
    volume = models.BigIntegerField(default=0, verbose_name='Khối lượng')
    source = models.CharField(max_length=50, default='vnbroker', verbose_name='Nguồn dữ liệu')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'market_data_intraday_bar'
        verbose_name = 'Nến intraday'
        verbose_name_plural = 'Nến intraday'
        indexes = [
            models.Index(fields=['symbol', 'datetime']),
            models.Index(fields=['symbol', 'timeframe', 'datetime']),
        ]
        unique_together = [['symbol', 'datetime', 'timeframe']]
        ordering = ['-datetime']

    def __str__(self) -> str:
        return f'{self.symbol} {self.timeframe} {self.datetime} {self.close}'


class IntradayTick(models.Model):
    """
    Individual tick trades from vnbroker (real-time).
    Phase 2: Native storage + Redis cache (5 min TTL).
    """

    class SideChoices(models.TextChoices):
        BUY = 'BUY', 'Mua'
        SELL = 'SELL', 'Bán'
        UNKNOWN = 'UNKNOWN', 'Không xác định'

    symbol = models.CharField(max_length=10, db_index=True, verbose_name='Mã cổ phiếu')
    timestamp = models.DateTimeField(db_index=True, verbose_name='Thời điểm khớp lệnh')
    price = models.DecimalField(max_digits=18, decimal_places=2, verbose_name='Giá khớp lệnh')
    volume = models.BigIntegerField(verbose_name='Khối lượng khớp lệnh')
    side = models.CharField(
        max_length=10,
        choices=SideChoices.choices,
        verbose_name='Hướng giao dịch',
    )
    match_type = models.CharField(max_length=50, blank=True, default='', verbose_name='Loại khớp lệnh')
    source = models.CharField(max_length=50, default='vnbroker', verbose_name='Nguồn dữ liệu')
    # S3 / REQ-BE-M03: hash on định gồm seq_in_key (G-2) — chống nuốt lệnh trùng giây.
    dedup_key = models.CharField(max_length=64, blank=True, default='', db_index=True, verbose_name='Khóa chống trùng tick')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        db_table = 'market_data_intraday_tick'
        verbose_name = 'Tick lệnh intraday'
        verbose_name_plural = 'Tick lệnh intraday'
        indexes = [
            models.Index(fields=['symbol', 'timestamp']),
            models.Index(fields=['created_at']),
        ]
        constraints = [
            # O1 (re-audit S3): constraint CHI ap dung cho row co key that —
            # fixture/seed cu khong truyen key van co the tao nhieu row (dedup_key='').
            models.UniqueConstraint(
                fields=['dedup_key'],
                name='uniq_intraday_tick_dedup_key',
                condition=models.Q(dedup_key__gt=''),
            ),
        ]
        ordering = ['-timestamp']

    def __str__(self) -> str:
        return f'{self.symbol} {self.timestamp} {self.price} {self.side}'


class GlobalSymbolRegistry(models.Model):
    """
    Persistent SSOT row for a symbol in the shared market-data matrix.
    """

    class PriorityTierChoices(models.TextChoices):
        HOT = 'hot', 'Hot'
        WARM = 'warm', 'Warm'
        COLD = 'cold', 'Cold'
        RECOVERY = 'recovery', 'Recovery'

    symbol = models.CharField(max_length=32, unique=True, db_index=True, verbose_name='Mã cổ phiếu')
    is_active = models.BooleanField(default=True, db_index=True, verbose_name='Đang thuộc active crawl set')
    current_priority_tier = models.CharField(
        max_length=16,
        choices=PriorityTierChoices.choices,
        default=PriorityTierChoices.COLD,
        db_index=True,
        verbose_name='Tier ưu tiên hiện hành',
    )
    priority_score = models.FloatField(default=0.0, verbose_name='Điểm ưu tiên')
    demand_source_count = models.PositiveIntegerField(default=0, verbose_name='Số demand source đang active')
    last_demand_at = models.DateTimeField(null=True, blank=True, db_index=True, verbose_name='Lần demand cuối')
    last_hydrated_at = models.DateTimeField(null=True, blank=True, db_index=True, verbose_name='Lần hydrate cuối')
    latest_trade_date = models.DateField(null=True, blank=True, db_index=True, verbose_name='Phiên dữ liệu đầy đủ gần nhất')
    freshness_state_summary = models.CharField(max_length=16, default='unknown', db_index=True, verbose_name='Tóm tắt freshness')
    coverage_state_summary = models.CharField(max_length=16, default='unknown', db_index=True, verbose_name='Tóm tắt coverage')
    decay_after_at = models.DateTimeField(null=True, blank=True, db_index=True, verbose_name='Thời điểm hết decay window')
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Global symbol registry'
        verbose_name_plural = 'Global symbol registry'
        ordering = ['symbol']
        indexes = [
            models.Index(fields=['is_active', 'current_priority_tier'], name='mktdata_gsr_active_tier_idx'),
            models.Index(fields=['freshness_state_summary', 'coverage_state_summary'], name='mktdata_gsr_fresh_cov_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.symbol} [{self.current_priority_tier}]'


class GlobalSymbolDemandSource(models.Model):
    """
    Active/inactive demand edges that pull a symbol into the global matrix.
    """

    class SourceTypeChoices(models.TextChoices):
        SYSTEM_DEFAULT = 'system_default', 'System default'
        ADMIN_GROUP = 'admin_group', 'Admin group'
        HOLDING = 'holding', 'Holding'
        WATCHLIST = 'watchlist', 'Watchlist'
        TRACKED_SYMBOL = 'tracked_symbol', 'Tracked symbol'
        ALERT = 'alert', 'Alert'

    registry = models.ForeignKey(
        GlobalSymbolRegistry,
        on_delete=models.CASCADE,
        related_name='demand_sources',
        verbose_name='Registry',
    )
    source_type = models.CharField(
        max_length=32,
        choices=SourceTypeChoices.choices,
        db_index=True,
        verbose_name='Loại demand source',
    )
    source_ref = models.CharField(max_length=128, db_index=True, verbose_name='Định danh source')
    tenant = models.ForeignKey(
        'identity_access.CoreTenant',
        on_delete=models.SET_NULL,
        related_name='global_symbol_demand_sources',
        null=True,
        blank=True,
        verbose_name='Tenant',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name='global_symbol_demand_sources',
        null=True,
        blank=True,
        verbose_name='Người dùng',
    )
    is_active = models.BooleanField(default=True, db_index=True, verbose_name='Đang active')
    activated_at = models.DateTimeField(default=timezone.now, verbose_name='Thời điểm activate')
    deactivated_at = models.DateTimeField(null=True, blank=True, verbose_name='Thời điểm deactivate')
    weight = models.FloatField(default=1.0, verbose_name='Trọng số demand')
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Global symbol demand source'
        verbose_name_plural = 'Global symbol demand sources'
        ordering = ['registry__symbol', 'source_type', 'source_ref']
        constraints = [
            models.UniqueConstraint(
                fields=['registry', 'source_type', 'source_ref'],
                name='mktdata_gsd_unique_source',
            ),
        ]
        indexes = [
            models.Index(fields=['source_type', 'is_active'], name='mktdata_gsd_source_active_idx'),
            models.Index(fields=['tenant', 'source_type', 'is_active'], name='mktdata_gsd_tenant_source_idx'),
            models.Index(fields=['user', 'source_type', 'is_active'], name='mktdata_gsd_user_source_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.registry.symbol}:{self.source_type}:{self.source_ref}'


class GlobalSymbolCoverage(models.Model):
    """
    Coverage/freshness inventory for a symbol per dataset.
    """

    class DatasetChoices(models.TextChoices):
        DAILY_PRICES = 'daily_prices', 'Daily prices'
        PRICE_BOARD_SNAPSHOT = 'price_board_snapshot', 'Price board snapshot'
        INTRADAY_BARS = 'intraday_bars', 'Intraday bars'
        INTRADAY_TICKS = 'intraday_ticks', 'Intraday ticks'
        SESSION_FACTS = 'session_facts', 'Session facts'

    class FreshnessChoices(models.TextChoices):
        FRESH = 'fresh', 'Fresh'
        WARM = 'warm', 'Warm'
        STALE = 'stale', 'Stale'
        MISSING = 'missing', 'Missing'
        ERROR = 'error', 'Error'
        UNKNOWN = 'unknown', 'Unknown'

    registry = models.ForeignKey(
        GlobalSymbolRegistry,
        on_delete=models.CASCADE,
        related_name='coverage_rows',
        verbose_name='Registry',
    )
    dataset = models.CharField(max_length=32, choices=DatasetChoices.choices, db_index=True, verbose_name='Dataset')
    latest_available_at = models.DateTimeField(null=True, blank=True, verbose_name='Mốc dữ liệu mới nhất')
    oldest_available_at = models.DateTimeField(null=True, blank=True, verbose_name='Mốc dữ liệu cũ nhất')
    latest_complete_trade_date = models.DateField(null=True, blank=True, verbose_name='Phiên hoàn chỉnh mới nhất')
    freshness_state = models.CharField(
        max_length=16,
        choices=FreshnessChoices.choices,
        default=FreshnessChoices.UNKNOWN,
        db_index=True,
        verbose_name='Trạng thái freshness',
    )
    missing_ranges = models.JSONField(default=list, blank=True)
    last_verified_at = models.DateTimeField(null=True, blank=True, verbose_name='Lần verify cuối')
    next_recommended_action = models.CharField(max_length=64, blank=True, default='', verbose_name='Hành động kế tiếp')
    detail = models.JSONField(default=dict, blank=True)

    # B04 — Coverage Gap Inventory
    gap_score = models.FloatField(
        default=0.0,
        db_index=True,
        verbose_name='Điểm ưu tiên gap',
        help_text='Điểm tổng hợp 0–100; càng cao càng cần backfill gấp.',
    )
    priority_reason = models.CharField(
        max_length=200,
        blank=True,
        default='',
        verbose_name='Lý do ưu tiên',
        help_text='Mô tả ngắn: tier, demand_source, staleness reason.',
    )
    demand_source = models.CharField(
        max_length=40,
        blank=True,
        default='',
        db_index=True,
        verbose_name='Nguồn demand',
        help_text='watchlist / portfolio / screener / advisory / universe',
    )
    gap_days = models.IntegerField(
        default=0,
        verbose_name='Số ngày bị gap',
        help_text='Ước tính số ngày dữ liệu thiếu (0 = không thiếu).',
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'Global symbol coverage'
        verbose_name_plural = 'Global symbol coverage'
        ordering = ['registry__symbol', 'dataset']
        constraints = [
            models.UniqueConstraint(
                fields=['registry', 'dataset'],
                name='mktdata_gsc_unique_dataset',
            ),
        ]
        indexes = [
            models.Index(fields=['dataset', 'freshness_state'], name='mktdata_gsc_dataset_state_idx'),
            models.Index(fields=['registry', 'dataset', 'freshness_state'], name='mktdata_gsc_reg_dataset_idx'),
            models.Index(fields=['dataset', 'gap_score'], name='mktdata_gsc_gap_score_idx'),
            models.Index(fields=['demand_source', 'gap_score'], name='mktdata_gsc_demand_gap_idx'),
        ]

    def __str__(self) -> str:
        return f'{self.registry.symbol}:{self.dataset}:{self.freshness_state}'


class VnbrokerProviderHealth(models.Model):
    """
    Sức khỏe runtime + trạng thái circuit breaker THEO TỪNG nhà cung cấp dữ liệu.

    Ghi bởi `market_data.vnbroker_provider_health` mỗi lần gọi provider thật
    (qua `market_data.vnbroker_adapter`). Đọc bởi SOC console:
    `GET /operator/soc/vnbroker/provider-health/` và
    `GET /operator/soc/vnbroker/circuit-breaker-status/`.

    Trước đây không tồn tại bảng nào theo provider: `ServiceHealth` là
    OneToOne theo SERVICE, và probe domain vnbroker chỉ kiểm tra
    `has_current_config` — nên console chỉ hiện được 1 dòng health cấp dịch vụ
    và mọi số liệu per-provider đều phải bịa (audit Entry 384 §D1 F-05/F-11).
    """

    class StatusChoices(models.TextChoices):
        HEALTHY = 'healthy', 'Hoạt động tốt'
        DEGRADED = 'degraded', 'Suy giảm'
        UNHEALTHY = 'unhealthy', 'Nguy cấp'
        UNKNOWN = 'unknown', 'Chưa xác định'

    class CircuitStateChoices(models.TextChoices):
        CLOSED = 'closed', 'Đóng (bình thường)'
        OPEN = 'open', 'Mở (đang ngắt)'
        HALF_OPEN = 'half_open', 'Mở một nửa (đang thử lại)'

    provider = models.CharField(max_length=16, unique=True, verbose_name='Mã nhà cung cấp')
    label = models.CharField(max_length=64, blank=True, default='', verbose_name='Tên hiển thị')
    status = models.CharField(
        max_length=16,
        choices=StatusChoices.choices,
        default=StatusChoices.UNKNOWN,
        verbose_name='Trạng thái',
    )
    circuit_state = models.CharField(
        max_length=16,
        choices=CircuitStateChoices.choices,
        default=CircuitStateChoices.CLOSED,
        verbose_name='Trạng thái ngắt mạch',
    )
    latency_ms = models.FloatField(null=True, blank=True, verbose_name='Độ trễ (ms)')
    total_requests = models.BigIntegerField(default=0, verbose_name='Tổng số request')
    failed_requests = models.BigIntegerField(default=0, verbose_name='Số request lỗi')
    rate_limited_requests = models.BigIntegerField(default=0, verbose_name='Số request bị rate limit')
    consecutive_failures = models.IntegerField(default=0, verbose_name='Lỗi liên tiếp')
    last_success_at = models.DateTimeField(null=True, blank=True, verbose_name='Lần thành công gần nhất')
    last_check_at = models.DateTimeField(null=True, blank=True, verbose_name='Lần kiểm gần nhất')
    circuit_opened_at = models.DateTimeField(null=True, blank=True, verbose_name='Mở mạch lúc')
    last_error = models.TextField(blank=True, default='', verbose_name='Lỗi gần nhất')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Cập nhật lúc')

    class Meta:
        verbose_name = 'Sức khỏe nhà cung cấp VNBroker'
        verbose_name_plural = 'Sức khỏe nhà cung cấp VNBroker'
        db_table = 'market_data_vnbrokerproviderhealth'
        ordering = ['provider']

    def __str__(self) -> str:
        return f'{self.provider} ({self.status}/{self.circuit_state})'


class PriceRebaseRun(models.Model):
    """Audit trail cho mỗi lần rebase chuỗi adjusted (S2)."""

    class Trigger(models.TextChoices):
        CORPORATE_ACTION = 'corporate_action', 'Corporate action'
        DRIFT_SENTINEL = 'drift_sentinel', 'Drift sentinel'
        NIGHTLY = 'nightly', 'Nightly'
        MANUAL = 'manual', 'Manual'

    class Status(models.TextChoices):
        APPLIED = 'applied', 'Applied'
        APPLIED_FALLBACK = 'applied_fallback', 'Applied (provider fallback)'
        NOOP = 'noop', 'No-op'
        HALTED_DATA_ERROR = 'halted_data_error', 'Halted (data error)'
        FAILED = 'failed', 'Failed'

    symbol = models.CharField(max_length=32, db_index=True, verbose_name='Mã cổ phiếu')
    trigger = models.CharField(max_length=24, choices=Trigger.choices, verbose_name='Nguồn kích hoạt')
    status = models.CharField(max_length=24, choices=Status.choices, verbose_name='Trạng thái')
    ex_date = models.DateField(null=True, blank=True, verbose_name='Ngày quyền')
    rows_scanned = models.PositiveIntegerField(default=0, verbose_name='Số ngày quét')
    rows_updated = models.PositiveIntegerField(default=0, verbose_name='Số ngày ghi')
    max_factor_delta = models.DecimalField(
        max_digits=18, decimal_places=10, null=True, blank=True,
        verbose_name='Đổi hệ số lớn nhất',
    )
    detail = models.TextField(blank=True, default='', verbose_name='Chi tiết')
    events_hash = models.CharField(max_length=64, blank=True, default='',
                                   verbose_name='Hash tập sự kiện đã dùng')
    sample_verdict = models.CharField(max_length=32, blank=True, default='',
                                      verbose_name='Kết quả sample provider')
    sample_report = models.JSONField(default=dict, blank=True,
                                     verbose_name='Báo cáo sample provider')
    started_at = models.DateTimeField(default=timezone.now, verbose_name='Bắt đầu')
    finished_at = models.DateTimeField(null=True, blank=True, verbose_name='Kết thúc')

    class Meta:
        verbose_name = 'Lần rebase giá điều chỉnh'
        verbose_name_plural = 'Lần rebase giá điều chỉnh'
        ordering = ['-started_at']
        indexes = [models.Index(fields=['symbol', 'started_at'])]

    def __str__(self) -> str:
        return f'{self.symbol} {self.status} {self.started_at.isoformat()}'
