from django.urls import include, path
from rest_framework.routers import DefaultRouter

from operations.views import (
    BulkBatchViewSet,
    ProcessingRunViewSet,
    StockAdjustmentViewSet,
    StockTransferViewSet,
    SupplierViewSet,
)

app_name = "operations"

router = DefaultRouter()
router.register("suppliers", SupplierViewSet, basename="supplier")
router.register("bulk-batches", BulkBatchViewSet, basename="bulk-batch")
router.register("processing-runs", ProcessingRunViewSet, basename="processing-run")
router.register("transfers", StockTransferViewSet, basename="stock-transfer")
router.register("stock-adjustments", StockAdjustmentViewSet, basename="stock-adjustment")

urlpatterns = [
    path("", include(router.urls)),
]
