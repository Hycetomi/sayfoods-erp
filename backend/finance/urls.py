from django.urls import include, path
from rest_framework.routers import DefaultRouter

from finance.views import (
    GeneratedReportViewSet,
    OperatingExpenseViewSet,
    PayrollRecordViewSet,
    StaffDeductionViewSet,
    SupplierPaymentViewSet,
)

app_name = "finance"

router = DefaultRouter()
router.register("supplier-payments", SupplierPaymentViewSet, basename="supplier-payment")
router.register("expenses", OperatingExpenseViewSet, basename="operating-expense")
router.register("staff-deductions", StaffDeductionViewSet, basename="staff-deduction")
router.register("payroll", PayrollRecordViewSet, basename="payroll-record")
router.register("reports", GeneratedReportViewSet, basename="generated-report")

urlpatterns = [
    path("", include(router.urls)),
]
