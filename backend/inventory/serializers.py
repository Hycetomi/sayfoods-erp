from rest_framework import serializers

from core.models import User
from core.permissions import get_authenticated_user
from inventory.models import (
    BaseMaterial,
    BranchSKUConfig,
    FinishedStock,
    PackagingMaterial,
    ProductSKU,
    SKUPackagingRecipe,
)


class BaseMaterialSerializer(serializers.ModelSerializer):
    base_unit_display = serializers.CharField(source="get_base_unit_display", read_only=True)

    class Meta:
        model = BaseMaterial
        fields = [
            "id",
            "name",
            "code",
            "base_unit",
            "base_unit_display",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class PackagingMaterialSerializer(serializers.ModelSerializer):
    location_name = serializers.CharField(source="location.name", read_only=True)
    is_low_stock = serializers.SerializerMethodField()

    class Meta:
        model = PackagingMaterial
        fields = [
            "id",
            "name",
            "sku_code",
            "location",
            "location_name",
            "unit_of_measure",
            "quantity_on_hand",
            "weighted_avg_cost",
            "reorder_threshold",
            "is_low_stock",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "quantity_on_hand",
            "weighted_avg_cost",
            "created_at",
            "updated_at",
        ]

    def get_is_low_stock(self, obj: PackagingMaterial) -> bool:
        return obj.quantity_on_hand <= obj.reorder_threshold


class SKUPackagingRecipeSerializer(serializers.ModelSerializer):
    packaging_material_name = serializers.CharField(
        source="packaging_material.name", read_only=True
    )
    packaging_sku_code = serializers.CharField(
        source="packaging_material.sku_code", read_only=True
    )

    class Meta:
        model = SKUPackagingRecipe
        fields = [
            "id",
            "product_sku",
            "packaging_material",
            "packaging_material_name",
            "packaging_sku_code",
            "quantity_required",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class ProductSKUSerializer(serializers.ModelSerializer):
    base_material_name = serializers.CharField(source="base_material.name", read_only=True)
    base_unit = serializers.CharField(source="base_material.base_unit", read_only=True)
    bom_recipes = SKUPackagingRecipeSerializer(many=True, read_only=True)

    class Meta:
        model = ProductSKU
        fields = [
            "id",
            "name",
            "sku_code",
            "base_material",
            "base_material_name",
            "base_unit",
            "base_units_per_sku",
            "is_salvage",
            "allow_b2b",
            "allow_b2c",
            "retail_price",
            "wholesale_price",
            "is_active",
            "bom_recipes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class BranchSKUConfigSerializer(serializers.ModelSerializer):
    location_name = serializers.CharField(source="location.name", read_only=True)
    product_sku_name = serializers.CharField(source="product_sku.name", read_only=True)
    product_sku_code = serializers.CharField(source="product_sku.sku_code", read_only=True)

    class Meta:
        model = BranchSKUConfig
        fields = [
            "id",
            "location",
            "location_name",
            "product_sku",
            "product_sku_name",
            "product_sku_code",
            "is_enabled",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class FinishedStockSerializer(serializers.ModelSerializer):
    location_name = serializers.CharField(source="location.name", read_only=True)
    location_code = serializers.CharField(source="location.code", read_only=True)
    product_sku_name = serializers.CharField(source="product_sku.name", read_only=True)
    product_sku_code = serializers.CharField(source="product_sku.sku_code", read_only=True)

    class Meta:
        model = FinishedStock
        fields = [
            "id",
            "location",
            "location_name",
            "location_code",
            "product_sku",
            "product_sku_name",
            "product_sku_code",
            "quantity_on_hand",
            "weighted_avg_cogs",
            "updated_at",
        ]
        read_only_fields = fields

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            user = get_authenticated_user(request)
            if not user.is_superuser and user.role == User.Role.BRANCH_SALES_REP:
                data.pop("weighted_avg_cogs", None)
        return data
