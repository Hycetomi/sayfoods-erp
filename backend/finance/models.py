from decimal import Decimal

from django.conf import settings
from django.db import models

from core.models import Location, StaffProfile, UUIDTimeStampedModel
from operations.models import Supplier


class SupplierPayment(UUIDTimeStampedModel):
    class PaymentMethod(models.TextChoices):
        BANK_TRANSFER = "BANK_TRANSFER", "Bank Transfer"
        CASH = "CASH", "Cash"
        CHEQUE = "CHEQUE", "Cheque"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Approval"
        APPROVED = "APPROVED", "Approved"
        PAID = "PAID", "Paid"
        VOIDED = "VOIDED", "Voided"

    supplier = models.ForeignKey(
        Supplier,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="supplier_payments",
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    payment_method = models.CharField(
        max_length=16,
        choices=PaymentMethod.choices,
        default=PaymentMethod.BANK_TRANSFER,
    )
    bank_reference = models.CharField(max_length=120, blank=True)
    receipt_url = models.URLField(max_length=500, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_supplier_payments",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_supplier_payments",
    )
    voided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="voided_supplier_payments",
    )
    void_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.supplier.name} - {self.amount} ({self.status})"


class OperatingExpense(UUIDTimeStampedModel):
    class Category(models.TextChoices):
        FUEL_ENERGY = "FUEL_ENERGY", "Fuel & Energy"
        TRANSPORT_LOGISTICS = "TRANSPORT_LOGISTICS", "Transport & Logistics"
        RENT_UTILITIES = "RENT_UTILITIES", "Rent & Utilities"
        REPAIRS_MAINTENANCE = "REPAIRS_MAINTENANCE", "Repairs & Maintenance"
        SUPPLIES = "SUPPLIES", "Operational Supplies"
        OTHER = "OTHER", "Other"

    class Status(models.TextChoices):
        RECORDED = "RECORDED", "Recorded"
        VOIDED = "VOIDED", "Voided"

    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="operating_expenses",
    )
    category = models.CharField(max_length=24, choices=Category.choices)
    description = models.TextField()
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    expense_date = models.DateField()
    receipt_url = models.URLField(max_length=500, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.RECORDED,
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_expenses",
    )
    voided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="voided_expenses",
    )
    void_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-expense_date", "-created_at"]

    def __str__(self):
        return f"{self.location.code} | {self.get_category_display()} - {self.amount}"


class StaffDeduction(UUIDTimeStampedModel):
    class DeductionType(models.TextChoices):
        ABSENCE_FINE = "ABSENCE_FINE", "Absence Fine"
        DAMAGE_DEDUCTION = "DAMAGE_DEDUCTION", "Damage Deduction"
        SALARY_ADVANCE = "SALARY_ADVANCE", "Salary Advance"

    staff = models.ForeignKey(
        StaffProfile,
        on_delete=models.PROTECT,
        related_name="deductions",
    )
    deduction_type = models.CharField(max_length=24, choices=DeductionType.choices)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    deduction_date = models.DateField()
    payroll_month = models.DateField(help_text="First day of the target payroll month")
    reason = models.TextField()
    is_approved = models.BooleanField(default=False)
    logged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="logged_staff_deductions",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_staff_deductions",
    )

    class Meta:
        ordering = ["-deduction_date"]

    def __str__(self):
        return f"{self.staff.full_name} - {self.get_deduction_type_display()} ({self.amount})"


class PayrollRecord(UUIDTimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        APPROVED = "APPROVED", "Approved"
        PAID = "PAID", "Paid"
        VOIDED = "VOIDED", "Voided"

    staff = models.ForeignKey(
        StaffProfile,
        on_delete=models.PROTECT,
        related_name="payroll_records",
    )
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="payroll_records",
    )
    payroll_month = models.DateField(help_text="First day of the payroll month")
    base_salary_snapshot = models.DecimalField(max_digits=14, decimal_places=2)
    total_deductions = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    net_pay = models.DecimalField(max_digits=14, decimal_places=2)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="approved_payrolls",
    )
    paid_at = models.DateTimeField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-payroll_month", "staff__full_name"]
        constraints = [
            models.UniqueConstraint(
                fields=["staff", "payroll_month"],
                name="unique_staff_payroll_month",
            )
        ]

    def __str__(self):
        return f"{self.staff.full_name} ({self.payroll_month:%Y-%m}) - {self.net_pay}"


class GeneratedReport(UUIDTimeStampedModel):
    class PeriodType(models.TextChoices):
        WEEKLY = "WEEKLY", "Weekly"
        MONTHLY = "MONTHLY", "Monthly"
        QUARTERLY = "QUARTERLY", "Quarterly"
        ANNUAL = "ANNUAL", "Annual"

    period_type = models.CharField(max_length=16, choices=PeriodType.choices)
    period_start = models.DateField()
    period_end = models.DateField()
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="generated_reports",
        help_text="Null represents Consolidated Company-Wide Report",
    )
    snapshot_data = models.JSONField(default=dict)
    generated_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-period_end", "-generated_at"]

    def __str__(self):
        scope = self.location.code if self.location else "CONSOLIDATED"
        return f"{self.period_type} ({self.period_start} to {self.period_end}) - {scope}"
