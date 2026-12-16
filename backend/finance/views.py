from datetime import date
from typing import cast

from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response

from core.models import Location, User
from core.permissions import (
    IsAdminRole,
    IsHQManagerOrAdmin,
    get_authenticated_user,
    scope_queryset_by_location,
)
from finance.models import (
    GeneratedReport,
    OperatingExpense,
    PayrollRecord,
    StaffDeduction,
    SupplierPayment,
)
from finance.serializers import (
    GeneratedReportSerializer,
    OperatingExpenseSerializer,
    PayrollApproveSerializer,
    PayrollGenerateSerializer,
    PayrollRecordSerializer,
    ReportGenerateSerializer,
    StaffDeductionSerializer,
    SupplierPaymentSerializer,
)
from finance.services import (
    approve_and_pay_payroll,
    compute_pnl_and_report_snapshot,
    generate_monthly_payroll,
    generate_period_report,
)


class SupplierPaymentViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = SupplierPayment.objects.select_related(
        "supplier", "location", "created_by", "approved_by"
    ).all()
    serializer_class = SupplierPaymentSerializer
    permission_classes = [IsHQManagerOrAdmin]
    filterset_fields = ["supplier", "location", "payment_method", "status"]
    search_fields = ["supplier__name", "bank_reference"]

    def perform_create(self, serializer):
        serializer.save(created_by=get_authenticated_user(self.request))

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole], url_path="approve")
    def approve(self, request, pk=None):
        payment = cast(SupplierPayment, self.get_object())
        if payment.status != SupplierPayment.Status.PENDING:
            raise ValidationError(f"Payment cannot be approved (status={payment.status}).")
        payment.status = SupplierPayment.Status.APPROVED
        payment.approved_by = get_authenticated_user(request)
        payment.save(update_fields=["status", "approved_by", "updated_at"])
        return Response(SupplierPaymentSerializer(payment).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole], url_path="mark-paid")
    def mark_paid(self, request, pk=None):
        payment = cast(SupplierPayment, self.get_object())
        if payment.status not in (SupplierPayment.Status.PENDING, SupplierPayment.Status.APPROVED):
            raise ValidationError(f"Payment cannot be marked paid (status={payment.status}).")
        payment.status = SupplierPayment.Status.PAID
        payment.approved_by = payment.approved_by or get_authenticated_user(request)
        payment.save(update_fields=["status", "approved_by", "updated_at"])
        return Response(SupplierPaymentSerializer(payment).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole], url_path="void")
    def void(self, request, pk=None):
        payment = cast(SupplierPayment, self.get_object())
        reason = str(request.data.get("void_reason", "")).strip()
        if not reason:
            raise ValidationError({"void_reason": "A void reason is mandatory."})
        payment.status = SupplierPayment.Status.VOIDED
        payment.voided_by = get_authenticated_user(request)
        payment.void_reason = reason
        payment.save(update_fields=["status", "voided_by", "void_reason", "updated_at"])
        return Response(SupplierPaymentSerializer(payment).data)


class OperatingExpenseViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = OperatingExpenseSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["location", "category", "status", "expense_date"]
    search_fields = ["description"]

    def get_queryset(self):
        qs = OperatingExpense.objects.select_related("location", "created_by").all()
        return scope_queryset_by_location(
            qs, get_authenticated_user(self.request), location_field="location"
        )

    def perform_create(self, serializer):
        user = get_authenticated_user(self.request)
        location = serializer.validated_data["location"]
        if (
            user.role == User.Role.BRANCH_SALES_REP
            and not user.is_superuser
            and (user.assigned_location is None or user.assigned_location.id != location.id)
        ):
            raise PermissionDenied("Branch Sales Reps can only log expenses for their own branch.")
        serializer.save(created_by=user)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole], url_path="void")
    def void(self, request, pk=None):
        expense = cast(OperatingExpense, self.get_object())
        reason = str(request.data.get("void_reason", "")).strip()
        if not reason:
            raise ValidationError({"void_reason": "A void reason is mandatory."})
        expense.status = OperatingExpense.Status.VOIDED
        expense.voided_by = get_authenticated_user(request)
        expense.void_reason = reason
        expense.save(update_fields=["status", "voided_by", "void_reason", "updated_at"])
        return Response(OperatingExpenseSerializer(expense).data)


class StaffDeductionViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = StaffDeduction.objects.select_related(
        "staff", "logged_by", "approved_by"
    ).all()
    serializer_class = StaffDeductionSerializer
    permission_classes = [IsHQManagerOrAdmin]
    filterset_fields = ["staff", "deduction_type", "payroll_month", "is_approved"]

    def perform_create(self, serializer):
        serializer.save(logged_by=get_authenticated_user(self.request))

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole], url_path="approve")
    def approve(self, request, pk=None):
        deduction = cast(StaffDeduction, self.get_object())
        deduction.is_approved = True
        deduction.approved_by = get_authenticated_user(request)
        deduction.save(update_fields=["is_approved", "approved_by", "updated_at"])
        return Response(StaffDeductionSerializer(deduction).data)


class PayrollRecordViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = PayrollRecord.objects.select_related("staff", "location", "approved_by").all()
    serializer_class = PayrollRecordSerializer
    permission_classes = [IsAdminRole]
    filterset_fields = ["staff", "location", "payroll_month", "status"]

    @action(detail=False, methods=["post"], url_path="generate")
    def generate(self, request):
        serializer = PayrollGenerateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        records = generate_monthly_payroll(
            payroll_month=serializer.validated_data["payroll_month"],
            location=serializer.validated_data.get("location"),
        )
        return Response(
            PayrollRecordSerializer(records, many=True).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        record = cast(PayrollRecord, self.get_object())
        serializer = PayrollApproveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = approve_and_pay_payroll(
            payroll_record_id=record.id,
            approved_by=get_authenticated_user(request),
            mark_paid=serializer.validated_data["mark_paid"],
        )
        return Response(PayrollRecordSerializer(updated).data)


class GeneratedReportViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = GeneratedReport.objects.select_related("location").all()
    serializer_class = GeneratedReportSerializer
    permission_classes = [IsAdminRole]
    filterset_fields = ["period_type", "location"]

    @action(detail=False, methods=["post"], url_path="generate")
    def generate(self, request):
        serializer = ReportGenerateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        report = generate_period_report(**serializer.validated_data)
        return Response(GeneratedReportSerializer(report).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"], url_path="live-pnl")
    def live_pnl(self, request):
        start_str = request.query_params.get("period_start")
        end_str = request.query_params.get("period_end")
        if not start_str or not end_str:
            raise ValidationError("period_start and period_end query parameters (YYYY-MM-DD) are required.")
        try:
            period_start = date.fromisoformat(start_str)
            period_end = date.fromisoformat(end_str)
        except ValueError:
            raise ValidationError("Dates must be in YYYY-MM-DD format.")

        location = None
        location_id = request.query_params.get("location")
        if location_id:
            try:
                location = Location.objects.get(id=location_id)
            except Location.DoesNotExist:
                raise ValidationError({"location": "Location not found."})

        snapshot = compute_pnl_and_report_snapshot(
            period_start=period_start,
            period_end=period_end,
            location=location,
        )
        return Response(snapshot)
