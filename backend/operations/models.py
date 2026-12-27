from decimal import Decimal

from django.conf import settings
from django.db import models
from django.utils import timezone

from core.models import Location, UUIDTimeStampedModel
from inventory.models import BaseMaterial, PackagingMaterial, ProductSKU


class Supplier(UUIDTimeStampedModel):
    class SupplierType(models.TextChoices):
        FARM = "FARM", "Farm"
        COMMODITY = "COMMODITY", "Bulk Commodity"
        PACKAGING = "PACKAGING", "Packaging"
        OTHER = "OTHER", "Other"

    name = models.CharField(max_length=150, unique=True)
    supplier_type = models.CharField(
        max_length=20,
        choices=SupplierType.choices,
        default=SupplierType.FARM,
    )
    contact_person = models.CharField(max_length=120, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    bank_name = models.CharField(max_length=100, blank=True)
    bank_account_number = models.CharField(max_length=32, blank=True)
    bank_account_name = models.CharField(max_length=150, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.get_supplier_type_display()})"


class BulkBatch(UUIDTimeStampedModel):
    class SourceType(models.TextChoices):
        EXTERNAL_PURCHASE = "EXTERNAL_PURCHASE", "External Purchase"
        IN_HOUSE_PRODUCTION = "IN_HOUSE_PRODUCTION", "In-House Production"

    batch_code = models.CharField(max_length=48, unique=True)
    source_type = models.CharField(
        max_length=24,
        choices=SourceType.choices,
        default=SourceType.EXTERNAL_PURCHASE,
    )
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="bulk_batches",
    )
    base_material = models.ForeignKey(
        BaseMaterial,
        on_delete=models.PROTECT,
        related_name="bulk_batches",
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="bulk_batches",
    )
    initial_quantity = models.DecimalField(max_digits=14, decimal_places=4)
    remaining_quantity = models.DecimalField(max_digits=14, decimal_places=4)
    total_cost = models.DecimalField(max_digits=14, decimal_places=2)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=4)
    labor_cost = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    energy_cost = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    received_at = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_bulk_batches",
    )

    class Meta:
        ordering = ["-received_at"]
        verbose_name_plural = "Bulk batches"

    def __str__(self):
        return f"{self.batch_code} - {self.base_material.name}"


class PackagingPurchase(UUIDTimeStampedModel):
    """Restock purchase of consumable packaging materials, crediting Supplier AP."""

    purchase_code = models.CharField(max_length=48, unique=True)
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="packaging_purchases",
    )
    packaging_material = models.ForeignKey(
        PackagingMaterial,
        on_delete=models.PROTECT,
        related_name="purchases",
    )
    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name="packaging_purchases",
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4)
    total_cost = models.DecimalField(max_digits=14, decimal_places=2)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=4)
    received_at = models.DateTimeField(default=timezone.now)
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_packaging_purchases",
    )

    class Meta:
        ordering = ["-received_at"]

    def __str__(self):
        return f"{self.purchase_code} - {self.packaging_material.name} (+{self.quantity})"


class ProcessingRun(UUIDTimeStampedModel):
    class Status(models.TextChoices):
        COMPLETED = "COMPLETED", "Completed"
        VOIDED = "VOIDED", "Voided"

    run_code = models.CharField(max_length=48, unique=True)
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="processing_runs",
    )
    base_material = models.ForeignKey(
        BaseMaterial,
        on_delete=models.PROTECT,
        related_name="processing_runs",
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.COMPLETED,
    )
    spoilage_quantity = models.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal("0.0000")
    )
    spoilage_cost = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_processing_runs",
    )
    voided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="voided_processing_runs",
    )
    void_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.run_code} ({self.status})"


class ProcessingRunInput(UUIDTimeStampedModel):
    processing_run = models.ForeignKey(
        ProcessingRun,
        on_delete=models.PROTECT,
        related_name="inputs",
    )
    bulk_batch = models.ForeignKey(
        BulkBatch,
        on_delete=models.PROTECT,
        related_name="processing_inputs",
    )
    quantity_used = models.DecimalField(max_digits=14, decimal_places=4)
    unit_cost_snapshot = models.DecimalField(max_digits=12, decimal_places=4)

    def __str__(self):
        return f"{self.processing_run.run_code} <- {self.bulk_batch.batch_code} ({self.quantity_used})"


class ProcessingRunOutput(UUIDTimeStampedModel):
    processing_run = models.ForeignKey(
        ProcessingRun,
        on_delete=models.PROTECT,
        related_name="outputs",
    )
    product_sku = models.ForeignKey(
        ProductSKU,
        on_delete=models.PROTECT,
        related_name="processing_outputs",
    )
    quantity_produced = models.DecimalField(max_digits=14, decimal_places=4)
    base_units_consumed = models.DecimalField(max_digits=14, decimal_places=4)
    packaging_cost_total = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    unit_cogs_snapshot = models.DecimalField(max_digits=12, decimal_places=4)
    is_salvage = models.BooleanField(default=False)

    def __str__(self):
        return f"{self.processing_run.run_code} -> {self.product_sku.sku_code} x {self.quantity_produced}"


class StockTransfer(UUIDTimeStampedModel):
    class Status(models.TextChoices):
        IN_TRANSIT = "IN_TRANSIT", "In Transit"
        RECEIVED = "RECEIVED", "Received"
        VOIDED = "VOIDED", "Voided"

    transfer_code = models.CharField(max_length=48, unique=True)
    from_location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="outgoing_transfers",
    )
    to_location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="incoming_transfers",
    )
    product_sku = models.ForeignKey(
        ProductSKU,
        on_delete=models.PROTECT,
        related_name="stock_transfers",
    )
    quantity_dispatched = models.DecimalField(max_digits=14, decimal_places=4)
    unit_cost_snapshot = models.DecimalField(max_digits=12, decimal_places=4)
    quantity_received_good = models.DecimalField(
        max_digits=14, decimal_places=4, null=True, blank=True
    )
    quantity_salvage = models.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal("0.0000")
    )
    quantity_spoilage = models.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal("0.0000")
    )
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.IN_TRANSIT,
    )
    dispatched_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="dispatched_transfers",
    )
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="received_transfers",
    )
    received_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.transfer_code}: {self.from_location.code} -> {self.to_location.code}"


class StockAdjustment(UUIDTimeStampedModel):
    class ReasonCode(models.TextChoices):
        STOCKTAKE_VARIANCE = "STOCKTAKE_VARIANCE", "Stocktake Variance"
        BREAK_PACK = "BREAK_PACK", "Break-Pack"
        UNLOGGED_BREAKAGE = "UNLOGGED_BREAKAGE", "Unlogged Breakage"
        SUSPECTED_THEFT = "SUSPECTED_THEFT", "Suspected Theft"

    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="stock_adjustments",
    )
    product_sku = models.ForeignKey(
        ProductSKU,
        on_delete=models.PROTECT,
        related_name="stock_adjustments",
    )
    quantity_delta = models.DecimalField(max_digits=14, decimal_places=4)
    unit_cost_snapshot = models.DecimalField(max_digits=12, decimal_places=4)
    reason_code = models.CharField(max_length=24, choices=ReasonCode.choices)
    notes = models.TextField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_stock_adjustments",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_stock_adjustments",
    )
    approved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.location.code} | {self.product_sku.sku_code} ({self.quantity_delta})"
