from decimal import Decimal

from django.db import models

from core.models import Location, UUIDTimeStampedModel


class BaseMaterial(UUIDTimeStampedModel):
    class BaseUnit(models.TextChoices):
        PIECE = "PIECE", "Piece"
        ML = "ML", "Milliliter (ml)"
        GRAM = "GRAM", "Gram (g)"

    name = models.CharField(max_length=120, unique=True)
    code = models.CharField(max_length=32, unique=True)
    base_unit = models.CharField(max_length=16, choices=BaseUnit.choices)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.base_unit})"


class PackagingMaterial(UUIDTimeStampedModel):
    name = models.CharField(max_length=150)
    sku_code = models.CharField(max_length=48, unique=True)
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="packaging_materials",
    )
    unit_of_measure = models.CharField(max_length=32, default="unit")
    quantity_on_hand = models.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal("0.0000")
    )
    weighted_avg_cost = models.DecimalField(
        max_digits=12, decimal_places=4, default=Decimal("0.0000")
    )
    reorder_threshold = models.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal("0.0000")
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} [{self.sku_code}]"


class ProductSKU(UUIDTimeStampedModel):
    name = models.CharField(max_length=150)
    sku_code = models.CharField(max_length=48, unique=True)
    base_material = models.ForeignKey(
        BaseMaterial,
        on_delete=models.PROTECT,
        related_name="product_skus",
    )
    base_units_per_sku = models.DecimalField(max_digits=14, decimal_places=4)
    is_salvage = models.BooleanField(default=False)
    allow_b2b = models.BooleanField(default=True)
    allow_b2c = models.BooleanField(default=True)
    retail_price = models.DecimalField(max_digits=14, decimal_places=2)
    wholesale_price = models.DecimalField(max_digits=14, decimal_places=2)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Product SKU"
        verbose_name_plural = "Product SKUs"

    def __str__(self):
        return f"{self.name} ({self.sku_code})"


class SKUPackagingRecipe(UUIDTimeStampedModel):
    product_sku = models.ForeignKey(
        ProductSKU,
        on_delete=models.PROTECT,
        related_name="bom_recipes",
    )
    packaging_material = models.ForeignKey(
        PackagingMaterial,
        on_delete=models.PROTECT,
        related_name="sku_recipes",
    )
    quantity_required = models.DecimalField(max_digits=14, decimal_places=4)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["product_sku", "packaging_material"],
                name="unique_sku_packaging_material",
            )
        ]

    def __str__(self):
        return f"{self.product_sku.sku_code} -> {self.quantity_required} x {self.packaging_material.name}"


class BranchSKUConfig(UUIDTimeStampedModel):
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="sku_configs",
    )
    product_sku = models.ForeignKey(
        ProductSKU,
        on_delete=models.PROTECT,
        related_name="branch_configs",
    )
    is_enabled = models.BooleanField(default=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["location", "product_sku"],
                name="unique_branch_sku_config",
            )
        ]

    def __str__(self):
        return f"{self.location.code} - {self.product_sku.sku_code} ({'Enabled' if self.is_enabled else 'Disabled'})"


class FinishedStock(UUIDTimeStampedModel):
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="finished_stocks",
    )
    product_sku = models.ForeignKey(
        ProductSKU,
        on_delete=models.PROTECT,
        related_name="finished_stocks",
    )
    quantity_on_hand = models.DecimalField(
        max_digits=14, decimal_places=4, default=Decimal("0.0000")
    )
    weighted_avg_cogs = models.DecimalField(
        max_digits=12, decimal_places=4, default=Decimal("0.0000")
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["location", "product_sku"],
                name="unique_finished_stock_per_location",
            )
        ]

    def __str__(self):
        return f"{self.location.code} | {self.product_sku.sku_code}: {self.quantity_on_hand}"
