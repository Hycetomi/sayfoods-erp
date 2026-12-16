from rest_framework import permissions, viewsets

from core.models import User
from core.permissions import (
    IsAdminRole,
    IsHQManagerOrAdmin,
    get_authenticated_user,
    scope_queryset_by_location,
)
from inventory.models import (
    BaseMaterial,
    BranchSKUConfig,
    FinishedStock,
    PackagingMaterial,
    ProductSKU,
    SKUPackagingRecipe,
)
from inventory.serializers import (
    BaseMaterialSerializer,
    BranchSKUConfigSerializer,
    FinishedStockSerializer,
    PackagingMaterialSerializer,
    ProductSKUSerializer,
    SKUPackagingRecipeSerializer,
)


class BaseMaterialViewSet(viewsets.ModelViewSet):
    queryset = BaseMaterial.objects.all()
    serializer_class = BaseMaterialSerializer
    filterset_fields = ["base_unit", "is_active"]
    search_fields = ["name", "code"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.IsAuthenticated()]
        return [IsHQManagerOrAdmin()]


class PackagingMaterialViewSet(viewsets.ModelViewSet):
    queryset = PackagingMaterial.objects.select_related("location").all()
    serializer_class = PackagingMaterialSerializer
    permission_classes = [IsHQManagerOrAdmin]
    filterset_fields = ["location", "is_active"]
    search_fields = ["name", "sku_code"]


class ProductSKUViewSet(viewsets.ModelViewSet):
    serializer_class = ProductSKUSerializer
    filterset_fields = ["base_material", "allow_b2b", "allow_b2c", "is_salvage", "is_active"]
    search_fields = ["name", "sku_code"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [permissions.IsAuthenticated()]
        return [IsHQManagerOrAdmin()]

    def get_queryset(self):
        qs = ProductSKU.objects.select_related("base_material").prefetch_related(
            "bom_recipes__packaging_material"
        )
        user = get_authenticated_user(self.request)
        if user.is_superuser or user.role in (User.Role.ADMIN, User.Role.HQ_MANAGER):
            return qs
        if user.assigned_location is None:
            return qs.none()
        return qs.filter(
            is_active=True,
            branch_configs__location=user.assigned_location,
            branch_configs__is_enabled=True,
        ).distinct()


class SKUPackagingRecipeViewSet(viewsets.ModelViewSet):
    queryset = SKUPackagingRecipe.objects.select_related(
        "product_sku", "packaging_material"
    ).all()
    serializer_class = SKUPackagingRecipeSerializer
    permission_classes = [IsHQManagerOrAdmin]
    filterset_fields = ["product_sku", "packaging_material"]


class BranchSKUConfigViewSet(viewsets.ModelViewSet):
    queryset = BranchSKUConfig.objects.select_related("location", "product_sku").all()
    serializer_class = BranchSKUConfigSerializer
    filterset_fields = ["location", "product_sku", "is_enabled"]

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [IsHQManagerOrAdmin()]
        return [IsAdminRole()]


class FinishedStockViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = FinishedStockSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["location", "product_sku"]
    search_fields = ["product_sku__name", "product_sku__sku_code"]

    def get_queryset(self):
        qs = (
            FinishedStock.objects.select_related("location", "product_sku")
            .order_by("location__name", "product_sku__name")
        )
        return scope_queryset_by_location(
            qs, get_authenticated_user(self.request), location_field="location"
        )
