from rest_framework import serializers

from core.models import Location
from finance.models import (
    GeneratedReport,
    OperatingExpense,
    PayrollRecord,
    StaffDeduction,
    SupplierPayment,
)


class SupplierPaymentSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source="supplier.name", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)
    created_by_username = serializers.CharField(source="created_by.username", read_only=True)
    approved_by_username = serializers.CharField(
        source="approved_by.username", read_only=True, default=None
    )

    class Meta:
        model = SupplierPayment
        fields = [
            "id",
            "supplier",
            "supplier_name",
            "location",
            "location_name",
            "amount",
            "payment_method",
            "bank_reference",
            "receipt_url",
            "status",
            "notes",
            "created_by",
            "created_by_username",
            "approved_by",
            "approved_by_username",
            "voided_by",
            "void_reason",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "created_by",
            "approved_by",
            "voided_by",
            "void_reason",
            "created_at",
            "updated_at",
        ]


class OperatingExpenseSerializer(serializers.ModelSerializer):
    location_name = serializers.CharField(source="location.name", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    created_by_username = serializers.CharField(source="created_by.username", read_only=True)

    class Meta:
        model = OperatingExpense
        fields = [
            "id",
            "location",
            "location_name",
            "category",
            "category_display",
            "description",
            "amount",
            "expense_date",
            "receipt_url",
            "status",
            "created_by",
            "created_by_username",
            "voided_by",
            "void_reason",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "status",
            "created_by",
            "voided_by",
            "void_reason",
            "created_at",
            "updated_at",
        ]


class StaffDeductionSerializer(serializers.ModelSerializer):
    staff_name = serializers.CharField(source="staff.full_name", read_only=True)
    deduction_type_display = serializers.CharField(
        source="get_deduction_type_display", read_only=True
    )
    logged_by_username = serializers.CharField(source="logged_by.username", read_only=True)
    approved_by_username = serializers.CharField(
        source="approved_by.username", read_only=True, default=None
    )

    class Meta:
        model = StaffDeduction
        fields = [
            "id",
            "staff",
            "staff_name",
            "deduction_type",
            "deduction_type_display",
            "amount",
            "deduction_date",
            "payroll_month",
            "reason",
            "is_approved",
            "logged_by",
            "logged_by_username",
            "approved_by",
            "approved_by_username",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "is_approved",
            "logged_by",
            "approved_by",
            "created_at",
            "updated_at",
        ]


class PayrollRecordSerializer(serializers.ModelSerializer):
    staff_name = serializers.CharField(source="staff.full_name", read_only=True)
    staff_job_title = serializers.CharField(source="staff.job_title", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)
    approved_by_username = serializers.CharField(
        source="approved_by.username", read_only=True, default=None
    )

    class Meta:
        model = PayrollRecord
        fields = [
            "id",
            "staff",
            "staff_name",
            "staff_job_title",
            "location",
            "location_name",
            "payroll_month",
            "base_salary_snapshot",
            "total_deductions",
            "net_pay",
            "status",
            "approved_by",
            "approved_by_username",
            "paid_at",
            "notes",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class PayrollGenerateSerializer(serializers.Serializer):
    payroll_month = serializers.DateField()
    location = serializers.PrimaryKeyRelatedField(
        queryset=Location.objects.all(), required=False, allow_null=True
    )


class PayrollApproveSerializer(serializers.Serializer):
    mark_paid = serializers.BooleanField(default=False)


class GeneratedReportSerializer(serializers.ModelSerializer):
    location_name = serializers.CharField(
        source="location.name", read_only=True, default="Consolidated"
    )
    period_type_display = serializers.CharField(source="get_period_type_display", read_only=True)

    class Meta:
        model = GeneratedReport
        fields = [
            "id",
            "period_type",
            "period_type_display",
            "period_start",
            "period_end",
            "location",
            "location_name",
            "snapshot_data",
            "generated_at",
        ]
        read_only_fields = fields


class ReportGenerateSerializer(serializers.Serializer):
    period_type = serializers.ChoiceField(choices=GeneratedReport.PeriodType.choices)
    period_start = serializers.DateField()
    period_end = serializers.DateField()
    location = serializers.PrimaryKeyRelatedField(
        queryset=Location.objects.all(), required=False, allow_null=True
    )

    def validate(self, attrs):
        if attrs["period_end"] < attrs["period_start"]:
            raise serializers.ValidationError(
                {"period_end": "period_end cannot be earlier than period_start."}
            )
        return attrs
