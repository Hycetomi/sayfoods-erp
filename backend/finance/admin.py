from django.contrib import admin

from .models import (
    GeneratedReport,
    OperatingExpense,
    PayrollRecord,
    StaffDeduction,
    SupplierPayment,
)


@admin.register(SupplierPayment)
class SupplierPaymentAdmin(admin.ModelAdmin):
    list_display = ("supplier", "location", "amount", "payment_method", "status", "created_at")
    list_filter = ("status", "payment_method", "location")
    search_fields = ("supplier__name", "bank_reference")


@admin.register(OperatingExpense)
class OperatingExpenseAdmin(admin.ModelAdmin):
    list_display = ("location", "category", "amount", "expense_date", "status")
    list_filter = ("location", "category", "status")


@admin.register(StaffDeduction)
class StaffDeductionAdmin(admin.ModelAdmin):
    list_display = ("staff", "deduction_type", "amount", "payroll_month", "is_approved")
    list_filter = ("deduction_type", "is_approved", "payroll_month")


@admin.register(PayrollRecord)
class PayrollRecordAdmin(admin.ModelAdmin):
    list_display = ("staff", "location", "payroll_month", "base_salary_snapshot", "total_deductions", "net_pay", "status")
    list_filter = ("location", "status", "payroll_month")


@admin.register(GeneratedReport)
class GeneratedReportAdmin(admin.ModelAdmin):
    list_display = ("period_type", "period_start", "period_end", "location", "generated_at")
    list_filter = ("period_type", "location")
