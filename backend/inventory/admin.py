from django.contrib import admin

from .models import (
    BaseMaterial,
    BranchSKUConfig,
    FinishedStock,
    PackagingMaterial,
    ProductSKU,
    SKUPackagingRecipe,
)


@admin.register(BaseMaterial)
class BaseMaterialAdmin(admin.ModelAdmin):
    list_display = ("name", "code", "base_unit", "is_active")
    list_filter = ("base_unit", "is_active")
    search_fields = ("name", "code")


@admin.register(PackagingMaterial)
class PackagingMaterialAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "sku_code",
        "location",
        "quantity_on_hand",
        "weighted_avg_cost",
        "reorder_threshold",
    )
    list_filter = ("location", "is_active")
    search_fields = ("name", "sku_code")


class SKUPackagingRecipeInline(admin.TabularInline):
    model = SKUPackagingRecipe
    extra = 1


@admin.register(ProductSKU)
class ProductSKUAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "sku_code",
        "base_material",
        "base_units_per_sku",
        "retail_price",
        "wholesale_price",
        "allow_b2b",
        "allow_b2c",
        "is_salvage",
    )
    list_filter = ("base_material", "allow_b2b", "allow_b2c", "is_salvage", "is_active")
    search_fields = ("name", "sku_code")
    inlines = [SKUPackagingRecipeInline]


@admin.register(BranchSKUConfig)
class BranchSKUConfigAdmin(admin.ModelAdmin):
    list_display = ("location", "product_sku", "is_enabled")
    list_filter = ("location", "is_enabled")


@admin.register(FinishedStock)
class FinishedStockAdmin(admin.ModelAdmin):
    list_display = ("location", "product_sku", "quantity_on_hand", "weighted_avg_cogs")
    list_filter = ("location",)
