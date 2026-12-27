from decimal import Decimal

from rest_framework import serializers

from core.models import Location
from finance.services import get_supplier_payable_balance
from inventory.models import BaseMaterial, PackagingMaterial, ProductSKU
from operations.models import (
    BulkBatch,
    PackagingPurchase,
    ProcessingRun,
    ProcessingRunInput,
    ProcessingRunOutput,
    StockAdjustment,
    StockTransfer,
    Supplier,
)


class SupplierSerializer(serializers.ModelSerializer):
    payable_balance = serializers.SerializerMethodField()

    class Meta:
        model = Supplier
        fields = [
            "id",
            "name",
            "supplier_type",
            "contact_person",
            "phone",
            "email",
            "address",
            "bank_name",
            "bank_account_number",
            "bank_account_name",
            "is_active",
            "payable_balance",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "payable_balance", "created_at", "updated_at"]

    def get_payable_balance(self, obj: Supplier) -> str:
        bulk_billed = getattr(obj, "_bulk_billed", None)
        if bulk_billed is not None:
            pkg_billed = getattr(obj, "_pkg_billed", Decimal("0.00"))
            total_paid = getattr(obj, "_total_paid", Decimal("0.00"))
            return str((bulk_billed + pkg_billed - total_paid).quantize(Decimal("0.01")))
        return str(get_supplier_payable_balance(obj))


class BulkBatchSerializer(serializers.ModelSerializer):
    location_name = serializers.CharField(source="location.name", read_only=True)
    base_material_name = serializers.CharField(source="base_material.name", read_only=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True, default=None)
    created_by_username = serializers.CharField(source="created_by.username", read_only=True)

    class Meta:
        model = BulkBatch
        fields = [
            "id",
            "batch_code",
            "source_type",
            "location",
            "location_name",
            "base_material",
            "base_material_name",
            "supplier",
            "supplier_name",
            "initial_quantity",
            "remaining_quantity",
            "total_cost",
            "unit_cost",
            "labor_cost",
            "energy_cost",
            "received_at",
            "notes",
            "created_by",
            "created_by_username",
            "created_at",
        ]
        read_only_fields = fields


class BulkBatchCreateSerializer(serializers.Serializer):
    batch_code = serializers.CharField(max_length=48)
    source_type = serializers.ChoiceField(choices=BulkBatch.SourceType.choices)
    location = serializers.PrimaryKeyRelatedField(queryset=Location.objects.all())
    base_material = serializers.PrimaryKeyRelatedField(queryset=BaseMaterial.objects.all())
    supplier = serializers.PrimaryKeyRelatedField(
        queryset=Supplier.objects.all(), required=False, allow_null=True
    )
    initial_quantity = serializers.DecimalField(max_digits=14, decimal_places=4, min_value=Decimal("0.0001"))
    purchase_cost = serializers.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00"), min_value=Decimal("0.00")
    )
    labor_cost = serializers.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00"), min_value=Decimal("0.00")
    )
    energy_cost = serializers.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00"), min_value=Decimal("0.00")
    )
    received_at = serializers.DateTimeField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class ProcessingRunInputSerializer(serializers.ModelSerializer):
    batch_code = serializers.CharField(source="bulk_batch.batch_code", read_only=True)

    class Meta:
        model = ProcessingRunInput
        fields = ["id", "bulk_batch", "batch_code", "quantity_used", "unit_cost_snapshot"]
        read_only_fields = fields


class ProcessingRunOutputSerializer(serializers.ModelSerializer):
    product_sku_code = serializers.CharField(source="product_sku.sku_code", read_only=True)
    product_sku_name = serializers.CharField(source="product_sku.name", read_only=True)

    class Meta:
        model = ProcessingRunOutput
        fields = [
            "id",
            "product_sku",
            "product_sku_code",
            "product_sku_name",
            "quantity_produced",
            "base_units_consumed",
            "packaging_cost_total",
            "unit_cogs_snapshot",
            "is_salvage",
        ]
        read_only_fields = fields


class ProcessingRunSerializer(serializers.ModelSerializer):
    location_name = serializers.CharField(source="location.name", read_only=True)
    base_material_name = serializers.CharField(source="base_material.name", read_only=True)
    created_by_username = serializers.CharField(source="created_by.username", read_only=True)
    inputs = ProcessingRunInputSerializer(many=True, read_only=True)
    outputs = ProcessingRunOutputSerializer(many=True, read_only=True)

    class Meta:
        model = ProcessingRun
        fields = [
            "id",
            "run_code",
            "location",
            "location_name",
            "base_material",
            "base_material_name",
            "status",
            "spoilage_quantity",
            "spoilage_cost",
            "notes",
            "created_by",
            "created_by_username",
            "voided_by",
            "void_reason",
            "inputs",
            "outputs",
            "created_at",
        ]
        read_only_fields = fields


class ProcessingRunInputItemSerializer(serializers.Serializer):
    bulk_batch_id = serializers.UUIDField()
    quantity_used = serializers.DecimalField(max_digits=14, decimal_places=4, min_value=Decimal("0.0001"))


class ProcessingRunOutputItemSerializer(serializers.Serializer):
    product_sku_id = serializers.UUIDField()
    quantity_produced = serializers.DecimalField(max_digits=14, decimal_places=4, min_value=Decimal("0.0001"))
    is_salvage = serializers.BooleanField(required=False)


