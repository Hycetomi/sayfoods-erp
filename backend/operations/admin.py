from django.contrib import admin

from .models import (
    BulkBatch,
    PackagingPurchase,
    ProcessingRun,
    ProcessingRunInput,
    ProcessingRunOutput,
    StockAdjustment,
    StockTransfer,
    Supplier,
)


@admin.register(Supplier)
class SupplierAdmin(admin.ModelAdmin):
    list_display = ("name", "supplier_type", "contact_person", "phone", "is_active")
    list_filter = ("supplier_type", "is_active")
    search_fields = ("name", "contact_person", "phone")


@admin.register(BulkBatch)
class BulkBatchAdmin(admin.ModelAdmin):
    list_display = (
        "batch_code",
        "source_type",
        "location",
        "base_material",
        "supplier",
        "remaining_quantity",
        "unit_cost",
    )
    list_filter = ("source_type", "location", "base_material")
    search_fields = ("batch_code",)


class ProcessingRunInputInline(admin.TabularInline):
    model = ProcessingRunInput
    extra = 0


class ProcessingRunOutputInline(admin.TabularInline):
    model = ProcessingRunOutput
    extra = 0


@admin.register(ProcessingRun)
class ProcessingRunAdmin(admin.ModelAdmin):
    list_display = ("run_code", "location", "base_material", "status", "spoilage_quantity", "created_at")
    list_filter = ("location", "base_material", "status")
    inlines = [ProcessingRunInputInline, ProcessingRunOutputInline]


@admin.register(StockTransfer)
class StockTransferAdmin(admin.ModelAdmin):
    list_display = (
        "transfer_code",
        "from_location",
        "to_location",
        "product_sku",
        "quantity_dispatched",
        "status",
    )
    list_filter = ("status", "from_location", "to_location")


@admin.register(StockAdjustment)
class StockAdjustmentAdmin(admin.ModelAdmin):
    list_display = ("location", "product_sku", "quantity_delta", "reason_code", "approved_by", "created_at")
    list_filter = ("location", "reason_code")


@admin.register(PackagingPurchase)
class PackagingPurchaseAdmin(admin.ModelAdmin):
    list_display = ("purchase_code", "location", "packaging_material", "supplier", "quantity", "total_cost", "unit_cost")
    list_filter = ("location", "supplier")
    search_fields = ("purchase_code",)
