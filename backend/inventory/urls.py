from django.urls import include, path
from rest_framework.routers import DefaultRouter

from inventory.views import (
    BaseMaterialViewSet,
    BranchSKUConfigViewSet,
    FinishedStockViewSet,
    PackagingMaterialViewSet,
    ProductSKUViewSet,
    SKUPackagingRecipeViewSet,
)

app_name = "inventory"

router = DefaultRouter()
router.register("base-materials", BaseMaterialViewSet, basename="base-material")
router.register("packaging-materials", PackagingMaterialViewSet, basename="packaging-material")
router.register("skus", ProductSKUViewSet, basename="product-sku")
router.register("bom-recipes", SKUPackagingRecipeViewSet, basename="bom-recipe")
router.register("branch-sku-configs", BranchSKUConfigViewSet, basename="branch-sku-config")
router.register("finished-stock", FinishedStockViewSet, basename="finished-stock")

urlpatterns = [
    path("", include(router.urls)),
]