class ProcessingRunExecuteSerializer(serializers.Serializer):
    run_code = serializers.CharField(max_length=48)
    location = serializers.PrimaryKeyRelatedField(queryset=Location.objects.all())
    base_material = serializers.PrimaryKeyRelatedField(queryset=BaseMaterial.objects.all())
    inputs = ProcessingRunInputItemSerializer(many=True, allow_empty=False)
    outputs = ProcessingRunOutputItemSerializer(many=True, allow_empty=False)
    spoilage_quantity = serializers.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal("0.0000"), min_value=Decimal("0.0000")
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class StockTransferSerializer(serializers.ModelSerializer):
    from_location_name = serializers.CharField(source="from_location.name", read_only=True)
    to_location_name = serializers.CharField(source="to_location.name", read_only=True)
    product_sku_code = serializers.CharField(source="product_sku.sku_code", read_only=True)
    product_sku_name = serializers.CharField(source="product_sku.name", read_only=True)

    class Meta:
        model = StockTransfer
        fields = [
            "id",
            "transfer_code",
            "from_location",
            "from_location_name",
            "to_location",
            "to_location_name",
            "product_sku",
            "product_sku_code",
            "product_sku_name",
            "quantity_dispatched",
            "unit_cost_snapshot",
            "quantity_received_good",
            "quantity_salvage",
            "quantity_spoilage",
            "status",
            "dispatched_by",
            "received_by",
            "received_at",
            "notes",
            "created_at",
        ]
        read_only_fields = fields


class StockTransferDispatchSerializer(serializers.Serializer):
    transfer_code = serializers.CharField(max_length=48)
    from_location = serializers.PrimaryKeyRelatedField(queryset=Location.objects.all())
    to_location = serializers.PrimaryKeyRelatedField(queryset=Location.objects.all())
    product_sku = serializers.PrimaryKeyRelatedField(queryset=ProductSKU.objects.all())
    quantity_dispatched = serializers.DecimalField(
        max_digits=14, decimal_places=4, min_value=Decimal("0.0001")
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class StockTransferReceiveSerializer(serializers.Serializer):
    quantity_received_good = serializers.DecimalField(
        max_digits=14, decimal_places=4, min_value=Decimal("0.0000")
    )
    quantity_salvage = serializers.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal("0.0000"), min_value=Decimal("0.0000")
    )
    quantity_spoilage = serializers.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal("0.0000"), min_value=Decimal("0.0000")
    )
    salvage_sku = serializers.PrimaryKeyRelatedField(
        queryset=ProductSKU.objects.all(), required=False, allow_null=True
    )
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class StockAdjustmentSerializer(serializers.ModelSerializer):
    location_name = serializers.CharField(source="location.name", read_only=True)
    product_sku_code = serializers.CharField(source="product_sku.sku_code", read_only=True)
    created_by_username = serializers.CharField(source="created_by.username", read_only=True)
    approved_by_username = serializers.CharField(
        source="approved_by.username", read_only=True, default=None
    )

    class Meta:
        model = StockAdjustment
        fields = [
            "id",
            "location",
            "location_name",
            "product_sku",
            "product_sku_code",
            "quantity_delta",
            "unit_cost_snapshot",
            "reason_code",
            "notes",
            "created_by",
            "created_by_username",
            "approved_by",
            "approved_by_username",
            "approved_at",
            "created_at",
        ]
        read_only_fields = fields


class StockAdjustmentCreateSerializer(serializers.Serializer):
    location = serializers.PrimaryKeyRelatedField(queryset=Location.objects.all())
    product_sku = serializers.PrimaryKeyRelatedField(queryset=ProductSKU.objects.all())
    quantity_delta = serializers.DecimalField(max_digits=14, decimal_places=4)
    reason_code = serializers.ChoiceField(choices=StockAdjustment.ReasonCode.choices)
    notes = serializers.CharField(min_length=3)


class PackagingPurchaseSerializer(serializers.ModelSerializer):
    location_name = serializers.CharField(source="location.name", read_only=True)
    packaging_material_name = serializers.CharField(source="packaging_material.name", read_only=True)
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    created_by_username = serializers.CharField(source="created_by.username", read_only=True)

    class Meta:
        model = PackagingPurchase
        fields = [
            "id",
            "purchase_code",
            "location",
            "location_name",
            "packaging_material",
            "packaging_material_name",
            "supplier",
            "supplier_name",
            "quantity",
            "total_cost",
            "unit_cost",
            "received_at",
            "notes",
            "created_by",
            "created_by_username",
            "created_at",
        ]
        read_only_fields = fields


class PackagingPurchaseCreateSerializer(serializers.Serializer):
    purchase_code = serializers.CharField(max_length=48)
    location = serializers.PrimaryKeyRelatedField(queryset=Location.objects.all())
    packaging_material = serializers.PrimaryKeyRelatedField(queryset=PackagingMaterial.objects.all())
    supplier = serializers.PrimaryKeyRelatedField(queryset=Supplier.objects.all())
    quantity = serializers.DecimalField(max_digits=14, decimal_places=4, min_value=Decimal("0.0001"))
    total_cost = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0.00"))
    received_at = serializers.DateTimeField(required=False, allow_null=True)
    notes = serializers.CharField(required=False, allow_blank=True, default="")
