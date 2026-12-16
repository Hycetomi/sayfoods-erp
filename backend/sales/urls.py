from django.urls import include, path
from rest_framework.routers import DefaultRouter

from sales.views import (
    CustomerPaymentViewSet,
    CustomerReturnViewSet,
    CustomerViewSet,
    OrderViewSet,
)

app_name = "sales"

router = DefaultRouter()
router.register("customers", CustomerViewSet, basename="customer")
router.register("orders", OrderViewSet, basename="order")
router.register("returns", CustomerReturnViewSet, basename="customer-return")
router.register("payments", CustomerPaymentViewSet, basename="customer-payment")

urlpatterns = [
    path("", include(router.urls)),
]
